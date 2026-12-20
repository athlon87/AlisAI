"""Lavori di Hermes: frasi riconosciute, orari, scudo privacy, coda e rotte. Nessuna chiamata vera."""
import time
from datetime import datetime
from types import SimpleNamespace

import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alisai import hermes


class Cervello:
    tutto_locale = False
    _hermes = SimpleNamespace(base="http://hermes.test/v1", key="x")

    def __init__(self):
        self.reg = SimpleNamespace(confirm=lambda p: False)

    @property
    def hermes_disponibile(self):
        return not self.tutto_locale

    def _scudo(self, msgs, dest):
        return [{**m, "content": m["content"].replace("Marco", "[PERSONA_1]")} for m in msgs], {"[PERSONA_1]": "Marco"}


@pytest.fixture
def h(tmp_path, monkeypatch):
    detti = []
    cl = {n: SimpleNamespace(user=n, send=lambda m, n=n: detti.append((n, m["text"]))) for n in ("Tizio", "Caia")}
    core = SimpleNamespace(brain=Cervello(), cfg={"nome_utente": "Tizio"}, clients=cl)
    x = hermes.Lavori(core, tmp_path / "h.json")
    x.detti, x.chiamate, x.stato = detti, [], {"status": "running"}

    def api(metodo, via, **k):
        x.chiamate.append((metodo, via, k))
        return {"run_id": "run_1"} if via == "/runs" else x.stato
    monkeypatch.setattr(x, "_api", api)
    return x


@pytest.mark.parametrize("frase,atteso", [
    ("fai fare a Hermes una ricerca sui pannelli solari", ("affida", "una ricerca sui pannelli solari", None)),
    ("Alisa, fai cercare a Hermes le novità su Python", ("affida", "cercare le novità su Python", None)),
    ("ogni lunedì fai controllare a Hermes le novità su Unraid", ("affida", "controllare le novità su Unraid", {"giorni": [0], "ora": "08:00"})),
    ("fai fare a Hermes ogni giorno alle 7:30 un riassunto delle notizie", ("affida", "un riassunto delle notizie", {"giorni": list(range(7)), "ora": "07:30"})),
    ("di' a Hermes di cercare un buon NAS", ("affida", "cercare un buon NAS", None)),
    ("a che punto è Hermes?", ("stato", "", None)),
    ("Hermes ha finito?", ("stato", "", None)),
    ("chi era Hermes nella mitologia?", None), ("accendi la luce", None), ("chiedi a Hermes che ore sono", None)])
def test_frasi(frase, atteso):
    assert hermes.comando(frase) == atteso


def test_prossima():
    q = {"giorni": [0], "ora": "08:00"}
    assert hermes.prossima(q, datetime(2026, 12, 20, 10)) == datetime(2026, 12, 21, 8)      # domenica → lunedì
    assert hermes.prossima(q, datetime(2026, 12, 21, 8)) == datetime(2026, 12, 28, 8)       # proprio adesso → la prossima settimana


def test_un_lavoro_dall_inizio_alla_fine(h):
    h.affida("cerca notizie per Marco", canale="")
    h.giro()
    corpo = h.chiamate[0][2]["json"]
    assert "Marco" not in corpo["input"] and "[PERSONA_1]" in corpo["input"]   # fuori non esce il nome
    h.stato = {"status": "completed", "output": "Per [PERSONA_1]: ecco."}
    h.giro()
    x = h.quadro()["lavori"][0]
    assert x["stato"] == "finito" and x["risposta"] == "Per Marco: ecco."
    assert [n for n, _ in h.detti] == ["Tizio"]   # avvisato solo il proprietario
    assert "mappa" not in h.file.read_text(encoding="utf-8")
    assert hermes.Lavori(h.core, h.file).lavori[0]["id"] == x["id"]   # resta dopo il riavvio


def test_errori_spiegati_e_fermare(h):
    a = h.affida("primo lavoro")
    h.giro()
    h.stato = {"status": "failed", "output": "HTTP 401: API key expired."}
    h.giro()
    assert "scaduta" in h._cerca(h.lavori, a["id"])["errore"]
    b = h.affida("secondo lavoro")
    h.giro()
    h.ferma(b["id"])
    assert h.chiamate[-1][1] == "/runs/run_1/stop" and b["stato"] == "fermato"
    n = len(h.chiamate)
    h.giro()
    assert len(h.chiamate) == n


