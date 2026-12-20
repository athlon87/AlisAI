"""Il riquadro CASA dell'interfaccia: temperature, umidità, consumi, dispositivi nuovi o da configurare. Sola lettura su Home Assistant.

Quali sensori sono «di casa» lo dice la mappa dei Sensi (scoperta da Home Assistant, rifinita in dati/casa_sensi.json); senza,
si scelgono con prudenza. Se Home Assistant tarda a rispondere resta l'ultima lettura buona, così i numeri non vanno e vengono.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import datetime

import requests

from alisai.config import DATA

log = logging.getLogger("alisai.casa")
FILE_VISTI = DATA / "casa_visti.json"
TIENI = 600                    # per quanti secondi vale l'ultima lettura buona
FISICI = ("light", "switch", "sensor", "binary_sensor", "climate", "cover", "fan", "media_player", "vacuum", "lock", "camera")
SICUREZZA = ("motion", "occupancy", "door", "window", "opening", "garage_door", "smoke", "gas")
RX_NO_STANZA = re.compile(r"cpu|gpu|chip|disk|disco|nvme|batter|process|router|frig|fridge|freez|congel|boiler|caldaia|forno|oven|nozzle|printer|stampant|previs|forecast")
RX_FUORI = re.compile(r"outdoor|estern|fuori|outside|balcon|giardino")

_ultimo: dict = {}
_ultimo_t = 0.0
_mezzanotte: dict = {}         # (entità, giorno) -> contatore a mezzanotte
_scoperti: list = [0.0, []]    # ultimo controllo, elenco


def _numero(s) -> float | None:
    try:
        v = float(s["state"])
    except (KeyError, TypeError, ValueError):
        return None
    return v if v == v and abs(v) < 1e9 else None


def _gradi(s) -> float | None:
    v = _numero(s)
    if v is None:
        return None
    return round((v - 32) / 1.8, 1) if (s.get("attributes") or {}).get("unit_of_measurement") == "°F" else round(v, 1)


def _nome(s) -> str:
    return str((s.get("attributes") or {}).get("friendly_name") or s["entity_id"])[:60]


def _classe(s) -> str:
    return (s.get("attributes") or {}).get("device_class") or ""


def _mappa() -> dict:
    try:
        from alisai import sensi
        s = sensi.get()
        if s and s.m.get("temp_interne"):
            return s.m
    except Exception:  # noqa: BLE001
        log.debug("mappa dei sensi", exc_info=True)
    try:
        m = json.loads((DATA / "casa_sensi.json").read_text(encoding="utf-8"))
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _kwh_oggi(url: str, h: dict, entita: str, ora: float) -> float | None:
    """Consumo da mezzanotte: contatore di adesso meno quello di mezzanotte (letto una volta al giorno dallo storico di HA)."""
    giorno = datetime.now().strftime("%Y-%m-%d")
    chiave = (entita, giorno)
    if chiave not in _mezzanotte:
        inizio = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            r = requests.get(f"{url}/api/history/period/{inizio.isoformat()}", headers=h, timeout=5,
                             params={"filter_entity_id": entita, "end_time": inizio.replace(minute=1).isoformat(), "minimal_response": ""})
            _mezzanotte[chiave] = float(r.json()[0][0]["state"])
        except Exception:  # noqa: BLE001
            return None
    d = ora - _mezzanotte[chiave]
    return round(d, 2) if d >= 0 else None


def _novita(stati: list, registro: dict | None = None) -> list[str]:
    """Nomi dei dispositivi comparsi negli ultimi 7 giorni. La prima volta si prende solo nota di quello che c'è. Con il registro conta
    l'apparecchio: un sensore in più su uno che c'era già, un servizio internet o una copia video non sono dispositivi nuovi."""
    try:
        visti = json.loads(FILE_VISTI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        visti = {}
    primo, adesso, cambiato = not visti, time.time(), False
    for s in stati:
        e = s["entity_id"]
        if e.split(".")[0] in FISICI and e not in visti:
            visti[e] = 0 if primo else adesso
            cambiato = True
    if cambiato:
        try:
            FILE_VISTI.write_text(json.dumps(visti), encoding="utf-8")
        except OSError:
            log.debug("casa_visti non scritto", exc_info=True)
    nuova = lambda e: adesso - visti.get(e, 0) < 7 * 86400
    if registro:
        per_app: dict[str, list] = {}
        for s in stati:
            r = registro.get(s["entity_id"]) or {}
            if s["entity_id"] in visti and r.get("apparecchio") and not r["servizio"] and r["integrazione"] not in RITRASMETTONO:
                per_app.setdefault(r["apparecchio"], []).append(s["entity_id"])
        return sorted({registro[v[0]]["nome_app"] for v in per_app.values() if all(nuova(e) for e in v)
                       and not re.fullmatch(r"[\d.:]*", registro[v[0]]["nome_app"])})[:8]   # un indirizzo di rete non dice niente
    return sorted({_nome(s) for s in stati if nuova(s["entity_id"])})[:8]


def _cerca_scoperti():
    """Dispositivi che Home Assistant ha trovato in rete e non ha ancora configurato: ogni 6 ore, in un filo a parte."""
    if time.time() - _scoperti[0] < 6 * 3600:
        return
    _scoperti[0] = time.time()

    def vai():
        try:
            from alisai.tools.casa import ha_ws
            flows = ha_ws({"type": "config_entries/flow/progress"})[0] or []
            nomi = set()
            for f in flows:
                if (f.get("context") or {}).get("source") in ("reauth", "reconfigure"):
                    continue
                t = (f.get("context") or {}).get("title_placeholders") or {}
                nomi.add(str(t.get("name") or f.get("handler") or "?")[:60])
            _scoperti[1] = sorted(nomi)[:8]
        except Exception:  # noqa: BLE001
            log.debug("dispositivi scoperti", exc_info=True)

    threading.Thread(target=vai, daemon=True, name="casa-scoperti").start()


# la stessa telecamera compare in Home Assistant più volte: immagine scorrevole e nitida, istantanee, e a volte una seconda
# volta da un altro programma (Frigate accanto all'integrazione della marca). Nel pannello ne basta una per obiettivo
RX_FLUSSO = re.compile(r"(?i)(?:^|[_ ])(?:scorrevole|fluent[ei]?|nitid[oa]|trasparent[ei]|chiar[oa]|clear|bilanciat[oa]|balanced|sub|main|principale|secondari[oa]|istantane[ae]|snapshots?)(?=$|[_ ])")
RX_LEGGERO = re.compile(r"(?i)scorrevole|fluent|sub|secondari")
RX_FOTO = re.compile(r"(?i)istantane|snapshot")
# interruttori che Frigate crea per ogni sua telecamera: dicono che quella voce è la copia vista da Frigate
FLUSSI_FRIGATE = {"zoom", "sub", "main", "hd", "sd", "fluent", "clear", "high", "low", "stream", "live", "detect", "record", "wide", "tele"}
# integrazioni che rimandano il video di altre telecamere: se c'è quella della marca, le loro sono copie
RITRASMETTONO = {"frigate", "mjpeg", "generic", "ffmpeg", "onvif", "webrtc", "go2rtc", "rtsp_to_webrtc", "motioneye", "proxy", "local_file", "template"}
FRIGATE = ("detect", "motion", "recordings", "snapshots", "review_alerts", "review_detections", "audio_detection", "improve_contrast", "ptz_autotracker")


def _base(oid: str) -> str:
    return RX_FLUSSO.sub("", oid)


def _parole(testo: str) -> set:
    """Le parole che distinguono un apparecchio: senza numeri in coda e senza quelle che dicono solo il tipo di flusso."""
    return {w for p in re.split(r"[^a-zà-ù0-9]+", _base(testo.lower())) if (w := p.rstrip("0123456789")) and w not in FLUSSI_FRIGATE}


def _obiettivo(s, r: dict) -> str:
    """Il numero dell'obiettivo, per le telecamere che ne hanno più di uno («Lente 0», «Lente 1»). Mai dal «_2» che Home Assistant
    aggiunge da solo agli identificativi già presi."""
    x = re.search(r"(\d+)\s*$", r.get("originale") or "")
    return x[1] if x else ""


def copie_video(cams: list, registro: dict) -> set:
    """Le telecamere che rimandano soltanto il video di un'altra già presente (Frigate, MJPEG e simili)."""
    oid = lambda s: s["entity_id"].split(".", 1)[1]
    reg = lambda s: registro.get(s["entity_id"]) or {}
    copia = lambda s: reg(s).get("integrazione") in RITRASMETTONO
    tutte = lambda s: _parole(oid(s)) | _parole(reg(s).get("nome_app", ""))
    marca = [tutte(s) for s in cams if not copia(s) and s["state"] != "unavailable"]
    fuori = set()
    for integ in {reg(s)["integrazione"] for s in cams if copia(s)}:
        gruppo = [s for s in cams if reg(s).get("integrazione") == integ]
        # «live_ia_citofono», «live_ia_giardino»: l'inizio uguale per tutte è il nome del programma, non della telecamera
        pezzi = [oid(s).split("_") for s in gruppo]
        n = 0
        while len(pezzi) > 1 and all(len(p) > n + 1 and p[n] == pezzi[0][n] for p in pezzi):
            n += 1
        trovate = {s["entity_id"] for s, p in zip(gruppo, pezzi) if (w := _parole("_".join(p[n:]))) and any(w <= m for m in marca)}
        if n >= 2 and len(trovate) * 2 > len(gruppo):   # stesso programma, quasi tutte copie: lo sono anche le altre
            trovate = {s["entity_id"] for s in gruppo}
        fuori |= trovate
    return fuori


