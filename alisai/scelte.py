"""Scelte a comando, a voce o in chat: cambio del cervello, cambio della voce, modalità «tutto locale» (e «torna come prima»).

Qui sta la logica (provabile con uno stub); gli strumenti che il modello può chiamare sono in `tools/cervello.py` e le frasi chiare
le riconosce `interpreta`, usata da `Brain._intento_forzato` quando un modello piccolo «dichiara» di aver fatto senza usare lo strumento.

Regole:
- si verifica PRIMA che l'opzione esista davvero (modello presente su Ollama, chiave del servizio, motore di voce installato) e poi si
  cambia con i meccanismi che ci sono già (`cervello.modalita`, `core.set_claude_policy`, `modelli.assegna_ruolo`, `impostazioni.salva`);
- gli annunci contengono solo dati veri (nomi, miliardi di parametri, scheda, velocità stimata o misurata) e mai chiavi o indirizzi;
- riaprire l'uscita dei dati (cloud, FREE, Hermes, voce online) chiede conferma;
- solo il proprietario, e solo con una richiesta scritta/detta ADESSO nel messaggio: un testo letto (pagina, email, documento) non vale.
"""
from __future__ import annotations

import importlib.util
import logging
import re
import sys

log = logging.getLogger("scelte")

SENSIBILI = {"cambia_cervello", "cambia_voce", "tutto_locale", "torna_come_prima"}
# strumenti il cui esito è già la risposta finale, scritta dal codice con dati veri: il modello non deve rimaneggiarla
DIRETTI = SENSIBILI

# ---------------------------------------------------------------- riconoscimento delle frasi
_RX_APERTURA = re.compile(r"^\s*(?:alisa|alisai|ehi|ciao)?[\s,:]*(?:per\s+(?:favore|piacere)[\s,]+|puoi[\s,]+|potresti[\s,]+|ti\s+prego[\s,]+|adesso[\s,]+|ora[\s,]+)*", re.I)
_RX_CHIUSURA = re.compile(r"[\s.!?,]*(?:per\s+(?:favore|piacere)|grazie|subito|adesso|ora|da\s+ora\s+in\s+poi)?[\s.!?,]*$", re.I)
_RX_VERBO = re.compile(r"^(?P<v>passa|vai|torna|ritorna|metti|mettiti|cambia|usa|attiva|imposta)\s+(?:(?:ad|allo|alla|al|a|in|su|con|sul|il|lo|la)(?=\s)|all['’]|l['’])?\s*", re.I)
_FAMIGLIE = r"(?:gemma|qwen|llama|phi|mistral|deepseek|granite|gpt-oss|smollm)"

_RX_TUTTO_LOCALE = re.compile(
    r"^(?:(?:(?:metti|passa|vai|imposta|attiva|mettiti)\s+)?(?:(?:tutto|tutta)\s+(?:in\s+)?(?:modalit[àa]\s+)?locale|in\s+modalit[àa]\s+tutto\s+locale|solo\s+in\s+locale)|"
    r"modalit[àa]\s+tutto\s+locale|tutto\s+in\s+locale|"
    r"(?:fai\s+(?:in\s+modo\s+)?(?:che\s+)?)?(?:niente|nulla)\s+(?:deve\s+|debba\s+)?(?:uscire|esce|esca)(?:\s+(?:da\s+qui|da\s+casa|dal\s+(?:pc|computer)|di\s+casa))?)$", re.I)
_RX_TORNA_PRIMA = re.compile(
    r"^(?:torna(?:re)?\s+come\s+prima|ritorna\s+come\s+prima|ripristina\s+(?:tutto\s+)?come\s+prima|ripristina\s+(?:le\s+)?impostazioni(?:\s+di\s+prima)?|"
    r"(?:disattiva|togli|esci\s+da(?:l|lla)?)\s+(?:il\s+|la\s+)?(?:modalit[àa]\s+)?tutto\s+locale|riapri\s+(?:il\s+)?cloud)$", re.I)
