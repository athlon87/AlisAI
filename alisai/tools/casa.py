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


def assist(text: str, solo_dispositivi: bool = False) -> tuple[bool, str]:
    """Passa la frase al motore di comandi di Home Assistant (Assist, agente integrato: veloce e senza LLM).
    Restituisce (riuscito, risposta di HA). Con solo_dispositivi=True un «fatto» che non ha toccato nessun
    dispositivo non conta come riuscito (per «ciao» Assist risponde «Ciao da Home Assistant.»: deve rispondere Alisa)."""
    url, h = _ha()
    lang = REGISTRY.context["cfg"].get_path("home_assistant.lingua", "it")
    r = requests.post(f"{url}/api/conversation/process", headers=h, timeout=10,
                      json={"text": text, "language": lang, "agent_id": "conversation.home_assistant"})
    r.raise_for_status()
    resp = r.json().get("response", {})
    speech = (resp.get("speech", {}).get("plain", {}) or {}).get("speech", "")
    ok = resp.get("response_type") in ("action_done", "query_answer")
    if ok and solo_dispositivi and resp.get("response_type") == "action_done":
        dati = resp.get("data") or {}
        ok = bool(dati.get("success") or dati.get("failed"))
    return ok, speech


def _norm(s: str) -> str:
    import re
    return re.sub(r"[^a-z0-9àèéìòù ]", " ", s.lower().replace("_", " ")).strip()


_REGISTRO: dict = {"t": 0.0, "url": "", "dati": {}}
REGISTRO_S = 60.0
PRIMARI = ("light", "climate", "cover", "fan", "lock", "vacuum", "media_player", "valve", "siren", "humidifier", "water_heater")
SENZA_NOME = {"riavvia", "restart", "firmware", "identify", "identifica"}   # voci di servizio di un dispositivo: non sono il suo nome


def _registro(url: str, h: dict) -> dict:
    """Ciò che Home Assistant sa di ogni voce oltre al suo nome: il dispositivo a cui appartiene, la stanza e le altre voci
    dello stesso dispositivo. Serve a trovare le cose come le chiama chi abita la casa: un relè che si chiama col codice di
    fabbrica ma ha il pulsante «Portoncino» si trova cercando «portoncino». Sola lettura, tenuto un minuto."""
    import time
    if _REGISTRO["url"] == url and time.time() - _REGISTRO["t"] < REGISTRO_S:
        return _REGISTRO["dati"]
    dati: dict = {}
    try:
        r = requests.post(f"{url}/api/template", headers=h, timeout=15, json={"template": (
            "{% for s in states %}{{ s.entity_id }}|{{ device_id(s.entity_id) or '' }}|{{ s.name | replace('|', ' ') }}|"
            "{{ (device_attr(s.entity_id, 'name_by_user') or device_attr(s.entity_id, 'name') or '') | replace('|', ' ') }}|"
            "{{ area_name(s.entity_id) or '' }}|{{ device_attr(s.entity_id, 'entry_type') or '' }}|"
            "{{ (device_attr(s.entity_id, 'manufacturer') or '') | replace('|', ' ') }}|{{ (device_attr(s.entity_id, 'model') or '') | replace('|', ' ') }}\n{% endfor %}")})
        righe = [x.split("|") for x in r.text.splitlines()] if r.ok else []
    except requests.RequestException:
        righe = []
    per_disp: dict[str, list] = {}
    for x in righe:
        if len(x) != 8:
            continue
        e, disp, nome, nome_disp, area, tipo, marca, modello = (y.strip() for y in x)
        dati[e] = {"dispositivo": nome_disp, "area": area, "nome": nome, "fratelli": [], "comandabili": 1,
                   "id": disp, "servizio": tipo == "service", "marca": marca, "modello": modello}
        if disp:
            per_disp.setdefault(disp, []).append(e)
    for voci in per_disp.values():
        comandabili = [e for e in voci if e.split(".")[0] in CONTROLLABILI]
        for e in voci:
            d = dati[e]
            d["comandabili"] = len(comandabili)
            for altra in voci:
                if altra == e:
                    continue
                n = dati[altra]["nome"]
                if d["dispositivo"] and n.lower().startswith(d["dispositivo"].lower()):
                    n = n[len(d["dispositivo"]):]
                n = _norm(n)
                if n and n not in SENZA_NOME and n not in d["fratelli"]:
                    d["fratelli"].append(n)
    _REGISTRO.update(t=time.time(), url=url, dati=dati)
    return dati


def _senza_articolo(nome: str) -> str:
    return " ".join(w for w in _norm(nome).split() if w not in GENERICHE)


