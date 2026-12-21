"""Collegare un telefono con un QR: nel codice ci sono solo l'indirizzo e un codice usa e getta (una volta, 5 minuti), mai le chiavi.
Il telefono lo scambia con le chiavi su POST /api/collega. I codici stanno solo in memoria: un riavvio li annulla."""
from __future__ import annotations

import re
import secrets
import threading
import time

from alisai.config import DATA

DURATA = 300
ERRORI_MAX = 10   # dopo dieci codici sbagliati quello in attesa si annulla
LETTERE = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # senza I, L, O, 0, 1: si confondono
FILE = DATA / "indirizzo_telefono.txt"
_ATTESA: dict = {}
_lock = threading.Lock()


def nome_vero(cfg, nome) -> str:
    """Un soprannome dichiarato (Impostazioni → Soprannomi, «Tommy=Tommaso») è la stessa persona: ritorna il nome vero, altrimenti il nome com'è."""
    n = str(nome or "").strip()
    for pezzo in re.split(r"[;,\n]", str(cfg.get_path("rebrain.alias", "") or "")):
        a, _, b = (x.strip() for x in pezzo.partition("="))
        if a and b and a.lower() == n.lower():
            return b
    return n


def crea(utente: str, proprietario: bool) -> str:
    """Un codice nuovo; quello di prima non vale più."""
    with _lock:
        codice = "".join(secrets.choice(LETTERE) for _ in range(8))
        _ATTESA.clear()
        _ATTESA.update(codice=codice, scade=time.time() + DURATA, errori=0, utente=" ".join(str(utente or "").split())[:40], proprietario=proprietario is True)
        return codice


def usa(codice) -> dict | None:
    """{utente, proprietario} se il codice è giusto; da quel momento non vale più."""
    c = re.sub(r"[\s-]", "", codice).upper() if isinstance(codice, str) else ""
    with _lock:
        if not _ATTESA:
            return None
        if time.time() > _ATTESA["scade"]:
            _ATTESA.clear()
            return None
        if not secrets.compare_digest(c.encode(), _ATTESA["codice"].encode()):
            _ATTESA["errori"] += 1
            if _ATTESA["errori"] >= ERRORI_MAX:
                _ATTESA.clear()
            return None
        r = {"utente": _ATTESA["utente"], "proprietario": _ATTESA["proprietario"]}
        _ATTESA.clear()
        return r


def pulito(indirizzo) -> str:
    """https://nome.rete.ts.net[:porta], oppure vuoto: l'app accetta solo questi."""
    s = str(indirizzo or "").strip().lower()
    m = re.match(r"^(?:https://)?((?:[a-z0-9-]+\.){2,}ts\.net(?::\d{1,5})?)(?:[/#?].*)?$", s)
    return "https://" + m[1] if m else ""


def indirizzo() -> str:
    try:
        return pulito(FILE.read_text(encoding="utf-8"))
    except OSError:
        return ""


def ricorda(valore) -> str:
    """Tiene l'indirizzo Tailscale con cui si entra da fuori: serve a comporre il QR anche quando il PC usa quello di casa."""
    n = pulito(valore)
    if n and n != indirizzo():
        FILE.write_text(n, encoding="utf-8")
    return n
