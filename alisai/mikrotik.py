"""Router MikroTik in SOLA LETTURA, per il menu «Rete» del bot Telegram.

Parla con l'API web (REST, HTTPS) di RouterOS, senza pacchetti in più. Sicurezza:
- solo l'indirizzo del router nella rete di casa (mai internet), niente redirect;
- il certificato del router è autofirmato: si controlla la sua impronta SHA-256 (campo «impronta»); senza impronta non si parla col router;
- lista bianca: partono SOLO le sei richieste qui sotto, con parametri decisi qui; mai testo dell'utente, mai richieste di scrittura;
- sul router l'utente va messo in un gruppo senza scrittura né riavvio (vedi server/ROUTER_MIKROTIK.md): anche un errore qui non può cambiare nulla;
- nei messaggi escono solo i campi scelti: mai log completi, script, esportazioni, MAC dei dispositivi noti o credenziali.
Le credenziali stanno in dati/account.json (alisai.servizi, servizio «mikrotik»).
"""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import re
import ssl
import warnings
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter

from alisai import servizi
from alisai.n8n import url_lan_ok

log = logging.getLogger("mikrotik")

PERMESSI = {("GET", "system/resource"), ("GET", "interface/pppoe-client"), ("GET", "ip/dhcp-server/lease"), ("GET", "log"),
            ("POST", "ping"), ("POST", "interface/monitor-traffic")}
VOCI = [("internet", "🌐 Internet"), ("carico", "⏱ Uptime e carico"), ("traffico", "📈 Traffico"),
        ("dispositivi", "💻 Dispositivi"), ("nuovi", "🆕 Dispositivi nuovi"), ("iot", "🏠 Rete IoT"),
        ("dns", "🛡 AdGuard (DNS)"), ("accessi", "🚫 Accessi falliti")]
def _iot(indirizzo: str) -> bool:
    """L'indirizzo è nella rete IoT? Il prefisso si sceglie nel servizio MikroTik («iot_prefisso»); senza, nessuno lo è."""
    p = str(_cfg().get("iot_prefisso", "") or "").strip()
    if not p:   # oppure in configurazione: rete.iot_prefisso
        try:
            from alisai.tools import REGISTRY
            p = str(REGISTRY.context["cfg"].get_path("rete.iot_prefisso", "") or "").strip()
        except Exception:  # noqa: BLE001
            p = ""
    return bool(p) and str(indirizzo).startswith(p)


MAX_RIGHE = 40


class RouterErrore(Exception):
    """Errore da dire così com'è all'utente (mai con dettagli tecnici o credenziali)."""


def _cfg() -> dict:
    return servizi.get("mikrotik")


def configurato() -> bool:
    c = _cfg()
    return all(c.get(k) for k in ("url", "utente", "password"))   # l'impronta manca? Il primo tocco dice qual è quella che il router mostra


def _normalizza_impronta(s: str) -> str:
    s = re.sub(r"[^0-9a-fA-F]", "", s or "").lower()
    return s if len(s) == 64 else ""


def impronta_vista(url: str) -> str:
    """Impronta SHA-256 del certificato che il router mostra adesso (da confrontare con quella che dice il router)."""
    p = urlparse(url)
    pem = ssl.get_server_certificate((p.hostname, p.port or 443), timeout=6)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


class _Impronta(HTTPAdapter):
    def __init__(self, impronta: str):
        self._impronta = impronta
        super().__init__()

    def init_poolmanager(self, *a, **kw):
        kw["assert_fingerprint"] = self._impronta
        return super().init_poolmanager(*a, **kw)