def _nomi_scelti() -> dict[str, list[str]]:
    """I nomi che chi abita la casa ha dato alle cose: alias delle Impostazioni e mappa dei sensi (cancello, robot, casse, telecamere)."""
    scelti: dict[str, list[str]] = {}

    def metti(nome, voci):
        n = _senza_articolo(str(nome or ""))
        voci = [str(v) for v in voci if v and "." in str(v)]
        if n and voci:
            scelti.setdefault(n, [])
            scelti[n] += [v for v in voci if v not in scelti[n]]
    try:
        for nome, ent in (REGISTRY.context["cfg"].get_path("casa.alias", {}) or {}).items():
            metti(nome, [ent])
    except Exception:  # noqa: BLE001
        pass
    try:
        from alisai import sensi
        se = sensi.get()
        m = se.m if se is not None else {}
        for k in ("cancello", "robot"):
            v = m.get(k) or {}
            metti(v.get("nome"), [v.get("entita")])
        for nome, voci in (m.get("casse") or {}).items():
            metti(nome, voci if isinstance(voci, list) else [voci])
    except Exception:  # noqa: BLE001
        pass
    return scelti


def _altro_testo(d: dict) -> str:
    """Le parole in più con cui si può cercare una voce: dispositivo, stanza e, se il dispositivo fa una cosa sola, le sue altre voci."""
    pezzi = [_norm(d.get("dispositivo", "")), _norm(d.get("area", ""))]
    if d.get("comandabili", 1) <= 2:
        pezzi += d.get("fratelli", [])
    return " ".join(x for x in pezzi if x)


def _resolve(target: str, url: str, h: dict) -> list[str]:
    """Da un entity_id, un nome («luce studio») o una stanza («cucina») agli entity_id reali."""
    import difflib
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    ids = {s["entity_id"] for s in states}
    target = target.strip().strip("`'\"“”‘’ .,;:")   # il modello a volte copia l'id con l'apice (`light.x`): senza pulizia accendeva tutta la stanza
    if target in ids:
        return [target]
    scelto = [e for e in _nomi_scelti().get(_senza_articolo(target.split(".", 1)[1] if "." in target else target), []) if e in ids]
    if scelto:   # il nome che gli hai dato tu vince su tutto
        return scelto
    if "." not in target and "_" in target:   # id senza dominio («gate_light»): se esiste UN solo dispositivo comandabile con quel nome è quello (una stanza, «camera», no)
        esatti = [i for i in ids if i.split(".", 1)[1] == target.lower() and i.split(".")[0] in CONTROLLABILI]
        if len(esatti) == 1:
            return esatti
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
    if not hits and words:   # non è nel nome della voce: lo si cerca nel dispositivo e nelle sue altre voci (pulsante «Portoncino» → il suo relè)
        reg = _registro(url, h)
        altri = {e: _altro_testo(reg.get(e, {})) for e in keys}
        hits = [e for e, k in altri.items() if all(w in f"{keys[e]} {k}".split() for w in words)]
        if not hits and want_domain:
            tutti = [s["entity_id"] for s in states if s["entity_id"].split(".")[0] in CONTROLLABILI]
            hits = [e for e in tutti if all(w in f"{_norm(e.split('.', 1)[1])} {_altro_testo(reg.get(e, {}))}".split() for w in words)]
    if not hits and want_domain:  # nome di una stanza di Home Assistant
        try:
            area = requests.post(f"{url}/api/template", headers=h, timeout=10, json={
                "template": "{{ area_entities('%s') | join(',') }}" % name.replace("'", "")}).text.strip()
            hits = [e for e in area.split(",") if e.startswith(want_domain + ".")]
        except requests.RequestException:
            pass
    if not hits:   # quasi il nome che gli hai dato tu («cantinette» per «cantinetta»)
        scelti = _nomi_scelti()
        vicino = difflib.get_close_matches(_senza_articolo(name), list(scelti), n=1, cutoff=0.8)
        hits = [e for e in (scelti[vicino[0]] if vicino else []) if e in ids]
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
    if alias_casa(frase):   # «accendi lo studio»: la luce che hai scelto tu, senza chiedere ad Assist (che accende anche la striscia)
        out = veloce(frase)
        if out:
            return out
    ok, speech = assist(frase)
    return (speech or "Fatto.") if ok else (
        f"Home Assistant non ha capito ({speech}). Prova casa_dispositivi + casa_comando.")


COSA_E = (("vacuum", "robot aspirapolvere"), ("camera", "telecamera"), ("lock", "serratura"), ("climate", "termostato"), ("cover", "tapparella"),
          ("media_player", "TV o cassa"), ("light", "luce"), ("fan", "ventilatore"), ("siren", "sirena"), ("valve", "valvola"),
          ("device_tracker", "posizione"), ("switch", "interruttore"), ("binary_sensor", "sensore"), ("sensor", "sensore"), ("event", "pulsante"))
SOLO_VOCE = ("light", "climate", "cover", "lock", "vacuum", "media_player", "camera", "fan")   # voci senza dispositivo (gruppi) che sono comunque «cose di casa»


