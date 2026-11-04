"""Diario di AlisAI: cosa è successo, perché e cosa fare, in italiano semplice.

Raccoglie da solo i warning/errori del `logging` (handler sulla radice, nessun modulo da toccare), li traduce con una
tabella «errore tecnico → causa e rimedio», toglie le ripetizioni e li salva in `dati/diario.jsonl` (con tetto di
dimensione e rotazione). PRIVACY: ogni testo passa da `privacy.proteggi` + un filtro per chiavi e numeri; del dettaglio
tecnico si tengono solo tipo d'errore, messaggio breve oscurato e «file:riga funzione» (mai righe di codice né variabili).
Il diario non esce mai dal computer: lo legge solo il proprietario (pagina Diario, /diario, copia già oscurata).

GLI AVVISI (core.alert) portano testo libero, anche i promemoria dell'utente: del loro testo si tiene SOLO il genere, scelto da
una lista chiusa, con una frase fissa e una gravità per genere. Un promemoria è sempre «info» e il suo testo non viene mai salvato.
Accanto agli eventi c'è uno STORICO di soli conteggi per tipo (`dati/diario_conti.json`): ultime 48 ore per ora, ultimi 30 giorni
per giorno; i tipi sono codici fissi scritti nel programma. `per_pacchetto` e `conteggi` sono ciò che può entrare in una segnalazione.
"""
import atexit
import json
import logging
import os
import re
import threading
import time
import traceback
import unicodedata
import uuid
from pathlib import Path

from alisai.config import DATA

FILE = DATA / "diario.jsonl"
TETTO = 1_500_000          # byte: oltre, il file vecchio diventa diario.jsonl.1 e se ne riparte portando gli ultimi eventi
TENUTI = 400               # eventi che restano dopo la rotazione
MAX_MEM = 1500             # eventi tenuti in memoria
FINESTRA_DEDUPE = 12 * 3600
GRAVITA = ("info", "attenzione", "errore", "grave")
IGNORA = ("alisai.diario", "alisai.salute")

_lock = threading.RLock()
_eventi: dict[str, dict] = {}        # id -> evento
_per_chiave: dict[str, str] = {}     # chiave di deduplica -> id
_ultima_scrittura: dict[str, float] = {}
_core = None
_avvisi_grave: list[float] = []
FILE_CONTI = DATA / "diario_conti.json"
ORE_TENUTE, GIORNI_TENUTI = 48, 30
MAX_TIPI = 40              # tipi diversi per ogni ora o giorno; gli altri finiscono insieme in «altri»
TETTO_CONTI = 64_000       # byte: oltre, si tolgono le ore più vecchie
TIPI_PRIVATI = ("avviso.promemoria", "avviso.sentinella")   # quanto si usano promemoria e sentinelle non riguarda chi riceve le segnalazioni
_conti: dict | None = None
_conti_salvati = [0.0, False]   # ultima scrittura, modifiche da salvare
_tl = threading.local()

# ---- oscuramento -------------------------------------------------------------------------------------------------
_RX_CHIAVE = re.compile(r"\b(?:bot)?\d{6,}:[\w-]{20,}\b|\b[A-Za-z0-9_\-]{28,}\b|\bsk-[\w-]{10,}\b|\beyJ[\w-]{10,}\.[\w.-]+")
_RX_URL_Q = re.compile(r"(https?://[^\s?#]+)[?#]\S*")
_RX_NUM = re.compile(r"\d{5,}")
_RX_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_RX_PERCORSO = re.compile(r"(?:[A-Za-z]:\\Users\\[^\\\s]+|/home/[^/\s]+|/Users/[^/\s]+)")


def pulisci(testo: str, forte: bool = False) -> str:
    """Toglie dati personali e segreti da un testo. `forte` oscura anche ogni numero lungo e gli indirizzi di rete."""
    t = _RX_CHIAVE.sub("[chiave]", str(testo or ""))   # prima le chiavi intere, poi il resto
    try:
        from alisai import privacy
        t = privacy.proteggi(t, "diario", registra_uscita=False)[0]
    except Exception:  # noqa: BLE001
        pass
    t = _RX_URL_Q.sub(r"\1?…", t)
    t = _RX_CHIAVE.sub("[chiave]", t)
    t = _RX_PERCORSO.sub("[utente]", t)
    if forte:
        t = _RX_IP.sub("[indirizzo]", t)
        t = _RX_NUM.sub("[numero]", t)
    return t