def _richiesta(metodo: str, percorso: str, corpo: dict | None = None, query: dict | None = None):
    if (metodo, percorso) not in PERMESSI:
        raise RouterErrore("Richiesta non ammessa.")
    c = _cfg()
    base = str(c.get("url", "")).strip().rstrip("/")
    impronta = _normalizza_impronta(c.get("impronta", ""))
    if not (base and c.get("utente") and c.get("password")):
        raise RouterErrore("Il router non è collegato: Account → MikroTik.")
    if not base.startswith("https://") or not url_lan_ok(base):
        raise RouterErrore("L'indirizzo del router deve essere https e della rete di casa.")
    if not impronta:
        try:
            vista = impronta_vista(base)
        except Exception:  # noqa: BLE001
            vista = ""
        raise RouterErrore("Manca l'impronta del certificato del router (Account → MikroTik)."
                           + (f" Quella che vedo adesso è {vista}: confrontala con quella del router prima di salvarla." if vista else ""))
    s = requests.Session()
    s.mount("https://", _Impronta(impronta))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = s.request(metodo, f"{base}/rest/{percorso}", params=query, json=corpo, auth=(c["utente"], c["password"]),
                          timeout=20, verify=False, allow_redirects=False)
    except requests.exceptions.SSLError:
        raise RouterErrore("Il certificato del router non corrisponde all'impronta salvata: non mi fido. Controlla Account → MikroTik.") from None
    except requests.RequestException:
        raise RouterErrore("Il router non risponde.") from None
    if r.status_code in (401, 403):
        raise RouterErrore("Il router non accetta utente o password.")
    if r.status_code >= 300:
        raise RouterErrore(f"Il router ha risposto con un errore ({r.status_code}).")
    try:
        return r.json()
    except ValueError:
        raise RouterErrore("Risposta del router non leggibile.") from None


def _get(percorso: str, query: dict | None = None) -> list | dict:
    return _richiesta("GET", percorso, None, query)


def _ping(indirizzo: str, conteggio: int = 3) -> tuple[int, int, str]:
    """(inviati, ricevuti, tempo medio) verso un indirizzo: solo 1.1.1.1 o indirizzi privati."""
    try:
        ip = ipaddress.ip_address(indirizzo)
    except ValueError:
        raise RouterErrore("Indirizzo non valido.") from None
    if not (ip.is_private or str(ip) == "1.1.1.1"):
        raise RouterErrore("Posso controllare solo indirizzi di casa.")
    ris = _richiesta("POST", "ping", {"address": str(ip), "count": str(conteggio)})
    ultimo = ris[-1] if isinstance(ris, list) and ris else {}
    inviati, ricevuti = int(ultimo.get("sent", conteggio) or conteggio), int(ultimo.get("received", 0) or 0)
    return inviati, ricevuti, str(ultimo.get("avg-rtt", "") or "")


def _bps(v) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "?"
    for unita, d in (("Gbit/s", 1e9), ("Mbit/s", 1e6), ("kbit/s", 1e3)):
        if n >= d:
            return f"{n / d:.1f} {unita}"
    return f"{n:.0f} bit/s"


def _mb(v) -> str:
    try:
        return f"{float(v) / 1048576:.0f} MB"
    except (TypeError, ValueError):
        return "?"


def _elenco_controlli() -> list[tuple[str, str]]:
    """[(nome, indirizzo)] dal campo «controlli» (nome=indirizzo; …)."""
    out = []
    for voce in re.split(r"[;\n]", str(_cfg().get("controlli", ""))):
        if "=" in voce:
            n, a = (x.strip() for x in voce.split("=", 1))
            if n and a:
                out.append((n[:40], a))
    return out


def _raggiungibili(coppie: list[tuple[str, str]], titolo: str) -> str:
    if not coppie:
        return f"{titolo}: niente da controllare. Aggiungili nel campo «controlli» di Account → MikroTik."
    righe = []
    for nome, ind in coppie:
        try:
            _, ric, medio = _ping(ind, 2)
            righe.append(f"{'✅' if ric else '❌'} {nome}" + (f" · {medio}" if ric and medio else ""))
        except RouterErrore as e:
            righe.append(f"⚠ {nome}: {e}")
    return f"{titolo}\n" + "\n".join(righe)


def _lease_legati() -> list[dict]:
    r = _get("ip/dhcp-server/lease", {"status": "bound"})
    return [x for x in r if isinstance(x, dict)] if isinstance(r, list) else []


