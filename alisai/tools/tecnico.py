"""Strumenti da tecnico di rete e IT: ping, traceroute, rotte, DNS, porte, HTTP/SSL, MTU, speedtest Ookla (server italiano
vicino) e un test completo di rete, domotica, PC in uso, server Unraid e servizi di Alisa.

Sul server i comandi di rete girano sull'host Unraid (la rete vera di casa, non quella del container); su Windows
(versione standalone) girano sul PC. Tutto è in sola lettura, gli indirizzi sono validati e non passano mai da una shell."""
from __future__ import annotations

import re
import shlex
import socket
import ssl
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests

from alisai.tools import REGISTRY, tool

WIN = sys.platform == "win32"
_HOST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,252}$")


def _host(h: str) -> str:
    h = (h or "").strip().replace("https://", "").replace("http://", "").split("/")[0]
    if not _HOST.match(h):
        raise ValueError(f"indirizzo non valido: {h!r}")
    return h


def _sh(args: list[str], timeout: int = 60) -> str:
    """Esegue un comando (senza shell). Sul server: sull'host Unraid; su Windows: in locale."""
    if sys.platform == "linux":
        from alisai.tools import unraid
        return unraid.host(" ".join(shlex.quote(a) for a in args), timeout)
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, errors="replace",
                       creationflags=0x08000000 if WIN else 0)
    return (r.stdout + (("\n" + r.stderr) if r.stderr.strip() else "")).strip()


def _sh_linux(script: str, timeout: int = 60) -> str:
    return _sh(["sh", "-c", script], timeout)


# ------------------------------------------------------------------ ping e percorso
def _ping_stats(host: str, n: int = 5) -> dict:
    """{'loss': %, 'min','avg','max': ms (o None)}."""
    host = _host(host)
    n = max(1, min(int(n), 50))
    out = _sh(["ping", "-n", str(n), host] if WIN else ["ping", "-c", str(n), "-W", "2", "-i", "0.2" if n > 3 else "1", host], 20 + n * 2)
    loss = re.search(r"(\d+(?:\.\d+)?)%\s*(?:packet loss|persi|loss|di perdita)", out, re.I)
    mm = re.search(r"=\s*([\d.]+)/([\d.]+)/([\d.]+)", out)
    if mm:
        mn, av, mx = (float(x) for x in mm.groups())
    else:
        w = re.search(r"(?:Minimo|Minimum)\s*=\s*(\d+)\s*ms.*?(?:Massimo|Maximum)\s*=\s*(\d+)\s*ms.*?(?:Medio|Average)\s*=\s*(\d+)\s*ms", out, re.I | re.S)
        mn, mx, av = (float(w.group(1)), float(w.group(2)), float(w.group(3))) if w else (None, None, None)
    return {"loss": float(loss.group(1)) if loss else (0.0 if mn is not None else 100.0), "min": mn, "avg": av, "max": mx, "raw": out}


@tool("Ping verso un indirizzo o un nome (es. google.com, 192.168.1.1): perdita di pacchetti e tempi di risposta.",
      host="Indirizzo IP o nome", pacchetti="Quanti pacchetti (1-50)")
def rete_ping(host: str, pacchetti: int = 5) -> str:
    s = _ping_stats(host, pacchetti)
    riga = (f"Perdita {s['loss']:.0f}% · min {s['min']:.0f} / medio {s['avg']:.0f} / max {s['max']:.0f} ms" if s["avg"] is not None
            else f"Nessuna risposta (perdita {s['loss']:.0f}%)")
    return f"{riga}\n\n{s['raw'][-900:]}"


@tool("Traccia il percorso dei pacchetti fino a un indirizzo (traceroute): mostra dove si perde o rallenta la connessione.",
      host="Indirizzo IP o nome")
def rete_traccia(host: str) -> str:
    host = _host(host)
    if WIN:
        return _sh(["tracert", "-d", "-h", "18", "-w", "1500", host], 120)
    out = _sh(["traceroute", "-n", "-w", "2", "-q", "1", "-m", "18", host], 90)
    return out if "not found" not in out else _sh(["tracepath", "-n", host], 90)


