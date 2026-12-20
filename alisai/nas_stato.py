"""Archiviazione: lo stato del server come lo mostrano i sistemi dei NAS (dischi, gruppi, cartelle condivise, programmi, avvisi).

Solo lettura. Si leggono i file che Unraid tiene già in memoria (/var/local/emhttp): i dischi fermi restano fermi.
Backend della finestra «Archiviazione» della scrivania: GET /api/scrivania/nas (solo proprietario).
"""
from __future__ import annotations

import os
import re
import sys
import threading
import time

from alisai.tools.unraid import _ini, _parse_smart, host

_lock = threading.Lock()
_ultimo: dict[str, tuple[float, dict]] = {}
_rete: tuple[float, int, int] | None = None
_FILE = ("var.ini", "disks.ini", "shares.ini")
_CMD = ("cd /var/local/emhttp 2>/dev/null || exit 0; for f in " + " ".join(_FILE) + " smart/*; do [ -f \"$f\" ] && echo \"===FILE:$f===\" && cat \"$f\"; done; "
        "echo '===FILE:carico==='; cat /proc/loadavg /proc/uptime; nproc; echo '===FILE:mem==='; head -5 /proc/meminfo; "
        "echo '===FILE:net==='; r=$(ip route show default | awk '{print $5; exit}'); cat /sys/class/net/$r/statistics/rx_bytes /sys/class/net/$r/statistics/tx_bytes; "
        "echo '===FILE:gpu==='; command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits; "
        "echo '===FILE:avvisi==='; for f in /tmp/notifications/unread/*.notify; do [ -f \"$f\" ] && grep -hE '^(timestamp|subject|description|importance)=' \"$f\" && echo ---; done; true")


def disponibile() -> bool:
    return sys.platform == "linux" and os.path.exists("/.dockerenv")


