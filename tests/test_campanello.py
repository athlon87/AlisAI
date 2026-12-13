import io
import struct
import unittest

import numpy as np

from alisai import campanello as c


class Cfg:
    def __init__(self, **v):
        self.v = v

    def get_path(self, chiave, base=None):
        return self.v.get(chiave.replace(".", "_"), base)


def jpeg(larga=640, alta=480) -> bytes:
    import av
    enc = av.CodecContext.create("mjpeg", "w")
    enc.width, enc.height, enc.pix_fmt = larga, alta, "yuvj420p"
    enc.time_base = __import__("fractions").Fraction(1, 25)
    quadro = av.VideoFrame.from_ndarray(np.full((alta, larga, 3), 128, np.uint8), format="rgb24").reformat(format="yuvj420p")
    return b"".join(bytes(p) for p in list(enc.encode(quadro)) + list(enc.encode(None)))


def wav() -> bytes:
    import wave
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.sin(np.arange(16000) / 5) * 8000).astype(np.int16).tobytes())
    return b.getvalue()


class ProveCampanello(unittest.TestCase):
    def nuovo(self, **v):
        return c.Campanello(None, Cfg(**v), voce_wav=lambda testo: wav())

    def test_senza_scampanellata_non_da_niente(self):
        s = self.nuovo()
        self.assertEqual(s.stato("a"), {})
        self.assertIsNone(s.suono("a", 1))
        self.assertIsNone(s.foto(240))

    def test_uno_parla_gli_altri_suonano(self):
        s = self.nuovo()
        s.suona(jpeg)
        self.assertEqual(s.stato("a")["k"], 1)
        s.chi("Un corriere con un pacco")
        self.assertEqual(s.stato("a")["k"], 2)
        self.assertEqual(s.stato("b")["k"], 1)
        self.assertIn("un corriere", s.stato("b")["testo"])
        solo, parlato = s.suono("b", 1), s.suono("a", 1)
        self.assertTrue(solo.startswith(b"OggS"))
        self.assertGreater(len(parlato), len(solo))
        self.assertTrue(s.suono("a", 2).startswith(b"OggS"))
        self.assertIsNone(s.suono("b", 2))

    def test_foto_pronta_per_lo_schermo(self):
        s = self.nuovo()
        s.suona(jpeg)
        dati = s.foto(240)
        larga, alta = struct.unpack("<HH", dati[:4])
        self.assertEqual((larga, alta), (240, 180))
        self.assertEqual(len(dati), 4 + 240 * 180 * 2)

    def test_scade_e_si_puo_spegnere(self):
        s = self.nuovo()
        s.suona()
        s.nato -= c.DURATA_S + 1
        self.assertEqual(s.stato("a"), {})
        spento = self.nuovo(xiaozhi_citofono=False)
        spento.suona()
        self.assertEqual(spento.stato("a"), {})


if __name__ == "__main__":
    unittest.main()
