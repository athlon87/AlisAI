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


def _core(utente: str):
    from types import SimpleNamespace as NS

    from alisai.core import Core
    from alisai.discord_admin import Gestione
    chiesto = []
    admin = NS(autorizzati=lambda: {1: "Prova"}, prova=lambda *a: chiesto.append(a) or "Sono entrata.")
    admin.da_client = lambda c: Gestione.da_client(admin, c)
    c = Core.__new__(Core)
    c.tl, c.discord = NS(client=NS(user=utente, kind="web")), NS(_client=object(), admin=admin)
    return c, chiesto


def test_dal_telefono_del_proprietario_entra_su_discord():
    c, chiesto = _core("Prova")
    assert c._discord_fast_path("Entra su discord") == "Sono entrata." and chiesto == [("raggiungi me", 1, "Prova")]


def test_con_un_altro_nome_non_entra_e_spiega_come_rimediare():
    c, chiesto = _core("Soprannome")
    r = c._discord_fast_path("Entra su discord")
    assert "«Soprannome»" in r and "È il mio telefono" in r and not chiesto


def test_il_soprannome_dichiarato_e_la_stessa_persona():
    from types import SimpleNamespace as NS
    cfg = NS(get_path=lambda k, d=None: "Tommy=Tommaso; Tom=Tommaso" if k == "rebrain.alias" else d)
    assert [collega.nome_vero(cfg, x) for x in ("tommy", " Tom ", "Tommaso", "Anna", "", None)] == ["Tommaso", "Tommaso", "Tommaso", "Anna", "", ""]
