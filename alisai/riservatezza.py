"""Riservatezza: cosa resta in casa e cosa esce, detto in chiaro e letto dallo stato vero del programma.

Il Centro permessi (permessi.py) ha gli interruttori; questa pagina non cambia niente: dice per ogni via d'uscita
A CHI vanno i dati, QUALI dati e se ADESSO è aperta. Tre stati:
  esce    = è aperta: i dati escono da soli o ogni volta che quella funzione lavora
  chiede  = esce solo quando lo chiedi tu o dopo una conferma
  spento  = chiusa, o non configurata
Alla pagina non arrivano mai chiavi, token, indirizzi o nomi di persone. Backend: GET /api/riservatezza (solo proprietario).
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("riservatezza")

ESCE, CHIEDE, SPENTO = "esce", "chiede", "spento"
BLOCCO = "Chiuso da «Tutto locale»"

# Quello che non esce mai, qualunque interruttore sia acceso.
IN_CASA = [
    "I ricordi, il carattere e le regole che ha imparato",
    "Le conversazioni e il diario",
    "I documenti e le cartelle dell'archivio (si cercano sul tuo computer)",
    "Il microfono: la voce si riconosce in casa, niente audio verso internet",
    "Il modello di casa (Ollama) e tutto il lavoro della notte fatto con lui",
    "Chiavi, token e password: restano nei file del programma e non si vedono in nessuna pagina",
]


def _v(core, chiave: str, default=None):
    """Valore di un'impostazione, con il predefinito delle Impostazioni se non è mai stata toccata."""
    from alisai import impostazioni
    v = impostazioni._get(core.cfg, chiave)
    if v is None:
        v = impostazioni.PREDEFINITI.get(chiave, default)
    return v


def _si(core, chiave: str, default=False) -> bool:
    return _v(core, chiave, default) in (True, "true", "True", 1)


def _collegato(servizio: str) -> bool:
    """Un servizio dell'Account è collegato (per almeno una persona). Non legge né ritorna le credenziali."""
    try:
        from alisai import servizi
        if servizi.SERVIZI.get(servizio, {}).get("per_utente"):
            return bool(servizi.utenti_con(servizio))
        return bool(servizi.get(servizio))
    except Exception:  # noqa: BLE001
        return False


def _ha(core) -> bool:
    import os
    return bool(os.environ.get("HA_TOKEN")) and bool(str(core.cfg.get_path("home_assistant.url", "") or "").strip())


# ------------------------------------------------------------------ le vie d'uscita: ognuna ritorna (stato, a chi, cosa, nota)
def _esterno(core):
    b = core.brain
    nome = str(getattr(b, "cloud_nome", "") or "Claude o un altro servizio esterno")
    privato = _si(core, "cervello.claude_privacy", True)
    cosa = ("Solo la domanda del momento, con i dati personali nascosti." if privato else
            "Anche la conversazione, i ricordi e i risultati degli strumenti (posta, calendario, casa).")
    if b.tutto_locale:
        return SPENTO, nome, cosa, BLOCCO
    if not b.claude_available:
        return SPENTO, nome, cosa, "Non configurato"
    uso = str(b.claude_policy or "")
    if uso == "auto":
        return ESCE, nome, cosa, "Lo usa da sola quando la domanda è difficile"
    if uso == "chiedi":
        return CHIEDE, nome, cosa, "Ti chiede il permesso ogni volta"
    if uso == "free":
        return SPENTO, nome, cosa, "Al suo posto è acceso il servizio gratuito"
    return CHIEDE, nome, cosa, "Solo se glielo ordini tu"


def _free(core):
    b = core.brain
    cosa = "Solo la domanda del momento, con i dati personali nascosti: mai ricordi né dati di casa."
    if b.tutto_locale:
        return SPENTO, "Un servizio di IA gratuito", cosa, BLOCCO
    if b.claude_policy == "free" and b.free_disponibile:
        return ESCE, "Un servizio di IA gratuito", cosa, "Lo usa da sola quando serve"
    return SPENTO, "Un servizio di IA gratuito", cosa, ""


