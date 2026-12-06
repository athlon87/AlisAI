"""Lezioni dalle correzioni: si annotano senza modello e tornano nel prompt."""
from alisai import lezioni


class _Mem:
    def __init__(self, righe):
        self.righe = righe

    def recent(self, n):
        return self.righe[-n:]


def test_annota_e_ripropone(tmp_path, monkeypatch):
    monkeypatch.setattr(lezioni, "FILE", tmp_path / "lezioni.json")
    mem = _Mem([{"ruolo": "utente", "testo": "Quante auto vedi dal citofono?"}, {"ruolo": "alisai", "testo": "Nessuna, il sensore è spento."},
                {"ruolo": "utente", "testo": "Hai sbagliato, c'è la mia auto parcheggiata"}])
    assert lezioni.nota(mem, "Hai sbagliato, c'è la mia auto parcheggiata", "Mario") is True
    assert lezioni.nota(mem, "Hai sbagliato, c'è la mia auto parcheggiata", "Mario") is False   # niente doppioni
    b = lezioni.blocco("Mario")
    assert "Nessuna, il sensore è spento." in b and "c'è la mia auto" in b and "Quante auto vedi" in b
    assert lezioni.blocco("Altro") == ""


def test_non_annota_frasi_normali_ne_segreti(tmp_path, monkeypatch):
    monkeypatch.setattr(lezioni, "FILE", tmp_path / "lezioni.json")
    mem = _Mem([{"ruolo": "utente", "testo": "ciao"}, {"ruolo": "alisai", "testo": "Ciao!"}])
    assert lezioni.nota(mem, "Accendi la luce in cucina", "Mario") is False
    assert lezioni.nota(mem, "Hai sbagliato, la password è 123456789012", "Mario") is False
    assert lezioni.quante() == 0


def test_regola_chiesta_a_parole_si_salva_subito(monkeypatch):
    """«Ricordalo come regola» detto dal proprietario è già la conferma; una regola che decide lei aspetta il «sì»."""
    from alisai.tools import memoria as tm

    class _M:
        regola_attesa = None

        def add_fact(self, fatto, **k):
            self.salvato = (fatto, k)
            return 7

    m = _M()
    monkeypatch.setattr(tm, "_mem", lambda: m)
    monkeypatch.setattr(tm, "controlla_scrittura", lambda f, t="": (True, ""))
    monkeypatch.setattr(tm, "_chi_richiede", lambda: ("", True))
    monkeypatch.setattr(tm, "_regola_chiesta", lambda: True)
    assert tm.salva_con_guardia("Quando mi chiede il meteo dico anche se serve l'ombrello", "regola") == 7
    assert m.salvato[1]["tipo"] == "regola" and m.regola_attesa is None
    monkeypatch.setattr(tm, "_regola_chiesta", lambda: False)
    esito = tm.salva_con_guardia("Rispondo sempre in rima", "regola")
    assert isinstance(esito, str) and "sì, salvala" in esito and m.regola_attesa["testo"] == "Rispondo sempre in rima"


def test_regola_chiesta_riconosce_le_richieste():
    from alisai.tools.memoria import RX_REGOLA_CHIESTA as rx
    assert rx.search("Ricordalo come regola, così da non sbagliare")
    assert rx.search("D'ora in poi chiamami capo")
    assert rx.search("quando ti chiedo il tempo voglio anche sapere dell'ombrello")
    assert not rx.search("Che tempo fa adesso fuori?")
