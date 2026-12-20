"""I dispositivi di casa si trovano come li chiama chi ci abita: nome scelto, dispositivo, pulsante dello stesso dispositivo.
Casa finta: nessun nome vero, nessuna chiamata a Home Assistant."""
import unittest
from unittest import mock

from alisai.tools import REGISTRY, casa

STATI = [
    {"entity_id": "switch.rele_ab12cd34", "state": "off", "attributes": {"friendly_name": "rele-ab12cd34"}},
    {"entity_id": "event.rele_ab12cd34_portoncino", "state": "unknown", "attributes": {"friendly_name": "rele-ab12cd34 Portoncino"}},
    {"entity_id": "button.rele_ab12cd34_riavvia", "state": "unknown", "attributes": {"friendly_name": "rele-ab12cd34 Riavvia"}},
    {"entity_id": "light.cucina_soffitto", "state": "on", "attributes": {"friendly_name": "Cucina soffitto"}},
    {"entity_id": "light.cucina_striscia", "state": "off", "attributes": {"friendly_name": "Cucina striscia"}},
    {"entity_id": "switch.robot_cucina_scelta", "state": "off", "attributes": {"friendly_name": "Robot Cucina"}},
    {"entity_id": "switch.robot_bagno_scelta", "state": "off", "attributes": {"friendly_name": "Robot Bagno"}},
    {"entity_id": "switch.robot_luce", "state": "off", "attributes": {"friendly_name": "Robot Luce"}},
    {"entity_id": "switch.misuratore_cd34", "state": "on", "attributes": {"friendly_name": "misuratore-cd34"}},
]
REGISTRO = ("switch.rele_ab12cd34|d1|rele-ab12cd34|rele-ab12cd34||||Relè Mini\n"
            "event.rele_ab12cd34_portoncino|d1|rele-ab12cd34 Portoncino|rele-ab12cd34||||Relè Mini\n"
            "button.rele_ab12cd34_riavvia|d1|rele-ab12cd34 Riavvia|rele-ab12cd34||||Relè Mini\n"
            "light.cucina_soffitto|d2|Cucina soffitto|Lampada|Cucina|||\n"
            "light.cucina_striscia|d3|Cucina striscia|Striscia|Cucina|||\n"
            "switch.robot_cucina_scelta|d4|Robot Cucina|Robot|Bagno|||\n"
            "switch.robot_bagno_scelta|d4|Robot Bagno|Robot|Bagno|||\n"
            "switch.robot_luce|d4|Robot Luce|Robot|Bagno|||\n"
            "vacuum.robot|d4|Robot|Robot|Bagno|||\n"
            "switch.misuratore_cd34|d5|misuratore-cd34|misuratore-cd34||||\n"
            "sensor.meteo_temperatura|d6|Meteo temperatura|Meteo||service||\n"
            "update.solo_aggiornamento|d7|Qualcosa Firmware|Qualcosa||||\n"
            "sensor.contatore_aiuto||Contatore|||||\n")


class Risposta:
    def __init__(self, dati=None, testo=""):
        self._d, self.text, self.ok = dati, testo, True

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


class Cfg:
    def __init__(self, alias=None):
        self.alias = alias or {}

    def get_path(self, k, d=None):
        return {"home_assistant.url": "http://ha.invalid", "casa.alias": self.alias}.get(k, d)


class ProveNomi(unittest.TestCase):
    def setUp(self):
        casa._REGISTRO.update(t=0.0, url="", dati={})
        self.mandati = []
        self.vecchio = REGISTRY.context.get("cfg")
        REGISTRY.context["cfg"] = Cfg()
        self.scelti = {}
        for p in (mock.patch.dict(casa.os.environ, {"HA_TOKEN": "x"}), mock.patch.object(casa.requests, "get", lambda *a, **k: Risposta(STATI)),
                  mock.patch.object(casa.requests, "post", self.post), mock.patch.object(casa, "_nomi_scelti", lambda: self.scelti)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: REGISTRY.context.__setitem__("cfg", self.vecchio))

    def post(self, indirizzo, **k):
        self.mandati.append((indirizzo, k.get("json")))
        return Risposta([], REGISTRO if "device_id" in str(k.get("json")) else "")

    def trova(self, nome):
        return casa._resolve(nome, "http://ha.invalid", {})

    def test_il_rele_si_trova_dal_nome_del_suo_pulsante(self):
        self.assertEqual(self.trova("portoncino"), ["switch.rele_ab12cd34"])
        self.assertEqual(self.trova("il portoncino"), ["switch.rele_ab12cd34"])
        self.assertEqual(self.trova("switch.portoncino"), ["switch.rele_ab12cd34"])

    def test_il_nome_scelto_vince_e_vale_anche_se_quasi_giusto(self):
        self.scelti = {"cantinetta": ["switch.misuratore_cd34"]}
        self.assertEqual(self.trova("la cantinetta"), ["switch.misuratore_cd34"])
        self.assertEqual(self.trova("cantinette"), ["switch.misuratore_cd34"])

    def test_una_stanza_resta_le_sue_luci_e_non_gli_interruttori_del_robot(self):
        self.assertEqual(sorted(self.trova("light.cucina")), ["light.cucina_soffitto", "light.cucina_striscia"])
        self.assertNotIn("switch.robot_bagno_scelta", self.trova("cucina"))

    def test_un_nome_che_non_esiste_non_trova_niente(self):
        self.assertEqual(self.trova("lavastoviglie"), [])

    def test_l_elenco_mostra_il_rele_quando_si_cerca_il_nome_di_casa(self):
        testo = casa.casa_dispositivi("portoncino")
        self.assertIn("switch.rele_ab12cd34", testo)
        self.assertIn("si chiama «portoncino»", testo)
        self.assertTrue(testo.splitlines()[0].startswith("switch.rele_ab12cd34"))   # prima ciò che si comanda, poi il pulsante

    def test_senza_stanza_elenca_i_rele_ma_non_il_robot(self):
        riga = casa._senza_stanza()
        self.assertIn("switch.rele_ab12cd34 «rele-ab12cd34» = portoncino", riga)
        self.assertIn("switch.misuratore_cd34", riga)
        self.assertNotIn("robot", riga)

    def test_inventario_completo_un_dispositivo_per_voce(self):
        testo = casa.casa_dispositivi("")
        self.assertIn("5 dispositivi in 2 stanze, 13 voci", testo)
        self.assertIn("Bagno (1): Robot (robot aspirapolvere)", testo)          # tre interruttori e il robot: una cosa sola
        self.assertIn("Cucina (2): Lampada (luce); Striscia (luce)", testo)
        self.assertIn("rele-ab12cd34 = «portoncino» (interruttore, Relè Mini)", testo)
        for assente in ("Meteo", "Qualcosa", "Contatore"):                       # servizi, solo aggiornamenti, aiutanti: non sono cose di casa
            self.assertNotIn(assente, testo)
        self.assertEqual(casa.casa_dispositivi("tutti"), testo)

    def test_inventario_senza_risposta_non_inventa(self):
        with mock.patch.object(casa, "_registro", lambda u, h: {}):
            self.assertIn("Non inventare", casa.casa_dispositivi(""))

    def test_nessun_comando_mandato(self):
        self.trova("portoncino")
        casa.casa_dispositivi("portoncino")
        self.assertTrue(all("/api/template" in i for i, _ in self.mandati))


if __name__ == "__main__":
    unittest.main()