def _di_fabbrica(nome: str) -> bool:
    """Un nome lasciato com'era in fabbrica (modello e numero di serie): solo per questi si mostra come li chiama il loro pulsante."""
    import re
    return " " not in nome.strip() and bool(re.search(r"[0-9a-fA-F]{6,}", nome))


def casa_inventario() -> str:
    """Tutta la domotica, un DISPOSITIVO per riga di elenco (non le centinaia di voci): stanza per stanza, con che cos'è e come si chiama in casa."""
    url, h = _ha()
    reg = _registro(url, h)
    if not reg:
        return "Home Assistant non mi ha dato l'elenco dei dispositivi (riprova tra poco). Non inventare un elenco."
    scelti = {e: n for n, voci in _nomi_scelti().items() for e in voci}
    disp: dict[str, dict] = {}
    for e, d in reg.items():
        dom = e.split(".")[0]
        if d["servizio"] or (not d["id"] and dom not in SOLO_VOCE):
            continue
        k = d["id"] or e
        x = disp.setdefault(k, {"nome": d["dispositivo"] or d["nome"], "aree": [], "domini": set(), "voci": 0, "detto": "", "marca": d["marca"], "modello": d["modello"], "fratelli": d["fratelli"]})
        x["voci"] += 1
        if len(d["fratelli"]) > len(x["fratelli"]):
            x["fratelli"] = d["fratelli"]
        x["domini"].add(dom)
        if d["area"]:
            x["aree"].append(d["area"])
        if e in scelti:
            x["detto"] = scelti[e]
    stanze: dict[str, list[str]] = {}
    for x in disp.values():
        if not x["domini"] - {"update", "button", "number", "select", "text", "image"}:
            continue   # solo voci di servizio: non è una cosa di casa
        cosa = next((nome for dom, nome in COSA_E if dom in x["domini"]), "dispositivo")
        detto = x["detto"] or (", ".join(x["fratelli"]) if 0 < len(x["fratelli"]) <= 2 and _di_fabbrica(x["nome"]) else "")
        marca = " ".join(y for y in (x["marca"], x["modello"]) if y and y.lower() not in x["nome"].lower())[:40]
        riga = x["nome"] + (f" = «{detto}»" if detto else "") + f" ({cosa}" + (f", {marca}" if marca else "") + ")"
        stanza = max(set(x["aree"]), key=x["aree"].count) if x["aree"] else "Senza stanza"
        stanze.setdefault(stanza, []).append(riga)
    n = sum(len(v) for v in stanze.values())
    righe = [f"TUTTA LA DOMOTICA (Home Assistant, letta adesso): {n} dispositivi in {len([s for s in stanze if s != 'Senza stanza'])} stanze, {len(reg)} voci in tutto. "
             "È l'elenco COMPLETO: se l'utente lo ha chiesto riportalo tutto, stanza per stanza, senza accorciarlo e senza aggiungere niente che qui non c'è."]
    for stanza in sorted(stanze, key=lambda s: (s == "Senza stanza", s.lower())):
        righe.append(f"{stanza} ({len(stanze[stanza])}): " + "; ".join(sorted(stanze[stanza], key=str.lower)))
    righe.append("Per lo stato o le voci di uno: casa_dispositivi con il suo nome.")
    return "\n".join(righe)


@tool("Elenca i dispositivi di casa e il loro stato. SENZA filtro dà l'inventario COMPLETO della domotica, stanza per stanza "
      "(usalo per «che dispositivi ho?», «elenca tutta la domotica»). Con un filtro trova l'entity_id prima di comandare un dispositivo.",
      filtro="Parola da cercare nel nome o nell'id, es. 'luce', 'salotto', 'climate', il nome di un dispositivo (vuoto = inventario completo)")
