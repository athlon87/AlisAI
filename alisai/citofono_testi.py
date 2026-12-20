"""Le parole di casa nelle frasi del citofono: come si chiama il passaggio che si apre e dove si può lasciare un pacco.

Nel codice ci sono solo parole neutre. Quelle di una casa precisa stanno in dati/citofono_testi.json (fuori dal repository), tutte facoltative:
    {"varco": "nome maschile, va dopo «il»", "dove": "dove lasciare il pacco", "zona": "in che parte della casa, detta prima di «dove»"}
Per esempio {"varco": "portone", "dove": "dietro il portone", "zona": "nell'androne"}. Si leggono all'avvio.
Cambiano solo queste parole: le regole di sicurezza del citofono restano fisse nel codice.
"""
from __future__ import annotations

import json
import logging
import re

from alisai.config import DATA

log = logging.getLogger("alisai.citofono")

FILE = DATA / "citofono_testi.json"
NEUTRI = {"varco": "cancello", "dove": "all'ingresso", "zona": ""}
_PAROLE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ'’ ]{1,40}")   # solo parole: finiscono anche nelle istruzioni del modello


def leggi(file=None) -> dict[str, str]:
    """I valori di casa sopra quelli neutri; un file rovinato o un valore strano non fermano il citofono."""
    out = dict(NEUTRI)
    try:
        d = json.loads((file or FILE).read_text(encoding="utf-8"))
        items = d.items()
    except FileNotFoundError:
        return out
    except (OSError, ValueError, AttributeError):
        log.warning("citofono_testi.json non leggibile: uso le parole neutre")
        return out
    for k, v in items:
        if k in NEUTRI and isinstance(v, str) and _PAROLE.fullmatch(v.strip()):
            out[k] = v.strip()
        else:
            log.warning("citofono_testi.json: un valore non va bene e lo salto")
    return out


_t = leggi()
VARCO, DOVE = _t["varco"], _t["dove"]
DOVE_ESTESO = f"{_t['zona']} {DOVE}".strip()        # «nell'androne dietro il portone»
DOVE_BREVE = _t["zona"] or DOVE                     # per i titoli delle notifiche
# la regola fissa nomina sempre cancello e porta, più il varco di casa se ha un altro nome
MAI_APRE = "il cancello" + (f", il {VARCO}" if VARCO != "cancello" else "") + " o la porta"
