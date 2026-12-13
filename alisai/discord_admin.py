"""Azioni e informazioni sul server Discord, SOLO per le persone autorizzate (Tommaso e Giada, per ID utente).

Cosa può fare (su richiesta, a voce dicendo «Alisa, …» o scrivendo):
  informazioni: chi c'è sul server e in quali stanze (nick leggibili), da quanto esiste un canale, da quanto una persona è in una stanza;
  azioni:       spostare e silenziare membri, scrivere / fissare / pulire messaggi, creare e rinominare canali.
Mai: espellere, bannare, cambiare ruoli o permessi, cancellare canali. Le azioni che possono dare fastidio (pulire messaggi,
scrivere a voce, creare canali, silenziare) chiedono prima conferma. Gli ospiti non arrivano mai qui: il bot chiama questo
modulo solo con l'ID di una persona autorizzata.
"""
from __future__ import annotations

import asyncio
import difflib
import logging
import re
import time
import unicodedata
from datetime import datetime, timezone

log = logging.getLogger("discord_admin")

SI = ("sì", "si", "ok", "certo", "yes", "conferma", "confermo", "procedi", "fallo")
NO = ("no", "annulla", "lascia stare", "ferma")
CONFERMA_S = 45        # tempo per rispondere sì/no
MAX_PULIZIA = 50
MAX_SILENZIO_MIN = 120

NON_COLLEGATA = "Non riesco a collegarmi alla stanza vocale: riprova tra un minuto."
NON_TROVATO = {"Non trovo quella persona.", "Non trovo quella stanza vocale.", "Non trovo quel canale.", "Non trovo quel canale di testo."}
R_SPOSTA = re.compile(r"^\W*(?:sposta\w*|riport\w*|porta|manda)\s+(?P<chi>.+?)\s+(?:(?:in|nella|nel|alla|al|a)\s+(?:(?:stanza|canale)\s+)?|(?=(?:dove|qui|da me|con me)\b))(?P<dove>.+?)\W*$", re.I)
R_SILENZIA = re.compile(r"^\W*(?:silenzia\w*|zittisci|metti\s+in\s+muto|togli\s+la\s+voce\s+a)\s+(?P<chi>.+?)(?:\s+per\s+(?P<n>\d+)\s+(?P<u>second\w*|minut\w*|or\w*))?\W*$", re.I)
R_RIATTIVA = re.compile(r"^\W*(?:riattiva\s+(?:l.?audio|il\s+microfono|la\s+voce)\s+(?:a|di)|togli\s+il\s+muto\s+a|togli\s+il\s+silenzio\s+a|smuta|riattiva)\s+(?P<chi>.+?)\W*$", re.I)
R_SCRIVI = re.compile(r"^\W*scrivi\s+(?:(?:nel|in)\s+(?:canale\s+)?|nella\s+(?:stanza\s+)?)(?P<dove>[^:,]+?)\s*(?:[:,]|che)\s*(?P<msg>.+)$", re.I | re.S)
R_PRIVATO = re.compile(r"^\W*(?:scrivi|manda|invia)\s+(?:un\s+)?(?:messaggio\s+)?(?:privato|in\s+privato|in\s+dm|dm)\s+a\s+(?P<chi>[^:,]+?)\s*(?:[:,]|che)\s*(?P<msg>.+)$", re.I | re.S)
R_PRIVATO2 = re.compile(r"^\W*(?:scrivi|manda|invia)\s+a\s+(?P<chi>[^:,]+?)\s+(?:in\s+privato|in\s+dm|privatamente)\s*(?:[:,]|che)\s*(?P<msg>.+)$", re.I | re.S)
R_FISSA = re.compile(r"^\W*(?:fiss\w+|metti\s+in\s+evidenza)\s+(?:l.?ultimo\s+messaggio|il\s+messaggio)(?:\s+(?:in|nel|del)\s+(?:canale\s+)?(?P<dove>.+?))?\W*$", re.I)
R_PULISCI = re.compile(r"^\W*(?:cancella\w*|elimina\w*|pulisci)\s+(?:gli\s+)?ultimi\s+(?P<n>\d+)\s+messaggi(?:\s+(?:in|nel|del)\s+(?:canale\s+)?(?P<dove>.+?))?\W*$", re.I)
R_CREA = re.compile(r"^\W*crea\w*\s+(?:un[ao]?\s+)?(?:nuov[oa]\s+)?(?P<tipo>stanza|canale)\s+(?P<spec>vocale|testuale|di\s+testo|audio)?\s*(?:chiamat[oa]\s+|di\s+nome\s+)?(?P<nome>.+?)\W*$", re.I)
R_RINOMINA = re.compile(r"^\W*rinomina\w*\s+(?:il\s+canale\s+|la\s+stanza\s+)?(?P<vecchio>.+?)\s+in\s+(?P<nuovo>.+?)\W*$", re.I)
R_RAGGIUNGI = re.compile(r"^\W*(?:(?:vai|andare|puoi andare|vieni)\s+a\s+)?(?:raggiung\w+|(?:vai|andare|vieni|venire)\s+da|unisciti\s+a|entra\s+da|segui|vai\s+con)\s+(?P<chi>.+?)\W*$", re.I)
R_VAI = re.compile(r"^\W*(?:vai|entra|unisciti)\s+(?:nella|in|nel|alla)\s+(?:stanza|canale)\s+(?P<dove>.+?)\W*$", re.I)
R_CREATO = re.compile(r"\b(?:da\s+quanto(?:\s+tempo)?\s+(?:[èe]\s+stat[oa]\s+creat[oa]|esiste)|quando\s+[èe]\s+stat[oa]\s+creat[oa])\s+(?:il\s+canale\s+|la\s+stanza\s+|il\s+)?(?P<dove>.+?)\W*$", re.I)
R_DURATA = re.compile(r"\bda\s+quanto(?:\s+tempo)?\s+(?P<chi>.+?)\s+(?:[èe]|sta)\s+(?:dentro(?:\s+(?:la|alla|nella|al|nel)\s+(?:stanza|canale|chiamata))?|nel\s+canale|nella\s+stanza|qui|in\s+stanza|in\s+chiamata)\W*$", re.I)
R_NEL_SERVER = re.compile(r"\bda\s+quanto(?:\s+tempo)?\s+(?P<chi>.+?)\s+(?:[èe]\s+nel\s+server|fa\s+parte\s+del\s+server|[èe]\s+(?:qui\s+)?su\s+discord)\W*$", re.I)
R_SERVER = re.compile(r"\b(chi\s+c.[èe]\s+(?:sul|nel|su|in)\s+(?:server|discord)|chi\s+[èe]\s+(?:sul|nel|su)\s+(?:server|discord)|chi\s+[èe]\s+connesso|chi\s+[èe]\s+in\s+(?:chiamata|vocale)|elenca\s+(?:i\s+)?(?:canali|presenti\s+sul\s+server)|che\s+canali\s+ci\s+sono|quant[ei]\s+(?:persone\s+)?(?:siamo|ci\s+sono)\s+(?:sul|su|nel)\s+(?:server|discord)|chi\s+c.[èe]\s+nelle\s+stanze|in\s+quali\s+stanze|dove\s+sono\s+tutti)\b", re.I)


