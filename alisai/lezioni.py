"""Lezioni dalle correzioni: imparare dagli errori senza aspettare nessuno.

Quando chi le parla la corregge («hai sbagliato», «in realtà c'è», «ti avevo detto che…») si annota, senza usare il modello, la domanda di prima,
la risposta sbagliata e la correzione. Le ultime lezioni tornano nel prompt («ERRORI RECENTI DA NON RIPETERE»): così la volta dopo parte già
sapendo dove aveva sbagliato. Stanno in dati/lezioni.json (solo su questo computer), scadono da sole e si possono cancellare a mano.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time

from alisai.config import DATA

log = logging.getLogger("alisai.lezioni")
FILE = DATA / "lezioni.json"
MASSIMO, GIORNI = 40, 30
_lock = threading.Lock()

RX_CORREZIONE = re.compile(
    r"(?i)\b(hai sbagliato|è sbagliato|sbagliato[,!. ]|ti sbagli|non è così|non e' così|non è vero|non hai capito|non ci siamo|"
    r"ti (?:avevo|ho) (?:già )?detto|te l['’]ho (?:già )?detto|in realtà|e invece|c['’]è eccome|non era (?:quello|così|questo)|"
    r"ma (?:che|cosa) (?:dici|stai dicendo)|te lo stai inventando|ti stai inventando|non lo usi|non l['’]hai (?:fatto|usat\w+|guardat\w+)|"
    r"nemmeno ci prov\w+|prima (?:l['’]avevi|lo avevi|avevi) \w+|non mi hai (?:ascoltat\w+|rispost\w+))")
RX_SEGRETO = re.compile(r"(?i)password|passw|\bpin\b|iban|carta di credito|cvv|token|api[ _-]?key|\b\d{9,}\b")


def _leggi() -> list[dict]:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8-sig"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _corto(t: str, n: int) -> str:
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def e_correzione(testo: str) -> bool:
    t = (testo or "").strip()
    return 8 <= len(t) <= 400 and bool(RX_CORREZIONE.search(t)) and not RX_SEGRETO.search(t)


def nota(memoria, testo: str, chi: str) -> bool:
    """Da chiamare PRIMA di registrare la nuova risposta: se `testo` è una correzione, salva lo scambio di prima con la correzione. True se ha annotato."""
    if not e_correzione(testo):
        return False
    try:
        righe = [dict(r) for r in memoria.recent(8)]
    except Exception:  # noqa: BLE001
        return False
    norm = lambda s: re.sub(r"\W+", " ", str(s or "").lower()).strip()  # noqa: E731
    while righe and righe[-1]["ruolo"] == "utente" and norm(righe[-1]["testo"]) == norm(testo):
        righe.pop()
    detta = next((r["testo"] for r in reversed(righe) if r["ruolo"] != "utente"), "")
    if not detta or RX_SEGRETO.search(detta):
        return False
    i = max(k for k, r in enumerate(righe) if r["ruolo"] != "utente")
    domanda = next((r["testo"] for r in reversed(righe[:i]) if r["ruolo"] == "utente"), "")
    voce = {"quando": time.time(), "chi": chi or "", "domanda": _corto(domanda, 140), "risposta": _corto(detta, 180), "correzione": _corto(testo, 220)}
    with _lock:
        tutte = [v for v in _leggi() if time.time() - float(v.get("quando", 0)) < GIORNI * 86400]
        if any(v.get("correzione") == voce["correzione"] and v.get("risposta") == voce["risposta"] for v in tutte):
            return False
        tutte = (tutte + [voce])[-MASSIMO:]
        try:
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(tutte, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(FILE)
        except OSError:
            log.debug("lezione non salvata", exc_info=True)
            return False
    log.info("lezione annotata da una correzione (%d in tutto)", len(tutte))
    return True


def blocco(chi: str, massimo: int = 4) -> str:
    """Le ultime correzioni ricevute da questa persona, per il prompt ('' se non ce ne sono)."""
    mie = [v for v in _leggi() if v.get("chi", "") == (chi or "") and time.time() - float(v.get("quando", 0)) < GIORNI * 86400][-massimo:]
    if not mie:
        return ""
    righe = [f"- Avevi risposto «{v['risposta']}»" + (f" a «{v['domanda']}»" if v.get("domanda") else "") + f". Ti ha corretta così: «{v['correzione']}»" for v in mie]
    return ("ERRORI RECENTI DA NON RIPETERE (correzioni vere che hai ricevuto: fanne tesoro quando la situazione si ripresenta, senza citarle se non c'entrano):\n"
            + "\n".join(righe))


def quante() -> int:
    return len(_leggi())
