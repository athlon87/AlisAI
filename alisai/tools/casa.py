"""Domotica tramite Home Assistant (API REST)."""
from __future__ import annotations

import os

import requests

from alisai.tools import REGISTRY, tool


def _ha():
    url = (REGISTRY.context["cfg"].get_path("home_assistant.url") or "").rstrip("/")
    token = os.environ.get("HA_TOKEN", "")
    if not url or not token:
        raise RuntimeError("Home Assistant non configurato: imposta home_assistant.url in config.yaml "
                           "e HA_TOKEN nel file .env.")
    return url, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


CONTROLLABILI = ("light", "switch", "climate", "cover", "fan", "media_player", "vacuum", "lock", "scene",
                 "script", "input_boolean", "humidifier", "water_heater", "valve", "siren")
SINONIMI = {"luce": "light.", "luci": "light.", "lampada": "light.", "lampade": "light.", "presa": "switch.",
            "prese": "switch.", "interruttore": "switch.", "interruttori": "switch.", "termostato": "climate.",
            "termostati": "climate.", "clima": "climate.", "riscaldamento": "climate.", "tapparella": "cover.",
            "tapparelle": "cover.", "tv": "media_player.", "casse": "media_player.", "sensori": "sensor.",
            "temperatura": "temperature", "telecamera": "camera.", "telecamere": "camera."}
GENERICHE = {"luce", "luci", "lampada", "lampadina", "presa", "interruttore", "il", "lo", "la", "le", "i", "gli",
             "di", "del", "della", "dello", "dei", "delle", "in", "nel", "nella", "sala", "tutte", "tutti"}


def assist(text: str) -> tuple[bool, str]:
    """Passa la frase al motore di comandi di Home Assistant (Assist, agente integrato: veloce e senza LLM).
    Restituisce (riuscito, risposta di HA)."""
    url, h = _ha()
    lang = REGISTRY.context["cfg"].get_path("home_assistant.lingua", "it")
    r = requests.post(f"{url}/api/conversation/process", headers=h, timeout=10,
                      json={"text": text, "language": lang, "agent_id": "conversation.home_assistant"})
    r.raise_for_status()
    resp = r.json().get("response", {})
    speech = (resp.get("speech", {}).get("plain", {}) or {}).get("speech", "")
    return resp.get("response_type") in ("action_done", "query_answer"), speech


def _norm(s: str) -> str:
    import re
    return re.sub(r"[^a-z0-9àèéìòù ]", " ", s.lower().replace("_", " ")).strip()


def _resolve(target: str, url: str, h: dict) -> list[str]:
    """Da un entity_id, un nome («luce studio») o una stanza («cucina») agli entity_id reali."""
    import difflib
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    ids = {s["entity_id"] for s in states}
    if target in ids:
        return [target]
    want_domain = target.split(".")[0] if "." in target else ""
    name = _norm(target.split(".", 1)[1] if "." in target else target)
    cands = [s for s in states if s["entity_id"].split(".")[0] in CONTROLLABILI
             and (not want_domain or s["entity_id"].startswith(want_domain + "."))]
    if not cands and want_domain:  # dominio sbagliato (es. light invece di switch): cerca ovunque
        cands = [s for s in states if s["entity_id"].split(".")[0] in CONTROLLABILI]
    keys = {s["entity_id"]: f"{_norm(s['attributes'].get('friendly_name', ''))} {_norm(s['entity_id'].split('.', 1)[1])}"
            for s in cands}
    # tutte le parole del nome compaiono -> corrispondenza sicura (anche più entità: «cucina» = tutte le luci in cucina)
    words = [w for w in name.split() if w not in GENERICHE] or name.split()
    hits = [e for e, k in keys.items() if words and all(w in k for w in words)]
    if not hits and want_domain:  # nome di una stanza di Home Assistant
        try:
            area = requests.post(f"{url}/api/template", headers=h, timeout=10, json={
                "template": "{{ area_entities('%s') | join(',') }}" % name.replace("'", "")}).text.strip()
            hits = [e for e in area.split(",") if e.startswith(want_domain + ".")]
        except requests.RequestException:
            pass
    if not hits:
        best = difflib.get_close_matches(name, list(keys.values()), n=1, cutoff=0.6)
        hits = [e for e, k in keys.items() if best and k == best[0]]
    return hits


