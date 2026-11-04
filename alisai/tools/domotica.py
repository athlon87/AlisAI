"""Domotica alternativa a Home Assistant: MQTT, IFTTT, UPnP/DLNA, openHAB, Philips Hue (logica in alisai/domotica.py)."""
from __future__ import annotations

from alisai import domotica as d
from alisai.tools import tool


def _err(e: Exception) -> str:
    return str(e) if isinstance(e, (RuntimeError, ValueError)) else f"Non ci sono riuscita: {str(e)[:150]}"


@tool("Legge i valori più recenti dei dispositivi su MQTT (Zigbee2MQTT, Shelly, Tasmota, sensori). Per 'che temperatura segna il sensore X', 'stato della presa Y'. "
      "L'argomento può avere i caratteri jolly (es. zigbee2mqtt/garage/#); senza argomento mostra una panoramica.",
      filtro="Argomento o filtro MQTT, es. zigbee2mqtt/# (predefinito: tutto)")
def mqtt_leggi(filtro: str = "#") -> str:
    try:
        v = d.mqtt_leggi(filtro or "#")
    except Exception as e:  # noqa: BLE001
        return _err(e)
    return "\n".join(f"{a}: {m}" for a, m in v) if v else "Nessun messaggio su quell'argomento (il dispositivo non ha pubblicato niente o l'argomento è sbagliato)."


@tool("Manda un comando a un dispositivo su MQTT (es. accendere una presa Tasmota/Shelly/Zigbee2MQTT). Chiede sempre conferma. "
      "Usa prima mqtt_leggi per conoscere l'argomento giusto.", dangerous=True,
      argomento="Argomento preciso, es. zigbee2mqtt/presa_cantina/set", messaggio="Contenuto, es. ON oppure {\"state\":\"ON\"}", mantieni="Se true il broker ricorda il messaggio")
def mqtt_pubblica(argomento: str, messaggio: str, mantieni: bool = False) -> str:
    try:
        d.mqtt_pubblica(argomento, messaggio, mantieni)
    except Exception as e:  # noqa: BLE001
        return _err(e)
    return f"Inviato a {argomento}: {messaggio}."


@tool("Lancia un evento IFTTT (Webhooks): per far partire un'applet che hai creato su IFTTT. ATTENZIONE: esce da casa verso IFTTT; chiede sempre conferma.",
      dangerous=True, evento="Nome dell'evento Webhooks", valore1="Dato facoltativo 1", valore2="Dato facoltativo 2", valore3="Dato facoltativo 3")
def ifttt_lancia(evento: str, valore1: str = "", valore2: str = "", valore3: str = "") -> str:
    try:
        return d.ifttt_lancia(evento, valore1, valore2, valore3)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Cerca nella rete di casa i dispositivi UPnP/DLNA (smart TV, casse, lettori multimediali, router). Per 'cosa c'è in casa', 'cerca la TV'.")
def upnp_cerca() -> str:
    try:
        v = d.upnp_cerca()
    except Exception as e:  # noqa: BLE001
        return _err(e)
    if not v:
        return "Non ho trovato dispositivi UPnP/DLNA (le TV a volte vanno accese e con il controllo di rete attivo)."
    return "\n".join(f"{x['nome']} · {x['tipo']} · {x['ip']}" + (" · controllabile (volume/play)" if any("RenderingControl" in k or "AVTransport" in k for k in x["servizi"]) else "") for x in v[:30])


@tool("Controlla una TV o una cassa UPnP/DLNA: play, pausa, stop, volume (0-100), muto, audio. Per 'abbassa il volume della TV a 20', 'metti in pausa la TV'.",
      dispositivo="Nome o parte del nome del dispositivo (vedi upnp_cerca)", azione="play, pausa, stop, volume, muto, audio", valore="Numero 0-100 per il volume")
def upnp_comando(dispositivo: str, azione: str, valore: str = "") -> str:
    try:
        return d.upnp_comando(dispositivo, azione, valore)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Elenca gli elementi (luci, prese, sensori) di openHAB e il loro stato.", filtro="Parte del nome da cercare (facoltativo)")
