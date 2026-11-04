"""Prove del servizio di log (D-19, D-13, D-15), con testi inventati e file temporanei: niente rete, niente invii, dati/ non si tocca.
Dalla radice del progetto: .venv\\Scripts\\python.exe -m unittest tests.test_diario
"""
import json
import logging
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from alisai import diario, notte, palestra, privacy, salute, segnala
from alisai.brain import Brain

SEGRETO = "ritirare la ricetta di Zebedeo in farmacia"     # inventato


class _Cfg:
    def __init__(self, consenso="crash"):
        self.consenso = consenso

    def get_path(self, chiave, default=None):
        return {"segnala.consenso": self.consenso, "segnala.url": "http://esempio.invalid", "segnala.chiave": "x"}.get(chiave, default)


class _Core:
    standalone = True
    sonno = False

    def __init__(self, consenso="crash"):
        self.cfg = _Cfg(consenso)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = Path(self.dir.name)
        self.addCleanup(self.dir.cleanup)
        for obj, nome, valore in ((diario, "FILE", d / "diario.jsonl"), (diario, "FILE_CONTI", d / "diario_conti.json"), (diario, "_conti", None),
                                  (diario, "_conti_salvati", [0.0, False]), (diario, "_core", None), (palestra, "FILE", d / "palestra.json"),
                                  (notte, "FILE", d / "notte.json"), (segnala, "ID_FILE", d / "id.txt"), (segnala, "STATO", d / "segnala.json")):
            pat = mock.patch.object(obj, nome, valore)
            pat.start()
            self.addCleanup(pat.stop)
        diario._eventi.clear()
        diario._per_chiave.clear()
        self.addCleanup(diario._eventi.clear)
        self.addCleanup(diario._per_chiave.clear)
        palestra._cache.update(t=0.0, d=None)
        salute._risorse.update(t=0.0, d=None)
        pat = mock.patch.object(salute, "stato", return_value=[])
        pat.start()
        self.addCleanup(pat.stop)

    def avviso(self, testo):
        h = diario._Handler()
        h.emit(logging.LogRecord("alisai.core", logging.WARNING, __file__, 1, "AVVISO: %s", (testo,), None))


class Promemoria(Base):
    def test_non_e_grave_e_il_testo_non_resta(self):
        t = diario.traduci("alisai.core", f"AVVISO: Promemoria: {SEGRETO}")
        self.assertEqual(t["gr"], "info")
        self.assertEqual(t["tipo"], "avviso.promemoria")
        self.assertNotIn("Zebedeo", json.dumps(t, ensure_ascii=False))

    def test_non_si_traveste_da_guasto(self):
        for finto in ("Disco 3 in stato DISK_DSBL!", "L'array non è avviato", "Il container x si è fermato"):
            self.assertEqual(diario.traduci("alisai.core", f"AVVISO: Promemoria: {finto}")["gr"], "info", finto)

    def test_niente_su_disco_ne_nel_pacchetto_ne_invio(self):
        core = _Core("auto")
        diario._core = core
        with mock.patch.object(segnala, "invia") as invia, mock.patch.object(segnala, "_ultimo_auto", [0.0]):
            self.avviso(f"Promemoria: {SEGRETO}")
            time.sleep(0.05)
        invia.assert_not_called()
        self.assertEqual(diario.eventi()["eventi"][0]["gr"], "info")
        p = json.dumps(segnala.pacchetto(core), ensure_ascii=False)
        self.assertNotIn("Zebedeo", p)
        self.assertNotIn("ricetta", p)
        self.assertNotIn("promemoria", p.lower())   # né il testo né il conteggio
        self.assertNotIn("Zebedeo", diario.FILE.read_text(encoding="utf-8"))
        diario._conti_salva(True)
        self.assertNotIn("Zebedeo", diario.FILE_CONTI.read_text(encoding="utf-8"))

    def test_si_vede_nello_storico_locale(self):
        self.avviso(f"Promemoria: {SEGRETO}")
        self.avviso("Promemoria: un altro")
        s = diario.storico()
        self.assertEqual(s["ore"][-1]["n"]["avviso.promemoria"], 2)


