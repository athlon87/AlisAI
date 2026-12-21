import base64
import re
import threading
import unittest
from unittest import mock

from alisai import videocamera as v

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 2000 + b"\xff\xd9"
B64 = base64.b64encode(JPEG).decode()
PULISCI = re.compile(r"(?s)\[(?:(?:Documento|Foto) allegat[oa]|Videocamera dal vivo).*?(?:\[fine documento\]|\)\n)\s*")


class TestFrame(unittest.TestCase):
    def test_senza_immagine(self):
        self.assertEqual(v.frame_da_messaggio({"type": "audio", "data": "xx"}), (None, ""))

    def test_valida(self):
        a, err = v.frame_da_messaggio({"immagine": {"mime": "image/jpeg", "data": B64}})
        self.assertEqual(err, "")
        self.assertEqual(a, {"tipo": "immagine", "nome": "videocamera.jpg", "mime": "image/jpeg", "b64": B64, "path": "", "live": True})

    def test_data_url_e_jpg(self):
        a, err = v.frame_da_messaggio({"immagine": {"mime": "image/jpg", "data": "data:image/jpeg;base64," + B64}})
        self.assertEqual((a["mime"], a["b64"], err), ("image/jpeg", B64, ""))

    def test_mime_non_immagine(self):
        self.assertEqual(v.frame_da_messaggio({"immagine": {"mime": "application/pdf", "data": B64}}), (None, "tipo non ammesso"))

    def test_troppo_grande(self):
        grande = base64.b64encode(b"\xff" * (v.MAX_BYTES + 1)).decode()
        self.assertEqual(v.frame_da_messaggio({"immagine": {"mime": "image/jpeg", "data": grande}}), (None, "immagine troppo grande"))

    def test_base64_rotto(self):
        self.assertEqual(v.frame_da_messaggio({"immagine": {"mime": "image/png", "data": "@@@"}})[1], "base64 non valido")

    def test_non_dict(self):
        self.assertEqual(v.frame_da_messaggio({"immagine": "abc"}), (None, "formato non valido"))

    def test_testo_per_modello_si_ripulisce(self):
        for d in ("Vedo una tazza rossa (piena)\ncon scritto «CAFFÈ».", ""):
            t = v.testo_per_modello(d) + "che cos'è?"
            self.assertTrue(t.startswith(v.INIZIO))
            self.assertEqual(PULISCI.sub("", t), "che cos'è?")


class TestCore(unittest.TestCase):
    def test_frame_live(self):
        from alisai.core import Core
        c = mock.Mock(kind="web")
        self.assertIsNone(Core._frame_live(None, c, {"type": "text", "text": "ciao"}))
        ok = Core._frame_live(None, c, {"type": "audio", "immagine": {"mime": "image/jpeg", "data": B64}})
        self.assertTrue(ok[0]["live"] and ok[0]["b64"] == B64)
        brutto = Core._frame_live(None, c, {"type": "audio", "immagine": {"mime": "text/plain", "data": B64}})
        self.assertEqual((brutto[0]["b64"], brutto[0]["errore"]), ("", "tipo non ammesso"))


class Risp:
    def __init__(self, j, code=200):
        self._j, self.status_code, self.ok = j, code, code == 200

    def json(self):
        return self._j


class TestVisioneLive(unittest.TestCase):
    def _brain(self, backends=()):
        from alisai import brain as br
        b = br.Brain.__new__(br.Brain)
        b.cfg = mock.Mock()
        b.cfg.get = lambda k, d=None: {"ollama_server_url": "http://srv:11434", "visione_modello": "gemma3:4b"} if k == "cervello" else d
        b._backends = list(backends)
        b._tl = threading.local()
        b._ka = lambda x: "24h"
        br.Brain._VISIONE_CAP.clear()
        return b, br

    def test_usa_il_modello_caricato_con_il_suo_contesto(self):
        b, br = self._brain()
        inviati = []

        def post(url, json=None, timeout=None):
            if url.endswith("/api/show"):
                return Risp({"capabilities": ["completion", "vision"] if json["model"] == "gemma4:26b" else ["completion"]})
            inviati.append(json)
            return Risp({"message": {"content": "Vedo una tazza rossa."}})
        with mock.patch.object(br.requests, "get", return_value=Risp({"models": [
                {"model": "qwen3:8b", "context_length": 8192}, {"model": "gemma4:26b", "context_length": 12288}]})), \
                mock.patch.object(br.requests, "post", side_effect=post):
            self.assertEqual(b._vedi_live({"b64": B64}, "cosa vedi?", lambda s: None), "Vedo una tazza rossa.")
        self.assertEqual(inviati[0]["model"], "gemma4:26b")
        self.assertEqual(inviati[0]["options"]["num_ctx"], 12288)
        self.assertEqual(inviati[0]["messages"][0]["images"], [B64])

    def test_ripiego_e_errore_senza_claude(self):
        b, br = self._brain()
        with mock.patch.object(br.requests, "get", side_effect=OSError("giù")), \
                mock.patch.object(br.requests, "post", side_effect=OSError("giù")):
            self.assertEqual(b._vedi_live({"b64": B64}, "", lambda s: None), "")
        self.assertEqual(b._tl.visione_live["modello"], "gemma3:4b")