# ---- tabella «errore tecnico → causa e rimedio» ------------------------------------------------------------------
# (regex sul testo del log, componente o None = dal nome del modulo, gravità o None = dal livello,
#  cosa è successo, perché probabilmente, cosa fare)
REGOLE = [
    # log che citano testi (risposte del modello, nomi di file): qui resta solo la frase fissa
    (r"auto-correzione loop", "Motori IA", "attenzione",
     "Il motore IA ha dato una risposta vuota o ripetuta: è stata scartata e rifatta.", "Il modello ha risposto con poche parole o ha ripetuto la risposta di prima.",
     "Se succede spesso prova un altro modello in Impostazioni → Modelli."),
    (r"testo non estraibile", "Mente e memoria", "attenzione",
     "Non sono riuscita a leggere il testo di un documento.", "Il file è rovinato, protetto o in un formato non supportato.", "Prova a salvarlo in un altro formato."),
    # operazioni normali che il codice registra come WARNING: nel diario sono solo informazioni, senza nomi di stanze o persone
    (r"discord.*(?:connesso come|(?:entrat[ao]|uscit[ao]|esco|entro).{0,12}stanza|stanza vocale)", "Discord", "info",
     "Discord: il bot si è collegato o ha cambiato stanza vocale.", "", ""),
    (r"modalit[àa] .*(?:accesa|spenta|livello \d)", "Server", "info",
     "Una modalità di AlisAI è stata cambiata dai comandi.", "", ""),
    (r"client disconnesso|ConnectionClosed|WebSocketDisconnect|client.*(?:chiuso|disconnect)", "Client PC", "attenzione",
     "Il PC o l'app si è scollegato mentre AlisAI lavorava.",
     "Il PC è spento, in sospensione, ha perso la rete, oppure AlisAI è stata chiusa sul PC.",
     "Riapri AlisAI dal collegamento sul Desktop del PC e controlla che il PC sia acceso e in rete."),
    (r"(?:11435|ollama.*cpu|xeon).*(?:refused|timed out|Max retries|non risponde)|(?:refused|timed out|Max retries).*(?:11435)", "Ollama Xeon", None,
     "Il motore IA sul processore del server (Xeon) non risponde.",
     "Il contenitore «ollama-cpu» è fermo o si sta riavviando.",
     "Su Unraid, scheda Docker: avvia il contenitore ollama-cpu (o riavvia AlisAI)."),
    (r"(?:11434).*(?:refused|timed out|Max retries|non risponde)|ollama.*server.*(?:refused|non risponde)", "Ollama server", None,
     "Il motore IA della scheda video del server (1050 Ti) non risponde.",
     "Il contenitore «ollama» è fermo, si sta avviando o la scheda è occupata.",
     "Su Unraid, scheda Docker: avvia il contenitore ollama; se è già acceso aspetta un minuto e riprova."),
    (r"agente[ _]gpu|ollama.*\bpc\b|4070|3080", "Ollama PC", "attenzione",
     "Il motore IA sul PC non ha risposto.",
     "Il PC è occupato (gioco, schermo condiviso), Ollama sul PC è chiuso o il programma sul PC è vecchio.",
     "Riapri AlisAI sul PC. Se gioca, le risposte passano al server: è normale."),
    (r"model .*not found|try pulling it first|modello .*(?:non (?:è )?(?:installato|trovato|presente))", "Motori IA", "errore",
     "Il modello scelto non è installato su quel motore.",
     "È stato cambiato modello ma non è stato ancora scaricato.",
     "Apri Impostazioni → Modelli e scaricalo, oppure scegli un modello già installato."),
    (r"Ollama 400|Bad Request.*ollama", "Motori IA", "attenzione",
     "Ollama ha rifiutato una richiesta.", "La richiesta era troppo lunga o con opzioni non supportate dal modello.",
     "Di solito si risolve da solo (AlisAI riprova più corta). Se si ripete abbassa il «contesto» in Impostazioni → Modelli."),
    (r"Improper token|LoginFailure|discord.*(?:401|unauthorized|token)", "Discord", "errore",
     "Discord ha rifiutato il token del bot.",
     "Il token è sbagliato, è stato rigenerato dal sito Discord o è scaduto.",
     "Copia il token nuovo dal portale sviluppatori Discord in Impostazioni → Canali → Discord (aspetta 10 minuti tra i tentativi)."),
    (r"discord.*(?:privileged|intents)|PrivilegedIntentsRequired", "Discord", "errore",
     "Discord non permette al bot di leggere i messaggi.", "Mancano le «intents» del bot nel portale Discord.",
     "Nel portale sviluppatori attiva «Message Content Intent» e «Server Members Intent»."),
    (r"telegram.*(?:401|unauthorized|not found)|api\.telegram\.org.*(?:401|404)", "Telegram", "errore",
     "Telegram non riconosce il token del bot.", "Il token è stato cambiato o copiato male.",
     "Copia di nuovo il token da @BotFather in Impostazioni → Canali → Telegram e premi SALVA."),
    (r"telegram.*(?:409|conflict)|terminated by other getUpdates", "Telegram", "attenzione",
     "Telegram dice che il bot è già in uso altrove.", "Un altro programma usa lo stesso bot.",
     "Spegni l'altra copia di AlisAI che usa lo stesso bot."),
    (r"not logged in|please run .?claude.?login|claude.*(?:login|accesso).*(?:scadut|expired|richiesto)|auth.*expired|oauth.*(?:expired|invalid)", "Claude", "errore",
     "Claude non è più collegato al tuo abbonamento.", "Il login è scaduto o è stato annullato.",
     "Rifai il login come in server/CLAUDE_ABBONAMENTO.md («claude auth login» nel contenitore)."),
    (r"usage limit|rate.?limit|limite d.uso|credit balance|overloaded|\b429\b|\b529\b", "Claude", "attenzione",
     "Claude ha raggiunto un limite o è sovraccarico.", "Troppe richieste in poco tempo o finito il limite del piano.",
     "Aspetta un po': AlisAI risponde con i motori locali nel frattempo."),
    (r"anthropic.*(?:401|invalid x-api-key|authentication)|invalid x-api-key", "Claude", "errore",
     "Claude ha rifiutato la chiave API.", "La chiave è sbagliata, scaduta o senza credito.",
     "Controlla la chiave in Impostazioni → Claude e servizi esterni."),
    (r"No space left|Errno 28|disk full|disco pieno|database or disk is full", "Server", "grave",
     "Il disco è pieno: AlisAI non riesce più a salvare.", "Lo spazio su disco è finito.",
     "Libera spazio (log, download, vecchi modelli Ollama) e riavvia AlisAI."),
    (r"database is locked|disk I/O error|database disk image is malformed", "Mente e memoria", "errore",
     "Il database della memoria non è accessibile.", "Due operazioni insieme, oppure un file danneggiato.",
     "Di solito passa da solo. Se continua riavvia AlisAI; i dati hanno copie di sicurezza in dati/."),
    (r"home.?assistant|HA_TOKEN|:8123|/api/states|homeassistant", "Home Assistant", "errore",
     "Non riesco a parlare con Home Assistant.", "La VM Home Assistant è spenta, cambiata di indirizzo o il token non vale più.",
     "Controlla su Unraid che la VM sia accesa; se il token è nuovo aggiornalo in Impostazioni → Casa."),
    (r"n8n", "n8n", "attenzione",
     "Non riesco a parlare con n8n.", "Il contenitore n8n è fermo o l'indirizzo è cambiato.",
     "Avvia n8n su Unraid (server/N8N.md) e controlla l'indirizzo in Impostazioni → n8n."),
    (r"IMAP|imaplib|gmail", "Sentinelle", "attenzione",
     "Non riesco a leggere le mail importanti.", "La password per app di Gmail è cambiata o la rete è caduta.",
     "Rigenera la «password per app» Google e aggiornala in Impostazioni → Sentinelle."),
    (r"tomtom|open-?meteo|sentinella", "Sentinelle", "attenzione",
     "Una sentinella non è riuscita a fare il suo controllo.", "Il servizio esterno non ha risposto o manca una chiave.",
     "Dalla pagina FLUSSI premi «PROVA ORA» sulla sentinella per vedere il motivo."),
    (r"\bNAS\b|/archivio|mnt/user", "NAS", "attenzione",
     "Non riesco a leggere i file del NAS.", "La cartella condivisa non è collegata o l'indice si sta rifacendo.",
     "Controlla su Unraid che la condivisione sia attiva; l'indice si rifà da solo ogni 12 ore."),
    (r"whisper|kokoro|piper|\btts\b|xtts|clone_worker|edge-tts|\bsapi\b", "Voce", "attenzione",
     "La voce non ha funzionato.", "Il motore vocale si sta avviando, è occupato o manca un file del modello.",
     "Riprova tra poco; se resta così controlla Voice Studio nelle Impostazioni."),
    (r"Name or service not known|getaddrinfo|Temporary failure in name resolution|Network is unreachable|No route to host|nodename nor servname|Errno 11001|Errno -2\b", "Rete", "attenzione",
     "Manca la connessione a internet o a un altro apparecchio.", "La rete è caduta, il DNS non risponde o l'apparecchio è spento.",
     "Controlla il router; quasi sempre torna da solo."),
    (r"ConnectTimeout|ReadTimeout|timed out|TimeoutError|Max retries exceeded|ConnectionError|Connection refused|Errno 111", "Rete", "attenzione",
     "Un servizio non ha risposto in tempo.", "Il servizio è spento, lento o irraggiungibile.",
     "Aspetta un minuto e riprova; se si ripete controlla che l'apparecchio sia acceso."),
    (r"\bSSL\b|certificate|CERTIFICATE_VERIFY", "Rete", "attenzione",
     "Il collegamento sicuro (HTTPS) non è riuscito.", "Data/ora sbagliata o certificato scaduto.",
     "Controlla l'ora del server e del PC."),
    (r"Permission denied|PermissionError|Errno 13|Read-only file system|Errno 30", "Server", "errore",
     "AlisAI non ha il permesso di scrivere o leggere un file.", "Cartella protetta o montata in sola lettura.",
     "Controlla i permessi della cartella indicata nel dettaglio tecnico."),
    (r"MemoryError|CUDA out of memory|out of memory|\bOOM\b", "Server", "errore",
     "Memoria esaurita.", "Il modello o l'operazione era troppo grande per la RAM/scheda video.",
     "Scegli un modello più piccolo (Impostazioni → Modelli → profilo RISPARMIO)."),
    (r"claude -p rc=", "Claude", "attenzione",   # ultima: le cause note qui sopra (login, limiti) hanno la precedenza
     "Claude non ha completato una richiesta.", "Il programma di Claude è uscito con un errore.", "Riprova; se si ripete controlla il collegamento in Impostazioni → Claude e servizi esterni."),
]
_REGOLE = [(re.compile(r, re.I), c, g, a, b, d) for r, c, g, a, b, d in REGOLE]