def _gateway() -> str:
    try:
        if WIN:
            m = re.search(r"0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", _sh(["route", "print", "-4"]))
        else:
            m = re.search(r"default via (\S+)", _sh(["ip", "route", "show", "default"]))
        return m.group(1) if m else ""
    except Exception:  # noqa: BLE001
        return ""


@tool("Mostra indirizzi IP, tabella di routing (ip route), gateway e DNS di questa macchina.")
def rete_rotte() -> str:
    if WIN:
        return _sh(["ipconfig", "/all"], 30)[:3500] + "\n\n" + _sh(["route", "print", "-4"], 30)[:2500]
    return _sh_linux("ip -br addr; echo; ip route; echo; echo 'DNS:'; cat /etc/resolv.conf | grep -v '^#'; echo; ip -s link | head -30")


@tool("Prova la risoluzione DNS di un nome con il DNS di sistema e con 1.1.1.1 e 8.8.8.8, con i tempi.",
      nome="Nome da risolvere, es. google.com")
def rete_dns(nome: str = "google.com") -> str:
    nome = _host(nome)
    righe = []
    t0 = time.time()
    try:
        ips = sorted({a[4][0] for a in socket.getaddrinfo(nome, None)})
        righe.append(f"DNS di sistema: {', '.join(ips[:4])}  ({(time.time() - t0) * 1000:.0f} ms)")
    except OSError as e:
        righe.append(f"DNS di sistema: ERRORE ({e})")
    gw = _gateway()
    for r in [x for x in (gw, "1.1.1.1", "8.8.8.8") if x]:
        t0 = time.time()
        try:
            if WIN:
                out = _sh(["nslookup", nome, r], 15)
                ok = "Address" in out and "timed out" not in out.lower()
                res = " ".join([a for a in re.findall(r"\b(\d+\.\d+\.\d+\.\d+)\b", out) if a != r][:2]) if ok else ""
            else:
                res = _sh(["dig", "+short", "+time=2", "+tries=1", f"@{r}", nome], 10).replace("\n", " ")
                ok = bool(res) and "timed out" not in res
            righe.append(f"DNS {r}{' (router)' if r == gw else ''}: {res if ok else 'nessuna risposta'}  ({(time.time() - t0) * 1000:.0f} ms)")
        except Exception as e:  # noqa: BLE001
            righe.append(f"DNS {r}: {str(e)[:80]}")
    return "\n".join(righe)


@tool("Controlla se una porta TCP di un indirizzo è raggiungibile (es. 192.168.1.10 porta 8765) e in quanto tempo.",
      host="Indirizzo IP o nome", porta="Numero della porta")
def rete_porta(host: str, porta: int) -> str:
    host = _host(host)
    t0 = time.time()
    try:
        with socket.create_connection((host, int(porta)), timeout=4):
            return f"{host}:{porta} APERTA ({(time.time() - t0) * 1000:.0f} ms)"
    except OSError as e:
        return f"{host}:{porta} NON raggiungibile ({e})"


@tool("Controlla un sito o un servizio web: codice di risposta, tempo, reindirizzamenti e scadenza del certificato HTTPS.",
      url="Indirizzo, es. https://www.google.com")
