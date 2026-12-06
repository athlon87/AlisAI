"""Account dei servizi esterni (Gmail, Calendar, Telegram, Discord, WhatsApp, Twitch...).

Le credenziali stanno solo sul server, in dati/account.json (leggibile solo da root). All'app non tornano mai:
riceve soltanto quali campi sono impostati.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from pathlib import Path

from alisai.config import DATA

log = logging.getLogger("servizi")
FILE = DATA / "account.json"
_lock = threading.Lock()

# schema mostrato nella finestra Account dell'app: campi, segreti e istruzioni passo passo
SERVIZI = {
    "gmail": {
        "nome": "Gmail", "icona": "✉", "per_utente": True,
        "campi": {"email": ("Indirizzo Gmail", False), "password_app": ("Password per le app (16 lettere)", True)},
        "aiuto": "1) Attiva la verifica in due passaggi sull'account Google. 2) Vai su myaccount.google.com/apppasswords, "
                 "crea una password chiamata «AlisAI» e incollala qui (non è la tua password di Google).",
        "link": "https://myaccount.google.com/apppasswords",
    },
    "calendario": {
        "nome": "Google Calendar", "icona": "📅", "per_utente": True,
        "campi": {"ical": ("Indirizzo segreto in formato iCal", True)},
        "aiuto": "Google Calendar sul computer → ⚙ Impostazioni → il tuo calendario → «Integra calendario» → copia "
                 "«Indirizzo segreto in formato iCal». AlisAI potrà leggere gli appuntamenti (non modificarli).",
        "link": "https://calendar.google.com/calendar/r/settings",
    },
    "telegram": {
        "nome": "Telegram", "icona": "✈", "per_utente": False,
        "campi": {"token": ("Token del bot (da @BotFather)", True)},
        "aiuto": "Su Telegram apri @BotFather, scrivi /newbot, scegli un nome e copia qui il token. Poi scrivi al tuo bot "
                 "/collega CODICE (il codice compare qui sotto dopo il salvataggio): solo chi si collega così può usarlo.",
        "link": "https://t.me/BotFather",
    },
    "discord": {
        "nome": "Discord", "icona": "🎮", "per_utente": False,
        "campi": {"webhook": ("URL del webhook del canale", True)},
        "aiuto": "Nel tuo server Discord: impostazioni del canale → Integrazioni → Webhook → Nuovo webhook → Copia URL. "
                 "AlisAI potrà mandare avvisi e messaggi in quel canale.",
        "link": "https://support.discord.com/hc/it/articles/228383668",
    },
    "whatsapp": {
        "nome": "WhatsApp (notifiche)", "icona": "💬", "per_utente": True,
        "campi": {"telefono": ("Numero con prefisso, es. +39333…", False), "apikey": ("API key di CallMeBot", True)},
        "aiuto": "Aggiungi in rubrica +34 644 66 32 62 e mandagli su WhatsApp «I allow callmebot to send me messages»: "
                 "ti risponde con la API key. Servizio gratuito di terzi, solo per ricevere notifiche.",
        "link": "https://www.callmebot.com/blog/free-api-whatsapp-messages/",
    },
    "twitch": {
        "nome": "Twitch", "icona": "📺", "per_utente": False,
        "campi": {"client_id": ("Client ID", False), "client_secret": ("Client Secret", True),
                  "canali": ("Canali da seguire, separati da virgola", False)},
        "aiuto": "dev.twitch.tv/console → Registra la tua applicazione (URL di reindirizzamento: http://localhost, "
                 "categoria: Other) → copia Client ID e genera un Client Secret.",
        "link": "https://dev.twitch.tv/console/apps",
    },
    "mqtt": {
        "nome": "MQTT (Zigbee2MQTT, Shelly, Tasmota…)", "icona": "📡", "per_utente": False,
        "campi": {"broker": ("Indirizzo del broker, es. 192.168.1.5:1883", False), "utente": ("Utente (se serve)", False), "password": ("Password (se serve)", True)},
        "aiuto": "MQTT è il «linguaggio» di molti dispositivi smart (Zigbee2MQTT, Shelly, Tasmota, sensori fai-da-te). 1) Serve un broker MQTT in casa "
                 "(per esempio Mosquitto, anche dentro Home Assistant o su Unraid). 2) Scrivi qui il suo indirizzo e la porta (di solito 1883; 8883 se usa TLS). "
                 "3) Utente e password solo se il broker li richiede. Poi puoi dire «che temperatura segna il sensore del garage?» o «accendi la presa della cantina»: "
                 "leggere è libero, scrivere chiede sempre conferma. Solo broker nella rete di casa.",
        "link": "https://mosquitto.org/",
    },
    "mikrotik": {
        "nome": "Router MikroTik (solo lettura)", "icona": "🌐", "per_utente": False,
        "campi": {"url": ("Indirizzo del router, es. https://192.168.1.1", False), "utente": ("Utente creato apposta sul router", False),
                  "password": ("Password di quell'utente", True), "impronta": ("Impronta SHA-256 del certificato del router", False),
                  "controlli": ("Cosa controllare: nome=indirizzo; …", False),
                  "iot_prefisso": ("Inizio degli indirizzi della rete IoT, se ne hai una separata (es. 192.168.50.)", False)},
        "aiuto": "Dà al bot Telegram il menu «Rete» (internet, carico, dispositivi, accessi falliti), solo per te e solo in lettura. "
                 "1) Sul router crea un utente in un gruppo senza scrittura né riavvio e attiva l'API web HTTPS solo per il server: i comandi sono in server/ROUTER_MIKROTIK.md. "
                 "2) La password la scrivi tu qui, mai in chat. 3) L'impronta la leggi sul router (/certificate print detail) e deve coincidere con quella del certificato. "
                 "4) «Cosa controllare»: per esempio Stampante=192.168.1.50; DNS=192.168.1.3. Solo rete di casa.",
        "link": "",
    },
    "ifttt": {
        "nome": "IFTTT (Webhooks)", "icona": "🔗", "per_utente": False,
        "campi": {"chiave": ("Chiave dei Webhooks", True)},
        "aiuto": "IFTTT collega migliaia di servizi (Alexa, Google Home, SmartThings, Tuya, notifiche…). 1) Crea un account su ifttt.com. "
                 "2) Apri ifttt.com/maker_webhooks → «Documentation»: in alto c'è la tua chiave, copiala qui. "
                 "3) Crea un'applet «If This: Webhooks → Receive a web request» con un nome evento (per esempio luce_salotto) e «Then That» ciò che vuoi. "
                 "Poi dici «lancia luce_salotto su IFTTT». ⚠ Il comando esce da casa verso IFTTT: chiede sempre conferma e i dati sensibili vengono oscurati. Il piano gratuito ha pochissime applet.",
        "link": "https://ifttt.com/maker_webhooks",
    },
    "openhab": {
        "nome": "openHAB", "icona": "🏡", "per_utente": False,
        "campi": {"url": ("Indirizzo di openHAB, es. http://192.168.1.5:8080", False), "token": ("Token API (se l'hai creato)", True)},
        "aiuto": "Se usi openHAB invece di Home Assistant. 1) In openHAB apri il tuo profilo (in basso a sinistra) → «Create new API token» e copialo qui. "
                 "2) Scrivi l'indirizzo di openHAB nella tua rete (porta 8080 di solito). Poi comandi gli «item» a voce («accendi la luce della cucina»). Solo rete di casa.",
        "link": "https://www.openhab.org/docs/configuration/apitokens.html",
    },
    "hue": {
        "nome": "Philips Hue (Hue Bridge)", "icona": "💡", "per_utente": False,
        "campi": {"bridge": ("Indirizzo del Bridge, es. 192.168.1.30", False), "chiave": ("Chiave applicazione", True)},
        "aiuto": "Per comandare le luci Hue senza Home Assistant. 1) Trova l'indirizzo del Bridge (app Hue → Impostazioni → Bridge, o il tuo router). "
                 "2) Apri nel browser https://INDIRIZZO/debug/clip.html, e in «URL» scrivi /api, in «Message Body» {\"devicetype\":\"alisai\"}, "
                 "premi il tasto rotondo sul Bridge e subito «POST»: nella risposta c'è il campo «username», quella è la chiave. 3) Incolla qui indirizzo e chiave. Solo rete di casa.",
        "link": "https://developers.meethue.com/develop/get-started-2/",
    },
    "dispositivi_lan": {
        "nome": "Shelly, Tasmota, WLED (diretti, in casa)", "icona": "🔌", "per_utente": False,
        "campi": {"elenco": ("Dispositivi: nome=tipo@indirizzo; …", False)},
        "aiuto": "Prese, relè e strisce LED che si comandano direttamente nella rete di casa, senza cloud e senza Home Assistant. "
                 "1) Dai al dispositivo un indirizzo fisso (dal router). 2) Scrivi l'elenco così: luce salotto=shelly@192.168.1.40; presa cantina=tasmota@192.168.1.41; led scrivania=wled@192.168.1.42 "
                 "(tipi: shelly, tasmota, wled). 3) Dì «accendi la presa della cantina» o «led scrivania al 40%». Su Tasmota non deve essere impostata una password web.",
        "link": "",
    },
    "pihole": {
        "nome": "Pi-hole (blocco pubblicità)", "icona": "🛡", "per_utente": False,
        "campi": {"url": ("Indirizzo di Pi-hole, es. http://192.168.1.3", False), "password": ("Password web (o token API per Pi-hole 5)", True)},
        "aiuto": "Per mettere in pausa il blocco pubblicità a voce («disattiva Pi-hole per 10 minuti») e riaccenderlo. 1) Scrivi l'indirizzo di Pi-hole nella tua rete. "
                 "2) Pi-hole 6: la password con cui entri nella sua pagina (meglio una «password per le app» da Impostazioni → Web). "
                 "Pi-hole 5: il token da Impostazioni → API. Solo rete di casa; disattivarlo chiede sempre conferma.",
        "link": "https://docs.pi-hole.net/api/",
    },
    "ntfy": {
        "nome": "Notifiche sul telefono (ntfy, senza account)", "icona": "🔔", "per_utente": False,
        "campi": {"argomento": ("Nome dell'argomento (lungo e segreto)", True), "server": ("Server (vuoto = ntfy.sh)", False)},
        "aiuto": "Alisa può mandarti una notifica sul telefono, senza creare account. 1) Installa l'app «ntfy» (Android, iPhone). "
                 "2) Inventa un nome lungo e difficile da indovinare, per esempio alisai-k7x2m9qf4tz8 (almeno 12 caratteri: chi lo conosce legge i messaggi). "
                 "3) Nell'app tocca «+» e iscriviti allo stesso nome, poi incollalo qui. ⚠ Il testo passa dal server pubblico ntfy.sh: per questo chiede sempre conferma, oscura i dati sensibili e non va usato per cose riservate. "
                 "Puoi usare un tuo server ntfy (scrivi qui il suo indirizzo https).",
        "link": "https://ntfy.sh/",
    },
    "upnp": {
        "nome": "UPnP / DLNA (TV, casse, router)", "icona": "📺", "per_utente": False, "campi": {},
        "aiuto": "Non serve configurare niente: AlisAI cerca da sola nella rete di casa i dispositivi che si fanno trovare (smart TV, casse e lettori DLNA, router) "
                 "e può mettere in pausa, riprendere, fermare, alzare o abbassare il volume e togliere l'audio. Dì «cerca i dispositivi in casa» o «abbassa il volume della TV». "
                 "Sulla TV deve essere attivo il controllo di rete (a volte «Wake on LAN/Bluetooth» o «Controllo con app»). Sul server dentro Docker la ricerca può non vedere nulla.",
        "link": "",
    },
    "alexa": {
        "nome": "Alexa", "icona": "🔊", "per_utente": False, "campi": {},
        "aiuto": "Alexa si collega da Home Assistant: installa da HACS l'integrazione «Alexa Media Player» e accedi con "
                 "l'account Amazon. AlisAI trova da solo gli Echo e potrà farli parlare.",
        "link": "https://github.com/alandtse/alexa_media_player",
    },
    "amazon_deliveroo": {
        "nome": "Amazon e Deliveroo", "icona": "📦", "per_utente": False, "campi": {},
        "aiuto": "Non hanno un accesso pubblico per gli assistenti: AlisAI segue ordini e consegne leggendo le email "
                 "di conferma su Gmail. Basta collegare Gmail. Non fa acquisti né pagamenti.",
        "link": "",
    },
}


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    except ValueError:
        return {}


def _save(d: dict):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(FILE)


def _key(servizio: str, utente: str) -> str:
    return f"{servizio}:{utente}" if SERVIZI[servizio]["per_utente"] and utente else servizio


def get(servizio: str, utente: str = "") -> dict:
    """Credenziali di un servizio (della persona indicata, se il servizio è personale)."""
    d = _load()
    if SERVIZI.get(servizio, {}).get("per_utente"):
        return d.get(_key(servizio, utente)) or {}
    return d.get(servizio) or {}


def utenti_con(servizio: str) -> list[str]:
    return [k.split(":", 1)[1] for k in _load() if k.startswith(servizio + ":")]


def salva(servizio: str, utente: str, campi: dict) -> None:
    if servizio not in SERVIZI:
        raise ValueError("servizio sconosciuto")
    with _lock:
        d = _load()
        k = _key(servizio, utente)
        cur = d.get(k, {})
        for nome in SERVIZI[servizio]["campi"]:
            v = (campi.get(nome) or "").strip()
            if servizio == "telegram" and nome == "token" and v:
                m = re.search(r"\d{6,}:[A-Za-z0-9_-]{30,}", v)   # toglie spazi, virgolette, «bot» davanti, testo di BotFather
                v = m.group(0) if m else v
            if v:  # un campo lasciato vuoto non cancella quello salvato
                cur[nome] = v
        d[k] = cur
        _save(d)
    log.info("account %s aggiornato (%s)", servizio, utente or "comune")


def rimuovi(servizio: str, utente: str) -> None:
    with _lock:
        d = _load()
        d.pop(_key(servizio, utente), None)
        _save(d)


def set_extra(servizio: str, chiave: str, valore) -> None:
    """Dati interni (es. le chat Telegram collegate), non modificabili dall'app."""
    with _lock:
        d = _load()
        d.setdefault(servizio, {})[chiave] = valore
        _save(d)


def stato(utente: str) -> list[dict]:
    """Per l'app: schema dei servizi e quali campi sono impostati, SENZA i valori segreti."""
    out = []
    for sid, s in SERVIZI.items():
        cur = get(sid, utente)
        campi = [{"id": k, "etichetta": et, "segreto": seg, "impostato": bool(cur.get(k)),
                  "valore": "" if seg else cur.get(k, "")} for k, (et, seg) in s["campi"].items()]
        out.append({"id": sid, "nome": s["nome"], "icona": s["icona"], "aiuto": s["aiuto"], "link": s["link"],
                    "personale": s["per_utente"], "campi": campi,
                    "collegato": bool(s["campi"]) and all(cur.get(k) for k in s["campi"]),
                    "extra": {"codice_telegram": cur.get("codice", "")} if sid == "telegram" else {}})
    return out