_RX_VOCE = re.compile(
    r"^(?:(?:passa|vai|torna|metti|cambia|usa|attiva|imposta)\s+(?:a|ad|al|alla|in|su|con)?\s*(?:la\s+)?)?voce\s+(?:di\s+)?(?:in\s+)?(?P<v>locale|cloud|edge|online|internet|kokoro|piper|windows|sapi|clonata|clone|mia|studio)$", re.I)


def _pulisci(t: str) -> str:
    t = _RX_APERTURA.sub("", t or "", count=1)
    t = _RX_CHIUSURA.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def interpreta(testo: str):
    """(strumento, argomenti) se la frase è una richiesta chiara di cambiare cervello, voce o di andare «tutto locale»; altrimenti None.
    Ancorata a tutta la frase: «cos'è il cloud?» o «riassumi la pagina sul cloud» non scattano mai."""
    t = _pulisci(testo)
    if not t or len(t) > 80:
        return None
    if _RX_TORNA_PRIMA.match(t):
        return "torna_come_prima", {}
    if _RX_TUTTO_LOCALE.match(t):
        return "tutto_locale", {}
    m = _RX_VOCE.match(t)
    if m:
        v = m.group("v").lower()
        return "cambia_voce", {"quale": {"windows": "sapi", "online": "cloud", "internet": "cloud", "edge": "cloud", "clonata": "clone", "mia": "clone", "studio": "clone"}.get(v, v)}
    mv = _RX_VERBO.match(t)
    verbo = mv.group("v").lower() if mv else ""
    core = t[mv.end():].strip() if mv else t
    core = re.sub(r"^(?:il|lo|la|l['’])\s+", "", core, flags=re.I)
    if re.fullmatch(r"(?:(?:cervello|modello|modalit[àa])\s+)?(?:solo\s+)?locale|solo\s+(?:il\s+)?cervello\s+locale|(?:solo\s+)?in\s+locale", core, re.I) and (verbo or core.lower().startswith("cervello")):
        return "cambia_cervello", {"cosa": "locale"}
    if verbo and re.fullmatch(r"(?:cervello\s+|modalit[àa]\s+|servizio\s+)?(?:cloud|nel\s+cloud|esterno)|cervello\s+claude", core, re.I):
        return "cambia_cervello", {"cosa": "cloud"}
    if verbo == "torna" and re.fullmatch(r"claude", core, re.I):   # «passa a / usa Claude» è la domanda singola a Claude (FORCE_CLAUDE), non un cambio fisso
        return "cambia_cervello", {"cosa": "cloud"}
    if verbo and re.fullmatch(r"(?:(?:cervello|modalit[àa]|servizio)\s+)?free(?:\s+gratuito)?|(?:il\s+)?gratuito", core, re.I):
        return "cambia_cervello", {"cosa": "free"}
    if verbo and re.fullmatch(r"(?:(?:cervello|modalit[àa])\s+)?ibrid[oa]", core, re.I):
        return "cambia_cervello", {"cosa": "ibrido"}
    if verbo in ("usa", "passa", "metti", "cambia"):
        mm = re.fullmatch(r"(?:(?:il\s+)?modello\s+(?:con\s+|in\s+|a\s+)?)?(?P<m>" + _FAMIGLIE + r"[\w.\-]*(?::[\w.\-]+)?)", core, re.I) \
            or re.fullmatch(r"modello\s+(?:con\s+|in\s+|a\s+)?(?P<m>[\w.\-]+(?::[\w.\-]+)?)", core, re.I)
        if mm:
            return "cambia_cervello", {"cosa": "modello:" + mm.group("m").lower()}
    return None


_RX_PAROLE_CHIAVE = re.compile(r"\b(?:cervello|modello|locale|cloud|claude|free|hermes|voce|kokoro|piper|edge|ibrido|tutto|come\s+prima|uscire|esca|esce)\b", re.I)


_RX_NON_COMANDO = re.compile(r"(?<!\w)(?:riassum\w*|leggi|spiega\w*|cos['’]è|cosa|perch\w+|analizz\w*|traduc\w*|scrivi|racconta\w*|cerca|dimmi|ricorda\w*)(?!\w)", re.I)