def test_hermes_spento(h, monkeypatch):
    def giu(*a, **k):
        raise requests.ConnectionError
    monkeypatch.setattr(h, "_api", giu)
    x = h.affida("una ricerca")
    h.giro()
    assert x["stato"] == "errore" and "non risponde" in x["errore"]


def test_due_alla_volta(h):
    for i in range(4):
        h.affida(f"lavoro numero {i}")
    h.giro()
    assert sum(c[1] == "/runs" for c in h.chiamate) == hermes.INSIEME


def test_ricorrente(h):
    p = h.affida("novità", {"giorni": list(range(7)), "ora": "08:00"})
    h.giro()
    assert not h.lavori
    p["prossima"] = time.time() - 60
    h.giro()
    assert len(h.lavori) == 1 and p["prossima"] > time.time()
    p["prossima"] = time.time() - 5 * 3600   # il server era spento: troppo tardi, si salta
    h.giro()
    assert len(h.lavori) == 1
    h.programma(p["id"], "pausa")
    p["prossima"] = time.time() - 60
    h.giro()
    assert len(h.lavori) == 1


def test_tutto_locale_ferma_tutto(h):
    h.affida("novità", {"giorni": list(range(7)), "ora": "08:00"})["prossima"] = time.time() - 60
    h.affida("in coda")
    h.core.brain.tutto_locale = True
    h.giro()
    assert not h.chiamate and len(h.lavori) == 1
    with pytest.raises(ValueError):
        h.affida("una ricerca")


def test_dati_sensibili_chiedono(h, monkeypatch):
    from alisai import privacy
    monkeypatch.setattr(privacy, "rischio", lambda t: ["iban"])
    with pytest.raises(hermes.Delicato):
        h.affida("controlla questo conto")
    assert "non ho mandato" in h.rispondi("fai controllare a Hermes questo conto") and not h.lavori
    h.core.brain.reg.confirm = lambda p: True
    assert "affidato" in h.rispondi("fai controllare a Hermes questo conto") and len(h.lavori) == 1


def test_rotte(h, monkeypatch, tmp_path):
    monkeypatch.setattr(hermes, "di", lambda core: h)
    app, agg = FastAPI(), []
    nas = SimpleNamespace(radici=[str(tmp_path)], radice_host="/x", aggiungi=agg.append)
    hermes.registra(app, lambda t, a: a == "ok", lambda: h.core, lambda: nas)
    c = TestClient(app)
    assert c.get("/api/hermes").status_code == 401 and c.post("/api/hermes", json={}).status_code == 401
    r = c.post("/api/hermes?admin=ok", json={"azione": "affida", "testo": "una ricerca: prove/uno"})
    assert r.status_code == 200 and r.json()["lavori"][0]["stato"] == "coda"
    assert c.post("/api/hermes?admin=ok", json={"azione": "affida", "testo": "x y z k", "quando": {"giorni": [], "ora": "9"}}).status_code == 400
    assert c.post("/api/hermes?admin=ok", json={"azione": "ferma", "id": "niente"}).status_code == 404
    x = h.lavori[0]
    h._chiudi(x, "finito", "# Testo")
    monkeypatch.setattr("alisai.file_azioni.base_scrivibile", lambda n: tmp_path)
    f = c.post("/api/hermes?admin=ok", json={"azione": "salva", "id": x["id"]}).json()["file"]
    assert (tmp_path / f).read_text(encoding="utf-8").endswith("# Testo\n") and len(agg) == 1
    assert c.post("/api/hermes?admin=ok", json={"azione": "salva", "id": x["id"]}).json()["file"] != f
    assert not c.post("/api/hermes?admin=ok", json={"azione": "togli", "id": x["id"]}).json()["lavori"]


def test_n8n_affida(h, monkeypatch):
    from alisai import n8n, privacy
    monkeypatch.setattr(hermes, "di", lambda core: h)
    assert n8n.ricevi(h.core, {"hermes": "novità su Unraid"})["lavoro"] == h.lavori[0]["id"]
    monkeypatch.setattr(privacy, "rischio", lambda t: ["iban"])
    with pytest.raises(ValueError):
        n8n.ricevi(h.core, {"hermes": "controlla il conto"})
