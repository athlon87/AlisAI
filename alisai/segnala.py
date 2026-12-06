"""Segnalazioni anonime: dal PC di chi usa AlisAI (beta portable) verso il server dello sviluppatore, solo con consenso.

Cosa parte: un pacchetto piccolo fatto di campi scelti uno a uno: versione, sistema operativo, stato dei semafori di salute (senza frasi),
eventi del diario (≥ attenzione: frase scritta nel programma oppure solo il tipo, punti del codice), diagnostica (RAM, spazio, GPU, conteggi per tipo,
esito di Palestra e Notte: solo numeri e codici), il commento scritto dall'utente. MAI conversazioni, ricordi, promemoria,
documenti, nomi, token. L'identificativo è un codice casuale creato sul PC (non legato a persona o hardware). L'utente
può vedere il pacchetto ESATTO prima dell'invio (anteprima). Consenso (segnala.consenso):
  no (predefinito) · manuale (solo col tasto) · crash (anche all'arresto anomalo/evento grave) · auto (anche errori ripetuti).
"""
import json
import logging
import platform
import threading
import time
import uuid

import requests

from alisai import diario
from alisai.config import DATA, ROOT

log = logging.getLogger("alisai.segnala")
STATO = DATA / "segnala.json"
ID_FILE = DATA / "segnala_id.txt"
CONSENSI = ("no", "manuale", "crash", "auto")
_ultimo_auto = [0.0]
_lock = threading.Lock()


def _cfg(core, chiave: str, default=""):
    return core.cfg.get_path("segnala." + chiave, default) if core is not None else default


def id_anonimo() -> str:
    try:
        if ID_FILE.exists():
            return ID_FILE.read_text(encoding="utf-8").strip()[:32]
        i = uuid.uuid4().hex[:16]
        ID_FILE.write_text(i, encoding="utf-8")
        return i
    except OSError:
        return "sconosciuto"


AUTORE, ANNO = "DannyDanno", "2026"   # sviluppatore e anno: compaiono nell'app e nella finestra nera
EMAIL = ""   # per consigli, segnalazioni o errori, finché non c'è l'invio automatico: compare in fondo all'app


def versione() -> str:
    try:
        return (ROOT / "VERSIONE.txt").read_text(encoding="utf-8-sig").strip()[:80]
    except OSError:
        return "AlisAI (server)"


def build() -> str:
    """Data della build (dal VERSIONE.txt della beta); sul server dello sviluppatore non c'è."""
    import re
    m = re.search(r"\((\d{4}-\d\d-\d\d)\)", versione())
    return m.group(1) if m else ""


def etichetta() -> dict:
    """Per l'interfaccia: «1.0 BETA» e data della build, oppure «SERVER» sul server di casa."""
    import re
    m = re.search(r"(\d+(?:\.\d+)*)\s*(beta|b)?(?![a-z])", versione(), re.I)
    if (ROOT / "VERSIONE.txt").exists() and m:
        return {"etichetta": m.group(1) + ("b" if m.group(2) else ""), "build": build(), "beta": bool(m.group(2)), "autore": AUTORE, "anno": ANNO, "email": EMAIL}
    return {"etichetta": "SERVER", "build": "", "beta": False, "autore": AUTORE, "anno": ANNO, "email": EMAIL}


AGG: dict = {"nuova": False}


def controlla_aggiornamenti(core) -> dict:
    """Chiede al server dello sviluppatore qual è l'ultima versione (una GET, non invia nulla di tuo). Avvisa una volta per versione."""
    url, chiave = str(_cfg(core, "url", "")).rstrip("/"), str(_cfg(core, "chiave", ""))
    mia = build()
    if not mia or not url.startswith(("http://", "https://")) or not chiave or not core.cfg.get_path("segnala.aggiornamenti", True):
        return AGG
    try:
        r = requests.get(url + "/api/ultima", headers={"X-AlisAI-Chiave": chiave}, timeout=10, allow_redirects=False)
        d = r.json() if r.ok else {}
    except (requests.RequestException, ValueError):
        return AGG
    ultima = str(d.get("build", ""))[:10]
    if ultima > mia:
        link = str(d.get("url", ""))[:300]
        AGG.update(nuova=True, build=ultima, etichetta=str(d.get("etichetta", ""))[:40], nota=diario.pulisci(str(d.get("nota", "")))[:400],
                   url=link if link.startswith("https://") else "")
        if stato().get("avvisata") != ultima:   # Alisa lo dice una volta sola per ogni versione
            _salva_stato(avvisata=ultima)
            try:
                core.broadcast({"type": "alert", "text": f"È uscita una nuova versione di AlisAI ({AGG['etichetta'] or ultima}). Guarda in alto: «AGGIORNAMENTO»."})
            except Exception:  # noqa: BLE001
                pass
    else:
        AGG.update(nuova=False)
    return AGG


