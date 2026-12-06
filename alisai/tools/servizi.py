"""Strumenti dei servizi collegati dalla finestra Account: posta, calendario, consegne, Twitch, Alexa, notifiche."""
from __future__ import annotations

import email
import imaplib
import re
from datetime import date, datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime

import requests

from alisai import servizi
from alisai.tools import REGISTRY, tool


def _utente() -> str:
    """Chi sta parlando adesso (Tommaso, Giada...): la posta e il calendario sono personali."""
    app = REGISTRY.context.get("app")
    c = getattr(getattr(app, "tl", None), "client", None)
    if not c:   # nessun client (es. un Echo): vale chi ha fatto la richiesta al cervello, mai il proprietario per forza
        chi = (getattr(getattr(getattr(app, "brain", None), "_tl", None), "chi", "") or "").strip()
        if chi:
            return chi
    return (c.user if c and c.user else "") or REGISTRY.context["cfg"].get("nome_utente", "")


def _hdr(v) -> str:
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:  # noqa: BLE001
        return v or ""


def _imap(utente: str = ""):
    a = servizi.get("gmail", utente or _utente())
    if not a.get("email") or not a.get("password_app"):
        raise RuntimeError("Gmail non è collegato per questa persona: aggiungilo nella finestra Account dell'app.")
    m = imaplib.IMAP4_SSL("imap.gmail.com", timeout=20)
    m.login(a["email"], a["password_app"].replace(" ", ""))
    return m


def _riassunto(m, ids: list[bytes]) -> list[str]:
    out = []
    for i in ids:
        _, d = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)] FLAGS)")
        msg = email.message_from_bytes(d[0][1])
        letta = b"\\Seen" in d[0][0]
        try:
            quando = parsedate_to_datetime(msg["date"]).strftime("%d/%m %H:%M")
        except Exception:  # noqa: BLE001
            quando = ""
        out.append(f"[{i.decode()}] {quando} {'' if letta else '(NON LETTA) '}da {_hdr(msg['from'])}: {_hdr(msg['subject'])}")
    return out


@tool("Ultime email di Gmail di chi sta parlando (mittente, oggetto, data). Per 'ho mail nuove?', 'leggimi le mail'.",
      quante="Quante email (max 25)", solo_non_lette="true = solo quelle non lette")
def email_recenti(quante: int = 10, solo_non_lette: bool = False) -> str:
    m = _imap()
    try:
        m.select("INBOX", readonly=True)
        _, d = m.search(None, "UNSEEN" if solo_non_lette else "ALL")
        ids = d[0].split()[-max(1, min(25, quante)):][::-1]
        return "\n".join(_riassunto(m, ids)) or "Nessuna email."
    finally:
        m.logout()


@tool("Cerca email in Gmail per parola (mittente, oggetto o testo) negli ultimi giorni.",
      testo="Cosa cercare, es. 'bolletta', 'Amazon', 'Mario'", giorni="Quanti giorni indietro")
def email_cerca(testo: str, giorni: int = 30) -> str:
    m = _imap()
    try:
        m.select("INBOX", readonly=True)
        dal = (date.today() - timedelta(days=max(1, giorni))).strftime("%d-%b-%Y")
        m.literal = testo.encode("utf-8")  # anche con accenti
        _, d = m.search("UTF-8", "SINCE", dal, "TEXT")
        ids = d[0].split()[-15:][::-1]
        return "\n".join(_riassunto(m, ids)) or "Nessuna email trovata."
    finally:
        m.logout()


@tool("Legge il testo di un'email (il numero tra parentesi quadre restituito da email_recenti o email_cerca).",
      numero="Numero dell'email, es. 1234")
