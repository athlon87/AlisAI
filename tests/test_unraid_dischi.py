"""Il posto vuoto della seconda parità non deve sembrare un disco guasto."""
from alisai.tools.unraid import _dischi_problemi

TUTTO_OK = '''["parity"]
device="sda"
status="DISK_OK"
["disk1"]
device="sdb"
status="DISK_OK"
["parity2"]
device=""
status="DISK_NP_DSBL"
["disk5"]
device=""
status="DISK_NP"
'''


def test_posto_vuoto_non_e_un_guasto():
    t = _dischi_problemi(TUTTO_OK)
    assert "tutti i 2 dischi montati sono a posto" in t
    assert "parity2" in t and "non sono guasti" in t
    assert "ATTENZIONE" not in t and "disk5" not in t


def test_disco_montato_disabilitato_si_vede():
    t = _dischi_problemi(TUTTO_OK.replace('device="sdb"\nstatus="DISK_OK"', 'device="sdb"\nstatus="DISK_DSBL"'))
    assert "ATTENZIONE" in t and "disk1 (DISK_DSBL)" in t
