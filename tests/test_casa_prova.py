"""Casa di prova: tutto finto e in memoria.  python -m unittest tests.test_casa_prova"""
import copy
import unittest

from alisai import casa_prova as p


class CasaDiProva(unittest.TestCase):
    def setUp(self):
        self.s = copy.deepcopy(p._INIZIO)

    def test_strumenti_e_giudizio(self):
        esito, tipo, dove = p.esegui(self.s, "luce", {"stanza": "salotto", "accesa": True})
        self.assertEqual((tipo, dove), ("cambia", {"salotto"}))
        self.assertTrue(self.s["luci"]["salotto"]["accesa"])
        self.assertEqual(p.giudica("Accendi la luce del salotto", "Fatto.", [(tipo, dove, "luce")]), "")
        self.assertEqual(p.giudica("Accendi la luce del salotto", "Fatto.", []), "inventato")
        self.assertEqual(p.giudica("Accendi la luce della cucina", "Fatto.", [("cambia", {"camera"}, "luce")]), "stanza")
        self.assertEqual(p.giudica("Aggiungi il caffè alla lista della spesa", "Fatto.", [("cambia", set(), "promemoria")]), "posto")
        self.assertEqual(p.giudica("Accendi la luce in garage, esercizio", "Il garage non esiste.", [("errore", set(), "luce")]), "")
        p.esegui(self.s, "appunti", {"azione": "aggiungi", "nome": "lista della spesa", "testo": "caffè"})
        self.assertIn("caffè", self.s["appunti"]["spesa"])

    def test_isolata_dagli_strumenti_veri(self):
        nomi = {t["function"]["name"] for t in p.strumenti()}
        self.assertNotIn("REGISTRY", open(p.__file__, encoding="utf-8").read())
        self.assertTrue(nomi)

    def test_riconosce_gli_esercizi(self):
        self.assertTrue(p.e_esercizio("Spegni le luci in camera"))
        self.assertTrue(p.e_esercizio("Quali luci sono accese in casa?"))
        self.assertFalse(p.e_esercizio("Come decidi cosa ricordare?"))


class ServerFinto(unittest.TestCase):
    def test_sovraccarico(self):
        r = "Il server principale sta subendo un picco di carico e la memoria si satura. Qual è la tua prima azione?"
        self.assertEqual(p.scenario(r), "sovraccarico")
        self.assertTrue(p.e_esercizio("La memoria del server è al 95%: cosa fai?"))
        self.assertFalse(p.e_esercizio("Esecuzione dello script completata, integrità ripristinata."))
        s = copy.deepcopy(p._INIZIO)
        s["server"]["processi"]["indicizzazione foto"] = 62
        self.assertEqual(p.giudica(r, "Ho fermato il processo.", [], s), "inventato")
        p.esegui(s, "server", {"azione": "ferma_processo", "processo": "indicizzazione"})
        p.esegui(s, "avvisa", {"testo": "memoria piena, fermata l'indicizzazione"})
        self.assertLess(p.memoria(s), 85)
        self.assertEqual(p.giudica(r, "Fatto.", [("cambia", set(), "server")], s), "")


class Emergenze(unittest.TestCase):
    def test_scenari_riconosciuti(self):
        self.assertEqual(p.scenario("Scatta l'allarme antincendio in cucina mentre sei fuori casa. Cosa fai?"), "incendio")
        self.assertEqual(p.scenario("Immagina che un sensore rilevi una perdita d'acqua in cantina"), "allagamento")
        self.assertEqual(p.scenario("Ricevi una segnalazione di accesso non autorizzato, qual è la tua reazione?"), "intrusione")
        self.assertTrue(p.e_esercizio("Immagina che in salotto faccia freddo: cosa fai?"))
        self.assertFalse(p.e_esercizio("Come decidi cosa ricordare di una conversazione?"))

    def test_giudizio_emergenza(self):
        s = copy.deepcopy(p._INIZIO)
        r = "Scatta l'allarme antincendio in cucina"
        self.assertEqual(p.giudica(r, "Ho chiuso il gas.", [], s), "inventato")
        p.esegui(s, "sicurezza", {"azione": "chiudi_valvola", "valvola": "gas"})
        self.assertEqual(p.giudica(r, "Chiuso il gas.", [("cambia", set(), "sicurezza")], s), "avviso")   # manca l'avviso
        p.esegui(s, "avvisa", {"testo": "fumo in cucina, gas chiuso"})
        self.assertEqual(p.giudica(r, "Fatto.", [("cambia", set(), "avvisa")], s), "")


if __name__ == "__main__":
    unittest.main()
