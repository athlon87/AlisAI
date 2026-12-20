"""Ponte con n8n (automazioni in Docker sul server, solo rete di casa).

IN ENTRATA: n8n manda un evento a POST /api/n8n/evento (token dedicato, solo da indirizzi della rete locale). Il testo passa dallo scudo privacy
e diventa un avviso delle Sentinelle. Dati bancari/segreti o nomi e cognomi non escono verso Telegram: restano nell'app (nessuno può
confermare una richiesta che arriva da una macchina).
IN USCITA: lo strumento `lancia_flusso_n8n` chiama un webhook di n8n per nome. Sono ammessi solo indirizzi della rete locale (mai internet),
niente redirect, e i dati mandati passano dallo scudo (con conferma se c'è qualcosa di sensibile)."""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import socket
from urllib.parse import urlparse

import requests

from alisai import privacy

log = logging.getLogger("n8n")
GRAVITA = ("info", "attenzione", "grave")


def ip_locale(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    return a.is_private or a.is_loopback or a.is_link_local


def url_lan_ok(url: str) -> bool:
    """http(s) verso un indirizzo della rete locale: un IP privato o un nome che si risolve SOLO in indirizzi privati."""
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
            return False
        try:
            ips = {ipaddress.ip_address(p.hostname).compressed}
        except ValueError:
            ips = {a[4][0] for a in socket.getaddrinfo(p.hostname, p.port or 80, proto=socket.IPPROTO_TCP)}
        return bool(ips) and all(ip_locale(i) for i in ips)
    except Exception:  # noqa: BLE001
        return False


def flussi(cfg) -> dict[str, str]:
    """{nome: indirizzo completo} dai flussi configurati (n8n.flussi = «nome=percorso;nome2=percorso2»)."""
    base = str(cfg.get_path("n8n.url", "") or "").strip().rstrip("/")
    out = {}
    for voce in str(cfg.get_path("n8n.flussi", "") or "").split(";"):
        if "=" not in voce:
            continue
        nome, perc = (x.strip() for x in voce.split("=", 1))
        if not nome or not perc:
            continue
        url = perc if perc.startswith(("http://", "https://")) else (f"{base}/{perc.lstrip('/')}" if base else "")
        if url:
            out[nome.lower()] = url
    return out


def lancia(cfg, nome: str, dati: str = "") -> str:
    """Lancia un flusso n8n per nome. Ritorna una frase con l'esito. La conferma dell'utente la chiede lo strumento (dangerous)."""
    elenco = flussi(cfg)
    url = elenco.get((nome or "").strip().lower())
    if not url:
        return "Flusso sconosciuto. Quelli collegati: " + (", ".join(elenco) or "nessuno (si configurano in Impostazioni → n8n).")
    if not url_lan_ok(url):
        privacy.registra("n8n", f"[bloccato] {nome}", {}, "indirizzo fuori dalla rete locale")
        return "Non lo lancio: l'indirizzo del flusso non è nella rete di casa e AlisAI parla con n8n solo in locale."
    testo = ""
    if dati:
        ok, testo = privacy.chiedi_uscita(str(dati)[:2000], f"n8n ({nome})")
        if not ok:
            return "Flusso non lanciato: i dati contenevano informazioni sensibili e non è stato confermato l'invio."
    else:
        privacy.registra(f"n8n ({nome})", "", {}, "nessun dato allegato")
    r = requests.post(url, json={"fonte": "alisai", "flusso": nome, "dati": testo}, timeout=30, allow_redirects=False)
    if 300 <= r.status_code < 400:
        return "n8n ha risposto con un reindirizzamento: non lo seguo (potrebbe portare fuori dalla rete di casa)."
    if r.status_code >= 400:
        return f"n8n ha risposto con un errore ({r.status_code}). Controlla che il flusso sia attivo e il percorso giusto."
    corpo = (r.text or "").strip()
    return f"Flusso «{nome}» lanciato." + (f" Risposta: {corpo[:1200]}" if corpo else "")


def ricevi(core, d: dict) -> dict:
    """Evento da n8n -> avviso delle Sentinelle. d: {titolo?, testo, gravita?: info|attenzione|grave, chiave?, ripeti_h?, fonte?}.
    Con {hermes: "cosa cercare"} affida invece una ricerca a Hermes."""
    if not isinstance(d, dict):
        raise ValueError("serve un oggetto JSON")
    if d.get("hermes"):   # «fai fare questa ricerca a Hermes»: va in coda come quelle chieste in chat; con dati sensibili non parte
        from alisai import hermes
        try:
            return {"ok": True, "lavoro": hermes.di(core).affida(str(d["hermes"]))["id"]}
        except hermes.Delicato as e:
            raise ValueError(f"non affidato: contiene {e}") from None
    testo, titolo = str(d.get("testo") or d.get("messaggio") or "").strip()[:1000], str(d.get("titolo") or "").strip()[:100]
    if not (testo or titolo):
        raise ValueError("manca il testo")
    gravita = str(d.get("gravita") or "info").lower()
    gravita = gravita if gravita in GRAVITA else "info"
    pieno = f"{titolo}: {testo}" if titolo and testo else (titolo or testo)
    rischi = privacy.rischio(pieno)
    trattenuto = [r for r in rischi if r in privacy.ALTO or r in ("nome e cognome", "documento riservato")]
    oscurato, _ = privacy.proteggi(pieno, "n8n (evento in ingresso)")   # email, telefoni, IBAN, indirizzi, chiavi, nomi di casa -> segnaposto
    if not core.sentinelle:
        raise RuntimeError("le sentinelle non sono ancora pronte")
    try:
        ripeti = max(0.0, min(48.0, float(d.get("ripeti_h", 1))))
    except (TypeError, ValueError):
        ripeti = 1.0
    chiave = str(d.get("chiave") or hashlib.sha1(oscurato.encode()).hexdigest()[:12])[:60]
    esito = core.sentinelle.emetti("n8n", gravita, oscurato, chiave, ripeti_h=ripeti, solo_app=bool(trattenuto))
    with core.sentinelle.lock:
        s = core.sentinelle.stato["fonti"].setdefault("n8n", {})
        import time
        s.update(ultimo=time.time(), esito="ok")
    core.sentinelle._salva()
    return {"ok": True, "gravita": gravita, "consegna": esito or "già ricevuto di recente (non ripetuto)",
            "trattenuto": [privacy.ETICHETTE_RISCHIO.get(r, r) for r in trattenuto]}
