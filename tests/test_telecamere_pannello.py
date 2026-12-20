import unittest

from alisai.casa_pannello import comandi_per_tipo, sicurezza, telecamere_utili, temperature_misurate
from alisai.casa_registro import componi


def cam(eid, nome, stato="idle"):
    return {"entity_id": eid, "state": stato, "attributes": {"friendly_name": nome}}


class Telecamere(unittest.TestCase):
    def test_un_solo_flusso_per_telecamera(self):
        st = [cam("camera.fuori_porta_nitido", "Fuori Porta Nitido"), cam("camera.fuori_porta_scorrevole", "Fuori Porta Scorrevole"),
              cam("camera.fuori_porta_istantanee_scorrevole", "Fuori Porta Istantanee Scorrevole"), cam("light.x", "Luce")]
        r = telecamere_utili(st)
        self.assertEqual([x["id"] for x in r], ["camera.fuori_porta_scorrevole"])
        self.assertEqual(r[0]["nome"], "Fuori Porta")

    def test_due_obiettivi_restano_due(self):
        st = [cam(f"camera.orto_lente_{q}_{n}", f"Orto Lente {q.title()} {n}") for n in (0, 1) for q in ("nitido", "scorrevole")]
        r = telecamere_utili(st)
        self.assertEqual(sorted(x["id"] for x in r), ["camera.orto_lente_scorrevole_0", "camera.orto_lente_scorrevole_1"])
        self.assertEqual(sorted(x["nome"] for x in r), ["Orto Lente 0", "Orto Lente 1"])

    def test_preferisce_quella_che_risponde_e_quella_dei_sensi(self):
        st = [cam("camera.orto_fluent", "Orto Fluent", "unavailable"), cam("camera.orto_clear", "Orto Clear")]
        self.assertEqual(telecamere_utili(st)[0]["id"], "camera.orto_clear")
        st = [cam("camera.orto_fluent", "Orto Fluent"), cam("camera.orto_clear", "Orto Clear")]
        self.assertEqual(telecamere_utili(st, {"telecamere": {"orto": {"camera": "camera.orto_clear"}}})[0]["id"], "camera.orto_clear")

    def test_mappa_del_robot_fuori_e_nomi_normali_intatti(self):
        st = [cam("camera.robot_map", "Robot Map"), cam("camera.salotto", "Salotto"), cam("camera.subacquea", "Subacquea")]
        r = telecamere_utili(st)
        self.assertEqual([(x["id"], x["nome"]) for x in r], [("camera.salotto", "Salotto"), ("camera.subacquea", "Subacquea")])


class Comandi(unittest.TestCase):
    def test_tipologie_e_ordine(self):
        def e(eid, nome, stato="off", **attr):
            return {"entity_id": eid, "state": stato, "attributes": {"friendly_name": nome, **attr}}
        st = [e("switch.orto_registrazione", "Orto Registrazione"), e("switch.pompa", "Pompa"), e("light.sala", "Sala", "on"),
              e("switch.x1", "Lavatrice", device_class="outlet"), e("switch.presa_tv", "Presa TV"), e("light.cucina", "Cucina"),
              e("switch.spento", "Guasto", "unavailable"), e("camera.orto_lente_scorrevole_0", "Orto"), e("switch.sirena_ingresso", "Sirena ingresso")]
        r = comandi_per_tipo(st)
        self.assertEqual([(x["nome"], x["tipo"]) for x in r], [("Cucina", "luce"), ("Sala", "luce"), ("Presa TV", "presa"), ("Lavatrice", "elettrodomestico"),
                                                              ("Orto Registrazione", "telecamera"), ("Sirena ingresso", "telecamera"), ("Pompa", "altro")])
        self.assertTrue(r[1]["on"])

    def test_prefisso_dei_sensi(self):
        st = [{"entity_id": "switch.cortile_cam_push", "state": "on", "attributes": {"friendly_name": "Push"}}]
        self.assertEqual(comandi_per_tipo(st, {"telecamere": {"cortile": {"camera": "camera.cortile_cam_sub", "prefisso": "cortile_cam"}}})[0]["tipo"], "telecamera")


