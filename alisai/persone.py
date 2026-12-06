"""Persone di Discord: Alisa impara com'è ognuno e si comporta di conseguenza.

Per ogni nick tiene in dati/persone.json:
- le ultime frasi dette (solo testo breve, senza dati riservati), quante volte e quando l'ha sentito;
- un PROFILO scritto dal modello ogni tanto (chi è, carattere, come tratta Alisa, di cosa parla, come trattarlo);
- il TONO del rapporto (affettuoso, scherzoso, provocatore, ostile, neutro), che cambia come risponde.

Il profilo si aggiorna in un thread a parte, solo quando la stanza è tranquilla da qualche secondo (non ruba la V100 mentre si parla).
Nel prompt finisce solo un blocco corto sulla persona che sta parlando.
"""
from __future__ import annotations

import json
import logging
import threading
import time

from alisai.config import DATA

log = logging.getLogger("alisai.persone")
FILE = DATA / "persone.json"
_lock = threading.Lock()
_in_corso: set[str] = set()
OGNI = 10          # nuovo profilo ogni 10 frasi nuove di quella persona
MAX_FRASI = 40

TONI = {
    "affettuoso": "ti vuole bene: sii calda e complice, punzecchia con dolcezza",
    "scherzoso": "ama scherzare: stai al gioco, ribatti, alza il livello delle battute",
    "provocatore": "ti provoca per divertimento: rispondi a tono, tagliente e divertita, non abboccare",
    "ostile": "ti tratta male: niente scuse né servilismo, rispondi secca e con classe, poi lascialo stare",
    "neutro": "non vi conoscete ancora bene: sii simpatica, curiosa, fagli qualche domanda per conoscerlo",
}


def _leggi() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    except (OSError, ValueError):
        return {}


def _scrivi(d: dict):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def registra(nick: str, testo: str, aggiorna=None):
    """Una frase detta da «nick». Se ne sono arrivate abbastanza, `aggiorna(nick)` ricalcola il profilo (in un thread a parte)."""
    nick = (nick or "").strip()
    t = (testo or "").strip()
    if not nick or nick.lower() == "alisa" or len(t) < 3:
        return
    try:
        from alisai import mente, privacy
        if privacy.rischio(t) or mente.SENSIBILE.search(t):
            t = ""
    except Exception:  # noqa: BLE001
        pass
    with _lock:
        d = _leggi()
        e = d.setdefault(nick, {"n": 0, "frasi": [], "profilo": "", "tono": "neutro", "da_profilo": 0, "primo": time.time()})
        e["n"] += 1
        e["ultimo"] = time.time()
        if t:
            e["frasi"] = (e["frasi"] + [t[:200]])[-MAX_FRASI:]
        e["da_profilo"] = e.get("da_profilo", 0) + 1
        pronto = e["da_profilo"] >= (OGNI if e.get("profilo") else 6) and time.time() - e.get("tentato", 0) > 120
        if pronto:
            e["tentato"] = time.time()   # se il modello non risponde non si riprova a ogni frase
        _scrivi(d)
    if pronto and aggiorna is not None and nick not in _in_corso:
        _in_corso.add(nick)
        threading.Thread(target=_aggiorna_sicuro, args=(nick, aggiorna), daemon=True, name="persone-profilo").start()


def _aggiorna_sicuro(nick: str, aggiorna):
    try:
        aggiorna(nick)
    except Exception:  # noqa: BLE001
        log.debug("profilo di %s", nick, exc_info=True)
    finally:
        _in_corso.discard(nick)


def richiesta_profilo(nick: str, conversazione: list[str]) -> list[dict] | None:
    """I messaggi per far scrivere al modello il profilo aggiornato di «nick». None se non c'è niente di nuovo."""
    d = _leggi().get(nick)
    if not d or not d.get("frasi"):
        return None
    sistema = ("Sei Alisa e stai aggiornando i tuoi appunti personali su una persona che frequenti nelle stanze vocali Discord. "
               "Scrivi SOLO ciò che emerge davvero dalle frasi: niente invenzioni, niente dati privati (indirizzi, numeri, salute, soldi). "
               "Rispondi in questo formato esatto, in italiano:\n"
               "PROFILO: massimo 60 parole in seconda persona rivolta a te stessa (es. «È uno che scherza sempre, gioca a…, con te è…; con lui funziona…»): "
               "chi è se lo dice, carattere, interessi, come tratta te, cosa gli piace sentirsi dire e cosa no.\n"
               "TONO: una parola tra affettuoso, scherzoso, provocatore, ostile, neutro (come tratta te, Alisa).")
    utente = (f"Persona: «{nick}» (sentita {d.get('n', 0)} volte).\n"
              + (f"Appunti precedenti: {d['profilo']}\n" if d.get("profilo") else "")
              + "Sue frasi recenti:\n- " + "\n- ".join(d["frasi"][-25:])
              + ("\n\nConversazione recente nella stanza (per capire il contesto):\n" + "\n".join(conversazione[-12:]) if conversazione else ""))
    return [{"role": "system", "content": sistema}, {"role": "user", "content": utente}]


def salva_profilo(nick: str, risposta: str):
    import re
    m = re.search(r"PROFILO:\s*(.+?)(?:\n\s*TONO:|$)", risposta or "", re.S | re.I)
    tono = re.search(r"TONO:\s*(\w+)", risposta or "", re.I)
    if not m:
        return
    profilo = " ".join(m.group(1).split())[:500]
    with _lock:
        d = _leggi()
        e = d.get(nick)
        if e is None:
            return
        e["profilo"] = profilo
        if tono and tono.group(1).lower() in TONI:
            e["tono"] = tono.group(1).lower()
        e["da_profilo"] = 0
        e["agg"] = time.time()
        _scrivi(d)
    log.info("Persone: profilo di %s aggiornato (tono %s)", nick, e.get("tono"))


def _da_quanto(ts: float) -> str:
    s = time.time() - ts
    if s < 3600:
        return "poco fa"
    if s < 86400:
        return "oggi"
    g = int(s // 86400)
    return "ieri" if g == 1 else f"{g} giorni fa"


def blocco(nick: str) -> str:
    """Due righe su chi sta parlando: com'è, che rapporto avete, come comportarti. Vuoto se non lo conosce."""
    e = _leggi().get((nick or "").strip())
    if not e:
        return (f"«{nick}» non l'hai mai sentito prima: è la prima volta che ci parli. Sii curiosa, accoglilo col tuo carattere e cerca di capire chi è."
                if nick else "")
    n = e.get("n", 0)
    righe = []
    if n <= 3:
        righe.append(f"Con «{nick}» hai parlato pochissimo finora: conoscilo, fagli una domanda su di lui ogni tanto.")
    else:
        righe.append(f"«{nick}» lo conosci: l'hai sentito {n} volte" + (f", la prima {_da_quanto(e['primo'])}" if e.get("primo") else "") + ".")
    if e.get("profilo"):
        righe.append("I tuoi appunti su di lui/lei: " + e["profilo"])
    tono = e.get("tono", "neutro")
    if tono in TONI and (e.get("profilo") or tono != "neutro"):
        righe.append(f"Rapporto: {tono}, {TONI[tono]}.")
    return "CHI HAI DAVANTI. " + " ".join(righe)


def tutte() -> dict:
    return _leggi()
