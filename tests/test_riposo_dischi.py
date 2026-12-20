"""Quando rifare gli elenchi senza svegliare i dischi: python -m pytest tests/test_riposo_dischi.py"""
import os
import threading
import time

import pytest

from alisai import riposo_dischi as r

INI = """["parity"]
type="Parity"
device="sdf"
rotational="1"
spundown="1"
["disk1"]
type="Data"
device="sdb"
rotational="1"
spundown="{}"
["disk2"]
type="Data"
device=""
spundown="1"
"""


@pytest.fixture
def segno(tmp_path):
    f = tmp_path / "x.fatto"

    def eta(ore):
        f.touch()
        os.utime(f, (time.time() - ore * 3600,) * 2)
        return f
    return eta


def test_svegli(monkeypatch):
    monkeypatch.setattr(r.nas_stato, "disponibile", lambda: True)
    monkeypatch.setattr(r, "host", lambda *a, **k: INI.format(0))
    assert r.svegli()   # la parità ferma e i posti vuoti non contano
    monkeypatch.setattr(r, "host", lambda *a, **k: INI.format(1))
    assert not r.svegli()

    def rotto(*a, **k):
        raise RuntimeError
    monkeypatch.setattr(r, "host", rotto)
    assert r.svegli()
    monkeypatch.setattr(r.nas_stato, "disponibile", lambda: False)
    assert r.svegli()


def test_manca(monkeypatch, segno, tmp_path):
    monkeypatch.setattr(r, "svegli", lambda: False)
    assert r.manca(tmp_path / "mai", 6) == 0
    assert 3.9 * 3600 < r.manca(segno(2), 6) <= 4 * 3600   # riavvio: non si ricomincia
    assert r.manca(segno(7), 6) == r.GUARDA_S   # scaduto ma i dischi dormono
    assert r.manca(segno(25), 6) == 0   # oltre il massimo si fa comunque
    assert r.manca(segno(30), 48) > 0   # chi ha scelto 48 ore le ha
    assert r.manca(segno(-5), 6) == 0
    monkeypatch.setattr(r, "svegli", lambda: True)
    assert r.manca(segno(7), 6) == 0


def test_ciclo(segno, tmp_path):
    stop, volte, f = threading.Event(), [], tmp_path / "y.fatto"

    def fai(s):
        volte.append(1)
        threading.Timer(0.3, s.set).start()
    r.ciclo(fai, stop, f, lambda: 6, "prova", 0)
    assert volte == [1] and f.exists()


def test_ciclo_interrotto_o_rotto_non_conta(tmp_path, monkeypatch):
    f = tmp_path / "z.fatto"
    r.ciclo(lambda s: s.set(), threading.Event(), f, 6, "prova", 0)
    assert not f.exists()
    stop = threading.Event()

    def rotto(s):
        threading.Timer(0.2, s.set).start()
        raise OSError("disco")
    r.ciclo(rotto, stop, f, 6, "prova", 0)
    assert not f.exists()
