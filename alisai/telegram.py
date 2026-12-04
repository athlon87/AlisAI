"""Bot Telegram personale: parlare con Alisa da Telegram (testo, vocali, foto, documenti), farsi mandare foto e
documenti del NAS e ricevere lì avvisi e promemoria.

Sicurezza: il bot risponde SOLO alle chat collegate con "/collega CODICE" (il codice compare nella finestra
Account dell'app, diverso per ogni persona). Tutti gli altri ricevono un rifiuto. I file partono solo verso la chat
della persona che li chiede e solo se stanno nelle cartelle consentite del NAS.
"""
from __future__ import annotations

import base64
import logging
import random
import re
import threading
import time
from pathlib import Path

import requests

from alisai import servizi

log = logging.getLogger("telegram")
API = "https://api.telegram.org/bot{}/{}"
FOTO_TELEGRAM = {".jpg", ".jpeg", ".png", ".webp"}   # le altre (heic, tiff...) partono come documento
COMANDI = [("foto", "Cerca e ricevi una foto dal NAS"), ("doc", "Cerca e ricevi un documento dal NAS"),
           ("file", "Cerca qualsiasi file (foto, documenti, video)"), ("claude", "Chiedi a Claude"),
           ("instinct", "Ultra Istinto on/off"), ("restart", "Riavvia AlisAI sul server"), ("stato", "Stato di AlisAI"),
           ("ricorda", "Memorizza un fatto"), ("privacy", "Cosa è uscito dal computer"), ("rete", "Stato del router di casa"), ("aiuto", "Cosa so fare")]
AIUTO = ("Sono Alisa. Scrivimi o mandami un vocale, come con una persona.\n\n"
         "📷 /foto gatto 2023 — cerco foto sul NAS e ti faccio scegliere\n"
         "📄 /doc contratto affitto — cerco documenti\n"
         "🗂 /file caldaia — cerco qualsiasi file\n"
         "Oppure dimmelo a parole: «mandami la foto del passaporto» o «il pdf della caldaia».\n"
         "🧠 /claude domanda · /instinct on|off · /restart · /stato · /ricorda cosa · /privacy\n\n"
         "Mandami una foto o un documento e lo guardo, lo riassumo e lo ricordo. "
         "Se mi scrivi con un vocale ti rispondo anche a voce.")


def _token() -> str:
    return servizi.get("telegram").get("token", "")


def _call(metodo: str, **params):
    r = requests.post(API.format(_token(), metodo), json=params, timeout=40)
    r.raise_for_status()
    return r.json().get("result")


def codice_per(utente: str) -> str:
    """Codice di collegamento di una persona (creato al primo uso)."""
    codici = servizi.get("telegram").get("codici", {})
    for cod, u in codici.items():
        if u == utente:
            return cod
    cod = f"{random.SystemRandom().randint(0, 999999):06d}"
    codici[cod] = utente
    servizi.set_extra("telegram", "codici", codici)
    return cod


def chats() -> dict:
    return servizi.get("telegram").get("chats", {})


def _perm_tg(core, chiave: str, default: bool = True) -> bool:
    if core is None:
        return default
    from alisai.impostazioni import PREDEFINITI, _get
    v = _get(core.cfg, chiave)
    v = PREDEFINITI.get(chiave, default) if v is None else v
    return v in (True, "true", "True", 1)


def _spezza(testo: str, n: int = 3900) -> list[str]:
    """Telegram accetta ~4096 caratteri a messaggio: i testi lunghi si spezzano a capo riga."""
    parti, resto = [], (testo or "").strip() or "…"
    while len(resto) > n:
        taglio = resto.rfind("\n", 0, n)
        taglio = taglio if taglio > n // 2 else resto.rfind(" ", 0, n)
        taglio = taglio if taglio > 0 else n
        parti.append(resto[:taglio].rstrip())
        resto = resto[taglio:].lstrip()
    return parti + [resto]