def casa_dispositivi(filtro: str = "") -> str:
    if filtro.lower().strip() in ("", "tutti", "tutto", "tutta", "*", "completo", "completa", "dispositivi", "domotica", "casa"):
        return casa_inventario()
    url, h = _ha()
    states = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    f = filtro.lower().strip()
    # parole italiane -> dominio di Home Assistant (le luci si chiamano light.*, le prese switch.*...)
    f = SINONIMI.get(f, f)
    if f in ("tutti", "tutto", "*"):
        f = ""
    out = []
    note = ""
    try:   # le note dell'utente (dati/casa_note.txt) dicono quali sensori sono «del giardino», «della cantina»…: se il filtro compare in una riga, mostro quelle entità per prime
        import re
        from alisai.config import DATA
        note = (DATA / "casa_note.txt").read_text(encoding="utf-8")
        voluti = {e for riga in note.splitlines() if f and f in riga.lower() for e in re.findall(r"\b[a-z_]+\.[a-z0-9_]+\b", riga)}
    except OSError:
        voluti = set()
    reg = _registro(url, h) if f else {}
    fn = _senza_articolo(f)
    for nome_scelto, voci in (_nomi_scelti().items() if f else ()):   # «portoncino», «studio»: il nome che gli hai dato tu
        if fn and (fn == nome_scelto or fn in nome_scelto.split()):
            voluti |= set(voci)
    altri = {e: _altro_testo(d) for e, d in reg.items()}
    ordine = lambda x: (x["entity_id"] not in voluti, x["entity_id"].split(".")[0] not in PRIMARI,   # noqa: E731
                        x["entity_id"].split(".")[0] not in CONTROLLABILI)
    saltati = 0
    for s in sorted(states, key=ordine):
        name = s["attributes"].get("friendly_name", "")
        if s["entity_id"].split(".")[0] in ("automation", "update", "zone", "person", "sun", "tts", "conversation"):
            continue
        in_piu = bool(fn) and s["entity_id"].split(".")[0] in CONTROLLABILI and all(w in altri.get(s["entity_id"], "").split() for w in fn.split())
        if not f or f in s["entity_id"].lower() or f in name.lower() or s["entity_id"] in voluti or in_piu:
            if len(out) >= 60:
                saltati += 1
                continue
            extra = ""
            for k in ("brightness", "temperature", "current_temperature", "unit_of_measurement"):
                if k in s["attributes"]:
                    extra += f" {k}={s['attributes'][k]}"
            conv = ""
            if s["attributes"].get("unit_of_measurement") == "°F":   # i °F li converto io: nessuno vuole sentire «29 gradi» con −1 °C fuori
                try:
                    conv = f" (= {(float(s['state']) - 32) / 1.8:.1f} °C)"
                except ValueError:
                    pass
            chi = ""
            if (in_piu or s["entity_id"] in voluti) and f not in name.lower() and f not in s["entity_id"].lower():
                chi = f" [è quello che in casa si chiama «{filtro.strip()}»]"
            out.append(f"{s['entity_id']} «{name}»{chi}: {s['state']}{conv}{extra}")
    if saltati:
        out.append(f"… e altri {saltati}: restringi con un filtro (una stanza, un nome, «luci», «prese», «clima»).")
    return "\n".join(out) or "Nessun dispositivo trovato."


@tool("Comanda un dispositivo di casa tramite Home Assistant. Per TUTTE le luci di una stanza basta UNA chiamata col nome della stanza "
      "(es. entity_id='studio'): le comanda tutte insieme. Riferisci solo quello che lo strumento restituisce.",
      entity_id="entity_id esatto (da casa_dispositivi) oppure il nome del dispositivo o della stanza, es. 'cucina' o 'studio'",
      azione="accendi | spegni | commuta | oppure un servizio HA come 'set_temperature', 'open_cover'",
      luminosita="Luminosità 0-100 (solo luci, -1 = non cambiare)",
      temperatura="Temperatura desiderata (solo termostati, 0 = non cambiare)",
      colore="Colore (rosso, blu, verde… anche in inglese) oppure bianco freddo / caldo / neutro (solo luci, vuoto = non cambiare)")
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
    if temperatura:
        data["temperature"] = temperatura
        service = "set_temperature"
    if colore and domain == "light":   # «freddo/caldo» sono temperature di bianco, i colori vanno in inglese: «cold» Home Assistant lo accettava senza fare niente
        return _luci_colore(url, h, targets, colore, data.get("brightness_pct"))
    r = requests.post(f"{url}/api/services/{domain}/{service}", headers=h, json=data, timeout=10)
    r.raise_for_status()
    return f"Eseguito {domain}.{service}. Stato attuale: {_stati(url, h, targets)}."


BIANCHI = {"freddo": 6500, "fredda": 6500, "cold": 6500, "cool": 6500, "bianco freddo": 6500, "luce fredda": 6500, "ghiaccio": 6500,
           "neutro": 4000, "neutra": 4000, "naturale": 4000, "bianco": 4000, "white": 4000, "bianco neutro": 4000,
           "caldo": 2700, "calda": 2700, "warm": 2700, "bianco caldo": 2700, "luce calda": 2700}
COLORI = {"rosso": "red", "verde": "green", "blu": "blue", "azzurro": "deepskyblue", "celeste": "lightskyblue", "giallo": "yellow",
          "arancione": "orange", "arancio": "orange", "viola": "purple", "lilla": "violet", "rosa": "hotpink", "fucsia": "fuchsia",
          "magenta": "magenta", "ciano": "cyan", "turchese": "turquoise", "oro": "gold", "dorato": "gold", "indaco": "indigo"}
_RGB = {"rgb", "rgbw", "rgbww", "hs", "xy"}


