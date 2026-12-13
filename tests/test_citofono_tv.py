"""Citofono sui televisori: suono davanti, fotografia e scritta, spegnimento solo di ciò che era spento. Nessuna casa vera: tutto finto."""
import io
import unittest
import wave
from unittest import mock

import numpy as np

from alisai import citofono_tv as ct


def wav(sr=22050, canali=1, secondi=1.0) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(canali)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.zeros(int(sr * secondi) * canali, np.int16).tobytes())
    return b.getvalue()


class Cfg:
    def __init__(self, **v):
        self.v = v

    def get_path(self, chiave, base=None):
        return self.v.get(chiave, base)


class Risposta:
    def __init__(self, ok=True):
        self.ok, self.status_code = ok, 200 if ok else 500


class Voce:
    def synth_wav(self, testo):
        return wav()


class Core:
    def _voice(self):
        return Voce()


class SensiFinti:
    """Solo ciò che CitofonoTV usa dei sensi."""
    def __init__(self, stati, **cfg):
        self.cfg, self.core, self.stati = Cfg(**cfg), Core(), stati
        self.mandati, self.clip, self.rifiuta_extra, self.m = [], {}, False, {"schermi": {}}

    def _c(self, k, predef=None):
        return True

    def _casse_di(self, dove=""):
        return [e for e in self.stati if any(p.strip() and p.strip() in e for p in dove.split(","))] or list(self.stati)[:1]

    def _base_casse(self):
        return "http://10.0.0.1:8765"

    def _clip(self, dati, est):
        self.clip[len(self.clip)] = dati
        return f"/api/voce_casse/{len(self.clip):032x}.{est}"

    def _play(self, casse, indirizzo, extra=None):
        self.mandati.append((list(casse), indirizzo, extra))
        return Risposta(not (extra and self.rifiuta_extra))

    def _nome(self, e):
        return e.split(".")[1]

    def _ha(self):
        return "http://ha.invalid", "x"


def tv(stato, **attributi):
    return {"state": stato, "attributes": {"device_class": "tv", **attributi}}


