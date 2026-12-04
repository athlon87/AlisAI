"""Modalità Lab e regola unica su cosa fa Alisa da sola."""
import threading
import unittest

from alisai import impostazioni as I
from alisai import modi, rebrain


class TestLab(unittest.TestCase):
    def test_interruttore_spento_di_base(self):
        self.assertIs(I.PREDEFINITI["interfaccia.lab"], False)

    def test_voci_elencate_esistono(self):
        chiavi = {v[0] for v in I.VOCI}
        schede = {v[1] for v in I.VOCI}
        self.assertEqual((I.LAB_VOCI | I.SE_ACCESA | I.SEMPRE_VISIBILI | I.CHIAVI_RACCOLTE) - chiavi, set())
        self.assertEqual(I.LAB_SCHEDE - schede, set())

    def test_protezioni_sempre_visibili(self):
        schede = {v[0]: v[1] for v in I.VOCI}
        for k in ("cervello.claude_privacy", "cervello.hermes_privacy", "discord.admin", "discord.conferma_sempre", "voce.ascolto_sempre", "interfaccia.lab"):
            self.assertFalse(I.e_da_lab(k, schede[k]), k)

    def test_chi_raccoglie_o_fa_uscire_dati_si_vede_se_acceso(self):
        schema = I.leggi({"palestra": {"raccogli": True}})
        voci = {v["k"]: v for s in schema["sezioni"] for v in s["voci"]}
        self.assertTrue(voci["palestra.raccogli"]["lab"])
        self.assertTrue(voci["palestra.raccogli"]["se_accesa"])
        self.assertTrue(schema["valori"]["palestra.raccogli"])

    def test_nascondere_non_cambia_il_valore(self):
        schema = I.leggi({"rebrain": {"max_min": 33}})
        self.assertEqual(schema["valori"]["rebrain.max_min"], 33)

    def test_livello_essenziale_ha_meno_voci_e_le_protezioni(self):
        schema = I.leggi({})
        voci = [v for s in schema["sezioni"] for v in s["voci"]]
        base = [v for v in voci if v["base"]]
        self.assertLess(len(base), 40)
        self.assertGreater(len(base), 10)
        chiavi = {v["k"] for v in base}
        for k in ("cervello.claude_privacy", "interfaccia.lab", "interfaccia.minimal", "telegram.perm_pc"):
            self.assertIn(k, chiavi)
        self.assertEqual(I.BASE_VOCI - {v[0] for v in I.VOCI}, set())

    def test_tasto_senza_effetto_non_compare(self):
        voci = {v["k"] for s in I.leggi({})["sezioni"] for v in s["voci"]}
        self.assertNotIn("palestra.telegram", voci)
        self.assertIn("notte.telegram", voci)


class TestAutonomia(unittest.TestCase):
    def _rb(self, autonomia):
        r = object.__new__(rebrain.Rebrain)
        r.lock, r.th = threading.Lock(), None
        r._c = lambda k: {"autonomia": autonomia, "attivo": False}.get(k)   # spento: avvia() si ferma dopo aver scelto il livello
        return r

    def test_di_notte_vale_la_scelta(self):
        for scelta in (0, 1, 2, 3):
            r = self._rb(scelta)
            r.avvia("x", notturna=True)
            self.assertEqual(r.livello, scelta)
            self.assertTrue(r.notturna)

    def test_decido_io_non_prova_nemmeno_le_regole(self):
        r = self._rb(0)
        r.avvia("x", notturna=True)
        chiamate = []
        p = {"tipo": "tono", "stato": "nuova", "testo": "x"}
        import alisai.palestra as pal
        vecchia = pal.valuta_regola
        pal.valuta_regola = lambda *a, **k: chiamate.append(1) or {"ok": True}
        try:
            r._cancello([p])
        finally:
            pal.valuta_regola = vecchia
        self.assertEqual(chiamate, [])
        self.assertEqual(p["stato"], "nuova")


class TestSoloProprietario(unittest.TestCase):
    def test_rapporti_solo_al_proprietario(self):
        from alisai import telegram
        vecchia = telegram.chats
        telegram.chats = lambda: {"1": "Tommaso", "2": "Seconda"}
        try:
            self.assertEqual(telegram.chat_proprietario({"nome_utente": " tommaso "}), [1])
            self.assertEqual(telegram.chat_proprietario({"nome_utente": "Altro"}), [])   # mai agli altri come ripiego
            self.assertEqual(telegram.chat_proprietario({}), [])
        finally:
            telegram.chats = vecchia


class TestComponenti(unittest.TestCase):
    def test_rimuovere_toglie_il_file(self):
        import tempfile
        from pathlib import Path
        from alisai import componenti as C
        with tempfile.TemporaryDirectory() as d:
            vr, vp = C.ROOT, C._percorso
            C.ROOT, C._percorso = Path(d).resolve(), lambda dest: Path(d).resolve() / dest
            try:
                (Path(d) / "voce.bin").write_bytes(b"x")
                C.STATO["prova"] = {}
                C._lavoro_rimuovi({"id": "prova", "nome": "Prova", "file": [{"dest": "voce.bin"}]})
                self.assertFalse((Path(d) / "voce.bin").exists())
                self.assertEqual(C.STATO["prova"]["errore"], "")
            finally:
                C.ROOT, C._percorso = vr, vp
                C.STATO.pop("prova", None)


class TestCaratteri(unittest.TestCase):
    NUOVI = ("tagliente", "spiritosa", "gentile", "professionale")

    def test_ogni_carattere_ha_stile_battute_e_scelta(self):
        from alisai import brain, saluti
        scelte = {o[0] for v in I.VOCI if v[0] == "personalita" for o in v[4]}
        for c in ("brillante", "dolce", "sobria") + self.NUOVI:
            self.assertIn(c, scelte, c)
            self.assertIn(c, brain.STILI, c)
            self.assertTrue(saluti.BATTUTE.get(c), c)
        for c in self.NUOVI:
            self.assertTrue(brain.STILI[c].strip(), c)

    def test_saluto_e_frase_dati_per_ogni_carattere(self):
        from alisai import saluti
        for c in ("brillante", "dolce", "sobria") + self.NUOVI:
            self.assertTrue(saluti.saluto("Tommaso", c).startswith(("Buongiorno", "Buon pomeriggio", "Buonasera")))
            self.assertTrue(saluti.frase_dati({"ricordi": 3, "attese": 2}, c), c)

    def test_wizard_offre_tutti_i_caratteri(self):
        t = open("alisai/web/wizard.html", encoding="utf-8").read()
        for c in ("tagliente", "spiritosa", "dolce", "gentile", "sobria", "professionale"):
            self.assertIn('id: "%s"' % c, t, c)

    def test_tagliente_non_offende(self):
        from alisai import brain
        self.assertIn("Mai offese", brain.STILI["tagliente"])


class TestModi(unittest.TestCase):
    def test_modo_silenziosa(self):
        m = modi.tutti()["notte"]
        self.assertEqual(m["nome"], "Silenziosa")


if __name__ == "__main__":
    unittest.main()