def _scrivi(cid: int, testo: str, silenzioso: bool = False, **extra):
    from alisai import privacy
    testo, nascosti = privacy.maschera_riservati(testo)   # IBAN, carte, codice fiscale, password: su Telegram escono mascherati
    if nascosti:
        testo += f"\n\n🔒 Ho nascosto {nascosti} dat{'o riservato' if nascosti == 1 else 'i riservati'}: per vederl{'o' if nascosti == 1 else 'i'} per intero usa l'app."
        privacy.registra("Telegram (messaggio)", testo, {"dati riservati nascosti": nascosti}, "mascherati prima di uscire")
    parti = _spezza(testo)
    for i, p in enumerate(parti):
        _call("sendMessage", chat_id=cid, text=p, **({"disable_notification": True} if silenzioso else {}),
              **(extra if i == len(parti) - 1 else {}))


def chat_proprietario(cfg) -> list[int]:
    """Le chat del solo proprietario. Rapporti e resoconti di Alisa vanno qui e basta: se la sua chat non c'è non si manda niente, mai agli altri."""
    owner = str(cfg.get("nome_utente", "") or "").strip().casefold()
    return [int(c) for c, u in chats().items() if owner and str(u).strip().casefold() == owner]


def invia(testo: str, utente: str = "", silenzioso: bool = False) -> str:
    """silenzioso=True: il messaggio arriva senza suono né vibrazione (per gli avvisi che non devono svegliare)."""
    if not _token():
        return "Telegram non è collegato."
    dest = [cid for cid, u in chats().items() if not utente or u == utente]
    if not dest:
        return "Nessuna chat Telegram collegata" + (f" per {utente}" if utente else "") + "."
    for cid in dest:
        _scrivi(int(cid), testo, silenzioso)
    return "Messaggio inviato su Telegram."


def invia_file(cid: int, percorso: Path, didascalia: str = "", originale: bool = False) -> str:
    """Manda un file a una chat: come foto (anteprima) se possibile, altrimenti come documento (qualità originale).
    Ritorna una frase con l'esito (errori compresi: la leggono sia l'utente sia Alisa)."""
    from alisai.nas import LIMITE_TELEGRAM
    p = Path(percorso)
    size = p.stat().st_size
    if size > LIMITE_TELEGRAM:
        return f"«{p.name}» pesa {size // 2**20} MB: Telegram ai bot permette al massimo 50 MB. Posso aprirtelo dall'app."
    foto = p.suffix.lower() in FOTO_TELEGRAM and size <= 10 * 2**20 and not originale
    metodo, campo = ("sendPhoto", "photo") if foto else ("sendDocument", "document")
    try:
        _call("sendChatAction", chat_id=cid, action="upload_photo" if foto else "upload_document")
        with p.open("rb") as f:
            r = requests.post(API.format(_token(), metodo), data={"chat_id": cid, "caption": (didascalia or p.name)[:1000]},
                              files={campo: (p.name, f)}, timeout=180)
        if r.status_code == 400 and foto:   # foto troppo grande per le regole delle anteprime: riprova come documento
            with p.open("rb") as f:
                r = requests.post(API.format(_token(), "sendDocument"), data={"chat_id": cid, "caption": (didascalia or p.name)[:1000]},
                                  files={"document": (p.name, f)}, timeout=180)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        log.warning("invio file a Telegram fallito", exc_info=True)
        return f"Non sono riuscita a mandare «{p.name}»: {str(e)[:120]}"
    return f"Mandato su Telegram: {p.name}"


def _ogg_opus(wav: bytes) -> bytes:
    """WAV -> OGG/Opus, l'unico formato che Telegram mostra come messaggio vocale."""
    import io

    import av
    out = io.BytesIO()
    with av.open(io.BytesIO(wav)) as src, av.open(out, "w", format="ogg") as dst:
        s_out = dst.add_stream("libopus", rate=48000)
        s_out.layout = "mono"
        res = av.AudioResampler(format="s16", layout="mono", rate=48000)
        for fr in src.decode(audio=0):
            for r in res.resample(fr):
                dst.mux(s_out.encode(r))
        for r in res.resample(None):
            dst.mux(s_out.encode(r))
        dst.mux(s_out.encode(None))
    return out.getvalue()