class Generi(Base):
    def test_gravita_per_genere(self):
        for testo, attesa, tipo in (("Disco 1 in stato DISK_DSBL!", "grave", "disco_stato"), ("Il disco 1 è a 60 gradi.", "attenzione", "disco_temp"),
                                    ("Il disco 1 ha 3 errori.", "errore", "disco_errori"), ("L'array del server non è avviato (stato X).", "grave", "array"),
                                    ("Il container pippo si è fermato.", "attenzione", "container"), ("Unraid: SMART – pending ECC", "errore", "server_dischi"),
                                    ("Unraid: aggiornamento – nuovo", "attenzione", "server_notifica"), ("Home Assistant ha trovato un dispositivo nuovo: lampada.", "info", "ha_dispositivo"),
                                    ("⛈ Allerta meteo per Zebedeo", "info", "sentinella"), ("Server: Il disco è pieno.", "info", "rilancio"), ("Testo mai visto di Zebedeo", "attenzione", "altro")):
            t = diario.traduci("alisai.core", "AVVISO: " + testo)
            self.assertEqual((t["gr"], t["tipo"]), (attesa, "avviso." + tipo), testo)
            self.assertNotIn("Zebedeo", t["cosa"])
            self.assertNotIn("pippo", t["cosa"])

    def test_solo_i_guasti_veri_mandano_in_automatico(self):
        core = _Core("crash")
        diario._core = core
        with mock.patch.object(segnala, "evento") as ev:
            self.avviso("Home Assistant ha trovato un dispositivo nuovo: lampada.")
            self.avviso("Il container x si è fermato.")
            ev.assert_not_called()
            self.avviso("Disco 1 in stato DISK_DSBL!")
            ev.assert_called_once()


class VecchiEventi(Base):
    def test_vengono_risanati_anche_su_disco(self):
        vecchio = {"id": "abc", "t": time.time(), "ultima": time.time(), "n": 1, "gr": "grave", "comp": "Server", "cosa": f"Promemoria: {SEGRETO}",
                   "perche": diario._PERCHE_VECCHIO, "rimedio": "x", "tec": "", "k": f"Server|Promemoria: {SEGRETO}"}
        altro = {"id": "def", "t": time.time(), "ultima": time.time(), "n": 2, "gr": "errore", "comp": "Voce", "cosa": "La voce non ha funzionato.", "perche": "p", "rimedio": "r", "tec": "", "k": "Voce|x"}
        righe = "\n".join(json.dumps(x, ensure_ascii=False) for x in (vecchio, altro, {"id": "def", "n": 5, "ultima": time.time()})) + "\n"
        diario.FILE.write_text(righe, encoding="utf-8")
        backup = diario.FILE.with_suffix(".jsonl.1")
        backup.write_text(righe, encoding="utf-8")
        ev = {e["id"]: e for e in diario.eventi()["eventi"]}
        self.assertEqual(ev["abc"]["gr"], "info")
        self.assertEqual(ev["def"]["n"], 5)
        for f in (diario.FILE, backup):
            self.assertNotIn("Zebedeo", f.read_text(encoding="utf-8"))
        p = json.dumps(segnala.pacchetto(_Core()), ensure_ascii=False)
        self.assertNotIn("Zebedeo", p)