@tool("Comando di casa in linguaggio naturale, eseguito direttamente da Home Assistant. È il modo PIÙ "
      "AFFIDABILE per luci, prese, tapparelle, termostati, scene e domande sullo stato della casa: "
      "usalo per primo, con la frase dell'utente.",
      frase="Il comando in italiano, es. 'accendi la luce della cucina al 40%', 'spegni tutte le luci', "
            "'quante luci sono accese?'")
def casa(frase: str) -> str:
    if alias_casa(frase):   # «accendi la studio»: la luce che hai scelto tu, senza chiedere ad Assist (che accende anche la striscia)
        out = veloce(frase)
        if out:
            return out
    ok, speech = assist(frase)
    return (speech or "Fatto.") if ok else (
        f"Home Assistant non ha capito ({speech}). Prova casa_dispositivi + casa_comando.")


@tool("Elenca i dispositivi di casa (luci, prese, termostati, sensori...) e il loro stato. "
      "Usalo per trovare l'entity_id prima di comandare un dispositivo.",
      filtro="Parola da cercare nel nome o nell'id, es. 'luce', 'salotto', 'climate' (vuoto = tutti)")
def casa_dispositivi(filtro: str = "") -> str:
    url, h = _ha()
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    f = filtro.lower().strip()
    # parole italiane -> dominio di Home Assistant (le luci si chiamano light.*, le prese switch.*...)
    f = SINONIMI.get(f, f)
    if f in ("tutti", "tutto", "*"):
        f = ""
    out = []
    for s in states:
        name = s["attributes"].get("friendly_name", "")
        if s["entity_id"].split(".")[0] in ("automation", "update", "zone", "person", "sun", "tts", "conversation"):
            continue
        if not f or f in s["entity_id"].lower() or f in name.lower():
            extra = ""
            for k in ("brightness", "temperature", "current_temperature", "unit_of_measurement"):
                if k in s["attributes"]:
                    extra += f" {k}={s['attributes'][k]}"
            out.append(f"{s['entity_id']} «{name}»: {s['state']}{extra}")
    return "\n".join(out[:60]) or "Nessun dispositivo trovato."


@tool("Comanda un dispositivo di casa tramite Home Assistant.",
      entity_id="entity_id esatto (da casa_dispositivi) oppure il nome del dispositivo o della stanza, es. 'cucina'",
      azione="accendi | spegni | commuta | oppure un servizio HA come 'set_temperature', 'open_cover'",
      luminosita="Luminosità 0-100 (solo luci, -1 = non cambiare)",
      temperatura="Temperatura desiderata (solo termostati, 0 = non cambiare)",
      colore="Nome colore in inglese, es. 'red' (solo luci, vuoto = non cambiare)")
def casa_comando(entity_id: str, azione: str, luminosita: int = -1, temperatura: float = 0,
                 colore: str = "") -> str:
    url, h = _ha()
    targets = _resolve(entity_id.strip(), url, h)
    if not targets:
        return (f"Nessun dispositivo corrisponde a '{entity_id}'. Usa casa_dispositivi per vedere i nomi "
                "esatti. NON dire all'utente che è stato fatto.")
    domain = targets[0].split(".")[0]
    targets = [t for t in targets if t.startswith(domain + ".")]
    service = {"accendi": "turn_on", "spegni": "turn_off", "commuta": "toggle"}.get(azione.lower(), azione)
    data = {"entity_id": targets}
    if luminosita >= 0:
        data["brightness_pct"] = luminosita
        service = "turn_on"
    if colore:
        data["color_name"] = colore
        service = "turn_on"
    if temperatura:
        data["temperature"] = temperatura
        service = "set_temperature"
    r = requests.post(f"{url}/api/services/{domain}/{service}", headers=h, json=data, timeout=10)
    r.raise_for_status()
    states = {s["entity_id"]: s["state"] for s in r.json()} if r.text.startswith("[") else {}
    now = ", ".join(f"{t} = {states.get(t, '?')}" for t in targets)
    return f"Eseguito {domain}.{service}. Stato attuale: {now}."