def norma(s: str) -> str:
    """Per confrontare nomi: senza accenti, maiuscole, simboli e decorazioni."""
    s = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", s or ""))
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if not unicodedata.combining(c)).lower()).strip()


def umano(secondi: float) -> str:
    s = int(max(0, secondi))
    if s < 90:
        return f"{s} secondi"
    m = s // 60
    if m < 90:
        return f"{m} minuti"
    h = m // 60
    if h < 48:
        return f"{h} ore e {m % 60} minuti" if m % 60 else f"{h} ore"
    g = h // 24
    return f"{g} giorni" if g < 60 else f"circa {g // 30} mesi"


def parse(testo: str) -> tuple[str, dict] | None:
    """(azione, parametri) se la frase è un comando riconosciuto, altrimenti None. Funzione pura (si prova senza Discord)."""
    t = (testo or "").strip()
    t = re.sub(r"^(?:ehi |ciao |ok |senti )?(?:alis+a|alisai|elisa)\b[,:\s]*", "", t, flags=re.I).strip()
    # formule di cortesia davanti al comando: «puoi raggiungere Mario_99», «per favore sposta Marco…», «vorrei che silenziassi…»
    t = re.sub(r"^(?:\W*(?:per favore|per piacere|per cortesia|puoi|potresti|riesci a|vorrei che|voglio che|ti chiedo di|ora|adesso|allora|dai|su|e)\b)+\W*", "", t, flags=re.I).strip()
    if not t:
        return None
    for rx in (R_PRIVATO, R_PRIVATO2):   # prima di «scrivi nel canale»: è un'altra cosa (messaggio a una persona, non a un canale)
        m = rx.search(t)
        if m:
            return "privato", m.groupdict()
    for azione, rx in (("vai", R_VAI), ("raggiungi", R_RAGGIUNGI), ("pulisci", R_PULISCI), ("fissa", R_FISSA), ("scrivi", R_SCRIVI), ("rinomina", R_RINOMINA), ("crea", R_CREA),
                       ("riattiva", R_RIATTIVA), ("silenzia", R_SILENZIA), ("sposta", R_SPOSTA)):
        m = rx.search(t)
        if m:
            return azione, m.groupdict()
    for azione, rx in (("creato", R_CREATO), ("nel_server", R_NEL_SERVER), ("durata", R_DURATA), ("server", R_SERVER)):
        m = rx.search(t)
        if m:
            return azione, m.groupdict()
    return sposta_libero(t)


_PREP = r"(?:in|nella|nel|alla|al|a|su|sulla|sul|dentro)"
_PRONOMI = {"lo", "la", "li", "le", "lui", "lei", "quello", "quella", "costui"}
_RIEMPITIVI = re.compile(r"^(?:l['’]\s*utente|l['’]|il|la|lo|di|quello\s+che\s+ti\s+ho\s+detto(?:\s+di)?|quell['’]utente)\s+", re.I)


