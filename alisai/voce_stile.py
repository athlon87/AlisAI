"""Stile di voce dell'utente (ritmo, volume, tono medio) dalle sue frasi a voce.

Privacy: dell'audio restano SOLO pochi numeri (medie in dati/voce_profilo.json); la registrazione non viene mai salvata.
"""
from __future__ import annotations

import json
import logging
import threading

import numpy as np

from alisai.config import DATA

log = logging.getLogger("voce_stile")
FILE = DATA / "voce_profilo.json"
_lock = threading.Lock()


def analizza(x: np.ndarray, sr: int = 16000) -> dict:
    """x: audio mono float32. Ritorna durata, volume (dBFS) e tono mediano (Hz, 0 se non si capisce)."""
    if len(x) < sr // 2:
        return {}
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    n = int(sr * 0.04)
    f0s = []
    for i in range(0, len(x) - n, n):
        f = x[i:i + n] - np.mean(x[i:i + n])
        if np.sqrt(np.mean(f ** 2)) < rms * 0.7:   # solo i tratti più forti (voce, non fruscio)
            continue
        ac = np.correlate(f, f, "full")[n - 1:]
        lo, hi = sr // 400, min(sr // 60, n - 1)
        if hi <= lo or ac[0] <= 0:
            continue
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.4:
            f0s.append(sr / k)
    return {"sec": len(x) / sr, "db": 20 * float(np.log10(rms)), "f0": float(np.median(f0s)) if len(f0s) >= 3 else 0.0}


def aggiorna(feat: dict, parole: int):
    """Aggiorna le medie mobili. Ritorna (profilo, etichetta del tono di questa frase)."""
    if not feat:
        return None, ""
    ritmo = parole / max(feat["sec"], 0.5)
    with _lock:
        try:
            p = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        except ValueError:
            p = {}
        n = int(p.get("n", 0))
        etichetta = ""
        if n >= 10:
            if ritmo > p["ritmo"] * 1.35 or feat["db"] > p["db"] + 6:
                etichetta = "concitato"
            elif ritmo < p["ritmo"] * 0.7 and feat["db"] < p["db"] - 3:
                etichetta = "calmo"
        a = 0.05 if n >= 20 else 1 / (n + 1)
        for k, v in (("ritmo", ritmo), ("db", feat["db"])):
            p[k] = v if n == 0 else p[k] * (1 - a) + v * a
        if feat["f0"]:
            p["f0"] = feat["f0"] if not p.get("f0") else p["f0"] * (1 - a) + feat["f0"] * a
        p["n"] = n + 1
        FILE.write_text(json.dumps(p), encoding="utf-8")
    return p, etichetta


def descrizione(p: dict) -> str:
    return (f"Quando parla a voce ha un ritmo medio di circa {p['ritmo']:.1f} parole al secondo"
            + (f" e un tono medio di circa {p['f0']:.0f} Hz" if p.get("f0") else "") + f" (su {p['n']} frasi).")
