"""Prove di «Cosa aspetta te» e del saluto con i numeri veri, senza rete né server: python -m unittest tests.test_attese
Tutto è finto (database, Rebrain, Palestra, Diario, Salute): nessuna scrittura in dati/."""
import re
import unittest
from types import SimpleNamespace
from unittest import mock

from alisai import attese, saluti
from alisai.brain import Brain


class _Lock:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _core(promemoria=0, scoperte=0):
    rb = SimpleNamespace(lock=_Lock(), _rischio=lambda p: p.get("r", 1),
                         d={"proposte": [{"stato": "nuova", "chi": "Anna", "r": 1}, {"stato": "nuova", "chi": "Giulio", "r": 3},
                                         {"stato": "nuova", "chi": "", "r": 1}, {"stato": "applicata", "chi": "Anna"}]})
    mem = SimpleNamespace(due_reminders=lambda: [{"id": i, "testo": "segreto privato"} for i in range(promemoria)])
    return rb, SimpleNamespace(memory=mem, scoperte_aperte=scoperte)


class ProveAttese(unittest.TestCase):
    def setUp(self):
        attese._cache.clear()
        self.rb, self.core = _core(promemoria=2, scoperte=1)
        self.p = [mock.patch("alisai.rebrain.get", return_value=self.rb),
                  mock.patch("alisai.palestra.carica", return_value={"proposte": [{"stato": "nuova"}, {"stato": "scartata"}]}),
                  mock.patch("alisai.attese.PENDING", mock.Mock(glob=lambda _: [SimpleNamespace(stem="meteo_v2")])),
                  mock.patch("alisai.salute._cache", {"nas": {"stato": "errore", "nome": "NAS"}, "ha": {"stato": "ok", "nome": "Casa"}}),
                  mock.patch("alisai.diario.eventi", return_value={"eventi": [{"ultima": 9e12}, {"ultima": 1}]}),
                  mock.patch("alisai.attese._letto", return_value={})]
        for x in self.p:
            x.start()
            self.addCleanup(x.stop)

    def test_il_proprietario_vede_tutto(self):
        tipi = {v["tipo"] for v in attese.raccogli(self.core, "Tommaso", True)}
        self.assertEqual(tipi, {"rebrain", "palestra", "skill", "promemoria", "casa", "salute", "diario"})

    def test_ordinate_per_importanza(self):
        pesi = [v["peso"] for v in attese.raccogli(self.core, "Tommaso", True)]
        self.assertEqual(pesi, sorted(pesi, reverse=True))

    def test_gli_altri_vedono_solo_le_proprie_proposte(self):
        v = attese.raccogli(self.core, "Anna", False)
        self.assertEqual([x["tipo"] for x in v], ["rebrain"])
        self.assertTrue(v[0]["titolo"].startswith("1 proposta"))   # non vede quella di un altro né quelle di casa

    def test_ospite_senza_nome_non_vede_niente(self):
        self.assertEqual(attese.raccogli(self.core, "", False), [])

    def test_niente_nomi_ne_testi_nei_titoli(self):
        testo = " ".join(v["titolo"] + " " + v["dettaglio"] for v in attese.raccogli(self.core, "Tommaso", True))
        for vietato in ("Anna", "Giulio", "segreto", "privato"):
            self.assertNotIn(vietato, testo)

    def test_una_fonte_rotta_non_ferma_le_altre(self):
        with mock.patch("alisai.palestra.carica", side_effect=RuntimeError("x")):
            tipi = {v["tipo"] for v in attese.raccogli(self.core, "Tommaso", True)}
        self.assertIn("rebrain", tipi)
        self.assertNotIn("palestra", tipi)

    def test_diario_letto_non_conta(self):
        with mock.patch("alisai.attese._letto", return_value={"diario": 9.5e12}):
            self.assertNotIn("diario", {v["tipo"] for v in attese.raccogli(self.core, "Tommaso", True)})

    def test_conteggio_e_cache(self):
        self.assertEqual(attese.conteggio(self.core), 7)
        self.rb.d["proposte"].clear()
        self.assertEqual(attese.conteggio(self.core), 7)   # dalla cache
        self.assertEqual(attese.quadro(self.core, "", True, forza=True)["conteggio"], 6)

    def test_a_voce_senza_cifre(self):
        voci = attese.raccogli(self.core, "Tommaso", True)
        t = attese.a_voce(voci)
        self.assertFalse(re.search(r"\d", t), t)
        self.assertIn("Sette cose aspettano te", t)
        self.assertIn("più altre quattro", t)
        self.assertEqual(attese.a_voce([]), "Niente: non c'è nessuna decisione che aspetta te.")

    def test_riconosce_le_frasi(self):
        for f in ("Cosa devo decidere?", "cosa aspetta me?", "Alisa, cosa aspetta a me", "che cosa c'è da approvare?", "ho qualcosa da decidere?", "Cosa ho in sospeso?"):
            self.assertTrue(Brain.RX_ATTESE.match(f), f)
        for f in ("cosa devo comprare per cena", "decidi tu cosa mangiare stasera", "aspetta un attimo", "cosa devo decidere tra Roma e Milano per le ferie"):
            self.assertFalse(Brain.RX_ATTESE.match(f), f)