_COMP_MODULO = (
    ("telegram", "Telegram"), ("discord", "Discord"), ("voice", "Voce"), ("voce", "Voce"), ("clone", "Voce"),
    ("memory", "Mente e memoria"), ("mente", "Mente e memoria"), ("conversazioni", "Mente e memoria"), ("rebrain", "Mente e memoria"),
    ("nas", "NAS"), ("filenas", "NAS"), ("archivio", "NAS"), ("cloud", "Claude"), ("sentinelle", "Sentinelle"),
    ("n8n", "n8n"), ("casa", "Home Assistant"), ("privacy", "Privacy"), ("agente", "Client PC"), ("client", "Client PC"),
    ("brain", "Motori IA"), ("ollama", "Motori IA"), ("modelli", "Motori IA"), ("governor", "Motori IA"),
    ("comandi", "Server"), ("server", "Server"), ("core", "Server"), ("uvicorn", "Server"),
)
COMPONENTI = ["Server", "Client PC", "APK", "Ollama PC", "Ollama server", "Ollama Xeon", "Motori IA", "Claude", "Telegram", "Discord",
              "Voce", "Mente e memoria", "NAS", "Home Assistant", "n8n", "Sentinelle", "Privacy", "Rete"]


def _comp_da_logger(nome: str) -> str:
    n = nome.lower()
    for k, c in _COMP_MODULO:
        if k in n:
            return c
    return "Server"