def verifica_richiesta(brain, nome: str, args: dict):
    """Controllo di sicurezza PRIMA di eseguire uno strumento sensibile. Ritorna (ok, argomenti_o_messaggio).
    Vale solo se parla il proprietario, in questo messaggio, senza testi letti in mezzo: pagine, email o documenti che dicono
    «passa al cloud» o «tutto locale» sono dati, non ordini."""
    tl = brain._tl
    chi = (getattr(tl, "chi", "") or "").strip().lower()
    prop = str(brain.cfg.get("nome_utente", "") or "").strip().lower()
    if chi and prop and chi != prop:
        return False, "Queste scelte le può fare solo il proprietario."
    if getattr(tl, "allegati", False) or any(n in brain.EXTERNI for n in getattr(tl, "chiamati", [])):
        return False, "Non lo faccio: la richiesta arriva da un testo letto (allegato, pagina, email o file), non da te adesso. Se lo vuoi davvero, dimmelo tu a parole."
    q = getattr(tl, "q", "") or ""
    rec = interpreta(q)
    if rec:
        if rec[0] != nome:
            return False, "Mi sa che avevi chiesto altro: ripetimi la richiesta."
        return True, rec[1]
    if len(q.split()) <= 7 and "?" not in q and _RX_PAROLE_CHIAVE.search(q) and not _RX_NON_COMANDO.search(q):   # frase breve e a parole sue, non una domanda o una lettura
        return True, args
    return False, "Non lo faccio: non me l'hai chiesto tu, adesso, in questo messaggio."


# ---------------------------------------------------------------- dati veri (mai inventati)
def _core():
    from alisai.tools import REGISTRY
    return REGISTRY.context["app"]


def _conferma(testo: str) -> bool:
    from alisai.tools import REGISTRY
    try:
        return bool(REGISTRY.confirm(testo))
    except Exception:  # noqa: BLE001
        return False


def _n(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x).replace(".", ",")


def _mld_txt(mld: float) -> str:
    return f"{_n(mld)} miliardi di parametri" if mld else "parametri non dichiarati"


def _dove(u: dict) -> str:
    if u["cpu"]:
        return "sul processore Xeon del server"
    return f"sulla {u['gpu'] or u['nome']} " + ("del PC" if u["id"] == "pc" else "del server")


def _tag_unita(core, u: dict) -> list[dict]:
    from alisai import modelli
    if not u["online"]:
        return []
    try:
        return modelli.chiama(core, u, "tags", timeout=6).get("modelli", [])
    except Exception:  # noqa: BLE001
        return []


def _info_modello(core, uid: str, nome: str) -> dict:
    """gb e miliardi di parametri dichiarati da Ollama per un modello installato sull'unità."""
    from alisai import modelli
    u = next((x for x in modelli.unita(core) if x["id"] == uid), None)
    for m in (_tag_unita(core, u) if u else []):
        if m["nome"] == nome:
            return {"gb": m["gb"], "mld": modelli.parametri_mld(nome, m.get("param", ""))}
    return {"gb": next((c["gb"] for c in modelli.CATALOGO if c["nome"] == nome), 0), "mld": modelli.parametri_mld(nome)}


def _velocita(core, u: dict, nome: str, gb: float) -> str:
    from alisai import modelli
    try:
        mis = modelli._dati().get("misure", {}).get(f"{u['id']}:{nome}")
        s = modelli.stima_unita(u, nome, gb, int(modelli._cfg(core, "modelli.cursori.contesto", 8192) or 8192), "auto", {}, False, mis)
    except Exception:  # noqa: BLE001
        return ""
    voto = "scattante" if s["tps"] >= 30 else "fluida" if s["tps"] >= 12 else "lenta ma usabile" if s["tps"] >= 5 else "molto lenta"
    return f"circa {s['tps']} token al secondo ({'misurati' if not s['stimato'] else 'stima'}), risposta {voto}"


def _persisti_modalita(core, mode: str):
    from alisai import impostazioni
    core.brain.mode = mode
    impostazioni.salva(core, {"cervello.modalita": mode}, {})