def _stati(url, h, targets) -> str:
    try:   # lo stato vero dopo il comando (la risposta del servizio è spesso vuota)
        import time as _t
        _t.sleep(0.6)
        st = {s["entity_id"]: s for s in requests.get(f"{url}/api/states", headers=h, timeout=10).json()}
    except requests.RequestException:
        return "non verificato"
    out = []
    for t in targets:
        s = st.get(t, {})
        a = s.get("attributes", {})
        extra = (f", {a['color_temp_kelvin']} K" if a.get("color_mode") == "color_temp" and a.get("color_temp_kelvin")
                 else f", colore rgb {a['rgb_color']}" if a.get("rgb_color") and a.get("color_mode") in _RGB else "")
        out.append(f"{t} = {s.get('state', '?')}{extra}")
    return "; ".join(out)


def _luci_colore(url, h, targets, colore: str, luminosita=None) -> str:
    c = colore.strip().lower()
    st = {s["entity_id"]: s for s in requests.get(f"{url}/api/states", headers=h, timeout=10).json()}
    kelvin = BIANCHI.get(c)
    nome = None if kelvin else COLORI.get(c, c.replace(" ", ""))
    fatti, saltati = [], []
    for t in targets:
        a = st.get(t, {}).get("attributes", {})
        modi = set(a.get("supported_color_modes") or [])
        d = {"entity_id": t}
        if luminosita is not None:
            d["brightness_pct"] = luminosita
        if kelvin:
            if "color_temp" not in modi and not modi & _RGB:
                saltati.append(t); continue
            if "color_temp" in modi:
                lo, hi = a.get("min_color_temp_kelvin") or 2000, a.get("max_color_temp_kelvin") or 6500
                d["color_temp_kelvin"] = max(lo, min(hi, kelvin))
            else:
                d["rgb_color"] = [255, 255, 255] if kelvin >= 4000 else [255, 180, 110]
        else:
            if not modi & _RGB:
                saltati.append(t); continue
            d["color_name"] = nome
        r = requests.post(f"{url}/api/services/light/turn_on", headers=h, json=d, timeout=10)
        if r.status_code >= 400:
            saltati.append(f"{t} (errore: {r.text[:80]})")
        else:
            fatti.append(t)
    msg = f"Colore «{colore}» applicato a: {', '.join(fatti) or 'nessuna luce'}."
    if saltati:
        msg += f" NON applicato a: {', '.join(saltati)} (" + ("non fanno quel colore: solo bianco caldo/freddo" if not kelvin else "non regolabili") + ")."
    return msg + f" Stato attuale: {_stati(url, h, targets)}. Riferisci all'utente SOLO questo, luce per luce."


@tool("Elenca le stanze/aree della casa con i dispositivi che contengono.")
def casa_aree() -> str:
    aree = casa_template("{% for a in areas() %}{{ area_name(a) }}: "
                         "{{ area_entities(a) | map('state_attr', 'friendly_name') | select | join(', ') }}\n"
                         "{% endfor %}")
    fuori = _senza_stanza()
    return "\n".join(x for x in (aree, fuori) if x) or "Nessuna area configurata in Home Assistant."


def _senza_stanza(massimo: int = 25) -> str:
    """I dispositivi comandabili che in Home Assistant non hanno una stanza (un relè appena aggiunto, un misuratore): senza questa
    riga non comparirebbero in nessun elenco per stanze. Con il nome con cui si trovano (dispositivo, pulsante, nome scelto)."""
    try:
        url, h = _ha()
        reg = _registro(url, h)
    except Exception:  # noqa: BLE001
        return ""
    scelti = {e: n for n, voci in _nomi_scelti().items() for e in voci}
    righe = []
    for e, d in sorted(reg.items()):
        if d["area"] or e.split(".")[0] not in CONTROLLABILI or e.split(".")[0] in ("scene", "script", "input_boolean"):
            continue
        if d["comandabili"] > 2 and e not in scelti:   # un dispositivo con decine di interruttori di servizio: non sono «cose di casa»
            continue
        detto = scelti.get(e) or (", ".join(d["fratelli"]) if 0 < len(d["fratelli"]) <= 2 and _di_fabbrica(d["dispositivo"] or d["nome"]) else "")
        righe.append(f"{e} «{d['nome']}»" + (f" = {detto}" if detto else ""))
    return ("Senza stanza: " + ", ".join(righe[:massimo])) if righe else ""


def mappa_casa_testo(massimo: int = 2200) -> str:
    """La mappa salvata della casa (stanza → dispositivi con id) più le note a mano dell'utente (dati/casa_note.txt), per il prompt.
    Le note non si toccano mai nell'aggiornamento notturno: ci vanno le cose che Home Assistant non sa (es. «il sensore del giardino è …»)."""
    from alisai.config import DATA
    def leggi(n):
        try:
            return (DATA / n).read_text(encoding="utf-8").strip()
        except OSError:
            return ""
    note = leggi("casa_note.txt")[:700]
    mappa = leggi("casa_mappa.txt")[:max(0, massimo - len(note) - 2)]
    return (mappa + ("\n\nNOTE SULLA CASA (dette dall'utente, valgono più della mappa):\n" + note if note else "")).strip()


