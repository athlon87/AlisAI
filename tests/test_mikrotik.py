"""Menu «Rete» del bot Telegram: il router si legge soltanto, con una lista bianca, e nei messaggi escono solo i campi scelti."""
import unittest
from unittest import mock

from alisai import mikrotik

CFG = {"url": "https://192.168.1.1", "utente": "bot", "password": "x", "impronta": "ab" * 32,
       "controlli": "Stampante=192.168.20.150; AdGuard=192.168.1.53", "iot_prefisso": "192.168.20."}


def finto(risposte):
    """Sostituisce la richiesta al router: risposte = {(metodo, percorso): valore}; registra cosa è stato chiesto."""
    chieste = []

    def _r(metodo, percorso, corpo=None, query=None):
        chieste.append((metodo, percorso, corpo))
        if (metodo, percorso) not in mikrotik.PERMESSI:
            raise mikrotik.RouterErrore("Richiesta non ammessa.")
        return risposte[(metodo, percorso)]
    return _r, chieste


class ListaBianca(unittest.TestCase):
    def test_solo_richieste_di_lettura(self):
        for metodo, percorso in mikrotik.PERMESSI:
            self.assertNotIn(percorso, ("system/reboot", "export", "system/script", "user", "file"), percorso)
        with mock.patch.object(mikrotik.servizi, "get", return_value=CFG):
            for metodo, percorso in (("POST", "system/reboot"), ("GET", "system/script"), ("PUT", "ip/address"), ("DELETE", "log"), ("GET", "export"), ("POST", "execute")):
                with self.assertRaises(mikrotik.RouterErrore):
                    mikrotik._richiesta(metodo, percorso)

    def test_ping_solo_indirizzi_di_casa(self):
        with mock.patch.object(mikrotik, "_richiesta", finto({("POST", "ping"): [{"sent": "3", "received": "3", "avg-rtt": "12ms"}]})[0]):
            self.assertEqual(mikrotik._ping("1.1.1.1")[1], 3)
            self.assertEqual(mikrotik._ping("192.168.20.150")[1], 3)
            for male in ("8.8.8.8", "google.com", "1.1.1.1; /system reboot", ""):
                with self.assertRaises(mikrotik.RouterErrore):
                    mikrotik._ping(male)

    def test_voce_sconosciuta(self):
        with self.assertRaises(mikrotik.RouterErrore):
            mikrotik.voce("riavvia")


class Configurazione(unittest.TestCase):
    def test_non_collegato_senza_utente_o_password(self):
        with mock.patch.object(mikrotik.servizi, "get", return_value={"url": "https://192.168.1.1"}):
            self.assertFalse(mikrotik.configurato())
        with mock.patch.object(mikrotik.servizi, "get", return_value=CFG):
            self.assertTrue(mikrotik.configurato())

    def test_senza_impronta_o_fuori_casa_non_parte(self):
        senza = {k: v for k, v in CFG.items() if k != "impronta"}
        with mock.patch.object(mikrotik.servizi, "get", return_value=senza), mock.patch.object(mikrotik, "impronta_vista", return_value="cd" * 32):
            with self.assertRaises(mikrotik.RouterErrore) as e:
                mikrotik._richiesta("GET", "system/resource")
            self.assertIn("impronta", str(e.exception))
            self.assertIn("cd" * 32, str(e.exception))
        fuori = dict(CFG, url="https://example.com")
        with mock.patch.object(mikrotik.servizi, "get", return_value=fuori):
            with self.assertRaises(mikrotik.RouterErrore):
                mikrotik._richiesta("GET", "system/resource")
        http = dict(CFG, url="http://192.168.1.1")
        with mock.patch.object(mikrotik.servizi, "get", return_value=http):
            with self.assertRaises(mikrotik.RouterErrore):
                mikrotik._richiesta("GET", "system/resource")

    def test_impronta_normalizzata(self):
        self.assertEqual(mikrotik._normalizza_impronta(":".join(["AB"] * 32)), "ab" * 32)
        self.assertEqual(mikrotik._normalizza_impronta("troppo corta"), "")


