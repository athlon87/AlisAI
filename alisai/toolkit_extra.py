"""Utilità offline del Toolkit IT (JSON, date, URL, UUID, confronto testi, regex, IP, JWT, porte note) e blocco note."""
from __future__ import annotations

import base64
import difflib
import ipaddress
import json
import re
import socket
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote, unquote

from alisai.config import DATA

_lock = threading.Lock()


def json_fmt(testo: str, azione: str) -> str:
    try:
        dati = json.loads(testo)
    except ValueError as e:
        raise ValueError(f"JSON non valido: {e}")
    if azione == "minimizza":
        return json.dumps(dati, ensure_ascii=False, separators=(",", ":"))
    if azione == "valida":
        return "JSON valido."
    return json.dumps(dati, ensure_ascii=False, indent=2)


def epoch_conv(valore: str) -> str:
    v = (valore or "").strip() or str(int(time.time()))
    try:
        n = float(v)
        if n > 1e11:   # millisecondi
            n /= 1000
        d = datetime.fromtimestamp(n, timezone.utc)
        return f"UTC     {d:%Y-%m-%d %H:%M:%S}\nLocale  {d.astimezone():%Y-%m-%d %H:%M:%S %Z}\nEpoch   {int(n)}"
    except ValueError:
        try:
            d = datetime.fromisoformat(v.replace("Z", "+00:00").replace(" ", "T"))
        except ValueError:
            raise ValueError("Scrivi un numero (epoch) oppure una data come 2026-11-02 08:00.")
        if d.tzinfo is None:
            d = d.astimezone()
        return f"Epoch   {int(d.timestamp())}\nUTC     {d.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S}"


def url_conv(testo: str, azione: str) -> str:
    return unquote(testo) if azione == "decodifica" else quote(testo, safe="")


def uuid_gen(n) -> str:
    return "\n".join(str(uuid.uuid4()) for _ in range(max(1, min(50, int(n or 5)))))


def confronta(a: str, b: str) -> str:
    righe = list(difflib.unified_diff(a.splitlines(), b.splitlines(), "A", "B", lineterm="", n=2))
    return "\n".join(righe) if righe else "I due testi sono uguali."


def regex_prova(pattern: str, testo: str, flags: str) -> str:
    if len(pattern) > 200 or len(testo) > 5000:
        raise ValueError("Schema fino a 200 caratteri e testo fino a 5000 (per non bloccare il computer con schemi troppo pesanti).")
    f = (re.I if "i" in flags else 0) | (re.M if "m" in flags else 0) | (re.S if "s" in flags else 0)
    try:
        r = re.compile(pattern, f)
    except re.error as e:
        raise ValueError(f"Schema non valido: {e}")
    out = []
    for i, m in enumerate(r.finditer(testo)):
        if i >= 50:
            out.append("… (solo le prime 50 corrispondenze)")
            break
        out.append(f"{i + 1}. «{m.group(0)[:80]}» @ {m.start()}" + (f"  gruppi: {list(m.groups())}" if m.groups() else ""))
    return "\n".join(out) or "Nessuna corrispondenza."


def ip_conv(testo: str) -> str:
    t = testo.strip()
    try:
        a = ipaddress.ip_address(t)
        if a.version == 4:
            n = int(a)
            return f"Decimale {n}\nEsadecimale 0x{n:08x}\nBinario {'.'.join(f'{b:08b}' for b in a.packed)}\nInversa (PTR) {a.reverse_pointer}"
        return f"Compressa {a.compressed}\nEsplicita {a.exploded}\nInversa (PTR) {a.reverse_pointer}"
    except ValueError:
        pass
    try:
        n = int(t, 0)
    except ValueError:
        raise ValueError("Scrivi un indirizzo IP oppure un numero (decimale o 0x…).")
    return f"IPv4 {ipaddress.ip_address(n)}" if 0 <= n < 2**32 else "Un numero IPv4 va da 0 a 4294967295."