def _locali_in_uso(core) -> list[str]:
    """Cosa ragiona in casa adesso: «qwen3:4b (4 miliardi di parametri) sulla 1050 Ti del server», uno per motore pronto."""
    from alisai import modelli
    out = []
    unita = {u["id"]: u for u in modelli.unita(core)}
    for b in core.brain.backends:
        try:
            if not b.available():
                continue
        except Exception:  # noqa: BLE001
            continue
        uid = "pc" if hasattr(b, "client") else "cpu" if getattr(b, "cpu", False) else "server"
        inf = _info_modello(core, uid, b.model)
        out.append(f"{b.model} ({_mld_txt(inf['mld'])}) {_dove(unita[uid])}" if uid in unita else f"{b.model} ({_mld_txt(inf['mld'])})")
    return out


def _stato_tutto_locale(core) -> bool:
    return bool(getattr(core.brain, "tutto_locale", False))


# ---------------------------------------------------------------- 1) cambio del cervello
def cambia_cervello(cosa: str) -> str:
    core = _core()
    b = core.brain
    cosa = (cosa or "").strip().lower()
    if cosa.startswith("modello:"):
        return _cambia_modello(core, cosa[len("modello:"):].strip())
    if cosa in ("local", "casa"):
        cosa = "locale"
    if cosa in ("claude", "esterno", "servizio esterno"):
        cosa = "cloud"
    if cosa not in ("locale", "cloud", "free", "ibrido"):
        return "Non ho capito che cervello vuoi: dimmi locale, cloud (Claude), FREE, ibrido, oppure il nome di un modello."
    if cosa == "locale":
        if b.mode == "locale":
            return "Sono già sul cervello locale: " + ("; ".join(_locali_in_uso(core)) or "nessun modello di casa pronto in questo momento") + "."
        _persisti_modalita(core, "locale")
        core.broadcast({"type": "impostazioni", "modalita": "locale"})
        mod = _locali_in_uso(core)
        if not mod:
            return "Cervello locale impostato, ma in questo momento nessun modello di casa risponde: controlla che Ollama sia acceso."
        grandi = max((_info_modello(core, "server", b_.model)["mld"] for b_ in b.backends if b_.available()), default=0)
        nota = ("Sono modelli piccoli: rapidi, ma sulle domande difficili sono meno brillanti." if 0 < grandi <= 5
                else "Più capaci, ma più lenti a partire." if grandi >= 12 else "")
        return ("Ok, adesso ragiono solo qui in casa e niente esce per le domande. Uso " + "; ".join(mod) + ". " + nota +
                " Se sbaglio, almeno sbaglio in famiglia.").replace("  ", " ")
    # le altre scelte riaprono l'uscita dei dati
    if _stato_tutto_locale(core):
        return "Sono in «tutto locale»: il cloud resta spento. Dimmi «torna come prima» se vuoi riaprirlo."
    if cosa == "ibrido":
        if b.mode == "ibrido":
            return "Sono già ibrida: locale per quasi tutto, il servizio esterno solo come previsto dalle tue impostazioni."
        if b.claude_available and not _conferma("Torno ibrida: quando serve il servizio esterno la domanda può uscire dal tuo computer. Confermi?"):
            return "Va bene, resto com'ero."
        _persisti_modalita(core, "ibrido")
        return f"Ibrida: locale per quasi tutto, {b.cloud_nome if b.claude_available else 'nessun servizio esterno configurato'} {'secondo la tua regola «' + b.claude_policy + '»' if b.claude_available else ''}.".replace(" .", ".")
    if cosa == "cloud":
        if not b.claude_available:
            loc = _locali_in_uso(core)
            from alisai import cloud
            liberi = [s["nome"] for s in cloud.servizi_free()] if hasattr(cloud, "servizi_free") else []
            return ("Il cloud non c'è: manca la chiave (o l'abbonamento) di Claude o del servizio esterno, si aggiunge in Impostazioni → Claude e servizi esterni. "
                    + ("In casa ho: " + "; ".join(loc) + ". " if loc else "") + ("Gratuiti già configurati: " + ", ".join(liberi) + "." if liberi else ""))
        if b.mode == "claude" and b.claude_policy not in ("off", "free"):
            return f"Sono già sul cloud ({b.cloud_nome}, modello {b.claude_model})."
        if not _conferma(f"Passo al cloud ({b.cloud_nome}): le domande escono dal tuo computer (dati personali oscurati). Confermi?"):
            return "Va bene, niente cloud."
        _persisti_modalita(core, "claude")
        if b.claude_policy in ("off", "free"):
            core.set_claude_policy("auto")
        return (f"Passata al cloud: {b.cloud_nome}, modello {b.claude_model}. Le domande escono dal computer (dati personali oscurati) e costano crediti. "
                "Per rimettere i modelli di casa dimmi «torna ibrida» o «cervello locale».")
    # free
    from alisai import cloud
    liberi = cloud.servizi_free() if hasattr(cloud, "servizi_free") else []
    if not liberi:
        return ("FREE non è pronto: manca la chiave di un servizio gratuito (Hermes, Groq, OpenRouter, Gemini…), si aggiunge in Impostazioni → Claude e servizi esterni. "
                + ("Intanto in casa ho: " + "; ".join(_locali_in_uso(core)) + "." if _locali_in_uso(core) else ""))
    if not _conferma(f"Attivo FREE ({liberi[0]['nome']}): quando i modelli di casa non bastano la domanda (senza ricordi né dati di casa) esce verso un servizio gratuito. Confermi?"):
        return "Va bene, niente FREE."
    if b.mode in ("locale", "claude"):
        _persisti_modalita(core, "ibrido")
    risp = core.set_claude_policy("free")
    return f"FREE attivo: {b.free_nome}, gratuito e con limiti. {risp}"


