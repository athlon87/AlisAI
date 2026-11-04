"""Toolkit IT: banco di lavoro per chi fa informatica, reti e sicurezza (pannello a destra dell'app + Impostazioni → Toolkit IT).

Diagnostica di rete (ping, traceroute, DNS, porte, HTTPS, MTU…), scansione della TUA rete con strumenti scritti qui (nessun download),
utilità offline (sottoreti, hash, base64, password) e, se installato, nmap. Il terminale (shell del PC e SSH) è in server.py (/termpc).

Regole: le scansioni partono solo su reti e host dichiarati tuoi (di base le reti private a cui il computer è collegato; altre solo se le aggiungi tu
confermando di esserne autorizzato). Niente attacchi, niente forza bruta, niente evasione dei controlli. Ogni esecuzione finisce nel registro dati/toolkit_log.jsonl.
"""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import logging
import re
import secrets
import shutil
import socket
import string
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from alisai.config import DATA

log = logging.getLogger("toolkit")
FILE = DATA / "toolkit.json"
REGISTRO = DATA / "toolkit_log.jsonl"
_lock = threading.Lock()
JOBS: dict[str, dict] = {}
PORTE_TOP = [21, 22, 23, 25, 53, 80, 81, 110, 111, 123, 135, 137, 139, 143, 161, 389, 443, 445, 465, 500, 515, 548, 554, 587, 631, 636, 873, 902, 993, 995,
             1080, 1194, 1433, 1521, 1723, 1883, 1900, 2049, 2375, 2376, 3000, 3128, 3306, 3389, 3478, 4443, 5000, 5001, 5060, 5353, 5432, 5555, 5900, 5985,
             6379, 6443, 7000, 7070, 8000, 8006, 8008, 8080, 8081, 8083, 8123, 8200, 8443, 8554, 8728, 8765, 8888, 8920, 9000, 9090, 9100, 9200, 9443, 10000,
             11434, 27017, 32400, 51820]
HOST_OK = re.compile(r"^[A-Za-z0-9_.\-:/]{1,253}$")


# --------------------------------------------------------------------------- configurazione e ambito
def _leggi() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _scrivi(d: dict):
    with _lock:
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def reti_locali() -> list[ipaddress.IPv4Network]:
    """Reti private a cui il computer è collegato (da schede di rete reali)."""
    out = []
    try:
        import psutil
        for lista in psutil.net_if_addrs().values():
            for a in lista:
                if a.family == socket.AF_INET and a.netmask and ipaddress.ip_address(a.address).is_private and not a.address.startswith("169.254."):
                    n = ipaddress.ip_network(f"{a.address}/{a.netmask}", strict=False)
                    if n.prefixlen >= 16 and n not in out:   # niente reti enormi (tipo /8)
                        out.append(n)
    except Exception:  # noqa: BLE001
        log.debug("reti locali", exc_info=True)
    dentro_docker = Path("/.dockerenv").exists() and bool(shutil.which("nsenter"))
    if not out and (shutil.which("ip") or dentro_docker):   # senza psutil (contenitore del server): si chiedono al sistema, dall'host se c'è nsenter
        try:
            cmd = ["ip", "-4", "-o", "addr", "show"]
            if dentro_docker:
                cmd = ["nsenter", "-t", "1", "-m", "-n", "--", *cmd]
            for m in re.finditer(r"inet (\d+\.\d+\.\d+\.\d+/\d+)", subprocess.run(cmd, capture_output=True, text=True, timeout=6).stdout):
                n = ipaddress.ip_network(m.group(1), strict=False)
                if n.is_private and not n.is_link_local and n.prefixlen >= 16 and n not in out and not n.network_address.is_loopback:
                    out.append(n)
        except Exception:  # noqa: BLE001
            log.debug("reti locali (ip addr)", exc_info=True)
    return out


def reti_extra() -> list[str]:
    return [str(x) for x in _leggi().get("reti", [])]


