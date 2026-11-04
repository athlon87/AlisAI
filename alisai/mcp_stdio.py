"""Ponte stdio → HTTP per i client MCP che vogliono un programma da avviare (es. Claude Desktop).

Uso:  python -m alisai.mcp_stdio [--url http://127.0.0.1:8765/mcp] [--token CHIAVE]
La chiave si può dare anche con la variabile ALISAI_TOKEN. Legge una richiesta JSON per riga dallo standard input e scrive le risposte sullo standard output.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import requests


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8765/mcp")
    ap.add_argument("--token", default=os.environ.get("ALISAI_TOKEN", ""))
    a = ap.parse_args()
    token = a.token
    if not token:   # nella cartella di AlisAI: la chiave dell'utente, letta solo qui
        f = Path(__file__).resolve().parent.parent / "dati" / "token.txt"
        token = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"})
    for riga in sys.stdin:
        riga = riga.strip()
        if not riga:
            continue
        try:
            msg = json.loads(riga)
            r = s.post(a.url, json=msg, timeout=120)
            if r.status_code == 202 or not r.content:
                continue
            sys.stdout.write(json.dumps(r.json(), ensure_ascii=False) + "\n"); sys.stdout.flush()
        except Exception as e:  # noqa: BLE001
            i = msg.get("id") if isinstance(locals().get("msg"), dict) else None
            if i is not None:
                sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": i, "error": {"code": -32000, "message": f"AlisAI non risponde: {e}"}}) + "\n"); sys.stdout.flush()


if __name__ == "__main__":
    main()