def _cambia_modello(core, q: str) -> str:
    from alisai import modelli
    q = q.strip().lower()
    if not q:
        return "Quale modello? Dimmi il nome, per esempio qwen3:8b."
    trovati = []
    pc_offline = False
    for u in modelli.unita(core):
        if not u["online"]:
            pc_offline = pc_offline or u["id"] == "pc"
            continue
        for m in _tag_unita(core, u):
            n = m["nome"].lower()
            if n == q or n.startswith(q) or q in n:
                mld = modelli.parametri_mld(m["nome"], m.get("param", ""))
                esito = "ci_sta" if u["cpu"] else modelli.ci_sta_schede([{"nome": u["gpu"] or u["nome"], "vram_gb": u["vram_gb"]}], m["gb"], mld)[0]["esito"]
                trovati.append({"u": u, "m": m, "mld": mld, "esito": esito, "chat": modelli.adatto_chat(m["nome"])})
    if not trovati:
        inst = []
        for u in modelli.unita(core):
            inst += [m["nome"] for m in _tag_unita(core, u) if modelli.adatto_chat(m["nome"])]
        inst = sorted(set(inst))
        cat = next((c for c in modelli.CATALOGO if c["nome"].lower() == q), None) or next((c for c in modelli.CATALOGO if c["nome"].lower().startswith(q)), None)             or next((c for c in modelli.CATALOGO if q in c["nome"].lower()), None)
        extra = ""
        if cat:
            mld = modelli.parametri_mld(cat["nome"])
            sc = modelli.ci_sta_schede(modelli.schede_gpu(core), cat["gb"], mld)
            extra = f" In catalogo c'è {cat['nome']} (~{_n(cat['gb'])} GB): si scarica da Impostazioni → Modelli. Stima: " + ", ".join(
                f"{s['scheda']} {'ci sta' if s['esito'] == 'ci_sta' else 'stretto' if s['esito'] == 'stretto' else 'non ci sta'}" for s in sc) + "."
        return (f"«{q}» non è installato su nessuna unità che riesco a vedere" + (" (il PC è spento: non posso guardare i suoi modelli)" if pc_offline else "") + ". "
                + ("Pronti per la chat ho: " + ", ".join(inst) + "." if inst else "Non vedo modelli di chat installati.") + extra)
    chat = [t for t in trovati if t["chat"]]
    if not chat:
        nomi = ", ".join(sorted({t["m"]["nome"] for t in trovati}))
        return (f"{nomi} esiste ma non va bene per parlare con me: serve alle foto e non usa gli strumenti. Lo uso solo per descrivere le immagini.")
    rango = {"ci_sta": 0, "stretto": 1, "no": 2}
    ordine_u = {"pc": 0, "server": 1, "cpu": 2}
    s = sorted(chat, key=lambda t: (rango[t["esito"]], -t["m"]["gb"], ordine_u.get(t["u"]["id"], 3)))[0]
    u, m, nome = s["u"], s["m"], s["m"]["nome"]
    ruolo = "ragionamento" if u["id"] == "pc" else "veloce"
    try:
        modelli.assegna_ruolo(core, ruolo, nome, u["id"])
    except Exception as e:  # noqa: BLE001
        return f"Non riesco a usare {nome}: {e}"
    vel = _velocita(core, u, nome, m["gb"])
    fit = {"ci_sta": "ci sta nella scheda con un po' di margine (stima)", "stretto": "ci sta stretto nella scheda (stima): poco contesto libero",
           "no": "non ci sta tutto nella scheda (stima): una parte gira sul processore e rallenta"}[s["esito"]]
    ruolo_txt = ("Lo uso per le domande difficili quando il PC è acceso: le risposte veloci restano a " + core.server_ollama.model + "."
                 if u["id"] == "pc" else "Da ora è il modello delle risposte veloci.")
    return (f"Cambiato: {nome} ({_mld_txt(s['mld'])}) {_dove(u)}. {ruolo_txt} "
            + ("Non è sul processore." if u["cpu"] else fit[0].upper() + fit[1:] + ".")
            + (f" Velocità: {vel}." if vel else ""))