def _hermes(core):
    b = core.brain
    privato = _si(core, "cervello.hermes_privacy", True)
    cosa = ("Solo la domanda del momento" if privato else "La domanda e la conversazione") + ", e il testo delle ricerche che gli affidi, anche quelle ricorrenti."
    chi = "Il server Hermes che hai indicato tu"
    if b.tutto_locale:
        return SPENTO, chi, cosa, BLOCCO
    if b.hermes_disponibile:
        return ESCE, chi, cosa, "Il programma può stare in casa, ma di solito il suo modello è su internet: considera che esce"
    return SPENTO, chi, cosa, "Non configurato"


def _maestro(core):
    cosa = "Le domande di prova sbagliate e le risposte date, per farsi scrivere una regola."
    if core.brain.tutto_locale:
        return SPENTO, "Un servizio di IA esterno", cosa, BLOCCO
    return (ESCE if _si(core, "palestra.maestro_esterno") else SPENTO), "Un servizio di IA esterno", cosa, ""


def _voce(core):
    motore = str(core.cfg.get_path("voce.tts", "") or "")
    cosa = "Tutto il testo che Alisa dice a voce."
    if motore == "polly":
        try:
            from alisai import polly
            pronta = polly.pronta()
        except Exception:  # noqa: BLE001
            pronta = False
        if not pronta:
            return ESCE, "Microsoft (voce Edge)", cosa, "La voce di Amazon non ha le chiavi: il testo passa da Microsoft"
        nota = "Se Amazon non risponde, il testo passa da Microsoft"
        if core.brain.tutto_locale:
            nota = "«Tutto locale» non ha trovato una voce di casa pronta, quindi questa resta. " + nota
        return ESCE, "Amazon (voce Polly)", cosa, nota
    if motore == "edge":
        if core.brain.tutto_locale:
            return ESCE, "Microsoft (voce Edge)", cosa, "«Tutto locale» non ha trovato una voce di casa pronta, quindi questa resta"
        return ESCE, "Microsoft (voce Edge)", cosa, "Per non farlo uscire scegli una voce locale"
    return SPENTO, "Nessuno", cosa, "Voce locale: parla dal tuo computer"


def _telegram(core):
    cosa = "Le risposte, gli avvisi, i messaggi vocali e i file che chiedi. Numeri di conto, carte e password escono mascherati."
    try:
        from alisai import telegram
        collegato = bool(telegram._token())
    except Exception:  # noqa: BLE001
        collegato = False
    if not collegato:
        return SPENTO, "Telegram", cosa, "Non collegato"
    return (ESCE if _si(core, "telegram.attivo", True) else SPENTO), "Telegram", cosa, ""


def _discord(core):
    cosa = "Le risposte scritte, la voce nelle stanze vocali e i file che chiedi."
    return (ESCE if _si(core, "discord.attivo") else SPENTO), "Discord", cosa, ""


def _meteo_app(core):
    return ESCE, "Open-Meteo (servizio meteo)", "Il nome della città, per mostrare il tempo nella schermata.", \
        "Ogni mezz'ora mentre l'app è aperta. Non ha un interruttore"


def _meteo_sentinella(core):
    on = _si(core, "sentinelle.attive", True) and _si(core, "sentinelle.meteo.attiva", True)
    return (ESCE if on else SPENTO), "Open-Meteo (servizio meteo)", "La città e la posizione arrotondata a circa un chilometro.", \
        "Controlla da sola a intervalli" if on else ""


def _traffico(core):
    on = _si(core, "sentinelle.attive", True) and _si(core, "sentinelle.traffico.attiva")
    return (ESCE if on else SPENTO), "TomTom (traffico)", "Partenza e arrivo del tragitto, arrotondati.", ""


def _ricerche(core):
    return ESCE, "DuckDuckGo, Wikipedia, Google News e i siti che apre", \
        "Le parole della ricerca, con i dati personali nascosti. Se ci sono dati delicati ti chiede prima.", \
        "Quando una risposta ha bisogno di internet. Resta aperto anche con «Tutto locale»"


def _luogo(core):
    return (CHIEDE if _si(core, "sensi.luogo", True) else SPENTO), "OpenStreetMap", \
        "La posizione del telefono o dell'auto arrotondata a circa un chilometro, per dirti il nome del posto.", "Solo quando chiedi dov'è qualcuno"