def sposta_libero(t: str) -> tuple[str, dict] | None:
    """«devi spostare Dio Boia su Sacco a Pelo», «lo devi prendere e lo devi spostare nella stanza X» (dopo aver detto chi):
    il comando non sta all'inizio della frase. Solo col verbo spostare (o riportare): «porta» e «manda» sono troppo comuni nei discorsi."""
    verbi = list(re.finditer(r"\b(?:spost|riport)(?:a|are|i|arl[oaie]|al[oaie]|il[oaie])\s+", t, re.I))   # ordini (sposta, spostare, sposti): non «ho spostato», «sposto»
    if not verbi:
        return None
    chi = dove = ""
    for m in verbi:
        pezzo = re.split(r"[?!.;,]", t[m.end():], maxsplit=1)[0].strip()
        pezzo = _RIEMPITIVI.sub("", pezzo).strip()
        md = re.match(rf"{_PREP}\s+(?:(?:stanza|canale)\s+)?(?P<dove>.+?)\W*$", pezzo, re.I)
        if md:   # «…spostare nella stanza X»: chi l'ha detto prima
            dove = dove or md["dove"].strip()
            continue
        mm = re.match(rf"(?P<chi>.+?)\s+{_PREP}\s+(?:(?:stanza|canale)\s+)?(?P<dove>.+?)\W*$", pezzo, re.I)
        if mm and mm["chi"].lower() not in _PRONOMI:
            return "sposta", {"chi": mm["chi"].strip(), "dove": mm["dove"].strip()}
        if pezzo and len(pezzo.split()) <= 4 and pezzo.lower() not in _PRONOMI:
            chi = chi or pezzo
    return ("sposta", {"chi": chi, "dove": dove}) if chi and dove else None