def _invia_voce(cid: int, wav: bytes):
    r = requests.post(API.format(_token(), "sendVoice"), data={"chat_id": cid},
                      files={"voice": ("alisa.ogg", _ogg_opus(wav), "audio/ogg")}, timeout=60)
    r.raise_for_status()


def prova() -> str:
    if not _token():
        return "Nessun token salvato: incollalo nel campo «Token del bot» e premi SALVA (non solo PROVA)."
    try:
        me = _call("getMe")
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (401, 404):
            return "Telegram non riconosce questo token: ricopialo da @BotFather (formato 123456789:ABC…, senza spazi)."
        raise
    n = len(chats())
    return f"Bot @{me['username']} attivo ✓ — {n} chat collegate." + ("" if n else " Scrivigli /collega CODICE.")


class TelegramBot:
    def __init__(self, core):
        self.core = core
        self.clients = {}       # chat_id -> Client
        self.confirm_wait = {}  # chat_id -> id della conferma in attesa
        self.vocale = set()     # chat che hanno appena mandato un vocale: la risposta arriva anche a voce
        self.risultati = {}     # chat_id -> ultimi file trovati con /foto, /doc, /file (i pulsanti puntano qui)
        self.offset = 0
        self.menu_ok = False
        self.tentativi: dict = {}   # chat -> orari dei codici di collegamento sbagliati
        self.modo_hermes: set = set()   # chat in «modalità Hermes»: i messaggi normali vanno a Hermes invece che ad Alisa

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="telegram").start()

    # --- pulsanti del menu: solo quello che è davvero usabile adesso -----------------
    def _tasti_menu(self, cid: int = 0) -> dict:
        """Tastiera inline per /start e /aiuto: un tasto per ogni funzione senza bisogno di altro testo
        (stato, strumenti, privacy...), più uno che dice quale servizio esterno è attivo in questo momento."""
        brain = getattr(self.core, "brain", None)
        istinto_on = bool(getattr(brain, "legion", False))
        righe = [
            [{"text": "📊 Stato", "callback_data": "m:stato"}, {"text": "🛠 Strumenti", "callback_data": "m:strumenti"}],
            [{"text": "🔒 Privacy", "callback_data": "m:privacy"}, {"text": "🧩 Modalità", "callback_data": "m:modo"}],
            [{"text": "💚 Salute", "callback_data": "m:salute"}, {"text": "📓 Diario", "callback_data": "m:diario"}],
            [{"text": "✨ Abilità", "callback_data": "m:skill"}, {"text": "🔄 Ricarica abilità", "callback_data": "m:ricarica"}],
            [{"text": f"⚡ Ultra Istinto: {'ON' if istinto_on else 'OFF'}", "callback_data": "m:istinto"}],
            [{"text": "🔁 Riavvia Alisa", "callback_data": "m:restart"}],
        ]
        if self._rete_ammessa(cid):   # il router: solo la chat del proprietario e solo se è collegato
            righe.insert(-1, [{"text": "🌐 Rete di casa", "callback_data": "m:rete"}])
        if brain is not None:
            try:
                if brain.claude_policy == "free":
                    attivo, nome = bool(brain.free_disponibile), f"FREE · {brain.free_nome}"
                else:
                    attivo = bool(brain.claude_available) and brain.claude_policy != "off"
                    nome = brain.cloud_nome if attivo else ""
            except Exception:  # noqa: BLE001
                attivo, nome = False, ""
            righe.append([{"text": f"🧠 Servizio esterno: {nome}" if attivo else "🧠 Servizio esterno: spento",
                           "callback_data": "m:motore"}])
            if getattr(brain, "hermes_disponibile", False):   # solo se Hermes è configurato (chiave presente)
                righe.append([{"text": f"🛰 Modalità Hermes (AI esterna FREE): {'ON' if cid in self.modo_hermes else 'OFF'}",
                               "callback_data": "m:hermes"}])
        return {"inline_keyboard": righe}

    # --- router MikroTik (sola lettura): menu «Rete», solo per il proprietario -------
    def _rete_ammessa(self, cid: int) -> bool:
        """Solo la chat del proprietario. Il tasto si vede anche se il router non è ancora collegato: toccandolo dice cosa manca."""
        try:
            return bool(cid) and cid in chat_proprietario(self.core.cfg)
        except Exception:  # noqa: BLE001
            return False

    def _menu_rete(self, cid: int):
        from alisai import mikrotik
        if not mikrotik.configurato():
            _scrivi(cid, "🌐 Il router non è ancora collegato. Prima crei sul router un utente di sola lettura "
                         "(i comandi sono in server/ROUTER_MIKROTIK.md), poi nell'app: Account → MikroTik, con indirizzo, utente, password e impronta del certificato.")
            return
        tasti = [[{"text": et, "callback_data": f"r:{k}"}] for k, et in mikrotik.VOCI]
        _scrivi(cid, "🌐 Rete di casa — solo lettura. Cosa vuoi vedere?", reply_markup={"inline_keyboard": tasti})

    def _voce_rete(self, cid: int, chiave: str):
        """Una voce del menu Rete: la richiesta al router può durare qualche secondo, quindi gira da sola."""
        from alisai import mikrotik
        try:
            testo = mikrotik.voce(chiave)
        except mikrotik.RouterErrore as e:
            testo = f"⚠ {e}"
        except Exception:  # noqa: BLE001
            log.warning("menu rete", exc_info=True)
            testo = "⚠ Non sono riuscita a leggere il router."
        _scrivi(cid, testo)

    # --- client "virtuale" che fa da ponte tra Alisa e la chat -----------------
    def _client(self, cid: int, utente: str):
        from alisai.core import Client
        c = self.clients.get(cid)
        if c is None or c.id not in self.core.clients:
            c = Client(id=f"tg{cid}", send=lambda evt, cid=cid: self._from_core(cid, evt), kind="telegram",
                       name=f"Telegram · {utente}", user=utente)
            self.clients[cid] = c
            self.core.clients[c.id] = c
        return c

    def _from_core(self, cid: int, evt: dict):
        try:
            t = evt.get("type")
            if t == "message" and evt.get("role") == "alisai" and evt.get("files"):   # file del NAS chiesti a parole
                self.vocale.discard(cid)
                if not _perm_tg(self.core, "telegram.perm_file", True):
                    _scrivi(cid, "L'invio di file su Telegram è disattivato nelle Impostazioni → Canali.")
                    return
                threading.Thread(target=self._file_da_core, args=(cid, evt), daemon=True).start()
                return
            if t == "message" and evt.get("role") == "alisai" and evt.get("conferma"):   # domanda di sicurezza: sì o no
                _scrivi(cid, evt["text"], reply_markup={"keyboard": [[{"text": "Sì"}, {"text": "No"}]], "one_time_keyboard": True, "resize_keyboard": True})
                return
            if t == "message" and evt.get("role") == "alisai" and evt.get("scelte"):   # più cartelle possibili per un salvataggio
                self.vocale.discard(cid)
                tasti = [[{"text": f"{s['i'] + 1}. {s['etichetta'][-45:]}", "callback_data": f"s:{s['i']}"}] for s in evt["scelte"]]
                _scrivi(cid, evt["text"], reply_markup={"inline_keyboard": tasti})
                return
            if t == "message" and evt.get("role") == "alisai" and evt.get("final"):
                _scrivi(cid, evt["text"])
                if cid in self.vocale:   # ha scritto con un vocale: risponde anche a voce
                    self.vocale.discard(cid)
                    if _perm_tg(self.core, "telegram.voce", True):
                        threading.Thread(target=self._rispondi_voce, args=(cid, evt["text"]), daemon=True).start()
            elif t == "message" and evt.get("role") == "system" and evt.get("final"):
                _scrivi(cid, "ℹ " + evt["text"])
            elif t == "reminder":   # gli avvisi di sistema li manda alert() a tutte le chat collegate
                if _perm_tg(self.core, "telegram.avvisi", True):
                    _scrivi(cid, "⏰ " + evt["text"])
            elif t == "confirm":
                self.confirm_wait[cid] = evt["id"]
                _call("sendMessage", chat_id=cid, text="❓ " + evt["prompt"],
                      reply_markup={"keyboard": [[{"text": "Sì"}, {"text": "No"}]], "one_time_keyboard": True,
                                    "resize_keyboard": True})
        except Exception:  # noqa: BLE001
            log.debug("invio a Telegram fallito", exc_info=True)

    def _file_da_core(self, cid: int, evt: dict):
        """Manda su Telegram i file scelti dal sistema (uno solo se è chiaro, altrimenti pulsanti da toccare)."""
        try:
            from alisai.tools import REGISTRY
            nas = REGISTRY.context.get("nas")
            files = []
            for f in evt["files"]:
                p = nas.ammesso(f["rel"]) if nas else None
                if p:
                    files.append({"percorso": str(p), "nome": f["nome"], "relativo": f["rel"], "tipo": f["tipo"], "data": f["data"], "kb": f["kb"]})
            if not files:
                _scrivi(cid, "Il file non è più disponibile sul NAS.")
                return
            if evt.get("scelta"):
                self.risultati[cid] = files
                icona = {"foto": "📷", "documento": "📄", "video": "🎞"}
                tasti = [[{"text": f"{icona.get(f['tipo'], '📁')} {f['nome'][:40]} · {f['data']}", "callback_data": f"f:{i}"}] for i, f in enumerate(files)]
                elenco = "\n".join(f"{i + 1}. {f['relativo']} ({f['kb']} KB)" for i, f in enumerate(files))
                _scrivi(cid, f"{evt['text']}\n\n{elenco}", reply_markup={"inline_keyboard": tasti})
                return
            if evt.get("text"):
                _scrivi(cid, evt["text"])
            for f in files:
                esito = invia_file(cid, Path(f["percorso"]))
                if not esito.startswith("Mandato"):
                    _scrivi(cid, esito)
        except Exception:  # noqa: BLE001
            log.warning("invio file su Telegram", exc_info=True)

    def _rispondi_voce(self, cid: int, testo: str):
        try:
            from alisai import privacy
            testo = privacy.maschera_riservati(testo)[0]
            _call("sendChatAction", chat_id=cid, action="record_voice")
            _invia_voce(cid, self.core._voice().synth_wav(testo[:1500]))
        except Exception:  # noqa: BLE001
            log.warning("risposta vocale su Telegram fallita", exc_info=True)

    def _menu(self):
        """Il menu dei comandi accanto al campo di testo di Telegram."""
        try:
            _call("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMANDI])
            self.menu_ok = True
        except Exception:  # noqa: BLE001
            log.debug("menu comandi", exc_info=True)

    # --- ricezione -------------------------------------------------------------
    def _loop(self):
        while not self.core.stop.is_set():
            if not _token() or not _perm_tg(self.core, "telegram.attivo", True):
                self.menu_ok = False
                self.core.stop.wait(30)
                continue
            if not self.menu_ok:
                self._menu()
            try:
                for u in _call("getUpdates", offset=self.offset, timeout=30, allowed_updates=["message", "callback_query"]) or []:
                    self.offset = u["update_id"] + 1
                    if "message" in u:
                        threading.Thread(target=self._handle, args=(u["message"],), daemon=True).start()
                    elif "callback_query" in u:
                        threading.Thread(target=self._callback, args=(u["callback_query"],), daemon=True).start()
            except Exception:  # noqa: BLE001
                log.debug("polling Telegram", exc_info=True)
                self.core.stop.wait(15)

    # --- file dal NAS ------------------------------------------------------------
    def _cerca_file(self, cid: int, testo: str, tipo: str):
        if not _perm_tg(self.core, "telegram.perm_file", True):
            _scrivi(cid, "La ricerca e l'invio di file su Telegram sono disattivati nelle Impostazioni → Canali.")
            return
        from alisai.tools import REGISTRY
        nas = REGISTRY.context.get("nas")
        if nas is None:
            _scrivi(cid, "L'archivio del NAS non è attivo su questo server.")
            return
        if not testo.strip():
            _scrivi(cid, {"foto": "Che foto cerchi? Scrivimi ad esempio: /foto mare 2023",
                          "documento": "Che documento cerchi? Ad esempio: /doc contratto affitto"}.get(tipo, "Cosa cerchi? Ad esempio: /file caldaia"))
            return
        _call("sendChatAction", chat_id=cid, action="typing")
        trovati = nas.cerca(testo, tipo=tipo, k=8)
        if not trovati:
            _scrivi(cid, f"Non trovo nulla per «{testo}». Prova con meno parole o con il nome della cartella."
                    + ("" if nas.stato["file"] else " (L'elenco dei file del NAS si sta ancora preparando: riprova tra qualche minuto.)"))
            return
        self.risultati[cid] = trovati
        icona = {"foto": "📷", "documento": "📄", "video": "🎞"}
        tasti = [[{"text": f"{icona.get(r['tipo'], '📁')} {r['nome'][:40]} · {r['data']}", "callback_data": f"f:{i}"}] for i, r in enumerate(trovati)]
        elenco = "\n".join(f"{i + 1}. {r['relativo']} ({r['kb']} KB)" for i, r in enumerate(trovati))
        _scrivi(cid, f"Ho trovato {len(trovati)} risultati per «{testo}». Tocca quello che vuoi:\n\n{elenco}",
                reply_markup={"inline_keyboard": tasti})

    def _callback(self, q: dict):
        cid = (q.get("message") or {}).get("chat", {}).get("id")
        try:
            if not cid or str(cid) not in chats():
                _call("answerCallbackQuery", callback_query_id=q["id"], text="Chat non collegata.")
                return
            dati = q.get("data", "")
            mf = re.fullmatch(r"(f|fo):(\d+)", dati)
            if mf:
                from alisai import privacy
                lista = self.risultati.get(cid, [])
                i = int(mf.group(2))
                if i >= len(lista):
                    _call("answerCallbackQuery", callback_query_id=q["id"], text="Lista scaduta: rifai la ricerca.")
                    return
                if mf.group(1) == "f" and privacy.file_riservato(lista[i]["relativo"]):   # paletto: documento riservato, si chiede ancora
                    _call("answerCallbackQuery", callback_query_id=q["id"])
                    _scrivi(cid, f"«{lista[i]['nome']}» sembra un documento riservato. Telegram non è cifrato end-to-end: il file passerebbe dai suoi server. Lo mando lo stesso?",
                            reply_markup={"inline_keyboard": [[{"text": "Sì, mandalo", "callback_data": f"fo:{i}"}, {"text": "No", "callback_data": "x"}]]})
                    return
                _call("answerCallbackQuery", callback_query_id=q["id"], text="Te lo mando…")
                from alisai.tools import REGISTRY
                p = REGISTRY.context["nas"].ammesso(lista[i]["percorso"])
                if p is None:
                    _scrivi(cid, "Questo file non è più disponibile sul NAS.")
                    return
                esito = invia_file(cid, p)
                if not esito.startswith("Mandato"):
                    _scrivi(cid, esito)
            elif dati.startswith(("pal:", "reb:")):   # rapporto della notte: approva / rifiuta / annulla (solo il proprietario)
                sig, az, pid = (dati.split(":") + ["", ""])[:3]
                from alisai import notte
                r = notte.decisione_telegram(self.core, chats()[str(cid)], sig, az, pid)
                _call("answerCallbackQuery", callback_query_id=q["id"], text=("Fatto ✓" if r.get("ok") else r.get("errore", "Non riuscito")), show_alert=not r.get("ok"))
                if r.get("ok"):
                    _scrivi(cid, {"ap": "✅ Approvata: da ora la uso.", "ri": "Scartata.", "an": "↩ Annullata: è tornato come prima."}.get(az, "Fatto."), True)
            elif dati.startswith("s:") and dati[2:].isdigit():   # cartella scelta per un salvataggio
                _call("answerCallbackQuery", callback_query_id=q["id"], text="Ok…")
                self.core.submit(str(int(dati[2:]) + 1), self._client(cid, chats()[str(cid)]))
            elif dati.startswith("r:"):   # voci del menu Rete (lista bianca nel modulo mikrotik)
                from alisai import mikrotik
                if not self._rete_ammessa(cid) or dati[2:] not in dict(mikrotik.VOCI):
                    _call("answerCallbackQuery", callback_query_id=q["id"], text="Non disponibile.", show_alert=True)
                    return
                _call("answerCallbackQuery", callback_query_id=q["id"], text="Chiedo al router…")
                threading.Thread(target=self._voce_rete, args=(cid, dati[2:]), daemon=True).start()
            elif dati.startswith("m:"):   # tasti del menu /start · /aiuto
                voce = dati[2:]
                if voce == "rete":
                    _call("answerCallbackQuery", callback_query_id=q["id"])
                    if self._rete_ammessa(cid):
                        self._menu_rete(cid)
                elif voce == "motore":   # solo informativo: non manda nulla al cervello
                    brain = getattr(self.core, "brain", None)
                    if getattr(brain, "claude_policy", "off") == "free" and getattr(brain, "free_disponibile", False):
                        testo = (f"IA esterna FREE: {brain.free_nome}. Gratuita, usata da sola quando i modelli di casa non bastano, "
                                 "e le arriva solo la domanda (niente ricordi né dati di casa). Claude solo se lo chiedi.")
                    elif bool(getattr(brain, "claude_available", False)) and getattr(brain, "claude_policy", "off") not in ("off", "free"):
                        testo = (f"Motore esterno attivo: {brain.cloud_nome}. Si usa per le domande difficili, "
                                 f"secondo la policy nelle Impostazioni → Servizio esterno.")
                    else:
                        testo = "Nessun servizio esterno attivo: Alisa risponde solo con i modelli di casa."
                    _call("answerCallbackQuery", callback_query_id=q["id"], text=testo, show_alert=True)
                elif voce == "hermes":   # interruttore per questa chat: i messaggi normali vanno a Hermes
                    if cid in self.modo_hermes:
                        self.modo_hermes.discard(cid)
                        testo = "Modalità Hermes spenta: ti risponde di nuovo Alisa."
                    else:
                        self.modo_hermes.add(cid)
                        testo = ("Modalità Hermes accesa: i prossimi messaggi vanno a Hermes (AI esterna gratuita, isolata, "
                                 "senza strumenti). I comandi con / restano di Alisa. Ritocca il tasto per tornare ad Alisa.")
                    _call("answerCallbackQuery", callback_query_id=q["id"], text=testo, show_alert=True)
                elif voce == "istinto":   # interruttore: manda il comando opposto allo stato attuale
                    on_ora = bool(getattr(getattr(self.core, "brain", None), "legion", False))
                    _call("answerCallbackQuery", callback_query_id=q["id"], text="Spengo…" if on_ora else "Accendo…")
                    self.core.submit("/istinto off" if on_ora else "/istinto on", self._client(cid, chats()[str(cid)]))
                elif voce in ("stato", "strumenti", "privacy", "modo", "salute", "diario", "skill", "ricarica", "restart"):
                    _call("answerCallbackQuery", callback_query_id=q["id"])
                    self.core.submit("/" + voce, self._client(cid, chats()[str(cid)]))
                else:
                    _call("answerCallbackQuery", callback_query_id=q["id"])
            else:
                _call("answerCallbackQuery", callback_query_id=q["id"])
        except Exception:  # noqa: BLE001
            log.warning("pulsante Telegram", exc_info=True)

    # --- foto e documenti inviati dall'utente ---------------------------------------
    def _allegati(self, cid: int, m: dict, c, testo: str) -> bool:
        if m.get("photo"):
            f = m["photo"][-1]   # l'ultima è la versione più grande
            nome, mime = f"foto_{f['file_unique_id']}.jpg", "image/jpeg"
        elif m.get("document"):
            f = m["document"]
            nome, mime = f.get("file_name") or "documento", f.get("mime_type") or ""
        else:
            return False
        if not _perm_tg(self.core, "telegram.perm_file", True):
            _scrivi(cid, "La ricezione di file e allegati su Telegram è disattivata nelle Impostazioni → Canali.")
            return True
        if f.get("file_size", 0) > 20 * 2**20:
            _scrivi(cid, "Telegram permette ai bot di scaricare file fino a 20 MB: questo è più grande. Mandalo dall'app.")
            return True
        _call("sendChatAction", chat_id=cid, action="typing")
        info = _call("getFile", file_id=f["file_id"])
        dati = requests.get(f"https://api.telegram.org/file/bot{_token()}/{info['file_path']}", timeout=60).content
        self.core.on_message(c, {"type": "files", "files": [{"name": nome, "mime": mime, "data": base64.b64encode(dati).decode()}],
                                 "text": testo, "speak": False})
        return True

    def _handle(self, m: dict):
        cid = m["chat"]["id"]
        testo = (m.get("text") or m.get("caption") or "").strip()
        linked = chats()
        if testo.startswith("/collega"):
            tentativi = [t for t in self.tentativi.get(cid, []) if time.time() - t < 3600]
            if len(tentativi) >= 5:   # paletto: il codice è di 6 cifre, a forza di tentativi si potrebbe indovinare
                _call("sendMessage", chat_id=cid, text="Troppi tentativi sbagliati. Riprova tra un'ora.")
                return
            cod = testo.split(maxsplit=1)[1].strip() if " " in testo else ""
            utente = servizi.get("telegram").get("codici", {}).get(cod)
            if not utente:
                self.tentativi[cid] = tentativi + [time.time()]
                log.warning("Telegram: codice di collegamento sbagliato dalla chat %s", cid)
                _call("sendMessage", chat_id=cid, text="Codice non valido. Lo trovi nell'app di AlisAI → Account → Telegram.")
                return
            linked[str(cid)] = utente
            servizi.set_extra("telegram", "chats", linked)
            log.warning("chat Telegram %s collegata a %s", cid, utente)
            _call("sendMessage", chat_id=cid, text=f"Collegato, {utente}. Scrivimi o mandami un vocale quando vuoi.\n\n{AIUTO}")
            return
        utente = linked.get(str(cid))
        if not utente:
            _call("sendMessage", chat_id=cid, text="Non ti conosco. Per usarmi scrivi /collega CODICE (dall'app di Alisa).")
            return
        c = self._client(cid, utente)
        if cid in self.confirm_wait and testo.lower() in ("sì", "si", "no", "ok", "annulla"):
            self.core.on_message(c, {"type": "confirm", "id": self.confirm_wait.pop(cid),
                                     "ok": testo.lower() in ("sì", "si", "ok")})
            return
        cmd, _, arg = testo.partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd in ("/start", "/aiuto", "/help"):
            _scrivi(cid, f"Ciao {utente}, sono AlisAI, ma per te Alisa.\n\n{AIUTO}" if cmd == "/start" else AIUTO,
                    reply_markup=self._tasti_menu(cid))
            return
        if cmd in ("/foto", "/doc", "/file"):
            self._cerca_file(cid, arg, {"/foto": "foto", "/doc": "documento"}.get(cmd, ""))
            return
        if cmd == "/rete":
            if self._rete_ammessa(cid):
                self._menu_rete(cid)
            else:
                _scrivi(cid, "Il menu del router è solo per il proprietario e va prima collegato nell'app (Account → MikroTik).")
            return
        if self._allegati(cid, m, c, testo):
            return
        if m.get("voice") or m.get("audio"):
            f = _call("getFile", file_id=(m.get("voice") or m.get("audio"))["file_id"])
            audio = requests.get(f"https://api.telegram.org/file/bot{_token()}/{f['file_path']}", timeout=30).content
            try:
                testo = self.core.transcribe(audio)
            except Exception as e:  # noqa: BLE001
                _call("sendMessage", chat_id=cid, text=f"Non sono riuscito a capire il vocale: {e}")
                return
            if not testo:
                _call("sendMessage", chat_id=cid, text="Non ho sentito nulla nel vocale.")
                return
            _call("sendMessage", chat_id=cid, text=f"🎙 «{testo}»")
            self.vocale.add(cid)
        if testo:
            _call("sendChatAction", chat_id=cid, action="typing")
            if cid in self.modo_hermes and not testo.startswith("/"):   # modalità Hermes: la frase va a Hermes (stesso scudo privacy)
                testo = "chiedi a Hermes, " + testo
            self.core.submit(testo, c)
