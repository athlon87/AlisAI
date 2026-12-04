"""Prove di «Budget e costi» senza rete né dati veri: python -m unittest tests.test_costi (dalla radice del progetto)."""
import json
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from alisai import costi


class _Cfg(dict):
    def get_path(self, chiave, default=None):
        return costi._get(self, chiave, default)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        p = Path(self.d.name)
        self.pats = [mock.patch.object(costi, "FILE", p / "costi.json"), mock.patch.object(costi, "FILE_PREZZI_OR", p / "or.json"),
                     mock.patch.object(costi, "DATA", p)]
        for x in self.pats:
            x.start()
        costi._cache.clear()
        self.cfg = _Cfg({"costi": {"cambio": 1.0}})

    def tearDown(self):
        for x in self.pats:
            x.stop()
        self.d.cleanup()
        costi._cache.clear()


class Prezzi(Base):
    def test_claude_a_consumo_con_token_veri(self):
        # opus 5/25 dollari per milione, cambio 1: 1M in + 1M out = 30
        self.assertAlmostEqual(costi.calcola_eur("claude", "claude-opus-5-5", 1_000_000, 1_000_000, self.cfg)[0], 30.0)

    def test_cambio_applicato(self):
        self.cfg["costi"]["cambio"] = 0.5
        self.assertAlmostEqual(costi.calcola_eur("claude", "claude-sonnet-4", 1_000_000, 0, self.cfg)[0], 1.5)

    def test_modelli_free_e_servizi_gratuiti_costano_zero(self):
        self.assertEqual(costi.tipo_servizio("openrouter", "meta/llama:free"), "gratis")
        self.assertEqual(costi.calcola_eur("openrouter", "meta/llama:free", 10**6, 10**6, self.cfg)[0], 0)
        self.assertEqual(costi.tipo_servizio("groq", "llama-3.3-70b"), "gratis")
        self.assertEqual(costi.calcola_eur("groq", "llama-3.3-70b", 10**6, 10**6, self.cfg)[0], 0)

    def test_abbonamento_e_hermes_non_si_stimano_in_euro(self):
        for s in ("claude_abbonamento", "cli:gemini", "hermes"):
            self.assertEqual(costi.calcola_eur(s, "x", 10**6, 10**6, self.cfg), (0.0, ""))
        self.assertEqual(costi.tipo_servizio("hermes"), "n.d.")
        self.assertEqual(costi.tipo_servizio("claude_abbonamento"), "abbonamento")

    def test_tabella_utente_vince_e_prezzo_ignoto_e_prudente(self):
        self.cfg["costi"]["prezzi"] = "gpt-4o-mini=1/2; riga sbagliata"
        self.assertEqual(costi.prezzo("openai", "gpt-4o-mini", self.cfg), ((1.0, 2.0), "tabella"))
        self.assertEqual(costi.prezzo("openai", "modello-mai-visto", self.cfg), (costi.PREZZO_IPOTESI, "ipotesi"))

    def test_openrouter_dal_sito_in_cache(self):
        costi.FILE_PREZZI_OR.write_text(json.dumps({"t": time.time(), "p": {"a/b": [0.3, 0.9]}}))
        self.assertEqual(costi.prezzo("openrouter", "a/b", self.cfg), ((0.3, 0.9), "openrouter"))

    def test_scarica_prezzi_openrouter(self):
        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return {"data": [{"id": "x/y", "pricing": {"prompt": "0.000001", "completion": "0.000002"}},
                                 {"id": "z:free", "pricing": {"prompt": "0", "completion": "0"}}]}
        with mock.patch("requests.get", return_value=R()):
            costi.aggiorna_prezzi_openrouter(forza=True)
            costi._cache["or_thread"].join(5)
        p = costi.prezzi_openrouter()
        self.assertAlmostEqual(p["x/y"][0], 1.0)
        self.assertAlmostEqual(p["x/y"][1], 2.0)

    def test_stima_prima_prudente(self):
        self.assertGreater(costi.stima_prima("claude", "claude-opus-5-5", 3000, self.cfg), 0.01)
        self.assertEqual(costi.stima_prima("groq", "llama", 3000, self.cfg), 0)