class TestFotoAllegate(unittest.TestCase):
    def _prova(self, scelto, installati, con_visione=("grande:12b",)):
        from alisai import brain as br
        x = br.OllamaHTTP("server", "http://srv:11434", "grande:12b", False, num_ctx=12288)
        x.opzioni_fisse = lambda: {"num_batch": 256}
        b = br.Brain.__new__(br.Brain)
        b.cfg = mock.Mock()
        b.cfg.get = lambda k, d=None: {"ollama_server_url": "http://srv:11434", "ollama_cpu_url": "http://cpu:11435", "visione_modello": scelto} if k == "cervello" else d
        b._backends, b._tl, b._ka = [x], threading.local(), lambda x: "24h"
        br.Brain._VISIONE_CAP.clear()
        usati = []

        def post(url, json=None, timeout=None):
            if url.endswith("/api/show"):
                return Risp({"capabilities": ["vision"] if json["model"] in con_visione else []})
            if json["model"] not in installati:
                return Risp({}, 404)
            usati.append((url, json))
            return Risp({"message": {"content": "Un gatto."}})
        with mock.patch.object(br.requests, "post", side_effect=post):
            return b._vedi_locale([{"nome": "f.jpg", "b64": B64}], "cosa vedi?", lambda s: None), usati

    def test_guarda_il_modello_principale_senza_ricaricarlo(self):
        testo, usati = self._prova("", {"grande:12b"})
        self.assertIn("Un gatto.", testo)
        self.assertEqual([(u, j["model"], j["keep_alive"], j["options"]["num_ctx"], j["options"]["num_batch"]) for u, j in usati],
                         [("http://srv:11434/api/chat", "grande:12b", "24h", 12288, 256)])

    def test_scelta_esplicita_e_ripieghi(self):
        self.assertEqual(self._prova("occhi:4b", {"occhi:4b", "grande:12b"})[1][0][1]["model"], "occhi:4b")
        self.assertEqual(self._prova("occhi:4b", {"grande:12b"})[1][0][1]["model"], "grande:12b")    # quello scelto non c'è più
        self.assertEqual(self._prova("", {"gemma3:4b", "grande:12b"}, ())[1][0][1]["model"], "gemma3:4b")   # il principale non vede
        self.assertEqual(self._prova("", set())[0], "")