def _slug(testo: str) -> str:
    """Testo scritto nel programma → codice stabile di sole lettere minuscole, cifre e trattini bassi."""
    t = unicodedata.normalize("NFKD", str(testo)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40]


_PERCHE_VECCHIO = "Lo ha rilevato il controllo automatico del server."   # versioni vecchie: l'evento conteneva il testo dell'avviso
_P_AVVISO = "Controllo automatico: del messaggio si conserva solo il genere, non il testo."
_R_AVVISO = "Controlla Unraid; l'avviso è già arrivato anche su Telegram."
_R_RICEVUTO = "L'avviso è già arrivato dove doveva."
# Generi di avviso, nell'ordine in cui si provano e sempre dall'inizio del testo: (genere, regex, gravità, frase fissa, rimedio).
# Il promemoria viene prima: quello che ha scritto l'utente non può farlo passare per un guasto.
_AVVISI = [(g, re.compile(r, re.I), gr, c, m) for g, r, gr, c, m in (
    ("promemoria", r"promemoria\b", "info", "È scattato un promemoria.", ""),
    ("sentinella", r"[^\w\s]", "info", "Una sentinella ha mandato un avviso.", _R_RICEVUTO),   # le sentinelle scrivono «icona testo»
    ("disco_stato", r"disco\b.*\bin stato\b", "grave", "Un disco è in uno stato anomalo.", _R_AVVISO),
    ("disco_temp", r"il disco\b.*\bgradi\b", "attenzione", "Un disco è troppo caldo.", _R_AVVISO),
    ("disco_errori", r"il disco\b.*\berrori\b", "errore", "Un disco segnala errori.", _R_AVVISO),
    ("array", r"l.array\b", "grave", "L'array dei dischi non è avviato.", _R_AVVISO),
    ("container", r"il container\b", "attenzione", "Un contenitore si è fermato.", _R_AVVISO),
    ("server_dischi", r"unraid\s*:.*(?:smart|\becc\b|reallocat|uncorrect|pending)", "errore", "Il server segnala un possibile problema a un disco.", _R_AVVISO),
    ("server_notifica", r"unraid\s*:", "attenzione", "Il server ha mandato una notifica importante.", _R_AVVISO),
    ("ha_dispositivo", r"home assistant ha trovato", "info", "Home Assistant ha trovato un dispositivo nuovo.", ""),
    ("rilancio", r"(?:" + "|".join(re.escape(c) for c in COMPONENTI) + r")\s*:", "info", "Un evento grave del diario è stato inoltrato.", ""),   # l'evento vero è già nel diario
)]


def _traduci_avviso(corpo: str) -> dict:
    """Un AVVISO diventa il suo genere: il testo serve solo a sceglierlo e non viene conservato."""
    corpo = (corpo or "").strip()
    for genere, rx, gr, cosa, rimedio in _AVVISI:
        if rx.match(corpo):
            break
    else:
        genere, gr, cosa, rimedio = "altro", "attenzione", "È arrivato un avviso di un genere che non conosco.", _R_RICEVUTO
    return {"comp": "Server", "gr": gr, "cosa": cosa, "perche": _P_AVVISO, "rimedio": rimedio, "noto": True, "alert": False,
            "tipo": "avviso." + genere, "chiave": "avviso|" + genere}