def _n(v, se=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return se


def _pezzi(testo: str) -> dict[str, str]:
    out, qui = {}, None
    for riga in testo.splitlines():
        if m := re.fullmatch(r"===FILE:(.+)===", riga):
            qui = out.setdefault(m[1], [])
        elif qui is not None:
            qui.append(riga)
    return {k: "\n".join(v) for k, v in out.items()}


def _disco(nome: str, d: dict, smart: dict) -> dict:
    tot, liberi = _n(d.get("fsSize")), _n(d.get("fsFree"))
    avvisi = [a for a in smart.get("avvisi", [])]
    ok = d.get("status") == "DISK_OK"
    if not ok:
        avvisi.insert(0, "Unraid segnala un problema: " + d.get("status", "?"))
    if _n(d.get("numErrors")):
        avvisi.append(f"Errori di lettura o scrittura: {_n(d.get('numErrors'))}")
    temp = _n(d.get("temp"), -1)
    return {"nome": nome, "modello": (d.get("id", "").rsplit("_", 1)[0] or "").replace("_", " "),   # senza il numero di serie
            "tipo": d.get("type", ""), "ssd": d.get("rotational") == "0", "fermo": d.get("spundown") == "1", "temp": temp if temp >= 0 else None,
            "dim": _n(d.get("sizeSb") or d.get("size")) * 1024, "tot": tot * 1024, "usati": max(0, tot - liberi) * 1024 if tot else 0,
            "salute": "problema" if not ok or smart.get("salute") == "CRITICO" else "attenzione" if avvisi else "buona",
            "avvisi": avvisi[:6], "ore": smart.get("ore") or 0, "vita": smart.get("vita_residua_pct")}


def leggi(testo: str, adesso: float | None = None) -> dict:
    """Dal testo dei file allo stato da mostrare."""
    global _rete
    p, adesso = _pezzi(testo), adesso or time.time()
    if "disks.ini" not in p:
        return {"disponibile": False}
    v = _ini("[var]\n" + p.get("var.ini", "")).get("var", {})
    dischi = [_disco(n, d, _parse_smart(p["smart/" + n]) if p.get("smart/" + n) else {}) for n, d in _ini(p["disks.ini"]).items() if d.get("device") and n != "flash"]
    gruppi = {}
    for d in dischi:
        if d["tot"]:
            g = gruppi.setdefault("Dischi" if d["tipo"] == "Data" else d["nome"].capitalize(), {"tot": 0, "usati": 0, "dischi": 0})
            g["tot"] += d["tot"]
            g["usati"] += d["usati"]
            g["dischi"] += 1
    # lo spazio per cartella non si mostra: Unraid dà quello dei dischi interi e misurarlo sveglierebbe i dischi
    cartelle = [{"nome": n, "nota": s.get("comment", "")[:120], "veloce": s.get("useCache") in ("only", "prefer")}
                for n, s in _ini(p.get("shares.ini", "")).items()]
    carico = p.get("carico", "").split()
    mem = {m[1]: _n(m[2]) * 1024 for m in re.finditer(r"(\w+):\s+(\d+) kB", p.get("mem", ""))}
    net, rete = p.get("net", "").split(), None
    if len(net) >= 2:
        giu, su = _n(net[0]), _n(net[1])
        if _rete and 0.5 < adesso - _rete[0] < 120 and giu >= _rete[1] and su >= _rete[2]:
            s = adesso - _rete[0]
            rete = {"giu": int((giu - _rete[1]) / s), "su": int((su - _rete[2]) / s)}
        _rete = (adesso, giu, su)
    gpu = []
    for r in p.get("gpu", "").splitlines():
        c = [x.strip() for x in r.split(",")]
        if len(c) == 5:
            gpu.append({"nome": c[0].replace("NVIDIA", "").replace("GeForce", "").strip(), "temp": _n(c[1]), "uso": _n(c[2]), "usati": _n(c[3]), "tot": _n(c[4])})
    avvisi = []
    for blocco in p.get("avvisi", "").split("---"):
        x = dict(re.findall(r"^(\w+)=\"?(.*?)\"?$", blocco, re.M))
        if x.get("subject") or x.get("description"):
            titolo = re.sub(r"^(Notice|Warning|Alert) \[[^]]*\] - ", "", x.get("subject", ""))[:160]
            uguale = next((a for a in avvisi if a["titolo"] == titolo), None)   # lo stesso avviso di ogni notte conta una volta
            nuovo = {"t": _n(x.get("timestamp")), "titolo": titolo, "testo": x.get("description", "")[:300], "grave": x.get("importance") in ("alert", "warning"), "volte": 1 + (uguale["volte"] if uguale else 0)}
            if uguale:
                avvisi.remove(uguale)
                nuovo["t"] = max(nuovo["t"], uguale["t"])
            avvisi.append(nuovo)
    avvisi.sort(key=lambda a: -a["t"])
    controllo = _n(v.get("mdResyncPos"))
    return {"disponibile": True, "versione": v.get("version", ""), "acceso_da": _n(carico[5]) if len(carico) > 5 else 0,
            "carico": min(100, round(float(carico[0]) / max(1, _n(carico[7], 1)) * 100)) if len(carico) > 7 else None,
            "ram": {"tot": mem.get("MemTotal", 0), "usati": mem.get("MemTotal", 0) - mem.get("MemAvailable", 0)}, "rete": rete, "gpu": gpu, "avviato": v.get("mdState") == "STARTED",
            "parita": {"c_e": any(d["tipo"] == "Parity" for d in dischi), "pct": round(controllo / max(1, _n(v.get("mdResyncSize"), 1)) * 100, 1) if controllo else None,
                       "ultimo": _n(v.get("sbSynced2")) or _n(v.get("sbSynced")), "errori": _n(v.get("sbSyncErrs"))},
            "dischi": dischi, "gruppi": [{"nome": n, **g} for n, g in gruppi.items()], "cartelle": sorted(cartelle, key=lambda c: c["nome"].lower()), "avvisi": avvisi[:20]}


def stato() -> dict:
    if not disponibile():
        return {"disponibile": False}
    with _lock:
        t, v = _ultimo.get("stato", (0.0, {}))
        if time.time() - t > 4:
            v = leggi(host(_CMD))
            _ultimo["stato"] = (time.time(), v)
        return v


def _byte(s: str) -> int:
    m = re.match(r"([\d.]+)\s*([KMGT]?i?B)", s.strip())
    return int(float(m[1]) * {"B": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}[m[2][0]]) if m else 0


def programmi() -> list[dict]:
    """Memoria e processore dei contenitori accesi, dal più pesante."""
    if not disponibile():
        return []
    with _lock:
        t, v = _ultimo.get("programmi", (0.0, {}))
        if time.time() - t > 8:
            righe = [r.split("|") for r in host("docker stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}'", 30).splitlines()]
            v = {"l": sorted(({"nome": r[0], "cpu": float(r[1].rstrip("%") or 0) if re.fullmatch(r"[\d.]+%", r[1]) else 0.0, "ram": _byte(r[2].split("/")[0])} for r in righe if len(r) == 3), key=lambda x: -x["ram"])}
            _ultimo["programmi"] = (time.time(), v)
        return v["l"]