def telecamere_utili(stati: list, mappa: dict | None = None, registro: dict | None = None) -> list[dict]:
    """Una voce per ogni telecamera vera (per ogni obiettivo, se ne ha due). Con il registro di Home Assistant si va per apparecchio:
    comunque si chiamino i flussi, dello stesso obiettivo ne resta uno. Senza registro si guarda il nome. Tra i doppioni vince
    quella che risponde, poi quella già scelta dai sensi di casa, poi il video leggero. La mappa del robot non è una telecamera."""
    registro = registro or {}
    reg = lambda s: registro.get(s["entity_id"]) or {}
    scelte = {str(v.get("camera")) for v in ((mappa or {}).get("telecamere") or {}).values() if isinstance(v, dict)}
    ids = {s["entity_id"] for s in stati}
    robot = {reg(s).get("apparecchio") for s in stati if s["entity_id"].startswith("vacuum.")} - {"", None}
    cams = [s for s in stati if s["entity_id"].startswith("camera.") and not s["entity_id"].endswith("_map")
            and not reg(s).get("nascosta") and reg(s).get("apparecchio") not in robot]
    vive = [s for s in cams if s["state"] != "unavailable"]
    copie = copie_video(cams, registro) if registro else set()

    def copia_frigate(s) -> bool:   # senza registro: Frigate si riconosce dagli interruttori che crea
        oid = s["entity_id"].split(".", 1)[1]
        if not any(f"switch.{oid}_{x}" in ids for x in FRIGATE):
            return False
        parole = [w for w in _base(oid).split("_") if w and w not in FLUSSI_FRIGATE] or _base(oid).split("_")
        for o in vive:   # un'altra telecamera (non di Frigate) che ha nel nome le stesse parole di questa: è lo stesso apparecchio
            oo = o["entity_id"].split(".", 1)[1]
            if o is s or any(f"switch.{oo}_{x}" in ids for x in FRIGATE):
                continue
            p = _base(oo).split("_")
            if len(p) > len(parole) and all(w in p for w in parole):
                return True
        return False

    gruppi: dict[tuple, list] = {}
    for s in cams:
        r = reg(s)
        if s["entity_id"] in copie or (not r and copia_frigate(s)):
            continue
        chiave = (r["apparecchio"], _obiettivo(s, r)) if r.get("apparecchio") else ("", _base(s["entity_id"].split(".", 1)[1]))
        gruppi.setdefault(chiave, []).append(s)

    def voto(s):
        e = s["entity_id"]
        return (s["state"] == "unavailable", e not in scelte, bool(RX_FOTO.search(e)), not RX_LEGGERO.search(e), e)

    out = []
    for (app, ob), g in gruppi.items():
        s = min(g, key=voto)
        if app and reg(s).get("nome_app"):
            fratelli = sorted((o for a, o in gruppi if a == app), key=lambda o: int(o or 0))
            nome = reg(s)["nome_app"] + (f" · obiettivo {fratelli.index(ob) + 1}" if len(fratelli) > 1 else "")
        else:
            nome = re.sub(r"\s{2,}", " ", RX_FLUSSO.sub("", _nome(s))).strip() if len(g) > 1 or RX_FLUSSO.search(_nome(s)) else _nome(s)
        out.append({"id": s["entity_id"], "nome": nome or _nome(s), "stato": s["state"]})
    return sorted(out, key=lambda x: x["nome"].lower()) if registro else out