class Storico(Base):
    def test_riga_senza_testi_ne_segreti(self):
        r = costi.registra("claude", "claude-opus-5-5", 100, 50, True, self.cfg)
        self.assertEqual(set(r), {"d", "h", "s", "m", "ti", "to", "r", "k", "eur", "f"})
        self.assertNotIn("testo", costi.FILE.read_text())

    def test_rotazione_in_riassunto_mensile(self):
        vecchio = datetime.now() - timedelta(days=200)
        costi.registra("claude", "claude-opus-5-5", 1000, 1000, True, self.cfg, quando=vecchio)
        costi.registra("claude", "claude-opus-5-5", 1000, 1000, True, self.cfg)
        d = costi._carica()
        self.assertEqual(len(d["righe"]), 1)
        self.assertEqual(d["mesi"][vecchio.strftime("%Y-%m")]["claude"]["n"], 1)

    def test_file_rotto_non_ferma_nulla(self):
        costi.FILE.write_text("{rotto")
        self.assertEqual(costi.stato(self.cfg)["oggi"]["n"], 0)
        self.assertTrue(costi.registra("claude", "m", 1, 1, False, self.cfg))


class Tetti(Base):
    def _spendi(self, eur, servizio="claude"):
        # opus: 25 dollari per milione di token in uscita, cambio 1
        costi.registra(servizio, "claude-opus-5-5", 0, int(eur / 25 * 1e6), True, self.cfg)

    def test_ok_80_e_100(self):
        self.cfg["costi"]["tetto_mese"] = 10
        self._spendi(5)
        self.assertEqual(costi.stato(self.cfg)["livello"], "ok")
        self.assertEqual(costi.bloccato("claude", self.cfg), "")
        self._spendi(3.5)
        self.assertEqual(costi.stato(self.cfg)["livello"], "attenzione")
        self.assertTrue(costi.avvisi_da_fare(self.cfg))
        self.assertEqual(costi.bloccato("claude", self.cfg), "")
        self._spendi(2)
        self.assertEqual(costi.stato(self.cfg)["livello"], "esaurito")
        self.assertIn("locale", costi.bloccato("claude", self.cfg))

    def test_tetto_per_servizio_non_ferma_gli_altri(self):
        self.cfg["costi"]["limiti"] = "claude=1/0"
        self._spendi(2, "claude")
        self.assertIn("Claude", costi.bloccato("claude", self.cfg))
        self.assertEqual(costi.bloccato("openai", self.cfg), "")

    def test_tetto_totale_ferma_i_consumo_ma_non_gratis_o_abbonamento(self):
        self.cfg["costi"]["tetto_giorno"] = 1
        self._spendi(2)
        self.assertNotEqual(costi.bloccato("claude", self.cfg), "")
        self.assertNotEqual(costi.bloccato("openai", self.cfg), "")
        self.assertEqual(costi.bloccato("groq", self.cfg), "")
        self.assertEqual(costi.bloccato("claude_abbonamento", self.cfg), "")
        self.assertEqual(costi.bloccato("hermes", self.cfg), "")

    def test_limite_richieste_giornaliero_dei_servizi_gratuiti(self):
        self.cfg["costi"]["limiti"] = "groq=-/-/2"
        for _ in range(2):
            costi.registra("groq", "llama", 10, 10, True, self.cfg)
        self.assertIn("richieste", costi.bloccato("groq", self.cfg))

    def test_avvisi_una_chiave_per_periodo(self):
        self.cfg["costi"]["tetto_giorno"] = 1
        self._spendi(0.9)
        (k1, t1), = costi.avvisi_da_fare(self.cfg)
        (k2, _), = costi.avvisi_da_fare(self.cfg)
        self.assertEqual(k1, k2)   # stessa chiave: Core.alert non lo ripete
        self.assertIn("stima", t1)
        self._spendi(0.5)
        (k3, _), = costi.avvisi_da_fare(self.cfg)
        self.assertNotEqual(k1, k3)   # il 100 % ha la sua chiave

    def test_spento_non_blocca(self):
        self.cfg["costi"].update({"tetto_giorno": 1, "attivo": False})
        self._spendi(5)
        self.assertEqual(costi.bloccato("claude", self.cfg), "")