def _clip(righe: list[str]) -> str:
    extra = len(righe) - MAX_RIGHE
    return "\n".join(righe[:MAX_RIGHE]) + (f"\n… e altri {extra}" if extra > 0 else "")


def voce(chiave: str) -> str:
    """Testo del menu per una voce della lista bianca. Solleva RouterErrore con un messaggio da mostrare."""
    if chiave not in dict(VOCI):
        raise RouterErrore("Voce sconosciuta.")
    if chiave == "internet":
        client = _get("interface/pppoe-client")
        c0 = client[0] if isinstance(client, list) and client else {}
        su = str(c0.get("running", "")).lower() == "true"
        inv, ric, medio = _ping("1.1.1.1")
        if ric:
            return f"🌐 Internet: collegato ✅\nConnessione: {'attiva' if su else 'non risulta attiva'} · risposta media {medio or '?'} ({ric}/{inv})."
        return f"🌐 Internet: NON raggiungibile ❌\nConnessione con il provider: {'attiva' if su else 'giù'}."
    if chiave == "carico":
        r = _get("system/resource")
        r = r if isinstance(r, dict) else {}
        libera, tot = float(r.get("free-memory", 0) or 0), float(r.get("total-memory", 0) or 0)
        return (f"⏱ Router acceso da {r.get('uptime', '?')}\nProcessore: {r.get('cpu-load', '?')}% · memoria libera {_mb(libera)} su {_mb(tot)}"
                f" · RouterOS {r.get('version', '?')}")
    if chiave == "traffico":
        client = _get("interface/pppoe-client")
        nome = str((client[0] if isinstance(client, list) and client else {}).get("name", ""))
        if not re.fullmatch(r"[\w.-]{1,30}", nome):
            raise RouterErrore("Non trovo la connessione verso internet.")
        r = _richiesta("POST", "interface/monitor-traffic", {"interface": nome, "once": ""})
        d = r[0] if isinstance(r, list) and r else {}
        return f"📈 Traffico adesso su {nome}\n⬇ {_bps(d.get('rx-bits-per-second'))}  ⬆ {_bps(d.get('tx-bits-per-second'))}"
    if chiave == "dispositivi":
        righe = []
        for x in sorted(_lease_legati(), key=lambda x: [int(p) if p.isdigit() else 0 for p in str(x.get("address", "")).split(".")]):
            nome = str(x.get("comment") or x.get("host-name") or "senza nome")[:40]
            righe.append(f"{x.get('address', '?')} · {nome}")
        return f"💻 Dispositivi collegati: {len(righe)}\n" + (_clip(righe) if righe else "nessuno")
    if chiave == "nuovi":
        righe = [f"{x.get('address', '?')} · {x.get('mac-address', '?')} · {str(x.get('host-name') or 'senza nome')[:30]}"
                 for x in _lease_legati() if str(x.get("dynamic", "")).lower() == "true" and not x.get("comment")]
        return ("🆕 Dispositivi non riconosciuti (senza nome fisso)\n" + _clip(righe)) if righe else "🆕 Nessun dispositivo nuovo: sono tutti noti."
    if chiave == "iot":
        return _raggiungibili([c for c in _elenco_controlli() if _iot(c[1])], "🏠 Rete IoT")
    if chiave == "dns":
        return _raggiungibili([c for c in _elenco_controlli() if not _iot(c[1])], "🛡 Servizi")
    if chiave == "accessi":
        r = _get("log")
        trovati = []
        for e in (r if isinstance(r, list) else []):
            m = re.search(r"login failure for user (\S{1,40})(?: from (\S{1,45}))? via (\S{1,20})", str((e or {}).get("message", "")))   # via api manca «from»
            if m:
                trovati.append(f"{str(e.get('time', ''))[:19]} · {m.group(1)} da {m.group(2) or 'indirizzo non indicato'} ({m.group(3)})")
        return ("🚫 Ultimi accessi falliti\n" + "\n".join(trovati[-5:])) if trovati else "🚫 Nessun accesso fallito nel registro del router."
    raise RouterErrore("Voce sconosciuta.")
