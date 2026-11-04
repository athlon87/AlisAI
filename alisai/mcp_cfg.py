"""Configurazione MCP (dati/mcp.json): quali strumenti di Alisa si offrono all'esterno (server) e quali server MCP esterni usa Alisa (client)."""
from __future__ import annotations

import json
import re
import threading

from alisai.config import DATA

FILE = DATA / "mcp.json"
_lock = threading.Lock()
PREDEFINITO = {"server": {"attivo": False, "strumenti": None, "pericolosi": False}, "client": []}
# gruppi di strumenti (modulo) offerti di base quando si accende il server: niente memoria personale, email, file di casa o comandi sul server
GRUPPI_BASE = {"rete", "tecnico", "casa", "domotica", "toolkit", "web"}


def leggi() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    out = {"server": {**PREDEFINITO["server"], **(d.get("server") or {})}, "client": [x for x in (d.get("client") or []) if isinstance(x, dict)]}
    return out


def scrivi(d: dict):
    with _lock:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(FILE)


def id_sicuro(testo: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", testo.strip().lower())[:24] or "srv"
