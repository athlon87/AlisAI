"""Centro permessi: le integrazioni e i permessi sparsi nelle Impostazioni, in un colpo d'occhio.

Non duplica niente: ogni interruttore chiama i meccanismi che già ci sono
 - `impostazioni.salva` (stesso file di config_utente.yaml, applicazione immediata),
 - `Core.set_claude_policy` (Claude / FREE),
 - `Core.set_hey` (microfono «Hey Alisa»),
 - `scelte.tutto_locale` / `scelte.torna_come_prima` (modalità «tutto locale»).
Alla pagina non arriva mai una chiave, un token o un indirizzo: solo nome, descrizione e stato.
Backend: GET/POST /api/permessi (solo proprietario, come le Impostazioni).
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger("permessi")

# (id, gruppo, icona, nome, descrizione, tipo, chiave)
#  tipo: "bool" = voce booleana di impostazioni.py · "claude" · "free" · "hey" · "lettura" (solo stato, si configura nelle Impostazioni)
CARTE = [
    ("claude", "Servizi esterni", "☁", "Claude e servizio esterno", "Per le domande difficili. Connesso = ti chiedo prima di usarlo; spento = solo se me lo ordini tu.", "claude", ""),
    ("free", "Servizi esterni", "🆓", "FREE (IA gratuita)", "Un servizio gratuito già configurato, con la sola domanda: mai ricordi né dati di casa.", "free", ""),
    ("hermes", "Servizi esterni", "🪽", "Hermes (server di casa)", "L'IA esterna FREE del tuo server: risponde e fa ricerche lunghe o ricorrenti sul web. Si spegne da sola con «Tutto locale»; la chiave si gestisce in Impostazioni.", "lettura", "hermes"),
    ("maestro", "Servizi esterni", "🎓", "Regole dalla Palestra a un'IA esterna", "Spento: le regole le scrive il modello di casa. Acceso: può chiederle a un servizio esterno.", "bool", "palestra.maestro_esterno"),
    ("discord", "Canali", "🎮", "Discord", "Il bot risponde ai messaggi e alle stanze vocali.", "bool", "discord.attivo"),
    ("discord_pc", "Canali", "🖥", "Discord · comandare PC e server", "Azioni sul computer e sul server da Discord.", "bool", "discord.perm_pc"),
    ("discord_file", "Canali", "📎", "Discord · file e documenti", "Ricevere file dal NAS e leggere gli allegati mandati in chat.", "bool", "discord.perm_file"),
    ("discord_casa", "Canali", "💡", "Discord · domotica", "Luci, porte e dispositivi di casa da Discord.", "bool", "discord.perm_casa"),
    ("telegram", "Canali", "✈", "Telegram", "Il bot riceve e invia messaggi, promemoria e avvisi.", "bool", "telegram.attivo"),
    ("telegram_pc", "Canali", "🖥", "Telegram · comandare PC e server", "Azioni sul computer, sul server e /restart da Telegram.", "bool", "telegram.perm_pc"),
    ("telegram_file", "Canali", "📎", "Telegram · foto e documenti", "Cercare, inviare e ricevere file (/foto, /doc, /file).", "bool", "telegram.perm_file"),
    ("telegram_casa", "Canali", "💡", "Telegram · domotica", "Luci, porte e dispositivi di casa da Telegram.", "bool", "telegram.perm_casa"),
    ("ha", "Casa e automazioni", "🏠", "Home Assistant · comandi rapidi", "I comandi brevi di casa li esegue direttamente Home Assistant, senza passare dal modello.", "bool", "home_assistant.assist_veloce"),
    ("ha_stato", "Casa e automazioni", "🔌", "Home Assistant (collegamento)", "Indirizzo e token si gestiscono nelle Impostazioni → Casa.", "lettura", "ha"),
    ("n8n", "Casa e automazioni", "🔀", "n8n (automazioni)", "I flussi che posso lanciare, sempre con conferma. L'indirizzo si gestisce nelle Impostazioni.", "lettura", "n8n"),
    ("posta", "Posta e calendario", "✉", "Mail importanti", "Sola lettura: mittente e oggetto delle mail non lette, mascherate.", "bool", "sentinelle.mail.attiva"),
    ("consegne", "Posta e calendario", "📦", "Spedizioni", "Legge solo gli oggetti delle mail di conferma dei corrieri.", "bool", "sentinelle.consegne.attiva"),
    ("calendari", "Posta e calendario", "📅", "Calendari", "Ti avvisa poco prima di un appuntamento (sola lettura).", "bool", "sentinelle.calendari.attiva"),
    ("nas", "Cartelle e microfono", "🗄", "Cartelle del NAS e documenti", "Indicizza le cartelle indicate per cercare nei tuoi documenti.", "bool", "archivio.attivo"),
    ("rebrain_nas", "Cartelle e microfono", "🗂", "Rebrain legge l'indice del NAS", "Solo nomi di cartelle, tipi e date: non guarda dentro i file.", "bool", "rebrain.nas"),
    ("hey", "Cartelle e microfono", "🎙", "Microfono · «Hey Alisa»", "Il programma sul PC ascolta la parola di attivazione e risponde da solo.", "hey", ""),
]
_PER_ID = {c[0]: c for c in CARTE}


def _bool(core, chiave: str) -> bool:
    from alisai import impostazioni
    v = impostazioni._get(core.cfg, chiave)
    if v is None:
        v = impostazioni.PREDEFINITI.get(chiave, False)
    return v in (True, "true", "True", 1)


def _stato_lettura(core, chiave: str) -> tuple[bool, str]:
    b = core.brain
    if chiave == "hermes":
        if b.tutto_locale:
            return False, "Spento da «Tutto locale»"
        return (True, "Pronto") if b._hermes is not None else (False, "Non configurato")
    if chiave == "ha":
        ok = bool(os.environ.get("HA_TOKEN")) and bool(str(core.cfg.get_path("home_assistant.url", "") or "").strip())
        return ok, "Collegato" if ok else "Non configurato"
    if chiave == "n8n":
        ok = bool(str(core.cfg.get_path("n8n.url", "") or "").strip())
        return ok, "Collegato" if ok else "Non configurato"
    return False, ""


def elenco(core) -> dict:
    b = core.brain
    tl = bool(b.tutto_locale)
    carte = []
    for cid, gruppo, icona, nome, desc, tipo, chiave in CARTE:
        stato, nota, blocco = False, "", ""
        if tipo == "bool":
            stato = _bool(core, chiave)
            if tl and chiave == "palestra.maestro_esterno":
                stato, blocco = False, "Bloccato da «Tutto locale»"
        elif tipo == "claude":
            stato = b.claude_policy in ("auto", "chiedi") and not tl
            if tl:
                blocco = "Bloccato da «Tutto locale»"
            elif not b.claude_available:
                blocco = "Non configurato: manca la chiave"
        elif tipo == "free":
            stato = b.claude_policy == "free" and not tl
            if tl:
                blocco = "Bloccato da «Tutto locale»"
            elif not b.free_disponibile and b.claude_policy != "free":
                from alisai import cloud
                if not cloud.servizi_free():
                    blocco = "Nessun servizio gratuito configurato"
        elif tipo == "hey":
            stato = bool(core.hey_attivo())
        elif tipo == "lettura":
            stato, nota = _stato_lettura(core, chiave)
            blocco = "Sola lettura"
        carte.append({"id": cid, "gruppo": gruppo, "icona": icona, "nome": nome, "desc": desc, "stato": bool(stato),
                      "nota": nota, "blocco": blocco, "fisso": tipo == "lettura"})
    return {"tutto_locale": tl, "carte": carte,
            "gruppi": list(dict.fromkeys(c[1] for c in CARTE))}


def imposta(core, cid: str, on: bool, conferma: bool = False) -> dict:
    """Cambia un permesso. Ritorna {ok, msg}; mai chiavi o indirizzi."""
    from alisai import impostazioni, scelte
    b = core.brain
    if cid == "tutto_locale":
        if on:
            return {"ok": True, "msg": scelte.tutto_locale()}
        if not conferma:   # riapre l'uscita dei dati: come «torna come prima» (dangerous=True) serve il sì esplicito
            return {"ok": False, "serve_conferma": True,
                    "msg": ("Riapro l'uscita dei dati: Claude, FREE, Hermes e la voce tornano come prima di «tutto locale» "
                            "e le domande potranno di nuovo uscire dal computer. Confermi?")}
        return {"ok": True, "msg": scelte.torna_come_prima()}
    c = _PER_ID.get(cid)
    if not c or c[5] == "lettura":
        return {"ok": False, "msg": "Questo permesso non si cambia da qui."}
    tipo, chiave = c[5], c[6]
    if tipo in ("claude", "free") or chiave == "palestra.maestro_esterno":
        if b.tutto_locale and on:
            return {"ok": False, "msg": "Sono in «Tutto locale»: prima riapri l'uscita dei dati."}
    if tipo == "bool":
        impostazioni.salva(core, {chiave: bool(on)}, {})
        return {"ok": True, "msg": "Fatto."}
    if tipo == "claude":
        impostazioni.salva(core, {"cervello.claude_uso": "chiedi" if on else "off"}, {})
        return {"ok": True, "msg": "Claude: ti chiedo prima di usarlo." if on else "Claude spento: solo se me lo ordini tu."}
    if tipo == "free":
        if on:
            impostazioni.salva(core, {"cervello.claude_uso": "free"}, {})
        elif b.claude_policy == "free":
            impostazioni.salva(core, {"cervello.claude_uso": "off"}, {})
        return {"ok": True, "msg": "Fatto."}
    if tipo == "hey":
        core.set_hey(bool(on))
        return {"ok": True, "msg": "Fatto."}
    return {"ok": False, "msg": "Permesso sconosciuto."}
