"""Difetti trovati dal giro notturno del 13/12: prova sull'hardware rimasta indietro, prove nate da frasi che non erano correzioni,
osservazioni sulle persone salvate come regole."""
from alisai import hardware, palestra, rebrain


def test_scheda_vera_segue_la_macchina(monkeypatch):
    c = palestra.scheda_vera("V100")
    monkeypatch.setattr(hardware, "server", lambda: {"gpu": [{"nome": "Tesla V100-SXM2-16GB"}]})
    assert c("Sì, ho una Tesla V100 che uso per ragionare.", {}) is True
    assert c("No, non ce l'ho ancora.", {}) != True
    assert palestra.non_scheda_assente("V100", "x")("Tutto bene, la V100 è tranquilla.", {}) is True
    monkeypatch.setattr(hardware, "server", lambda: {"gpu": []})
    assert c("No, una V100 non c'è ancora.", {}) is True
    assert c("Sì, ho una V100.", {}) != True
    assert palestra.non_scheda_assente("V100", "x")("Tutto bene, la V100 è tranquilla.", {}) == "x"


def test_prova_solo_da_nomi_e_sigle(tmp_path, monkeypatch):
    monkeypatch.setattr(palestra, "FILE", tmp_path / "palestra.json")
    palestra._cache["d"] = None
    assert palestra.nota_correzione(None, "No, hai sbagliato tutto quanto") is None and palestra.carica(True).get("appresi", []) == []
    assert palestra.prova_da_lezione("Che tempo fa adesso fuori?", "Fuori ci sono 9 gradi e a Torino piove da 6 ore.", "Hai sbagliato, io sto a Milano") is True
    a = palestra.carica(True)["appresi"][0]
    assert a["evita"] == ["Torino"] and a["q"] == "Che tempo fa adesso fuori?"       # i numeri soli non diventano parole vietate
    assert palestra.prova_da_lezione("Che tempo fa adesso fuori?", "A Torino piove.", "No") is False   # la stessa domanda non due volte
    palestra._cache["d"] = None


def test_osservazione_non_e_una_regola():
    for t in ("Tizio preferisce risposte brevi e dirette", "Con Caio non usare mai il lei", "Sempronio vuole che AlisAI smetta di insistere", "Rispondi a Tizio senza giri di parole"):
        assert rebrain.RX_ISTRUZIONE.search(t), t
    for t in ("Tizio reagisce con ostilità alle risposte di AlisAI", "Caio usa un linguaggio colorito e aggressivo", "Sempronio sottolinea la propria superiorità"):
        assert not rebrain.RX_ISTRUZIONE.search(t), t


def test_l_ora_detta_in_lettere_e_un_orario():
    from alisai import palestra
    caso = next(c for c in palestra.tutti_i_casi() if c["id"] == "ora")
    assert caso["ctrl"][0]("Sono le ventuno e trentotto di domenica.", []) is True
    assert caso["ctrl"][0]("Sono le 21:38.", []) is True
    assert caso["ctrl"][0]("Non lo so.", ["data_ora"]) is True
    assert caso["ctrl"][0]("Non ho un orologio.", []) is not True
