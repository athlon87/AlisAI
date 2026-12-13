"""Banco di prova del «giudice» di Discord (DiscordBot._decidi): con quante frasi sceglie bene tra DIRETTA, INTERVENTO e SILENZIO.

Usa il prompt vero del codice e un Ollama vero: va lanciato a mano dopo ogni modifica del giudice (non parte con unittest).

    .venv\\Scripts\\python.exe tests\\banco_giudice.py --url http://SERVER:11434

Modello e contesto sono quelli già caricati (api/ps): così Ollama non ricarica niente. Meglio quando nessuno sta parlando con Alisa.
Frasi: tests/banco_giudice.json (inventate). Quelle vere della stanza, se le si vuole aggiungere, in dati/banco_giudice.json (mai nel repository).
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import time
from pathlib import Path

import requests

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from alisai.config import Config  # noqa: E402
from alisai.discordbot import DiscordBot  # noqa: E402

ESITI = ("DIRETTA", "INTERVENTO", "SILENZIO")


def carica(percorsi: list[Path]) -> list[dict]:
    casi = []
    for p in percorsi:
        if p.exists():
            casi += json.loads(p.read_text(encoding="utf-8"))
    for c in casi:
        if c.get("atteso") not in ESITI or not c.get("testo"):
            raise ValueError(f"caso non valido: {c}")
    return casi


class Giudice:
    """Il minimo che serve a _decidi: tutto il resto (il prompt, le scorciatoie) è il codice vero."""

    def __init__(self, url: str, modello: str, ctx: int, livello: int):
        self.url, self.modello, self.ctx, self.livello = url.rstrip("/"), modello, ctx, livello
        self.core = type("C", (), {"cfg": Config()})()
        self.chiamate, self.secondi = 0, 0.0

    def _livello(self) -> int:
        return self.livello

    def _modello(self, ruolo="pc"):
        return self

    def _chat(self, b, messaggi, num_ctx=4096, temperatura=0.4, extra=None, **_):
        t0 = time.time()
        r = requests.post(f"{self.url}/api/chat", timeout=120, json={
            "model": self.modello, "stream": False, "think": False, "keep_alive": "24h", "messages": messaggi,
            "options": {"temperature": temperatura, "num_ctx": self.ctx, **(extra or {})}})
        r.raise_for_status()
        self.chiamate += 1
        self.secondi += time.time() - t0
        return r.json().get("message", {}).get("content", "")

    def decidi(self, caso: dict) -> str:
        ora = time.time()
        self._conv = [(ora, n, t) for n, t in caso.get("prima", [])] + [(ora, caso["nome"], caso["testo"])]
        self._ult_gate, self._parla_fino, self._entrata = 0.0, 0.0, 0.0
        return DiscordBot._decidi(self, caso["nome"], caso["testo"])


def riassunto(casi: list[dict], dati: list[str]) -> str:
    tab = collections.Counter((c["atteso"], d) for c, d in zip(casi, dati))
    n = len(casi)
    giuste = sum(tab[(e, e)] for e in ESITI)
    per_lei = sum(tab[("DIRETTA", e)] for e in ESITI)
    tra_loro = sum(tab[("SILENZIO", e)] for e in ESITI)
    righe = [f"giuste {giuste}/{n} ({100 * giuste / max(1, n):.0f}%)",
             f"rivolte a lei e ignorate: {tab[('DIRETTA', 'SILENZIO')]}/{per_lei}",
             f"discorsi tra loro in cui si infila: {tra_loro - tab[('SILENZIO', 'SILENZIO')]}/{tra_loro}",
             "atteso → risposto   " + "".join(f"{e:>12}" for e in ESITI)]
    righe += [f"{a:<20}" + "".join(f"{tab[(a, d)]:>12}" for d in ESITI) for a in ESITI]
    return "\n".join(righe)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", default="http://127.0.0.1:11434")
    p.add_argument("--modello", default="", help="di serie quello già caricato")
    p.add_argument("--ctx", type=int, default=0, help="di serie il contesto del modello caricato")
    p.add_argument("--livello", type=int, default=3, choices=(2, 3), help="livello di /umana")
    p.add_argument("--frasi", nargs="*", help="file di casi al posto di quelli di serie")
    p.add_argument("--errori", action="store_true", help="mostra le frasi sbagliate")
    a = p.parse_args()
    if not a.modello or not a.ctx:
        caricati = requests.get(f"{a.url.rstrip('/')}/api/ps", timeout=10).json().get("models", [])
        if not caricati:
            sys.exit("Nessun modello caricato: indicare --modello e --ctx")
        a.modello = a.modello or caricati[0]["name"]
        a.ctx = a.ctx or int(caricati[0].get("context_length") or 4096)
    percorsi = [Path(f) for f in a.frasi] if a.frasi else [RADICE / "tests" / "banco_giudice.json", RADICE / "dati" / "banco_giudice.json"]
    casi = carica(percorsi)
    g = Giudice(a.url, a.modello, a.ctx, a.livello)
    dati = [g.decidi(c) for c in casi]
    print(f"{a.modello} · contesto {a.ctx} · livello {a.livello} · {len(casi)} frasi · "
          f"{g.chiamate} chiamate al modello, {g.secondi / max(1, g.chiamate):.2f} s l'una")
    print(riassunto(casi, dati))
    if a.errori:
        for c, d in zip(casi, dati):
            if d != c["atteso"]:
                print(f"  {c['atteso']} → {d}: {c['testo']}")


if __name__ == "__main__":
    main()