# luci, prese e interruttori del pannello, divisi per tipologia (in quest'ordine): così non arrivano tutti mischiati.
# Un interruttore va con il suo apparecchio: le opzioni del robot con il robot, quelle della mangiatoia con gli animali.
TIPI_COMANDI = ("luce", "presa", "elettrodomestico", "telecamera", "animali", "robot", "computer", "altro")
RX_PRESA = re.compile(r"(?i)\bpres[ae]\b|plug|socket|outlet|spina|ciabatta|shelly|sonoff|tasmota|\brel[eè]\b|relay")
RX_OPZ_CAMERA = re.compile(r"(?i)telecamer|citofon|campanell|doorbell|registra|record|\bftp\b|sirena|siren|infraross|\bpir\b|autofocus|tracciamento automatico|pattuglia")
RX_ANIMALI = re.compile(r"(?i)\bpet\b|animal|gatt|\bcats?\b|\bdogs?\b|cane|lettiera|litter|toilet|feed|mangiat|crocchett|erogazion|pasto|\bcibo\b|pappa|acquario|fontanell")
RX_ELETTRO = re.compile(r"(?i)frig|fridge|freezer|congelat|lavatric|washer|lavastovigl|dishwasher|asciugatric|dryer|forno|oven|microonde|condizionat|climatizz|\bclima\b|boiler|scaldabagno|caldaia|caff[eè]|coffee|bollitor|kettle|deumidific|purificat")
RX_COMPUTER = re.compile(r"(?i)\brgb\b|dram|\bram\b|geforce|radeon|\brtx\b|\bgtx\b|asrock|\basus\b|\bmsi\b|gigabyte|aorus|corsair|razer|logitech|nzxt|lian li|scheda madre|motherboard|tastiera|keyboard|mouse")
# solo parole che dicono «questo apparecchio serve agli animali» (una telecamera che riconosce gli animali non lo è)
RX_APP_ANIMALI = re.compile(r"(?i)lettiera|litter|toilet|feed|mangiat|crocchett|erogazion|pasto|gattino|fontanell|acquario")
ICONE_COMPUTER = ("mdi:developer-board", "mdi:expansion-card", "mdi:memory", "mdi:chip", "mdi:keyboard", "mdi:mouse", "mdi:fan", "mdi:desktop-tower")