def traduci(logger: str, testo: str, livello: int = logging.WARNING) -> dict:
    """Traduce un errore tecnico. Se non lo conosce restituisce il messaggio originale (già oscurato).
    Gli AVVISO non conservano mai il loro testo: restano genere, frase fissa e gravità del genere."""
    grav = {logging.WARNING: "attenzione", logging.ERROR: "errore"}.get(livello, "grave" if livello >= logging.CRITICAL else "attenzione")
    if "AVVISO:" in testo:   # problema del monitor, sentinella o promemoria: già consegnato da core.alert()
        return _traduci_avviso(testo.split("AVVISO:", 1)[1])
    for rx, comp, g, cosa, perche, rimedio in _REGOLE:
        if rx.search(logger + " " + testo):
            c = comp or _comp_da_logger(logger)
            return {"comp": c, "gr": g or grav, "cosa": cosa, "perche": perche, "rimedio": rimedio,
                    "noto": True, "alert": g == "grave", "tipo": _slug(c) + "." + _slug(cosa)}
    return {"comp": _comp_da_logger(logger), "gr": grav, "cosa": pulisci(testo)[:200] or "Problema non descritto.",
            "perche": "Non è un caso che conosco: il testo qui sopra è il messaggio originale.", "rimedio": "Se si ripete, usa «Copia per assistenza».",
            "noto": False, "alert": False, "tipo": "ignoto." + _slug(_comp_da_logger(logger))}


def _dettaglio(r: logging.LogRecord) -> str:
    """Solo tipo, messaggio breve oscurato e dove (file:riga funzione). Mai righe di codice né valori di variabili."""
    if not r.exc_info or not r.exc_info[0]:
        return ""
    tipo, val, tb = r.exc_info
    righe = [f"{tipo.__name__}: {pulisci(str(val))[:200]}"]
    try:
        for f in traceback.extract_tb(tb)[-6:]:
            righe.append(f"  {os.path.basename(f.filename)}:{f.lineno} in {f.name}")
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(righe)


# ---- archivio ----------------------------------------------------------------------------------------------------
def _sana_evento(e: dict) -> bool:
    """Le versioni vecchie salvavano il testo degli avvisi (promemoria compresi): resta solo il genere. True se è cambiato."""
    if e.get("tipo") or e.get("perche") != _PERCHE_VECCHIO:
        return False
    t = _traduci_avviso(e.get("cosa", ""))
    e.update(gr=t["gr"], cosa=t["cosa"], perche=t["perche"], rimedio=t["rimedio"], tipo=t["tipo"], noto=True, k=t["chiave"], tec="")
    return True