@tool("Elenca le stanze/aree della casa con i dispositivi che contengono.")
def casa_aree() -> str:
    return casa_template("{% for a in areas() %}{{ area_name(a) }}: "
                         "{{ area_entities(a) | map('state_attr', 'friendly_name') | select | join(', ') }}\n"
                         "{% endfor %}") or "Nessuna area configurata in Home Assistant."


def mappa_casa_testo(massimo: int = 2200) -> str:
    """La mappa salvata della casa (stanza → dispositivi con id), per il prompt. Vuota se non è mai stata fatta."""
    from alisai.config import DATA
    try:
        return (DATA / "casa_mappa.txt").read_text(encoding="utf-8").strip()[:massimo]
    except OSError:
        return ""


@tool("Salva in modo permanente la MAPPA della casa letta da Home Assistant (stanze e dispositivi controllabili con il loro id), "
      "così i prossimi comandi di domotica sono più rapidi e precisi. Usalo quando l'utente chiede di mappare/memorizzare la casa.")
def casa_mappa_salva() -> str:
    from alisai.config import DATA
    righe = _leggi_mappa()
    if not righe or len(righe) < 10:
        return "Non sono riuscita a leggere le stanze da Home Assistant: la mappa non è stata salvata."
    testo = "MAPPA DELLA CASA (letta da Home Assistant; usala per scegliere stanza e dispositivo, comanda con `casa`/`casa_comando`):\n" + righe
    (DATA / "casa_mappa.txt").write_text(testo[:6000], encoding="utf-8")
    return f"Mappa salvata: {len(righe.splitlines())} stanze. Da ora la uso per i comandi di casa.\n{righe[:1500]}"


def aggiorna_mappa_notturna() -> str:
    """Di notte (prima del Rebrain): rilegge Home Assistant, aggiorna la mappa della casa (stanze, nomi, dispositivi) e dice cosa è cambiato:
    dispositivi nuovi, spariti, rinominati e quelli non raggiungibili. Sola lettura. Restituisce una frase breve per il riepilogo."""
    import re
    from alisai.config import DATA
    righe = _leggi_mappa()
    if not righe or len(righe) < 10:
        return "Home Assistant non ha risposto: mappa non aggiornata"
    f = DATA / "casa_mappa.txt"
    coppie = lambda t: dict(re.findall(r"\b([a-z_]+\.[a-z0-9_]+) «([^»]*)»", t))   # noqa: E731
    vecchi = coppie(f.read_text(encoding="utf-8")) if f.exists() else {}
    nuovi_d = coppie(righe)
    f.write_text("MAPPA DELLA CASA (letta da Home Assistant; usala per scegliere stanza e dispositivo, comanda con `casa`/`casa_comando`):\n" + righe[:6000], encoding="utf-8")
    try:   # stato: quanti dispositivi non rispondono (staccati, batteria, rete)
        url, h = _ha()
        stati = {s["entity_id"]: s["state"] for s in requests.get(f"{url}/api/states", headers=h, timeout=15).json()}
        off = sorted(e for e in nuovi_d if stati.get(e) in ("unavailable", "unknown"))
    except Exception:  # noqa: BLE001
        off = []
    if not vecchi:
        return f"mappa creata ({len(nuovi_d)} dispositivi in {len(righe.splitlines())} stanze)" + (f", {len(off)} non raggiungibili" if off else "")
    nuovi = sorted(set(nuovi_d) - set(vecchi))
    spariti = sorted(set(vecchi) - set(nuovi_d))
    rinom = sorted(e for e in set(vecchi) & set(nuovi_d) if vecchi[e] != nuovi_d[e])
    parti = []
    if nuovi:
        parti.append(f"{len(nuovi)} nuovi (" + ", ".join(nuovi_d[e] for e in nuovi[:4]) + ")")
    if spariti:
        parti.append(f"{len(spariti)} spariti (" + ", ".join(vecchi[e] for e in spariti[:4]) + ")")
    if rinom:
        parti.append(f"{len(rinom)} rinominati")
    if off:
        parti.append(f"{len(off)} non raggiungibili (" + ", ".join(nuovi_d[e] for e in off[:3]) + ")")
    return ("; ".join(parti) or f"nessuna novità ({len(nuovi_d)} dispositivi)")


