"""Prove della scrivania: python -m pytest tests/test_scrivania.py"""
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from alisai import scrivania


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(scrivania, "FILE", tmp_path / "scrivania.json")
    monkeypatch.setattr(scrivania, "SALVATI", tmp_path / "salvati")


ORA = int(time.time() * 1000)


def nota(t=ORA, **k):
    return {"id": "n-prova", "tipo": "nota", "t": t, "testo": "latte", "colore": 1, "x": 10, "y": 20, "w": 230, "h": 210, **k}


def test_tra_due_schermi_vince_la_modifica_piu_recente():
    scrivania.cose([nota(testo="nuovo")])
    assert scrivania.cose([nota(t=ORA - 5000, testo="vecchio")])[0]["testo"] == "nuovo"
    assert scrivania.cose()[0]["testo"] == "nuovo"


def test_un_post_it_tolto_non_torna():
    scrivania.cose([nota()])
    scrivania.cose([{"id": "n-prova", "tipo": "nota", "t": ORA + 10, "via": True}])
    c = scrivania.cose([nota()])
    assert len(c) == 1 and c[0]["via"] and "testo" not in c[0]


def test_i_post_it_impilati_restano_impilati():
    c = scrivania.cose([nota(pila="p-mucchio1"), nota(id="n-altra", pila="../x"), nota(id="n-sola", pila="")])
    assert {x["id"]: x.get("pila") for x in c} == {"n-prova": "p-mucchio1", "n-altra": None, "n-sola": None}


def test_solo_siti_e_misure_valide():
    s = lambda u: {"id": "s-" + str(abs(hash(u))), "tipo": "sito", "t": ORA, "nome": "x", "url": u}  # noqa: E731
    c = scrivania.cose([s("https://esempio.it/"), s("javascript:alert(1)"), s("file:///etc/passwd"), {"id": "../x", "tipo": "nota"}, nota(w=99999, x="boh", html="<b>")])
    assert [x["url"] for x in c if x["tipo"] == "sito"] == ["https://esempio.it/"]
    n = next(x for x in c if x["tipo"] == "nota")
    assert n["w"] == 900 and n["x"] == 120 and "html" not in n


def test_file_rovinato_messo_da_parte():
    scrivania.FILE.write_text("{rotto", encoding="utf-8")
    assert scrivania.cose([nota()])[0]["testo"] == "latte"
    assert scrivania.FILE.with_suffix(".rovinato").read_text(encoding="utf-8") == "{rotto"


def test_promemoria_alla_prossima_occasione():
    messi = []
    core = SimpleNamespace(memory=SimpleNamespace(add_reminder=lambda t, q: messi.append((t, q))))
    assert scrivania.ricorda(core, "chiamare", "00:00") == {"ok": True, "domani": True}
    assert messi[0][1] > time.time() and datetime.fromtimestamp(messi[0][1]).hour == 0
    assert not scrivania.ricorda(core, "", "10:00")["ok"] and not scrivania.ricorda(core, "x", "25:00")["ok"]


def test_attivita_testi_e_frasi():
    d = lambda i, **k: {"id": i, "tipo": "dato", "t": ORA, "genere": "att", "v": {"t": "Preventivo"}, **k}  # noqa: E731
    c = scrivania.cose([d("d-uno1"), d("d-due2", genere="altro"), d("d-tre3", v="testo"), d("d-qua4", v={"t": "x" * 70_000})])
    assert [x["id"] for x in c] == ["d-uno1"] and c[0]["v"] == {"t": "Preventivo"}


def test_promemoria_in_un_giorno_scelto():
    messi = []
    core = SimpleNamespace(memory=SimpleNamespace(add_reminder=lambda t, q: messi.append(q)))
    domani = datetime.fromtimestamp(time.time() + 3 * 86400).strftime("%Y-%m-%d")
    assert scrivania.ricorda(core, "chiamare", "09:30", domani)["ok"]
    assert datetime.fromtimestamp(messi[0]).strftime("%Y-%m-%d %H:%M") == domani + " 09:30"
    assert not scrivania.ricorda(core, "x", "09:30", "2020-01-01")["ok"] and not scrivania.ricorda(core, "x", "09:30", "boh")["ok"]


def test_salva_e_ripristina_tutto():
    scrivania.cose([nota()])
    sid = scrivania.salva("Lavoro", {"fin": [{"id": "testi"}]})["id"]
    assert [(x["nome"], x["finestre"], x["cose"]) for x in scrivania.salvataggi()] == [("Lavoro", 1, 1)]
    scrivania.cose([{"id": "n-prova", "tipo": "nota", "t": ORA + 10, "via": True}, nota(id="n-nuova", testo="dopo")])
    s = scrivania.apri_salvataggio(sid)
    time.sleep(.01)
    vive = [c for c in scrivania.ripristina_cose(s["cose"], {"fin": []})["cose"] if not c.get("via")]
    assert [c["testo"] for c in vive] == ["latte"]
    prima = next(x for x in scrivania.salvataggi() if x["auto"])   # si può tornare indietro
    assert [c["testo"] for c in scrivania.apri_salvataggio(prima["id"])["cose"]] == ["dopo"]


def test_salvataggi_automatici_contati_e_nomi_sicuri():
    for _ in range(scrivania.MAX_AUTO + 4):
        assert scrivania.salva("", {"a": 1}, True)["ok"]
        time.sleep(.002)
    assert len(scrivania.salvataggi()) == scrivania.MAX_AUTO
    assert not scrivania.apri_salvataggio("../scrivania")["ok"] and not scrivania.togli_salvataggio("../../x")["ok"]
    assert not scrivania.salva("x", "testo")["ok"]