class ProveCitofonoTV(unittest.TestCase):
    def nuovo(self, stati, **cfg):
        s = SensiFinti(stati, **cfg)
        c = ct.CitofonoTV(s)
        c.dormi = lambda secondi: None
        c._in_corso = lambda: bool(c._spente or c._accese) and c._spegni_a > 0   # niente fili nelle prove
        return s, c

    def test_din_don_davanti(self):
        for sr, canali in ((22050, 1), (48000, 2), (24000, 1)):
            base = wav(sr, canali)
            unito = ct.con_din_don(base)
            with wave.open(io.BytesIO(unito), "rb") as w:
                self.assertEqual((w.getframerate(), w.getnchannels()), (sr, canali))
            self.assertAlmostEqual(ct.durata(unito) - ct.durata(base), 2.54 + ct.PAUSA_S, delta=0.05)

    def test_formato_strano_resta_com_e(self):
        self.assertEqual(ct.con_din_don(b"non un wav"), b"non un wav")

    def test_due_schermi_con_suono_foto_e_scritta(self):
        s, c = self.nuovo({"media_player.tv_cucina": tv("off"), "media_player.tv_camera": tv("off")}, **{"sensi.citofono_tv": "cucina, camera"})
        with mock.patch.object(ct.threading.Thread, "start", lambda self: None):
            esito = c.annuncia("Hanno suonato al citofono.", True, lambda: b"\xff\xd8foto")
        casse, indirizzo, extra = s.mandati[0]
        self.assertEqual(casse, ["media_player.tv_cucina", "media_player.tv_camera"])
        self.assertTrue(indirizzo.endswith(".wav"))
        self.assertEqual(extra["title"], "Hanno suonato al citofono")
        self.assertTrue(extra["thumb"].endswith(".jpg"))
        self.assertIn("tv_cucina", esito)
        self.assertGreater(ct.durata(list(s.clip.values())[-1]), 3.0)   # campanello + voce

    def test_senza_suono_e_senza_foto(self):
        s, c = self.nuovo({"media_player.tv_cucina": tv("playing")}, **{"sensi.citofono_suono": False, "sensi.citofono_foto": False})
        c.annuncia("Hanno suonato al citofono.", True, lambda: b"\xff\xd8foto")
        self.assertNotIn("thumb", s.mandati[0][2])
        self.assertAlmostEqual(ct.durata(list(s.clip.values())[-1]), 1.0, delta=0.01)

    def test_schermo_che_non_capisce_la_foto_riceve_la_voce(self):
        s, c = self.nuovo({"media_player.tv_cucina": tv("playing")})
        s.rifiuta_extra = True
        self.assertIn("Detto su", c.annuncia("Hanno suonato al citofono.", True, lambda: b"\xff\xd8foto"))
        self.assertIsNone(s.mandati[-1][2])

    def test_spegne_solo_chi_era_spento(self):
        stati = {"media_player.tv_cucina": tv("off"), "media_player.tv_camera": tv("playing", app_name="Film")}
        s, c = self.nuovo(stati, **{"sensi.citofono_tv": "cucina, camera"})
        with mock.patch.object(ct.threading.Thread, "start", lambda self: None):
            c.annuncia("Hanno suonato al citofono.", True)
            stati["media_player.tv_cucina"] = tv("playing", media_content_id="http://10.0.0.1:8765/api/voce_casse/abc.wav")
            stati["media_player.tv_camera"] = tv("idle", app_name="Default Media Receiver")
            c.annuncia("Al citofono: un corriere con un pacco.", False)   # seconda frase: non si rifà il conto di chi era spento
        with mock.patch.object(ct.requests, "post", return_value=Risposta()) as post:
            self.assertEqual(c.spegni_ora(), ["media_player.tv_cucina"])
        self.assertEqual(post.call_args.kwargs["json"], {"entity_id": ["media_player.tv_cucina"]})
        self.assertIn("/media_player/turn_off", post.call_args.args[0])

    def test_non_spegne_se_qualcuno_ha_messo_altro(self):
        stati = {"media_player.tv_cucina": tv("off")}
        s, c = self.nuovo(stati)
        with mock.patch.object(ct.threading.Thread, "start", lambda self: None):
            c.annuncia("Hanno suonato al citofono.", True)
        stati["media_player.tv_cucina"] = tv("playing", app_name="Film", media_content_id="altro")
        with mock.patch.object(ct.requests, "post") as post:
            self.assertEqual(c.spegni_ora(), [])
        post.assert_not_called()

    def test_tv_accesa_torna_dov_era_e_non_si_spegne(self):
        stati = {"media_player.tv_cucina": tv("on", source="HDMI 1")}
        s, c = self.nuovo(stati)
        with mock.patch.object(ct.threading.Thread, "start", lambda self: None):
            c.annuncia("Hanno suonato al citofono.", True)
        stati["media_player.tv_cucina"] = tv("playing", source="Cast", media_content_id="http://10.0.0.1:8765/api/voce_casse/abc.wav")
        with mock.patch.object(ct.requests, "post", return_value=Risposta()) as post:
            self.assertEqual(c.spegni_ora(), [])
        self.assertEqual(post.call_count, 1)
        self.assertIn("/media_player/select_source", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["json"], {"entity_id": "media_player.tv_cucina", "source": "HDMI 1"})

    def test_tv_accesa_senza_ingresso_noto_non_si_tocca(self):
        stati = {"media_player.tv_cucina": tv("playing", app_name="Film")}
        s, c = self.nuovo(stati)
        c.annuncia("Hanno suonato al citofono.", True)
        stati["media_player.tv_cucina"] = tv("idle", app_name="Default Media Receiver")
        with mock.patch.object(ct.requests, "post") as post:
            self.assertEqual(c.spegni_ora(), [])
        post.assert_not_called()

    def test_tv_a_due_voci_si_accende_parla_e_si_rispegne(self):
        stati = {"media_player.tv_suona": {"state": "unavailable", "attributes": {}}, "media_player.tv_comanda": tv("unavailable")}
        s, c = self.nuovo(stati)
        s.m["schermi"] = {"media_player.tv_suona": "media_player.tv_comanda"}
        s._casse_di = lambda dove="": ["media_player.tv_suona"]

        def post(indirizzo, **k):
            if indirizzo.endswith("/turn_on"):   # il televisore si sveglia
                stati["media_player.tv_suona"] = {"state": "idle", "attributes": {}}
                stati["media_player.tv_comanda"] = tv("on", source="Live TV")
            chiamate.append((indirizzo.rsplit("/", 1)[1], k["json"]))
            return Risposta()
        chiamate = []
        with mock.patch.object(ct.requests, "post", post), mock.patch.object(ct.threading.Thread, "start", lambda self: None):
            c.annuncia("Hanno suonato al citofono.", True)
            self.assertEqual(s.mandati[0][0], ["media_player.tv_suona"])
            self.assertEqual(c.spegni_ora(), ["media_player.tv_suona"])
        self.assertEqual(chiamate, [("turn_on", {"entity_id": ["media_player.tv_comanda"]}), ("turn_off", {"entity_id": ["media_player.tv_comanda"]})])

    def test_tv_a_due_voci_che_non_si_sveglia_non_blocca_gli_altri(self):
        stati = {"media_player.tv_suona": {"state": "unavailable", "attributes": {}}, "media_player.tv_comanda": tv("unavailable"),
                 "media_player.cassa": {"state": "idle", "attributes": {"device_class": "speaker"}}}
        s, c = self.nuovo(stati)
        s.m["schermi"] = {"media_player.tv_suona": "media_player.tv_comanda"}
        s._casse_di = lambda dove="": ["media_player.tv_suona", "media_player.cassa"]
        orologio = [0.0]
        c.dormi = lambda secondi: orologio.__setitem__(0, orologio[0] + secondi)
        vero = ct.time.time
        with mock.patch.object(ct.requests, "post", return_value=Risposta()), mock.patch.object(ct.threading.Thread, "start", lambda self: None), \
                mock.patch.object(ct.time, "time", lambda: vero() + orologio[0]):
            c.annuncia("Hanno suonato al citofono.", True)
        self.assertEqual(s.mandati[0][0], ["media_player.cassa"])

    def test_spegnimento_spento_dalle_impostazioni(self):
        s, c = self.nuovo({"media_player.tv_cucina": tv("off")}, **{"sensi.citofono_spegni": False})
        with mock.patch.object(ct.threading.Thread, "start", side_effect=AssertionError("non deve partire")):
            c.annuncia("Hanno suonato al citofono.", True)

    def test_una_cassa_non_si_spegne_mai(self):
        stati = {"media_player.cassa": {"state": "off", "attributes": {"device_class": "speaker"}}}
        s, c = self.nuovo(stati)
        c.annuncia("Hanno suonato al citofono.", True)
        self.assertEqual(c._spente, set())


if __name__ == "__main__":
    unittest.main()