class CasaVera(unittest.TestCase):
    """Una casa tipo: citofono e cortile visti sia dalla marca sia da Frigate, una mangiatoia e una lettiera con telecamera, un robot, il PC."""
    def setUp(self):
        n = lambda eid, nome, stato="off", **a: {"entity_id": eid, "state": stato, "attributes": {"friendly_name": nome, **a}}
        self.st = [
            n("camera.portone", "Portone", "recording"), n("camera.cortile_portone_scorrevole", "Portone Scorrevole", "idle"),
            n("camera.cortile", "Cortile", "recording"), n("camera.cortile_zoom", "Cortile Zoom", "recording"), n("camera.cortile_cam1_lente_scorrevole_0", "Cam1 Lente scorrevole 0", "idle"),
            n("camera.cortile_cam1_lente_scorrevole_1", "Cam1 Lente scorrevole 1", "idle"), n("camera.pappa_micio", "Pappa Micio", "streaming"),
            n("camera.vasetto", "Vasetto", "streaming"), n("camera.salotto_robo_map", "Robo Mappa", "streaming"), n("vacuum.salotto_robo", "Robo"),
            *[n(f"switch.{c}_{x}", f"{c} {x}") for c in ("portone", "cortile", "cortile_zoom") for x in ("detect", "motion", "recordings", "snapshots")],
            n("switch.cortile_portone_registra", "Portone Registra"), n("switch.cortile_cam1_tracciamento_automatico", "Cam1 Tracciamento automatico"),
            n("light.cortile_cam1_faretto", "Cam1 Faretto"), n("switch.pappa_micio_notifica_pasto_animale", "Pappa Micio Notifica pasto animale"),
            n("switch.pappa_micio_microfono", "Pappa Micio Microfono"), n("switch.vasetto_modalita_gattino", "Vasetto Modalità gattino"),
            n("light.vasetto_light", "Vasetto Light"), n("switch.salotto_robo_show_room_labels", "Robo Show room labels"),
            n("light.salotto_robo_dock_light", "Robo Dock light"), n("light.ene_dram_1", "ENE DRAM 1", icon="mdi:memory"),
            n("light.scheda_video", "ASUS TUF GeForce RTX", icon="mdi:expansion-card"), n("light.sala", "Sala", "on"),
            n("switch.cucina_frigorifero_express_mode", "Frigorifero Express mode"), n("switch.shelly1mini_ab12", "shelly1mini-ab12"),
            n("switch.ingresso_campanello_led", "Campanello LED"), n("switch.pompa", "Pompa"),
            n("binary_sensor.cortile_cam1_animale", "Cam1 Animale"), n("binary_sensor.portone_animal_occupancy", "Portone Animal")]

    def test_telecamere_senza_copie_di_frigate(self):
        r = sorted(x["id"] for x in telecamere_utili(self.st))
        self.assertEqual(r, ["camera.cortile_cam1_lente_scorrevole_0", "camera.cortile_cam1_lente_scorrevole_1", "camera.cortile_portone_scorrevole",
                             "camera.pappa_micio", "camera.vasetto"])

    def test_frigate_da_solo_resta(self):
        st = [x for x in self.st if x["entity_id"] != "camera.cortile_portone_scorrevole"]
        self.assertIn("camera.portone", [x["id"] for x in telecamere_utili(st)])

    def test_tipologie(self):
        t = {x["id"]: x["tipo"] for x in comandi_per_tipo(self.st)}
        atteso = {"light.sala": "luce", "light.cortile_cam1_faretto": "luce", "switch.shelly1mini_ab12": "presa",
                  "switch.cucina_frigorifero_express_mode": "elettrodomestico", "switch.portone_detect": "telecamera",
                  "switch.cortile_recordings": "telecamera", "switch.cortile_portone_registra": "telecamera",
                  "switch.cortile_cam1_tracciamento_automatico": "telecamera", "switch.ingresso_campanello_led": "telecamera",
                  "switch.pappa_micio_microfono": "animali", "switch.pappa_micio_notifica_pasto_animale": "animali",
                  "switch.vasetto_modalita_gattino": "animali", "light.vasetto_light": "animali",
                  "switch.salotto_robo_show_room_labels": "robot", "light.salotto_robo_dock_light": "robot",
                  "light.ene_dram_1": "computer", "light.scheda_video": "computer", "switch.pompa": "altro"}
        self.assertEqual({k: t[k] for k in atteso}, atteso)