def email_leggi(numero: str) -> str:
    m = _imap()
    try:
        m.select("INBOX", readonly=True)
        _, d = m.fetch(numero.strip("[] ").encode(), "(BODY.PEEK[])")
        msg = email.message_from_bytes(d[0][1])
        testo = ""
        for part in msg.walk():
            if part.get_content_type() in ("text/plain", "text/html") and not part.get_filename():
                raw = part.get_payload(decode=True) or b""
                t = raw.decode(part.get_content_charset() or "utf-8", "ignore")
                if part.get_content_type() == "text/html":
                    t = re.sub(r"(?s)<(style|script).*?</\1>|<[^>]+>", " ", t)
                testo = re.sub(r"\s+", " ", t).strip()
                if part.get_content_type() == "text/plain":
                    break
        return f"Da: {_hdr(msg['from'])}\nOggetto: {_hdr(msg['subject'])}\nData: {msg['date']}\n\n{testo[:5000]}"
    finally:
        m.logout()


@tool("Invia un'email da Gmail di chi sta parlando. Chiede sempre conferma.", dangerous=True,
      a="Indirizzo del destinatario", oggetto="Oggetto", testo="Testo del messaggio")
def email_invia(a: str, oggetto: str, testo: str) -> str:
    import smtplib
    from email.message import EmailMessage
    acc = servizi.get("gmail", _utente())
    if not acc.get("email"):
        return "Gmail non è collegato."
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = acc["email"], a, oggetto
    msg.set_content(testo)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
        s.login(acc["email"], acc["password_app"].replace(" ", ""))
        s.send_message(msg)
    return f"Email inviata a {a}."


@tool("Appuntamenti del Google Calendar di chi sta parlando. Per 'cosa ho oggi/domani/questa settimana?'.",
      giorni="Quanti giorni a partire da oggi (1 = oggi)", da_domani="true per partire da domani")
def calendario(giorni: int = 1, da_domani: bool = False) -> str:
    return _calendario(_utente(), giorni, da_domani)


def _calendario(utente: str, giorni: int = 1, da_domani: bool = False) -> str:
    import icalendar
    import recurring_ical_events
    url = servizi.get("calendario", utente).get("ical")
    if not url:
        return "Il calendario non è collegato: aggiungilo nella finestra Account dell'app."
    cal = icalendar.Calendar.from_ical(requests.get(url, timeout=20).content)
    inizio = datetime.combine(date.today() + timedelta(days=1 if da_domani else 0), datetime.min.time())
    eventi = recurring_ical_events.of(cal).between(inizio, inizio + timedelta(days=max(1, giorni)))
    righe = []
    for e in sorted(eventi, key=lambda e: str(e.get("DTSTART").dt)):
        dt = e.get("DTSTART").dt
        quando = dt.strftime("%a %d/%m %H:%M") if isinstance(dt, datetime) else dt.strftime("%a %d/%m (tutto il giorno)")
        luogo = f" @ {e.get('LOCATION')}" if e.get("LOCATION") else ""
        righe.append(f"{quando}: {e.get('SUMMARY')}{luogo}")
    return "\n".join(righe) or "Nessun appuntamento."


@tool("Ordini e consegne in arrivo (Amazon, Deliveroo, Glovo, Just Eat, corrieri) letti dalle email degli ultimi giorni.",
      giorni="Quanti giorni indietro")
def consegne(giorni: int = 10) -> str:
    try:
        m = _imap()
    except RuntimeError:
        # la posta non è collegata: se in Home Assistant ci sono sensori di pacchi e consegne si risponde con quelli, invece di fermarsi all'errore
        try:
            from alisai import sensi
            se = sensi.get()
            pt = se.pertinenti("pacchi consegne ordini in arrivo") if se else ""
        except Exception:  # noqa: BLE001
            pt = ""
        if pt:
            return pt
        raise
    try:
        m.select("INBOX", readonly=True)
        dal = (date.today() - timedelta(days=max(1, giorni))).strftime("%d-%b-%Y")
        ids = []
        for mitt in ("amazon", "deliveroo", "glovo", "justeat", "brt", "gls", "dhl", "poste", "sda", "ups"):
            _, d = m.search(None, f'(SINCE {dal} FROM "{mitt}")')
            ids += d[0].split()
        ids = sorted(set(ids), key=int)[-20:][::-1]
        return "\n".join(_riassunto(m, ids)) or "Nessuna email di ordini o consegne."
    finally:
        m.logout()


def _twitch_token(a: dict) -> str:
    r = requests.post("https://id.twitch.tv/oauth2/token", timeout=10, params={
        "client_id": a["client_id"], "client_secret": a["client_secret"], "grant_type": "client_credentials"})
    r.raise_for_status()
    return r.json()["access_token"]


