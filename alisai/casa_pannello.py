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


def _novita(stati: list) -> list[str]:
    """Nomi dei dispositivi comparsi negli ultimi 7 giorni. La prima volta si prende solo nota di quello che c'è."""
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
    return sorted({_nome(s) for s in stati if adesso - visti.get(s["entity_id"], 0) < 7 * 86400})[:8]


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


def _componi(url: str, h: dict, stati: list) -> dict:
    per_id = {s["entity_id"]: s for s in stati}
    m = _mappa()
    out: dict = {}
    out["casa"] = [{"id": s["entity_id"], "nome": _nome(s), "on": s["state"] == "on"} for s in stati
                   if s["entity_id"].split(".")[0] in ("light", "switch") and s["state"] != "unavailable"]
    out["telecamere"] = [{"id": s["entity_id"], "nome": _nome(s), "stato": s["state"]} for s in stati if s["entity_id"].startswith("camera.")]
    out["sicurezza"] = [{"nome": _nome(s), "on": s["state"] == "on", "tipo": _classe(s)} for s in stati
                        if s["entity_id"].startswith("binary_sensor.") and _classe(s) in SICUREZZA]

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
    letture = [{"nome": re.sub(r"(?i)\s*temperatur[ae]\s*$", "", _nome(s)) or _nome(s), "v": g} for s in scelti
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
             and (s.get("attributes") or {}).get("unit_of_measurement") == "W" and (w := _numero(s)) is not None and w >= 1]
    if altri:
        consumo["altri"] = sorted(altri, key=lambda x: -x["w"])[:6]
    out["consumo"] = consumo

    _cerca_scoperti()
    giu = [s for s in stati if s["entity_id"].split(".")[0] in ("light", "switch", "climate", "cover", "camera", "vacuum", "lock")
           and s["state"] == "unavailable"]
    out["novita"] = {"nuovi": _novita(stati), "da_configurare": _scoperti[1], "irraggiungibili": sorted(_nome(s) for s in giu)[:8], "n_giu": len(giu)}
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
        _ultimo, _ultimo_t = _componi(url, h, stati), time.time()
    except Exception:  # noqa: BLE001
        log.debug("lettura casa", exc_info=True)
        if time.time() - _ultimo_t > TIENI:
            return {"casa": []}
    return dict(_ultimo)
