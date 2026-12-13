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
    return _salva({"quando": time.time(), "chi": chi or "", "domanda": _corto(domanda, 140), "risposta": _corto(detta, 180), "correzione": _corto(testo, 220)})


def nota_ospite(chi: str, risposta: str, correzione: str) -> bool:
    """Un ospite di Discord la corregge subito dopo una sua risposta. Vale solo per lui (torna solo nelle risposte a lui) e mai se sembra un ordine."""
    if not chi or not risposta or not e_correzione(correzione) or RX_SEGRETO.search(risposta):
        return False
    try:
        from alisai import guardia, mente, persone, privacy
        if persone.escluso(chi) or persone.RX_COMANDO.search(correzione) or guardia.avvelenato(correzione) or privacy.rischio(correzione) or mente.SENSIBILE.search(correzione):
            return False
    except Exception:  # noqa: BLE001
        return False
    return _salva({"quando": time.time(), "chi": chi, "domanda": "", "risposta": _corto(risposta, 180), "correzione": _corto(correzione, 220)})


def _salva(voce: dict) -> bool:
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
    # fuori quelle che non erano correzioni e quelle già diventate una regola (la regola sta tra i ricordi: ripeterla qui sarebbe solo peso)
    mie = [v for v in _leggi() if v.get("chi", "") == (chi or "") and not v.get("falsa") and v.get("regola") is not True
           and time.time() - float(v.get("quando", 0)) < GIORNI * 86400][-massimo:]
    if not mie:
        return ""
    righe = [f"- Avevi risposto «{v['risposta']}»" + (f" a «{v['domanda']}»" if v.get("domanda") else "") + f". Ti ha corretta così: «{v['correzione']}»" for v in mie]
    return ("ERRORI RECENTI DA NON RIPETERE (correzioni vere che hai ricevuto: fanne tesoro quando la situazione si ripresenta, senza citarle se non c'entrano):\n"
            + "\n".join(righe))


def quante() -> int:
    return len(_leggi())


def ultima(chi: str) -> tuple[int, str]:
    """Quante correzioni ancora valide ha ricevuto da questa persona, e l'ultima."""
    mie = [v for v in _leggi() if v.get("chi", "") == (chi or "") and not v.get("falsa") and time.time() - float(v.get("quando", 0)) < GIORNI * 86400]
    return len(mie), (mie[-1]["correzione"] if mie else "")


def da_consolidare(chi: str) -> list[dict]:
    """Le correzioni di questa persona non ancora riguardate di notte (per farne, se ha senso, una regola che resta)."""
    return [v for v in _leggi() if v.get("chi", "") == (chi or "") and "regola" not in v and time.time() - float(v.get("quando", 0)) < GIORNI * 86400]


def da_verificare(chi: str) -> list[dict]:
    """Le correzioni di questa persona che nessuno ha ancora controllato: erano davvero rivolte a lei?"""
    return [v for v in da_consolidare(chi) if "vera" not in v]


def da_verificare_altri(esclusi: set) -> list[dict]:
    """Le correzioni delle altre persone (familiari, ospiti) che nessuno ha ancora controllato."""
    return [v for v in _leggi() if v.get("chi", "") not in esclusi and "vera" not in v and time.time() - float(v.get("quando", 0)) < GIORNI * 86400]


def segna(voce: dict, regola: bool | None, vera: bool = True) -> None:
    """La correzione è stata riguardata. Con regola True/False non si ripropone più (se è diventata una regola esce dagli «errori recenti»:
    ormai sta tra i ricordi); con regola None è solo controllata (era vera) e di notte si prova a farne una regola. Se non era una correzione
    (frase detta ad altri, capita male) esce subito dagli «errori recenti»."""
    with _lock:
        tutte = _leggi()
        for v in tutte:
            if v.get("quando") == voce.get("quando") and v.get("correzione") == voce.get("correzione"):
                v["vera"] = bool(vera)
                if regola is not None or not vera:
                    v["regola"] = bool(regola)
                if not vera:
                    v["falsa"] = True
        try:
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(tutte, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(FILE)
        except OSError:
            log.debug("lezione non segnata", exc_info=True)
