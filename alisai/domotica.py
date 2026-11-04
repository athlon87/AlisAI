"""Collegamenti domotici alternativi (o in aggiunta) a Home Assistant: MQTT, UPnP/DLNA, openHAB, Philips Hue, IFTTT.

Niente pacchetti in più: MQTT è un piccolo client scritto qui (versione 3.1.1, solo QoS 0), UPnP usa socket e XML della libreria standard.
Regole di sicurezza: broker, openHAB, Hue e dispositivi UPnP solo nella rete di casa (indirizzi privati); IFTTT è l'unico che esce da casa
e lo fa solo con conferma dell'utente e dopo lo scudo dei dati sensibili. Le credenziali stanno in dati/account.json (alisai.servizi).
"""
from __future__ import annotations

import logging
import re
import socket
import ssl
import struct
import time
import uuid
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

import requests

from alisai import servizi
from alisai.n8n import ip_locale, url_lan_ok

log = logging.getLogger("domotica")


def _lan_host(host: str) -> bool:
    return url_lan_ok(f"http://{host}")


def _cred(sid: str) -> dict:
    return servizi.get(sid)


# ===================================================================== MQTT
def _stringa(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _lunghezza(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (128 if n else 0))
        if not n:
            return bytes(out)


def _leggi_esatto(s: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        parte = s.recv(n - len(buf))
        if not parte:
            raise ConnectionError("il broker ha chiuso il collegamento")
        buf += parte
    return buf


def _leggi_pacchetto(s: socket.socket) -> tuple[int, int, bytes]:
    """(tipo, flag, contenuto) di un pacchetto MQTT."""
    primo = _leggi_esatto(s, 1)[0]
    mult, lung = 1, 0
    for _ in range(4):
        b = _leggi_esatto(s, 1)[0]
        lung += (b & 127) * mult
        mult *= 128
        if not b & 128:
            break
    return primo >> 4, primo & 15, _leggi_esatto(s, lung) if lung else b""


def _mqtt_connetti() -> socket.socket:
    c = _cred("mqtt")
    broker = (c.get("broker") or "").strip()
    if not broker:
        raise RuntimeError("MQTT non è configurato (Impostazioni → Account → MQTT).")
    tls = broker.startswith("mqtts")
    host, _, porta = broker.replace("mqtts://", "").replace("mqtt://", "").partition(":")
    porta = int(porta or (8883 if tls else 1883))
    if not _lan_host(host):
        raise RuntimeError("Il broker MQTT non è nella rete di casa: AlisAI parla solo con broker locali.")
    s = socket.create_connection((host, porta), timeout=5)
    if tls or porta == 8883:
        ctx = ssl.create_default_context()
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE   # broker di casa con certificato autofirmato
        s = ctx.wrap_socket(s, server_hostname=host)
    utente, pw = c.get("utente", ""), c.get("password", "")
    flag = 0x02 | (0x80 if utente else 0) | (0x40 if utente and pw else 0)
    corpo = _stringa("MQTT") + bytes([4, flag]) + struct.pack(">H", 30) + _stringa("alisai-" + uuid.uuid4().hex[:8])
    if utente:
        corpo += _stringa(utente) + (_stringa(pw) if pw else b"")
    s.sendall(bytes([0x10]) + _lunghezza(len(corpo)) + corpo)
    tipo, _, dati = _leggi_pacchetto(s)
    if tipo != 2 or len(dati) < 2:
        s.close()
        raise RuntimeError("Il broker non ha risposto come un broker MQTT.")
    if dati[1] != 0:
        s.close()
        motivi = {1: "versione non supportata", 2: "identificativo rifiutato", 3: "broker non disponibile", 4: "utente o password errati", 5: "non autorizzato"}
        raise RuntimeError("Il broker ha rifiutato l'accesso: " + motivi.get(dati[1], f"codice {dati[1]}") + ".")
    return s


def _chiudi(s: socket.socket):
    try:
        s.sendall(b"\xe0\x00")
    except OSError:
        pass
    s.close()


def _corrisponde(filtro: str, argomento: str) -> bool:
    """Regole MQTT dei caratteri jolly: + = un livello, # = tutto il resto. Controllo in più, perché qualche broker è largo di manica con i messaggi mantenuti."""
    f, a = filtro.split("/"), argomento.split("/")
    for i, p in enumerate(f):
        if p == "#":
            return True
        if i >= len(a) or (p != "+" and p != a[i]):
            return False
    return len(f) == len(a)


def mqtt_leggi(filtro: str = "#", attesa: float = 3.0, massimo: int = 40) -> list[tuple[str, str]]:
    """Ultimi valori trovati sugli argomenti che corrispondono al filtro (si usano anche i messaggi «mantenuti» dal broker)."""
    s = _mqtt_connetti()
    try:
        corpo = struct.pack(">H", 1) + _stringa(filtro) + b"\x00"
        s.sendall(bytes([0x82]) + _lunghezza(len(corpo)) + corpo)
        trovati: dict[str, str] = {}
        fine = time.time() + attesa
        while time.time() < fine and len(trovati) < massimo:
            s.settimeout(max(0.2, fine - time.time()))
            try:
                tipo, flag, dati = _leggi_pacchetto(s)
            except (socket.timeout, TimeoutError):
                break
            if tipo == 3:   # PUBLISH
                n = struct.unpack(">H", dati[:2])[0]
                argomento, resto = dati[2:2 + n].decode("utf-8", "replace"), dati[2 + n:]
                if (flag >> 1) & 3:
                    resto = resto[2:]   # identificativo del pacchetto (QoS 1/2): non serve
                if _corrisponde(filtro, argomento):
                    trovati[argomento] = resto.decode("utf-8", "replace")[:300]
        return list(trovati.items())
    finally:
        _chiudi(s)


def mqtt_pubblica(argomento: str, messaggio: str, mantieni: bool = False) -> None:
    if not argomento or any(ch in argomento for ch in "#+") or len(argomento) > 200:
        raise ValueError("Argomento non valido (serve un argomento preciso, senza # o +).")
    s = _mqtt_connetti()
    try:
        corpo = _stringa(argomento) + messaggio.encode("utf-8")
        s.sendall(bytes([0x30 | (1 if mantieni else 0)]) + _lunghezza(len(corpo)) + corpo)
        time.sleep(0.2)
    finally:
        _chiudi(s)


# ===================================================================== IFTTT
def ifttt_lancia(evento: str, v1: str = "", v2: str = "", v3: str = "") -> str:
    chiave = _cred("ifttt").get("chiave", "")
    if not chiave:
        return "IFTTT non è configurato (Impostazioni → Account → IFTTT)."
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,60}", evento or ""):
        return "Nome evento non valido: solo lettere, numeri, trattino e trattino basso."
    from alisai import privacy
    vals = [v1, v2, v3]
    if any(vals):
        ok, testo = privacy.chiedi_uscita("\n".join(vals), f"IFTTT ({evento})")
        if not ok:
            return "Non l'ho mandato: i dati contenevano informazioni sensibili e non hai confermato l'invio."
        vals = (testo.split("\n") + ["", "", ""])[:3]
    r = requests.post(f"https://maker.ifttt.com/trigger/{evento}/with/key/{chiave}", json={"value1": vals[0], "value2": vals[1], "value3": vals[2]}, timeout=10)
    privacy.registra("ifttt", f"evento {evento}", {}, f"HTTP {r.status_code}")
    if r.status_code == 200:
        return f"Evento «{evento}» lanciato su IFTTT."
    return f"IFTTT ha risposto {r.status_code}: controlla chiave e nome dell'evento."


# ===================================================================== UPnP / DLNA
_TROVATI: dict[str, dict] = {}
SERV_AV = "urn:schemas-upnp-org:service:AVTransport:1"
SERV_RC = "urn:schemas-upnp-org:service:RenderingControl:1"


def _ssdp(attesa: float = 3.0) -> list[str]:
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n").encode()
    # una richiesta da ogni scheda di rete privata (VPN, WSL, Hyper-V… confondono quella predefinita)
    ips = []
    try:
        import psutil
        for lista in psutil.net_if_addrs().values():
            ips += [a.address for a in lista if a.family == socket.AF_INET and ip_locale(a.address) and not a.address.startswith(("127.", "169.254."))]
    except Exception:  # noqa: BLE001
        pass
    socks = []
    for ip in ips or [""]:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            if ip:
                s.bind((ip, 0))
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            s.settimeout(0.3)
            for _ in range(2):
                s.sendto(msg, ("239.255.255.250", 1900))
            socks.append(s)
        except OSError:
            continue
    locs: list[str] = []
    try:
        fine = time.time() + attesa
        while time.time() < fine and socks:
            for s in socks:
                try:
                    dati, _ = s.recvfrom(4096)
                except (socket.timeout, OSError):
                    continue
                m = re.search(r"(?im)^location:\s*(\S+)", dati.decode("utf-8", "replace"))
                if m and m.group(1) not in locs:
                    locs.append(m.group(1))
    finally:
        for s in socks:
            s.close()
    return locs


def _ns(tag: str) -> str:
    return tag.split("}")[-1]


def _descrizione(loc: str) -> dict | None:
    p = urlparse(loc)
    if not p.hostname or not ip_locale(p.hostname):   # un dispositivo che si annuncia con un indirizzo non privato si ignora
        return None
    try:
        r = requests.get(loc, timeout=3)
        radice = ET.fromstring(r.content)
    except Exception:  # noqa: BLE001
        return None
    dev = next((e for e in radice.iter() if _ns(e.tag) == "device"), None)
    if dev is None:
        return None

    def f(nome):
        e = next((x for x in dev if _ns(x.tag) == nome), None)
        return (e.text or "").strip() if e is not None else ""
    servizi_ = {}
    for sv in radice.iter():
        if _ns(sv.tag) == "service":
            t = next((x.text for x in sv if _ns(x.tag) == "serviceType"), "") or ""
            u = next((x.text for x in sv if _ns(x.tag) == "controlURL"), "") or ""
            if t and u:
                url = urljoin(loc, u)
                if urlparse(url).hostname == p.hostname:   # il comando va solo allo stesso dispositivo
                    servizi_[t] = url
    tipo = f("deviceType")
    return {"nome": f("friendlyName") or p.hostname, "tipo": tipo.split(":")[-2] if tipo.count(":") >= 2 else tipo,
            "marca": f("manufacturer"), "modello": f("modelName"), "ip": p.hostname, "servizi": servizi_}


def upnp_cerca(attesa: float = 3.0) -> list[dict]:
    """Cerca nella rete di casa i dispositivi UPnP/DLNA e ricorda quelli trovati."""
    trovati = {}
    for loc in _ssdp(attesa):
        d = _descrizione(loc)
        if d:
            trovati[d["ip"] + "|" + d["nome"]] = d
    _TROVATI.clear()
    _TROVATI.update(trovati)
    return sorted(trovati.values(), key=lambda x: (x["tipo"], x["nome"]))


def _soap(url: str, servizio: str, azione: str, args: dict) -> str:
    corpo = "".join(f"<{k}>{v}</{k}>" for k, v in args.items())
    busta = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
             f'<s:Body><u:{azione} xmlns:u="{servizio}">{corpo}</u:{azione}></s:Body></s:Envelope>')
    r = requests.post(url, data=busta.encode("utf-8"), timeout=5, headers={"Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{servizio}#{azione}"'})
    r.raise_for_status()
    return r.text


def upnp_comando(dispositivo: str, azione: str, valore: str = "") -> str:
    if not _TROVATI:
        upnp_cerca()
    cand = [d for d in _TROVATI.values() if dispositivo.lower() in (d["nome"] + " " + d["ip"] + " " + d["modello"]).lower()
            and (SERV_RC in d["servizi"] or SERV_AV in d["servizi"])]
    if not cand:
        return "Non trovo un dispositivo controllabile con quel nome: chiedimi prima di cercare i dispositivi di casa."
    d = cand[0]
    a = azione.lower().strip()
    av, rc = d["servizi"].get(SERV_AV), d["servizi"].get(SERV_RC)
    try:
        if a in ("play", "riprendi", "avvia") and av:
            _soap(av, SERV_AV, "Play", {"InstanceID": 0, "Speed": 1})
        elif a in ("pausa", "pause") and av:
            _soap(av, SERV_AV, "Pause", {"InstanceID": 0})
        elif a in ("stop", "ferma") and av:
            _soap(av, SERV_AV, "Stop", {"InstanceID": 0})
        elif a in ("volume", "imposta_volume") and rc:
            v = max(0, min(100, int(re.sub(r"\D", "", valore) or -1)))
            _soap(rc, SERV_RC, "SetVolume", {"InstanceID": 0, "Channel": "Master", "DesiredVolume": v})
            return f"{d['nome']}: volume a {v}."
        elif a in ("muto", "mute", "silenzia") and rc:
            _soap(rc, SERV_RC, "SetMute", {"InstanceID": 0, "Channel": "Master", "DesiredMute": 1})
        elif a in ("audio", "smuta", "unmute") and rc:
            _soap(rc, SERV_RC, "SetMute", {"InstanceID": 0, "Channel": "Master", "DesiredMute": 0})
        else:
            return "Azioni possibili: play, pausa, stop, volume (con un numero 0-100), muto, audio. Dipende da cosa sa fare il dispositivo."
    except Exception as e:  # noqa: BLE001
        log.warning("UPnP %s %s: %s", d["nome"], a, e)
        return f"{d['nome']} non ha accettato il comando ({str(e)[:100]}). Alcune TV vogliono il controllo di rete attivato nelle impostazioni."
    return f"{d['nome']}: {a} fatto."


# ===================================================================== openHAB
def _oh() -> tuple[str, dict]:
    c = _cred("openhab")
    url = (c.get("url") or "").strip().rstrip("/")
    if not url:
        raise RuntimeError("openHAB non è configurato (Impostazioni → Account → openHAB).")
    if not url_lan_ok(url):
        raise RuntimeError("L'indirizzo di openHAB non è nella rete di casa.")
    return url, ({"Authorization": f"Bearer {c['token']}"} if c.get("token") else {})


def openhab_elenco(filtro: str = "") -> list[dict]:
    url, h = _oh()
    r = requests.get(f"{url}/rest/items", headers=h, params={"fields": "name,label,type,state"}, timeout=8)
    r.raise_for_status()
    f = filtro.lower().strip()
    return [x for x in r.json() if not f or f in (x.get("name", "") + " " + x.get("label", "")).lower()][:80]


def openhab_comando(item: str, comando: str) -> str:
    url, h = _oh()
    if not re.fullmatch(r"[A-Za-z0-9_]{1,80}", item or ""):
        return "Nome dell'elemento non valido (vedi l'elenco di openHAB)."
    r = requests.post(f"{url}/rest/items/{item}", data=comando.encode("utf-8"), headers={**h, "Content-Type": "text/plain"}, timeout=8)
    return f"{item}: {comando}." if r.status_code in (200, 202) else f"openHAB ha risposto {r.status_code}."


# ===================================================================== Philips Hue (bridge, API v2)
def _hue() -> tuple[str, dict]:
    c = _cred("hue")
    ip, chiave = (c.get("bridge") or "").strip(), c.get("chiave", "")
    if not ip or not chiave:
        raise RuntimeError("Hue non è configurato (Impostazioni → Account → Philips Hue).")
    if not _lan_host(ip.split(":")[0]):
        raise RuntimeError("Il Bridge Hue non è nella rete di casa.")
    return f"https://{ip}/clip/v2/resource", {"hue-application-key": chiave}


def _hue_get(tipo: str) -> list[dict]:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)   # il Bridge ha un certificato suo
    base, h = _hue()
    r = requests.get(f"{base}/{tipo}", headers=h, timeout=6, verify=False)
    r.raise_for_status()
    return r.json().get("data", [])


def hue_elenco() -> list[dict]:
    return [{"id": l["id"], "nome": (l.get("metadata") or {}).get("name", "?"), "acceso": (l.get("on") or {}).get("on"),
             "luminosita": round((l.get("dimming") or {}).get("brightness", 0))} for l in _hue_get("light")]


def hue_comando(nome: str, azione: str, luminosita: int = -1) -> str:
    luci = hue_elenco()
    n = nome.lower().strip()
    scelte = [l for l in luci if n in ("tutte", "tutto", "") or n in l["nome"].lower()][:20]
    if not scelte:
        return "Non trovo nessuna luce Hue con quel nome."
    corpo: dict = {}
    a = azione.lower()
    if a in ("accendi", "on", "acceso"):
        corpo["on"] = {"on": True}
    elif a in ("spegni", "off", "spento"):
        corpo["on"] = {"on": False}
    if luminosita >= 0:
        corpo["dimming"] = {"brightness": max(1, min(100, luminosita))}
        corpo.setdefault("on", {"on": True})
    if not corpo:
        return "Azioni possibili: accendi, spegni, e la luminosità da 1 a 100."
    base, h = _hue()
    fatte = sum(requests.put(f"{base}/light/{l['id']}", headers=h, json=corpo, timeout=6, verify=False).status_code == 200 for l in scelte)
    return f"Hue: {fatte} luci su {len(scelte)} aggiornate ({', '.join(l['nome'] for l in scelte[:5])})."


# ===================================================================== Shelly / Tasmota / WLED (diretti, in casa)
def lan_elenco() -> dict[str, tuple[str, str]]:
    """{nome: (tipo, ip)} dall'elenco «nome=tipo@indirizzo; …»."""
    out = {}
    for voce in (_cred("dispositivi_lan").get("elenco") or "").split(";"):
        m = re.fullmatch(r"\s*(.+?)\s*=\s*(shelly|tasmota|wled)\s*@\s*([\w.\-]+(?::\d+)?)\s*", voce, re.I)
        if m:
            out[m.group(1).lower()] = (m.group(2).lower(), m.group(3))
    return out


def _lan_scegli(nome: str) -> tuple[str, str, str]:
    el = lan_elenco()
    if not el:
        raise RuntimeError("Nessun dispositivo diretto configurato (Impostazioni → Account → Shelly, Tasmota, WLED).")
    n = nome.lower().strip()
    trovati = [k for k in el if n and (n in k or k in n)]
    if not trovati:
        raise RuntimeError("Non conosco quel dispositivo. Quelli configurati: " + ", ".join(el) + ".")
    tipo, ip = el[trovati[0]]
    if not _lan_host(ip.split(":")[0]):
        raise RuntimeError(f"L'indirizzo di «{trovati[0]}» non è nella rete di casa.")
    return trovati[0], tipo, ip


def lan_comando(nome: str, azione: str, valore: int = -1) -> str:
    n, tipo, ip = _lan_scegli(nome)
    a = (azione or "").lower().strip()
    on = {"accendi": True, "on": True, "acceso": True, "spegni": False, "off": False, "spento": False}.get(a)
    base = f"http://{ip}"
    if tipo == "shelly":
        info = requests.get(f"{base}/shelly", timeout=4).json()
        gen2 = int(info.get("gen", 1)) >= 2
        if a == "stato":
            if gen2:
                s = requests.get(f"{base}/rpc/Switch.GetStatus", params={"id": 0}, timeout=4).json()
                return f"{n}: {'acceso' if s.get('output') else 'spento'}" + (f", {s['apower']} W" if "apower" in s else "") + "."
            s = requests.get(f"{base}/status", timeout=4).json()
            return f"{n}: {'acceso' if (s.get('relays') or [{}])[0].get('ison') else 'spento'}."
        if on is None and a != "inverti":
            return "Azioni possibili: accendi, spegni, inverti, stato."
        if gen2:
            r = requests.get(f"{base}/rpc/Switch.Toggle" if on is None else f"{base}/rpc/Switch.Set", params={"id": 0} if on is None else {"id": 0, "on": str(on).lower()}, timeout=4)
        else:
            r = requests.get(f"{base}/relay/0", params={"turn": "toggle" if on is None else ("on" if on else "off")}, timeout=4)
        r.raise_for_status()
        return f"{n}: {'inverto' if on is None else 'acceso' if on else 'spento'}."
    if tipo == "tasmota":
        cmd = {"stato": "Power", "inverti": "Power Toggle"}.get(a) or ("Power On" if on else "Power Off" if on is False else None)
        if not cmd:
            return "Azioni possibili: accendi, spegni, inverti, stato."
        r = requests.get(f"{base}/cm", params={"cmnd": cmd}, timeout=4)
        r.raise_for_status()
        return f"{n}: {r.json().get('POWER', '?').lower().replace('on', 'acceso').replace('off', 'spento')}."
    # WLED
    if a == "stato":
        s = requests.get(f"{base}/json/state", timeout=4).json()
        return f"{n}: {'acceso' if s.get('on') else 'spento'}, luminosità {round(s.get('bri', 0) / 2.55)}%."
    corpo: dict = {}
    if on is not None:
        corpo["on"] = on
    elif a == "inverti":
        corpo["on"] = "t"
    if valore >= 0:
        corpo["bri"] = max(1, min(255, round(valore * 2.55)))
        corpo.setdefault("on", True)
    if not corpo:
        return "Azioni possibili: accendi, spegni, inverti, stato, e la luminosità da 1 a 100."
    requests.post(f"{base}/json/state", json=corpo, timeout=4).raise_for_status()
    return f"{n}: fatto."


# ===================================================================== Pi-hole
def _ph() -> tuple[str, str, str]:
    c = _cred("pihole")
    url, pw = (c.get("url") or "").strip().rstrip("/"), c.get("password", "")
    if not url:
        raise RuntimeError("Pi-hole non è configurato (Impostazioni → Account → Pi-hole).")
    if not re.match(r"^https?://", url):
        url = "http://" + url
    if not url_lan_ok(url):
        raise RuntimeError("L'indirizzo di Pi-hole non è nella rete di casa.")
    return url, pw, ""


def _ph_sid(url: str, pw: str) -> str | None:
    """Pi-hole 6: sessione con password. Ritorna None se il server è la versione 5 (senza /api/auth)."""
    r = requests.post(f"{url}/api/auth", json={"password": pw}, timeout=6)
    if r.status_code == 404:
        return None
    if r.status_code != 200 or not (r.json().get("session") or {}).get("valid"):
        raise RuntimeError("Pi-hole ha rifiutato la password.")
    return r.json()["session"]["sid"]


def pihole(azione: str, minuti: int = 0) -> str:
    """azione: stato · pausa (minuti, 0 = finché non lo riattivi) · riattiva."""
    url, pw, _ = _ph()
    sid = _ph_sid(url, pw)
    if sid is not None:   # Pi-hole 6
        h = {"X-FTL-SID": sid}
        try:
            if azione == "stato":
                s = requests.get(f"{url}/api/dns/blocking", headers=h, timeout=6).json()
                t = s.get("timer")
                return "Il blocco pubblicità è " + ("attivo." if s.get("blocking") == "enabled" else f"in pausa{f' (torna tra {round(t / 60)} minuti)' if t else ''}.")
            corpo = {"blocking": azione == "riattiva"}
            if azione == "pausa" and minuti > 0:
                corpo["timer"] = int(minuti) * 60
            requests.post(f"{url}/api/dns/blocking", json=corpo, headers=h, timeout=6).raise_for_status()
        finally:
            requests.delete(f"{url}/api/auth", headers=h, timeout=4)
    else:   # Pi-hole 5: token API
        base = f"{url}/admin/api.php"
        if azione == "stato":
            return "Il blocco pubblicità è " + ("attivo." if requests.get(base, params={"status": ""}, timeout=6).json().get("status") == "enabled" else "in pausa.")
        p = {"enable": ""} if azione == "riattiva" else ({"disable": int(minuti) * 60} if minuti > 0 else {"disable": ""})
        requests.get(base, params={**p, "auth": pw}, timeout=6).raise_for_status()
    return "Blocco pubblicità riacceso." if azione == "riattiva" else f"Blocco pubblicità in pausa{f' per {minuti} minuti' if minuti > 0 else ''}."


# ===================================================================== ntfy (notifiche sul telefono)
def ntfy_invia(titolo: str, messaggio: str, urgente: bool = False) -> str:
    c = _cred("ntfy")
    arg = (c.get("argomento") or "").strip()
    if not arg:
        return "Le notifiche sul telefono non sono configurate (Impostazioni → Account → ntfy)."
    if not re.fullmatch(r"[A-Za-z0-9_\-]{12,64}", arg):
        return "Il nome dell'argomento ntfy deve avere almeno 12 caratteri (lettere, numeri, trattini): chi lo conosce può leggere le notifiche."
    server = (c.get("server") or "https://ntfy.sh").strip().rstrip("/")
    if not (server.startswith("https://") or url_lan_ok(server)):
        return "Il server ntfy deve essere https oppure nella rete di casa."
    from alisai import privacy
    ok, testo = privacy.chiedi_uscita(f"{titolo}\n{messaggio}", "ntfy (notifica sul telefono)")
    if not ok:
        return "Non l'ho mandata: il testo conteneva informazioni sensibili e non hai confermato l'invio."
    t, _, m = testo.partition("\n")
    r = requests.post(f"{server}/{arg}", data=m.encode("utf-8"), timeout=10,
                      headers={"Title": t.encode("utf-8").decode("latin-1", "ignore")[:100] or "AlisAI", "Priority": "high" if urgente else "default", "Tags": "robot"})
    privacy.registra("ntfy", f"notifica «{t[:40]}»", {}, f"HTTP {r.status_code}")
    return "Notifica mandata al telefono." if r.status_code == 200 else f"ntfy ha risposto {r.status_code}."