def jwt_leggi(testo: str) -> str:
    """Solo lettura (senza verificare la firma): intestazione e contenuto di un token JWT."""
    parti = testo.strip().split(".")
    if len(parti) < 2:
        raise ValueError("Non sembra un token JWT (servono le parti separate da punti).")

    def dec(x):
        return json.loads(base64.urlsafe_b64decode(x + "=" * (-len(x) % 4)))
    try:
        h, p = dec(parti[0]), dec(parti[1])
    except Exception:  # noqa: BLE001
        raise ValueError("Non riesco a leggere il token.")
    extra = ""
    for k, et in (("iat", "emesso"), ("nbf", "valido da"), ("exp", "scade")):
        if isinstance(p.get(k), (int, float)):
            extra += f"\n{et}: {datetime.fromtimestamp(p[k], timezone.utc):%Y-%m-%d %H:%M:%S} UTC" + (" (SCADUTO)" if k == "exp" and p[k] < time.time() else "")
    return "Intestazione\n" + json.dumps(h, indent=2, ensure_ascii=False) + "\n\nContenuto\n" + json.dumps(p, indent=2, ensure_ascii=False) + extra + "\n\n(La firma NON è stata verificata.)"


PORTE_NOTE = {20: "FTP dati", 21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS", 67: "DHCP", 80: "HTTP", 110: "POP3", 123: "NTP", 137: "NetBIOS", 139: "NetBIOS/SMB",
              143: "IMAP", 161: "SNMP", 389: "LDAP", 443: "HTTPS", 445: "SMB", 465: "SMTPS", 514: "Syslog", 587: "SMTP (invio)", 631: "IPP (stampa)", 636: "LDAPS", 993: "IMAPS",
              995: "POP3S", 1194: "OpenVPN", 1433: "SQL Server", 1521: "Oracle", 1723: "PPTP", 1883: "MQTT", 3306: "MySQL/MariaDB", 3389: "Desktop remoto (RDP)", 5060: "SIP",
              5432: "PostgreSQL", 5900: "VNC", 6379: "Redis", 8080: "HTTP alternativa", 8123: "Home Assistant", 8443: "HTTPS alternativa", 8883: "MQTT TLS", 9100: "Stampa RAW",
              11434: "Ollama", 27017: "MongoDB", 32400: "Plex", 51820: "WireGuard"}


def porta_nota(testo: str) -> str:
    t = testo.strip().lower()
    if t.isdigit():
        n = int(t)
        try:
            s = socket.getservbyport(n, "tcp")
        except OSError:
            s = ""
        return f"{n}: {PORTE_NOTE.get(n) or s or 'nessun servizio noto'}"
    ris = [f"{n}: {s}" for n, s in PORTE_NOTE.items() if t and t in s.lower()]
    return "\n".join(ris) or "Nessuna porta nota con quel nome."


# ------------------------------------------------------------------ blocco note
NOTE = DATA / "toolkit_note.json"


def note_leggi() -> list[dict]:
    try:
        return [x for x in json.loads(NOTE.read_text(encoding="utf-8")) if isinstance(x, dict)]
    except (OSError, ValueError):
        return []


def note_salva(lista: list[dict]) -> int:
    puliti = [{"id": str(x.get("id") or uuid.uuid4().hex[:8])[:16], "titolo": str(x.get("titolo") or "Nota")[:60], "testo": str(x.get("testo") or "")[:200000]}
              for x in (lista or [])[:60]]
    if sum(len(x["testo"]) for x in puliti) > 1_500_000:
        raise ValueError("Troppo testo nelle note (massimo circa 1,5 MB in tutto).")
    with _lock:
        tmp = NOTE.with_suffix(".tmp")
        tmp.write_text(json.dumps(puliti, ensure_ascii=False), encoding="utf-8")
        tmp.replace(NOTE)
    return len(puliti)