def _in_ambito(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if a.is_loopback:
        return True
    reti = reti_locali() + [ipaddress.ip_network(x, strict=False) for x in reti_extra()]
    return any(a in n for n in reti)


def risolvi(host: str) -> list[str]:
    host = host.strip()
    try:
        return [str(ipaddress.ip_address(host))]
    except ValueError:
        return sorted({a[4][0] for a in socket.getaddrinfo(host, None, socket.AF_INET)})


def controlla_ambito(host: str):
    """Solleva PermissionError con una frase chiara se l'host non è in una rete dichiarata tua."""
    try:
        ips = risolvi(host)
    except OSError:
        raise ValueError(f"Non riesco a risolvere «{host}».")
    fuori = [i for i in ips if not _in_ambito(i)]
    if fuori:
        raise PermissionError(f"{fuori[0]} non è in una rete che hai dichiarato tua. Le scansioni funzionano sulle reti a cui sei collegato; "
                              "per altre aggiungila in Impostazioni → Toolkit IT → Ambito (solo se sei autorizzato).")


def aggiungi_ambito(rete: str, confermo: bool) -> str:
    if not confermo:
        raise PermissionError("Serve la conferma di essere autorizzato a scansionare quella rete.")
    n = ipaddress.ip_network(rete.strip(), strict=False)
    if n.version != 4 or n.prefixlen < 16:
        raise ValueError("Solo reti IPv4 da /16 in giù (non reti enormi).")
    d = _leggi()
    d["reti"] = sorted({*(d.get("reti") or []), str(n)})
    _scrivi(d)
    registra("ambito", str(n), "aggiunta con conferma")
    return str(n)


def togli_ambito(rete: str):
    d = _leggi()
    d["reti"] = [x for x in d.get("reti", []) if x != rete]
    _scrivi(d)


def host_ssh() -> list[dict]:
    return [x for x in _leggi().get("ssh", []) if isinstance(x, dict)]


def salva_host_ssh(lista: list[dict]) -> list[dict]:
    puliti = []
    for x in lista[:30]:
        nome, host, utente = str(x.get("nome", "")).strip()[:30], str(x.get("host", "")).strip(), str(x.get("utente", "")).strip()
        porta = int(x.get("porta") or 22)
        if not host or not re.fullmatch(r"[A-Za-z0-9_.\-]{1,253}", host) or (utente and not re.fullmatch(r"[A-Za-z0-9_.\-]{1,64}", utente)) or not 1 <= porta <= 65535:
            raise ValueError(f"Host SSH non valido: «{host}».")
        puliti.append({"nome": nome or host, "host": host, "utente": utente, "porta": porta})
    d = _leggi()
    d["ssh"] = puliti
    _scrivi(d)
    return puliti


def comando_ssh(nome_o_host: str) -> str | None:
    """Riga di comando ssh per un host salvato (da scrivere nel terminale)."""
    for x in host_ssh():
        if nome_o_host in (x["nome"], x["host"]):
            return "ssh " + (f"{x['utente']}@" if x["utente"] else "") + x["host"] + (f" -p {x['porta']}" if x["porta"] != 22 else "")
    return None


def registra(strumento: str, bersaglio: str, esito: str):
    try:
        with _lock, REGISTRO.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": int(time.time()), "strumento": strumento, "bersaglio": bersaglio[:120], "esito": esito[:160]}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def registro(n: int = 100) -> list[dict]:
    try:
        return [json.loads(r) for r in REGISTRO.read_text(encoding="utf-8").splitlines()[-n:]][::-1]
    except (OSError, ValueError):
        return []


def nmap_percorso() -> str | None:
    p = shutil.which("nmap")
    if p:
        return p
    for base in (r"C:\Program Files (x86)\Nmap", r"C:\Program Files\Nmap"):
        if (Path(base) / "nmap.exe").exists():
            return str(Path(base) / "nmap.exe")
    return None


# --------------------------------------------------------------------------- strumenti
def _porte(spec: str) -> list[int]:
    spec = (spec or "").strip().lower()
    if spec in ("", "top", "comuni"):
        return PORTE_TOP
    out: list[int] = []
    for parte in re.split(r"[,\s]+", spec):
        if not parte:
            continue
        m = re.fullmatch(r"(\d{1,5})(?:-(\d{1,5}))?", parte)
        if not m:
            raise ValueError(f"Porte non valide: «{parte}» (esempi: 22,80,443 oppure 1-1024).")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if not (1 <= a <= b <= 65535):
            raise ValueError("Le porte vanno da 1 a 65535.")
        out += range(a, b + 1)
    if len(out) > 2000:
        raise ValueError("Al massimo 2000 porte per volta.")
    return sorted(set(out))


def _banner(s: socket.socket, porta: int) -> str:
    try:
        if porta in (80, 81, 8000, 8008, 8080, 8081, 8083, 8123, 8888, 9000, 9090):
            s.sendall(b"HEAD / HTTP/1.0\r\nHost: x\r\n\r\n")
        s.settimeout(0.7)
        dati = s.recv(160).decode("utf-8", "replace")
        riga = next((l.strip() for l in dati.replace("\r", "").split("\n") if l.strip()), "")
        srv = re.search(r"(?im)^server:\s*(.+)$", dati)
        return (srv.group(1).strip() if srv else riga)[:70]
    except OSError:
        return ""


def _prova_porta(ip: str, porta: int, t: float = 0.7) -> tuple[int, str] | None:
    try:
        with socket.create_connection((ip, porta), timeout=t) as s:
            return porta, _banner(s, porta)
    except OSError:
        return None


def scansione_porte(host: str, spec: str, emit) -> str:
    controlla_ambito(host)
    ips = risolvi(host)
    porte = _porte(spec)
    tot = 0
    for ip in ips[:4]:
        emit(f"Scansione di {ip} ({len(porte)} porte)…")
        with ThreadPoolExecutor(max_workers=150) as ex:
            aperte = sorted(r for r in ex.map(lambda p: _prova_porta(ip, p), porte) if r)
        for p, b in aperte:
            try:
                nome = socket.getservbyport(p, "tcp")
            except OSError:
                nome = "?"
            emit(f"  {p:>5}/tcp  aperta  {nome:<12} {b}")
        emit(f"  {len(aperte)} porte aperte su {len(porte)} provate." if aperte else "  Nessuna porta aperta tra quelle provate.")
        tot += len(aperte)
    return f"{tot} porte aperte"


def _arp() -> dict[str, str]:
    out = {}
    try:
        if shutil.which("arp"):
            t = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=8, creationflags=0x08000000 if shutil.os.name == "nt" else 0).stdout
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+(?:\S+\s+)?([0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5})", t):
                out[m.group(1)] = m.group(2).lower().replace("-", ":")
    except Exception:  # noqa: BLE001
        pass
    return out


