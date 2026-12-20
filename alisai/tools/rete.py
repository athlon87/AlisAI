"""Rete di casa: scansione dispositivi, porte, Wake-on-LAN, ping (gira sul server, rete host)."""
from __future__ import annotations

import logging
import math
import re
import shutil
import socket
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime

import requests

from alisai.tools import REGISTRY, tool

log = logging.getLogger("rete")


def _mem():
    return REGISTRY.context["memory"]


def _subnet():
    return REGISTRY.context["cfg"].get_path("rete.subnet", "192.168.1.0/24")


def _nmap(args: list[str], timeout=180) -> ET.Element:
    if not shutil.which("nmap"):
        raise RuntimeError("nmap non installato (disponibile nel container del server).")
    r = subprocess.run(["nmap", *args, "-oX", "-"], capture_output=True, text=True, timeout=timeout)
    return ET.fromstring(r.stdout)


def scan_network(subnet: str | None = None) -> list[dict]:
    """Ping-scan (ARP) della rete; aggiorna la tabella dispositivi. Ritorna i dispositivi trovati."""
    root = _nmap(["-sn", "-T4", subnet or _subnet()])
    found = []
    for h in root.findall("host"):
        ip = mac = vendor = ""
        for a in h.findall("address"):
            if a.get("addrtype") == "ipv4":
                ip = a.get("addr")
            elif a.get("addrtype") == "mac":
                mac, vendor = a.get("addr"), a.get("vendor", "")
        hn = h.find("hostnames/hostname")
        name = hn.get("name") if hn is not None else ""
        if not mac:  # il server stesso non riporta il proprio MAC
            mac = f"self-{ip}"
        new = _mem().upsert_device(mac, ip, name, vendor)
        found.append({"ip": ip, "mac": mac, "nome": name, "produttore": vendor, "nuovo": new})
    return found


def _label(row) -> str:
    return row["alias"] or row["nome"] or row["produttore"] or "sconosciuto"


@tool("Scansiona la rete di casa e restituisce tutti i dispositivi connessi (IP, nome, produttore). "
      "Segnala quelli mai visti prima.", subnet="Rete da scansionare (vuoto = rete di casa)")
def rete_scansione(subnet: str = "") -> str:
    found = scan_network(subnet or None)
    known = {r["mac"]: r for r in _mem().devices()}
    found.sort(key=lambda d: tuple(int(x) for x in d["ip"].split(".")))
    lines = [f"{len(found)} dispositivi connessi:"]
    for d in found:
        r = known.get(d["mac"])
        lines.append(f"{d['ip']}  {_label(r) if r else d['nome'] or d['produttore']}"
                     f"{'  [NUOVO]' if d['nuovo'] else ''}  ({d['mac']})")
    return "\n".join(lines)


@tool("Cerca tra i dispositivi di rete già conosciuti (senza nuova scansione).",
      filtro="Nome, alias, IP, MAC o produttore (vuoto = tutti)")
def rete_dispositivi(filtro: str = "") -> str:
    rows = _mem().devices(filtro)
    return "\n".join(f"{r['ip']}  {_label(r)}  ({r['produttore'] or '?'}, {r['mac']}), visto "
                     f"{datetime.fromtimestamp(r['ultimo']):%d/%m %H:%M}" for r in rows[:80]) or "Nessun dispositivo."


def _stati_ap() -> dict[str, dict]:
    """Le voci dell'access point in Home Assistant, senza prefisso (sola lettura). Il prefisso si cambia con `rete.access_point`."""
    from alisai.tools import casa
    url, h = casa._ha()
    r = requests.get(f"{url}/api/states", headers=h, timeout=10)
    r.raise_for_status()
    pref = str(REGISTRY.context["cfg"].get_path("rete.access_point", "") or "access_point").strip("_") + "_"
    voci = {}
    for s in r.json():
        dominio, _, nome = s["entity_id"].partition(".")
        if dominio in ("sensor", "binary_sensor") and nome.startswith(pref):
            voci[nome[len(pref):]] = s
    return voci


@tool("Stato del Wi-Fi di casa (access point): dispositivi collegati, traffico, radio, latenza. "
      "Per 'come sta il Wi-Fi', 'quanti sono sul Wi-Fi', 'chi è collegato al Wi-Fi'. Legge da Home Assistant.",
      elenco="true per avere anche i nomi dei dispositivi collegati al Wi-Fi")
