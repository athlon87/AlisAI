"""Modalità «senza filtri»: solo conversazione con un modello locale con meno rifiuti.

Garanzie, tutte in questo percorso (la richiesta non passa mai da Brain):
- si accende solo con il token del proprietario (POST /api/senzafiltri) e vale solo per la finestra che presenta la chiave ricevuta;
  mai Discord, Telegram, dispositivi vocali, ospiti o altri utenti;
- niente strumenti, niente cloud, niente cronologia salvata, niente ricordi o apprendimento: la conversazione sta solo in memoria;
- si spegne da sola dopo un'ora e a ogni riavvio;
- se la finestra crede di essere ancora accesa ma non lo è più, il messaggio viene rifiutato, non girato all'Alisa normale.
"""
import hmac
import logging
import re
import secrets
import threading
import time

import requests

log = logging.getLogger("alisai.senzafiltri")

DURATA_S = 3600
CONTESTO = 8192
SCAMBI = 12   # quanti messaggi recenti restano nel contesto
RX_MODELLO = re.compile(r"(?i)abliterat|uncensor|heretic")
SISTEMA = ("Sei Alisa e stai parlando in privato con il proprietario. Rispondi in italiano, in modo diretto, senza prediche. "
           "Qui puoi solo conversare: non hai strumenti, non controlli la casa, non leggi file, ricordi, sensori o internet e non mandi messaggi. "
           "Non dire mai di aver fatto o controllato qualcosa; se non sai una cosa, dillo.")

_blocco = threading.Lock()
_stato: dict = {}   # chiave, modello, fino, storia, timer — solo in memoria


def modelli(core) -> list[str]:
    """I modelli senza filtri installati sull'Ollama del motore principale."""
    try:
        r = requests.get(f"{core.server_ollama.url}/api/tags", timeout=5)
        nomi = [m.get("name", "") for m in r.json().get("models", [])]
    except (requests.RequestException, ValueError):
        return []
    scelti = core.cfg.get_path("cervello.modelli_senza_filtri", []) or []
    return sorted((n for n in nomi if RX_MODELLO.search(n) or n in scelti), key=str.lower)


def stato(core, chiave: str = "") -> dict:
    with _blocco:
        attivo = bool(_stato) and time.time() < _stato["fino"]
        mio = attivo and bool(chiave) and hmac.compare_digest(chiave, _stato["chiave"])
        return {"attivo": attivo, "mio": mio, "modello": _stato.get("modello", "") if mio else "",
                "resta_s": int(_stato["fino"] - time.time()) if mio else 0, "modelli": modelli(core)}


def accendi(core, modello: str) -> dict:
    disponibili = modelli(core)
    if modello not in disponibili:
        raise ValueError("Quel modello non è tra quelli senza filtri installati.")
    spegni(core, ricarica=False)
    chiave = secrets.token_urlsafe(24)
    timer = threading.Timer(DURATA_S, spegni, args=(core,))
    timer.daemon = True
    with _blocco:
        _stato.update(chiave=chiave, modello=modello, fino=time.time() + DURATA_S, storia=[], timer=timer)
    timer.start()
    log.info("senza filtri acceso per %d minuti (%s)", DURATA_S // 60, modello)
    return {"chiave": chiave, "modello": modello, "resta_s": DURATA_S}


def spegni(core, ricarica: bool = True) -> None:
    with _blocco:
        if not _stato:
            return
        modello, timer = _stato["modello"], _stato["timer"]
        _stato.clear()
    timer.cancel()
    log.info("senza filtri spento")
    if ricarica:
        threading.Thread(target=_ripristina, args=(core, modello), daemon=True, name="senzafiltri-fine").start()


def _ripristina(core, modello: str) -> None:
    """Libera la scheda e, se il modello normale era tenuto sempre caricato, lo rimette in memoria."""
    b = core.server_ollama
    try:
        requests.post(f"{b.url}/api/generate", json={"model": modello, "keep_alive": 0}, timeout=60)
        ka = b.tieni_fisso() if callable(getattr(b, "tieni_fisso", None)) else ""
        if ka in ("24h", "-1"):
            fisse = b.opzioni_fisse() if callable(getattr(b, "opzioni_fisse", None)) else {}
            requests.post(f"{b.url}/api/generate", json={"model": b.model, "keep_alive": ka, "options": {"num_ctx": b.num_ctx, **fisse}}, timeout=180)
    except Exception:  # noqa: BLE001
        log.warning("non riesco a rimettere il modello normale", exc_info=True)


def _avviso(c, testo: str, rid=None) -> None:
    c.send({"type": "message", "role": "system", "text": testo, "rid": rid, "final": True})


def rifiuta(c, rid=None) -> bool:
    """Per file e microfono: vengono salvati o trascritti prima di arrivare al modello, quindi da una finestra senza filtri non si accettano."""
    if not getattr(c, "senza_filtri", ""):
        return False
    _avviso(c, "In «senza filtri» si può solo scrivere. Spegnilo per usare microfono o allegati.", rid)
    c.send({"type": "state", "state": "idle", "detail": ""})
    return True


def gestisci(core, c, text: str, rid, allegati) -> bool:
    """True se il messaggio è di una finestra senza filtri (anche scaduta): in quel caso non deve andare al cervello normale."""
    chiave = getattr(c, "senza_filtri", "")
    if not chiave or getattr(c, "kind", "") != "web" or text.startswith("/"):
        return False
    with _blocco:
        valido = bool(_stato) and time.time() < _stato["fino"] and hmac.compare_digest(chiave, _stato["chiave"])
        modello = _stato.get("modello", "")
        storia = list(_stato.get("storia", []))
    if not valido:
        c.senza_filtri = ""
        c.send({"type": "senza_filtri", "on": False})
        _avviso(c, "«Senza filtri» si è spento: questo messaggio non è stato inviato a nessuno. Riscrivilo per parlare con l'Alisa normale.", rid)
        return True
    c.send({"type": "message", "role": "user", "text": text, "from": c.kind, "rid": rid, "allegati": []})
    if allegati:
        _avviso(c, "In «senza filtri» non si usano allegati.", rid)
        return True
    c.send({"type": "state", "state": "thinking", "detail": "senza filtri", "rid": rid})
    domanda = {"role": "user", "content": text}
    try:
        b = core.server_ollama
        with core.brain._lease(b.label, modello, c.user or ""):
            r = b.chat({"model": modello, "stream": False, "think": False, "keep_alive": "5m", "options": {"num_ctx": CONTESTO, "temperature": 0.7},
                        "messages": [{"role": "system", "content": SISTEMA}, *storia[-SCAMBI:], domanda]})
        risposta = re.sub(r"(?s)<think>.*?</think>", "", (r.get("message") or {}).get("content", "")).strip()
        if not risposta:
            raise RuntimeError("risposta vuota")
    except Exception as e:  # noqa: BLE001 — niente testo della conversazione nel registro
        log.warning("senza filtri: il modello non ha risposto (%s)", type(e).__name__)
        _avviso(c, "Il modello senza filtri non ha risposto. Riprova, o scegline un altro.", rid)
    else:
        with _blocco:
            if _stato and _stato["chiave"] == chiave:
                _stato["storia"] = [*storia, domanda, {"role": "assistant", "content": risposta}][-SCAMBI:]
        c.send({"type": "message", "role": "alisai", "text": risposta, "rid": rid, "final": True, "speak": False, "claude": False})
    c.send({"type": "state", "state": "idle", "detail": ""})
    return True
