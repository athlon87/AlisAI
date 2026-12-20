"""Prove della finestra Archiviazione: python -m pytest tests/test_nas_stato.py"""
import json

from alisai import nas_stato

TESTO = """===FILE:var.ini===
version="7.4.1"
mdState="STARTED"
mdResyncPos="25"
mdResyncSize="100"
sbSynced="1000"
sbSynced2="2000"
sbSyncErrs="0"
===FILE:disks.ini===
["parity"]
device="sdf"
id="MARCA_MODELLO_SERIALE123"
size="4000"
type="Parity"
status="DISK_OK"
spundown="1"
temp="*"
["disk1"]
device="sdb"
id="MARCA_MODELLO_SERIALE456"
sizeSb="1000"
type="Data"
status="DISK_OK"
temp="31"
fsSize="1000"
fsFree="250"
numErrors="0"
["disk2"]
device="sdc"
id="X_Y"
sizeSb="1000"
type="Data"
status="DISK_DSBL"
fsSize="1000"
fsFree="1000"
["parity2"]
device=""
status="DISK_NP_DSBL"
===FILE:shares.ini===
["Foto"]
used="10"
free="20"
useCache="yes"
["Video"]
used="30"
free="20"
===FILE:carico===
2.00 1 1 1/2 3
7200.5 1
8
===FILE:mem===
MemTotal: 1000 kB
MemFree: 1 kB
MemAvailable: 400 kB
===FILE:net===
{giu}
{su}
===FILE:gpu===
NVIDIA GeForce Prova, 40, 12, 500, 1000
===FILE:avvisi===
timestamp=5
subject="Disco caldo"
importance="warning"
---
timestamp=9
subject="Disco caldo"
importance="warning"
---
"""


def test_stato_da_file():
    nas_stato._rete = None
    d = nas_stato.leggi(TESTO.replace("{giu}", "1000").replace("{su}", "500"), 100.0)
    assert [x["nome"] for x in d["dischi"]] == ["parity", "disk1", "disk2"] and "SERIALE" not in json.dumps(d)
    assert d["dischi"][0]["fermo"] and d["dischi"][0]["temp"] is None and d["dischi"][1]["usati"] == 750 * 1024
    assert d["dischi"][1]["salute"] == "buona" and d["dischi"][2]["salute"] == "problema"
    assert d["gruppi"] == [{"nome": "Dischi", "tot": 2000 * 1024, "usati": 750 * 1024, "dischi": 2}]
    assert [c["nome"] for c in d["cartelle"]] == ["Foto", "Video"] and d["parita"]["pct"] == 25.0 and d["parita"]["ultimo"] == 2000
    assert d["ram"]["usati"] == 600 * 1024 and d["carico"] == 25 and d["acceso_da"] == 7200 and d["gpu"][0]["nome"] == "Prova" and [(a["t"], a["volte"], a["grave"]) for a in d["avvisi"]] == [(9, 2, True)]
    d = nas_stato.leggi(TESTO.replace("{giu}", "3000").replace("{su}", "700"), 102.0)
    assert d["rete"] == {"giu": 1000, "su": 100}


def test_senza_unraid():
    assert nas_stato.leggi("")["disponibile"] is False
    assert nas_stato._byte("1.5GiB") == 1610612736 and nas_stato._byte("boh") == 0
