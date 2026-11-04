"""Indice dei file del NAS (foto, documenti, video) per trovarne uno preciso e mandarlo su Telegram.

Tiene solo nome, cartella, data e dimensione (non legge il contenuto): è veloce e leggero. Le cartelle sono quelle
viste dentro il container, in sola lettura. Si rifà da solo ogni tanto; mentre si aggiorna si usa quello vecchio.
"""
from __future__ import annotations

import fnmatch
import logging
import os
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path

log = logging.getLogger("nas")

FOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif", ".bmp", ".tif", ".tiff"}
DOCUMENTI = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".txt", ".rtf", ".csv", ".epub"}
VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
AUDIO = {".mp3", ".flac", ".wav", ".m4a", ".ogg", ".opus", ".aac", ".wma", ".aiff"}
TIPI = {"foto": FOTO, "documento": DOCUMENTI, "video": VIDEO, "audio": AUDIO}
MIN_BYTE = {".png": 100_000, ".gif": 100_000, ".bmp": 100_000, ".txt": 300}   # i piccoli png/gif sono icone di programmi
MIN_BYTE_DEFAULT = 15_000
LIMITE_TELEGRAM = 50 * 1024 * 1024
PAROLE_VUOTE = {"il", "lo", "la", "le", "i", "gli", "di", "del", "della", "dello", "dei", "delle", "un", "una", "mia", "mio", "miei",
                "mie", "mi", "per", "favore", "su", "in", "a", "da", "e", "che", "con", "foto", "fotografia", "immagine", "documento",
                "video", "filmato", "audio", "musica", "canzone", "brano", "registrazione",
                "file", "mandami", "inviami", "invia", "manda", "cerca", "trova", "dammi", "vorrei", "voglio", "nas", "unraid", "telegram"}


def norm(s: str) -> str:
    """Minuscolo senza accenti: «Più» e «piu» si trovano uguale."""
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))


def parole(testo: str) -> list[str]:
    import re
    return [w for w in re.findall(r"[a-z0-9]+", norm(testo)) if w not in PAROLE_VUOTE and (len(w) > 1 or w.isdigit())]


