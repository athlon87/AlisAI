"""Comandi con la barra (/) dalla chat dell'app, da Telegram e da Discord.

`ELENCO` alimenta la lista che compare quando si scrive «/» nell'app (GET /api/comandi) e il menu di Telegram.
`esegui` restituisce ("risposta", testo) se il comando è già concluso, ("testo", nuovo) se va girato al cervello come
frase normale (così passa da tutti i controlli di privacy e conferma), oppure None se il comando non è mio.
"""
import logging
import re
import subprocess

log = logging.getLogger("alisai.comandi")

# (nome, argomento, descrizione)
ELENCO = [
    ("aiuto", "", "Elenco di tutti i comandi"),
    ("claude", "domanda | auto | chiedi | off | free", "Chiede a Claude (o ne cambia l'uso: auto, chiedi, off; free = solo servizi gratuiti)"),
    ("hermes", "domanda", "Chiede a Hermes (servizio esterno isolato: niente strumenti né dati di casa). «/hermes cerca …» per una ricerca lunga, «/hermes lavori» per sapere a che punto è"),
    ("modo", "nome", "Come si comporta AlisAI: Assistente, Programmatore, Umana, Casa, Studio… (senza nome: l'elenco e quello attuale)"),
    ("instinct", "on | off", "Ultra Istinto: tutte le schede insieme sulle domande difficili"),
    ("restart", "", "Riavvia AlisAI (chiede conferma)"),
    ("stato", "", "Cervello, schede, strumenti e dispositivi collegati"),
    ("diario", "", "Gli ultimi problemi di AlisAI, con causa e rimedio (solo proprietario)"),
    ("salute", "", "Cosa funziona e cosa no, a semafori (solo proprietario)"),
    ("ricorda", "cosa", "Memorizza un fatto (impara dove classificarlo)"),
    ("foto", "cosa", "Cerca e ricevi una foto dal NAS"),
    ("doc", "cosa", "Cerca e ricevi un documento dal NAS"),
    ("file", "cosa", "Cerca e ricevi un file qualsiasi dal NAS"),
    ("privacy", "", "Cosa è uscito dal computer (già oscurato)"),
    ("compatta", "", "Riassume la conversazione in corso e tiene solo gli ultimi messaggi (lo faccio anche da sola quando diventa lunga)"),
    ("nuova", "", "Inizia una conversazione nuova (quella di prima resta salvata)"),
    ("contesto", "", "Quanto è lunga la conversazione che sto leggendo e se conviene compattarla"),
    ("ascolta", "on | off", "Discord: sessione di apprendimento dalla stanza vocale (on = inizia, off = finisce; le proposte vanno approvate)"),
    ("modi", "", "Le modalità di AlisAI su Discord e se sono accese"),
    ("ospiti", "on | off", "Discord: risponde anche agli altri nella stanza (modalità ospite blindata)"),
    ("altri", "on | off", "Discord: ascolta e trascrive anche gli altri (solo in memoria RAM)"),
    ("impara", "on | off", "Discord: impara dalla tua voce (ricordi e stile)"),
    ("chiamata", "on | off", "Discord: risponde solo se dici «Alisa»"),
    ("voce", "on | off", "Discord: stanze vocali (ascolta, risponde a voce; entra quando glielo chiedi)"),
    ("segui", "on | off", "Discord: entra da sola nella stanza quando entri tu (spento: entra solo se glielo chiedi)"),
    ("azioni", "on | off", "Discord: azioni sul server (spostare, silenziare, scrivere, creare canali)"),
    ("scheda", "on | off", "Usa la scheda video del PC anche in gioco o con lo schermo condiviso (con /server on non serve)"),
    ("umana", "on | off | 0-3", "Discord: conversazione libera a livelli: 0 spenta, 1 ascolta, 2 reagisce (raramente), 3 risponde anche senza «Alisa» (on = 3)"),
    ("muto", "on | off", "Discord: la metto in silenzio (non parlo e non ascolto gli altri)"),
    ("zitta", "", "Discord: sto zitta ma ascolto e imparo da quello che dite (per tornare: /riprendi)"),
    ("riprendi", "", "Discord: torno a parlare dopo /zitta o /muto"),
    ("server", "on | off", "Discord: ragiono sulla V100 del server (on) o sulla scheda del PC (off)"),
    ("discord", "raggiungi <nome> | esci | chi", "Discord: raggiunge una persona nella sua stanza vocale, esce, o dice chi c'è sul server"),
    ("modalita", "ibrido | locale | claude", "Dove ragiona AlisAI"),
    ("strumenti", "", "Gli strumenti disponibili"),
    ("skill", "", "Le abilità aggiunte"),
    ("ricarica", "", "Ricarica le abilità senza riavviare"),
]
NOMI = {c[0] for c in ELENCO} | {"approva", "rifiuta", "istinto", "abilita"}


