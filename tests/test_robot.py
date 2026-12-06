"""Robot aspirapolvere: pulizia di stanze precise, con una Home Assistant finta (nessun comando vero)."""
import pytest

from alisai.tools import casa


class _R:
    def __init__(self, dati):
        self._d = dati

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


def _stanza(oid, nome, rid):
    return {"entity_id": f"switch.base_robot_{oid}_selected", "state": "off", "attributes": {"friendly_name": f"Robot Uno {nome}", "room_id": rid}}


@pytest.fixture
def ha(monkeypatch):
    stato = {"vac": "docked", "chiamate": [], "servizi": [{"domain": "marca", "services": {"clean_rooms": {"fields": {
        "rooms": {}, "mode": {"selector": {"select": {"options": ["vacuum", "mop", "vacuum_and_mop"]}}}}}}}]}
    stati = [_stanza("kitchen", "Cucina", 5), _stanza("bathroom", "Bagno", 3), _stanza("living", "Soggiorno", 1), _stanza("bedroom", "Camera da letto", 4),
             {"entity_id": "switch.base_robot_dock_wash_mop", "state": "off", "attributes": {"friendly_name": "Robot Uno Lava"}}]

    def get(url, **k):
        if url.endswith("/api/services"):
            return _R(stato["servizi"])
        if url.endswith("/api/states"):
            return _R(stati + [{"entity_id": "vacuum.base_robot_vacuum", "state": stato["vac"], "attributes": {}}])
        return _R({"state": "cleaning" if stato["chiamate"] else stato["vac"]})

    def post(url, json=None, **k):
        stato["chiamate"].append((url.split("/api/services/")[1], json))
        return _R({})

    monkeypatch.setattr(casa, "_ha", lambda: ("http://ha", {}))
    monkeypatch.setattr(casa.requests, "get", get)
    monkeypatch.setattr(casa.requests, "post", post)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return stato


def test_una_stanza(ha):
    r = casa.robot_pulisci("cucina")
    assert ha["chiamate"] == [("marca/clean_rooms", {"entity_id": "vacuum.base_robot_vacuum", "rooms": [5]})]
    assert "Cucina" in r and "cleaning" in r


def test_piu_stanze_sinonimi_e_modo(ha):
    casa.robot_pulisci("il bagno e la sala, camera", modo="aspira")
    assert ha["chiamate"] == [("marca/clean_rooms", {"entity_id": "vacuum.base_robot_vacuum", "rooms": [3, 1, 4], "mode": "vacuum"})]


def test_stanza_sconosciuta_non_parte(ha):
    r = casa.robot_pulisci("garage")
    assert ha["chiamate"] == [] and "Cucina" in r and "Non è partito" in r


def test_tutta_la_casa_e_base(ha):
    casa.robot_pulisci("")
    casa.robot_pulisci(azione="base")
    assert [c[0] for c in ha["chiamate"]] == ["vacuum/start", "vacuum/return_to_base"]


def test_gia_in_pulizia_e_irraggiungibile(ha):
    ha["vac"] = "cleaning"
    assert "già pulendo" in casa.robot_pulisci("cucina")
    ha["vac"] = "unavailable"
    assert "non è raggiungibile" in casa.robot_pulisci("cucina")
    assert ha["chiamate"] == []


def test_senza_comando_diretto_usa_gli_interruttori(ha):
    ha["servizi"] = []
    r = casa.robot_pulisci("bagno")
    assert [c[0] for c in ha["chiamate"]] == ["switch/turn_off", "switch/turn_on", "vacuum/start"]
    assert ha["chiamate"][1][1] == {"entity_id": ["switch.base_robot_bathroom_selected"]} and "controlla" in r
