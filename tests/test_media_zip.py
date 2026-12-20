"""Scaricare più file insieme dal file manager: python -m pytest tests/test_media_zip.py"""
import asyncio
import io
import zipfile

import pytest
from fastapi import HTTPException

from alisai import media
from alisai.nas import NasIndex


@pytest.fixture
def nas(tmp_path):
    r = tmp_path / "nas"
    (r / "foto" / "mare").mkdir(parents=True)
    (r / "altro").mkdir()
    (r / "foto" / "a.jpg").write_bytes(b"A" * 700_000)
    (r / "foto" / "mare" / "b.jpg").write_bytes(b"B" * 10)
    (r / "foto" / ".nascosto").write_text("no")
    (r / "altro" / "a.jpg").write_bytes(b"C")
    (r / "vuoto.txt").write_bytes(b"")
    (tmp_path / "segreto.txt").write_text("fuori")
    return NasIndex(tmp_path / "i.db", [str(r)])


def scarica(chiave):
    async def tutto():
        _, s, righe = media._zip[chiave]
        return b"".join([b async for b in media.flusso_zip(s, righe)])
    return zipfile.ZipFile(io.BytesIO(asyncio.run(tutto())))


def test_file_e_cartelle_in_uno_zip(nas):
    d = media.prepara_zip(nas, "nas", [{"id": "foto", "tipo": "cartella"}, {"id": "altro/a.jpg", "tipo": "foto"}, {"id": "vuoto.txt", "tipo": "documento"}, {"id": "foto/a.jpg", "tipo": "foto"}])
    z = scarica(d["chiave"])
    assert z.testzip() is None and d["file"] == 5
    assert sorted(z.namelist()) == ["a (2).jpg", "a.jpg", "foto/a.jpg", "foto/mare/b.jpg", "vuoto.txt"]
    assert z.read("foto/a.jpg") == b"A" * 700_000 and z.read("a.jpg") == b"C" and z.read("vuoto.txt") == b""


def test_mai_fuori_dalle_cartelle_consentite(nas, tmp_path):
    for id in ("../segreto.txt", str(tmp_path / "segreto.txt")):
        with pytest.raises(HTTPException):
            media.prepara_zip(nas, "nas", [{"id": id, "tipo": "documento"}])
    for id in ("..", "/", "foto/../.."):
        with pytest.raises(HTTPException):
            media.prepara_zip(nas, "nas", [{"id": id, "tipo": "cartella"}])


def test_file_sparito_non_rovina_lo_zip(nas, tmp_path):
    d = media.prepara_zip(nas, "nas", [{"id": "foto/a.jpg"}, {"id": "altro/a.jpg"}])
    (tmp_path / "nas" / "foto" / "a.jpg").unlink()
    z = scarica(d["chiave"])
    assert z.testzip() is None and "a.jpg" in z.read("File non scaricati.txt").decode()


def test_nomi_sicuri():
    assert media._nome_zip("../../etc/pas:swd") == "etc/pas_swd" and media._nome_zip("C:\\x\\y.txt") == "C_/x/y.txt" and media._nome_zip("..") == "file"