def scansione_rete(rete: str, emit) -> str:
    rete = (rete or "").strip() or (str(reti_locali()[0]) if reti_locali() else "")
    if not rete:
        raise ValueError("Non trovo una rete a cui sei collegato: scrivila (es. 192.168.1.0/24).")
    n = ipaddress.ip_network(rete, strict=False)
    if n.version != 4 or n.num_addresses > 1024:
        raise ValueError("Una rete IPv4 fino a /22 (1024 indirizzi) per volta.")
    controlla_ambito(str(n.network_address))
    controlla_ambito(str(n.broadcast_address))
    emit(f"Cerco i dispositivi su {n} (porte comuni, senza pacchetti speciali)…")
    comuni = [22, 53, 80, 135, 139, 443, 445, 515, 554, 631, 1883, 3389, 5000, 5900, 8006, 8080, 8123, 8443, 9100, 32400]

    def sonda(ip):
        ip = str(ip)
        ap = [p for p in comuni if _prova_porta(ip, p, 0.4)]
        return ip, ap
    trovati = {}
    with ThreadPoolExecutor(max_workers=200) as ex:
        for ip, ap in ex.map(sonda, n.hosts()):
            if ap:
                trovati[ip] = ap
    mac = _arp()
    for ip in mac:   # chi ha risposto all'ARP ma non ha porte comuni aperte c'è comunque
        if ipaddress.ip_address(ip) in n and ip not in trovati:
            trovati[ip] = []
    for ip in sorted(trovati, key=lambda x: ipaddress.ip_address(x)):
        try:
            nome = socket.gethostbyaddr(ip)[0]
        except OSError:
            nome = ""
        emit(f"  {ip:<15} {mac.get(ip, '-'):<17} {nome[:28]:<28} {','.join(map(str, trovati[ip])) or 'nessuna porta comune'}")
    return f"{len(trovati)} dispositivi"


