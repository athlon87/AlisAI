"""Alisa non racconta lavori in corso che non esistono."""
import unittest

from alisai import guardia
from alisai.guardia import FRASE_NIENTE_IN_CORSO as VERO, togli_finte_analisi as togli


class FinteAnalisi(unittest.TestCase):
    def test_frasi_inventate(self):
        for f in ("Sto analizzando i parametri di gestione della conversazione.",
                  "Sto processando tutto in tempo reale.",
                  "Mi servono solo altri istanti per mettere insieme i pezzi.",
                  "Ho già materiale sufficiente per darti un parere serio.",
                  "Dammi un attimo che controllo.",
                  "Se non fossi sicura dei parametri di analisi che sto usando proprio ora, non ti risponderei."):
            self.assertEqual(togli(f), VERO, f)

    def test_resta_il_resto(self):
        r = togli("Ti dico la verità: sto processando i dati in tempo reale. La V100 è del server.")
        self.assertEqual(r, VERO + " La V100 è del server.")

    def test_frasi_vere_intatte(self):
        for f in ("Non sto analizzando niente.", "Sto ascoltando, dimmi.", "Sto zitta e ascolto.", "Dammi un secondo.",
                  "Ho controllato: la luce è spenta.", "Se vuoi, controllo adesso.", "Mi servono due minuti di pausa."):
            self.assertEqual(togli(f), f, f)

    def test_lavoro_avviato_davvero(self):
        f = "Sto verificando le regole, ci vuole un po'."
        self.assertEqual(togli(f, ["palestra_avvia"]), f)
        self.assertEqual(togli(f, ["casa_dispositivi"]), VERO)

    def test_collegata_alle_risposte(self):
        from pathlib import Path
        base = Path(guardia.__file__).parent
        self.assertIn("togli_finte_analisi", (base / "brain.py").read_text(encoding="utf-8"))
        self.assertIn("togli_finte_analisi", (base / "discordbot.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