def _pagina(core):
    return ESCE, "Google e jsDelivr (caratteri e pezzi della pagina)", \
        "Nessun dato tuo: solo l'indirizzo internet di chi apre la pagina.", "Ogni volta che si apre l'interfaccia"


def _posta(core):
    cosa = "Alisa entra nella tua casella per leggere; la posta è già di Google. Le mail che le chiedi di spedire partono da lì."
    if not _collegato("gmail"):
        return SPENTO, "Google (Gmail)", cosa, "Non collegata"
    da_sola = _si(core, "sentinelle.attive", True) and (_si(core, "sentinelle.mail.attiva", True) or _si(core, "sentinelle.consegne.attiva", True))
    return (ESCE if da_sola else CHIEDE), "Google (Gmail)", cosa, "Controlla da sola le mail non lette" if da_sola else "Solo quando glielo chiedi"


def _calendario(core):
    cosa = "Solo lettura: scarica gli appuntamenti dal tuo calendario. Non manda niente di tuo."
    if not _collegato("calendario"):
        return SPENTO, "Google Calendar", cosa, "Non collegato"
    da_sola = _si(core, "sentinelle.attive", True) and _si(core, "sentinelle.calendari.attiva", True)
    return (ESCE if da_sola else CHIEDE), "Google Calendar", cosa, ""


def _avvisi(core):
    nomi = [n for s, n in (("ntfy", "ntfy"), ("ifttt", "IFTTT"), ("whatsapp", "WhatsApp"), ("discord", "un canale Discord")) if _collegato(s)]
    cosa = "Il testo dell'avviso, con i dati delicati nascosti."
    if not nomi:
        return SPENTO, "ntfy, IFTTT, WhatsApp", cosa, "Nessuno collegato"
    return CHIEDE, ", ".join(nomi), cosa, "Ogni invio chiede conferma"


def _casa_fuori(core):
    cosa = "Le frasi che fa dire alle casse Alexa e il testo degli avvisi sul telefono."
    if not _ha(core):
        return SPENTO, "Amazon e l'app di Home Assistant", cosa, "Home Assistant non collegato"
    on = _si(core, "sensi.echo", True) or bool(core.cfg.get_path("monitor.notifica_telefono", True))
    return (ESCE if on else SPENTO), "Amazon e l'app di Home Assistant", cosa, "Passano da Home Assistant, non direttamente da Alisa" if on else ""


def _accesso(core):
    cosa = "Tutto quello che passa tra te e Alisa quando la usi da fuori casa."
    try:
        from alisai import accesso
        st = dict(accesso.STATO)
    except Exception:  # noqa: BLE001
        st = {}
    sistema = str(st.get("sistema") or "nessuno")
    if sistema == "nessuno" or not st.get("attivo"):
        return SPENTO, "Nessuno", cosa, "Alisa si raggiunge solo da casa"
    if sistema == "tailscale":
        return ESCE, "Tailscale", cosa, "Collegamento cifrato tra i tuoi dispositivi"
    return ESCE, "Cloudflare", cosa, "Il traffico passa dai loro server"


def _segnalazioni(core):
    cosa = "Versione, sistema operativo, stato dei controlli e numeri di diagnostica. Mai conversazioni, ricordi, nomi o chiavi."
    chi = "Il server dello sviluppatore"
    if not str(core.cfg.get_path("segnala.url", "") or "").strip():
        return SPENTO, chi, cosa, "Non configurate"
    consenso = str(core.cfg.get_path("segnala.consenso", "no") or "no")
    if consenso in ("crash", "auto"):
        return ESCE, chi, cosa, "Partono da sole quando c'è un errore"
    if consenso == "manuale":
        return CHIEDE, chi, cosa, "Solo quando premi il tasto, e prima vedi cosa parte"
    return SPENTO, chi, cosa, ""


def _aggiornamenti(core):
    on = bool(str(core.cfg.get_path("segnala.url", "") or "").strip()) and bool(core.cfg.get_path("segnala.aggiornamenti", True))
    return (ESCE if on else SPENTO), "Il server dello sviluppatore", "Solo la domanda «c'è una versione nuova?»: nessun dato tuo.", ""


