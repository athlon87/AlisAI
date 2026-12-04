"""Prove della vista «dati» del grafo senza NAS né database reali: python -m unittest tests.test_grafo_dati (dalla radice del progetto).

Tutto è finto: i database sono file temporanei creati qui, nessun file di dati/ viene letto o scritto.
"""
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from alisai import grafo
from alisai.tools import REGISTRY

MT = time.mktime((2026, 10, 15, 12, 0, 0, 0, 0, -1))
SEGRETI = ["MammaRossi", "Vacanze2019", "IMG_0001", "contratto_affitto", "Segreto"]


class _Cfg(dict):
    def get_path(self, chiave, default=None):
        d = self
        for k in chiave.split("."):
            if not isinstance(d, dict) or k not in d:
                return default
            d = d[k]
        return d


class _Nas:
    def __init__(self, db, radici):
        self.db_path, self.radici = db, radici

    def _db(self):
        return sqlite3.connect(str(self.db_path))

    def relativo(self, p):
        for r in self.radici:
            if p.startswith(r):
                return p[len(r):].lstrip("/\\")
        return p


class _Arch:
    def __init__(self, db):
        self.db_path = db


class _Core:
    def __init__(self, cfg):
        self.cfg = cfg


def _nas_db(tmp):
    db = Path(tempfile.mkdtemp(dir=tmp)) / "nas.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE f (percorso TEXT PRIMARY KEY, nome TEXT, tipo TEXT, mtime REAL, size INTEGER, chiave TEXT)")
    righe = [(f"/nas/MammaRossi/Vacanze2019/IMG_{i:04d}.jpg", f"IMG_{i:04d}.jpg", "foto", MT, 1, "") for i in range(12)]
    righe += [(f"/nas/Lavoro/Segreto/contratto_affitto{i}.pdf", "contratto_affitto.pdf", "documento", MT, 1, "") for i in range(3)]
    righe += [(f"/nas/Film/f{i}.mkv", f"f{i}.mkv", "video", MT, 1, "") for i in range(5)]
    con.executemany("INSERT INTO f VALUES (?,?,?,?,?,?)", righe)
    con.commit()
    con.close()
    return db


def _arch_db(tmp):
    db = Path(tempfile.mkdtemp(dir=tmp)) / "archivio.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE file (id INTEGER PRIMARY KEY, percorso TEXT UNIQUE, mtime REAL, size INTEGER, pagine INTEGER, indicizzato REAL, errore TEXT)")
    righe = [(f"/docs/MammaRossi/relazione{i}.pdf", MT) for i in range(4)] + [("/altrove/caricato.docx", MT), ("/docs/nota.xyz", MT)]
    con.executemany("INSERT INTO file (percorso, mtime) VALUES (?,?)", righe)
    con.commit()
    con.close()
    return db


class TestGrafoDati(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        grafo.invalida()
        self.addCleanup(grafo.invalida)

    def _vista(self, cfg, nas=None, arch=None, utente="", nomi=False):
        ctx = {k: v for k, v in (("nas", nas), ("archivio", arch)) if v is not None}
        with mock.patch.dict(REGISTRY.context, ctx, clear=False):
            for k in ("nas", "archivio"):
                if k not in ctx:
                    REGISTRY.context.pop(k, None)
            return grafo.costruisci(_Core(_Cfg(cfg)), True, "dati", utente, nomi)

    def _completo(self, **kw):
        cfg = {"nome_utente": "Boss", "archivio": {"cartelle": ["/docs"]}}
        return self._vista(cfg, _Nas(_nas_db(self.tmp.name), ["/nas"]), _Arch(_arch_db(self.tmp.name)), **kw)

    def test_conteggi_veri_ed_etichette_anonime(self):
        etichette = [n["n"] for n in self._completo()["nodi"]]
        self.assertIn("NAS · Foto · 12", etichette)
        self.assertIn("NAS · Video · 5", etichette)
        self.assertIn("NAS · Documenti · 3", etichette)
        self.assertIn("Foto 2026-10 · 12", etichette)
        self.assertIn("Documenti · 5", etichette)   # archivio: 4 nella cartella configurata + 1 caricato
        self.assertIn("Altro · 1", etichette)
        self.assertIn("Caricati · 1", etichette)

    def test_nessun_nome_in_etichette_ispettore_e_testi(self):
        d = self._completo()
        tutto = repr(d["nodi"])
        for s in SEGRETI + ["/nas", "/docs"]:
            self.assertNotIn(s, tutto)
        with mock.patch.dict(REGISTRY.context, {"nas": _Nas(_nas_db(self.tmp.name), ["/nas"])}):
            for n in d["nodi"]:
                det = grafo.dettaglio(_Core(_Cfg({"nome_utente": "Boss"})), n["id"], "dati", "")
                for s in SEGRETI:
                    self.assertNotIn(s, repr(det))
                self.assertNotIn("p", det)

    def test_memoria_personale_assente(self):
        tipi = {n["t"] for n in self._completo()["nodi"]}
        vietati = {"ricordo", "carattere", "nota", "promemoria", "cronologia", "persona", "competenza", "wiki", "consultazione", "strumento"}
        self.assertFalse(tipi & vietati, tipi & vietati)

    def test_fonte_non_configurata_assente(self):
        d = self._vista({"nome_utente": "Boss"}, nas=None, arch=None)
        self.assertEqual([n["id"] for n in d["nodi"]], ["r:dati"])
        d = self._vista({"nome_utente": "Boss", "archivio": {"cartelle": []}}, nas=_Nas(_nas_db(self.tmp.name), ["/nas"]), arch=_Arch(_arch_db(self.tmp.name)))
        ids = [n["id"] for n in d["nodi"]]
        self.assertTrue(any(i.startswith("nas:") for i in ids) or "m:nas" in ids)
        self.assertNotIn("m:arch", ids)

    def test_non_proprietario_non_vede_dati(self):
        d = self._completo(utente="Ospite")
        self.assertEqual([n["id"] for n in d["nodi"]], ["r:dati"])

    def test_riservati_contati_mai_nominati(self):
        etichette = [n["n"] for n in self._completo()["nodi"]]
        self.assertIn("Riservati · 3", etichette)

    def test_nomi_cartelle_solo_proprietario_con_interruttore(self):
        con_nomi = [n["n"] for n in self._completo(nomi=True)["nodi"]]
        self.assertIn("MammaRossi · 12", con_nomi)
        self.assertFalse([e for e in con_nomi if "contratto" in e.lower() or "IMG_" in e])
        anonimo = repr(self._completo(utente="Ospite", nomi=True)["nodi"])
        self.assertNotIn("MammaRossi", anonimo)

    def test_altre_viste_intatte(self):
        self.assertIn("dati", grafo.VISTE)
        for v in ("cervello", "second", "ricordi", "memoria"):
            self.assertIn(v, grafo.VISTE)


if __name__ == "__main__":
    unittest.main()