@tool("Chi è in diretta su Twitch tra i canali seguiti (o quelli indicati). Per '<nome del canale> è in live?'.",
      canali="Canali separati da virgola (vuoto = quelli impostati nell'app)")
def twitch_live(canali: str = "") -> str:
    a = servizi.get("twitch")
    if not a.get("client_id") or not a.get("client_secret"):
        return "Twitch non è collegato: aggiungilo nella finestra Account dell'app."
    nomi = [c.strip().lower() for c in (canali or a.get("canali", "")).split(",") if c.strip()]
    if not nomi:
        return "Nessun canale da controllare: indicane uno o impostali nell'app."
    h = {"Client-Id": a["client_id"], "Authorization": f"Bearer {_twitch_token(a)}"}
    live = requests.get("https://api.twitch.tv/helix/streams", headers=h, timeout=10,
                        params=[("user_login", n) for n in nomi[:100]]).json().get("data", [])
    on = {s["user_login"].lower(): s for s in live}
    return "\n".join(f"{n}: IN LIVE — «{on[n]['title']}» ({on[n]['game_name']}, {on[n]['viewer_count']} spettatori)"
                     if n in on else f"{n}: offline" for n in nomi)


def manda_notifica(canale: str, testo: str, utente: str = "") -> str:
    canale = canale.lower()
    if canale == "discord":
        url = servizi.get("discord").get("webhook")
        if not url:
            return "Discord non è collegato."
        requests.post(url, json={"content": testo, "username": "AlisAI"}, timeout=10).raise_for_status()
        return "Messaggio inviato su Discord."
    if canale == "whatsapp":
        a = servizi.get("whatsapp", utente or _utente())
        if not a.get("apikey"):
            return "WhatsApp non è collegato."
        requests.get("https://api.callmebot.com/whatsapp.php", timeout=15,
                     params={"phone": a["telefono"], "text": testo, "apikey": a["apikey"]}).raise_for_status()
        return "Notifica WhatsApp inviata."
    if canale == "telegram":
        from alisai import telegram
        return telegram.invia(testo, utente or _utente())
    return "Canale sconosciuto: usa telegram, discord o whatsapp."


@tool("Manda un messaggio/notifica su Telegram, Discord o WhatsApp. Se l'utente chiede di scrivere A UN'ALTRA PERSONA (per esempio «scrivi a Giada su Telegram»), "
      "metti il suo nome in destinatario: senza destinatario il messaggio arriva a chi sta parlando. Il testo deve essere il messaggio da recapitare, scritto per il destinatario.",
      canale="telegram | discord | whatsapp", testo="Il messaggio",
      destinatario="Nome della persona che lo riceve (es. Giada), «tutti» per tutte le chat Telegram collegate, vuoto = chi sta parlando")
def invia_messaggio(canale: str, testo: str, destinatario: str = "") -> str:
    dest = (destinatario or "").strip()
    mittente = _utente()
    if dest and dest.lower() in ("me", "io", "mi", (mittente or "").lower()):
        dest = ""
    if not dest:
        return manda_notifica(canale, testo)
    if canale.lower() == "telegram":
        from alisai import telegram
        if dest.lower() == "tutti":
            return telegram.invia(testo, "")
        import re as _re
        norm = lambda s: _re.sub(r"[^a-z0-9]", "", (s or "").lower())   # «@GiadaRossi», «giada», «Giada R.» → stessa persona
        noti = sorted({u for u in telegram.chats().values()})
        vero = next((u for u in noti if norm(u) == norm(dest)), None) or \
            next((u for u in noti if norm(u) and (norm(u) in norm(dest) or norm(dest) in norm(u))), None)
        if vero is None:
            return f"Su Telegram non c'è nessuna chat collegata per «{dest}». Persone collegate: {', '.join(noti) or 'nessuna'}. {dest} deve scrivere /collega CODICE al bot (il codice è nell'app, Account › Telegram)."
        if vero == mittente:
            return manda_notifica(canale, testo)
        return telegram.invia(f"✉️ Messaggio da {mittente or 'AlisAI'}:\n{testo}", vero).replace("Messaggio inviato su Telegram.", f"Messaggio inviato a {vero} su Telegram.")
    return manda_notifica(canale, testo, dest)