class NasIndex:
    def __init__(self, db_path: Path, radici: list[str], escluse: list[str] | None = None, radice_host: str = "/mnt/user/Documenti"):
        self.db_path = Path(db_path)
        self.radici = [str(Path(r)) for r in radici]
        self.radice_host = radice_host   # la stessa cartella vista dall'host Unraid: per scrivere i file nuovi
        self.escluse = [e.lower() for e in (escluse or [])]
        self.stato = {"fase": "fermo", "file": 0, "ultimo": 0.0}
        self._lock = threading.Lock()
        con = self._db()
        con.execute("CREATE TABLE IF NOT EXISTS f (percorso TEXT PRIMARY KEY, nome TEXT, tipo TEXT, mtime REAL, size INTEGER, chiave TEXT)")
        con.execute("CREATE INDEX IF NOT EXISTS f_tipo ON f(tipo)")
        con.execute("CREATE TABLE IF NOT EXISTS d (percorso TEXT PRIMARY KEY, nome TEXT, chiave TEXT)")
        con.commit()
        self.stato["file"] = con.execute("SELECT count(*) FROM f").fetchone()[0]
        con.close()

    def _db(self):
        con = sqlite3.connect(str(self.db_path), timeout=30, check_same_thread=False)
        con.execute("PRAGMA journal_mode=WAL")
        return con

    # --- scansione ----------------------------------------------------------
    def _escluso(self, nome: str) -> bool:
        n = nome.lower()
        return n.startswith(".") or any(fnmatch.fnmatch(n, p) for p in self.escluse)

    def _elenca(self, stop, cartelle: list):
        tipo_di = {e: t for t, es in TIPI.items() for e in es}
        for radice in self.radici:
            for dirpath, dirnames, filenames in os.walk(radice):
                if stop is not None and stop.is_set():
                    return
                dirnames[:] = [d for d in dirnames if not self._escluso(d)]
                cartelle.append((dirpath, os.path.basename(dirpath), norm(dirpath)))
                for f in filenames:
                    ext = os.path.splitext(f)[1].lower()
                    t = tipo_di.get(ext)
                    if not t or f.startswith(("~$", ".")):
                        continue
                    p = os.path.join(dirpath, f)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    if st.st_size >= MIN_BYTE.get(ext, MIN_BYTE_DEFAULT):
                        yield p, f, t, st.st_mtime, st.st_size

    def aggiorna(self, stop: threading.Event | None = None):
        if not self._lock.acquire(blocking=False):
            return
        try:
            self.stato["fase"] = "scansione"
            t0 = time.time()
            cartelle: list = []
            righe = [(p, f, t, m, s, norm(p)) for p, f, t, m, s in self._elenca(stop, cartelle)]
            if stop is not None and stop.is_set():
                return
            con = self._db()
            with con:
                con.execute("DELETE FROM f")
                con.executemany("INSERT OR REPLACE INTO f VALUES(?,?,?,?,?,?)", righe)
                con.execute("DELETE FROM d")
                con.executemany("INSERT OR REPLACE INTO d VALUES(?,?,?)", cartelle)
            con.close()
            self.stato.update(file=len(righe), ultimo=time.time())
            log.info("indice del NAS: %d file (%d foto), %d cartelle in %.0f s", len(righe), sum(1 for r in righe if r[2] == "foto"),
                     len(cartelle), time.time() - t0)
        finally:
            self.stato["fase"] = "fermo"
            self._lock.release()

    # --- ricerca ------------------------------------------------------------
    def cerca(self, testo: str, tipo: str = "", anno: int = 0, giorni: int = 0, k: int = 8) -> list[dict]:
        """File che contengono tutte le parole (nel nome o nelle cartelle). Prima quelli col nome più vicino, poi i più recenti."""
        parole_q = parole(testo)
        sql, args = "SELECT percorso, nome, tipo, mtime, size FROM f WHERE 1=1", []
        for w in parole_q:
            sql += " AND chiave LIKE ?"
            args.append(f"%{w}%")
        if tipo in TIPI:
            sql += " AND tipo=?"
            args.append(tipo)
        if giorni:
            sql += " AND mtime>=?"
            args.append(time.time() - giorni * 86400)
        if anno:   # anno nel percorso (cartelle «2023») oppure data del file
            a0 = time.mktime((anno, 1, 1, 0, 0, 0, 0, 0, -1))
            a1 = time.mktime((anno + 1, 1, 1, 0, 0, 0, 0, 0, -1))
            sql += " AND ((mtime>=? AND mtime<?) OR chiave LIKE ?)"
            args += [a0, a1, f"%{anno}%"]
        sql += " ORDER BY mtime DESC LIMIT 600"
        con = self._db()
        try:
            righe = con.execute(sql, args).fetchall()
        finally:
            con.close()

        def punti(r):
            n = norm(r[1])
            return sum(w in n for w in parole_q)   # parole trovate proprio nel nome del file
        righe.sort(key=lambda r: (-punti(r), -r[3]))
        return [{"percorso": p, "nome": n, "tipo": t, "data": time.strftime("%d/%m/%Y", time.localtime(m)), "kb": s // 1024,
                 "relativo": self.relativo(p), "punti": punti((p, n, t, m, s))} for p, n, t, m, s in righe[:k]]

    def cartelle(self, testo: str, k: int = 8) -> list[dict]:
        """Cartelle del NAS i cui nomi contengono tutte le parole. Prima quelle con il nome più vicino, poi le più corte."""
        parole_q = parole(testo)
        if not parole_q:
            return []
        sql, args = "SELECT percorso, nome FROM d WHERE 1=1", []
        for w in parole_q:
            sql += " AND chiave LIKE ?"
            args.append(f"%{w}%")
        con = self._db()
        try:
            righe = con.execute(sql + " LIMIT 400", args).fetchall()
        finally:
            con.close()
        righe.sort(key=lambda r: (-sum(w in norm(r[1]) for w in parole_q), len(r[0])))
        return [{"percorso": p, "nome": n, "relativo": self.relativo(p) or "(radice)"} for p, n in righe[:k]]

    def aggiungi(self, percorso: str):
        """Mette subito nell'indice un file appena salvato (senza aspettare la scansione periodica)."""
        try:
            st = os.stat(percorso)
            ext = os.path.splitext(percorso)[1].lower()
            tipo = next((t for t, es in TIPI.items() if ext in es), None)
            if tipo:
                con = self._db()
                with con:
                    con.execute("INSERT OR REPLACE INTO f VALUES(?,?,?,?,?,?)", (percorso, os.path.basename(percorso), tipo, st.st_mtime, st.st_size, norm(percorso)))
                con.close()
        except OSError:
            pass

    def a_host(self, percorso: str) -> str:
        """Percorso nel container -> percorso sull'host Unraid."""
        for r in self.radici:
            if percorso == r or percorso.startswith(r.rstrip("/") + "/"):
                return self.radice_host.rstrip("/") + percorso[len(r):]
        raise ValueError("percorso fuori dal NAS")

    def da_host(self, percorso: str) -> str:
        return self.radici[0].rstrip("/") + percorso[len(self.radice_host.rstrip("/")):]

    def relativo(self, p: str) -> str:
        for r in self.radici:
            if p.startswith(r):
                return p[len(r):].lstrip("/\\")
        return p

    def ammesso(self, percorso: str) -> Path | None:
        """Il file, solo se sta davvero dentro le cartelle del NAS consentite (niente «..» né collegamenti che escono)."""
        try:
            p = Path(percorso)
            if not p.is_absolute():
                for r in self.radici:
                    if (Path(r) / percorso).is_file():
                        p = Path(r) / percorso
                        break
            real = p.resolve()
            if not real.is_file():
                return None
            for r in self.radici:
                if real == Path(r).resolve() or Path(r).resolve() in real.parents:
                    return real
        except OSError:
            return None
        return None
