import unittest

import numpy as np

from alisai import xiaozhi as xz


class TestXiaozhi(unittest.TestCase):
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