@tool("Scrive un MESSAGGIO PRIVATO su Discord a una persona presente in un server dove c'è anche il bot (anche con link). Chiede sempre conferma prima di mandarlo e funziona solo se "
      "l'opzione è accesa nelle Impostazioni. Il testo è il messaggio da recapitare, scritto per il destinatario.", dangerous=True,
      destinatario="Nome della persona su Discord (nome utente o soprannome)", testo="Il messaggio, link compresi")
def discord_messaggio_privato(destinatario: str, testo: str) -> str:
    app = REGISTRY.context.get("app")
    bot = getattr(app, "discord", None)
    if bot is None:
        return "Discord non è collegato."
    mittente = _utente()
    if not any(n.lower() == (mittente or "").lower() for n in bot.admin.autorizzati().values()):
        return "Solo le persone autorizzate (il proprietario e la seconda persona) possono farmi scrivere messaggi privati su Discord."
    return bot.admin.scrivi_privato(destinatario, testo, mittente)


@tool("Fa parlare un dispositivo Alexa/Echo di casa (serve Alexa Media Player in Home Assistant).",
      testo="Cosa deve dire", dispositivo="Nome dell'Echo (vuoto = tutti)")
def alexa_annuncia(testo: str, dispositivo: str = "") -> str:
    from alisai.tools.casa import _ha
    url, h = _ha()
    svc = [s for d in requests.get(f"{url}/api/services", headers=h, timeout=10).json() if d["domain"] == "notify"
           for s in d["services"] if s.startswith("alexa_media")]
    if not svc:
        return "Alexa non è collegata a Home Assistant: installa «Alexa Media Player» da HACS."
    scelti = [s for s in svc if dispositivo and dispositivo.lower().replace(" ", "_") in s] or \
             [s for s in svc if s == "alexa_media"] or svc
    for s in scelti[:5]:
        requests.post(f"{url}/api/services/notify/{s}", headers=h, timeout=10,
                      json={"message": testo, "data": {"type": "announce"}}).raise_for_status()
    return f"Annuncio inviato a: {', '.join(scelti[:5])}."


def prova(servizio: str, utente: str) -> str:
    """Pulsante PROVA della finestra Account: verifica che le credenziali funzionino."""
    try:
        if servizio == "gmail":
            m = _imap(utente)
            m.select("INBOX", readonly=True)
            _, d = m.search(None, "UNSEEN")
            m.logout()
            return f"Collegato ✓ — {len(d[0].split())} email non lette."
        if servizio == "calendario":
            return "Collegato ✓ — prossimi 7 giorni:\n" + _calendario(utente, 7)
        if servizio == "telegram":
            from alisai import telegram
            return telegram.prova()
        if servizio == "discord":
            return manda_notifica("discord", "AlisAI è collegata a questo canale. ✓")
        if servizio == "whatsapp":
            return manda_notifica("whatsapp", "AlisAI è collegata. ✓", utente)
        if servizio == "twitch":
            return "Collegato ✓\n" + twitch_live()
        if servizio == "alexa":
            return _alexa_stato()
        return "Niente da provare per questo servizio."
    except Exception as e:  # noqa: BLE001
        return f"Non funziona: {e}"


def _alexa_stato() -> str:
    from alisai.tools.casa import _ha
    url, h = _ha()
    svc = [s for d in requests.get(f"{url}/api/services", headers=h, timeout=10).json() if d["domain"] == "notify"
           for s in d["services"] if s.startswith("alexa_media")]
    return f"Collegata ✓ — {len(svc)} dispositivi." if svc else "Non ancora collegata in Home Assistant."


@tool("Fa entrare Alisa nella stanza vocale Discord DOVE SI TROVA UNA PERSONA (per username, nick o nome), per esempio «raggiungi Mario_99», «vai da Giada», «raggiungimi». Usalo SEMPRE quando l'utente chiede di raggiungere, andare da o entrare nella stanza di qualcuno su Discord: non usare discord_voce per questo. Se la persona non è in una stanza o il nome è ambiguo, lo dice.",
      nome="username, nick o nome della persona da raggiungere (anche «me» per la stanza di chi parla)")