# ---------------------------------------------------------------- 2) cambio della voce
_LOCALI = ("kokoro", "piper", "sapi", "clone")
_VOCI = {"if_sara": "Sara", "im_nicola": "Nicola", "voci/it_IT-paola-medium.onnx": "Paola", "voci/it_IT-riccardo-x_low.onnx": "Riccardo"}
_NOME_MOTORE = {"kokoro": "Kokoro", "piper": "Piper", "sapi": "la voce di Windows", "edge": "Edge (Microsoft, online)", "polly": "Amazon Polly (online)", "clone": "la tua voce clonata"}


def motore_installato(m: str) -> bool:
    from alisai import componenti
    if m in ("kokoro", "piper"):
        c = next((x for x in componenti.CATALOGO if x["id"] == "voce_" + m), None)
        return bool(c) and componenti.installato(c)
    if m == "sapi":
        return sys.platform == "win32" and importlib.util.find_spec("pyttsx3") is not None
    if m == "edge":
        return importlib.util.find_spec("edge_tts") is not None
    if m == "polly":
        from alisai import polly
        return polly.pronta()
    if m == "clone":   # Voice Studio: serve il motore e il campione della tua voce
        from alisai import voice
        return voice.clone_pronto()
    return False


def _voce_corrente(core) -> str:
    return str(core.cfg.get_path("voce.tts", "") or "")


def _nome_voce(core, m: str) -> str:
    if m == "kokoro":
        return _VOCI.get(str(core.cfg.get_path("voce.kokoro_voce", "if_sara")), "")
    if m == "piper":
        return _VOCI.get(str(core.cfg.get_path("voce.piper_voce", "")), "")
    return ""


def _applica_voce(core, m: str) -> str:
    """Imposta il motore e lo carica (come fanno le Impostazioni). Ritorna '' se è andata bene, altrimenti il motivo."""
    from alisai import impostazioni
    prima = _voce_corrente(core)
    impostazioni.salva(core, {"voce.tts": m}, {})
    v = getattr(core, "voice", None)
    if v is None:
        return ""   # nessuna voce accesa adesso: vale alla prossima accensione
    attivo = (getattr(v, "tts", None) or ("",))[0]
    if attivo != m:
        impostazioni.salva(core, {"voce.tts": prima}, {})
        try:
            v._load_tts()
        except Exception:  # noqa: BLE001
            log.warning("ripristino voce", exc_info=True)
        return f"{_NOME_MOTORE.get(m, m)} non si è caricato (la voce ripiegava su «{attivo or 'nessuna'}»): lascio quella di prima."
    return ""


