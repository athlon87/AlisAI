"""Controllo di integrità dei pacchetti distribuiti.

Il costruttore dei pacchetti scrive MANIFEST.sha256 (impronta SHA-256 di ogni file del programma) e ID_COPIA.txt (un codice
unico per ogni pacchetto costruito). All'avvio AlisAI confronta i file con l'elenco: se qualcuno è stato modificato o manca,
lo scrive nel registro e lo mostra in Diagnostica. Non blocca mai l'avvio: serve a capire se una copia è stata alterata.
Nello sviluppo e sul server di casa non c'è il file elenco e il controllo è silenzioso.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ESTENSIONI = {".py", ".js", ".html", ".json", ".css"}


def impronta(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes().replace(b"\r\n", b"\n"))   # a capo diversi (Windows/Mac) non contano
    return h.hexdigest()


def file_programma(radice: Path = ROOT) -> list[Path]:
    base = radice / "alisai"
    return sorted(p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in ESTENSIONI
                  and "__pycache__" not in p.parts and "avatar" not in p.parts)


def scrivi_manifest(radice: Path = ROOT) -> int:
    righe = [f"{impronta(p)}  {p.relative_to(radice).as_posix()}" for p in file_programma(radice)]
    (radice / "MANIFEST.sha256").write_text("\n".join(righe) + "\n", encoding="utf-8")
    return len(righe)


def verifica(radice: Path = ROOT) -> dict | None:
    """None se non c'è l'elenco; altrimenti {'ok': bool, 'modificati': [...], 'mancanti': [...], 'id': '...'}."""
    f = radice / "MANIFEST.sha256"
    if not f.exists():
        return None
    atteso = {}
    for r in f.read_text(encoding="utf-8").splitlines():
        if "  " in r:
            h, nome = r.split("  ", 1)
            atteso[nome.strip()] = h.strip()
    modificati, mancanti = [], []
    for nome, h in atteso.items():
        p = radice / nome
        if not p.exists():
            mancanti.append(nome)
        else:
            try:
                if impronta(p) != h:
                    modificati.append(nome)
            except OSError:
                modificati.append(nome)
    try:
        idc = (radice / "ID_COPIA.txt").read_text(encoding="utf-8").strip()
    except OSError:
        idc = ""
    return {"ok": not modificati and not mancanti, "modificati": modificati[:20], "mancanti": mancanti[:20], "id": idc}


if __name__ == "__main__":   # uso dal costruttore:  python -m alisai.integrita <cartella>
    import sys
    print(scrivi_manifest(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT), "file")
