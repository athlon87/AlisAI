"""Registro variabile del carattere: lo sceglie il codice, non il modello."""
from collections import Counter

from alisai import carattere


def test_tipo():
    assert carattere.tipo("Alisa accendi la luce in cucina") == "ordine"
    assert carattere.tipo("Quanto stiamo consumando?") == "dato"
    assert carattere.tipo("Cosa pensi di me?") == "chiacchiera"
    assert carattere.tipo("Aiuto, c'è fumo in cucina") == "serio"
    assert carattere.tipo("Spegni tutto, sono triste") == "serio"


def test_serio_mai_battute():
    for _ in range(30):
        r = carattere.registro("mi sento male", chi="a")
        assert "Zero battute" in r


def test_ordini_quasi_sempre_secchi_e_mai_due_registri_uguali():
    visti = Counter()
    prima = ""
    for _ in range(400):
        r = carattere.registro("spegni la luce", chi="b")
        reg = next(k for k, v in carattere.REGISTRI.items() if v in r)
        assert not (reg == prima and reg != "secca")
        prima = reg
        visti[reg] += 1
    assert visti["secca"] > 180 and len(visti) >= 4


def test_attacchi_e_temi_gia_usati():
    dette = ["Sono 878 W. Sembra che tutto sia sotto controllo.", "Fuori ci sono 8 gradi. Sembra che il caffè ti serva.", "Fatto. Ora puoi riposare."]
    r = carattere.registro("come va?", dette, chi="c", scelta="frecciatina")
    assert "«Sembra che…»" in r and "«Ora puoi…»" in r
    assert "il caffè" in r and "«tutto sotto controllo»" in r
    assert "Temi" not in carattere.registro("che ore sono", dette, chi="c", scelta="secca")


def test_basta_battute_resta_finche_non_riprende():
    for _ in range(40):
        assert carattere.REGISTRI["secca"] in carattere.registro("cosa pensi di me?", chi="d", chieste=["Basta battute, rispondimi secca", "che ore sono"])
    assert carattere.solo_secca(["non scherzare", "ok puoi scherzare"]) is False
    assert "Zero battute" in carattere.registro("mi sento male", chi="d", chieste=["basta battute"])


def test_sensori_pertinenti():
    from alisai import sensi
    s = sensi.Sensi.__new__(sensi.Sensi)
    s.stati = {"sensor.negozio_pacchi_in_arrivo": {"state": "2", "attributes": {"friendly_name": "Negozio Pacchi in arrivo", "parcels": [{"contents": "Penne"}, {"contents": "Radio"}]}},
               "sensor.cucina_temperatura": {"state": "20", "attributes": {"friendly_name": "Cucina temperatura", "unit_of_measurement": "°C"}},
               "light.pacchi": {"state": "on", "attributes": {}}}
    r = s.pertinenti("che pacchi devono arrivare?")
    assert "Pacchi in arrivo: 2" in r and "Penne; Radio" in r and "Cucina" not in r and "light" not in r
    assert s.pertinenti("ciao come stai") == ""


def test_riconosce_il_proprio_codice():
    from alisai import coscienza
    suo = "REGISTRI = {\n    'secca': 'x'}\n\ndef registro(frase, risposte=None):\n    t = tipo(frase)\n"
    r = coscienza.riconosci_codice(["di chi è questo codice?", suo])
    assert "È IL TUO" in r and "alisai/carattere.py" in r and "`registro`" in r
    assert coscienza.riconosci_codice(["def somma_due_numeri(a, b):\n    return a + b\n"]) == ""
    assert coscienza.riconosci_codice(["ciao, come stai?"]) == ""