# modalità con interruttore: comando -> (chiave in Impostazioni, nome per l'utente)
MODI = {
    "ospiti": ("discord.ospiti", "Risposta agli ospiti"),
    "altri": ("discord.ascolta_altri", "Ascolto degli altri"),
    "impara": ("discord.impara_voce", "Apprendimento dalla tua voce"),
    "chiamata": ("discord.solo_se_chiamata", "Risposta solo se dici «Alisa»"),
    "voce": ("discord.voce", "Stanze vocali"),
    "segui": ("discord.segui_auto", "Ingresso da sola nelle stanze vocali"),
    "azioni": ("discord.admin", "Azioni sul server"),
    "scheda": ("governor.scheda_pc_sempre", "Scheda video del PC sempre in uso"),
    "server": ("discord.preferisci_server", "Discord sulla V100 del server"),
}
LIVELLI_UMANA = ("spenta", "ascolta (sente, non interviene)", "reagisce (interviene raramente)", "risponde (conversa libera)")
ON = ("on", "si", "sì", "attiva", "accendi", "accesa", "acceso", "1")
OFF = ("off", "no", "spegni", "disattiva", "spenta", "spento", "stop", "basta", "0")


def _stato_modo(core, chiave: str) -> bool:
    from alisai.impostazioni import PREDEFINITI, _get
    v = _get(core.cfg, chiave)
    return bool(PREDEFINITI.get(chiave, False) if v is None else v)


def _modi(core, client, cmd: str, arg: str):
    """/modi e i comandi on/off di ogni modalità. Cambiano le Impostazioni (restano anche dopo il riavvio)."""
    bot = getattr(core, "discord", None)
    chi = bot.admin.da_client(client) if bot is not None else None
    if cmd == "modi":
        righe = [f"{'🟢' if _stato_modo(core, k) else '⚪'} /{c} — {n}" for c, (k, n) in MODI.items()]
        from alisai.impostazioni import livello_umana
        lv = livello_umana(core.cfg)
        righe.append(f"{'🟢' if lv else '⚪'} /umana — Conversazione libera: livello {lv} ({LIVELLI_UMANA[lv]})")
        if bot is not None and bot._sessione:
            righe.append("   (durante la sessione /ascolta l'effetto è limitato al livello 1 e rispondo solo se mi chiami)")
        if bot is not None:
            righe.append(f"{'⚪' if bot._muto else '🟢'} /muto — Parlo e ascolto (⚪ = in silenzio)")
            righe.append(f"{'🟢' if bot._sessione else '⚪'} /ascolta — Sessione di apprendimento in corso")
        return ("risposta", "Modalità (🟢 accesa, ⚪ spenta). Usa /nome on oppure /nome off:\n" + "\n".join(righe))
    if chi is None:
        return ("risposta", "Solo il proprietario e le persone autorizzate possono cambiare le modalità.")
    a = arg.strip().lower()
    if cmd in ("zitta", "riprendi"):
        if bot is None:
            return ("risposta", "Discord non è disponibile su questo dispositivo.")
        if cmd == "zitta":
            bot._parla("Va bene, sto zitta e ascolto. Imparo da quello che dite. Dì Alisa, riprendi, quando vuoi.")
            return ("risposta", bot.comando("ascolta"))
        return ("risposta", bot.comando("riprendi"))
    if cmd == "muto":
        if bot is None:
            return ("risposta", "Discord non è disponibile su questo dispositivo.")
        if a in ON or not a:
            return ("risposta", bot.comando("muta"))
        if a in OFF:
            return ("risposta", bot.comando("riprendi"))
        return ("risposta", "Uso: /muto on (mi metto in silenzio) · /muto off (riprendo)")
    if cmd == "umana":
        from alisai import impostazioni
        lv = impostazioni.livello_umana(core.cfg)
        if not a:
            return ("risposta", f"Conversazione libera: livello {lv} ({LIVELLI_UMANA[lv]}). Usa /umana on · off · 0 · 1 · 2 · 3.")
        if a in ON and a != "1":
            nuovo = 3
        elif a in OFF and a != "0":
            nuovo = 0
        elif a in ("0", "1", "2", "3"):
            nuovo = int(a)
        else:
            return ("risposta", "Uso: /umana on (=3) · /umana off (=0) · /umana 1 ascolta · 2 reagisce · 3 risponde")
        impostazioni.salva(core, {"discord.umana": str(nuovo)}, {})
        log.warning("modalità umana livello %d da %s", nuovo, chi[1])
        extra = " (durante la sessione /ascolta resta al livello 1)" if nuovo > 1 and bot is not None and bot._sessione else ""
        return ("risposta", f"Conversazione libera: livello {nuovo} ({LIVELLI_UMANA[nuovo]}){extra}.")
    chiave, nome = MODI[cmd]
    if not a:
        return ("risposta", f"{nome}: {'accesa' if _stato_modo(core, chiave) else 'spenta'}. Usa /{cmd} on oppure /{cmd} off.")
    if a not in ON + OFF:
        return ("risposta", f"Uso: /{cmd} on · /{cmd} off")
    on = a in ON
    from alisai import impostazioni
    impostazioni.salva(core, {chiave: on}, {})
    log.warning("modalità %s %s da %s", cmd, "accesa" if on else "spenta", chi[1])
    return ("risposta", f"{nome}: {'accesa' if on else 'spenta'}.")