def rete_access_point(elenco: bool = False) -> str:
    try:
        voci = _stati_ap()
    except (requests.RequestException, RuntimeError, ValueError) as e:
        log.warning("access point: lettura da Home Assistant fallita: %s", type(e).__name__)
        return "Non riesco a leggere lo stato del Wi-Fi da Home Assistant."
    if not voci:
        return "Nessun access point trovato in Home Assistant."

    def num(nome: str) -> float | None:
        try:
            v = float(voci[nome]["state"])
        except (KeyError, TypeError, ValueError):   # voce assente, «unavailable», «unknown»
            return None
        return v if math.isfinite(v) else None

    def it(v: float) -> str:
        return f"{v:.1f}".removesuffix(".0").replace(".", ",")

    online = voci.get("online", {}).get("state")
    if online == "off":
        return "L'access point del Wi-Fi non risponde: risulta spento o scollegato."
    righe = ["Access point online." if online == "on" else "Non so se l'access point è raggiungibile: lo stato non è disponibile."]
    clienti = num("client_wi_fi")
    if clienti is not None:
        righe.append(f"{int(clienti)} dispositivi collegati al Wi-Fi.")
    giu, su = num("download"), num("upload")
    if giu is not None or su is not None:
        righe.append("Traffico adesso: " + ", ".join(f"{n} {it(v)} Mbit/s" for n, v in (("download", giu), ("upload", su)) if v is not None) + ".")
    radio = [(v, n) for k, n in (("radio_2_4_ghz", "2,4 GHz"), ("radio_5_ghz", "5 GHz"), ("radio_6_ghz", "6 GHz")) if (v := num(k)) is not None]
    if radio and max(radio)[0] > 0:
        righe.append(f"Radio più usata: {max(radio)[1]} ({it(max(radio)[0])} Mbit/s).")
    if (cavo := num("collegamento")) is not None:
        righe.append(f"Collegamento via cavo: {it(cavo)} Mbit/s.")
    qualita = [f"{n} {it(v)}{u}" for k, n, u in (("latenza", "latenza", " ms"), ("perdita_pacchetti", "pacchetti persi", "%"), ("jitter", "jitter", " ms"))
               if (v := num(k)) is not None]
    if qualita:
        righe.append("Qualità: " + ", ".join(qualita) + ".")
    if elenco:
        macs = (voci.get("dati_snmp", {}).get("attributes") or {}).get("mac_clienti")
        if isinstance(macs, list):
            noti = {_mac(r["mac"]): _label(r) for r in _mem().devices()}
            nomi = [noti.get(_mac(m), "sconosciuto") for m in macs]
            ignoti = nomi.count("sconosciuto")
            righe.append("Collegati: " + (", ".join(sorted(n for n in nomi if n != "sconosciuto")) or "nessuno con un nome")
                         + (f"; {ignoti} non riconosciut{'o' if ignoti == 1 else 'i'}" if ignoti else "") + ".")
        else:
            righe.append("L'elenco dei dispositivi collegati non è disponibile.")
    return "\n".join(righe)


def _mac(m) -> str:
    return re.sub(r"[^0-9a-f]", "", str(m).lower())


@tool("Dà un nome riconoscibile a un dispositivo della rete (es. 'TV sala', 'telefono di Giulia').",
      dispositivo="IP, MAC o nome attuale", nome="Nuovo nome")
def rete_rinomina(dispositivo: str, nome: str) -> str:
    n = _mem().set_device_alias(dispositivo, nome)
    return f"Rinominato ({n} dispositivo)." if n else "Dispositivo non trovato: fai prima una scansione."


@tool("Controlla quali porte/servizi sono aperti su un dispositivo della rete.",
      ip="Indirizzo IP", completo="true per scansionare le 1000 porte più comuni (più lento)")
def rete_porte(ip: str, completo: bool = False) -> str:
    if not re.match(r"^[\d.]+$", ip):
        return "IP non valido."
    root = _nmap(["-sV", "--version-light", "-T4", "--top-ports", "1000" if completo else "100", ip], 300)
    ports = []
    for p in root.findall(".//port"):
        st = p.find("state")
        if st is not None and st.get("state") == "open":
            svc = p.find("service")
            desc = " ".join(filter(None, [svc.get("name"), svc.get("product"), svc.get("version")])) if svc is not None else ""
            ports.append(f"{p.get('portid')}/{p.get('protocol')} {desc}")
    return f"Porte aperte su {ip}:\n" + ("\n".join(ports) or "nessuna")


@tool("Verifica se un dispositivo risponde in rete (ping).", host="IP o nome")
def rete_ping(host: str) -> str:
    if not re.match(r"^[\w.\-]+$", host) or host.startswith("-"):
        return "Host non valido."
    r = subprocess.run(["ping", "-c", "3", "-W", "2", host], capture_output=True, text=True, timeout=15)
    last = [l for l in r.stdout.splitlines() if "packets" in l or "rtt" in l]
    return ("Raggiungibile. " if r.returncode == 0 else "Non risponde. ") + " ".join(last)


def wake(mac: str):
    mac_bytes = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", mac))
    packet = b"\xff" * 6 + mac_bytes * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        bcast = _subnet().rsplit(".", 1)[0] + ".255"
        for addr in (bcast, "255.255.255.255"):
            s.sendto(packet, (addr, 9))


@tool("Accende un computer della rete con Wake-on-LAN (es. il PC da gioco, per usare la sua scheda video).",
      dispositivo="Nome, alias, IP o MAC del dispositivo (vuoto = PC principale)")
def sveglia_dispositivo(dispositivo: str = "") -> str:
    mac = REGISTRY.context["cfg"].get_path("rete.mac_pc", "") if not dispositivo else ""
    if not mac:
        if re.fullmatch(r"([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", dispositivo):
            mac = dispositivo
        else:
            rows = _mem().devices(dispositivo)
            if not rows:
                return "Dispositivo non trovato."
            mac = rows[0]["mac"]
    wake(mac)
    return f"Pacchetto di accensione inviato a {mac}. Il PC impiega circa un minuto ad avviarsi."


def watch_new_devices(alert, interval=600):
    """Ciclo per il monitor: avvisa quando compare un dispositivo mai visto."""
    first = not _mem().devices()
    while True:
        try:
            for d in scan_network():
                if d["nuovo"] and not first:
                    alert(f"Nuovo dispositivo in rete: {d['nome'] or d['produttore'] or 'sconosciuto'} "
                          f"({d['ip']}, {d['mac']}).", "rete")
            first = False
        except Exception:  # noqa: BLE001
            pass
        time.sleep(interval)