class ProveSaluto(unittest.TestCase):
    def test_numeri_in_lettere(self):
        casi = {0: "zero", 1: "uno", 13: "tredici", 21: "ventuno", 28: "ventotto", 100: "cento", 118: "centodiciotto", 180: "centottanta",
                1240: "milleduecentoquaranta", 2001: "duemilauno", 21000: "ventunomila", 1_500_000: "un milione cinquecentomila"}
        for n, p in casi.items():
            self.assertEqual(saluti.parole(n), p)
        self.assertEqual(saluti.parole(1, True), "una")
        self.assertEqual(saluti.parole(21, True), "ventuna")

    def test_frase_con_i_dati_veri(self):
        f = saluti.frase_dati({"ricordi": 1240, "documenti": 380, "attese": 3}, "brillante")
        self.assertEqual(f, "Ho milleduecentoquaranta ricordi e trecentottanta documenti in ordine, e tre cose aspettano te.")
        self.assertFalse(re.search(r"\d", f))

    def test_singolare(self):
        self.assertEqual(saluti.frase_dati({"ricordi": 1, "documenti": 1, "attese": 1}, "brillante"), "Ho un ricordo e un documento in ordine, e una cosa aspetta te.")

    def test_dato_mancante_si_salta(self):
        self.assertEqual(saluti.frase_dati({"ricordi": 5, "documenti": None, "attese": None}, "brillante"), "Ho cinque ricordi in ordine, e da te non aspetta niente nessuno.")
        self.assertEqual(saluti.frase_dati({"ricordi": None, "documenti": None, "attese": 2}, "brillante"), "Due cose aspettano te.")
        self.assertEqual(saluti.frase_dati({"ricordi": None, "documenti": None, "attese": None}, "brillante"), "")
        self.assertEqual(saluti.frase_dati(None), "")

    def test_ogni_carattere_una_frase_sola(self):
        for p in ("brillante", "dolce", "sobria"):
            f = saluti.frase_dati({"ricordi": 12, "documenti": 7, "attese": 2}, p)
            self.assertEqual(f.count("."), 1, f)
            self.assertFalse(re.search(r"\d", f))

    def test_saluto_completo_e_senza_dati(self):
        s = saluti.saluto("Tommaso", "sobria", 9, {"ricordi": 3, "documenti": 0, "attese": 0})
        self.assertTrue(s.startswith("Buongiorno Tommaso. "))
        self.assertTrue(s.endswith("Ho tre ricordi in ordine."), s)
        self.assertFalse(re.search(r"Ho |aspett", saluti.saluto("Tommaso", "sobria", 9)))

    def test_frase_gia_composta_dal_server(self):
        self.assertEqual(saluti.frase_dati({"frase": "Ho due ricordi in ordine."}), "Ho due ricordi in ordine.")

    def test_dati_veri_da_database_finti(self):
        mem = SimpleNamespace(_q=lambda q, *a: [{"c": 42}])
        arc = SimpleNamespace(conta=lambda: {"con_testo": 9})
        self.assertEqual(saluti.dati_veri(mem, arc, 2), {"ricordi": 42, "documenti": 9, "attese": 2})
        rotto = SimpleNamespace(_q=mock.Mock(side_effect=OSError), conta=mock.Mock(side_effect=OSError))
        self.assertEqual(saluti.dati_veri(rotto, rotto, None), {"ricordi": None, "documenti": None, "attese": None})


if __name__ == "__main__":
    unittest.main()
