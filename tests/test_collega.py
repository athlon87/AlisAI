"""Prove del collegamento del telefono: python -m pytest tests/test_collega.py"""
import pytest

from alisai import collega


@pytest.fixture(autouse=True)
def pulito(tmp_path, monkeypatch):
    monkeypatch.setattr(collega, "FILE", tmp_path / "indirizzo.txt")
    collega._ATTESA.clear()
    yield
    collega._ATTESA.clear()


def test_vale_una_volta_sola():
    c = collega.crea("Prova", True)
    assert collega.usa(c[:4].lower() + "-" + c[4:]) == {"utente": "Prova", "proprietario": True}
    assert collega.usa(c) is None


def test_proprietario_solo_se_chiesto():
    assert collega.usa(collega.crea("Prova", False))["proprietario"] is False
    assert collega.usa(collega.crea("Prova", "si"))["proprietario"] is False


def test_scade(monkeypatch):
    c, ora = collega.crea("Prova", True), collega.time.time()
    monkeypatch.setattr(collega.time, "time", lambda: ora + collega.DURATA + 1)
    assert collega.usa(c) is None


def test_troppi_errori_lo_annullano():
    c = collega.crea("Prova", True)
    for x in ["AAAA", "", None, ["a"], "è"] * 2:
        assert collega.usa(x) is None
    assert collega.usa(c) is None


def test_il_nuovo_annulla_il_vecchio():
    a, b = collega.crea("A", True), collega.crea("B", True)
    assert collega.usa(a) is None and collega.usa(b)["utente"] == "B"


@pytest.mark.parametrize("u,n", [
    ("server.rete.ts.net:8443", "https://server.rete.ts.net:8443"), ("https://server.rete.ts.net/app#x", "https://server.rete.ts.net"),
    ("http://server.rete.ts.net", ""), ("https://evil.com/a.b.ts.net", ""), ("https://a@b.c.ts.net", ""), ("192.0.2.1:8765", ""), (None, "")])
def test_indirizzo(u, n):
    assert collega.pulito(u) == n


def test_ricorda_solo_indirizzi_buoni():
    collega.ricorda("server.rete.ts.net:8443")
    collega.ricorda("192.0.2.1:8765")
    assert collega.indirizzo() == "https://server.rete.ts.net:8443"