def _leggi_mappa() -> str:
    try:
        return (casa_template(
            "{% for a in areas() %}{{ area_name(a) }}: "
            "{% for e in area_entities(a) if e.split('.')[0] in ['light','switch','climate','cover','fan','media_player','vacuum','lock','scene','script','camera'] %}"
            "{{ e }} «{{ state_attr(e,'friendly_name') }}»{% if not loop.last %}, {% endif %}{% endfor %}\n{% endfor %}") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


@tool("Chiama qualsiasi servizio di Home Assistant (per tutto ciò che casa_comando non copre: media player, "
      "aspirapolvere, allarme, notifiche, automazioni, input_boolean...).",
      dominio="Es. 'media_player', 'vacuum', 'automation'", servizio="Es. 'play_media', 'start', 'trigger'",
      dati="Dati del servizio in JSON, es. {\"entity_id\": \"vacuum.robot\"}")
def casa_servizio(dominio: str, servizio: str, dati: str = "{}") -> str:
    import json
    url, h = _ha()
    payload = json.loads(dati) if dati.strip() else {}
    # i servizi che toccano Home Assistant stesso (riavvio, backup, aggiornamenti, supervisor) chiedono sempre il permesso
    if dominio in ("homeassistant", "hassio", "backup", "update", "recorder", "system_log") and servizio not in (
            "update_entity", "reload_all", "check_config"):
        if not REGISTRY.confirm(f"Vuoi che chiami il servizio {dominio}.{servizio} di Home Assistant?"):
            return "L'utente NON ha confermato: azione annullata."
    r = requests.post(f"{url}/api/services/{dominio}/{servizio}", headers=h, json=payload, timeout=20)
    r.raise_for_status()
    changed = [s["entity_id"] for s in r.json()] if r.text.startswith("[") else []
    return f"Servizio {dominio}.{servizio} eseguito." + (f" Entità aggiornate: {', '.join(changed[:10])}" if changed else "")


@tool("Gestisce Home Assistant stesso (serve il permesso dell'utente): controlla la configurazione, ricarica "
      "automazioni/script/scene/configurazione, riavvia HA, crea un backup, elenca o installa aggiornamenti, "
      "legge il log degli errori.", dangerous=True,
      azione="controlla_config | ricarica_automazioni | ricarica_tutto | riavvia | backup | aggiornamenti | "
             "installa_aggiornamento | log_errori",
      entita="Solo per installa_aggiornamento: entity_id dell'aggiornamento (es. update.home_assistant_core_update)")
def ha_gestione(azione: str, entita: str = "") -> str:
    url, h = _ha()

    def srv(dom, svc, data=None):
        r = requests.post(f"{url}/api/services/{dom}/{svc}", headers=h, json=data or {}, timeout=60)
        r.raise_for_status()
    if azione == "controlla_config":
        r = requests.post(f"{url}/api/config/core/check_config", headers=h, timeout=60)
        return r.text[:1500]
    if azione == "ricarica_automazioni":
        srv("automation", "reload"); return "Automazioni ricaricate."
    if azione == "ricarica_tutto":
        srv("homeassistant", "reload_all"); return "Configurazione ricaricata."
    if azione == "riavvia":
        chk = requests.post(f"{url}/api/config/core/check_config", headers=h, timeout=60).text
        if '"valid"' not in chk and "valid" not in chk.lower():
            return "Riavvio annullato: controllo configurazione inatteso: " + chk[:300]
        if '"errors":null' not in chk.replace(" ", "") and '"result":"valid"' not in chk.replace(" ", ""):
            return "Riavvio annullato: la configurazione ha errori: " + chk[:500]
        srv("homeassistant", "restart"); return "Riavvio di Home Assistant avviato (ci vuole circa un minuto)."
    if azione == "backup":
        srv("backup", "create"); return "Backup avviato."
    if azione == "aggiornamenti":
        return casa_template("{% for s in states.update | selectattr('state','eq','on') %}{{ s.entity_id }}: "
                             "{{ s.attributes.title }} {{ s.attributes.installed_version }} -> "
                             "{{ s.attributes.latest_version }}\n{% endfor %}") or "Tutto aggiornato."
    if azione == "installa_aggiornamento":
        if not entita.startswith("update."):
            return "Indica l'entity_id dell'aggiornamento (vedi azione 'aggiornamenti')."
        srv("update", "install", {"entity_id": entita}); return f"Aggiornamento {entita} avviato."
    if azione == "log_errori":
        r = requests.get(f"{url}/api/error_log", headers=h, timeout=20)
        return r.text[-3500:]
    return "Azione non valida."


@tool("Valuta un template Jinja di Home Assistant: utile per domande complesse sullo stato della casa "
      "(es. quante luci sono accese, temperatura media, cosa c'è in una stanza).",
      template="Template Jinja, es. \"{{ states.light | selectattr('state','eq','on') | list | count }}\"")
def casa_template(template: str) -> str:
    url, h = _ha()
    r = requests.post(f"{url}/api/template", headers=h, json={"template": template}, timeout=15)
    r.raise_for_status()
    return r.text.strip()


@tool("Storico di un sensore o dispositivo nelle ultime ore.", entity_id="Es. 'sensor.temperatura_salotto'",
      ore="Quante ore indietro (max 168)")
def casa_storico(entity_id: str, ore: int = 24) -> str:
    from datetime import datetime, timedelta, timezone
    url, h = _ha()
    start = (datetime.now(timezone.utc) - timedelta(hours=max(1, min(168, ore)))).isoformat()
    r = requests.get(f"{url}/api/history/period/{start}", headers=h, timeout=20,
                     params={"filter_entity_id": entity_id, "minimal_response": "", "no_attributes": ""})
    r.raise_for_status()
    data = r.json()
    if not data or not data[0]:
        return "Nessun dato."
    pts = data[0]
    step = max(1, len(pts) // 40)
    return "\n".join(f"{p['last_changed'][:16].replace('T', ' ')}  {p['state']}" for p in pts[::step])


def _notify_service(h, url):
    svc = REGISTRY.context["cfg"].get_path("home_assistant.notifica", "")
    if svc:
        return svc.replace("notify.", "")
    services = requests.get(f"{url}/api/services", headers=h, timeout=10).json()
    for d in services:
        if d["domain"] == "notify":
            for name in d["services"]:
                if name.startswith("mobile_app_"):
                    return name
    raise RuntimeError("Nessuna app mobile di Home Assistant trovata: imposta home_assistant.notifica.")


def notify_phone(message: str, title: str = "AlisAI"):
    url, h = _ha()
    svc = _notify_service(h, url)
    requests.post(f"{url}/api/services/notify/{svc}", headers=h, timeout=10,
                  json={"title": title, "message": message}).raise_for_status()


@tool("Invia una notifica push al telefono dell'utente (tramite l'app Home Assistant).",
      messaggio="Testo della notifica", titolo="Titolo")
def notifica_telefono(messaggio: str, titolo: str = "AlisAI") -> str:
    notify_phone(messaggio, titolo)
    return "Notifica inviata al telefono."


@tool("Guarda cosa inquadra adesso una telecamera di videosorveglianza e descrivilo (persone, animali, auto, "
      "pacchi, porte aperte...). Usalo per 'chi c'è alla porta?', 'cosa vede la telecamera del giardino?'.",
      telecamera="Nome o entity_id della telecamera (vuoto = tutte)", domanda="Cosa cercare o domandare sull'immagine")
def guarda_telecamera(telecamera: str = "", domanda: str = "Descrivi cosa si vede.") -> str:
    import base64
    url, h = _ha()
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    cams = [s for s in states if s["entity_id"].startswith("camera.")]
    if not cams:
        return "In Home Assistant non c'è ancora nessuna telecamera configurata."
    if telecamera:
        n = _norm(telecamera)
        cams = [s for s in cams if n in _norm(s["entity_id"]) or n in _norm(s["attributes"].get("friendly_name", ""))] or cams
    brain = REGISTRY.context["app"].brain
    if not brain.claude_available:
        return "Per guardare le immagini delle telecamere serve Claude (chiave API mancante)."
    if not brain.claude_permesso("Serve per guardare le immagini delle telecamere"):
        return "L'utente non ha autorizzato Claude: non posso guardare le immagini."
    out = []
    for s in cams[:4]:
        img = requests.get(f"{url}/api/camera_proxy/{s['entity_id']}", headers=h, timeout=15)
        if not img.ok:
            out.append(f"{s['attributes'].get('friendly_name')}: immagine non disponibile.")
            continue
        with brain._lease("Claude", brain.claude_model):
            r = brain._claude.messages.create(model=brain.claude_model, max_tokens=600, messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": img.headers.get("content-type", "image/jpeg"),
                                          "data": base64.b64encode(img.content).decode()}},
            {"type": "text", "text": f"Immagine della telecamera di sicurezza «{s['attributes'].get('friendly_name')}». "
                                     f"{domanda} Rispondi in italiano, in 1-3 frasi, solo con ciò che si vede."}]}])
        brain._conta_uso(r.usage)
        out.append(f"{s['attributes'].get('friendly_name')}: " + " ".join(b.text for b in r.content if b.type == "text"))
    return "\n".join(out)


