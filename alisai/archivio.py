"""Secondo cervello: indicizza i documenti delle cartelle di casa e li ritrova per significato.

- Testo estratto da PDF, Word, ODT, ePub, fogli di calcolo, testi e Markdown.
- Indice ibrido in SQLite (dati/archivio.db): ricerca per parole (FTS5) + per significato (embedding
  multilingue calcolati in locale sul server con fastembed/ONNX, senza GPU e senza internet).
- Aggiornamento incrementale in background: rilegge solo i file nuovi o modificati.
"""
from __future__ import annotations

import fnmatch
import html
import logging
import os
import re
import sqlite3
import threading
import time
import zipfile
from pathlib import Path

import numpy as np

log = logging.getLogger("archivio")
logging.getLogger("pypdf").setLevel(logging.ERROR)  # i PDF "sporchi" generano migliaia di avvisi innocui

ESTENSIONI = {".pdf", ".docx", ".doc", ".odt", ".txt", ".md", ".rtf", ".epub", ".xlsx", ".csv", ".html", ".htm",
              ".eml", ".pptx"}
# cartelle sempre escluse (media, giochi, programmi, backup tecnici): confronto senza maiuscole
ESCLUSE_DEFAULT = ["*karaoke*", "*musica*", "*twitch clip*", "*videoediting*", "*jellyfin*", "*registrazioni obs*",
                   "*giochi*", "*torrent*", "*backup obs*", "*image masks*", "*rodecaster*", "*steamapps*",
                   "node_modules", ".git", "appdata", "$recycle.bin", "windows", "program files*", "*cache*",
                   "*the sims*", "*electronic arts*", "*streamer.bot*", "*goxlr*", "*streamdeck*", "*emote*"]
CHUNK, OVERLAP = 900, 150
MAX_FILE_MB = 60