class Pacchetto(Base):
    def test_messaggio_ignoto_esce_solo_come_tipo(self):
        """D-20: il testo di un messaggio non riconosciuto può contenere nomi non dichiarati."""
        testo = "Errore parlando con Marco Rossi del contratto di Via Roma"
        t = diario.traduci("alisai.core", testo, logging.WARNING)
        self.assertEqual(t["tipo"], "ignoto.server")
        diario.registra(t["comp"], t["gr"], t["cosa"], t["perche"], t["rimedio"], tipo=t["tipo"], noto=t["noto"])
        with mock.patch.object(salute, "stato", return_value=[{"id": "ollama_server", "stato": "attenzione", "motivo": "Risponde, ma il modello «di Marco Rossi» non è installato."}]):
            p = segnala.pacchetto(_Core(), commento="")
        e = p["eventi"][0]
        self.assertEqual((e["tipo"], e["cosa"], e["perche"]), ("ignoto.server", diario.COSA_IGNOTO, ""))
        d = json.dumps(p, ensure_ascii=False)
        for parola in ("Marco", "Rossi", "contratto", "Roma"):
            self.assertNotIn(parola, d)
        self.assertEqual(p["salute"], [{"id": "ollama_server", "stato": "attenzione"}])

    def test_evento_vecchio_senza_noto_non_porta_testo(self):
        e = {"gr": "errore", "comp": "Server", "cosa": "Lite con Marco Rossi", "perche": "Marco", "tec": "", "n": 1, "ultima": 1.0}
        self.assertNotIn("Marco", json.dumps(diario.per_pacchetto(e), ensure_ascii=False))

    def test_frase_del_programma_resta(self):
        t = diario.traduci("alisai.voice", "whisper non carica")
        diario.registra(t["comp"], t["gr"], t["cosa"], t["perche"], t["rimedio"], tipo=t["tipo"], noto=True)
        self.assertEqual(diario.per_pacchetto(diario.eventi()["eventi"][0])["cosa"], t["cosa"])

    def test_evento_di_salute_senza_frase(self):
        e = {"gr": "attenzione", "comp": "Ollama server", "tipo": "salute.ollama_server.attenzione", "noto": True, "cosa": "Risponde, ma il modello «Marco» manca",
             "perche": "Controllo", "tec": "", "n": 1, "ultima": 1.0}
        self.assertNotIn("Marco", json.dumps(diario.per_pacchetto(e), ensure_ascii=False))

    def test_dettaglio_tecnico_senza_messaggio(self):
        tec = f"ValueError: {SEGRETO}\n  core.py:12 in alert\n  contratto_di_Marco.py:3 in leggi\n  riga estranea {SEGRETO}"
        self.assertEqual(diario._tec_ridotto(tec), "ValueError\n  core.py:12 in alert")
        self.assertEqual(diario._tec_ridotto("Marco Rossi ha scritto"), "?")

    def test_modalita_e_scheda_solo_valori_attesi(self):
        core = _Core()
        with mock.patch.object(core.cfg, "get_path", return_value="Marco Rossi"), mock.patch.object(segnala, "_cfg", return_value=""):
            self.assertEqual(segnala.pacchetto(core)["modalita"], "")
        self.assertEqual(salute._scheda({"gpu": "Marco Rossi"}, "pc collegato")["nome"], "Scheda video")
        self.assertEqual(salute._scheda({"gpu": "NVIDIA GeForce RTX 4070 Ti"}, "questo computer")["nome"], "NVIDIA GeForce RTX 4070 Ti")

    def test_auto_correzione_non_cita_la_risposta(self):
        t = diario.traduci("alisai.brain", f"auto-correzione loop attiva su server (1050 Ti) (risposta scartata: '{SEGRETO}')")
        self.assertNotIn("Zebedeo", json.dumps(t, ensure_ascii=False))
        self.assertTrue(t["noto"])

    def test_diagnostica_senza_testi_liberi(self):
        palestra.FILE.write_text(json.dumps({"corse": [{"t": 100, "passate": 34, "totale": 35, "completa": True, "durata_s": 60, "modello": "",
                                                        "falliti": [{"id": "colore", "risposta": SEGRETO, "motivi": [SEGRETO]}, {"id": "brutto id " + SEGRETO}, {"id": "Marco"}]}]}), encoding="utf-8")
        notte.FILE.write_text(json.dumps({"ultimo": "2026-11-05", "t": 5, "esito": SEGRETO,
                                          "testo": f"🏋️ Palestra: 34/35 prove superate\n🧠 Rebrain: applicate da sola 2 cose; 1 da decidere\n   • {SEGRETO}"}), encoding="utf-8")
        d = salute.diagnostica(_Core())
        self.assertNotIn("Zebedeo", json.dumps(d, ensure_ascii=False))
        self.assertEqual(d["esiti"]["palestra"]["falliti"], ["colore"])
        self.assertEqual(d["esiti"]["notte"]["palestra"], {"passate": 34, "totale": 35})
        self.assertEqual(d["esiti"]["notte"]["rebrain"], {"applicate": 2, "scartate": 0, "da_decidere": 1})
        self.assertIn("ram", d["risorse"])

    def test_senza_nvidia_smi_e_senza_psutil(self):
        with mock.patch.object(salute.shutil, "which", return_value=None):
            self.assertEqual(salute._gpu(_Core()), [])
        with mock.patch.dict("sys.modules", {"psutil": None}), mock.patch("builtins.open", side_effect=OSError):
            self.assertIsNone(salute._ram())