def _sana_file(p):
    """Toglie dal file (e dal suo backup) i testi degli avvisi scritti dalle versioni vecchie; il resto non cambia."""
    try:
        if not p.exists():
            return
        testo = p.read_text(encoding="utf-8", errors="replace")
        if _PERCHE_VECCHIO not in testo:
            return
        righe = []
        for riga in testo.splitlines():
            try:
                e = json.loads(riga)
            except ValueError:
                continue
            _sana_evento(e)
            righe.append(json.dumps(e, ensure_ascii=False))
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text("\n".join(righe) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def _carica():
    with _lock:
        if _eventi or not FILE.exists():
            return
        _sana_file(FILE)
        _sana_file(FILE.with_suffix(".jsonl.1"))
        try:
            for riga in FILE.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    e = json.loads(riga)
                except ValueError:
                    continue
                if "cosa" in e:
                    _sana_evento(e)
                    _eventi[e["id"]] = e
                elif e.get("id") in _eventi:
                    _eventi[e["id"]].update(n=e.get("n", 1), ultima=e.get("ultima", 0))
        except OSError:
            return
        for e in _eventi.values():
            _per_chiave[e.get("k", "")] = e["id"]


def _scrivi(obj: dict):
    try:
        if FILE.exists() and FILE.stat().st_size > TETTO:
            _ruota()
        with FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _ruota():
    """Il file pieno diventa .1 (l'unico backup) e si riparte portando con sé gli ultimi eventi."""
    try:
        os.replace(FILE, FILE.with_suffix(".jsonl.1"))
    except OSError:
        return
    ultimi = sorted(_eventi.values(), key=lambda e: e["ultima"])[-TENUTI:]
    _eventi.clear()
    _per_chiave.clear()
    try:
        with FILE.open("w", encoding="utf-8") as f:
            for e in ultimi:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
                _eventi[e["id"]] = e
                _per_chiave[e.get("k", "")] = e["id"]
    except OSError:
        pass


def _conti_carica() -> dict:
    global _conti
    if _conti is None:
        try:
            d = json.loads(FILE_CONTI.read_text(encoding="utf-8"))
            _conti = {k: d[k] if isinstance(d.get(k), dict) else {} for k in ("ore", "giorni", "tipi")}
        except (OSError, ValueError, AttributeError):
            _conti = {"ore": {}, "giorni": {}, "tipi": {}}
    return _conti


def _conti_pota(c: dict, ora: float):
    """La rotazione dello storico: ore e giorni vecchi spariscono, e con loro i tipi non più usati."""
    for chiave, passo, tenuti in (("ore", 3600, ORE_TENUTE), ("giorni", 86400, GIORNI_TENUTI)):
        da = ora - passo * tenuti
        c[chiave] = {k: v for k, v in c[chiave].items() if k.isdigit() and int(k) >= da}
    usati = {t for gruppo in ("ore", "giorni") for b in c[gruppo].values() for t in b}
    c["tipi"] = {k: v for k, v in c["tipi"].items() if k in usati}


def _conti_salva(forza: bool = False):
    """Al massimo una scrittura al minuto: nessun lavoro quando non succede niente."""
    ora = time.time()
    with _lock:
        if _conti is None or not _conti_salvati[1] or (not forza and ora - _conti_salvati[0] < 60):
            return
        _conti_pota(_conti, ora)
        testo = json.dumps(_conti, ensure_ascii=False, separators=(",", ":"))
        while len(testo.encode("utf-8")) > TETTO_CONTI and (_conti["ore"] or _conti["giorni"]):   # prima le ore, poi i giorni: i più vecchi
            gruppo = _conti["ore"] or _conti["giorni"]
            gruppo.pop(min(gruppo, key=int))
            _conti_pota(_conti, ora)
            testo = json.dumps(_conti, ensure_ascii=False, separators=(",", ":"))
        _conti_salvati[:] = [ora, False]
        try:
            tmp = FILE_CONTI.with_name(FILE_CONTI.name + ".tmp")
            tmp.write_text(testo, encoding="utf-8")
            os.replace(tmp, FILE_CONTI)
        except OSError:
            pass


def _conta(tipo: str, gr: str, comp: str, nome: str, ora: float):
    """Una occorrenza in più di quel tipo, nella sua ora e nel suo giorno."""
    with _lock:
        c = _conti_carica()
        for gruppo, passo in (("ore", 3600), ("giorni", 86400)):
            b = c[gruppo].setdefault(str(int(ora // passo) * passo), {})
            t = tipo if tipo in b or len(b) < MAX_TIPI else "altri"
            b[t] = b.get(t, 0) + 1
        meta = c["tipi"].setdefault(tipo, {"gr": gr, "comp": comp, "nome": nome})
        if GRAVITA.index(gr) > GRAVITA.index(meta.get("gr", "info")):
            meta["gr"] = gr
        _conti_salvati[1] = True
    _conti_salva()


def registra(comp: str, gr: str, cosa: str, perche: str = "", rimedio: str = "", tec: str = "", chiave: str = "", alert: bool = False,
             tipo: str = "", noto: bool = False) -> dict | None:
    """Aggiunge un evento (o aumenta il contatore di quello uguale già visto di recente). `tipo` è un codice fisso per i conteggi;
    `noto` dice che `cosa` è una frase scritta nel programma e non un testo arrivato da fuori."""
    if gr not in GRAVITA:
        gr = "attenzione"
    cosa = pulisci(cosa)[:260]
    chiave = chiave or f"{comp}|{re.sub(r'[0-9]+', '#', cosa)[:120]}"
    ora = time.time()
    nuovo = False
    tipo = tipo or "ignoto." + _slug(comp)
    with _lock:
        _carica()
        _conta(tipo, gr, comp, cosa[:90] if noto else "Messaggi non classificati: " + comp, ora)
        eid = _per_chiave.get(chiave)
        e = _eventi.get(eid) if eid else None
        if e and ora - e["ultima"] < FINESTRA_DEDUPE:
            e["n"] += 1
            e["ultima"] = ora
            if GRAVITA.index(gr) > GRAVITA.index(e["gr"]):
                e["gr"] = gr
            if ora - _ultima_scrittura.get(e["id"], 0) >= 30 or e["n"] in (2, 3, 5, 10, 20, 50, 100, 200, 500, 1000):   # niente raffica di righe per una ripetizione continua
                _ultima_scrittura[e["id"]] = ora
                _scrivi({"id": e["id"], "n": e["n"], "ultima": ora})
        else:
            e = {"id": uuid.uuid4().hex[:10], "t": ora, "ultima": ora, "n": 1, "gr": gr, "comp": comp, "cosa": cosa,
                 "perche": pulisci(perche)[:300], "rimedio": pulisci(rimedio)[:300], "tec": pulisci(tec)[:900], "k": chiave, "tipo": tipo, "noto": bool(noto)}
            _eventi[e["id"]] = e
            _per_chiave[chiave] = e["id"]
            _ultima_scrittura[e["id"]] = ora
            _scrivi(e)
            if len(_eventi) > MAX_MEM:
                for v in sorted(_eventi.values(), key=lambda x: x["ultima"])[:len(_eventi) - MAX_MEM]:
                    _eventi.pop(v["id"], None)
                    _per_chiave.pop(v.get("k", ""), None)
            nuovo = True
    if alert and nuovo and gr == "grave":
        _avvisa_grave(e)
    if (nuovo or e["n"] in (5, 20)) and gr in ("grave", "errore"):
        try:
            from alisai import segnala
            segnala.evento(_core, e)   # invio automatico solo se l'utente ha dato il consenso
        except Exception:  # noqa: BLE001
            pass
    return e


def _avvisa_grave(e: dict):
    """Evento grave nuovo → core.alert() (Telegram ecc.), con un tetto di 3 ogni 10 minuti e lo stesso avviso al massimo ogni 6 ore."""
    core = _core
    if core is None:
        return
    ora = time.time()
    with _lock:
        _avvisi_grave[:] = [t for t in _avvisi_grave if ora - t < 600]
        if len(_avvisi_grave) >= 3:
            return
        _avvisi_grave.append(ora)
    try:
        core.alert(f"{e['comp']}: {e['cosa']} {e['rimedio']}".strip(), key="diario-" + e["k"], every_h=6)
    except Exception:  # noqa: BLE001
        pass


class _Handler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)

    def emit(self, r: logging.LogRecord):
        if r.name.startswith(IGNORA) or getattr(_tl, "dentro", False):
            return
        _tl.dentro = True
        try:
            msg = r.getMessage()
            tec = _dettaglio(r)
            t = traduci(r.name, msg + " " + (tec.splitlines()[0] if tec else ""), r.levelno)
            registra(t["comp"], t["gr"], t["cosa"], t["perche"], t["rimedio"], tec, chiave=t.get("chiave", ""), alert=t["alert"], tipo=t["tipo"], noto=t["noto"])
        except Exception:  # noqa: BLE001
            pass
        finally:
            _tl.dentro = False


_handler = None


def avvia(core):
    """Collega il diario ai log (una volta sola) e al core per gli avvisi gravi."""
    global _core, _handler
    _core = core
    with _lock:
        _carica()
    if _handler is None:
        _handler = _Handler()
        logging.getLogger().addHandler(_handler)
        registra("Server", "info", "AlisAI è partita.", chiave="avvio|" + str(int(time.time())), tipo="server.avvio", noto=True)
        atexit.register(_conti_salva, True)
        from alisai import segnala
        segnala.installa_crash(core)
        threading.Thread(target=segnala.ciclo_aggiornamenti, args=(core,), daemon=True, name="aggiornamenti").start()


# ---- lettura -----------------------------------------------------------------------------------------------------
def eventi(gr: str = "", comp: str = "", giorni: float = 0, q: str = "", limite: int = 300) -> dict:
    with _lock:
        _carica()
        tutti = list(_eventi.values())
    da = time.time() - giorni * 86400 if giorni else 0
    ql = (q or "").strip().lower()
    soglia = GRAVITA.index(gr) if gr in GRAVITA else -1
    sel = []
    for e in tutti:
        if e["ultima"] < da:
            continue
        if soglia >= 0 and GRAVITA.index(e["gr"]) != soglia:
            continue
        if comp and e["comp"] != comp:
            continue
        if ql and ql not in f"{e['cosa']} {e['perche']} {e['rimedio']} {e['comp']} {e['tec']}".lower():
            continue
        sel.append(e)
    sel.sort(key=lambda e: e["ultima"], reverse=True)
    conta = {g: sum(1 for e in tutti if e["gr"] == g and e["ultima"] >= (time.time() - 86400)) for g in GRAVITA}
    return {"eventi": sel[:limite], "totale": len(sel), "ultime24h": conta,
            "componenti": sorted({e["comp"] for e in tutti} | set(COMPONENTI[:0]))}


def storico(ore: int = ORE_TENUTE, giorni: int = GIORNI_TENUTI) -> dict:
    """Conteggi per tipo: {"v", "ore": [{"t", "n": {tipo: quante}}], "giorni": [...], "tipi": {tipo: {"gr", "comp", "nome"}}}. `t` è l'inizio del periodo (UTC)."""
    ora = time.time()
    with _lock:
        c = json.loads(json.dumps(_conti_carica()))
    _conti_salva(True)
    out = {"v": 1, "tipi": c["tipi"]}
    for chiave, passo, quante in (("ore", 3600, ore), ("giorni", 86400, giorni)):
        da = ora - passo * quante
        out[chiave] = [{"t": int(k), "n": c[chiave][k]} for k in sorted((k for k in c[chiave] if k.isdigit()), key=int) if int(k) >= da]
    return out


_RX_TIPO = re.compile(r"[a-z0-9_.]{1,60}")


def conteggi(ore: int = 24, giorni: int = 7) -> dict:
    """Lo storico per una segnalazione: solo codici e numeri, senza frasi e senza i tipi che riguardano l'uso personale."""
    s = storico(ore, giorni)

    def buono(t):
        return bool(_RX_TIPO.fullmatch(t)) and t not in TIPI_PRIVATI

    out = {"v": 1, "tipi": {k: {"gr": v.get("gr") if v.get("gr") in GRAVITA else "info", "comp": _slug(v.get("comp", ""))}
                            for k, v in s["tipi"].items() if buono(k)}}
    for chiave in ("ore", "giorni"):
        righe = [{"t": b["t"], "n": {k: n for k, n in b["n"].items() if buono(k) and isinstance(n, int)}} for b in s[chiave]]
        out[chiave] = [b for b in righe if b["n"]]
    return out


_RX_DOVE = re.compile(r"\s+([\w.-]+\.py):\d+ in [\w<>.]+")
_RX_ERRORE = re.compile(r"([A-Za-z_][\w.]{0,60})(?::.*)?")
_file_programma: set[str] = set()
COSA_IGNOTO = "Messaggio non classificato."   # il suo testo può citare nomi e conversazioni: nel pacchetto resta solo il tipo
COSA_SALUTE = "Un componente ha cambiato stato."   # quale e come lo dice il tipo; la frase può contenere nomi di modelli scelti dall'utente


def _del_programma(nome: str) -> bool:
    """I file che non sono di AlisAI (abilità scritte dall'utente, librerie) potrebbero chiamarsi in qualunque modo."""
    if not _file_programma:
        _file_programma.update(f.name for f in Path(__file__).parent.rglob("*.py"))
    return nome in _file_programma


def _tec_ridotto(tec: str) -> str:
    """Del dettaglio tecnico: il tipo d'errore e i punti del codice di AlisAI. Mai il messaggio dell'errore."""
    righe = str(tec or "").splitlines()
    if not righe:
        return ""
    primo = _RX_ERRORE.fullmatch(righe[0])
    dove = [r for r in righe[1:] if (m := _RX_DOVE.fullmatch(r)) and _del_programma(m[1])]
    return "\n".join([primo[1] if primo else "?"] + dove)


def per_pacchetto(e: dict) -> dict:
    """Un evento nella forma che può entrare in una segnalazione: campi scelti uno a uno. Le frasi sono solo quelle scritte nel programma."""
    tipo = e.get("tipo") or "ignoto." + _slug(e["comp"])
    salute = tipo.startswith("salute.")
    frase = bool(e.get("noto")) and not salute
    return {"gr": e["gr"], "comp": e["comp"], "tipo": tipo, "cosa": pulisci(e["cosa"], True) if frase else COSA_SALUTE if salute else COSA_IGNOTO,
            "perche": pulisci(e["perche"], True) if frase else "", "tec": _tec_ridotto(e.get("tec", "")), "n": e["n"], "t": int(e["ultima"])}


def _riga(e: dict, forte: bool) -> str:
    t = time.strftime("%d/%m %H:%M", time.localtime(e["ultima"]))
    ripe = f" (×{e['n']}, ultima {time.strftime('%H:%M', time.localtime(e['ultima']))})" if e["n"] > 1 else ""
    s = f"{t} [{e['gr'].upper()}] {e['comp']}: {e['cosa']}{ripe}"
    if e["perche"] and e["gr"] != "info":
        s += f"\n    Perché: {e['perche']}"
    if e["rimedio"] and e["gr"] != "info":
        s += f"\n    Rimedio: {e['rimedio']}"
    return pulisci(s, forte)


def riepilogo(giorni: float = 3, salute: list | None = None) -> str:
    """Testo per l'assistenza: eventi (≥ attenzione) e semafori, già oscurati anche da numeri e indirizzi."""
    ev = [e for e in eventi(giorni=giorni, limite=60)["eventi"] if e["gr"] != "info"]
    righe = [f"Diario AlisAI — {time.strftime('%d/%m/%Y %H:%M')} — ultimi {giorni:g} giorni"]
    if salute:
        righe.append("\nStato:")
        for s in salute:
            righe.append(f"  {ICONE.get(s['stato'], '?')} {s['nome']}: {s['motivo']}")
    righe.append("\nEventi:" if ev else "\nNessun evento da segnalare.")
    righe += [_riga(e, True) for e in ev]
    return "\n".join(righe)


ICONE = {"ok": "🟢", "attenzione": "🟡", "errore": "🔴", "spento": "⚪"}


def per_comando(n: int = 6) -> str:
    """Poche righe per /diario da Telegram e Discord."""
    ev = [e for e in eventi(limite=80)["eventi"] if e["gr"] in ("errore", "grave")][:n]
    if not ev:
        return "Nel diario non ci sono errori recenti. 👍"
    righe = []
    for e in ev:
        ripe = f" ×{e['n']}" if e["n"] > 1 else ""
        righe.append(f"{time.strftime('%d/%m %H:%M', time.localtime(e['ultima']))} {'🔴' if e['gr'] == 'grave' else '🟠'} {e['comp']}: {e['cosa']}{ripe}\n   → {e['rimedio'] or e['perche']}")
    return "Ultimi problemi:\n" + pulisci("\n".join(righe), True)


def scarica() -> str:
    """Il diario intero (già oscurato) come testo JSON lines, per salvarlo."""
    with _lock:
        _carica()
        tutti = sorted(_eventi.values(), key=lambda e: e["t"])
    return "\n".join(json.dumps(e, ensure_ascii=False) for e in tutti) + "\n"