def sottorete(testo: str) -> str:
    n = ipaddress.ip_network(testo.strip(), strict=False)
    h = list(n.hosts())
    righe = [f"Rete: {n.network_address}/{n.prefixlen}", f"Maschera: {n.netmask}", f"Wildcard: {n.hostmask}"]
    if n.version == 4:
        righe += [f"Broadcast: {n.broadcast_address}", f"Indirizzi utilizzabili: {max(n.num_addresses - 2, 0) if n.prefixlen < 31 else n.num_addresses}"]
    if h:
        righe.append(f"Primo/ultimo: {h[0]} – {h[-1]}")
    righe.append("Privata: " + ("sì" if n.is_private else "no"))
    return "\n".join(righe)


def hash_testo(testo: str) -> str:
    b = testo.encode("utf-8")
    return "\n".join(f"{a.upper():<7} {hashlib.new(a, b).hexdigest()}" for a in ("md5", "sha1", "sha256", "sha512"))


def base64_conv(testo: str, azione: str) -> str:
    if azione == "decodifica":
        try:
            return base64.b64decode(testo.strip() + "=" * (-len(testo.strip()) % 4)).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            raise ValueError("Non è un base64 valido.")
    return base64.b64encode(testo.encode("utf-8")).decode()


def password(lunghezza: int = 20, simboli: bool = True) -> str:
    n = max(8, min(128, int(lunghezza)))
    alfabeto = string.ascii_letters + string.digits + ("!@#$%^&*()-_=+[]{}" if simboli else "")
    while True:
        p = "".join(secrets.choice(alfabeto) for _ in range(n))
        if any(c.islower() for c in p) and any(c.isupper() for c in p) and any(c.isdigit() for c in p):
            return p


def nmap_esegui(host: str, profilo: str, emit) -> str:
    exe = nmap_percorso()
    if not exe:
        raise RuntimeError("nmap non è installato su questo computer (vedi Impostazioni → Toolkit IT → nmap).")
    controlla_ambito(host)
    if not HOST_OK.match(host) or host.startswith("-"):
        raise ValueError("Indirizzo non valido.")
    opz = {"veloce": ["-T4", "-F"], "servizi": ["-T4", "-sV", "--top-ports", "100"], "completo": ["-T4", "-p-"]}.get(profilo, ["-T4", "-F"])
    emit(f"nmap {' '.join(opz)} {host}")
    p = subprocess.Popen([exe, "-sT", "--max-retries", "1", *opz, host], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                         creationflags=0x08000000 if shutil.os.name == "nt" else 0)
    t0 = time.time()
    for riga in p.stdout:
        emit(riga.rstrip())
        if time.time() - t0 > 900:
            p.kill()
            emit("(fermato dopo 15 minuti)")
            break
    p.wait()
    return "nmap finito"


# --------------------------------------------------------------------------- catalogo per l'interfaccia
def _t():
    from alisai.tools import tecnico
    return tecnico


def _p(i, et, ph="", d="", area=False):
    return {"id": i, "etichetta": et, "ph": ph, "def": d, **({"area": True} if area else {})}


def _x():
    from alisai import toolkit_extra
    return toolkit_extra