def _scarichi(core):
    return CHIEDE, "GitHub, Hugging Face, Ollama", "Nessun dato tuo: è solo uno scaricamento.", \
        "Quando installi un modello, una voce o un componente"


# (id, gruppo, icona, nome, funzione)
VIE = [
    ("esterno", "Cervello", "☁", "Domande a un'IA esterna", _esterno),
    ("free", "Cervello", "🆓", "IA gratuita", _free),
    ("hermes", "Cervello", "🪽", "Hermes", _hermes),
    ("maestro", "Cervello", "🎓", "Regole scritte da un'IA esterna", _maestro),
    ("voce", "Voce", "🔊", "La voce di Alisa", _voce),
    ("telegram", "Canali", "✈", "Telegram", _telegram),
    ("discord", "Canali", "🎮", "Discord", _discord),
    ("ricerche", "Internet", "🔎", "Ricerche, Wikipedia e notizie", _ricerche),
    ("meteo_app", "Internet", "⛅", "Meteo nella schermata", _meteo_app),
    ("meteo", "Internet", "🌦", "Avvisi del meteo", _meteo_sentinella),
    ("traffico", "Internet", "🚗", "Avvisi del traffico", _traffico),
    ("luogo", "Internet", "📍", "Nome del posto dove si trova qualcuno", _luogo),
    ("pagina", "Internet", "🔤", "Caratteri e pezzi della pagina", _pagina),
    ("posta", "Posta e calendario", "✉", "Posta", _posta),
    ("calendario", "Posta e calendario", "📅", "Calendario", _calendario),
    ("avvisi", "Avvisi", "🔔", "Avvisi sul telefono e altri servizi", _avvisi),
    ("casa_fuori", "Avvisi", "🏠", "Alexa e avvisi di Home Assistant", _casa_fuori),
    ("accesso", "Da fuori casa", "🌍", "Accesso da fuori", _accesso),
    ("segnalazioni", "Sviluppatore", "🛠", "Segnalazioni di errore", _segnalazioni),
    ("aggiornamenti", "Sviluppatore", "⬆", "Controllo degli aggiornamenti", _aggiornamenti),
    ("scarichi", "Sviluppatore", "⬇", "Scaricamenti", _scarichi),
]


def _registro(giorni: int = 7) -> dict:
    """Quante richieste sono uscite negli ultimi giorni e verso chi (dal registro dello scudo). Niente testi."""
    try:
        from alisai import privacy
        righe = privacy.leggi(500)
    except Exception:  # noqa: BLE001
        righe = []
    da = time.time() - giorni * 86400
    conti: dict[str, dict] = {}
    for r in righe:
        if float(r.get("t") or 0) < da:
            continue
        bloccata = "non è uscito" in str(r.get("nota") or "")
        c = conti.setdefault(str(r.get("dest") or "?")[:60], {"uscite": 0, "bloccate": 0, "nascosti": 0})
        c["bloccate" if bloccata else "uscite"] += 1
        c["nascosti"] += sum(int(n) for n in (r.get("oscurati") or {}).values() if isinstance(n, int))
    verso = sorted(({"a_chi": k, **v} for k, v in conti.items()), key=lambda x: -x["uscite"])
    return {"giorni": giorni, "uscite": sum(v["uscite"] for v in verso), "verso": verso}


def elenco(core) -> dict:
    vie = []
    for vid, gruppo, icona, nome, f in VIE:
        try:
            stato, chi, cosa, nota = f(core)
        except Exception as e:  # noqa: BLE001
            log.warning("riservatezza: %s non letta (%s)", vid, type(e).__name__)
            stato, chi, cosa, nota = CHIEDE, "", "", "Non sono riuscita a leggere lo stato"
        vie.append({"id": vid, "gruppo": gruppo, "icona": icona, "nome": nome, "stato": stato, "a_chi": chi, "cosa": cosa, "nota": nota})
    aperte = [v["nome"] for v in vie if v["stato"] == ESCE]
    return {"tutto_locale": bool(core.brain.tutto_locale), "in_casa": IN_CASA, "vie": vie,
            "gruppi": list(dict.fromkeys(v[1] for v in VIE)), "aperte": len(aperte),
            "a_richiesta": sum(1 for v in vie if v["stato"] == CHIEDE), "registro": _registro()}
