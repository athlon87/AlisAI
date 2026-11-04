"""Altri computer di casa che aiutano AlisAI: ognuno con un suo Ollama raggiungibile sulla rete privata.

Si aggiungono da Impostazioni → Cervello e modelli → Computer di casa. Entrano nello stesso meccanismo delle altre schede
(Brain._ordina + Governor): una richiesta va al computer libero più adatto, se è occupato passa a un altro, e in Ultra Istinto
lavorano tutti insieme. Se un computer si spegne o non risponde viene saltato da solo.
Sicurezza: solo indirizzi della rete di casa (come per n8n), mai internet; le domande restano dentro casa.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import uuid
from urllib.parse import urlparse

import requests

from alisai.config import DATA

log = logging.getLogger("risorse")
FILE = DATA / "risorse_casa.json"
MAX = 6
_lock = threading.Lock()
_cache_b: list = [0.0, []]
_istanze: dict[tuple, object] = {}   # (id, url, modello) -> OllamaHTTP, per non perdere la cache «è raggiungibile?»


def normalizza_url(testo: str) -> str:
    t = (testo or "").strip().rstrip("/")
    if not t:
        return ""
    if not re.match(r"^https?://", t, re.I):
        t = "http://" + t
    p = urlparse(t)
    if p.port is None and p.hostname:   # la porta normale di Ollama
        t = f"{p.scheme}://{p.hostname}:11434"
    return t


def _lan_ok(url: str) -> bool:
    from alisai.n8n import url_lan_ok
    return url_lan_ok(url)


def elenco() -> list[dict]:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x for x in d if isinstance(x, dict) and x.get("url")][:MAX]


def salva(lista: list[dict]) -> list[dict]:
    """Convalida e salva l'elenco. Solleva ValueError con una frase per l'utente."""
    puliti, visti = [], set()
    for x in (lista or [])[:MAX]:
        url = normalizza_url(str(x.get("url", "")))
        if not url:
            continue
        if not _lan_ok(url):
            raise ValueError(f"«{url}» non è un indirizzo della rete di casa: AlisAI usa solo computer della tua rete privata (es. 192.168.1.20).")
        if url in visti:
            continue
        visti.add(url)
        puliti.append({"id": str(x.get("id") or uuid.uuid4().hex[:8]),
                       "nome": (str(x.get("nome") or "").strip() or urlparse(url).hostname)[:30],
                       "url": url, "modello": str(x.get("modello") or "").strip()[:80],
                       "tier": "piccolo" if x.get("tier") == "piccolo" else "grande",
                       "attivo": bool(x.get("attivo", True))})
    with _lock:
        FILE.write_text(json.dumps(puliti, ensure_ascii=False, indent=1), encoding="utf-8")
        _cache_b[0] = 0.0   # la prossima richiesta rilegge subito l'elenco
    log.info("computer di casa: %d configurati", len(puliti))
    return puliti


def prova(url: str) -> dict:
    """Prova il collegamento: modelli presenti, versione, tempo di risposta. Non scrive niente."""
    url = normalizza_url(url)
    if not url:
        return {"ok": False, "msg": "Scrivi l'indirizzo del computer, per esempio 192.168.1.20."}
    if not _lan_ok(url):
        return {"ok": False, "msg": "Non è un indirizzo della rete di casa: AlisAI usa solo computer della tua rete privata."}
    try:
        t0 = time.time()
        r = requests.get(f"{url}/api/tags", timeout=4)
        ms = int((time.time() - t0) * 1000)
        r.raise_for_status()
        modelli = [{"nome": m["name"], "gb": round(m.get("size", 0) / 1e9, 1)} for m in r.json().get("models", [])
                   if "embed" not in m["name"].lower()]
        try:
            v = requests.get(f"{url}/api/version", timeout=3).json().get("version", "")
        except Exception:  # noqa: BLE001
            v = ""
        if not modelli:
            return {"ok": False, "msg": "Ollama risponde ma non ha nessun modello: su quel computer scarica un modello (per esempio «ollama pull qwen3:8b»).", "url": url}
        return {"ok": True, "msg": f"✓ Risponde in {ms} ms · Ollama {v} · {len(modelli)} modelli.", "modelli": modelli, "url": url}
    except requests.ConnectionError:
        return {"ok": False, "url": url, "msg": "Non risponde. Su quel computer Ollama deve essere acceso e ascoltare sulla rete: imposta la variabile "
                "OLLAMA_HOST = 0.0.0.0, riavvia Ollama e consenti la porta 11434 nel firewall di Windows (solo «Reti private»)."}
    except requests.Timeout:
        return {"ok": False, "url": url, "msg": "Non risponde in tempo: controlla l'indirizzo e che il computer sia acceso e nella stessa rete."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "url": url, "msg": f"Risposta non valida: {str(e)[:120]}"}


def backends() -> list:
    """Un motore OllamaHTTP per ogni computer attivo con un modello scelto (per Core._backends). Riletto al massimo ogni 10 secondi."""
    ts, vecchio = _cache_b
    if time.time() - ts < 10:
        return list(vecchio)
    from alisai.brain import OllamaHTTP
    out = []
    for x in elenco():
        if not x.get("attivo", True) or not x.get("modello") or not _lan_ok(x["url"]):
            continue
        k = (x["id"], x["url"], x["modello"])
        b = _istanze.get(k)
        if b is None:
            b = OllamaHTTP(f"{x['nome']} (computer di casa)", x["url"], x["modello"], False, num_ctx=8192)
            b.tier, b.extra, b.owner = x.get("tier", "grande"), True, ""
            _istanze[k] = b
        b.tier = x.get("tier", "grande")
        out.append(b)
    _cache_b[:] = [time.time(), out]
    return list(out)


def stato() -> list[dict]:
    """Per la pagina: l'elenco con «risponde adesso?»."""
    bs = {b.url: b for b in backends()}
    return [{**x, "risponde": bool(bs[x["url"]].available()) if x["url"] in bs else None} for x in elenco()]
