"""Le notifiche del citofono: chi chiede è chi ha suonato, mai Alisa."""
from alisai import citofono_dialogo as cd


class _Finto:
    soggetto = cd.Dialogo.soggetto

    def __init__(self, chi="", tipo="sconosciuto", caso="visitatore"):
        self.chi, self.tipo, self.caso = chi, tipo, caso


def _correggi(testo, d):
    s = d.soggetto("")
    return cd._ALISA_SOGGETTO.sub(lambda m: (s if m.start() == 0 or not s.startswith("Il ") else "il" + s[2:]) + " ", testo)


def test_nome_non_e_alisa():
    assert cd._non_alisa("Alisa") == ""
    assert cd._non_alisa("alisa ai") == ""
    assert cd._non_alisa("Marco") == "Marco"


def test_soggetto():
    assert _Finto(chi="Marco", tipo="famiglia", caso="famiglia").soggetto() == "Marco"
    assert _Finto(chi="Alisa").soggetto() == "Il visitatore"
    assert _Finto(tipo="corriere", caso="corriere").soggetto() == "Il corriere"


def test_riassunto_con_alisa_soggetto():
    d = _Finto(chi="Marco", tipo="famiglia", caso="famiglia")
    assert _correggi("Alisa chiede di aprire il cancello.", d) == "Marco chiede di aprire il cancello."
    d = _Finto()
    assert _correggi("Alisa chiede di aprire il cancello.", d) == "Il visitatore chiede di aprire il cancello."
    assert _correggi("Famiglia: Alisa chiede di aprire", d) == "Famiglia: il visitatore chiede di aprire"
    assert _correggi("Il visitatore ha parlato con Alisa.", d) == "Il visitatore ha parlato con Alisa."