TIPO_INTEGRAZIONE = {"petkit": "animali", "openrgb": "computer"}


def _nome_chiaro(s, registro: dict) -> str:
    """Il nome da mostrare: niente parole ripetute («Striscia Striscia LED»); un relè che si chiama ancora col codice di fabbrica
    prende il nome del suo pulsante, o almeno quello del modello."""
    nome = re.sub(r"(?i)\b(\w+)(?:\s+\1\b)+", r"\1", _nome(s)).strip()
    r = registro.get(s["entity_id"]) or {}
    if " " not in nome and re.search(r"[0-9a-fA-F]{6,}", nome) and r.get("apparecchio"):
        for e, x in registro.items():
            if x["apparecchio"] == r["apparecchio"] and e.startswith(("event.", "button.")) and not x["categoria"] and not x["nascosta"] and x["originale"]:
                return x["originale"][:60]
        return r.get("modello") or nome
    return nome


def _da_comandare(stati: list, registro: dict) -> list:
    """Le luci e gli interruttori che ha senso toccare da un pannello: raggiungibili, non nascosti in Home Assistant, non impostazioni
    interne di un apparecchio (notifiche, infrarossi, blocco bambini…). Un gruppo con una sola lampada e la lampada sono la stessa luce."""
    voci = [s for s in stati if s["entity_id"].split(".")[0] in ("light", "switch") and s["state"] != "unavailable"
            and not (registro.get(s["entity_id"]) or {}).get("nascosta") and (registro.get(s["entity_id"]) or {}).get("categoria", "") == ""]
    ids, doppie = {s["entity_id"] for s in voci}, set()
    for s in voci:
        membri = (s.get("attributes") or {}).get("entity_id")
        membri = [m for m in membri if m != s["entity_id"]] if isinstance(membri, (list, tuple)) else []
        if len(membri) == 1 and membri[0] in ids:
            doppie.add(membri[0])
    return [s for s in voci if s["entity_id"] not in doppie]