# ------------------------------------------------------------------ estrazione testo
def _strip_xml(s: str) -> str:
    s = re.sub(r"<(w:p|text:p|p|br|div|h\d|li|tr)[ >/][^>]*>|</(w:p|text:p|p|div|h\d|li|tr)>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def estrai(path: Path) -> list[tuple[int, str]]:
    """Restituisce [(pagina, testo)] (pagina 0 se il formato non ha pagine)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        r = PdfReader(str(path))
        if r.is_encrypted:
            try:
                r.decrypt("")
            except Exception:  # noqa: BLE001
                return []
        return [(i + 1, p.extract_text() or "") for i, p in enumerate(r.pages[:2000])]
    if ext in (".docx", ".pptx", ".odt", ".epub"):
        out = []
        with zipfile.ZipFile(path) as z:
            names = {".docx": ["word/document.xml"], ".odt": ["content.xml"]}.get(ext) or sorted(
                n for n in z.namelist()
                if (ext == ".pptx" and re.match(r"ppt/slides/slide\d+\.xml", n))
                or (ext == ".epub" and n.lower().endswith((".xhtml", ".html", ".htm"))))
            for i, n in enumerate(names):
                if n in z.namelist():
                    out.append((i + 1 if len(names) > 1 else 0, _strip_xml(z.read(n).decode("utf-8", "ignore"))))
        return out
    if ext == ".doc":
        import subprocess
        r = subprocess.run(["catdoc", "-d", "utf-8", str(path)], capture_output=True, timeout=60)
        return [(0, r.stdout.decode("utf-8", "ignore"))]
    if ext == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(str(path), read_only=True, data_only=True)
        out = []
        for i, ws in enumerate(wb.worksheets):
            rows = [" | ".join(str(c) for c in row if c is not None) for row in ws.iter_rows(values_only=True)]
            out.append((i + 1, f"Foglio {ws.title}\n" + "\n".join(r for r in rows[:5000] if r)))
        return out
    raw = path.read_bytes()[:20_000_000]
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if ext in (".html", ".htm"):
        text = _strip_xml(re.sub(r"(?is)<(script|style).*?</\1>", " ", text))
    elif ext == ".rtf":
        text = re.sub(r"\\[a-z]+-?\d* ?|[{}]", " ", text)
    elif ext == ".eml":
        import email
        from email import policy
        msg = email.message_from_bytes(raw, policy=policy.default)
        body = msg.get_body(preferencelist=("plain", "html"))
        content = body.get_content() if body else ""
        text = f"Da: {msg['from']}\nA: {msg['to']}\nData: {msg['date']}\nOggetto: {msg['subject']}\n\n{_strip_xml(content)}"
    return [(0, text)]


def _sembra_testo(text: str) -> bool:
    """Scarta log, dump e file di configurazione: vogliamo testo scritto da persone."""
    t = text[:20000]
    if len(t.strip()) < 80:
        return False
    letters = sum(c.isalpha() for c in t)
    words = re.findall(r"[a-zA-Zàèéìòù]{3,}", t)
    return letters / max(len(t), 1) > 0.55 and len(words) > 25


def spezza(text: str) -> list[str]:
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    out, i = [], 0
    while i < len(text):
        end = min(len(text), i + CHUNK)
        if end < len(text):  # taglia a fine frase/paragrafo se possibile
            cut = max(text.rfind("\n", i + CHUNK // 2, end), text.rfind(". ", i + CHUNK // 2, end))
            end = cut + 1 if cut > 0 else end
        out.append(text[i:end].strip())
        if end >= len(text):
            break
        i = max(end - OVERLAP, i + 1)
    return [c for c in out if len(c) > 40]


# ------------------------------------------------------------------ indice
class Archivio:
    def __init__(self, db_path: Path, cartelle: list[str], escluse: list[str] | None = None,
                 modello: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"):
        self.db_path, self.cartelle = db_path, cartelle
        self.escluse = [e.lower() for e in (escluse or [])] + ESCLUSE_DEFAULT
        self.modello = modello
        self._emb = None
        self._emb_err = None
        self._lock = threading.Lock()
        self._mat = None  # cache matrice embedding in RAM
        self.stato = {"fase": "fermo", "fatti": 0, "da_fare": 0, "ultimo": ""}
        db = self._db()
        db.executescript("""
            CREATE TABLE IF NOT EXISTS file (id INTEGER PRIMARY KEY, percorso TEXT UNIQUE, mtime REAL, size INTEGER,
                                             pagine INTEGER, indicizzato REAL, errore TEXT);
            CREATE TABLE IF NOT EXISTS pezzi (id INTEGER PRIMARY KEY, file_id INTEGER, pagina INTEGER, testo TEXT,
                                              vec BLOB);
            CREATE INDEX IF NOT EXISTS pezzi_file ON pezzi(file_id);
            CREATE TABLE IF NOT EXISTS consultazioni (id INTEGER PRIMARY KEY, quando REAL, domanda TEXT, file_ids TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS pezzi_fts USING fts5(testo, percorso, content='',
                                                                     tokenize='unicode61 remove_diacritics 2');
        """)
        db.commit()

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    # --- embedding ----------------------------------------------------------
    def _embedder(self):
        if self._emb is None and self._emb_err is None:
            try:
                from fastembed import TextEmbedding
                cache = os.environ.get("HF_HOME", str(self.db_path.parent / "hf"))
                self._emb = TextEmbedding(self.modello, cache_dir=cache,
                                          threads=max(1, (os.cpu_count() or 2) // 2))
                log.info("embedding pronti: %s", self.modello)
            except Exception as e:  # noqa: BLE001
                self._emb_err = str(e)
                log.warning("embedding non disponibili (%s): solo ricerca per parole", e)
        return self._emb

    def _embed(self, texts: list[str]) -> np.ndarray | None:
        emb = self._embedder()
        if emb is None:
            return None
        v = np.array(list(emb.embed(texts, batch_size=32)), dtype=np.float32)
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)

    # --- scansione ----------------------------------------------------------
    def _escluso(self, p: Path) -> bool:
        return any(fnmatch.fnmatch(part.lower(), pat) for part in p.parts for pat in self.escluse)

    def elenca_file(self):
        for root in self.cartelle:
            for dirpath, dirnames, filenames in os.walk(root):
                d = Path(dirpath)
                dirnames[:] = [n for n in dirnames if not self._escluso(Path(n)) and not n.startswith(".")]
                for f in filenames:
                    p = d / f
                    if p.suffix.lower() in ESTENSIONI and not f.startswith(("~$", ".")):
                        try:
                            st = p.stat()
                        except OSError:
                            continue
                        if 0 < st.st_size <= MAX_FILE_MB * 1024 * 1024:
                            yield p, st

    def aggiorna(self, stop: threading.Event | None = None):
        """Indicizza file nuovi/modificati e toglie quelli spariti."""
        try:
            os.nice(10)  # non rubare CPU a Immich, Home Assistant & co.
        except (OSError, AttributeError):
            pass
        db = self._db()
        noti = {r[0]: (r[1], r[2], r[3]) for r in db.execute("SELECT percorso, mtime, size, id FROM file")}
        self.stato.update(fase="scansione", fatti=0, da_fare=0)
        visti, coda = set(), []
        for p, st in self.elenca_file():
            k = str(p)
            visti.add(k)
            old = noti.get(k)
            if not old or abs(old[0] - st.st_mtime) > 1 or old[1] != st.st_size:
                coda.append((p, st))
        spariti = [noti[k][2] for k in noti if k not in visti and not k.startswith("alisai:")]
        for fid in spariti:
            self._rimuovi(db, fid)
        db.commit()
        # prima i documenti "veri" (pdf/word), poi il resto; i più recenti prima
        coda.sort(key=lambda x: (x[0].suffix.lower() not in (".pdf", ".docx", ".doc", ".odt"), -x[1].st_mtime))
        self.stato.update(fase="indicizzazione", da_fare=len(coda))
        log.info("archivio: %d file da indicizzare, %d rimossi", len(coda), len(spariti))
        for p, st in coda:
            if stop is not None and stop.is_set():
                break
            self.stato["ultimo"] = p.name
            try:
                self._indicizza(db, str(p), estrai(p), st.st_mtime, st.st_size)
            except Exception as e:  # noqa: BLE001
                db.execute("INSERT INTO file(percorso, mtime, size, pagine, indicizzato, errore) VALUES (?,?,?,?,?,?) "
                           "ON CONFLICT(percorso) DO UPDATE SET mtime=excluded.mtime, size=excluded.size, "
                           "errore=excluded.errore", (str(p), st.st_mtime, st.st_size, 0, time.time(), str(e)[:200]))
                db.commit()
            self.stato["fatti"] += 1
        self.stato.update(fase="pronto", ultimo="")
        self._mat = None

    def _rimuovi(self, db, fid):
        for pid, testo, perc in db.execute("SELECT p.id, p.testo, f.percorso FROM pezzi p JOIN file f ON f.id=p.file_id "
                                           "WHERE p.file_id=?", (fid,)).fetchall():
            db.execute("INSERT INTO pezzi_fts(pezzi_fts, rowid, testo, percorso) VALUES('delete', ?, ?, ?)",
                       (pid, testo, perc))
        db.execute("DELETE FROM pezzi WHERE file_id=?", (fid,))
        db.execute("DELETE FROM file WHERE id=?", (fid,))

    def _indicizza(self, db, percorso: str, pagine: list[tuple[int, str]], mtime: float, size: int):
        row = db.execute("SELECT id FROM file WHERE percorso=?", (percorso,)).fetchone()
        if row:
            self._rimuovi(db, row[0])
        testo_tot = "\n".join(t for _, t in pagine)
        utile = _sembra_testo(testo_tot) or not percorso.lower().endswith((".txt", ".csv", ".html", ".htm"))
        pezzi = [(pg, c) for pg, t in pagine for c in spezza(t)] if utile and testo_tot.strip() else []
        cur = db.execute("INSERT INTO file(percorso, mtime, size, pagine, indicizzato, errore) VALUES (?,?,?,?,?,?)",
                         (percorso, mtime, size, len(pagine), time.time(), None if pezzi else "nessun testo utile"))
        fid = cur.lastrowid
        if pezzi:
            nome = Path(percorso).stem.replace("_", " ")
            vecs = self._embed([f"{nome}: {c}" for _, c in pezzi])
            for i, (pg, c) in enumerate(pezzi):
                blob = vecs[i].astype(np.float16).tobytes() if vecs is not None else None
                pid = db.execute("INSERT INTO pezzi(file_id, pagina, testo, vec) VALUES (?,?,?,?)",
                                 (fid, pg, c, blob)).lastrowid
                db.execute("INSERT INTO pezzi_fts(rowid, testo, percorso) VALUES (?,?,?)", (pid, c, percorso))
        db.commit()
        self._mat = None

    def aggiungi_testo(self, titolo: str, testo: str) -> str:
        """Memorizza un testo dettato a AlisAI come se fosse un documento."""
        db = self._db()
        key = "alisai:" + re.sub(r"[^\w\- ]", "", titolo)[:80]
        self._indicizza(db, key, [(0, f"{titolo}\n\n{testo}")], time.time(), len(testo))
        return key

    # --- ricerca ------------------------------------------------------------
    def _matrice(self, db):
        if self._mat is None:
            rows = db.execute("SELECT id, vec FROM pezzi WHERE vec IS NOT NULL").fetchall()
            if rows:
                ids = np.array([r[0] for r in rows])
                mat = np.frombuffer(b"".join(r[1] for r in rows), dtype=np.float16).reshape(len(rows), -1)
                self._mat = (ids, mat.astype(np.float32))
            else:
                self._mat = (np.array([]), None)
        return self._mat

    def cerca(self, domanda: str, k: int = 6, filtro: str = "") -> list[dict]:
        db = self._db()
        scores: dict[int, float] = {}
        # 1) per significato
        q = self._embed([domanda])
        if q is not None:
            with self._lock:
                ids, mat = self._matrice(db)
            if mat is not None and len(ids):
                sims = mat @ q[0]
                top = np.argsort(-sims)[:60]
                for rank, i in enumerate(top):
                    scores[int(ids[i])] = scores.get(int(ids[i]), 0) + 1 / (60 + rank)
        # 2) per parole (anche nomi di file e cartelle)
        words = [w for w in re.findall(r"\w{3,}", domanda.lower())][:12]
        if words:
            fts = " OR ".join(f'"{w}"' for w in words)
            for rank, (pid,) in enumerate(db.execute(
                    "SELECT rowid FROM pezzi_fts WHERE pezzi_fts MATCH ? ORDER BY bm25(pezzi_fts) LIMIT 60", (fts,))):
                scores[pid] = scores.get(pid, 0) + 1 / (60 + rank)
        best = sorted(scores, key=scores.get, reverse=True)
        out, per_file, fids = [], {}, []
        for pid in best:
            r = db.execute("SELECT f.percorso, p.pagina, p.testo, f.mtime, f.id FROM pezzi p JOIN file f ON f.id=p.file_id "
                           "WHERE p.id=?", (pid,)).fetchone()
            if not r or (filtro and filtro.lower() not in r[0].lower()):
                continue
            if per_file.get(r[0], 0) >= 2:  # al massimo 2 pezzi per file: più varietà
                continue
            per_file[r[0]] = per_file.get(r[0], 0) + 1
            if r[4] not in fids:
                fids.append(r[4])
            out.append({"file": r[0], "pagina": r[1], "testo": r[2], "data": time.strftime("%d/%m/%Y", time.localtime(r[3]))})
            if len(out) >= k:
                break
        try:   # diario delle consultazioni: la vista «Memoria e DB» della Sinapsi mostra cosa ha usato Alisa
            db.execute("INSERT INTO consultazioni(quando, domanda, file_ids) VALUES(?,?,?)",
                       (time.time(), domanda[:200], ",".join(map(str, fids))))
            db.execute("DELETE FROM consultazioni WHERE id NOT IN (SELECT id FROM consultazioni ORDER BY id DESC LIMIT 300)")
            db.commit()
        except sqlite3.Error:
            pass
        return out

    def conta(self) -> dict:
        db = self._db()
        return {"file": db.execute("SELECT count(*) FROM file").fetchone()[0],
                "con_testo": db.execute("SELECT count(*) FROM file WHERE errore IS NULL").fetchone()[0],
                "pezzi": db.execute("SELECT count(*) FROM pezzi").fetchone()[0],
                "embedding": self.modello if self._emb else (f"no ({self._emb_err})" if self._emb_err else "da caricare")}