class TestRicordi(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from alisai.memory import Memory
        self.dir = tempfile.mkdtemp()
        self.m = Memory(os.path.join(self.dir, "m.db"))

    def test_separa_ricordo(self):
        self.assertEqual(v.separa_ricordo("Sono le chiavi di casa.\n\nRICORDO: le chiavi sono sul mobile dell'ingresso"),
                         ("Sono le chiavi di casa.", "le chiavi sono sul mobile dell'ingresso"))
        self.assertEqual(v.separa_ricordo("Vedo una tazza.\n**RICORDO:** niente"), ("Vedo una tazza.", ""))
        self.assertEqual(v.separa_ricordo("Vedo una tazza."), ("Vedo una tazza.", ""))

    def test_niente_dati_sensibili(self):
        for r in ("la password del wifi è pippo123", "carta 4111 1111 1111 1111 sul tavolo", "la targa è AB123CD",
                  "codice fiscale RSSMRA80A01H501U"):
            self.assertFalse(v.ricordo_ammesso(r), r)
        self.assertTrue(v.ricordo_ammesso("le chiavi sono sul mobile dell'ingresso"))

    def test_salva_richiama_dimentica_per_persona(self):
        a = v.salva(self.m, "le chiavi sono sul mobile dell'ingresso", "anna")
        v.salva(self.m, "la pianta di basilico ha le foglie gialle", "anna")
        v.salva(self.m, "il telecomando è sul divano", "bruno")
        self.assertIsNone(v.salva(self.m, "la password è 1234", "anna"))
        self.assertTrue(a)
        ctx = v.per_richiamo(self.m, "cosa ti ho fatto vedere oggi?", "anna")
        self.assertIn("chiavi", ctx)
        self.assertIn("basilico", ctx)
        self.assertNotIn("telecomando", ctx)
        self.assertEqual(PULISCI.sub("", ctx + "cosa ti ho fatto vedere oggi?"), "cosa ti ho fatto vedere oggi?")
        self.assertEqual(v.per_richiamo(self.m, "che tempo fa?", "anna"), "")
        self.assertTrue(v.vuole_dimenticare("non ricordarlo", False, self.m, "anna"))     # ricordo salvato da poco
        self.assertTrue(v.vuole_dimenticare("dimentica quello che ti ho fatto vedere", False))
        self.assertFalse(v.vuole_dimenticare("non ricordarlo", False, self.m, "carla"))   # niente di recente: se ne occupa la memoria normale
        self.assertFalse(v.vuole_dimenticare("ricordati di comprare il latte", True))
        self.assertEqual(v.dimentica(self.m, "anna"), 2)
        self.assertEqual(len(v.ultimi(self.m, "bruno")), 1)
        self.assertEqual(v.ultimi(self.m, "anna"), [])

    def test_storia(self):
        s = v.storia([{"role": "assistant", "content": "ciao"}, {"role": "user", "content": "che cos'è? [videocamera]"},
                      {"role": "assistant", "content": "Una tazza."}])
        self.assertEqual(s, [{"role": "user", "content": "che cos'è? (inquadratura di prima)"}, {"role": "assistant", "content": "Una tazza."}])


class TestRispostaDiretta(TestVisioneLive):
    def test_una_chiamata_con_immagine_storia_e_ricordo(self):
        b, br = self._brain()
        b._tl.stats = {}
        inviati = []

        def post(url, json=None, timeout=None):
            if url.endswith("/api/show"):
                return Risp({"capabilities": ["completion", "vision"]})
            inviati.append(json)
            return Risp({"message": {"content": "È un basilico, ha poca acqua.\nRICORDO: il basilico in cucina ha le foglie gialle"},
                         "prompt_eval_count": 900, "eval_count": 30})
        with mock.patch.object(br.requests, "get", return_value=Risp({"models": [{"model": "gemma4:12b", "context_length": 12288}]})), \
                mock.patch.object(br.requests, "post", side_effect=post):
            r = b._rispondi_live({"b64": B64}, [{"role": "user", "content": "e questo? [videocamera]"}, {"role": "assistant", "content": "Una pianta."}],
                                 "che pianta è?", lambda s: None)
        self.assertEqual(r, "È un basilico, ha poca acqua.")
        self.assertEqual(b._tl.visto_ricordo, "il basilico in cucina ha le foglie gialle")
        j = inviati[0]
        self.assertEqual((j["model"], j["options"]["num_ctx"], j["think"]), ("gemma4:12b", 12288, False))
        self.assertNotIn("tools", j)
        self.assertEqual(j["messages"][-1]["images"], [B64])
        self.assertTrue(j["messages"][-1]["content"].startswith("che pianta è?"))
        self.assertEqual([m["role"] for m in j["messages"]], ["system", "user", "assistant", "user"])

    def test_senza_ricordo_e_senza_modello(self):
        b, br = self._brain()
        b._tl.stats = {}
        with mock.patch.object(br.requests, "get", return_value=Risp({"models": []})), \
                mock.patch.object(br.requests, "post", return_value=Risp({"capabilities": []})):
            self.assertIsNone(b._rispondi_live({"b64": B64}, [], "cosa vedi?", lambda s: None))


if __name__ == "__main__":
    unittest.main()


class TestRicordiPuliti(unittest.TestCase):
    def test_aspetto_persone_scartato(self):
        self.assertFalse(v.ricordo_ammesso("l'utente è un uomo con barba e occhiali"))
        self.assertFalse(v.ricordo_ammesso("una ragazza con i capelli biondi davanti alla porta"))
        self.assertTrue(v.ricordo_ammesso("gli occhiali da sole sono sul mobile dell'ingresso"))
        self.assertTrue(v.ricordo_ammesso("la caldaia ha una pressione bassa, 0,8 bar"))
        self.assertTrue(v.ricordo_ammesso("una persona ha lasciato un pacco davanti al cancello"))

    def test_meta_scartato(self):
        self.assertFalse(v.ricordo_ammesso("l'avatar dell'assistente è una ragazza bionda su uno schermo"))
        self.assertFalse(v.ricordo_ammesso("l'utente ha riconosciuto la mia immagine anime sullo schermo"))

    def test_doppione_e_tetto_di_sessione(self):
        import time as _t
        righe = [{"id": 2, "testo": "Visto con la videocamera il 15/12/2026 alle 03:27: avatar in stile anime con capelli biondi e vestito blu",
                  "creato": _t.time() - 30}]
        with mock.patch.object(v, "ultimi", return_value=righe):
            self.assertTrue(v.gia_visto(None, "personaggio in stile anime con capelli biondi e vestito blu"))
            self.assertFalse(v.gia_visto(None, "il filtro della lavatrice è sotto lo sportello in basso a destra"))
        tante = [{"id": i, "testo": f"cosa {i}", "creato": _t.time() - i} for i in range(v.MAX_SESSIONE)]
        with mock.patch.object(v, "ultimi", return_value=tante):
            self.assertTrue(v.gia_visto(None, "qualcosa di nuovo davvero"))

    def test_info_frame(self):
        jpeg = (b"\xff\xd8" + b"\xff\xe0\x00\x10" + b"\x00" * 14 + b"\xff\xc0\x00\x11\x08" + (720).to_bytes(2, "big")
                + (1280).to_bytes(2, "big") + b"\x00" * 12 + b"\xff\xd9")
        self.assertEqual(v.info_frame({"b64": base64.b64encode(jpeg).decode(), "mime": "image/jpeg"}), "1280x720 JPEG, 0 KB")
        self.assertEqual(v.info_frame({"b64": "", "mime": "image/jpeg"}), "vuoto")