def comandi_per_tipo(stati: list, mappa: dict | None = None, registro: dict | None = None) -> list[dict]:
    """Luci e interruttori accesi o spenti, ognuno con la sua tipologia (vedi TIPI_COMANDI), in ordine di tipologia e di nome."""
    registro = registro or {}
    # apparecchi riconosciuti dal prefisso del nome: robot (aspirapolvere o mappa), telecamere, e tra queste chi serve agli animali
    robot, cam = set(), set()
    cam |= {str(v.get("prefisso")) for v in ((mappa or {}).get("telecamere") or {}).values() if isinstance(v, dict) and v.get("prefisso")}
    for s in stati:
        dom, oid = s["entity_id"].split(".", 1)
        if dom == "vacuum":
            robot.add(oid)
        elif dom == "camera" and oid.endswith("_map"):
            robot.add(oid[:-4])
        elif dom == "camera":
            cam.add(re.sub(r"(?:_lente|_lens)?(?:_\d+)?$", "", _base(oid)))
    cam.discard(""); robot.discard("")
    di = lambda p, oid: oid == p or oid.startswith(p + "_")
    animali = {p for p in cam if any(di(p, s["entity_id"].split(".", 1)[1]) and RX_APP_ANIMALI.search(f"{s['entity_id']} {_nome(s)}") for s in stati)}
    cam -= animali

    def tipo(s) -> str:
        dom, oid = s["entity_id"].split(".", 1)
        testo, attr = f"{oid.replace('_', ' ')} {_nome(s)}", s.get("attributes") or {}
        if any(di(p, oid) for p in robot):
            return "robot"
        if (t := TIPO_INTEGRAZIONE.get((registro.get(s["entity_id"]) or {}).get("integrazione"))):
            return t
        if any(di(p, oid) for p in animali) or (RX_ANIMALI.search(testo) and not any(di(p, oid) for p in cam)):
            return "animali"
        if dom == "light" and (attr.get("icon") in ICONE_COMPUTER or RX_COMPUTER.search(testo)):
            return "computer"
        if dom == "light":
            return "luce"
        if RX_ELETTRO.search(testo):
            return "elettrodomestico"
        # opzioni di una telecamera: col prefisso composto basta il nome; con uno di una parola sola, solo i comandi di Frigate
        if any(di(p, oid) and ("_" in p or oid[len(p) + 1:] in FRIGATE) for p in cam) or RX_OPZ_CAMERA.search(testo):
            return "telecamera"
        if _classe(s) == "outlet" or RX_PRESA.search(testo):
            return "presa"
        return "altro"

    out = [{"id": s["entity_id"], "nome": _nome_chiaro(s, registro), "on": s["state"] == "on", "tipo": tipo(s)} for s in _da_comandare(stati, registro)]
    return sorted(out, key=lambda x: (TIPI_COMANDI.index(x["tipo"]), x["nome"].lower()))


VISTI_IT = {"person": "persona", "dog": "cane", "cat": "gatto", "bird": "uccello"}   # ciò che conta in una zona: non l'auto parcheggiata