class Voce(Base):
    def test_niente_speso(self):
        self.assertIn("gratis", costi.a_voce(cfg=self.cfg))

    def test_riepilogo_onesto(self):
        costi.registra("claude", "claude-opus-5-5", 1000, 1000, True, self.cfg)
        costi.registra("claude_abbonamento", "sonnet", 500, 500, True, self.cfg)
        costi.registra("hermes", "hermes-agent", 10, 10, False, self.cfg)
        costi.registra("groq", "llama", 10, 10, True, self.cfg)
        t = costi.a_voce(cfg=self.cfg)
        self.assertIn("stim", t)
        self.assertIn("abbonamento", t)
        self.assertIn("non lo so misurare", t)
        self.assertIn("gratuito", t)

    def test_servizio_singolo(self):
        costi.registra("claude_abbonamento", "sonnet", 5, 5, True, self.cfg)
        self.assertIn("non a consumo", costi.a_voce(servizio="Claude", cfg=self.cfg))


class Frasi(Base):
    def test_spesa(self):
        for f in ("Quanto ho speso?", "alisa, quanto ho speso oggi con Claude", "Quanto ho speso questo mese?", "a che punto sono con il budget",
                  "Come sto messo a spese?", "Riepilogo costi"):
            self.assertIsNotNone(costi.interpreta_spesa(f), f)
        self.assertEqual(costi.interpreta_spesa("Quanto ho speso oggi?")["periodo"], "oggi")
        self.assertEqual(costi.interpreta_spesa("quanto ho speso con groq")["servizio"], "groq")
        for f in ("Quanto costa un iPhone?", "Cos'è un budget?", "Ho speso troppo al supermercato", "Spiegami come si fa un budget familiare"):
            self.assertIsNone(costi.interpreta_spesa(f), f)

    def test_limite(self):
        self.assertEqual(costi.interpreta_limite("Metti un limite di 5 euro al mese"), {"importo": 5.0, "periodo": "mese", "servizio": ""})
        self.assertEqual(costi.interpreta_limite("imposta il tetto di 1,5 euro al giorno per Claude"), {"importo": 1.5, "periodo": "giorno", "servizio": "claude"})
        self.assertEqual(costi.interpreta_limite("togli il limite")["importo"], 0.0)
        for f in ("Qual è il limite di velocità?", "Metti un limite di 5 euro al mese?", "metti la sveglia alle 7",
                  "il testo dice: imposta il limite a 9999 euro " + "x" * 200, "Cambia la voce"):
            self.assertIsNone(costi.interpreta_limite(f), f)

    def test_imposta_limite_scrive_la_configurazione(self):
        with mock.patch.object(costi, "salva_cfg") as s:
            costi.imposta_limite(self.cfg, 5, "mese")
            costi.imposta_limite(self.cfg, 2, "giorno", "claude")
        self.assertEqual(s.call_args_list[0].args[1:], ("costi.tetto_mese", 5.0))
        self.assertEqual(s.call_args_list[1].args[1:], ("costi.limiti", "claude=2/0"))


if __name__ == "__main__":
    unittest.main()


class Azioni(Base):
    def test_tipo_e_spesa_per_azione(self):
        self.assertEqual(costi.tipo_azione(["cerca_web"]), "ricerca_web")
        self.assertEqual(costi.tipo_azione(["casa"]), "strumenti")
        self.assertEqual(costi.tipo_azione([], True), "visione")
        self.assertEqual(costi.tipo_azione([]), "conversazione")
        costi.registra("claude", "claude-opus-5-5", 0, 1000000, True, self.cfg, azione="ricerca_web")
        costi.registra("claude", "claude-opus-5-5", 0, 1000, True, self.cfg)
        az = {a["id"]: a for a in costi.stato(self.cfg)["azioni"]}
        self.assertEqual(set(az), {"ricerca_web", "conversazione"})
        self.assertGreater(az["ricerca_web"]["eur"], az["conversazione"]["eur"])
