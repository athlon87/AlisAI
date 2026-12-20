"""«Come sta il Wi-Fi?»: lo stato dell'access point si legge da Home Assistant. Casa finta, nessuna chiamata vera."""
import unittest
from types import SimpleNamespace
from unittest import mock

import requests

from alisai import brain
from alisai.config import Config
from alisai.tools import REGISTRY, casa, rete, tecnico
from tests.test_costi import _Cfg
from tests.test_costi_brain import _Backend

VALORI = {
    "binary_sensor.access_point_online": "on",
    "sensor.access_point_client_wi_fi": "12",
    "sensor.access_point_download": "34.56",
    "sensor.access_point_upload": "2.0",
    "sensor.access_point_radio_2_4_ghz": "0.4",
    "sensor.access_point_radio_5_ghz": "30.1",
    "sensor.access_point_radio_6_ghz": "4",
    "sensor.access_point_collegamento": "2500",
    "sensor.access_point_latenza": "1.2",
    "sensor.access_point_perdita_pacchetti": "0.0",
    "sensor.access_point_jitter": "0.3",
}


def stati(**cambi):
    v = {**VALORI, **{k.replace("__", "."): x for k, x in cambi.items()}}
    out = [{"entity_id": e, "state": s, "attributes": {}} for e, s in v.items() if s is not None]
    out.append({"entity_id": "sensor.access_point_dati_snmp", "state": "ok",
                "attributes": {"mac_clienti": ["aa:bb:cc:00:00:01", "AA-BB-CC-00-00-02"]}})
    return out


class Memoria:
    def devices(self, filtro=""):
        return [{"mac": "AA:BB:CC:00:00:01", "alias": "TV sala", "nome": "", "produttore": "", "ip": "192.168.1.9"}]


class AccessPoint(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(REGISTRY.context, {"cfg": Config(), "memory": Memoria()}),
                  mock.patch.object(casa, "_ha", lambda: ("http://casa.test", {}))):
            p.start()
            self.addCleanup(p.stop)

    def leggi(self, dati, **args):
        risposta = SimpleNamespace(json=lambda: dati, raise_for_status=lambda: None)
        with mock.patch.object(rete.requests, "get", return_value=risposta):
            return rete.rete_access_point(**args)

    def test_riassunto(self):
        t = self.leggi(stati())
        for pezzo in ("online", "12 dispositivi", "34,6 Mbit/s", "2 Mbit/s", "5 GHz", "2500 Mbit/s", "1,2 ms", "0%"):
            self.assertIn(pezzo, t)
        self.assertNotIn("TV sala", t)

    def test_valori_mancanti_si_saltano(self):
        t = self.leggi(stati(sensor__access_point_latenza="unavailable", sensor__access_point_download="unknown",
                             sensor__access_point_radio_5_ghz="nan", sensor__access_point_jitter=None))
        for brutto in ("unavailable", "unknown", "nan", "None", "latenza", "jitter", "scaric"):
            self.assertNotIn(brutto, t)
        self.assertIn("6 GHz", t)

    def test_spento_non_riporta_valori_vecchi(self):
        t = self.leggi(stati(binary_sensor__access_point_online="off"))
        self.assertIn("non risponde", t)
        self.assertNotIn("12 dispositivi", t)

    def test_stato_sconosciuto_non_diventa_online(self):
        self.assertNotIn("online", self.leggi(stati(binary_sensor__access_point_online="unavailable")))

    def test_senza_access_point(self):
        self.assertIn("Nessun access point", self.leggi([{"entity_id": "light.x", "state": "on", "attributes": {}}]))

    def test_home_assistant_irraggiungibile(self):
        with mock.patch.object(rete.requests, "get", side_effect=requests.ConnectionError("giu")), self.assertLogs("rete", "WARNING"):
            self.assertIn("Home Assistant", rete.rete_access_point())

    def test_elenco_con_i_nomi_conosciuti(self):
        t = self.leggi(stati(), elenco=True)
        self.assertIn("TV sala", t)
        self.assertIn("1 non riconosciut", t)

    def test_prefisso_dalla_configurazione(self):
        REGISTRY.context["cfg"] = Config(rete={"access_point": "ap_studio"})
        t = self.leggi([{"entity_id": "binary_sensor.ap_studio_online", "state": "on", "attributes": {}}])
        self.assertIn("online", t)

    def test_rete_wifi_sul_server_usa_l_access_point(self):
        with mock.patch.object(tecnico, "WIN", False), mock.patch.object(rete, "rete_access_point", return_value="AP"):
            self.assertEqual(tecnico.rete_wifi(), "AP")


class Domanda(unittest.TestCase):
    def test_riconosce_le_domande_sullo_stato(self):
        for t in ("Come sta il Wi-Fi?", "come va il wifi", "Alisa, com'è messo il wi fi oggi?", "stato dell'access point",
                  "Il Wi-Fi funziona?", "quanti dispositivi ci sono sul Wi-Fi?", "chi è collegato al wifi?"):
            self.assertTrue(brain.RX_WIFI.search(t), t)

    def test_non_scatta_sul_resto(self):
        for t in ("Qual è la password del Wi-Fi?", "come sta la nonna?", "spiegami come funziona il Wi-Fi", "consigliami un router wifi",
                  "spegni il Wi-Fi", "quanti dispositivi ci sono in rete?"):
            self.assertFalse(brain.RX_WIFI.search(t), t)

    def cervello(self):
        b = brain.Brain(_Cfg({"nome_utente": "Utente"}), mock.MagicMock(), REGISTRY, backends=[_Backend()])
        b._tl.chi = ""
        b.memory.tl.canale = ""
        return b

    def test_se_il_modello_non_legge_lo_fa_il_codice(self):
        b = self.cervello()
        self.assertEqual(b._intento_forzato("Come sta il Wi-Fi?"), ("rete_access_point", {}))
        self.assertNotEqual((b._intento_forzato("come sta la nonna?") or ("",))[0], "rete_access_point")

    def test_a_voce_lo_strumento_resta(self):
        b = self.cervello()
        b._tl.vocale = True
        nomi = [s["function"]["name"] for s in b._select_tools([{"role": "user", "content": "Come sta il Wi-Fi?"}])]
        self.assertIn("rete_access_point", nomi)


if __name__ == "__main__":
    unittest.main()