def sicurezza(stati: list, registro: dict | None = None) -> list[dict]:
    """Porte, fumo, movimento. Una riga per apparecchio per il movimento e la presenza (la telecamera che vede «persona», «veicolo» e
    «animale» è una sola); fuori le copie di Frigate, ciò che non risponde, gli apparecchi per animali e gli interruttori finti per la voce."""
    registro = registro or {}
    reg = lambda s: registro.get(s["entity_id"]) or {}
    copie = copie_video([s for s in stati if s["entity_id"].startswith("camera.")], registro) if registro else set()
    app_copie = {registro[e]["apparecchio"] for e in copie} - {""}
    righe: dict[str, dict] = {}
    for s in stati:
        c, r = _classe(s), reg(s)
        if not s["entity_id"].startswith("binary_sensor.") or c not in SICUREZZA or s["state"] not in ("on", "off") or r.get("nascosta"):
            continue
        if r.get("apparecchio") in app_copie and r.get("apparecchio") or TIPO_INTEGRAZIONE.get(r.get("integrazione")) == "animali":
            continue
        if r.get("integrazione") == "template" and re.search(r"(?i)\balexa\b|google", _nome(s)):
            continue
        acceso = s["state"] == "on"
        if c not in ("motion", "occupancy") or not r.get("apparecchio"):
            righe[s["entity_id"]] = {"nome": _nome(s), "on": acceso, "tipo": c}
            continue
        cosa = re.sub(r"(?i)\s*(occupancy|motion|movimento)\s*$", "", r.get("originale") or "").strip()
        if r.get("integrazione") == "frigate":
            cosa = VISTI_IT.get(cosa.lower(), "")
            acceso = acceso and bool(cosa)
        x = righe.setdefault(r["apparecchio"], {"nome": r["nome_app"] or _nome(s), "on": False, "tipo": c, "_visti": []})
        if acceso:
            x["on"], x["tipo"] = True, c
            if cosa and cosa.lower() not in x["_visti"]:
                x["_visti"].append(cosa.lower())
    return [{"nome": x["nome"] + (": " + ", ".join(x["_visti"]) if x.get("_visti") else ""), "on": x["on"], "tipo": x["tipo"]} for x in righe.values()]


RX_IMPOSTATA = re.compile(r"(?i)impostat|target|set[ _-]?point|desiderat")


def temperature_misurate(scelte: list, per_id: dict, registro: dict | None = None) -> list:
    """Dai sensori scelti toglie le temperature *impostate* (il numero scritto sulla valvola, non i gradi della stanza) e al loro posto
    mette quella misurata dallo stesso apparecchio, se c'è."""
    registro, out = registro or {}, []
    for e in scelte:
        s = per_id.get(e)
        if not s:
            continue
        if RX_IMPOSTATA.search(_nome(s)):
            app = (registro.get(e) or {}).get("apparecchio")
            stessa = lambda x: registro.get(x, {}).get("apparecchio") == app if app else re.sub(r"_\d+$", "", x) == re.sub(r"_\d+$", "", e)
            e = next((x for x, v in per_id.items() if x != e and x.startswith("sensor.") and _classe(v) == "temperature"
                      and stessa(x) and not RX_IMPOSTATA.search(_nome(v))), "")
        if e and e not in out:
            out.append(e)
    return out