STRUMENTI = [
    {"id": "ping", "nome": "Ping", "gruppo": "Diagnostica", "icona": "📶", "desc": "Perdita di pacchetti e tempi di risposta verso un indirizzo.",
     "params": [_p("host", "Indirizzo o nome", "192.168.1.1", "1.1.1.1")], "f": lambda p, e: _t().rete_ping(p["host"])},
    {"id": "traccia", "nome": "Traceroute", "gruppo": "Diagnostica", "icona": "🧭", "desc": "Il percorso dei pacchetti: dove si perde o rallenta.",
     "params": [_p("host", "Indirizzo o nome", "google.com", "1.1.1.1")], "f": lambda p, e: _t().rete_traccia(p["host"])},
    {"id": "dns", "nome": "DNS", "gruppo": "Diagnostica", "icona": "🔎", "desc": "Risoluzione di un nome con il DNS di sistema, 1.1.1.1 e 8.8.8.8.",
     "params": [_p("nome", "Nome", "google.com", "google.com")], "f": lambda p, e: _t().rete_dns(p["nome"])},
    {"id": "porta", "nome": "Porta TCP", "gruppo": "Diagnostica", "icona": "🔌", "desc": "Controlla se una porta è raggiungibile e in quanto tempo.",
     "params": [_p("host", "Indirizzo", "192.168.1.10"), _p("porta", "Porta", "443", "443")], "f": lambda p, e: _t().rete_porta(p["host"], int(p["porta"]))},
    {"id": "http", "nome": "Sito / HTTPS", "gruppo": "Diagnostica", "icona": "🌐", "desc": "Codice di risposta, tempi, reindirizzamenti e scadenza del certificato.",
     "params": [_p("url", "Indirizzo", "https://esempio.it", "https://")], "f": lambda p, e: _t().rete_http(p["url"])},
    {"id": "mtu", "nome": "MTU", "gruppo": "Diagnostica", "icona": "📏", "desc": "MTU massima verso un indirizzo (VPN, PPPoE, frammentazione).",
     "params": [_p("host", "Indirizzo", "1.1.1.1", "1.1.1.1")], "f": lambda p, e: _t().rete_mtu(p["host"])},
    {"id": "rotte", "nome": "IP e rotte", "gruppo": "Questo computer", "icona": "🗺", "desc": "Indirizzi, rotte, gateway e DNS di questa macchina.", "params": [], "f": lambda p, e: _t().rete_rotte()},
    {"id": "ascolto", "nome": "Porte in ascolto", "gruppo": "Questo computer", "icona": "👂", "desc": "Porte in ascolto e connessioni aperte.", "params": [], "f": lambda p, e: _t().rete_ascolto()},
    {"id": "vicini", "nome": "Vicini (ARP)", "gruppo": "Questo computer", "icona": "👥", "desc": "Dispositivi già visti nella rete (IP e MAC).", "params": [], "f": lambda p, e: _t().rete_vicini()},
    {"id": "ippubblico", "nome": "IP pubblico", "gruppo": "Questo computer", "icona": "📍", "desc": "Indirizzo pubblico, provider e città di uscita.", "params": [], "f": lambda p, e: _t().rete_ip_pubblico()},
    {"id": "wifi", "nome": "Wi-Fi", "gruppo": "Questo computer", "icona": "📡", "desc": "Rete, segnale e velocità del Wi-Fi (Windows).", "params": [], "f": lambda p, e: _t().rete_wifi()},
    {"id": "scanrete", "nome": "Scansione rete", "gruppo": "Scansione (tua rete)", "icona": "🕸", "desc": "Dispositivi attivi nella tua rete con MAC, nome e porte comuni.",
     "params": [_p("rete", "Rete (vuoto = la tua)", "192.168.1.0/24")], "f": lambda p, e: scansione_rete(p.get("rete", ""), e)},
    {"id": "scanporte", "nome": "Scansione porte", "gruppo": "Scansione (tua rete)", "icona": "🚪", "desc": "Porte aperte di un host della tua rete, con il banner dei servizi.",
     "params": [_p("host", "Host", "192.168.1.10"), _p("porte", "Porte (vuoto = le più comuni)", "22,80,443 oppure 1-1024")], "f": lambda p, e: scansione_porte(p["host"], p.get("porte", ""), e)},
    {"id": "nmap", "nome": "nmap", "gruppo": "Scansione (tua rete)", "icona": "🛰", "desc": "Se nmap è installato: scansione veloce, dei servizi o completa (solo sulla tua rete).", "richiede": "nmap",
     "params": [_p("host", "Host", "192.168.1.10"), {"id": "profilo", "etichetta": "Profilo", "ph": "", "def": "veloce", "scelte": ["veloce", "servizi", "completo"]}],
     "f": lambda p, e: nmap_esegui(p["host"], p.get("profilo", "veloce"), e)},
    {"id": "sottorete", "nome": "Calcolo sottorete", "gruppo": "Utilità offline", "icona": "🧮", "desc": "Maschera, broadcast, indirizzi utilizzabili di una rete CIDR.",
     "params": [_p("rete", "Rete CIDR", "192.168.1.0/24", "192.168.1.0/24")], "f": lambda p, e: sottorete(p["rete"])},
    {"id": "hash", "nome": "Hash", "gruppo": "Utilità offline", "icona": "#️⃣", "desc": "MD5, SHA-1, SHA-256 e SHA-512 di un testo.", "params": [_p("testo", "Testo")], "f": lambda p, e: hash_testo(p["testo"])},
    {"id": "base64", "nome": "Base64", "gruppo": "Utilità offline", "icona": "🔤", "desc": "Codifica o decodifica base64.",
     "params": [_p("testo", "Testo"), {"id": "azione", "etichetta": "Azione", "ph": "", "def": "codifica", "scelte": ["codifica", "decodifica"]}], "f": lambda p, e: base64_conv(p["testo"], p.get("azione", "codifica"))},
    {"id": "password", "nome": "Password casuale", "gruppo": "Utilità offline", "icona": "🔑", "desc": "Genera una password robusta sul tuo computer.",
     "params": [_p("lunghezza", "Lunghezza", "20", "20")], "f": lambda p, e: password(int(p.get("lunghezza") or 20))},
    {"id": "json", "nome": "JSON", "gruppo": "Utilità offline", "icona": "{ }", "desc": "Formatta, minimizza o valida un JSON.",
     "params": [_p("testo", "JSON", '{"a":1}', area=True), {"id": "azione", "etichetta": "Azione", "ph": "", "def": "formatta", "scelte": ["formatta", "minimizza", "valida"]}],
     "f": lambda p, e: _x().json_fmt(p["testo"], p.get("azione", "formatta"))},
    {"id": "epoch", "nome": "Data ↔ epoch", "gruppo": "Utilità offline", "icona": "🕓", "desc": "Da timestamp Unix a data (UTC e locale) e viceversa. Vuoto = adesso.",
     "params": [_p("valore", "Epoch o data", "1700000000 oppure 2026-11-02 08:00")], "f": lambda p, e: _x().epoch_conv(p.get("valore", ""))},
    {"id": "urlconv", "nome": "URL encode", "gruppo": "Utilità offline", "icona": "🔗", "desc": "Codifica o decodifica un testo per gli indirizzi web.",
     "params": [_p("testo", "Testo", area=True), {"id": "azione", "etichetta": "Azione", "ph": "", "def": "codifica", "scelte": ["codifica", "decodifica"]}],
     "f": lambda p, e: _x().url_conv(p["testo"], p.get("azione", "codifica"))},
    {"id": "uuid", "nome": "UUID", "gruppo": "Utilità offline", "icona": "🆔", "desc": "Genera identificatori UUID casuali.",
     "params": [_p("quanti", "Quanti", "5", "5")], "f": lambda p, e: _x().uuid_gen(p.get("quanti") or 5)},
    {"id": "confronta", "nome": "Confronta testi", "gruppo": "Utilità offline", "icona": "⇆", "desc": "Differenze riga per riga tra due testi (configurazioni, log).",
     "params": [_p("a", "Testo A", area=True), _p("b", "Testo B", area=True)], "f": lambda p, e: _x().confronta(p["a"], p["b"])},
    {"id": "regex", "nome": "Prova regex", "gruppo": "Utilità offline", "icona": "🧪", "desc": "Prova un'espressione regolare su un testo.",
     "params": [_p("pattern", "Schema", r"\d{1,3}(\.\d{1,3}){3}"), _p("testo", "Testo", area=True), _p("flags", "Opzioni (i m s)", "i")],
     "f": lambda p, e: _x().regex_prova(p["pattern"], p["testo"], p.get("flags", ""))},
    {"id": "ipconv", "nome": "IP ↔ numero", "gruppo": "Utilità offline", "icona": "🔢", "desc": "Un IP in decimale, esadecimale, binario (e record PTR) o il contrario.",
     "params": [_p("testo", "IP o numero", "192.168.1.10")], "f": lambda p, e: _x().ip_conv(p["testo"])},
    {"id": "jwt", "nome": "Leggi JWT", "gruppo": "Utilità offline", "icona": "🎫", "desc": "Mostra intestazione e contenuto di un token JWT (senza verificarlo).",
     "params": [_p("testo", "Token", "eyJ…", area=True)], "f": lambda p, e: _x().jwt_leggi(p["testo"])},
    {"id": "portanota", "nome": "Porte note", "gruppo": "Utilità offline", "icona": "📖", "desc": "A cosa serve una porta (443, 3389…) o quali porte ha un servizio (ssh, mqtt…).",
     "params": [_p("testo", "Numero o nome", "3389")], "f": lambda p, e: _x().porta_nota(p["testo"])},
]
_PER_ID = {s["id"]: s for s in STRUMENTI}


