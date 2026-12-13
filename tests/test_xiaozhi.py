import unittest

import numpy as np

from alisai import xiaozhi as xz


class TestXiaozhi(unittest.TestCase):
    def test_frase_detta_arriva_alla_trascrizione(self):
        import asyncio
        ricevute = []

        async def prova():
            s = xz._Sessione.__new__(xz._Sessione)
            s.risveglio, s.ha_parlato, s.livelli = False, True, [0.1]
            s.pcm = [np.zeros(xz.RATE_IN, np.float32)]

            async def elabora(audio):
                ricevute.append(len(audio))
            s._elabora = elabora
            await s._fine_frase()
            await asyncio.sleep(0)
        asyncio.run(prova())
        self.assertEqual(ricevute, [xz.RATE_IN])

    def test_bocca_animata_mentre_parla(self):
        import asyncio
        import types
        mandati = []

        async def prova():
            s = xz._Sessione.__new__(xz._Sessione)
            prova_cfg = {"xiaozhi.bocca_animata": True, "xiaozhi.testo_resta_s": 0}
            s.cfg = types.SimpleNamespace(get_path=lambda k, d=None: prova_cfg.get(k, d))
            s.core = types.SimpleNamespace(_voice=lambda: None)
            s.stop_voce, s.versione, s.t_fine_frase = asyncio.Event(), 1, 0.0
            s._sintetizza = lambda _voce, _frase: []

            async def nota(m):
                mandati.append(m.get("emotion") or m.get("state"))

            async def niente():
                pass
            s._json, s._attivo = nota, niente
            await s._dici("Fatto.")
            await s.pulizia   # la scritta viene tolta dopo la voce
        asyncio.run(prova())
        self.assertEqual(mandati, ["happy", "start", "sentence_start", "parla", "happy", "stop", "sentence_start"])

    def test_firmware_alisa_non_tocca_volume_e_luce(self):
        import asyncio
        import types
        for nostro, attesi in ((False, 1), (True, 0)):
            s = xz._Sessione.__new__(xz._Sessione)
            s.cfg = types.SimpleNamespace(get_path=lambda k, d=None: nostro if k == "xiaozhi.firmware_alisa" else d)
            s._mcp_id, mandati = 0, []

            async def nota(m):
                mandati.append(m)
            s._json = nota
            asyncio.run(s._comando("self.screen.set_brightness", {"brightness": 5}))
            self.assertEqual(len(mandati), attesi)

    def test_riposo_dopo_la_conversazione(self):
        import types
        s = xz._Sessione.__new__(xz._Sessione)
        s.cfg = types.SimpleNamespace(get_path=lambda _k, d=None: d)
        s.parla, s.t_attivita = False, 100.0
        self.assertFalse(s._da_chiudere(115.0))
        self.assertTrue(s._da_chiudere(121.0))
        s.in_attesa = True
        self.assertFalse(s._da_chiudere(160.0))
        s.in_attesa, s.parla = False, True
        self.assertFalse(s._da_chiudere(999.0))

    def test_un_dispositivo_alla_volta(self):
        import asyncio
        chiusi = []

        def nuovo(nome):
            s = xz._Sessione.__new__(xz._Sessione)
            s.device_id, s.parla, s.nato, s.pcm = nome, False, 0.0, []

            class Ws:
                async def close(self):
                    chiusi.append(nome)
            s.ws = Ws()
            return s

        async def prova():
            xz._Sessione.attive.clear()
            a, b, c = nuovo("a"), nuovo("b"), nuovo("c")
            self.assertTrue(await a._prendi_il_turno())
            a.nato -= 60
            a.parla = True
            self.assertFalse(await b._prendi_il_turno())     # sta parlando: si aspetta
            a.parla = False
            self.assertTrue(await c._prendi_il_turno())      # solo in ascolto: il turno passa
            self.assertEqual((chiusi, xz._Sessione.attive), (["a"], [c]))
            # sentito insieme da due: restano in gara e vince chi ha la voce più forte
            chiusi.clear()
            self.assertTrue(await b._prendi_il_turno())
            self.assertEqual((chiusi, b.gara), ([], [c, b]))
            c.punteggio = 0.05
            b.pcm = [np.full(xz.RATE_IN, 0.2, np.float32)]   # sta ancora registrando, più forte
            self.assertFalse(await c._piu_vicino())
            self.assertTrue(await b._piu_vicino())
            self.assertEqual((chiusi, xz._Sessione.attive), (["c"], [b]))
        try:
            asyncio.run(prova())
        finally:
            xz._Sessione.attive.clear()

    def test_forza_voce(self):
        piano = np.full(xz.RATE_IN, 0.01, np.float32)
        colpo = piano.copy()
        colpo[100:200] = 1.0
        self.assertGreater(xz.forza_voce(piano * 5), xz.forza_voce(colpo) * 3)

    def test_hey_e_ok_alisa(self):
        for frase in ("Hey Alisa, che ore sono?", "Ok Alisa accendi", "OK, Alisa.", "Alisa"):
            self.assertTrue(xz.RX_RISVEGLIO.match(frase), frase)
        self.assertFalse(xz.RX_RISVEGLIO.match("che ore sono Alisa"))

    def test_senza_nome_solo_dopo_una_domanda(self):
        self.assertTrue(xz.aspetta_risposta("Dimmi."))
        self.assertTrue(xz.aspetta_risposta("Vuoi che controlli?"))
        self.assertTrue(xz.aspetta_risposta("Spengo tutto. Rispondi sì o no."))
        self.assertFalse(xz.aspetta_risposta("Sono le dieci."))

    def test_esalta_piu_forte_senza_tagli_e_senza_bassi(self):
        sr = xz.RATE_OUT
        t = np.arange(sr) / sr
        voce = (0.15 * np.sin(2 * np.pi * 1000 * t) * (0.3 + 0.7 * (t > 0.5))).astype(np.float32)
        y = xz.esalta(voce, sr)
        self.assertEqual(len(y), len(voce))
        self.assertLessEqual(float(np.abs(y).max()), 0.76)
        self.assertGreater(float(np.sqrt(np.mean(y * y))), 2 * float(np.sqrt(np.mean(voce * voce))))
        misto = (0.3 * np.sin(2 * np.pi * 60 * t) + 0.1 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
        spettro = np.abs(np.fft.rfft(xz.esalta(misto, sr)))
        self.assertLess(spettro[60], 0.1 * spettro[1000])
        self.assertEqual(float(np.abs(xz.esalta(np.zeros(sr, np.float32), sr)).max()), 0.0)

    def test_token_derivato(self):
        t = xz.token_dispositivo("chiave")
        self.assertEqual(len(t), 40)
        self.assertNotIn("chiave", t)
        self.assertNotEqual(t, xz.token_dispositivo("altra"))

    def test_solo_rete_di_casa(self):
        self.assertTrue(xz.da_rete_di_casa("192.168.1.50", {}))
        self.assertTrue(xz.da_rete_di_casa("127.0.0.1", {}))
        self.assertFalse(xz.da_rete_di_casa("8.8.8.8", {}))
        self.assertFalse(xz.da_rete_di_casa("192.168.1.50", {"x-forwarded-for": "8.8.8.8"}))

    def test_emozioni(self):
        self.assertEqual(xz.emozione("Che bello 😀")[0], "happy")
        self.assertEqual(xz.emozione("Mi dispiace, non posso.")[0], "sad")
        self.assertEqual(xz.emozione("Sono le dieci.")[0], "neutral")
        self.assertEqual(xz.emozione("Vuoi che controlli?")[0], "thinking")
        self.assertNotIn("😀", xz.pulisci_per_voce("Ciao 😀 mondo"))

    def test_frasi(self):
        f = xz.frasi("Prima frase. Seconda frase! Terza?")
        self.assertEqual(len(f), 3)
        self.assertTrue(all(len(x) <= 220 for x in xz.frasi("parola, " * 100)))

    def test_pacchetti_versioni(self):
        for v in (1, 2, 3):
            self.assertEqual(xz.estrai_opus(xz.impacchetta(b"abc123", v), v), b"abc123")

    def test_opus_andata_e_ritorno(self):
        o = xz.Opus()
        t = np.arange(xz.RATE_OUT * 1) / xz.RATE_OUT
        pcm = (np.sin(2 * np.pi * 440 * t) * 12000).astype(np.int16)
        pacchetti = o.codifica(pcm)
        self.assertGreater(len(pacchetti), 10)
        # il decodificatore del dispositivo lavora a 16 kHz: simuliamo il microfono con la stessa onda a 16 kHz
        t16 = np.arange(xz.RATE_IN) / xz.RATE_IN
        # codifica a 16 kHz con un encoder dedicato
        import av
        c = av.CodecContext.create("libopus", "w")
        c.sample_rate, c.layout, c.format, c.bit_rate = 16000, "mono", "s16", 24000
        c.options = {"frame_duration": "60"}
        c.open()
        x = (np.sin(2 * np.pi * 440 * t16) * 12000).astype(np.int16)
        pk = []
        for i in range(0, len(x) - 959, 960):
            fr = av.AudioFrame.from_ndarray(x[i:i + 960].reshape(1, -1), format="s16", layout="mono")
            fr.sample_rate, fr.pts = 16000, i
            pk += [bytes(p) for p in c.encode(fr)]
        dec = np.concatenate([o.decodifica(p) for p in pk if p])
        self.assertGreater(float(np.sqrt(np.mean(dec * dec))), 0.1)


if __name__ == "__main__":
    unittest.main()