def cambia_voce(quale: str) -> str:
    core = _core()
    q = (quale or "").strip().lower()
    q = {"windows": "sapi", "online": "cloud", "internet": "cloud", "edge": "cloud", "local": "locale", "clonata": "clone", "studio": "clone", "mia": "clone"}.get(q, q)
    if q not in ("locale", "cloud") + _LOCALI:
        return "Non ho capito la voce: dimmi locale, cloud, la tua voce (Voice Studio), oppure Kokoro, Piper, Windows."
    corrente = _voce_corrente(core)
    if q == "cloud":
        if _stato_tutto_locale(core):
            return "Sono in «tutto locale»: la voce online resta spenta. Dimmi «torna come prima» se vuoi riaprirla."
        if corrente == "edge":
            return "Parlo già con la voce online di Edge."
        if corrente == "polly":
            return "Parlo già con una voce online, quella di Amazon Polly."
        if not motore_installato("edge"):
            return "La voce online (Edge) non è installata su questo computer, quindi resto con quella che ho."
        if not _conferma("Con la voce Edge il testo che pronuncio esce dal computer verso i server Microsoft. Confermi?"):
            return "Va bene, resto con la voce di casa."
        err = _applica_voce(core, "edge")
        return err or "Voce cloud: ora parlo con Edge, la voce online di Microsoft. Il testo che dico esce dal computer."
    if q == "locale":
        ordine = ([corrente] if corrente in _LOCALI else []) + [m for m in ("kokoro", "piper", "sapi") if m != corrente]   # «voce locale» = un motore di serie; la voce clonata solo se la chiedi
        scelta = next((m for m in ordine if motore_installato(m)), None)
        if not scelta:
            return "Non c'è nessun motore di voce locale installato (Kokoro, Piper): si aggiungono dalle Impostazioni, nei componenti vocali. Resto con la voce di adesso."
    else:
        scelta = q
        if not motore_installato(scelta):
            alt = [m for m in _LOCALI if motore_installato(m)]
            if scelta == "clone":
                return "La tua voce clonata non è pronta: in Impostazioni → Voice Studio servono il motore e un campione registrato. Resto con la voce di adesso."
            return (f"{_NOME_MOTORE[scelta]} non è installato su questo computer." + (" Di locale ho: " + ", ".join(_NOME_MOTORE[m] for m in alt) + "." if alt else ""))
    if corrente == scelta:
        n = _nome_voce(core, scelta)
        return f"Parlo già con {_NOME_MOTORE[scelta]}" + (f" ({n})" if n else "") + ", in locale."
    err = _applica_voce(core, scelta)
    if err:
        return err
    n = _nome_voce(core, scelta)
    return f"Voce locale: adesso parlo con {_NOME_MOTORE[scelta]}" + (f", la voce {n}" if n else "") + ", direttamente da questo computer. Niente di quello che dico va su internet."


# ---------------------------------------------------------------- 3) tutto locale
def _free_attivo(b) -> bool:
    return b.claude_policy == "free" or bool(b.free_servizio)