def _componi(url: str, h: dict, stati: list, reg: dict | None = None) -> dict:
    per_id = {s["entity_id"]: s for s in stati}
    m, reg = _mappa(), reg or {}
    out: dict = {}
    out["casa"] = comandi_per_tipo(stati, m, reg)
    out["telecamere"] = telecamere_utili(stati, m, reg)
    out["sicurezza"] = sicurezza(stati, reg)

    # temperature: dentro casa solo i sensori di stanza (mai quello di fuori, mai chip, frigo e simili)
    fuori = m.get("temp_esterna") or ""
    dentro = m.get("temp_interne") or []
    temp = [s for s in stati if s["entity_id"].startswith("sensor.") and _classe(s) == "temperature"]
    if isinstance(dentro, str) and dentro:
        scelti = [s for s in temp if re.search(dentro, s["entity_id"])]
    elif dentro:
        scelti = [per_id[e] for e in dentro if e in per_id]
    else:
        scelti = [s for s in temp if not RX_NO_STANZA.search((s["entity_id"] + " " + _nome(s)).lower())
                  and not RX_FUORI.search((s["entity_id"] + " " + _nome(s)).lower())]
    scelti = [per_id[e] for e in temperature_misurate([s["entity_id"] for s in scelti], per_id, reg)]
    letture = [{"nome": re.sub(r"(?i)\s*temperatur[ae](?:\s+(?:misurat|attual|corrent)\w+)?\s*$", "", _nome(s)) or _nome(s), "v": g} for s in scelti
               if s["entity_id"] != fuori and (g := _gradi(s)) is not None and -20 < g < 50]
    if letture:
        out["temp_casa"] = round(sum(x["v"] for x in letture) / len(letture), 1)
        out["temps"] = sorted(letture, key=lambda x: x["nome"])[:14]
    est = {}
    if fuori in per_id and (g := _gradi(per_id[fuori])) is not None:
        est["temp"] = g
        um = per_id.get(re.sub(r"_(temperatura|temperature)$", "_umidita", fuori)) or per_id.get(re.sub(r"_(temperatura|temperature)$", "_humidity", fuori))
        if um and (u := _numero(um)) is not None:
            est["umidita"] = round(u)
    out["esterno"] = est

    # consumi: il contatore indicato nella mappa, più le altre misure di potenza che stanno assorbendo
    principale = m.get("potenza") or ""
    consumo: dict = {}
    if principale in per_id and (w := _numero(per_id[principale])) is not None:
        consumo["w"] = round(w)
        cont = re.sub(r"_(potenza|power)$", lambda x: "_energia" if x[1] == "potenza" else "_energy", principale)
        if cont != principale and cont in per_id and (k := _numero(per_id[cont])) is not None:
            if (oggi := _kwh_oggi(url, h, cont, k)) is not None:
                consumo["oggi"] = oggi
    altri = [{"nome": _nome(s), "w": round(w)} for s in stati
             if s["entity_id"].startswith("sensor.") and _classe(s) == "power" and s["entity_id"] != principale
             and (reg.get(s["entity_id"]) or {}).get("integrazione") not in ("statistics", "min_max", "filter")   # medie e minimi: non è ciò che si consuma ora
             and (s.get("attributes") or {}).get("unit_of_measurement") == "W" and (w := _numero(s)) is not None and w >= 1]
    if altri:
        consumo["altri"] = sorted(altri, key=lambda x: -x["w"])[:6]
    out["consumo"] = consumo

    _cerca_scoperti()
    giu = [s for s in stati if s["entity_id"].split(".")[0] in ("light", "switch", "climate", "cover", "camera", "vacuum", "lock")
           and s["state"] == "unavailable" and not (reg.get(s["entity_id"]) or {}).get("nascosta") and not (reg.get(s["entity_id"]) or {}).get("categoria")]
    nomi_giu = sorted({(reg.get(s["entity_id"]) or {}).get("nome_app") or _nome(s) for s in giu})   # una volta per apparecchio
    out["novita"] = {"nuovi": _novita(stati, reg), "da_configurare": _scoperti[1], "irraggiungibili": nomi_giu[:8], "n_giu": len(nomi_giu)}
    return out


def leggi() -> dict:
    """Il blocco «casa» della telemetria. Home Assistant non configurato o muto da troppo: {"casa": []}."""
    global _ultimo, _ultimo_t
    try:
        from alisai.tools.casa import _ha
        url, h = _ha()
        stati = requests.get(f"{url}/api/states", headers=h, timeout=5).json()
        if not isinstance(stati, list) or not stati:
            raise ValueError("risposta di Home Assistant senza dispositivi")
        from alisai import casa_registro
        _ultimo, _ultimo_t = _componi(url, h, stati, casa_registro.leggi(stati)), time.time()
    except Exception:  # noqa: BLE001
        log.debug("lettura casa", exc_info=True)
        if time.time() - _ultimo_t > TIENI:
            return {"casa": []}
    return dict(_ultimo)
