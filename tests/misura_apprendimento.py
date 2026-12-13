"""Quanto e come impara: numeri sui ricordi (quanti, doppioni, banalità, mai richiamati). Sola lettura, solo conteggi: né testi né nomi.

    .venv\\Scripts\\python.exe tests\\misura_apprendimento.py --dati dati

Sul server si passa al contenitore dallo standard input: docker exec -i alisai python - --dati /app/dati < misura_apprendimento.py
(solo libreria standard, apposta). «Richiamato» = il ricordo è entrato nel contesto di una risposta: non dice se la risposta l'ha usato.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import json
import re
import sqlite3
import time
from pathlib import Path

VUOTE = {"sono", "della", "dello", "delle", "degli", "alla", "alle", "nella", "come", "anche", "molto", "sempre", "questa", "questo",
         "quella", "quello", "vuole", "essere", "fare", "cosa", "persona", "dice", "detto", "piace", "utente"}
GIORNO = 86400


def radici(t: str) -> set[str]:
    return {w[:4] for w in re.findall(r"\w{4,}", (t or "").lower()) if w not in VUOTE}


def simili(a: str, b: str) -> bool:
    """Quasi la stessa cosa detta in altro modo (add_fact ferma solo i testi uguali oltre l'85%)."""
    x, y = radici(a), radici(b)
    if x and y and len(x & y) / len(x | y) >= 0.6:
        return True
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.72


def con_gemello(voci: list[tuple[str, str]]) -> int:
    """Quante voci (gruppo, testo) hanno almeno una gemella nello stesso gruppo."""
    gruppi = collections.defaultdict(list)
    for g, t in voci:
        gruppi[g].append(t)
    n = 0
    for testi in gruppi.values():
        segnate = set()
        for i, a in enumerate(testi):
            for j in range(i + 1, len(testi)):
                if simili(a, testi[j]):
                    segnate |= {i, j}
        n += len(segnate)
    return n


def ricordi(db: Path, ora: float) -> None:
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    righe = [dict(r) for r in con.execute("SELECT testo, tipo, fonte, chi, peso, usi, creato, attivo FROM fatti")]
    con.close()
    vivi = [r for r in righe if r["attivo"]]
    auto = [r for r in vivi if r["fonte"] == "auto"]
    print(f"RICORDI: {len(righe)} in tutto, {len(vivi)} attivi; imparati da sola (attivi) {len(auto)}")
    spenti = [r for r in righe if not r["attivo"]]
    print("  spenti (per fonte): " + ", ".join(f"{k} {v}" for k, v in collections.Counter(r["fonte"] for r in spenti).most_common()))
    print("  per tipo (da sola): "+ ", ".join(f"{k} {v}" for k, v in collections.Counter(r["tipo"] for r in auto).most_common()))
    print("  per fonte (attivi): " + ", ".join(f"{k} {v}" for k, v in collections.Counter(r["fonte"] for r in vivi).most_common()))
    giorni = collections.Counter(int((ora - (r["creato"] or 0)) // GIORNO) for r in righe if r["fonte"] == "auto")
    print("  nuovi da sola negli ultimi 7 giorni (oggi per primo): " + " ".join(str(giorni.get(g, 0)) for g in range(7)))
    vecchi = [r for r in auto if ora - (r["creato"] or 0) > 7 * GIORNO]
    print(f"  mai richiamati, più vecchi di 7 giorni: {sum(1 for r in vecchi if not r['usi'])} su {len(vecchi)}")
    print(f"  mai richiamati in tutto: {sum(1 for r in auto if not r['usi'])} su {len(auto)}")
    print(f"  confermati più volte: {sum(1 for r in auto if (r['peso'] or 1) > 1)}")
    print(f"  con un quasi doppione: {con_gemello([(r['chi'] or '', r['testo']) for r in vivi])} su {len(vivi)} attivi")
    print(f"  troppo poveri (meno di 3 parole che contano): {sum(1 for r in auto if len(radici(r['testo'])) < 3)}")


def leggi_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        return {}


def persone(dati: Path) -> None:
    d = leggi_json(dati / "persone.json")
    veri = [e for e in d.values() if not e.get("escluso")]
    voci = [(str(i), r["testo"]) for i, e in enumerate(veri) for r in e.get("ricordi", [])]
    print(f"PERSONE: {len(veri)} ({sum(1 for e in veri if e.get('profilo'))} con un profilo, {len(d) - len(veri)} hanno chiesto di essere dimenticate)")
    print(f"  ricordi sulle persone: {len(voci)}, con un quasi doppione {con_gemello(voci)}; persone con appunti ma nessun ricordo: "
          f"{sum(1 for e in veri if e.get('profilo') and not e.get('ricordi'))}")
    o = leggi_json(dati / "ospiti.json")
    print(f"  frasi tenute degli ospiti: {sum(len(e.get('frasi', [])) for e in o.values())} di {len(o)} persone")


def coda(dati: Path) -> None:
    f = dati / "coda_studio.jsonl"
    n = len(f.read_text(encoding="utf-8").splitlines()) if f.exists() else 0
    print(f"CODA DI STUDIO: {n} frasi in attesa della notte")
    esiti = []
    for log in sorted(dati.glob("alisai.log*"), key=lambda p: p.stat().st_mtime):
        for riga in log.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.search(r"sonno: studiate (\d+) frasi, imparate (\d+) cose, (\d+) rimaste", riga)
            if m:
                esiti.append("/".join(m.groups()))
    print("  ultime notti (studiate/imparate/rimaste): " + (", ".join(esiti[-7:]) or "nessuna nel log"))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dati", default="dati")
    dati = Path(p.parse_args().dati)
    if (dati / "memoria.db").exists():
        ricordi(dati / "memoria.db", time.time())
    else:
        print("memoria.db non trovato")
    persone(dati)
    coda(dati)


if __name__ == "__main__":
    main()
