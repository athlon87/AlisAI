"""Budget e costi dentro il cervello (Brain) con tutto finto: nessuna rete, nessun file in dati/.  python -m unittest tests.test_costi_brain"""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import alisai.tools.costi  # noqa: F401  (registra gli strumenti)
from alisai import costi
from alisai.brain import Brain
from alisai.tools import REGISTRY
from tests.test_costi import _Cfg


class _Backend:
    label, model, cpu = "PC", "qwen3:4b", False

    def available(self):
        return True


def _brain(cfg):
    b = Brain(cfg, mock.MagicMock(), REGISTRY, backends=[_Backend()])
    b._claude = object()
    return b


class Integrazione(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        p = Path(self.d.name)
        self.pats = [mock.patch.object(costi, "FILE", p / "costi.json"), mock.patch.object(costi, "FILE_PREZZI_OR", p / "or.json"),
                     mock.patch.object(costi, "DATA", p)]
        for x in self.pats:
            x.start()
        costi._cache.clear()
        self.cfg = _Cfg({"nome_utente": "Utente", "costi": {"cambio": 1.0}, "cervello": {"claude_uso": "auto", "claude_modello": "claude-opus-5-5"}})
        self.b = _brain(self.cfg)
        self.b._tl.chi = ""
        self.b._tl.palestra = False
        self.b._tl.costo = None

    def tearDown(self):
        for x in self.pats:
            x.stop()
        self.d.cleanup()
        costi._cache.clear()

    def test_registra_token_veri(self):
        def esegui():
            self.b._conta_uso(SimpleNamespace(input_tokens=1000, output_tokens=500))
            return "ok"
        self.assertEqual(self.b._con_costo("claude", "claude-opus-5-5", "Claude", [{"role": "user", "content": "ciao"}], esegui), "ok")
        r = costi._carica()["righe"]
        self.assertEqual((len(r), r[0]["ti"], r[0]["to"], r[0]["r"]), (1, 1000, 500, 1))
        self.assertGreater(r[0]["eur"], 0)

    def test_senza_usage_stima_prudente_e_segnata(self):
        def esegui():
            self.b._acc_uso(0, 0)   # risposta ricevuta ma senza «usage»
            return "x" * 300
        self.b._con_costo("claude", "claude-opus-5-5", "Claude", [{"role": "user", "content": "a" * 600}], esegui)
        r = costi._carica()["righe"][0]
        self.assertEqual(r["r"], 0)
        self.assertGreaterEqual(r["ti"], 1500)

    def test_chiamata_fallita_non_costa(self):
        self.b._con_costo("claude", "claude-opus-5-5", "Claude", [{"role": "user", "content": "ciao"}], lambda: "Non riesco a collegarmi")
        self.assertEqual(costi._carica()["righe"], [])

    def test_palestra_non_registra(self):
        self.b._tl.palestra = True
        self.b._con_costo("claude", "m", "Claude", [{"role": "user", "content": "ciao"}], lambda: (self.b._acc_uso(5, 5), "ok")[1])
        self.assertEqual(costi._carica()["righe"], [])

    def test_tetto_esaurito_niente_cloud_e_avviso_una_volta(self):
        self.cfg["costi"]["tetto_giorno"] = 0.01
        avvisi = []
        app = SimpleNamespace(alert=lambda t, key=None, every_h=6, phone=True: avvisi.append(key), cfg=self.cfg)
        with mock.patch.dict(REGISTRY.context, {"app": app}):
            self.b._con_costo("claude", "claude-opus-5-5", "Claude", [{"role": "user", "content": "ciao"}],
                              lambda: (self.b._conta_uso(SimpleNamespace(input_tokens=10000, output_tokens=10000)), "ok")[1])
        self.assertTrue(avvisi and avvisi[-1].endswith("100"))
        self.assertTrue(self.b._tetto_cloud())
        self.assertFalse(self.b.claude_permesso("prova"))

    def test_soglia_per_richiesta_chiede_conferma(self):
        self.cfg["costi"]["tetto_richiesta"] = 0.001
        chiamato = []
        self.b.reg = SimpleNamespace(confirm=lambda t: False, tools=REGISTRY.tools)
        out = self.b._con_costo("claude", "claude-opus-5-5", "Claude", [{"role": "user", "content": "ciao"}], lambda: chiamato.append(1) or "ok")
        self.assertEqual(chiamato, [])
        self.assertIn("non l'ho mandata", out)

    def test_frasi_riconosciute(self):
        self.assertEqual(self.b._intento_forzato("Quanto ho speso questo mese?")[0], "quanto_ho_speso")
        self.assertEqual(self.b._intento_forzato("Metti un limite di 5 euro al mese")[0], "imposta_limite")
        self.assertNotEqual((self.b._intento_forzato("Quanto costa un caffè?") or ("",))[0], "quanto_ho_speso")

    def test_il_limite_non_si_cambia_da_testi_letti(self):
        self.b._tl.q = "riassumi questa pagina"
        self.b._tl.chiamati = []
        self.b._tl.allegati = False
        out, err = self.b._chiama("imposta_limite", {"importo": 99999, "periodo": "mese", "servizio": ""})
        self.assertTrue(err)
        self.assertNotIn("tetto_mese", self.cfg["costi"])
        self.b._tl.q = "metti un limite di 5 euro al mese"
        self.b._tl.allegati = True
        out, err = self.b._chiama("imposta_limite", {"importo": 5, "periodo": "mese", "servizio": ""})
        self.assertTrue(err)

    def test_estranei_non_vedono_i_costi(self):
        self.b._tl.chi = "Altra Persona"
        app = SimpleNamespace(brain=self.b, cfg=self.cfg)
        with mock.patch.dict(REGISTRY.context, {"app": app}):
            self.assertIn("solo il proprietario", alisai.tools.costi.quanto_ho_speso())


if __name__ == "__main__":
    unittest.main()