def ciclo_aggiornamenti(core):
    if core.stop.wait(90):
        return
    while True:
        try:
            controlla_aggiornamenti(core)
        except Exception:  # noqa: BLE001
            log.debug("controllo aggiornamenti", exc_info=True)
        if core.stop.wait(6 * 3600):
            return


def pacchetto(core, motivo: str = "manuale", commento: str = "") -> dict:
    """Il pacchetto esatto che verrebbe inviato (serve anche per l'anteprima)."""
    from alisai import salute
    ev = [e for e in diario.eventi(giorni=3, limite=40)["eventi"] if e["gr"] != "info"]
    modalita = str(core.cfg.get_path("cervello.modalita", ""))
    return {
        "v": 1, "id": id_anonimo(), "versione": versione(), "motivo": motivo, "ora": int(time.time()),
        "sistema": f"{platform.system()} {platform.release()} · Python {platform.python_version()}",
        "modalita": modalita if modalita in ("ibrido", "locale", "claude") else "", "un_solo_pc": bool(getattr(core, "standalone", False)),
        "commento": diario.pulisci(commento)[:1500],
        "salute": [{"id": s["id"], "stato": s["stato"]} for s in salute.stato(core)],   # il motivo può contenere nomi di modelli scelti dall'utente
        "eventi": [diario.per_pacchetto(e) for e in ev],
        "diagnostica": salute.diagnostica(core),
    }


def _salva_stato(**kw):
    try:
        d = json.loads(STATO.read_text(encoding="utf-8")) if STATO.exists() else {}
        d.update(kw)
        STATO.write_text(json.dumps(d), encoding="utf-8")
    except (OSError, ValueError):
        pass


def stato() -> dict:
    try:
        return json.loads(STATO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def invia(core, motivo: str = "manuale", commento: str = "", timeout: float = 15) -> tuple[bool, str]:
    url, chiave = str(_cfg(core, "url", "")).rstrip("/"), str(_cfg(core, "chiave", ""))
    if not url.startswith(("http://", "https://")) or not chiave:
        return False, "Manca l'indirizzo del server di segnalazione (o la chiave): chiedi a chi ti ha dato AlisAI."
    try:
        r = requests.post(url + "/api/segnalazioni", json=pacchetto(core, motivo, commento), headers={"X-AlisAI-Chiave": chiave},
                          timeout=timeout, allow_redirects=False)
    except requests.RequestException:
        _salva_stato(errore=int(time.time()))
        return False, "Non riesco a raggiungere il server di segnalazione: riprova più tardi."
    if r.status_code == 429:
        return False, "Hai già inviato molte segnalazioni: riprova tra un po'."
    if not r.ok:
        _salva_stato(errore=int(time.time()))
        return False, f"Il server ha rifiutato la segnalazione (codice {r.status_code})."
    _salva_stato(ultimo=int(time.time()), motivo=motivo)
    return True, "Segnalazione inviata. Grazie!"


def evento(core, e: dict):
    """Chiamata dal diario per ogni evento nuovo/ripetuto: invia da sola solo se l'utente ha dato il consenso."""
    if core is None:
        return
    cons = str(_cfg(core, "consenso", "no"))
    grave = e["gr"] == "grave"
    if cons not in ("crash", "auto") or not (grave or (cons == "auto" and e["gr"] == "errore" and e["n"] in (5, 20))):
        return
    with _lock:
        if time.time() - _ultimo_auto[0] < 3600:   # al massimo una segnalazione automatica all'ora
            return
        _ultimo_auto[0] = time.time()
    threading.Thread(target=lambda: invia(core, "crash" if grave else "errori ripetuti"), daemon=True, name="segnala").start()


def installa_crash(core):
    """Un errore non gestito diventa un evento grave nel diario e (con consenso) parte subito la segnalazione."""
    import sys

    def _sync(tipo, val, tb):
        logging.getLogger("alisai.crash").critical("Errore non gestito: %s", tipo.__name__, exc_info=(tipo, val, tb))
        if str(_cfg(core, "consenso", "no")) in ("crash", "auto"):
            invia(core, "crash", timeout=5)   # in modo sincrono: il programma sta per chiudersi

    old = sys.excepthook

    def _hook(tipo, val, tb):
        try:
            _sync(tipo, val, tb)
        finally:
            old(tipo, val, tb)

    sys.excepthook = _hook
    old_t = threading.excepthook

    def _hook_t(a):
        try:
            logging.getLogger("alisai.crash").critical("Errore non gestito in un processo interno: %s", a.exc_type.__name__,
                                                       exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
        finally:
            old_t(a)

    threading.excepthook = _hook_t