def ha_ws(*comandi: dict) -> list:
    """Comandi sull'API WebSocket di Home Assistant (serve per le funzioni senza API REST: dispositivi scoperti,
    aree, registro dispositivi...)."""
    import json
    from websockets.sync.client import connect
    url, h = _ha()
    ws_url = url.replace("http", "ws", 1) + "/api/websocket"
    out = []
    with connect(ws_url, open_timeout=10) as ws:
        ws.recv()
        ws.send(json.dumps({"type": "auth", "access_token": h["Authorization"].split()[1]}))
        if json.loads(ws.recv()).get("type") != "auth_ok":
            raise RuntimeError("token di Home Assistant rifiutato")
        for i, c in enumerate(comandi, 1):
            ws.send(json.dumps({"id": i, **c}))
            while True:
                m = json.loads(ws.recv(timeout=20))
                if m.get("id") == i and m.get("type") == "result":
                    out.append(m.get("result"))
                    break
    return out


@tool("Tutti i dettagli di un dispositivo di Home Assistant (attributi completi) e i comandi che accetta. "
      "Usalo per dispositivi nuovi o insoliti prima di comandarli con casa_servizio.",
      entity_id="entity_id o nome del dispositivo")
def casa_dettagli(entity_id: str) -> str:
    import json
    url, h = _ha()
    ids = _resolve(entity_id, url, h) or [entity_id]
    s = requests.get(f"{url}/api/states/{ids[0]}", headers=h, timeout=10)
    if not s.ok:
        return f"Dispositivo '{entity_id}' non trovato."
    s = s.json()
    dom = s["entity_id"].split(".")[0]
    servizi = next((d["services"] for d in requests.get(f"{url}/api/services", headers=h, timeout=10).json()
                    if d["domain"] == dom), {})
    return (f"{s['entity_id']} = {s['state']}\nAttributi: {json.dumps(s['attributes'], ensure_ascii=False)[:2500]}\n"
            f"Comandi disponibili ({dom}): " + ", ".join(
                f"{k}({', '.join(list((v.get('fields') or {}).keys())[:8])})" for k, v in servizi.items())[:2500])