class Gestione:
    ambigui = ""   # i nomi dell'ultima ricerca ambigua (per dirli nella risposta)

    def __init__(self, bot):
        self.bot = bot
        self.entrate: dict[int, tuple[int, float, bool]] = {}   # utente -> (canale, quando, certo)
        self.attesa: dict[int, dict] = {}                        # id utente -> azione in attesa di «sì»

    # ---------------------------------------------------------------- chi è autorizzato
    def autorizzati(self) -> dict[int, str]:
        from alisai.discordbot import utenti_autorizzati
        return utenti_autorizzati(self.bot.core)

    def da_client(self, client):
        """(ID Discord, nome) della persona autorizzata che sta parlando da questo client (app, Telegram, Discord), altrimenti None."""
        nome = (getattr(client, "user", "") or "").strip().lower()
        for uid, n in self.autorizzati().items():
            if n.lower() == nome:
                return uid, n
        return None

    def attiva(self) -> bool:
        from alisai.discordbot import _cfg_get
        return _cfg_get(self.bot.core, "discord.admin", True) in (True, "true", "True", 1)

    def _perm(self, chiave: str) -> bool:
        from alisai.discordbot import _cfg_get
        return _cfg_get(self.bot.core, chiave, True) in (True, "true", "True", 1)

    def _conferma_sempre(self) -> bool:
        from alisai.discordbot import _cfg_get
        return _cfg_get(self.bot.core, "discord.conferma_sempre", False) in (True, "true", "True", 1)

    # ---------------------------------------------------------------- da quanto sono nelle stanze
    def inizializza(self):
        """Dopo la connessione: chi è già in una stanza vocale (da quando non si sa: «da almeno»)."""
        c = self.bot._client
        if c is None:
            return
        ora = time.time()
        for g in c.guilds:
            for ch in g.voice_channels:
                for m in ch.members:
                    self.entrate.setdefault(m.id, (ch.id, ora, False))

    def evento_voce(self, member, before, after):
        if after.channel is None:
            self.entrate.pop(member.id, None)
        elif before.channel is None or before.channel.id != after.channel.id:
            self.entrate[member.id] = (after.channel.id, time.time(), True)

    # ---------------------------------------------------------------- ricerca di persone e canali
    def _guild(self, canale_testo=None):
        vc = self.bot._vc
        if vc is not None and vc.is_connected():
            return vc.guild
        if canale_testo is not None and getattr(canale_testo, "guild", None) is not None:
            return canale_testo.guild
        gs = self.bot._client.guilds if self.bot._client else []
        return gs[0] if gs else None

    @staticmethod
    def _migliore(nome: str, candidati: list[tuple[str, object]], pref=None):
        """Il candidato più simile (1 = i, 0 = o, 3 = e… come Mario_99/Mario). A pari merito sceglie quello che `pref(oggetto)` indica.
        Ritorna (oggetto | None, 'ambiguo' | 'nessuno' | '')."""
        leet = str.maketrans("013457", "oieast")
        n = norma(nome).translate(leet).replace("y", "i")   # y = i: il riconoscimento vocale scambia spesso y e i nei nomi
        if not n:
            return None, "nessuno"
        punti = []
        for etichette, ogg in candidati:
            best = 0.0
            for e in etichette if isinstance(etichette, (list, tuple)) else [etichette]:
                en = norma(e).translate(leet).replace("y", "i")
                if not en:
                    continue
                r = 1.0 if en == n else 0.92 if (n in en or en in n) and min(len(n), len(en)) >= 3 else difflib.SequenceMatcher(None, n, en).ratio()
                best = max(best, r)
            punti.append((best, ogg))
        punti.sort(key=lambda p: -p[0])
        if not punti or punti[0][0] < 0.6:
            return None, "nessuno"
        if len(punti) > 1 and punti[1][0] >= punti[0][0] - 0.05 and punti[1][0] >= 0.6:
            pari = [o for p, o in punti if p >= punti[0][0] - 0.05]
            scelti = [o for o in pari if pref is not None and pref(o)]
            if len(scelti) == 1:   # tra più omonimi vale chi è adesso in una stanza vocale
                return scelti[0], ""
            Gestione.ambigui = ", ".join(sorted({getattr(o, "display_name", None) or getattr(o, "name", "?") for o in pari}))[:120]
            return None, "ambiguo"
        return punti[0][1], ""

    def _membro(self, guild, nome: str):
        from alisai.discordbot import leggibile
        if norma(nome) in ("me", "io", "mi", "di me"):
            return None, "nessuno"
        for uid_, n_ in self.autorizzati().items():   # «Giada», «Tommaso»: il nome con cui le conosce AlisAI, anche se su Discord hanno un altro nick
            if norma(n_).replace("y", "i") == norma(nome).replace("y", "i"):
                m_ = guild.get_member(uid_)
                if m_ is not None:
                    return m_, ""
        cand = [([m.display_name, leggibile(m.display_name), m.name, getattr(m, "global_name", None) or ""], m) for m in guild.members if not m.bot]
        return self._migliore(nome, cand, pref=lambda m: getattr(getattr(m, "voice", None), "channel", None) is not None)

    def _canale(self, guild, nome: str, tipo: str | None = None, origine=None):
        n = norma(nome)
        if n in ("dove sono", "dove sono io", "dove sono ora", "dove sono adesso", "da me", "qui da me", "con me", "qui con me", "qui con noi") and self.bot._vc is not None:
            return self.bot._vc.channel, ""   # «portala dove sono io»: la stanza in cui sono con te
        if n in ("questo", "qui", "questa", "questo canale", "questa stanza", "qui dentro") and origine is not None:
            return origine, ""
        if n in ("questo", "qui", "questa", "questa stanza", "questo canale") and self.bot._vc is not None:
            return self.bot._vc.channel, ""
        chs = list(guild.voice_channels if tipo == "voce" else guild.text_channels if tipo == "testo" else guild.text_channels + guild.voice_channels)
        return self._migliore(nome, [([c.name, re.sub(r"[^\w ]", "", c.name)], c) for c in chs])

    # ---------------------------------------------------------------- ingresso: comandi
    def prova(self, testo: str, uid: int, nome: str, origine=None, vocale: bool = False) -> str | None:
        """Se la frase è un comando per il server la esegue (o chiede conferma) e ritorna la risposta; altrimenti None."""
        if not self.attiva() or uid not in self.autorizzati():
            return None
        t = re.sub(r"[^\wàèéìòù ]", "", (testo or "").lower()).strip()
        att = self.attesa.get(uid)
        if att and t in SI + NO:
            self.attesa.pop(uid, None)
            if t in NO:
                return "Va bene, annullato."
            if time.time() - att["t"] > CONFERMA_S:
                return "La conferma è scaduta: ripeti il comando."
            return self._corri(att["fn"])
        p = parse(testo)
        if p is None and re.search(r"raggiung|sposta|silenzi|scrivi\s+(?:in|nel)|fiss[ao]|cancella\w*\s+gli|crea\w*\s+(?:un[ao]?\s+)?(?:stanza|canale)|rinomina|chi\s+c.[èe]|da\s+quanto|vai\s+da|vieni\s+da", testo or "", re.I):
            log.info("Discord admin: frase che sembra un comando ma non capita: %s", (testo or "")[:140])
        if p is None or self.bot._client is None or self.bot._loop is None:
            return None
        azione, a = p
        if azione == "raggiungi":   # «raggiungi Mario_99 nel canale X»: il nome è solo la parte prima di «nel canale»
            m_ = re.match(r"(?P<chi>.+?)\s+(?:nel|nella|in|al|alla)\s+(?:canale|stanza)\s+(?P<dove>.+)$", a.get("chi") or "", re.I)
            if m_:
                a = {"chi": m_.group("chi"), "dove": m_.group("dove")}
        guild = self._guild(origine)
        if guild is None:
            return "Non vedo nessun server Discord."
        try:
            r = self._tratta(azione, a, guild, uid, nome, origine, vocale)
            # «sposta la riunione a domani»: non è una persona né una stanza. Se non trovo il bersaglio e la frase non parla di stanze/canali/server,
            # non è un comando per Discord: la lascio al cervello (calendario, casa…) invece di rispondere «non trovo quella persona»
            fallito = str(r).startswith(("Discord ha detto di no", "Discord non mi dà", "Non sono riuscita", NON_COLLEGATA))
            log.info("Discord admin: comando %s → %s", azione, "bersaglio non trovato" if r in NON_TROVATO else "non riuscito" if fallito else "eseguito")
            if azione in ("sposta", "silenzia", "riattiva", "raggiungi") and r in NON_TROVATO and not re.search(r"\b(stanza|stanze|canale|canali|vocale|server|discord)\b", testo, re.I):
                return None
            return r
        except Exception as e:  # noqa: BLE001
            log.warning("azione Discord %s", azione, exc_info=True)
            return f"Non sono riuscita: {type(e).__name__}."

    def _corri(self, fn) -> str:
        import discord
        try:
            return asyncio.run_coroutine_threadsafe(fn(), self.bot._loop).result(40)
        except discord.Forbidden:
            return ("Discord non mi dà il permesso per farlo. Riapri l'invito del bot con i permessi aggiornati "
                    "(Sposta utenti, Silenzia membri, Gestisci messaggi, Gestisci i canali).")
        except Exception as e:  # noqa: BLE001
            log.warning("azione Discord fallita", exc_info=True)
            return f"Discord ha detto di no: {type(e).__name__}."

    def _chiedi(self, uid: int, descrizione: str, fn) -> str:
        self.attesa[uid] = {"t": time.time(), "fn": fn}
        return f"{descrizione} Confermi? Dì o scrivi sì oppure no."

    # ---------------------------------------------------------------- messaggi privati (DM)
    def _cfg(self, chiave: str, predefinito=False):
        from alisai.discordbot import _cfg_get
        return _cfg_get(self.bot.core, chiave, predefinito)

    def _prepara_dm(self, nome: str, testo: str, mittente: str):
        """(membro, testo da mandare) oppure (None, messaggio d'errore). Controlli: interruttore, link, limite orario, persona presente nel server."""
        if self._cfg("discord.dm_attivo", False) not in (True, "true", "True", 1):
            return None, "I messaggi privati su Discord sono spenti: li accendi in Impostazioni → Canali → Discord · Diritti e permessi."
        c = self.bot._client
        if c is None or self.bot._loop is None:
            return None, "Il bot Discord non è collegato in questo momento."
        testo = re.sub(r"\s+\n", "\n", (testo or "").strip())
        if len(testo) < 2:
            return None, "Scrivi il testo del messaggio."
        if self._cfg("discord.dm_link", True) not in (True, "true", "True", 1) and re.search(r"https?://|www\.", testo, re.I):
            return None, "I link nei messaggi privati sono spenti nelle Impostazioni: togli il link dal testo o accendili."
        try:
            limite = max(1, int(float(self._cfg("discord.dm_limite_ora", 6))))
        except (TypeError, ValueError):
            limite = 6
        adesso = time.time()
        self._dm_orari = [t for t in getattr(self, "_dm_orari", []) if adesso - t < 3600]
        if len(self._dm_orari) >= limite:
            return None, f"Ho già mandato {limite} messaggi privati nell'ultima ora (limite di sicurezza nelle Impostazioni): riprova più tardi."
        trovati, ambigui = {}, set()
        for g in c.guilds:   # solo persone presenti in un server dove c'è anche il bot
            m, es = self._membro(g, nome)
            if m is not None:
                trovati[m.id] = m
            elif es == "ambiguo":
                ambigui.add(Gestione.ambigui)
        if len(trovati) > 1:
            return None, "Ci sono più persone con quel nome: " + ", ".join(sorted(getattr(m, "display_name", "?") for m in trovati.values()))[:140] + ". Dimmi quale."
        if not trovati:
            return None, ("Ci sono più persone con un nome simile: " + ", ".join(sorted(x for x in ambigui if x))[:140] + ". Dimmi quale.") if ambigui else \
                f"Non trovo «{nome}» tra i membri dei server Discord dove sono."
        m = next(iter(trovati.values()))
        testo = testo.replace("@everyone", "@\u200beveryone").replace("@here", "@\u200bhere")[:1700]
        return m, f"✉️ Messaggio da {mittente or 'AlisAI'}, inviato tramite Alisa:\n{testo}"

    async def _dm(self, m, corpo: str) -> str:
        import discord
        from alisai.discordbot import leggibile
        nome = leggibile(m.display_name)
        try:
            await m.send(corpo, allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            return f"{nome} non accetta messaggi privati dai membri del server (è una sua impostazione di Discord): non posso scrivergli."
        self._dm_orari = getattr(self, "_dm_orari", []) + [time.time()]
        try:   # registro delle uscite: quando, a chi, quanti caratteri, se c'erano link (il testo no)
            from alisai.config import DATA
            with (DATA / "discord_dm.jsonl").open("a", encoding="utf-8") as f:
                f.write('{"t": %d, "a": "%s", "id": %d, "car": %d, "link": %s}\n' % (time.time(), nome.replace('"', "'"), m.id, len(corpo), "true" if re.search(r"https?://", corpo) else "false"))
        except OSError:
            pass
        return f"Messaggio privato inviato a {nome} su Discord."

    def scrivi_privato(self, nome: str, testo: str, mittente: str) -> str:
        """Per lo strumento di Alisa (app, Telegram): la conferma l'ha già chiesta il sistema degli strumenti pericolosi."""
        m, corpo = self._prepara_dm(nome, testo, mittente)
        if m is None:
            return corpo
        return self._corri(lambda: self._dm(m, corpo))

    # ---------------------------------------------------------------- le singole azioni
    def _tratta(self, azione: str, a: dict, guild, uid: int, nome: str, origine, vocale: bool) -> str | None:
        from alisai.discordbot import leggibile
        import discord

        def pers(m):
            return leggibile(m.display_name)

        if azione == "privato":
            m, corpo = self._prepara_dm(a.get("chi") or "", a.get("msg") or "", nome)
            if m is None:
                return corpo
            anteprima = (a.get("msg") or "").strip()
            return self._chiedi(uid, f"Sto per scrivere in privato a {pers(m)}: «{anteprima[:240]}»{'…' if len(anteprima) > 240 else ''}.", lambda m=m, corpo=corpo: self._dm(m, corpo))
        if azione in ("server", "creato", "durata", "nel_server") and not self._perm("discord.perm_info"):
            return "Il permesso di leggere informazioni sul server Discord è disattivato nelle Impostazioni → Canali."
        if azione in ("raggiungi", "vai") and not self._perm("discord.perm_raggiungi"):
            return "Il permesso di entrare o cambiare stanza vocale a comando è disattivato nelle Impostazioni → Canali."
        if azione == "sposta" and not self._perm("discord.perm_sposta"):
            return "Il permesso di spostare persone tra le stanze vocali è disattivato nelle Impostazioni → Canali."
        if azione in ("silenzia", "riattiva") and not self._perm("discord.perm_silenzia"):
            return "Il permesso di silenziare o riattivare il microfono è disattivato nelle Impostazioni → Canali."
        if azione in ("scrivi", "fissa") and not self._perm("discord.perm_scrivi"):
            return "Il permesso di scrivere o fissare messaggi nei canali è disattivato nelle Impostazioni → Canali."
        if azione == "pulisci" and not self._perm("discord.perm_pulisci"):
            return "Il permesso di cancellare messaggi nei canali è disattivato nelle Impostazioni → Canali."
        if azione in ("crea", "rinomina") and not self._perm("discord.perm_canali"):
            return "Il permesso di creare o rinominare canali è disattivato nelle Impostazioni → Canali."

        if azione == "server":
            righe = []
            for ch in guild.voice_channels:
                umani = [pers(m) for m in ch.members if not m.bot]
                if umani:
                    righe.append(f"in «{ch.name}»: " + ", ".join(umani))
            tot = len([m for m in guild.members if not m.bot])
            canali = ", ".join(c.name for c in guild.voice_channels[:8])
            return (f"Il server «{guild.name}» ha {tot} persone. " + (" ".join(righe) + "." if righe else "Nelle stanze vocali non c'è nessuno.")
                    + (f" Stanze vocali: {canali}." if canali else ""))
        if azione == "creato":
            ch, err = self._canale(guild, a["dove"], origine=origine)
            if ch is None:
                return "Non trovo quel canale." if err == "nessuno" else "Ci sono più canali con quel nome: dimmi quale."
            quando = ch.created_at.astimezone()
            return f"«{ch.name}» è stato creato il {quando.strftime('%d/%m/%Y alle %H:%M')}, {umano((datetime.now(timezone.utc) - ch.created_at).total_seconds())} fa."
        if azione == "durata":
            m, err = self._membro(guild, a["chi"])
            if m is None:
                return "Non trovo quella persona." if err == "nessuno" else "Ci sono più persone con quel nome" + (f" ({Gestione.ambigui})" if Gestione.ambigui else "") + ": dimmi il nick preciso."
            e = self.entrate.get(m.id)
            if e is None or m.voice is None or m.voice.channel is None:
                return f"{pers(m)} adesso non è in nessuna stanza vocale."
            ch = guild.get_channel(e[0])
            d = umano(time.time() - e[1])
            return (f"{pers(m)} è in «{ch.name if ch else 'una stanza'}» da {d}." if e[2]
                    else f"{pers(m)} è in «{ch.name if ch else 'una stanza'}» da almeno {d}: c'era già quando sono arrivata.")
        if azione == "nel_server":
            m, err = self._membro(guild, a["chi"])
            if m is None:
                return "Non trovo quella persona." if err == "nessuno" else "Ci sono più persone con quel nome" + (f" ({Gestione.ambigui})" if Gestione.ambigui else "") + ": dimmi il nick preciso."
            j = m.joined_at
            return (f"{pers(m)} è nel server da {umano((datetime.now(timezone.utc) - j).total_seconds())}, dal {j.astimezone().strftime('%d/%m/%Y')}."
                    if j else f"Non so da quando {pers(m)} è nel server.")

        if azione in ("raggiungi", "vai"):
            import discord
            if azione == "vai":
                ch, err = self._canale(guild, a["dove"], "voce")
                if ch is None:
                    return "Non trovo quella stanza vocale." if err == "nessuno" else "Ci sono più stanze con quel nome: dimmi quale."
                da = "nella stanza"
            else:
                if norma(a["chi"]) in ("me", "mi", "qui", "da me", "io"):
                    m = guild.get_member(uid)
                else:
                    m, err = self._membro(guild, a["chi"])
                if m is None:
                    return "Non trovo quella persona." if err == "nessuno" else "Ci sono più persone con quel nome" + (f" ({Gestione.ambigui})" if Gestione.ambigui else "") + ": dimmi il nick preciso."
                if m.voice is not None and m.voice.channel is not None:
                    ch, da = m.voice.channel, f"da {pers(m)}, nella stanza"
                elif a.get("dove"):   # non è in una stanza ma mi hai detto quale: vado lì
                    ch, err = self._canale(guild, a["dove"], "voce")
                    if ch is None:
                        return "Non trovo quella stanza vocale."
                    da = "nella stanza"
                else:
                    return f"{pers(m)} non è in nessuna stanza vocale: non so dove raggiungerla. Dimmi tu la stanza."
            self.bot._fuori = False

            async def fn(ch=ch, da=da):
                try:
                    await self.bot.voce_entra(ch)
                except Exception as e:  # noqa: BLE001
                    log.warning("ingresso in stanza vocale non riuscito: %s", type(e).__name__)
                    return NON_COLLEGATA
                self.bot.richiamata()
                try:   # registro delle uscite: ingresso in una stanza su richiesta (nessun audio viene salvato)
                    from alisai import privacy
                    privacy.registra("Discord (ingresso in stanza vocale)", f"stanza «{ch.name}» su richiesta di {nome}", {}, "nessuna registrazione audio")
                except Exception:  # noqa: BLE001
                    pass
                return f"Ok, sono {da} «{ch.name}»."
            return self._corri(fn)

        if azione == "sposta":
            m, err = self._membro(guild, a["chi"])
            if m is None:
                return "Non trovo quella persona." if err == "nessuno" else "Ci sono più persone con quel nome" + (f" ({Gestione.ambigui})" if Gestione.ambigui else "") + ": dimmi il nick preciso."
            dove, err = self._canale(guild, a["dove"], "voce")
            if dove is None:
                return "Non trovo quella stanza vocale." if err == "nessuno" else "Ci sono più stanze con quel nome: dimmi quale."
            if m.voice is None or m.voice.channel is None:
                return f"{pers(m)} non è in una stanza vocale: non posso spostarlo."

            async def fn(m=m, dove=dove):
                await m.move_to(dove, reason=f"Richiesta di {nome} ad AlisAI")
                return f"Ho spostato {pers(m)} in «{dove.name}»."
            if self._conferma_sempre():
                return self._chiedi(uid, f"Sto per spostare {pers(m)} in «{dove.name}».", fn)
            return self._corri(fn)

        if azione in ("silenzia", "riattiva"):
            m, err = self._membro(guild, a["chi"])
            if m is None:
                return "Non trovo quella persona." if err == "nessuno" else "Ci sono più persone con quel nome" + (f" ({Gestione.ambigui})" if Gestione.ambigui else "") + ": dimmi il nick preciso."
            if m.voice is None or m.voice.channel is None:
                return f"{pers(m)} non è in una stanza vocale."
            on = azione == "silenzia"
            sec = 0
            if on and a.get("n"):
                u = (a.get("u") or "").lower()
                sec = min(int(a["n"]) * (1 if u.startswith("sec") else 3600 if u.startswith("or") else 60), MAX_SILENZIO_MIN * 60)

            async def fn(m=m, on=on, sec=sec):
                await m.edit(mute=on, reason=f"Richiesta di {nome} ad AlisAI")
                if on and sec:
                    asyncio.get_running_loop().call_later(sec, lambda: asyncio.ensure_future(self._smuta(m)))
                return (f"Ho silenziato {pers(m)}" + (f" per {umano(sec)}" if sec else ". Per riattivarlo dì «riattiva l'audio a lui»") + "."
                        if on else f"Ho riattivato l'audio a {pers(m)}.")
            if on:
                return self._chiedi(uid, f"Sto per silenziare {pers(m)}" + (f" per {umano(sec)}." if sec else "."), fn)
            if self._conferma_sempre():
                return self._chiedi(uid, f"Sto per riattivare l'audio a {pers(m)}.", fn)
            return self._corri(fn)

        if azione in ("scrivi", "fissa", "pulisci"):
            dove_nome = (a.get("dove") or "").strip()
            if dove_nome:
                ch, err = self._canale(guild, dove_nome, "testo", origine)
            else:
                from alisai.discordbot import _cfg_get, _id
                ch = origine if getattr(origine, "send", None) is not None and getattr(origine, "guild", None) is not None else guild.get_channel(_id(_cfg_get(self.bot.core, "discord.canale_id")))
                err = "" if ch is not None else "nessuno"
            if ch is None:
                return "Non trovo quel canale di testo." if err == "nessuno" else "Ci sono più canali con quel nome: dimmi quale."
            if azione == "scrivi":
                from alisai.discordbot import proteggi
                msg = proteggi(a["msg"].strip())[:1800]

                async def fn(ch=ch, msg=msg):
                    await ch.send(msg, allowed_mentions=discord.AllowedMentions.none())
                    return f"Ho scritto in «{ch.name}»."
                return self._chiedi(uid, f"Sto per scrivere in «{ch.name}»: {msg[:200]}.", fn) if (vocale or self._conferma_sempre()) else self._corri(fn)
            if azione == "fissa":
                async def fn(ch=ch):
                    async for ultimo in ch.history(limit=1):
                        await ultimo.pin(reason=f"Richiesta di {nome} ad AlisAI")
                        return f"Ho fissato l'ultimo messaggio in «{ch.name}»."
                    return f"In «{ch.name}» non ci sono messaggi."
                if self._conferma_sempre():
                    return self._chiedi(uid, f"Sto per fissare l'ultimo messaggio in «{ch.name}».", fn)
                return self._corri(fn)
            n = max(1, min(int(a["n"]), MAX_PULIZIA))

            async def fn(ch=ch, n=n):
                tolti = await ch.purge(limit=n, check=lambda x: not x.pinned, reason=f"Richiesta di {nome} ad AlisAI")
                return f"Ho cancellato {len(tolti)} messaggi in «{ch.name}» (i fissati restano)."
            return self._chiedi(uid, f"Sto per cancellare gli ultimi {n} messaggi in «{ch.name}». Non si può annullare.", fn)

        if azione == "crea":
            spec = (a.get("spec") or "").lower()
            voce = spec in ("vocale", "audio") or (not spec and a["tipo"].lower() == "stanza")
            nuovo = re.sub(r"[^\w \-]", "", a["nome"]).strip()[:50]
            if len(nuovo) < 2:
                return "Che nome vuoi dare al canale?"
            nuovo = nuovo if voce else re.sub(r"\s+", "-", nuovo.lower())

            async def fn(voce=voce, nuovo=nuovo):
                ch = await (guild.create_voice_channel if voce else guild.create_text_channel)(nuovo, reason=f"Richiesta di {nome} ad AlisAI")
                return f"Ho creato {'la stanza vocale' if voce else 'il canale di testo'} «{ch.name}»."
            return self._chiedi(uid, f"Sto per creare {'una stanza vocale' if voce else 'un canale di testo'} chiamato «{nuovo}».", fn)

        if azione == "rinomina":
            ch, err = self._canale(guild, a["vecchio"], origine=origine)
            if ch is None:
                return "Non trovo quel canale." if err == "nessuno" else "Ci sono più canali con quel nome: dimmi quale."
            nuovo = re.sub(r"[^\w \-]", "", a["nuovo"]).strip()[:50]
            if len(nuovo) < 2:
                return "Che nuovo nome vuoi?"
            vecchio = ch.name

            async def fn(ch=ch, nuovo=nuovo):
                await ch.edit(name=nuovo, reason=f"Richiesta di {nome} ad AlisAI")
                return f"«{vecchio}» ora si chiama «{nuovo}»."
            return self._chiedi(uid, f"Sto per rinominare «{vecchio}» in «{nuovo}».", fn)
        return None

    async def _smuta(self, m):
        try:
            if m.voice is not None and m.voice.channel is not None:
                await m.edit(mute=False, reason="Fine del silenzio richiesto")
        except Exception:  # noqa: BLE001
            log.debug("fine silenzio", exc_info=True)

    # ---------------------------------------------------------------- collegare Giada (solo Tommaso)
    def collega(self, username: str, uid_richiedente: int) -> str:
        """«/collega nomeutente»: cerca per USERNAME (unico su Discord, non il nick che chiunque può copiare) e salva l'ID."""
        from alisai.discordbot import _cfg_get, _id
        if uid_richiedente != _id(_cfg_get(self.bot.core, "discord.utente_id")):
            return "Solo il proprietario può collegare un'altra persona."
        u = username.strip().lstrip("@").lower()
        trovati = [m for g in (self.bot._client.guilds if self.bot._client else []) for m in g.members if not m.bot and m.name.lower() == u]
        if len({m.id for m in trovati}) != 1:
            return "Non trovo nessuno con quello username: scrivilo esatto come compare sul profilo (non il nick del server)."
        m = trovati[0]
        from alisai import impostazioni
        impostazioni.salva(self.bot.core, {"discord.utente2_id": str(m.id)}, {})
        log.warning("Discord: collegata la seconda persona autorizzata (id %s)", m.id)
        return f"Ho collegato {self.autorizzati().get(m.id, 'lei')} (profilo «{m.name}»): ora può darmi gli stessi comandi tuoi, anche per la casa."