def catalogo() -> list[dict]:
    nm = bool(nmap_percorso())
    return [{**{k: v for k, v in s.items() if k != "f"}, "disponibile": nm if s.get("richiede") == "nmap" else True} for s in STRUMENTI]


def _fine_job(j: dict, ok: bool):
    j["finito"], j["ok"] = True, ok


def avvia(id_: str, params: dict) -> str:
    s = _PER_ID.get(id_)
    if not s:
        raise ValueError("Strumento sconosciuto.")
    params = {k: str(v).strip() for k, v in (params or {}).items()}
    for p in s["params"]:
        v = params.get(p["id"], p["def"])
        if p["id"] in ("host", "nome", "rete", "url") and v and not HOST_OK.match(v if p["id"] != "url" else re.sub(r"[?#].*$", "", v).replace("https://", "").replace("http://", "")):
            raise ValueError(f"«{p['etichetta']}» non valido.")
        params.setdefault(p["id"], p["def"])
    while len(JOBS) > 30:
        JOBS.pop(next(iter(JOBS)))
    jid = uuid.uuid4().hex[:10]
    j = JOBS[jid] = {"righe": [], "finito": False, "ok": True, "t": time.time(), "strumento": id_}

    def emit(riga: str):
        j["righe"].extend(str(riga).split("\n"))
        del j["righe"][:-2000]

    def lavoro():
        esito = "ok"
        try:
            r = s["f"](params, emit)
            if isinstance(r, str) and r:
                emit(r)
            esito = (r or "ok")[:100] if isinstance(r, str) else "ok"
            _fine_job(j, True)
        except (PermissionError, ValueError, RuntimeError) as e:
            emit(f"✖ {e}")
            esito = f"rifiutato: {e}"[:150]
            _fine_job(j, False)
        except Exception as e:  # noqa: BLE001
            log.warning("toolkit %s", id_, exc_info=True)
            emit(f"✖ Non è andata: {str(e)[:160]}")
            esito = f"errore: {e}"[:150]
            _fine_job(j, False)
        registra(id_, ", ".join(f"{k}={v}" for k, v in params.items())[:120], esito)
    threading.Thread(target=lavoro, daemon=True, name=f"toolkit-{id_}").start()
    return jid


def esegui_sync(id_: str, params: dict, attesa: float = 90.0) -> tuple[bool, str]:
    """Per Alisa: lancia uno strumento e aspetta il risultato (o ne restituisce la parte pronta dopo `attesa` secondi)."""
    jid = avvia(id_, params)
    j = JOBS[jid]
    fine = time.time() + attesa
    while not j["finito"] and time.time() < fine:
        time.sleep(0.3)
    testo = "\n".join(j["righe"])[-6000:]
    return j["ok"], (testo or "(nessun output)") + ("" if j["finito"] else "\n… (ancora in corso: il resto compare nel pannello Toolkit IT)")


def ultimo_job() -> tuple[str, str, bool]:
    """(strumento, testo, finito) dell'ultima esecuzione, anche se lanciata dal pannello."""
    if not JOBS:
        return "", "", True
    j = JOBS[next(reversed(JOBS))]
    return j["strumento"], "\n".join(j["righe"])[-6000:], j["finito"]


def job(jid: str, da: int = 0) -> dict:
    j = JOBS.get(jid)
    if not j:
        return {"righe": [], "finito": True, "ok": False, "n": 0}
    return {"righe": j["righe"][da:], "finito": j["finito"], "ok": j["ok"], "n": len(j["righe"])}
