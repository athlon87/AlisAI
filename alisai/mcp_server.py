"""Alisa come server MCP: i suoi strumenti si possono usare da Claude Code, Claude Desktop e da qualsiasi client MCP.

Semplice di proposito: un solo indirizzo (POST /mcp, JSON-RPC su HTTP), nessun giro di «inizializza prima di usare»: tools/list e tools/call rispondono sempre.
Sicurezza: spento di base; serve la chiave di accesso (Authorization: Bearer …); si offrono solo gli strumenti scelti da te; quelli «pericolosi» (che di solito chiedono
conferma) solo se lo permetti, e allora la conferma è quella del client. Ogni chiamata finisce in dati/mcp_log.jsonl.
"""
from __future__ import annotations

import json
import logging
import time

from alisai import mcp_cfg
from alisai.config import DATA

log = logging.getLogger("mcp")
VERSIONI = ("2025-06-18", "2025-03-26", "2024-11-05")
REGISTRO = DATA / "mcp_log.jsonl"


def _modulo(t) -> str:
    return getattr(t.func, "__module__", "").rsplit(".", 1)[-1]


def esponibili(registry) -> list:
    """Strumenti che si possono offrire: tutti (anche quelli ai server esterni sono esclusi per non rimbalzare)."""
    return [t for t in sorted(registry.tools.values(), key=lambda t: t.name) if not t.source.startswith("mcp:")]


RISERVATI_CASA = {"casa_cosa_succede", "dove_si_trova", "guarda_telecamera", "parla_in_casa"}   # diario, posizioni, telecamere e casse: a un client esterno solo se scelti a mano


def scelti(registry, cfg: dict | None = None) -> list:
    """Quelli effettivamente offerti: l'elenco scelto, o (se non è stato scelto niente) i gruppi di base senza strumenti pericolosi."""
    s = (cfg or mcp_cfg.leggi())["server"]
    tutti = esponibili(registry)
    if s.get("strumenti") is None:
        scelta = [t for t in tutti if _modulo(t) in mcp_cfg.GRUPPI_BASE and not t.dangerous and t.name not in RISERVATI_CASA]
    else:
        nomi = set(s["strumenti"]); scelta = [t for t in tutti if t.name in nomi]
    return scelta if s.get("pericolosi") else [t for t in scelta if not t.dangerous]


def _log(nome: str, args: dict, esito: str):
    try:
        with REGISTRO.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": int(time.time()), "strumento": nome, "args": str(args)[:160], "esito": esito[:120]}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def registro(n: int = 30) -> list[dict]:
    try:
        return [json.loads(r) for r in REGISTRO.read_text(encoding="utf-8").splitlines()[-n:]][::-1]
    except (OSError, ValueError):
        return []


def _errore(i, codice: int, msg: str) -> dict:
    return {"jsonrpc": "2.0", "id": i, "error": {"code": codice, "message": msg}}


def gestisci(msg: dict, registry) -> dict | None:
    """Una richiesta JSON-RPC → risposta (None per le notifiche)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _errore(msg.get("id") if isinstance(msg, dict) else None, -32600, "Richiesta non valida")
    m, i, p = msg["method"], msg.get("id"), msg.get("params") or {}
    if i is None:   # notifica (es. notifications/initialized): niente risposta
        return None
    if m == "initialize":
        v = p.get("protocolVersion") if p.get("protocolVersion") in VERSIONI else VERSIONI[0]
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": v, "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "AlisAI", "version": "2.0.1b"},
                "instructions": "Questi sono gli strumenti dell'assistente domestica AlisAI (casa, rete, Toolkit IT, note…). Chiama tools/list per l'elenco."}}
    if m == "ping":
        return {"jsonrpc": "2.0", "id": i, "result": {}}
    if m == "tools/list":
        tools = [{"name": t.name, "description": t.description, "inputSchema": t.schema,
                  "annotations": {"destructiveHint": bool(t.dangerous)}} for t in scelti(registry)]
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": tools}}
    if m == "tools/call":
        nome, args = p.get("name", ""), p.get("arguments") or {}
        t = next((x for x in scelti(registry) if x.name == nome), None)
        if t is None:
            return _errore(i, -32602, f"Strumento «{nome}» non disponibile (non è tra quelli offerti).")
        out, err = registry.call(nome, args, confirmed=True)   # i pericolosi arrivano qui solo se permessi: la conferma l'ha data il client
        _log(nome, args, ("ERRORE " if err else "ok ") + out)
        return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": out}], "isError": bool(err)}}
    return _errore(i, -32601, f"Metodo «{m}» non supportato")