@tool("Salva in modo permanente la MAPPA della casa letta da Home Assistant (stanze e dispositivi controllabili con il loro id), "
      "così i prossimi comandi di domotica sono più rapidi e precisi. Usalo quando l'utente chiede di mappare/memorizzare la casa.")
def casa_mappa_salva() -> str:
    from alisai.config import DATA
    righe = _leggi_mappa_completa()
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
    righe = _leggi_mappa_completa()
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


def _leggi_mappa_completa() -> str:
    """La mappa per stanze più, in testa, ciò che non ha una stanza (in testa perché la mappa nel prompt viene accorciata dal fondo)."""
    righe = _leggi_mappa()
    fuori = _senza_stanza(12) if righe else ""
    return (fuori + "\n" + righe).strip() if fuori else righe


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


def _di_casa() -> bool:
    """Chi chiede è il proprietario o della famiglia? (gli ospiti di Discord e gli Echo no)"""
    try:
        app = REGISTRY.context.get("app")
        cfg = REGISTRY.context["cfg"]
        chi = (getattr(app.brain._tl, "chi", "") or "").strip().lower()
        return app.brain._e_proprietario() or chi in [str(x).lower() for x in (cfg.get("famiglia", []) or [])]
    except Exception:  # noqa: BLE001
        return False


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
    from alisai import casa_pannello, casa_registro   # le stesse del pannello: mai due volte la stessa telecamera
    utili = {x["id"] for x in casa_pannello.telecamere_utili(states, casa_pannello._mappa(), casa_registro.leggi(states))}
    cams = [s for s in cams if s["entity_id"] in utili] or cams
    if telecamera:
        n = _norm(telecamera)
        cams = [s for s in cams if n in _norm(s["entity_id"]) or n in _norm(s["attributes"].get("friendly_name", ""))] or cams
    if not _di_casa():
        return "Le telecamere di casa le guardo solo per chi ci abita."
    from alisai import sensi
    se = sensi.get()
    if se is not None:   # prima i suoi occhi: il modello già caricato sul server guarda l'immagine (niente servizi esterni, niente costi)
        if not telecamera:   # senza nome: solo le telecamere della mappa di casa (non la mappa del robot, non i doppioni dello stesso obiettivo)
            cams = [s for s in cams if s["entity_id"] in {v.get("camera") for v in se.m["telecamere"].values()}] or cams[:1]
        out_l = []
        for s in [c for c in cams if not c["entity_id"].endswith("_map")][:2]:
            try:
                img = se.foto(s["entity_id"])
                d = se.descrivi(img, domanda + " In 1-3 frasi.", f"Immagine della telecamera di casa «{s['attributes'].get('friendly_name')}». ") if img else ""
            except Exception:  # noqa: BLE001
                d = ""
            if d:
                out_l.append(f"{s['attributes'].get('friendly_name')}: {d}")
        if out_l:
            return "\n".join(out_l)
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
    with connect(ws_url, open_timeout=10, max_size=32 * 2**20) as ws:   # il registro di una casa grande supera 1 MB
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


SINONIMI_STANZE = ({"soggiorno", "sala", "salotto", "salone"}, {"camera da letto", "camera", "camera matrimoniale"})


def _robot_stanze(st: list, vac: str) -> dict:
    """Le stanze che il robot conosce: interruttori «…_selected» con l'attributo room_id (li creano le integrazioni dei robot con la mappa a stanze)."""
    import os.path
    import re
    pf = re.sub(r"_vacuum$", "", vac.split(".", 1)[1])
    sw = [s for s in st if s["entity_id"].startswith("switch.") and s["entity_id"].endswith("_selected") and "room_id" in s.get("attributes", {})]
    sw = [s for s in sw if s["entity_id"].startswith(f"switch.{pf}_")] or sw
    nomi = [str(s["attributes"].get("friendly_name") or s["entity_id"]) for s in sw]
    comune = os.path.commonprefix(nomi) if len(nomi) > 1 else ""
    comune = comune[:comune.rfind(" ") + 1]
    return {_norm(n[len(comune):]): {"id": s["attributes"]["room_id"], "sw": s["entity_id"], "nome": n[len(comune):].strip()} for s, n in zip(sw, nomi)}


def _robot_trova(pezzo: str, stanze: dict):
    import difflib
    p = _norm(pezzo)
    p = " ".join(w for w in p.split() if w not in ("il", "lo", "la", "le", "i", "gli", "in", "nel", "nella", "stanza", "del", "della", "di"))
    if not p:
        return None
    if p in stanze:
        return stanze[p]
    for gruppo in SINONIMI_STANZE:
        if p in gruppo:
            for k in stanze:
                if k in gruppo:
                    return stanze[k]
    vicine = [k for k in stanze if p in k or k in p]
    if len(vicine) == 1:
        return stanze[vicine[0]]
    simili = difflib.get_close_matches(p, list(stanze), n=1, cutoff=0.75)
    return stanze[simili[0]] if simili else None