def aiuto() -> str:
    righe = [f"/{n}" + (f" <{a}>" if a else "") + f" — {d}" for n, a, d in ELENCO]
    return "Comandi:\n" + "\n".join(righe)


def esegui(core, client, text: str):
    cmd, _, arg = text[1:].partition(" ")
    cmd, arg = cmd.lower().split("@")[0], arg.strip()   # Telegram può scrivere /stato@nomebot
    if cmd in ("aiuto", "help", "comandi", "start") and not arg:
        return ("risposta", aiuto())
    if cmd == "claude":
        if not arg:
            return ("risposta", "Scrivi /claude e la domanda, oppure /claude auto | chiedi | off per scegliere quando usarlo.")
        if arg.lower() in ("auto", "chiedi", "off", "free"):
            return ("risposta", core.set_claude_policy(arg.lower()))
        return ("testo", "chiedi a Claude, " + arg)   # passa dallo scudo privacy come ogni domanda a Claude
    if cmd == "hermes":
        if not arg:
            return ("risposta", "Scrivi /hermes e la domanda. È un servizio esterno isolato (server di casa): "
                                 "riceve solo la domanda, mai i tuoi dati di casa né gli strumenti.")
        if re.match(r"(?:cerca|ricerca|lavoro)\b", arg, re.I):   # /hermes cerca …: lavoro lungo, con avviso alla fine
            return ("testo", "fai fare a Hermes " + re.sub(r"^lavoro\b[: ]*", "", arg, flags=re.I))
        if arg.lower() in ("lavori", "stato"):
            return ("testo", "a che punto è Hermes")
        return ("testo", "chiedi a Hermes, " + arg)   # servizio dedicato, separato da Claude: passa comunque dallo scudo privacy
    if cmd == "modo":   # /modo [nome]: stesso modo per app, Telegram e Discord della stessa persona
        from alisai import modi
        return ("risposta", modi.comando(core, getattr(client, "user", "") or "", arg))
    if cmd in ("instinct", "istinto"):
        a = arg.lower()
        if a in ("on", "attiva", "si", "sì"):
            return ("risposta", core.set_legion(True))
        if a in ("off", "spegni", "disattiva", "no"):
            return ("risposta", core.set_legion(False))
        return ("risposta", f"Ultra Istinto è {'attivo' if core.brain.legion else 'spento'}. Usa /instinct on oppure /instinct off.")
    if cmd == "restart":
        canale = (getattr(client, "kind", "") or "").lower()
        if canale in ("discord", "telegram") and not _stato_modo(core, f"{canale}.perm_pc"):
            return ("risposta", "I comandi sul PC e sul server da questo canale sono disattivati nelle Impostazioni → Canali.")
        if not core.confirm("Riavvio AlisAI sul server? Per qualche secondo non risponderò."):
            return ("risposta", "Va bene, non riavvio.")
        if getattr(core, "standalone", False):   # un solo PC: AVVIA.cmd rilancia il programma con il codice 3
            import threading
            threading.Thread(target=core._reset_servizio, args=("",), daemon=True).start()
            return ("risposta", "Mi riavvio: torno tra qualche secondo.")
        try:   # un secondo di margine per far arrivare la risposta; poi il riavvio lo fa il docker dell'host
            subprocess.Popen(["nsenter", "-t", "1", "-m", "--", "sh", "-c", "sleep 2; docker restart alisai"],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            log.warning("restart: %s", e)
            return ("risposta", "Non riesco a riavviare da qui: " + str(e))
        return ("risposta", "Mi riavvio: torno tra circa mezzo minuto.")
    if cmd == "discord":
        bot = getattr(core, "discord", None)
        if bot is None or bot._client is None:
            return ("risposta", "Discord non è collegato in questo momento.")
        chi = bot.admin.da_client(client)
        if chi is None:
            return ("risposta", "Solo il proprietario e le persone autorizzate possono usare /discord.")
        a = arg.strip()
        if a.lower() in ("esci", "vai via", "disconnetti"):
            return ("risposta", bot.comando("esci"))
        if a.lower() in ("chi", "chi c'è", "presenti", "server"):
            return ("risposta", bot.admin.prova("chi c'è sul server", chi[0], chi[1]) or bot.chi_ce())
        m = a.split(None, 1)
        if len(m) == 2 and m[0].lower() in ("raggiungi", "vai", "raggiungere"):
            return ("risposta", bot.admin.prova("raggiungi " + m[1], chi[0], chi[1]) or "Non ho capito chi raggiungere.")
        if a:   # «/discord Mario_99» o «/discord Giada»: il solo nome vale come «raggiungi»
            return ("risposta", bot.admin.prova("raggiungi " + a, chi[0], chi[1]) or "Non ho capito chi raggiungere.")
        return ("risposta", "Uso: /discord <nome> · /discord raggiungi <nome> · /discord esci · /discord chi")
    if cmd in ("diario", "salute"):
        if (getattr(client, "user", "") or "").lower() not in ("", str(core.cfg.get("nome_utente", "")).lower()):
            return ("risposta", "Il diario lo vede solo il proprietario.")
        try:
            from alisai import diario, salute
            return ("risposta", salute.per_comando(core) if cmd == "salute" else diario.per_comando())
        except Exception:  # noqa: BLE001
            log.warning("comando %s", cmd, exc_info=True)
            return ("risposta", "Non riesco a leggere il diario in questo momento.")
    if cmd in ("compatta", "nuova", "contesto"):
        from alisai import conversazioni as cv
        pers = cv.persona(core.memory, getattr(client, "user", "") or None)
        cid = cv.corrente(core.memory, pers)
        if cmd == "nuova":
            cv.nuova(core.memory, pers)
            return ("risposta", "Ok, conversazione nuova. Quella di prima resta salvata nell'elenco.")
        st = cv.stima_contesto(core.memory, pers, cid)
        if cmd == "contesto":
            return ("risposta", f"Conversazione in corso: {st.get('messaggi', 0)} messaggi non compattati, circa {st.get('token', 0)} token letti a ogni risposta."
                                + (" Conviene compattarla: /compatta." if st.get("fuori") else "")
                                + f" Si compatta da sola oltre {cv.AUTO_MESSAGGI} messaggi o {cv.AUTO_TOKEN} token.")
        try:
            r = cv.compatta(core, pers, cid)
        except (ValueError, KeyError) as e:
            return ("risposta", str(e))
        except Exception as e:  # noqa: BLE001
            log.warning("compatta", exc_info=True)
            return ("risposta", f"Non riesco a compattare adesso: {e}")
        return ("risposta", f"Fatto: ho riassunto {r['messaggi']} messaggi, da circa {r['prima']} a {r['dopo']} token.")
    if cmd == "modi" or cmd in MODI or cmd in ("muto", "umana", "zitta", "riprendi"):
        return _modi(core, client, cmd, arg)
    if cmd == "ascolta":
        bot = getattr(core, "discord", None)
        if bot is None:
            return ("risposta", "Discord non è disponibile su questo dispositivo.")
        if (getattr(client, "user", "") or "").lower() not in ("", str(core.cfg.get("nome_utente", "")).lower()):
            return ("risposta", "La sessione di apprendimento la può avviare solo il proprietario.")
        r = bot.sessione("ferma" if arg.lower() in ("stop", "basta", "fine", "off", "ferma", "spegni", "no") else "avvia")
        bot._parla_async(r)   # lo dice anche a voce nella stanza: chi c'è deve sapere che sta imparando
        return ("risposta", r)
    if cmd == "ricorda":
        return ("testo", "ricorda che " + arg) if arg else ("risposta", "Scrivi cosa devo ricordare: /ricorda la caldaia va controllata a marzo")
    if cmd in ("foto", "doc", "file"):
        canale = (getattr(client, "kind", "") or "").lower()
        if canale in ("discord", "telegram") and not _stato_modo(core, f"{canale}.perm_file"):
            return ("risposta", "La ricerca e l'invio di file da questo canale sono disattivati nelle Impostazioni → Canali.")
        if not arg:
            return ("risposta", f"Scrivi cosa cerchi: /{cmd} passaporto")
        nome = {"foto": "la foto", "doc": "il documento", "file": "il file"}[cmd]
        return ("testo", f"mandami {nome} {arg}")
    if cmd == "privacy":
        from alisai import privacy
        voci = privacy.leggi(8)
        if not voci:
            return ("risposta", "Dall'ultimo registro non è uscito niente dal computer.")
        import time
        righe = [f"• {time.strftime('%d/%m %H:%M', time.localtime(v.get('t', 0)))} → {v.get('dest', '?')}: {str(v.get('anteprima', ''))[:90]}"
                 for v in voci]
        return ("risposta", "Ultime uscite (dati personali già oscurati):\n" + "\n".join(righe))
    return None
