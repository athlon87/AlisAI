"""Scrivania: post-it, siti, attività, testi e frasi pronte del proprietario (uguali su tutti i suoi schermi) e il riquadro «Oggi» (promemoria e appuntamenti).

Ogni cosa ha un id e l'ora dell'ultima modifica (`t`, millisecondi): tra due schermi vince la più recente. Una cosa tolta resta come
segnaposto (`via`) per qualche mese, altrimenti uno schermo rimasto aperto la rimetterebbe. File: dati/scrivania.json.
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

from alisai.config import DATA

log = logging.getLogger("scrivania")

FILE = DATA / "scrivania.json"
MAX_COSE, MAX_TESTO, GIORNI_VIA = 2000, 60_000, 120
_RX_ID = re.compile(r"^[a-z0-9-]{4,40}$")
_GENERI = {"att", "doc", "fra"}   # attività, testi, frasi pronte
_lock = threading.RLock()
_cal: dict[str, tuple[float, list[str] | None]] = {}


def _num(v, mn: int, mx: int, se: int) -> int:
    try:
        return max(mn, min(mx, int(v)))
    except (TypeError, ValueError, OverflowError):
        return se


def _pulita(c) -> dict | None:
    """Solo i campi previsti, con misure e indirizzi controllati."""
    if not isinstance(c, dict) or not _RX_ID.match(str(c.get("id", ""))) or c.get("tipo") not in ("nota", "sito", "dato"):
        return None
    out = {"id": str(c["id"]), "tipo": c["tipo"], "t": _num(c.get("t"), 0, int(time.time() * 1000) + 60_000, 0)}
    if c.get("via"):
        return {**out, "via": True}
    if c["tipo"] == "dato":
        v = c.get("v")
        if c.get("genere") not in _GENERI or not isinstance(v, dict) or len(json.dumps(v, ensure_ascii=False)) > MAX_TESTO + 2000:
            return None
        return {**out, "genere": c["genere"], "v": v}
    if c["tipo"] == "sito":
        url, nome = str(c.get("url", ""))[:500], " ".join(str(c.get("nome", "")).split())[:40]
        try:
            p = urlsplit(url)
        except ValueError:
            return None
        return {**out, "nome": nome, "url": url} if nome and p.scheme in ("http", "https") and p.hostname else None
    if _RX_ID.match(str(c.get("pila") or "")):   # post-it impilati: stessa pila, stesso mucchio
        out["pila"] = str(c["pila"])
    return {**out, "testo": str(c.get("testo", ""))[:MAX_TESTO], "colore": _num(c.get("colore"), 0, 5, 0), "x": _num(c.get("x"), 0, 10_000, 120),
            "y": _num(c.get("y"), 0, 10_000, 120), "w": _num(c.get("w"), 160, 900, 230), "h": _num(c.get("h"), 120, 900, 210)}


def fondi(qui: list[dict], arrivate: list) -> list[dict]:
    per_id = {c["id"]: c for c in qui}
    for c in (_pulita(x) for x in arrivate[:MAX_COSE]):
        if c and c["t"] >= per_id.get(c["id"], {"t": -1})["t"]:
            per_id[c["id"]] = c
    limite = (time.time() - GIORNI_VIA * 86400) * 1000
    tutte = sorted((c for c in per_id.values() if not (c.get("via") and c["t"] < limite)), key=lambda c: c["t"], reverse=True)
    vive = [c for c in tutte if not c.get("via")][:MAX_COSE]
    return vive + [c for c in tutte if c.get("via")][:MAX_COSE]


def _leggi() -> list[dict]:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    return [c for c in map(_pulita, d.get("cose", [])) if c]


def cose(arrivate: list | None = None) -> list[dict]:
    with _lock:
        try:
            qui = _leggi()
        except (OSError, ValueError, AttributeError):   # file rovinato: si mette da parte, non si sovrascrive
            log.warning("scrivania.json illeggibile: lo metto da parte")
            FILE.replace(FILE.with_suffix(".rovinato"))
            qui = []
        if not arrivate:
            return qui
        nuove = fondi(qui, arrivate)
        _scrivi(FILE, {"cose": nuove})
        return nuove


# ---------------------------------------------------------------- oggi
def _appuntamenti(utente: str) -> list[str] | None:
    """Appuntamenti di oggi e domani; None se il calendario non è collegato. Letti al massimo ogni 10 minuti."""
    t, v = _cal.get(utente, (0.0, None))
    if time.time() - t < 600:
        return v
    from alisai import servizi
    from alisai.tools.servizi import _calendario
    try:
        if not servizi.get("calendario", utente).get("ical"):
            v = None
        else:
            r = _calendario(utente, 2)
            v = [] if r.startswith("Nessun") else r.splitlines()[:8]
    except Exception as e:  # noqa: BLE001
        log.info("calendario non letto: %s", type(e).__name__)
        v = v or None
    _cal[utente] = (time.time(), v)
    return v


_mesi: dict[tuple, tuple[float, list | None]] = {}


def mese(utente: str, anno: int, m: int) -> list[dict] | None:
    """Appuntamenti di un mese: [{giorno, ora, testo}]; None se il calendario non è collegato. Letti al massimo ogni 10 minuti."""
    if not (2000 <= anno <= 2100 and 1 <= m <= 12):
        return []
    chiave = (utente, anno, m)
    t, v = _mesi.get(chiave, (0.0, None))
    if time.time() - t < 600:
        return v
    from alisai import servizi
    try:
        url = servizi.get("calendario", utente).get("ical")
        if not url:
            v = None
        else:
            import icalendar
            import recurring_ical_events
            import requests
            da, a = datetime(anno, m, 1), datetime(anno + m // 12, m % 12 + 1, 1)
            v = []
            for e in recurring_ical_events.of(icalendar.Calendar.from_ical(requests.get(url, timeout=20).content)).between(da, a):
                dt = e.get("DTSTART").dt
                if isinstance(dt, datetime) and dt.tzinfo:
                    dt = dt.astimezone()
                v.append({"giorno": dt.strftime("%Y-%m-%d"), "ora": dt.strftime("%H:%M") if isinstance(dt, datetime) else "", "testo": str(e.get("SUMMARY", ""))[:200]})
            v = sorted(v, key=lambda x: (x["giorno"], x["ora"]))[:300]
    except Exception as e:  # noqa: BLE001
        log.info("calendario non letto: %s", type(e).__name__)
    if len(_mesi) > 60:
        _mesi.clear()
    _mesi[chiave] = (time.time(), v)
    return v


def oggi(core, utente: str = "") -> dict:
    return {"promemoria": [{"id": r["id"], "testo": r["testo"], "quando": r["quando"]} for r in core.memory.pending_reminders()[:12]],
            "appuntamenti": _appuntamenti(utente)}


def ricorda(core, testo: str, ora: str, giorno: str = "") -> dict:
    testo = " ".join(str(testo or "").split())[:300]
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(ora or "").strip())
    if not testo or not m:
        return {"ok": False, "errore": "Scrivi cosa ricordare e a che ora."}
    adesso = datetime.now()
    quando = adesso.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
    if giorno:
        try:
            quando = datetime.combine(date.fromisoformat(str(giorno)), quando.time())
        except ValueError:
            return {"ok": False, "errore": "Il giorno non è valido."}
        if quando <= adesso:
            return {"ok": False, "errore": "Quel momento è già passato."}
    elif quando <= adesso:
        quando += timedelta(days=1)
    core.memory.add_reminder(testo, quando.timestamp())
    return {"ok": True, "domani": quando.date() != adesso.date()}


# ---------------------------------------------------------------- salvataggi della scrivania
SALVATI = DATA / "scrivania_salvataggi"
MAX_SALVATI, MAX_AUTO, MAX_STATO = 40, 14, 1_000_000
_RX_SALV = re.compile(r"^[0-9]{13}-[0-9a-f]{6}$")


def _scrivi(f, dati: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(f)


def _salvato(sid: str) -> dict | None:
    if not _RX_SALV.match(str(sid)):
        return None
    try:
        d = json.loads((SALVATI / f"{sid}.json").read_text(encoding="utf-8"))
        return d if isinstance(d.get("stato"), dict) and isinstance(d.get("cose"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def salvataggi() -> list[dict]:
    """Dal più recente, senza il contenuto."""
    out = []
    for f in sorted(SALVATI.glob("*.json"), reverse=True) if SALVATI.is_dir() else []:
        if d := _salvato(f.stem):
            out.append({"id": f.stem, "nome": d.get("nome", ""), "t": int(f.stem[:13]), "auto": bool(d.get("auto")), "finestre": len(d["stato"].get("fin") or []), "cose": len(d["cose"])})
    return out


def salva(nome: str, stato: dict, auto: bool = False, arrivate: list | None = None) -> dict:
    """Disposizione (stato) più post-it, siti, attività e testi di adesso. Di quelli automatici si tengono gli ultimi."""
    if not isinstance(stato, dict) or len(json.dumps(stato)) > MAX_STATO:
        return {"ok": False, "errore": "La scrivania da salvare non è valida."}
    with _lock:
        altri = salvataggi()
        if not auto and sum(not x["auto"] for x in altri) >= MAX_SALVATI:
            return {"ok": False, "errore": f"Ci sono già {MAX_SALVATI} salvataggi: togline qualcuno."}
        sid = f"{int(time.time() * 1000)}-{secrets.token_hex(3)}"
        vive = arrivate if arrivate is not None else [c for c in cose() if not c.get("via")]
        _scrivi(SALVATI / f"{sid}.json", {"nome": " ".join(str(nome or "").split())[:60] or ("Automatico" if auto else "La mia scrivania"), "auto": auto, "stato": stato, "cose": vive})
        for x in [x for x in altri if x["auto"]][MAX_AUTO - 1:] if auto else []:
            (SALVATI / f"{x['id']}.json").unlink(missing_ok=True)
        return {"ok": True, "id": sid}


def apri_salvataggio(sid: str) -> dict:
    d = _salvato(sid)
    return {"ok": True, "nome": d.get("nome", ""), "stato": d["stato"], "cose": d["cose"]} if d else {"ok": False, "errore": "Questo salvataggio non c'è più."}


def ripristina_cose(da: list, stato_ora: dict) -> dict:
    """Rimette post-it, siti, attività e testi com'erano. Prima salva quelli di adesso: si può sempre tornare indietro."""
    buone = [c for c in map(_pulita, da if isinstance(da, list) else []) if c and not c.get("via")]
    with _lock:
        r = salva("Prima del ripristino", stato_ora if isinstance(stato_ora, dict) else {}, True)
        if not r["ok"]:
            return r
        ora, ids = int(time.time() * 1000), {c["id"] for c in buone}
        via = [{"id": c["id"], "tipo": c["tipo"], "t": max(ora, c["t"] + 1), "via": True} for c in cose() if c["id"] not in ids and not c.get("via")]
        _scrivi(FILE, {"cose": [{**c, "t": ora} for c in buone] + via + [c for c in cose() if c.get("via") and c["id"] not in ids]})
        return {"ok": True, "cose": cose()}


def togli_salvataggio(sid: str) -> dict:
    if _salvato(sid) is None:
        return {"ok": False, "errore": "Questo salvataggio non c'è più."}
    (SALVATI / f"{sid}.json").unlink(missing_ok=True)
    return {"ok": True}
