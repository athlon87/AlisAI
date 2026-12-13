"""Voce: forme scritte lette bene e frase successiva preparata mentre suona quella di adesso."""
import asyncio
import threading
import types
import unittest

from alisai import xiaozhi as xz
from alisai.voice import _speakable


class DaScrittoADetto(unittest.TestCase):
    def test_date_euro_primo_del_mese(self):
        self.assertEqual(_speakable("Il 08/12/2026 piove."), "L'otto dicembre duemila ventisei piove.")
        self.assertEqual(_speakable("Costa €12,50."), "Costa dodici virgola cinquanta euro.")
        self.assertIn("il primo maggio", _speakable("Arriva il 1° maggio."))

    def test_abbreviazioni_unita_sottozero(self):
        self.assertEqual(_speakable("Hai 15 min, ad es. per 3 km, ecc. e poi 1 kg."),
                         "Hai quindici minuti, ad esempio per tre chilometri, eccetera e poi un chilo.")
        self.assertEqual(_speakable("Fuori -3°C, consumo 3 kWh."), "Fuori meno tre gradi, consumo tre chilowattora.")
        self.assertEqual(_speakable("Vale 10-15 euro."), "Vale dieci o quindici euro.")
        self.assertIn("chilometri orari", _speakable("Vento a 20 km/h."))

    def test_elenchi_link_indirizzi(self):
        self.assertEqual(_speakable("Ecco:\n- latte\n- pane"), "Ecco: latte. pane")
        self.assertEqual(_speakable("1. accendi\n2. spegni"), "accendi. spegni")
        self.assertEqual(_speakable("Guarda [la guida](http://esempio.it/a) qui."), "Guarda la guida qui.")
        self.assertEqual(_speakable("Vedi http://esempio.it/a."), "Vedi il link.")
        self.assertEqual(_speakable("IP 10.0.0.1"), "IP dieci punto zero punto zero punto uno")


class FraseSuccessivaInAnticipo(unittest.TestCase):
    def test_xiaozhi_prepara_la_seconda_mentre_manda_la_prima(self):
        eventi, seconda_partita = [], threading.Event()

        def sintetizza(_voce, frase):
            eventi.append("sintesi " + frase)
            if frase.startswith("Seconda"):
                seconda_partita.set()
            return [b"x"]

        async def prova():
            s = xz._Sessione.__new__(xz._Sessione)
            cfg = {"xiaozhi.testo_resta_s": 0}
            s.cfg = types.SimpleNamespace(get_path=lambda k, d=None: cfg.get(k, d))
            s.core = types.SimpleNamespace(_voice=lambda: None)
            s.stop_voce, s.versione, s.t_fine_frase = asyncio.Event(), 1, 0.0
            s._sintetizza = sintetizza

            async def nota(_m):
                pass

            async def manda(_b):
                eventi.append(("audio", await asyncio.to_thread(seconda_partita.wait, 2)))   # mentre manda la prima, la seconda è già in preparazione
            s._json, s._attivo = nota, nota_vuota
            s.ws = types.SimpleNamespace(send_bytes=manda)
            await s._dici("Prima frase di prova. Seconda frase di prova.")
            await s.pulizia

        async def nota_vuota():
            pass
        asyncio.run(prova())
        self.assertEqual([e for e in eventi if isinstance(e, tuple)], [("audio", True), ("audio", True)])
        self.assertEqual(len([e for e in eventi if isinstance(e, str)]), 2)   # nessuna frase sintetizzata due volte


if __name__ == "__main__":
    unittest.main()
