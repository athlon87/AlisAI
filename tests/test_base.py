"""Test di base senza rete né server: python -m unittest tests.test_base (dalla radice del progetto)."""
import unittest

from alisai import modelli
from alisai.brain import Brain


class _Finto:
    """Quel che serve a _verifica_azioni, senza avviare il cervello."""
    CLAIMS = Brain.CLAIMS

    class _tl:
        chiamati: list = []

    def __init__(self, chiamati):
        self._tl = type("T", (), {"chiamati": chiamati})()

    _verifica_azioni = Brain._verifica_azioni
    _azioni_mancanti = Brain._azioni_mancanti


class ControlloAzioni(unittest.TestCase):
    def test_dichiarato_senza_strumento(self):
        self.assertIn("⚠", _Finto([])._verifica_azioni("Ho salvato la nota nella memoria."))
        self.assertIn("⚠", _Finto([])._verifica_azioni("Ho impostato un promemoria per domani."))

    def test_dichiarato_con_strumento(self):
        self.assertNotIn("⚠", _Finto(["ricorda"])._verifica_azioni("Ho salvato la nota nella memoria."))
        self.assertNotIn("⚠", _Finto(["promemoria"])._verifica_azioni("Ho impostato un promemoria per domani."))

    def test_risposta_normale(self):
        t = "Domani pioverà."
        self.assertEqual(_Finto([])._verifica_azioni(t), t)


class Origine(unittest.TestCase):
    def test_origini(self):
        self.assertEqual(modelli.origine("qwen3:8b"), "Alibaba (Cina)")
        self.assertEqual(modelli.origine("gemma3:4b"), "Google (USA)")
        self.assertEqual(modelli.origine("sconosciuto:1b"), "origine non nota")

    def test_catalogo_ha_origine(self):
        self.assertTrue(all(m.get("origine") for m in modelli.CATALOGO))


class ServiziEsterni(unittest.TestCase):
    def test_chiave_propria_ha_la_precedenza(self):
        import os
        from alisai import cloud
        os.environ["CLOUD_API_KEY"], os.environ["GROQ_API_KEY"] = "generica", "propria"
        try:
            self.assertEqual(cloud.chiave_per("groq"), "propria")
            self.assertEqual(cloud.chiave_per("openai"), "generica" if not os.environ.get("OPENAI_API_KEY") else os.environ["OPENAI_API_KEY"])
        finally:
            os.environ.pop("CLOUD_API_KEY", None)
            os.environ.pop("GROQ_API_KEY", None)

    def test_cli_senza_programma(self):
        from alisai import cloud
        c = cloud.CLIEsterna("cli_altro", "programma_che_non_esiste_xyz {prompt}")
        self.assertFalse(c.disponibile)
        self.assertIn("non è installato", c.stato())

    def test_preset_e_servizi(self):
        from alisai import cloud
        self.assertIn("antigravity_cli", cloud.CLI_PRESET)
        self.assertTrue({"mistral", "deepseek", "xai", "groq"} <= set(cloud.PROVIDERS))


class CanaliDiritti(unittest.TestCase):
    def test_voci_canali_presenti(self):
        from alisai import impostazioni
        d = impostazioni.leggi({})
        canali = next(s for s in d["sezioni"] if s["nome"] == "Canali")["voci"]
        chiavi = {v["k"] for v in canali}
        for k in ("discord.perm_info", "discord.perm_raggiungi", "discord.perm_sposta", "discord.perm_silenzia",
                  "discord.perm_scrivi", "discord.perm_pulisci", "discord.perm_canali", "discord.perm_file",
                  "discord.perm_casa", "discord.perm_pc", "discord.conferma_sempre",
                  "telegram.attivo", "telegram.voce", "telegram.avvisi",
                  "telegram.perm_file", "telegram.perm_casa", "telegram.perm_pc"):
            self.assertIn(k, chiavi)

    def test_blocchi_canale_brain(self):
        class _Cfg(dict):
            def get_path(self, k, default=None):
                return self.get(k, default)
        b = type("B", (), {
            "memory": type("M", (), {"tl": type("TL", (), {"canale": "discord"})()})(),
            "cfg": _Cfg({"discord.perm_casa": False, "discord.perm_pc": False, "discord.perm_file": True}),
            "_blocchi_canale": Brain._blocchi_canale,
        })()
        v = b._blocchi_canale()
        self.assertIn("casa", v)
        self.assertIn("pc", v)
        self.assertNotIn("archivio", v)


if __name__ == "__main__":
    unittest.main()