def raggiungi_discord(nome: str) -> str:
    app = REGISTRY.context.get("app")
    bot = getattr(app, "discord", None)
    if bot is None or bot._client is None:
        return "Discord non è collegato in questo momento."
    chi = bot.admin.da_client(getattr(app.tl, "client", None))
    if chi is None:
        return "Solo il proprietario e le persone autorizzate possono chiedermi di entrare in una stanza."
    return bot.admin.prova(f"raggiungi {nome}", chi[0], chi[1]) or "Non ho capito chi raggiungere."


@tool("Gestisce il server Discord per il proprietario: sposta una persona in un'altra stanza, silenzia o riattiva qualcuno, dice chi c'è "
      "in tutte le stanze del server, scrive in un canale, crea o rinomina stanze. Riscrivi la richiesta come comando breve in italiano, per esempio "
      "«sposta Mario nella stanza Giochi», «silenzia Luca per 5 minuti», «riattiva Luca», «chi c'è sul server», «scrivi nel canale generale: ciao», "
      "«crea una stanza vocale Torneo». Usalo SEMPRE per queste richieste su Discord invece di dire che non puoi. Espellere o bannare non si può.",
      comando="Il comando breve, con i nomi così come li ha detti l'utente")
def discord_gestisci(comando: str) -> str:
    app = REGISTRY.context.get("app")
    bot = getattr(app, "discord", None)
    if bot is None or bot._client is None:
        return "Discord non è collegato in questo momento."
    chi = bot.admin.da_client(getattr(app.tl, "client", None))
    if chi is None:
        return "Solo il proprietario e le persone autorizzate possono gestire il server Discord."
    vocale = bool(getattr(getattr(app.brain, "_tl", None), "vocale", False))
    r = bot.admin.prova(comando, chi[0], chi[1], vocale=vocale)
    return r or ("Non ho riconosciuto il comando. Esempi validi: «sposta NOME nella stanza STANZA», «silenzia NOME», «riattiva NOME», "
                 "«chi c'è sul server», «scrivi nel canale CANALE: testo», «crea una stanza vocale NOME».")


@tool("Controlla Alisa nelle stanze vocali di Discord: esci (lascia la stanza e resta fuori), entra (raggiunge chi la chiede), "
      "NON per raggiungere un'altra persona (per quello c'è raggiungi_discord). ascolta (sta zitta ma ascolta tutti e impara: per «stai zitta», «ascolta e basta»), "
      "muta (non parla e non ascolta nessuno: solo se chiede di non ascoltare), riprendi (torna a parlare) o riconnetti (esce e rientra da zero: rimette a posto l'ascolto se non sente qualcuno). Usalo quando l'utente chiede di "
      "disconnettersi, uscire, mutarsi, stare zitta, ascoltare e basta o riprendere su Discord.",
      azione="esci, entra, ascolta, muta, riprendi oppure riconnetti")
def discord_voce(azione: str) -> str:
    bot = getattr(REGISTRY.context.get("app"), "discord", None)
    if bot is None:
        return "Discord non è disponibile su questo dispositivo."
    return bot.comando(azione)


@tool("Dice chi c'è adesso nella stanza vocale Discord (nick letti in modo leggibile) e se sta imparando da loro. Usalo per «chi c'è?», «chi è nella stanza», «quanti siamo».")
def discord_presenti() -> str:
    bot = getattr(REGISTRY.context.get("app"), "discord", None)
    if bot is None:
        return "Discord non è disponibile su questo dispositivo."
    try:   # prima la situazione di tutto il server (stanze e nick), poi la stanza dove sono
        from alisai.discordbot import utenti_autorizzati
        aut = utenti_autorizzati(REGISTRY.context["app"])
        uid, nome = next(iter(aut.items()))
        r = bot.admin.prova("chi c'è sul server", uid, nome)
        if r:
            return r
    except Exception:  # noqa: BLE001
        pass
    return bot.chi_ce()