def openhab_elenco(filtro: str = "") -> str:
    try:
        v = d.openhab_elenco(filtro)
    except Exception as e:  # noqa: BLE001
        return _err(e)
    return "\n".join(f"{x['name']} ({x.get('label', '')}) [{x.get('type', '')}] = {x.get('state', '')}" for x in v) or "Nessun elemento trovato."


@tool("Manda un comando a un elemento di openHAB (es. ON, OFF, un numero). Per 'accendi la luce della cucina' se usi openHAB.",
      item="Nome dell'elemento (vedi openhab_elenco)", comando="ON, OFF, un valore o una percentuale")
def openhab_comando(item: str, comando: str) -> str:
    try:
        return d.openhab_comando(item, comando)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Elenca le luci Philips Hue (dal Bridge) con stato e luminosità.")
def hue_elenco() -> str:
    try:
        v = d.hue_elenco()
    except Exception as e:  # noqa: BLE001
        return _err(e)
    return "\n".join(f"{x['nome']}: {'accesa' if x['acceso'] else 'spenta'}, {x['luminosita']}%" for x in v) or "Nessuna luce Hue trovata."


@tool("Accende, spegne o regola la luminosità delle luci Philips Hue (senza Home Assistant). Per 'accendi la luce del salotto Hue', 'spegni tutte le luci'.",
      nome="Nome (o parte del nome) della luce, oppure «tutte»", azione="accendi o spegni", luminosita="Luminosità 1-100 (facoltativa)")
def hue_comando(nome: str, azione: str = "", luminosita: int = -1) -> str:
    try:
        return d.hue_comando(nome, azione, luminosita)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Elenca i dispositivi diretti (Shelly, Tasmota, WLED) configurati in casa.")
def dispositivi_lan_elenco() -> str:
    el = d.lan_elenco()
    return "\n".join(f"{n} ({t}, {ip})" for n, (t, ip) in el.items()) or "Nessun dispositivo diretto configurato (Impostazioni → Account → Shelly, Tasmota, WLED)."


@tool("Comanda un dispositivo diretto in casa (presa/relè Shelly o Tasmota, striscia LED WLED), senza Home Assistant: accendi, spegni, inverti, stato; per WLED anche la luminosità. "
      "Per 'accendi la presa della cantina', 'led scrivania al 40%'.",
      nome="Nome del dispositivo (vedi dispositivi_lan_elenco)", azione="accendi, spegni, inverti, stato", luminosita="WLED: luminosità 1-100 (facoltativa)")
def dispositivi_lan_comando(nome: str, azione: str = "", luminosita: int = -1) -> str:
    try:
        return d.lan_comando(nome, azione, luminosita)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Stato del blocco pubblicità di Pi-hole (attivo o in pausa).")
def pihole_stato() -> str:
    try:
        return d.pihole("stato")
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Mette in pausa il blocco pubblicità di Pi-hole per qualche minuto (o finché non lo riattivi). Per 'disattiva Pi-hole per 10 minuti'. Chiede sempre conferma.",
      dangerous=True, minuti="Per quanti minuti (0 = finché non lo riattivi)")
def pihole_pausa(minuti: int = 10) -> str:
    try:
        return d.pihole("pausa", minuti)
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Riaccende il blocco pubblicità di Pi-hole.")
def pihole_riattiva() -> str:
    try:
        return d.pihole("riattiva")
    except Exception as e:  # noqa: BLE001
        return _err(e)


@tool("Manda una notifica al telefono dell'utente (app ntfy). Il testo passa dal server ntfy: chiede sempre conferma e non va usata per cose riservate. Per 'mandami una notifica quando…', 'avvisami sul telefono'.",
      dangerous=True, titolo="Titolo breve", messaggio="Testo della notifica", urgente="true per una notifica ad alta priorità")
def notifica_telefono(titolo: str, messaggio: str, urgente: bool = False) -> str:
    try:
        return d.ntfy_invia(titolo, messaggio, urgente)
    except Exception as e:  # noqa: BLE001
        return _err(e)