@tool("Dispositivi e servizi che Home Assistant ha TROVATO in rete ma non sono ancora configurati "
      "(es. tado, Reolink, Tuya, Chromecast). Usalo per 'ci sono dispositivi nuovi?' o per aiutare a configurarli.")
def casa_scoperti() -> str:
    flows = ha_ws({"type": "config_entries/flow/progress"})[0] or []
    if not flows:
        return "Nessun dispositivo in attesa di configurazione."
    return "\n".join(f"- {f.get('handler')}: {f.get('context', {}).get('title_placeholders', {}) or ''} "
                     f"(scoperto via {f.get('context', {}).get('source', '?')})" for f in flows)


@tool("Crea o modifica un'automazione in Home Assistant (es. 'ogni sera alle 23 spegni tutte le luci'). "
      "Prima usa casa_dispositivi per avere gli entity_id giusti. Chiede conferma all'utente.",
      dangerous=True, nome="Nome leggibile dell'automazione",
      configurazione="JSON con trigger/condition/action nel formato di Home Assistant, es. "
                     "{\"trigger\":[{\"trigger\":\"time\",\"at\":\"23:00:00\"}],\"action\":[{\"action\":\"light.turn_off\","
                     "\"target\":{\"entity_id\":\"all\"}}]}")
def crea_automazione(nome: str, configurazione: str) -> str:
    import json
    import re
    url, h = _ha()
    cfg = json.loads(configurazione)
    ident = "alisai_" + re.sub(r"\W+", "_", nome.lower()).strip("_")[:40]
    cfg = {"alias": nome, "description": "Creata da AlisAI", "mode": "single", **cfg, "id": ident}
    r = requests.post(f"{url}/api/config/automation/config/{ident}", headers=h, json=cfg, timeout=15)
    if not r.ok:
        return f"Home Assistant ha rifiutato l'automazione: {r.status_code} {r.text[:300]}"
    return f"Automazione «{nome}» salvata e attiva (id {ident})."