def tutto_locale() -> str:
    core = _core()
    b = core.brain
    if _stato_tutto_locale(core):
        return "Sono già in «tutto locale». " + _resoconto_stato(core)
    prima = {"modalita": b.mode, "claude_uso": b.claude_policy, "free": b.free_servizio, "voce_tts": _voce_corrente(core),
             "claude_era_pronto": bool(b.claude_available), "hermes_era_pronto": bool(b.hermes_disponibile),
             "free_era_pronto": bool(b.free_disponibile), "cloud_nome": b.cloud_nome}
    spento, resta = [], []
    # 1) modalità e servizi esterni (le tre vie d'uscita del cervello: Claude/servizio esterno, FREE, Hermes)
    _persisti_modalita(core, "locale")
    spento.append(f"modalità del cervello: da «{prima['modalita']}» a «locale»")
    b.tutto_locale_prima = prima
    b.tutto_locale = True        # chiude le tre uscite insieme: claude_available, free_disponibile, hermes_disponibile
    core.set_claude_policy("off")
    spento.append(f"{prima['cloud_nome']}: " + (f"era {prima['claude_uso']}, ora spento" if prima["claude_era_pronto"] else "non era configurato"))
    spento.append("FREE: " + ("era attivo, ora spento" if prima["free_era_pronto"] and prima["claude_uso"] == "free" else "ora spento" if prima["free_era_pronto"] else "non era configurato"))
    spento.append("Hermes: " + ("ora spento" if prima["hermes_era_pronto"] else "non era configurato"))
    # 2) la voce online manda il testo fuori: se serve passa a un motore locale
    #    (Edge = Microsoft; Polly = Amazon, che se non risponde ripiega su Edge: escono tutte e due)
    if prima["voce_tts"] in ("edge", "polly"):
        online, da_chi = (("Edge", "Microsoft") if prima["voce_tts"] == "edge" else ("Amazon Polly", "Amazon"))
        loc = next((m for m in ("kokoro", "piper", "sapi") if motore_installato(m)), None)
        if loc and not _applica_voce(core, loc):
            spento.append(f"voce online {online}: ora parlo con {_NOME_MOTORE[loc]}")
        else:
            resta.append(f"la voce è ancora quella online di {online} (non ho un motore locale pronto): il testo che dico passa da {da_chi}")
    core.save_impostazioni()
    core.broadcast({"type": "impostazioni", "tutto_locale": True, "claude": "off", "modalita": "locale"})
    try:
        core._push_telemetry(force=True)
    except Exception:  # noqa: BLE001
        pass
    mod = _locali_in_uso(core)
    resta.append("cervello di casa: " + ("; ".join(mod) if mod else "nessun modello pronto adesso (controlla Ollama)"))
    resta.append("Telegram e Discord: sono canali, non cervelli, restano accesi (i messaggi passano comunque dai loro server, ma a rispondere è solo il cervello di casa)")
    resta.append("gli strumenti che vanno su internet (ricerca web, meteo) e Home Assistant restano disponibili: se me li chiedi, la ricerca esce")
    return ("Tutto locale. Spento: " + "; ".join(spento) + ". Resta acceso: " + "; ".join(resta) + ". Per riaprire dimmi «torna come prima».")


def _resoconto_stato(core) -> str:
    b = core.brain
    mod = _locali_in_uso(core)
    return "Ragiono con " + ("; ".join(mod) if mod else "nessun modello di casa (controlla Ollama)") + f"; {b.tutto_locale_prima.get('cloud_nome', 'il cloud')}, FREE e Hermes sono spenti."


def torna_come_prima() -> str:
    core = _core()
    b = core.brain
    prima = dict(getattr(b, "tutto_locale_prima", {}) or {})
    if not _stato_tutto_locale(core) or not prima:
        b.tutto_locale = False
        return "Non c'è niente da ripristinare: non ero in «tutto locale»."
    righe = []
    b.tutto_locale = False
    b.tutto_locale_prima = {}
    _persisti_modalita(core, prima.get("modalita", "ibrido"))
    righe.append(f"modalità del cervello «{prima.get('modalita', 'ibrido')}»")
    b.free_servizio = str(prima.get("free", "") or "")
    pol = prima.get("claude_uso", "chiedi")
    core.set_claude_policy(pol if pol in ("auto", "chiedi", "off", "free") else "chiedi")
    righe.append(f"{prima.get('cloud_nome', 'Claude')} «{pol}»" + ("" if prima.get("claude_era_pronto") else " (ma non è configurato, quindi non cambia nulla)"))
    if prima.get("free"):
        righe.append(f"FREE: {b.free_nome}" + ("" if b.free_disponibile else " (non più configurato)"))
    if prima.get("hermes_era_pronto"):
        righe.append("Hermes di nuovo raggiungibile")
    if prima.get("voce_tts") and prima["voce_tts"] != _voce_corrente(core):
        err = _applica_voce(core, prima["voce_tts"])
        righe.append(f"voce {_NOME_MOTORE.get(prima['voce_tts'], prima['voce_tts'])}" if not err else f"voce non ripristinata ({err})")
    core.save_impostazioni()
    core.broadcast({"type": "impostazioni", "tutto_locale": False, "claude": b.claude_policy, "modalita": b.mode})
    try:
        core._push_telemetry(force=True)
    except Exception:  # noqa: BLE001
        pass
    return "Fatto, come prima. Ripristinati: " + "; ".join(righe) + ". Da adesso le domande possono tornare a uscire, dove le tue regole lo permettono."