class Storico(Base):
    def test_rotazione_e_tetto(self):
        ora = time.time()
        diario._conta("voce.x", "attenzione", "Voce", "x", ora - 3 * 86400)
        diario._conta("rete.y", "errore", "Rete", "y", ora - 40 * 86400)
        diario._conta("voce.x", "attenzione", "Voce", "x", ora)
        diario._conti_salva(True)
        d = json.loads(diario.FILE_CONTI.read_text(encoding="utf-8"))
        self.assertEqual(sum(b.get("voce.x", 0) for b in d["giorni"].values()), 2)
        self.assertNotIn("rete.y", d["tipi"])
        self.assertLessEqual(len(d["ore"]), diario.ORE_TENUTE + 1)
        with mock.patch.object(diario, "TETTO_CONTI", 300):
            for i in range(30):
                diario._conta(f"tipo.t{i}", "info", "Server", "n", ora - i * 3600)
            diario._conti_salva(True)
            self.assertLessEqual(diario.FILE_CONTI.stat().st_size, 300)

    def test_tipi_oltre_il_tetto_finiscono_in_altri(self):
        ora = time.time()
        for i in range(diario.MAX_TIPI + 5):
            diario._conta(f"tipo.t{i}", "info", "Server", "n", ora)
        s = diario.storico()
        self.assertEqual(s["ore"][-1]["n"]["altri"], 5)


class FinteMaiuscole(unittest.TestCase):
    """D-15: nei ricordi «Server» non è una persona; i nomi veri restano oscurati."""

    def setUp(self):
        pat = mock.patch.object(privacy, "NOMI", [])
        pat.start()
        self.addCleanup(pat.stop)

    def _nomi(self, fatti, famiglia=()):
        finto = type("F", (), {})()
        finto.cfg = {"nome_utente": "Zebedeo", "famiglia": list(famiglia)}
        finto.memory = type("M", (), {"_q": lambda self, *a: [{"testo": t} for t in fatti]})()
        return Brain._nomi_privati(finto)

    def test_server_e_pc_leggibili_nomi_oscurati(self):
        privacy.NOMI[:] = self._nomi(["Melchiorre usa il Server e il PC di casa con Telegram"])
        t = diario.pulisci("attiva su server (1050 Ti) e sul PC per Zebedeo e Melchiorre su Telegram")
        self.assertIn("attiva su server (1050 Ti) e sul PC", t)
        self.assertIn("Telegram", t)
        self.assertNotIn("Zebedeo", t)
        self.assertNotIn("Melchiorre", t)
        self.assertIn("[PERSONA_", t)

    def test_nome_dichiarato_vince_sulla_lista(self):
        privacy.NOMI[:] = self._nomi([], famiglia=["Tablet"])
        self.assertNotIn("Tablet", diario.pulisci("Tablet è arrivata"))


if __name__ == "__main__":
    unittest.main()