def rete_http(url: str) -> str:
    if not re.match(r"https?://", url):
        url = "https://" + url
    t0 = time.time()
    try:
        r = requests.get(url, timeout=10, headers={"User-Agent": "AlisAI-diagnostica"})
    except requests.RequestException as e:
        return f"{url}: ERRORE ({str(e)[:160]})"
    out = [f"{url} -> {r.status_code} in {(time.time() - t0) * 1000:.0f} ms, {len(r.content) / 1024:.0f} KB, server: {r.headers.get('server', '?')}"]
    if r.history:
        out.append("Reindirizzamenti: " + " -> ".join(h.url for h in r.history) + f" -> {r.url}")
    if r.url.startswith("https://"):
        host = r.url.split("/")[2].split(":")[0]
        try:
            with socket.create_connection((host, 443), timeout=5) as sk, ssl.create_default_context().wrap_socket(sk, server_hostname=host) as s:
                scad = datetime.strptime(s.getpeercert()["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                out.append(f"Certificato valido fino al {scad:%d/%m/%Y} ({(scad - datetime.now(timezone.utc)).days} giorni)")
        except Exception as e:  # noqa: BLE001
            out.append(f"Certificato: {str(e)[:120]}")
    return "\n".join(out)


@tool("Trova la MTU massima del collegamento verso un indirizzo (utile per problemi di frammentazione, VPN, PPPoE).",
      host="Indirizzo, di solito 1.1.1.1")
def rete_mtu(host: str = "1.1.1.1") -> str:
    host = _host(host)

    def passa(size: int) -> bool:
        out = _sh(["ping", "-n", "1", "-w", "1500", "-f", "-l", str(size), host] if WIN else ["ping", "-c", "1", "-W", "2", "-M", "do", "-s", str(size), host], 12)
        return bool(re.search(r"ttl=", out, re.I)) and "frag" not in out.lower()
    if not passa(500):
        return f"{host} non risponde al ping: impossibile misurare la MTU."
    lo, hi = 500, 1472
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if passa(mid) else (lo, mid - 1)
    mtu = lo + 28
    return f"MTU massima verso {host}: {mtu} byte" + (" (normale: Ethernet pura)" if mtu >= 1500 else " (tipico di una linea PPPoE: normale)" if mtu >= 1480 else " — più bassa del normale: possibile VPN, tunnel o router da controllare")


@tool("Elenca le porte in ascolto e le connessioni aperte di questa macchina.")
def rete_ascolto() -> str:
    if WIN:
        out = _sh(["netstat", "-ano", "-p", "tcp"], 20)
        return "\n".join(l for l in out.splitlines() if "LISTENING" in l or "Proto" in l)[:3500]
    return _sh_linux("ss -tulpn | head -45; echo; ss -s")


@tool("Mostra i dispositivi vicini nella rete (tabella ARP: IP e indirizzi MAC già visti).")
def rete_vicini() -> str:
    return _sh(["arp", "-a"], 15)[:3500] if WIN else _sh_linux("ip neigh | sort | head -60")


@tool("Mostra l'indirizzo IP pubblico, il provider (ISP) e la città da cui esce la connessione.")
def rete_ip_pubblico() -> str:
    try:
        j = requests.get("https://ipinfo.io/json", timeout=6).json()
        return f"IP pubblico {j.get('ip')} · provider {j.get('org', '?')} · {j.get('city', '?')} ({j.get('region', '')}, {j.get('country', '')})"
    except Exception as e:  # noqa: BLE001
        return f"Non riesco a leggere l'IP pubblico: {str(e)[:100]}"


@tool("Mostra lo stato del Wi-Fi del PC (rete, segnale, velocità di collegamento). Solo su Windows.")
def rete_wifi() -> str:
    if not WIN:
        from alisai.tools import rete   # il server è via cavo: il Wi-Fi che interessa è quello dell'access point di casa
        return rete.rete_access_point()
    return _sh(["netsh", "wlan", "show", "interfaces"], 15)[:2500] or "Nessuna scheda Wi-Fi attiva."


# ------------------------------------------------------------------ speedtest Ookla con server italiano vicino
def _server_italiani(citta: list[str]) -> list[dict]:
    """Server Ookla in Italia. L'elenco globale di speedtest.net a volte propone server lontanissimi (per colpa della geolocalizzazione
    dell'IP del provider): qui si cercano per città sul dominio c.speedtest.net e si tengono solo quelli con codice IT."""
    import xml.etree.ElementTree as ET
    trovati: dict[str, dict] = {}
    for q in citta:
        try:
            r = requests.get("https://c.speedtest.net/speedtest-servers-static.php", params={"search": q}, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            for sv in ET.fromstring(r.content).iter("server"):
                if sv.get("cc") == "IT" and sv.get("id"):
                    trovati[sv.get("id")] = dict(sv.attrib)
        except Exception:  # noqa: BLE001
            continue
    return list(trovati.values())


def _speedtest(emit=None) -> dict:
    """Test di velocità sulla rete Ookla (speedtest.net): fra i server italiani si sceglie quello con meno latenza."""
    try:
        import speedtest
    except ImportError as e:
        raise RuntimeError("manca il modulo speedtest-cli (pip install speedtest-cli)") from e
    say = emit or (lambda *_: None)
    cfg = REGISTRY.context.get("cfg")
    citta = (cfg.get_path("rete.citta_speedtest", None) if cfg else None) or ["Roma", "Milano", "Torino", "Bologna", "Firenze", "Napoli", "Bari"]
    say("Cerco i server Ookla in Italia…")
    s = speedtest.Speedtest(secure=True)
    cand = _server_italiani(list(citta))
    if not cand:
        s.get_servers()
        cand = [x for lst in s.servers.values() for x in lst if x.get("cc") == "IT"] or [x for lst in s.servers.values() for x in lst]
    lat0, lon0 = s.lat_lon
    for x in cand:
        try:
            x["d"] = speedtest.distance((lat0, lon0), (float(x["lat"]), float(x["lon"])))
        except Exception:  # noqa: BLE001
            x["d"] = 9999
    cand = sorted(cand, key=lambda x: x["d"])[:14]
    say(f"Misuro la latenza verso {len(cand)} server italiani…")
    best = s.get_best_server(cand)
    say(f"Server scelto: {best['sponsor']} ({best['name']}) · scarico…")
    s.download(threads=None)
    say("Carico…")
    s.upload(threads=None, pre_allocate=False)
    r = s.results.dict()
    return {"server": f"{best['sponsor']} — {best['name']}, {best.get('country', 'Italia')}", "km": round(best["d"]), "ping": round(r["ping"], 1),
            "down": round(r["download"] / 1e6, 1), "up": round(r["upload"] / 1e6, 1), "ip": r.get("client", {}).get("ip", ""), "isp": r.get("client", {}).get("isp", "")}

@tool("Misura la velocità di Internet (download, upload, ping) con Ookla Speedtest, scegliendo un server italiano vicino. Dura circa un minuto.")
def rete_velocita() -> str:
    try:
        r = _speedtest()
    except Exception as e:  # noqa: BLE001
        return f"Speedtest non riuscito: {str(e)[:200]}"
    return fmt_velocita(r)


def fmt_velocita(r: dict) -> str:
    giudizio = "" if r["ping"] < 40 else " Il ping è alto per un server italiano vicino: controlla Wi-Fi/cavo, router e carico della rete mentre misuri."
    return (f"Server: {r['server']} (a circa {r['km']} km)\nPing {r['ping']} ms · Download {r['down']} Mbit/s · Upload {r['up']} Mbit/s\n"
            f"Provider {r['isp']} · IP {r['ip']}.{giudizio}")


# ------------------------------------------------------------------ test completo (a sezioni, per l'app e per la voce)
OK, WARN, KO, INFO = "ok", "warn", "ko", "info"


def sez_rete(app=None, con_speedtest: bool = False) -> list[dict]:
    v: list[dict] = []
    gw = _gateway()
    v.append({"s": OK if gw else KO, "t": "Gateway (router)", "d": gw or "non trovato: nessuna rotta predefinita"})
    if gw:
        p = _ping_stats(gw, 8)
        v.append({"s": KO if p["loss"] >= 20 else WARN if p["loss"] > 0 or (p["avg"] or 0) > 15 else OK, "t": "Ping al router",
                  "d": f"{p['avg']:.0f} ms medio, perdita {p['loss']:.0f}%" if p["avg"] is not None else "nessuna risposta"})
    for h in ("1.1.1.1", "8.8.8.8"):
        p = _ping_stats(h, 10)
        if p["avg"] is None:
            v.append({"s": KO, "t": f"Ping Internet ({h})", "d": "nessuna risposta"})
        else:
            jit = (p["max"] or 0) - (p["min"] or 0)
            v.append({"s": KO if p["loss"] >= 10 else WARN if p["loss"] > 0 or p["avg"] > 60 or jit > 40 else OK, "t": f"Ping Internet ({h})",
                      "d": f"{p['avg']:.0f} ms medio (min {p['min']:.0f}, max {p['max']:.0f}), perdita {p['loss']:.0f}%"})
    for nome in ("google.com", "speedtest.net"):
        t0 = time.time()
        try:
            socket.getaddrinfo(nome, None)
            ms = (time.time() - t0) * 1000
            v.append({"s": OK if ms < 150 else WARN, "t": f"DNS {nome}", "d": f"{ms:.0f} ms"})
        except OSError as e:
            v.append({"s": KO, "t": f"DNS {nome}", "d": str(e)[:80]})
    v.append({"s": INFO, "t": "Connessione", "d": rete_ip_pubblico()})
    try:
        v.append({"s": INFO, "t": "MTU", "d": rete_mtu()})
    except Exception as e:  # noqa: BLE001
        v.append({"s": INFO, "t": "MTU", "d": str(e)[:80]})
    if con_speedtest:
        try:
            r = _speedtest()
            v.append({"s": WARN if r["ping"] > 40 or r["down"] < 20 else OK, "t": "Speedtest Ookla (Italia)",
                      "d": f"↓ {r['down']} · ↑ {r['up']} Mbit/s · ping {r['ping']} ms · {r['server']} ({r['km']} km)"})
        except Exception as e:  # noqa: BLE001
            v.append({"s": WARN, "t": "Speedtest Ookla", "d": f"non riuscito: {str(e)[:120]}"})
    return v


def sez_casa(app=None, **_) -> list[dict]:
    from alisai.tools.casa import _ha
    v: list[dict] = []
    try:
        url, h = _ha()
    except Exception as e:  # noqa: BLE001
        return [{"s": INFO, "t": "Home Assistant", "d": f"non configurato ({str(e)[:80]})"}]
    t0 = time.time()
    try:
        cfg = requests.get(f"{url}/api/config", headers=h, timeout=8).json()
        v.append({"s": OK if (time.time() - t0) < 1.5 else WARN, "t": "Home Assistant", "d": f"raggiungibile in {(time.time() - t0) * 1000:.0f} ms · versione {cfg.get('version', '?')} · {cfg.get('location_name', '')}"})
    except Exception as e:  # noqa: BLE001
        return [{"s": KO, "t": "Home Assistant", "d": f"NON raggiungibile: {str(e)[:120]}"}]
    st = requests.get(f"{url}/api/states", headers=h, timeout=15).json()
    v.append({"s": INFO, "t": "Entità", "d": f"{len(st)} in totale"})
    nd = [s for s in st if s["state"] in ("unavailable", "unknown") and s["entity_id"].split(".")[0] not in ("update", "automation", "button", "scene")]
    if nd:
        v.append({"s": WARN if len(nd) < 10 else KO, "t": "Dispositivi non disponibili", "d": f"{len(nd)}: " + ", ".join(s["attributes"].get("friendly_name", s["entity_id"]) for s in nd[:8]) + ("…" if len(nd) > 8 else "")})
    else:
        v.append({"s": OK, "t": "Dispositivi non disponibili", "d": "nessuno"})
    luci = [s for s in st if s["entity_id"].startswith("light.")]
    v.append({"s": INFO, "t": "Luci", "d": f"{sum(1 for s in luci if s['state'] == 'on')} accese su {len(luci)}"})
    bat = []
    for s in st:
        try:
            if s["attributes"].get("device_class") == "battery" and float(s["state"]) < 20:
                bat.append(f"{s['attributes'].get('friendly_name', s['entity_id'])} {s['state']}%")
        except (ValueError, TypeError):
            pass
    v.append({"s": WARN if bat else OK, "t": "Batterie", "d": ", ".join(bat) if bat else "nessuna sotto il 20%"})
    try:
        log = requests.get(f"{url}/api/error_log", headers=h, timeout=10).text.splitlines()[-300:]
        err = [l for l in log if " ERROR " in l]
        v.append({"s": WARN if err else OK, "t": "Registro errori di HA", "d": (f"{len(err)} errori recenti, ultimo: {err[-1][:150]}" if err else "nessun errore recente")})
    except Exception:  # noqa: BLE001
        pass
    return v


def sez_pc(app=None, **_) -> list[dict]:
    v: list[dict] = []
    pcs = [c for c in (getattr(app, "clients", {}) or {}).values() if getattr(c, "kind", "") in ("pc", "gpu")]
    if not pcs and not WIN:
        return [{"s": WARN, "t": "PC", "d": "nessun PC collegato ad Alisa (programma chiuso o PC spento)"}]
    for c in pcs:
        o = c.ollama or {}
        v.append({"s": OK, "t": f"PC di {c.user or c.name}", "d": "collegato"})
        cpu = o.get("cpu") or {}
        if cpu:
            v.append({"s": WARN if (cpu.get("uso") or 0) > 85 or (cpu.get("ram") or 0) > 90 else OK, "t": "CPU e RAM", "d": f"CPU {cpu.get('uso')}% · RAM {cpu.get('ram')}%"})
        if o.get("gpu"):
            t = o.get("temp") or 0
            v.append({"s": KO if t >= 85 else WARN if t >= 78 or o.get("occupato") else OK, "t": o["gpu"],
                      "d": f"uso {o.get('uso', '—')}% · VRAM {round((o.get('vram_usata') or 0) / 1024, 1)}/{round((o.get('vram_tot') or 0) / 1024, 1)} GB · {t}°C · {o.get('watt', '—')} W" + (" · IN USO (gioco/carico)" if o.get("occupato") else "")})
        v.append({"s": OK if o.get("ok") else WARN, "t": "Motore AI (Ollama) del PC", "d": f"modello {o.get('model', '?')} · in memoria: {', '.join(m['nome'] for m in o.get('caricati', [])) or 'nessuno'}"})
    if WIN and not pcs:   # versione standalone: il PC è questa macchina
        try:
            import psutil
            v.append({"s": INFO, "t": "CPU e RAM", "d": f"CPU {psutil.cpu_percent(interval=.5)}% · RAM {psutil.virtual_memory().percent}%"})
            for p in psutil.disk_partitions():
                try:
                    u = psutil.disk_usage(p.mountpoint)
                except OSError:
                    continue   # unità senza supporto inserito
                v.append({"s": KO if u.percent > 95 else WARN if u.percent > 88 else OK, "t": f"Disco {p.device}", "d": f"{u.percent:.0f}% usato, {u.free / 1e9:.0f} GB liberi"})
        except Exception as e:  # noqa: BLE001
            v.append({"s": INFO, "t": "PC", "d": str(e)[:80]})
    return v


def sez_server(app=None, **_) -> list[dict]:
    if sys.platform != "linux":
        return [{"s": INFO, "t": "Server Unraid", "d": "non presente in questa installazione"}]
    from alisai.tools import unraid
    v: list[dict] = []
    try:
        for d in unraid.disks_info():
            t = int(d["temp"]) if str(d.get("temp", "")).isdigit() else None
            ok = d["stato"] == "DISK_OK"
            v.append({"s": KO if not ok else WARN if (t or 0) >= 50 else OK, "t": f"Disco {d['nome']}", "d": f"{d['stato'].replace('DISK_', '')}" + (f" · {t}°C" if t is not None else " · in standby")})
    except Exception as e:  # noqa: BLE001
        v.append({"s": WARN, "t": "Dischi", "d": str(e)[:100]})
    for titolo, fn in (("Stato server", unraid.server_stato), ("Container Docker", unraid.docker_lista), ("Schede video", unraid.schede_video)):
        try:
            v.append({"s": INFO, "t": titolo, "d": str(fn())[:700]})
        except Exception as e:  # noqa: BLE001
            v.append({"s": WARN, "t": titolo, "d": str(e)[:100]})
    try:
        n = str(unraid.server_notifiche())
        v.append({"s": WARN if re.search(r"warning|alert", n, re.I) else OK, "t": "Notifiche di Unraid", "d": n[:500]})
    except Exception:  # noqa: BLE001
        pass
    try:
        free = _sh_linux("df -h / /mnt/cache 2>/dev/null | tail -n +2; echo; free -m | head -2; uptime")
        v.append({"s": INFO, "t": "Spazio, RAM, carico", "d": free[:600]})
    except Exception:  # noqa: BLE001
        pass
    return v


def sez_alisa(app=None, **_) -> list[dict]:
    v: list[dict] = []
    if app is None:
        return v
    for b in app.brain.backends:
        try:
            ok = b.available()
        except Exception:  # noqa: BLE001
            ok = False
        v.append({"s": OK if ok else WARN, "t": f"Cervello: {b.label}", "d": f"{b.model} · {'pronto' if ok else 'non disponibile'}"})
    v.append({"s": OK if app.brain.claude_available else INFO, "t": "IA esterna", "d": f"{app.brain.cloud_nome} · modalità {app.brain.claude_policy}"})
    try:
        v.append({"s": INFO, "t": "Memoria", "d": f"{len(app.memory.facts())} fatti ricordati" if hasattr(app.memory, "facts") else "attiva"})
    except Exception:  # noqa: BLE001
        pass
    return v


SEZIONI = {"rete": ("Rete e Internet", sez_rete), "casa": ("Domotica (Home Assistant)", sez_casa), "pc": ("PC in uso", sez_pc),
           "server": ("Server Unraid", sez_server), "alisa": ("Alisa e i suoi cervelli", sez_alisa)}
ICONA = {OK: "✓", WARN: "⚠", KO: "✗", INFO: "·"}


def test_completo_dati(app=None, con_speedtest: bool = False, emit=None) -> list[dict]:
    """Esegue tutte le sezioni; emit(id, titolo, voci) viene chiamata a ogni sezione finita."""
    tot = []
    for sid, (titolo, fn) in SEZIONI.items():
        try:
            voci = fn(app, con_speedtest=con_speedtest)
        except Exception as e:  # noqa: BLE001
            voci = [{"s": WARN, "t": titolo, "d": f"controllo non riuscito: {str(e)[:150]}"}]
        tot.append({"id": sid, "titolo": titolo, "voci": voci})
        if emit:
            emit(sid, titolo, voci)
    return tot


def formatta(dati: list[dict]) -> str:
    righe = []
    for sez in dati:
        righe.append(f"\n== {sez['titolo']} ==")
        righe += [f" {ICONA[x['s']]} {x['t']}: {x['d']}" for x in sez["voci"]]
    ko = sum(1 for s in dati for x in s["voci"] if x["s"] == KO)
    warn = sum(1 for s in dati for x in s["voci"] if x["s"] == WARN)
    righe.insert(0, f"RISULTATO: {ko} problemi, {warn} avvisi." if ko or warn else "RISULTATO: tutto a posto.")
    return "\n".join(righe)


@tool("Test completo di tutto quello che Alisa vede: rete e Internet, Home Assistant, PC in uso, server Unraid e i suoi servizi. "
      "Restituisce problemi e avvisi.", con_speedtest="'si' per includere anche lo speedtest Ookla (aggiunge circa un minuto)")
def test_completo(con_speedtest: str = "no") -> str:
    return formatta(test_completo_dati(REGISTRY.context.get("app"), str(con_speedtest).lower() in ("si", "sì", "yes", "true", "1")))


# comandi disponibili nella sezione TECNICO dell'app: id -> (funzione, nomi dei parametri)
COMANDI = {
    "ping": (rete_ping, ["host", "pacchetti"]), "traccia": (rete_traccia, ["host"]), "rotte": (rete_rotte, []),
    "dns": (rete_dns, ["nome"]), "porta": (rete_porta, ["host", "porta"]), "http": (rete_http, ["url"]), "mtu": (rete_mtu, ["host"]),
    "ascolto": (rete_ascolto, []), "vicini": (rete_vicini, []), "ippub": (rete_ip_pubblico, []), "wifi": (rete_wifi, []),
    "velocita": (rete_velocita, []),
}