@tool("Comanda il robot aspirapolvere: lo manda a pulire UNA o più stanze precise («pulisci la cucina», «manda il robot in bagno e in corridoio»), tutta la casa, "
      "oppure lo ferma o lo rimanda alla base. Per sapere solo come sta (batteria, dov'è) NON serve: è già nello stato della casa. Riferisci solo quello che lo strumento restituisce.",
      stanze="Stanze da pulire separate da virgola, es. 'cucina' o 'bagno, corridoio'. Vuoto o 'tutta' = tutta la casa.",
      azione="pulisci (predefinito) | base (torna alla base) | pausa | ferma",
      modo="Facoltativo: aspira | lava | aspira_e_lava | aspira_poi_lava. Vuoto = come è impostato il robot.")
def robot_pulisci(stanze: str = "", azione: str = "pulisci", modo: str = "") -> str:
    import re
    import time as _t
    url, h = _ha()
    st = requests.get(f"{url}/api/states", headers=h, timeout=10).json()
    vac = next((s for s in sorted(st, key=lambda s: s["entity_id"]) if s["entity_id"].startswith("vacuum.")), None)
    if vac is None:
        return "In Home Assistant non c'è nessun robot aspirapolvere. NON dire che è partito."
    eid, stato = vac["entity_id"], str(vac.get("state", ""))
    if stato in ("unavailable", "unknown"):
        return "Il robot non è raggiungibile in questo momento (Home Assistant non lo vede): non è partito."

    def chiama(dominio, servizio, dati):
        r = requests.post(f"{url}/api/services/{dominio}/{servizio}", headers=h, json=dati, timeout=15)
        r.raise_for_status()

    def adesso():
        _t.sleep(2)
        try:
            return str(requests.get(f"{url}/api/states/{eid}", headers=h, timeout=10).json().get("state", "?"))
        except requests.RequestException:
            return "non verificato"

    az = (azione or "pulisci").strip().lower()
    semplici = {"base": "return_to_base", "torna": "return_to_base", "rientra": "return_to_base", "pausa": "pause", "ferma": "stop", "stop": "stop", "fermati": "stop"}
    if az in semplici:
        chiama("vacuum", semplici[az], {"entity_id": eid})
        return f"Comando {semplici[az]} mandato al robot. Stato adesso: {adesso()}."
    if stato == "cleaning":
        return "Il robot sta già pulendo: non l'ho fatto ripartire. Se vuoi cambiare stanza, prima fermalo (azione 'ferma')."
    conosciute = _robot_stanze(st, eid)
    pezzi = [p for p in re.split(r",|;|\+|\be\b|\bed\b", (stanze or "").lower()) if p.strip()]
    tutta = not pezzi or any(re.search(r"\btutt[aoe]\b|\bcasa\b|ovunque", p) for p in pezzi)
    if tutta:
        chiama("vacuum", "start", {"entity_id": eid})
        return f"Robot avviato per tutta la casa. Stato adesso: {adesso()}."
    if not conosciute:
        return "Questo robot in Home Assistant non espone le stanze: posso solo farlo partire per tutta la casa (stanze='tutta'). Non è partito."
    scelte, ignote = [], []
    for p in pezzi:
        s = _robot_trova(p, conosciute)
        if s is None:
            ignote.append(p.strip())
        elif s not in scelte:
            scelte.append(s)
    elenco = ", ".join(v["nome"] for v in conosciute.values())
    if ignote:
        return f"Non conosco la stanza «{', '.join(ignote)}». Le stanze del robot sono: {elenco}. Non è partito: chiedi quale intende."
    servizi = requests.get(f"{url}/api/services", headers=h, timeout=10).json()
    proprio = next((d for d in servizi if "rooms" in ((d.get("services", {}).get("clean_rooms") or {}).get("fields") or {})), None)
    nomi = ", ".join(s["nome"] for s in scelte)
    if proprio:
        campi = proprio["services"]["clean_rooms"]["fields"]
        dati = {"entity_id": eid, "rooms": [s["id"] for s in scelte]}
        m = {"aspira": "vacuum", "lava": "mop", "aspira_e_lava": "vacuum_and_mop", "aspira_poi_lava": "vacuum_then_mop"}.get((modo or "").strip().lower().replace(" ", "_"))
        opz = (((campi.get("mode") or {}).get("selector") or {}).get("select") or {}).get("options") or []
        if m and m in opz:
            dati["mode"] = m
        chiama(proprio["domain"], "clean_rooms", dati)
        return f"Robot mandato a pulire: {nomi}. Stato adesso: {adesso()}."
    chiama("switch", "turn_off", {"entity_id": [v["sw"] for v in conosciute.values() if v not in scelte]})
    chiama("switch", "turn_on", {"entity_id": [s["sw"] for s in scelte]})
    chiama("vacuum", "start", {"entity_id": eid})
    return f"Ho selezionato {nomi} e avviato il robot. Stato adesso: {adesso()}. (Questo robot non ha un comando diretto per le stanze: controlla che vada solo lì.)"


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
    cucina», «spegni tutte le luci dello studio». Se non è sicura di cosa fare restituisce None e decide il modello."""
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


@tool("Cosa sta succedendo in casa adesso e cosa è successo nelle ultime ore, dai sensori di Home Assistant: chi è in casa o fuori, "
      "l'auto a casa o no, chi è passato al citofono o davanti alle telecamere (con la descrizione di cosa hanno visto), "
      "cancello, frigo aperto, TV e casse accese e cosa trasmettono, condizionatori, robot aspirapolvere, luci, consumi, temperature, internet, abitudini di casa. "
      "Usalo per «è successo qualcosa?», «chi è passato?», «la macchina è a casa?», «quando è rientrato?», «il frigo è chiuso?».",
      ore="Quante ore indietro guardare (predefinito 6, massimo 336)",
      cosa="Facoltativo: una parola per filtrare (citofono, auto, frigo, tv, robot, luci, cancello, il nome di una persona…)")
def casa_cosa_succede(ore: int = 6, cosa: str = "") -> str:
    from datetime import datetime
    from alisai import sensi
    if not _di_casa():
        return "Cosa succede in casa lo racconto solo a chi ci abita."
    se = sensi.get()
    if se is None or not se.stati or not se.collegato or not se._c("attivo"):
        return "I sensi di casa sono spenti o non collegati a Home Assistant in questo momento: non ho dati aggiornati."
    ore = max(1, min(336, int(ore or 6)))
    ev = se.eventi(ore, cosa, peso_min=0 if cosa else 1, massimo=60)
    righe = ["DATI VERI DEI SENSORI, letti adesso: rispondi con questi (numeri compresi, così come sono) e non aggiungere fatti che qui non ci sono.", "ADESSO:"] + ["- " + r for r in se.stato_righe()]
    righe.append(f"ULTIME {ore} ORE" + (f" ({cosa})" if cosa else "") + ":")
    righe += [f"- {datetime.fromtimestamp(e['t']):%d/%m %H:%M} {e['testo']}" for e in ev] or ["- niente di rilevante"]
    ab = se.abitudini()
    if ab:
        righe.append("ABITUDINI: " + "; ".join(ab))
    return "\n".join(righe)


@tool("Dove si trova ADESSO una persona di casa o l'auto, dal GPS del telefono e dell'auto in Home Assistant: nome del posto, distanza e direzione "
      "da casa, se si sta muovendo, se l'auto è chiusa. Usalo per «dove sono?», «dove mi trovo?», «cercami», «trovami», «dov'è (nome)?», "
      "«dov'è la macchina?», «quanto sono lontano da casa?», «è già partito?». Non dire mai che non hai la posizione senza averlo chiamato.",
      chi="Il nome della persona, «io» per chi sta parlando, «auto» per la macchina, oppure vuoto per tutti")
def dove_si_trova(chi: str = "") -> str:
    from alisai import sensi
    if not _di_casa():
        return "Dove sono le persone di casa lo dico solo a chi ci abita."
    se = sensi.get()
    if se is None or not se.stati or not se.collegato or not se._c("attivo"):
        return "I sensi di casa sono spenti o non collegati a Home Assistant in questo momento: non ho dati aggiornati."
    c = (chi or "").strip()
    if c.lower() in ("io", "me", "mi", "mio", "noi", "utente", "proprietario", "tu"):   # «dove sono?»: è chi sta parlando
        try:
            app = REGISTRY.context.get("app")
            c = (getattr(app.brain._tl, "chi", "") or "").strip() or str(REGISTRY.context["cfg"].get("nome_utente", ""))
        except Exception:  # noqa: BLE001
            c = str(REGISTRY.context["cfg"].get("nome_utente", ""))
    return se.dove(c)


@tool("Dice una frase ad alta voce, con la tua voce, dalle casse di casa (Google Cast): una cassa per nome o stanza, oppure tutte. "
      "Usalo per «dillo in cucina», «avvisa in camera che è pronto», «chiama tutti a tavola», o per farti sentire in casa.",
      testo="La frase da dire", dove="Il nome della cassa o della stanza, oppure «tutte» (vuoto = la cassa degli avvisi)")
def parla_in_casa(testo: str, dove: str = "") -> str:
    from alisai import sensi
    if not _di_casa():
        return "Dalle casse di casa parlo solo se me lo chiede chi ci abita."
    se = sensi.get()
    if se is None or not se.stati:
        return "I sensi di casa non sono attivi."
    return se.parla_casse(testo, dove)
