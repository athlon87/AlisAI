"""Rete di casa: scansione dispositivi, porte, Wake-on-LAN, ping (gira sul server, rete host)."""
from __future__ import annotations

import re
import shutil
import socket
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime

from alisai.tools import REGISTRY, tool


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