class ConRegistro(unittest.TestCase):
    """Con il registro di Home Assistant conta l'apparecchio: i nomi dei flussi possono cambiare, i doppioni non devono tornare."""
    def setUp(self):
        self.st, self.ent = [], []
        self.app = [{"id": i, "name": n, "model": m} for i, n, m in (
            ("por", "Portone", "Campanello PoE"), ("cor", "Cam1", "Due obiettivi"), ("fp", "Portone", "Frigate"), ("fc", "Cortile", "Frigate"), ("fz", "Cortile Zoom", "Frigate"),
            ("zona", "Vialetto", "Frigate"), ("la", "Live portone", None), ("lb", "Live cortile", None), ("lc", "Live zoom (volti)", None),
            ("vas", "Vasetto", "Lettiera"), ("rob", "Robo", "R1"), ("hue", "Cucina", "Room"), ("lam", "Cucina 2", "Lampada"), ("rel", "shelly1mini-ab12cd34", "Shelly 1 Mini"), ("val", "Valvola Sala", "TRV"))]

        def e(eid, nome, stato, app, integ, orig="", cat=None, nasc=None, **attr):
            self.st.append({"entity_id": eid, "state": stato, "attributes": {"friendly_name": nome, **attr}})
            self.ent.append({"entity_id": eid, "device_id": app, "platform": integ, "original_name": orig, "entity_category": cat, "hidden_by": nasc})
        self.e = e
        e("camera.cortile_portone_scorrevole", "Portone Scorrevole", "idle", "por", "marca", "Scorrevole")
        e("camera.portone_cristallino", "Portone Cristallino", "idle", "por", "marca", "Cristallino")   # un nome di flusso mai visto
        for n in (0, 1):
            e(f"camera.cortile_cam1_lente_scorrevole_{n}", f"Cam1 Lente scorrevole {n}", "idle", "cor", "marca", f"Lente scorrevole {n}")
            e(f"camera.cam1_lente_cristallina_{n}", f"Cam1 Lente cristallina {n}", "idle", "cor", "marca", f"Lente cristallina {n}")
        e("camera.portone", "Portone", "recording", "fp", "frigate"); e("camera.cortile", "Cortile", "recording", "fc", "frigate")
        e("camera.cortile_zoom", "Cortile Zoom", "recording", "fz", "frigate")
        e("camera.live_ia_portone", "Live", "idle", "la", "mjpeg"); e("camera.live_ia_cortile", "Live", "idle", "lb", "mjpeg"); e("camera.live_ia_zoom", "Live", "idle", "lc", "mjpeg")
        e("camera.vasetto", "Vasetto", "streaming", "vas", "petkit"); e("vacuum.robo", "Robo", "docked", "rob", "robo"); e("camera.robo_piantina", "Piantina", "idle", "rob", "robo")

    def reg(self):
        return componi(self.ent, self.app)

    def test_una_voce_per_obiettivo_comunque_si_chiamino_i_flussi(self):
        r = telecamere_utili(self.st, None, self.reg())
        self.assertEqual([(x["id"], x["nome"]) for x in r], [
            ("camera.cortile_cam1_lente_scorrevole_0", "Cam1 · obiettivo 1"), ("camera.cortile_cam1_lente_scorrevole_1", "Cam1 · obiettivo 2"),
            ("camera.cortile_portone_scorrevole", "Portone"), ("camera.vasetto", "Vasetto")])

    def test_se_la_marca_non_risponde_resta_la_copia(self):
        for s in self.st:
            if "cortile_portone" in s["entity_id"] or "portone_crist" in s["entity_id"]:
                s["state"] = "unavailable"
        self.assertIn("camera.portone", [x["id"] for x in telecamere_utili(self.st, None, self.reg())])

    def test_una_telecamera_solo_mjpeg_non_sparisce(self):
        self.app.append({"id": "gar", "name": "Garage"}); self.e("camera.garage", "Garage", "idle", "gar", "mjpeg")
        self.assertIn("camera.garage", [x["id"] for x in telecamere_utili(self.st, None, self.reg())])

    def test_comandi_senza_impostazioni_nascosti_e_doppioni(self):
        e = self.e
        e("switch.vasetto_notifica", "Vasetto Notifica", "on", "vas", "petkit", cat="config"); e("switch.vasetto_acceso", "Vasetto Acceso", "on", "vas", "petkit")
        e("light.stanza", "Stanza", "on", "lam", "hue", nasc="user"); e("light.cucina_2", "Cucina 2", "on", "lam", "hue"); e("light.cucina", "Cucina", "on", "hue", "hue", entity_id=["light.cucina_2"])
        e("switch.shelly1mini_ab12cd34", "shelly1mini-ab12cd34", "off", "rel", "shelly"); e("event.shelly1mini_tasto", "x", "unknown", "rel", "shelly", "Portoncino")
        e("light.nastro", "Nastro Nastro LED", "on", None, "x")
        r = comandi_per_tipo(self.st, None, self.reg())
        self.assertEqual([(x["nome"], x["tipo"]) for x in r], [("Cucina", "luce"), ("Nastro LED", "luce"), ("Portoncino", "presa"), ("Vasetto Acceso", "animali")])

    def test_sicurezza_una_riga_per_apparecchio(self):
        b = lambda eid, st, app, integ, orig, c="occupancy": self.e("binary_sensor." + eid, eid, st, app, integ, orig, device_class=c)
        b("por_mov", "on", "por", "marca", "Movimento", "motion"); b("por_per", "on", "por", "marca", "Persona", "motion"); b("fp_person", "on", "fp", "frigate", "Person occupancy")
        b("zona_car", "on", "zona", "frigate", "Car occupancy"); b("zona_all", "on", "zona", "frigate", "All occupancy"); b("zona_person", "off", "zona", "frigate", "Person occupancy")
        b("vas_occ", "on", "vas", "petkit", "Occupata"); b("porta", "unavailable", "rel", "x", "Porta", "door"); b("finestra", "on", "rel", "x", "Finestra", "window")
        self.assertEqual(sicurezza(self.st, self.reg()), [{"nome": "Portone: persona", "on": True, "tipo": "motion"}, {"nome": "Vialetto", "on": False, "tipo": "occupancy"},
                                                          {"nome": "finestra", "on": True, "tipo": "window"}])

    def test_gradi_misurati_e_non_impostati(self):
        t = lambda n, v: {"entity_id": n, "state": v, "attributes": {"device_class": "temperature"}}
        a, b = t("sensor.v_temperatura", "17.5"), t("sensor.v_temperatura_2", "22")
        a["attributes"]["friendly_name"], b["attributes"]["friendly_name"] = "V Temperatura impostata", "V Temperatura"
        self.assertEqual(temperature_misurate(["sensor.v_temperatura"], {x["entity_id"]: x for x in (a, b)}), ["sensor.v_temperatura_2"])


if __name__ == "__main__":
    unittest.main()