@tool("Elenca le automazioni di Home Assistant e se sono attive.")
def casa_automazioni() -> str:
    url, h = _ha()
    au = [s for s in requests.get(f"{url}/api/states", headers=h, timeout=10).json()
          if s["entity_id"].startswith("automation.")]
    return "\n".join(f"{s['attributes'].get('friendly_name')} ({s['entity_id']}): {'attiva' if s['state'] == 'on' else 'spenta'}"
                     for s in au) or "Nessuna automazione."


@tool("Avvia una scena o uno script di Home Assistant.", entity_id="Es. 'scene.cinema' o 'script.buonanotte'")
def casa_scena(entity_id: str) -> str:
    url, h = _ha()
    domain = entity_id.split(".")[0]
    requests.post(f"{url}/api/services/{domain}/turn_on", headers=h, json={"entity_id": entity_id},
                  timeout=10).raise_for_status()
    return f"Avviato {entity_id}."


def alias_casa(text: str):
    """(azione, entity_id) se la frase è «accendi/spegni <nome>» e il nome è un alias scelto in `casa.alias`
    (es. studio: light.studio_studio = la luce principale, non la striscia). Altrimenti None."""
    import re
    try:
        alias = REGISTRY.context["cfg"].get_path("casa.alias", {}) or {}
    except Exception:  # noqa: BLE001
        return None
    if not alias:
        return None
    t = text.lower().strip(" .!?,")
    m = re.search(r"\b(accendi|accendere|spegni|spegnere)\b\s+(.*)$", t)
    if not m or len(t.split()) > 10 or re.search(r"\btutt[ei]\b", m.group(2)):
        return None
    parole = [w for w in re.findall(r"[a-zàèéìòù0-9]+", m.group(2))
              if w not in GENERICHE and w not in SINONIMI and w not in ("per", "favore", "ora", "adesso", "subito", "casa", "mia", "tua", "lampadine", "lampadina")]
    chiave = " ".join(parole)
    for nome, ent in alias.items():
        if _norm(str(nome)) == chiave:
            return ("accendi" if m.group(1).startswith("accend") else "spegni"), str(ent)
    return None


