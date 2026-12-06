"""Ricevitore delle segnalazioni anonime (gira sul server dello sviluppatore, separato dall'app).

Avvio:  python -m alisai.ricevitore      (porta ALISAI_RICEVITORE_PORT, predefinita 8780)
Accetta SOLO `POST /api/segnalazioni` con l'intestazione X-AlisAI-Chiave (chiave in dati/chiave_ricevitore.txt, creata al
primo avvio). Niente altro: nessuna pagina, nessun accesso all'app, nessun dato di AlisAI. Difese: chiave, tetto di
dimensione, schema fisso (campi sconosciuti scartati), limiti di frequenza per codice e per indirizzo, secondo oscuramento
di ogni testo, tetto al numero di file. L'indirizzo IP di chi invia NON viene salvato.
"""
import hmac
import json
import os
import secrets
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request

from alisai import diario
from alisai.config import DATA

CARTELLA = DATA / "segnalazioni"
CHIAVE_FILE = DATA / "chiave_ricevitore.txt"
MAX_BYTE = 200_000
MAX_FILE = 5000
LIM_IP, LIM_ID = 30, 12   # richieste all'ora

CAMPI_TESTO = {"id": 32, "versione": 80, "motivo": 30, "sistema": 120, "modalita": 30, "commento": 1500}
_conta: dict[str, list[float]] = {}


def chiave() -> str:
    env = os.environ.get("ALISAI_RICEVITORE_CHIAVE", "").strip()
    if env:
        return env
    if CHIAVE_FILE.exists():
        return CHIAVE_FILE.read_text(encoding="utf-8").strip()
    k = secrets.token_urlsafe(24)
    CHIAVE_FILE.write_text(k, encoding="utf-8")
    return k


def _limite(chiave_: str, massimo: int) -> bool:
    ora = time.time()
    v = [t for t in _conta.get(chiave_, []) if ora - t < 3600]
    if len(v) >= massimo:
        _conta[chiave_] = v
        return False
    v.append(ora)
    _conta[chiave_] = v
    if len(_conta) > 5000:
        for k in [k for k, x in _conta.items() if not x or ora - x[-1] > 3600][:2000]:
            _conta.pop(k, None)
    return True


def pulito(d: dict) -> dict:
    """Schema fisso: tiene solo i campi attesi, con tipi e lunghezze controllati, e oscura di nuovo ogni testo."""
    out = {k: diario.pulisci(str(d.get(k, "")), True)[:n] for k, n in CAMPI_TESTO.items()}
    out["v"] = 1
    out["ora"] = int(d.get("ora", 0)) if str(d.get("ora", "")).isdigit() else int(time.time())
    out["un_solo_pc"] = bool(d.get("un_solo_pc"))
    out["salute"] = [{"id": diario.pulisci(str(s.get("id", "")))[:30], "stato": diario.pulisci(str(s.get("stato", "")))[:12],
                      "motivo": diario.pulisci(str(s.get("motivo", "")), True)[:200]}
                     for s in (d.get("salute") or [])[:30] if isinstance(s, dict)]
    out["eventi"] = [{"gr": str(e.get("gr", ""))[:10], "comp": diario.pulisci(str(e.get("comp", "")))[:30],
                      "cosa": diario.pulisci(str(e.get("cosa", "")), True)[:260], "perche": diario.pulisci(str(e.get("perche", "")), True)[:300],
                      "tec": diario.pulisci(str(e.get("tec", "")), True)[:900], "n": int(e["n"]) if str(e.get("n", "")).isdigit() else 1,
                      "t": int(e["t"]) if str(e.get("t", "")).isdigit() else 0}
                     for e in (d.get("eventi") or [])[:60] if isinstance(e, dict)]
    out["commento"] = diario.pulisci(str(d.get("commento", "")))[:1500]
    return out


def salva(d: dict) -> Path:
    giorno = CARTELLA / time.strftime("%Y-%m-%d")
    giorno.mkdir(parents=True, exist_ok=True)
    nome = f"{time.strftime('%H%M%S')}-{''.join(c for c in d['id'] if c.isalnum())[:8] or 'anon'}-{''.join(c for c in d['motivo'] if c.isalnum())[:10] or 'x'}.json"
    p = giorno / nome
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tutti = sorted(CARTELLA.glob("*/*.json"))
    for vecchio in tutti[:max(0, len(tutti) - MAX_FILE)]:
        vecchio.unlink(missing_ok=True)
    return p


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
CHIAVE = chiave()


@app.post("/api/segnalazioni")
async def ricevi(request: Request):
    k = request.headers.get("x-alisai-chiave", "")
    if not hmac.compare_digest(k, CHIAVE):
        raise HTTPException(401)
    ip = request.client.host if request.client else "?"   # serve solo al limite di frequenza, non viene salvato
    if not _limite("ip:" + ip, LIM_IP):
        raise HTTPException(429)
    corpo = await request.body()
    if len(corpo) > MAX_BYTE:
        raise HTTPException(413)
    try:
        d = json.loads(corpo)
        if not isinstance(d, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(400) from None
    p = pulito(d)
    if not _limite("id:" + p["id"], LIM_ID):
        raise HTTPException(429)
    salva(p)
    return {"ok": True}


@app.get("/api/ultima")
async def ultima(request: Request):
    """Ultima versione pubblicata: dati/rilasci/ultima.json = {"build": "2026-11-05", "etichetta": "1.0 beta 2", "nota": "...", "url": "https://..."}."""
    if not hmac.compare_digest(request.headers.get("x-alisai-chiave", ""), CHIAVE):
        raise HTTPException(401)
    try:
        return json.loads((DATA / "rilasci" / "ultima.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


@app.get("/salute")
async def salute():
    return {"ok": True}


if __name__ == "__main__":
    CARTELLA.mkdir(parents=True, exist_ok=True)
    print(f"Ricevitore AlisAI: porta {os.environ.get('ALISAI_RICEVITORE_PORT', '8780')}; chiave in {CHIAVE_FILE}")
    uvicorn.run(app, host=os.environ.get("ALISAI_RICEVITORE_HOST", "0.0.0.0"), port=int(os.environ.get("ALISAI_RICEVITORE_PORT", "8780")),
                access_log=False, log_level="warning")