class Messaggi(unittest.TestCase):
    def prova(self, chiave, risposte):
        r, chieste = finto(risposte)
        with mock.patch.object(mikrotik, "_richiesta", r), mock.patch.object(mikrotik.servizi, "get", return_value=CFG):
            return mikrotik.voce(chiave), chieste

    def test_internet_collegato(self):
        t, _ = self.prova("internet", {("GET", "interface/pppoe-client"): [{"name": "pppoe_x", "running": "true"}],
                                       ("POST", "ping"): [{"sent": "3", "received": "3", "avg-rtt": "11ms"}]})
        self.assertIn("collegato ✅", t)
        self.assertIn("11ms", t)

    def test_internet_giu(self):
        t, _ = self.prova("internet", {("GET", "interface/pppoe-client"): [{"name": "pppoe_x", "running": "false"}],
                                       ("POST", "ping"): [{"sent": "3", "received": "0"}]})
        self.assertIn("NON raggiungibile", t)
        self.assertIn("giù", t)

    def test_traffico_usa_il_nome_della_connessione(self):
        t, chieste = self.prova("traffico", {("GET", "interface/pppoe-client"): [{"name": "pppoe_x"}],
                                             ("POST", "interface/monitor-traffic"): [{"rx-bits-per-second": "61544000", "tx-bits-per-second": "2500"}]})
        self.assertIn("61.5 Mbit/s", t)
        self.assertEqual(chieste[-1][2], {"interface": "pppoe_x", "once": ""})

    def test_traffico_nome_strano_rifiutato(self):
        with self.assertRaises(mikrotik.RouterErrore):
            self.prova("traffico", {("GET", "interface/pppoe-client"): [{"name": "x; /system reboot"}]})

    def test_dispositivi_nuovi_solo_senza_nome_fisso(self):
        lease = [{"address": "192.168.1.150", "mac-address": "AA:AA", "comment": "Stampante", "dynamic": "false"},
                 {"address": "192.168.1.191", "mac-address": "BB:BB", "host-name": "telefono", "dynamic": "true"},
                 {"address": "192.168.1.30", "mac-address": "CC:CC", "comment": "Home Assistant", "dynamic": "true"}]
        t, _ = self.prova("nuovi", {("GET", "ip/dhcp-server/lease"): lease})
        self.assertIn("BB:BB", t)
        self.assertNotIn("AA:AA", t)
        self.assertNotIn("CC:CC", t)

    def test_dispositivi_elenco_senza_mac(self):
        lease = [{"address": "192.168.1.10", "mac-address": "AA:AA", "comment": "PC"}, {"address": "192.168.1.5", "mac-address": "BB:BB", "host-name": "server"}]
        t, _ = self.prova("dispositivi", {("GET", "ip/dhcp-server/lease"): lease})
        self.assertIn("Dispositivi collegati: 2", t)
        self.assertNotIn("AA:AA", t)
        self.assertLess(t.index("192.168.1.5 ·"), t.index("192.168.1.10 ·"))   # ordinati per indirizzo

    def test_iot_e_dns_dividono_i_controlli(self):
        ping = {("POST", "ping"): [{"sent": "2", "received": "2", "avg-rtt": "1ms"}]}
        iot, chieste = self.prova("iot", ping)
        self.assertIn("Stampante", iot)
        self.assertNotIn("AdGuard", iot)
        self.assertEqual([c[2]["address"] for c in chieste], ["192.168.20.150"])
        dns, _ = self.prova("dns", ping)
        self.assertIn("AdGuard", dns)
        self.assertNotIn("Stampante", dns)

    def test_accessi_falliti_solo_i_campi_scelti(self):
        log = [{"time": "2026-11-06 05:10:15", "message": "login failure for user admin from 5.6.7.8 via ssh"},
               {"time": "2026-11-06 05:11:00", "message": "script tg_cfg token 123456789:SEGRETISSIMO"},
               {"time": "2026-11-06 05:12:00", "message": "user x logged in from 192.168.1.10 via ssh"}]
        t, _ = self.prova("accessi", {("GET", "log"): log})
        self.assertIn("admin da 5.6.7.8 (ssh)", t)
        self.assertNotIn("SEGRETISSIMO", t)
        self.assertNotIn("tg_cfg", t)

    def test_accessi_falliti_via_api_senza_indirizzo(self):
        log = [{"time": "2026-11-06 07:43:05", "message": "login failure for user bot-alisa via api"}]
        t, _ = self.prova("accessi", {("GET", "log"): log})
        self.assertIn("bot-alisa da indirizzo non indicato (api)", t)

    def test_accessi_nessuno(self):
        t, _ = self.prova("accessi", {("GET", "log"): [{"message": "qualcosa"}]})
        self.assertIn("Nessun accesso fallito", t)


if __name__ == "__main__":
    unittest.main()