def veloce(text: str) -> str | None:
    """Accendi/spegni luci e prese senza passare dal modello: capisce frasi come «spegni le luci», «accendi la luce della
    cucina», «spegni tutte le luci di studio». Se non è sicura di cosa fare restituisce None e decide il modello."""
    import re
    a = alias_casa(text)
    if a:   # nome scelto da te (alias): solo quella luce, mai tutte quelle con lo stesso nome
        azione_a, ent = a
        url, h = _ha()
        dom = ent.split(".")[0]
        r = requests.post(f"{url}/api/services/{dom}/{'turn_on' if azione_a == 'accendi' else 'turn_off'}", headers=h,
                          json={"entity_id": [ent]}, timeout=10)
        r.raise_for_status()
        nome = next((s["attributes"].get("friendly_name", ent) for s in r.json() if s["entity_id"] == ent), ent) if r.text.startswith("[") else ent
        return f"Fatto: {'accesa' if azione_a == 'accendi' else 'spenta'} {nome}."
    t = text.lower().strip(" .!?,")
    m = re.search(r"\b(accendi|accendere|spegni|spegnere)\b\s+(.*)$", t)
    if not m or len(t.split()) > 10:
        return None
    azione = "accendi" if m.group(1).startswith("accend") else "spegni"
    resto = m.group(2)
    dom = "light" if re.search(r"\b(luce|luci|lampada|lampade|lampadina|lampadine)\b", resto) else (
        "switch" if re.search(r"\b(presa|prese)\b", resto) else "")
    if not dom:
        return None
    url, h = _ha()
    tutte = bool(re.search(r"\btutt[ei]\b", resto))
    parole = [w for w in re.findall(r"[a-zàèéìòù0-9]+", resto)
              if w not in GENERICHE and w not in SINONIMI and w not in ("per", "favore", "ora", "adesso", "subito", "casa", "mia", "tua", "lampadine", "lampadina")]
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    if not parole:   # «le luci» / «tutte le luci»: tutte quelle di quel tipo
        targets = [s["entity_id"] for s in states if s["entity_id"].startswith(dom + ".")]
    else:
        targets = _resolve(f"{dom}." + " ".join(parole), url, h)
        targets = [x for x in targets if x.startswith(dom + ".")]
    if not targets:
        return None
    r = requests.post(f"{url}/api/services/{dom}/{'turn_on' if azione == 'accendi' else 'turn_off'}", headers=h,
                      json={"entity_id": targets}, timeout=10)
    r.raise_for_status()
    nomi = {s["entity_id"]: s["attributes"].get("friendly_name", s["entity_id"]) for s in states}
    elenco = ", ".join(nomi.get(x, x) for x in targets[:6]) + (" e altre" if len(targets) > 6 else "")
    return f"Fatto: {'accese' if azione == 'accendi' else 'spente'} {elenco}."
