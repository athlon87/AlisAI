"""Azioni del file manager sul NAS: python -m pytest tests/test_file_azioni.py"""
import asyncio
import os

import pytest
from fastapi import HTTPException

from alisai import file_azioni as fa
from alisai.nas import NasIndex


@pytest.fixture
def base(tmp_path):
    b = tmp_path / "nas"
    (b / "a" / "b").mkdir(parents=True)
    (b / "a" / "uno.txt").write_text("1")
    (b / "a" / "b" / "due.txt").write_text("22")
    (b / "uno.txt").write_text("altro")
    (tmp_path / "fuori.txt").write_text("no")
    return b


def test_crea_e_rinomina_senza_sovrascrivere(base):
    assert fa.nuova(base, "", "a")["id"] == "a (2)"
    assert fa.rinomina(base, "a/uno.txt", "tre.txt")["id"] == "a/tre.txt"
    with pytest.raises(HTTPException) as e:
        fa.rinomina(base, "a (2)", "a")
    assert e.value.status_code == 409
    for n in ("", "..", ".nascosto", "a/b", 'x"y', " . "):
        with pytest.raises(HTTPException):
            fa.nuova(base, "", n)


def test_copia_e_sposta(base):
    assert fa.trasferisci(base, ["uno.txt"], "a", True)["ids"] == ["a/uno (2).txt"]
    assert (base / "uno.txt").read_text() == "altro" and (base / "a" / "uno.txt").read_text() == "1"
    assert fa.trasferisci(base, ["a/b"], "", False)["ids"] == ["b"] and (base / "b" / "due.txt").read_text() == "22"
    assert fa.trasferisci(base, ["b"], "", False)["ids"] == []   # è già lì
    for dove in ("a", "a/x"):
        (base / "a" / "x").mkdir(exist_ok=True)
        with pytest.raises(HTTPException):
            fa.trasferisci(base, ["a"], dove, True)


def test_mai_fuori_dal_nas(base):
    for id in ("../fuori.txt", "a/../../fuori.txt", "", ".Cestino AlisAI", "nonesiste"):
        with pytest.raises(HTTPException):
            fa.cestina(base, [id])
        with pytest.raises(HTTPException):
            fa.rinomina(base, id, "x")
    try:
        os.symlink(base.parent, base / "porta", target_is_directory=True)
    except OSError:
        return   # Windows senza permesso per i collegamenti
    with pytest.raises(HTTPException):
        fa.trasferisci(base, ["porta/fuori.txt"], "", True)


def test_cestino_e_ritorno(base):
    r = fa.cestina(base, ["a/uno.txt", "uno.txt"])
    assert len(r["chiavi"]) == 2 and not (base / "uno.txt").exists()
    assert {x["nome"] for x in fa.cestino(base)} == {"uno.txt"} and {x["da"] for x in fa.cestino(base)} == {"a", ""}
    (base / "uno.txt").write_text("nuovo")
    assert sorted(fa.ripristina(base, r["chiavi"])["ids"]) == ["a/uno.txt", "uno (2).txt"]
    assert (base / "uno.txt").read_text() == "nuovo" and fa.cestino(base) == []
    k = fa.cestina(base, ["a/b"])["chiavi"]
    import shutil
    shutil.rmtree(base / "a")
    assert fa.ripristina(base, k)["ids"] == ["b"]   # la cartella d'origine non c'è più
    fa.cestina(base, ["b"])
    assert fa.svuota(base)["ok"] and fa.cestino(base) == [] and (base / "uno.txt").exists()


def test_carica_a_pezzi(base):
    async def pezzi(*b):
        for x in b:
            yield x
    assert asyncio.run(fa.carica(base, "a", "uno.txt", pezzi(b"ab", b"cd"), 4))["id"] == "a/uno (2).txt"
    with pytest.raises(HTTPException):
        asyncio.run(fa.carica(base, "a", "rotto.bin", pezzi(b"ab"), 10))
    assert sorted(os.listdir(base / "a")) == ["b", "uno (2).txt", "uno.txt"]


def test_viste_dall_indice(base, tmp_path):
    (base / "a" / "Contratto casa.pdf").write_bytes(b"x" * 90_000)
    (base / "a" / "lungo.mp4").write_bytes(b"x" * 900_000)
    nas = NasIndex(tmp_path / "i.db", [str(base)])
    nas.aggiorna()
    assert [x["nome"] for x in fa.vista(nas, "cerca", "contratto")] == ["Contratto casa.pdf"]
    assert fa.vista(nas, "cerca", "") == [] and fa.vista(nas, "grandi")[0]["nome"] == "lungo.mp4"
    x = fa.vista(nas, "documento")
    assert any(v["id"] == "a/Contratto casa.pdf" and v["dove"] == "a" for v in x)
    with pytest.raises(HTTPException):
        fa.vista(nas, "tutto")
    i = fa.info(nas, base, "a")
    assert i["file"] == 4 and i["size"] == 990_003 and i["libero"] > 0


def test_rotte(base, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    nas = NasIndex(tmp_path / "i.db", [str(base)])
    app = FastAPI()
    fa.registra(app, lambda t: t == "si", lambda t, a: a == "io", lambda: nas)
    c = TestClient(app)
    for m, u in (("post", "/api/media/azione?token=si"), ("post", "/api/media/carica?token=si&nome=x.txt"), ("get", "/api/media/cestino?token=si"), ("get", "/api/media/info?token=no"), ("get", "/api/media/vista")):
        assert getattr(c, m)(u, **({"json": {"azione": "svuota"}} if m == "post" else {})).status_code == 401
    io = "?token=si&admin=io"
    assert c.post("/api/media/azione" + io, json={"azione": "nuova", "dove": "a", "nome": "n"}).json()["id"] == "a/n"
    assert c.post("/api/media/carica" + io + "&dove=a/n&nome=f.txt", content=b"ciao").json()["id"] == "a/n/f.txt" and (base / "a/n/f.txt").read_bytes() == b"ciao"
    k = c.post("/api/media/azione" + io, json={"azione": "cestina", "ids": ["a/n/f.txt"]}).json()["chiavi"]
    assert len(c.get("/api/media/cestino" + io).json()["voci"]) == 1 and not (base / "a/n/f.txt").exists()
    assert c.post("/api/media/azione" + io, json={"azione": "ripristina", "chiavi": k}).json()["ids"] == ["a/n/f.txt"]
    assert c.post("/api/media/azione" + io, json={"azione": "boh"}).status_code == 400
    assert c.get("/api/media/vista?token=si&v=cerca&q=due").status_code == 200 and c.get("/api/media/info?token=si").status_code == 200
