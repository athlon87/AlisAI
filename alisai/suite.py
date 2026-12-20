"""Suite: programmi per lavorare (PDF, lavagna, attività, codice…) da scaricare e usare dal server di casa.

Ogni pacchetto è un contenitore Docker preso dal registro ufficiale del progetto, con versione e impronta SHA-256 fissate qui:
Docker rifiuta da solo un'immagine diversa. I contenitori nascono senza privilegi, con un tetto di memoria e processore, e vedono
solo la loro cartella di dati. Da qui si comandano SOLO i contenitori creati dalla Suite (etichetta `alisai.suite`): gli altri
programmi del server si possono aprire, mai fermare o togliere. Togliere un pacchetto non cancella i suoi dati.
Backend della pagina Suite: GET/POST /api/suite (solo proprietario).
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import secrets
import shlex
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import requests
import yaml

from alisai.tools.unraid import host

log = logging.getLogger("suite")

ETICHETTA = "alisai.suite"
PREFISSO = "alisai-suite-"
CARTELLA = "/mnt/user/appdata/alisai_suite"   # config: suite.cartella
MARGINE_RAM_MB = 1024   # memoria che deve restare libera per Alisa e per la casa

# Open WebUI 0.14.3 incolla le righe dei CSV con uno spazio (il valore di una riga finisce accanto al nome della successiva e il modello sbaglia riga)
# e legge solo la virgola, non il «;» dei CSV italiani. L'immagine è fissata per impronta: la correzione trova sempre le stesse due righe. Da rivedere se si cambia versione.
_CSV_GIUSTI = r"""f=open_webui/retrieval/loaders/main.py
sed -i 's/join(fields)$/join(fields) + chr(10)/; s/csv.DictReader(file)):$/csv.DictReader(file, delimiter=(lambda r: (file.seek(0), max(";", chr(9), ",", key=r.count))[1])(file.readline()))):/' $f
exec bash start.sh"""

CATALOGO: list[dict] = [
    {"id": "chat", "gruppo": "Intelligenza", "icona": "💬", "nome": "Chat, documenti e dati", "programma": "Open WebUI", "versione": "0.14.3",
     "immagine": "ghcr.io/open-webui/open-webui", "sha256": "49abb55aed2a250949a39c37078a997b8ab3df6a4dee1affc3e52f706349d076",
     "mb": 1587, "ram": 3072, "cpu": 4, "porta": 8486, "interna": 8080, "attesa": 420,
     "txt": "Alleghi PDF e tabelle e fai domande, chiedi grafici e pagine pronte, tieni raccolte di documenti. Usa il modello di Alisa.",
     "dati": {"data": "/app/backend/data"},
     # persistenza e telemetria spente; titoli, etichette e proposte automatiche pure: userebbero il modello di Alisa a ogni messaggio
     "env": {"ENABLE_OLLAMA_API": "false", "ENABLE_TITLE_GENERATION": "false", "ENABLE_FOLLOW_UP_GENERATION": "false", "ENABLE_TAGS_GENERATION": "false",
             "ENABLE_AUTOCOMPLETE_GENERATION": "false", "ENABLE_SEARCH_QUERY_GENERATION": "false", "ENABLE_RETRIEVAL_QUERY_GENERATION": "false",
             "FULL_TEXT_THRESHOLD": "20000",   # oltre questi caratteri il documento si cerca a pezzi: intero non starebbe nel contesto del modello
             "ENABLE_RAG_HYBRID_SEARCH": "true",   # oltre al significato cerca le parole esatte: codici, nomi e numeri dentro i testi lunghi
             "RAG_EMBEDDING_MODEL": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "DEFAULT_LOCALE": "it-IT", "ENABLE_VERSION_UPDATE_CHECK": "false",
             "ENABLE_COMMUNITY_SHARING": "false", "ANONYMIZED_TELEMETRY": "false", "DO_NOT_TRACK": "true", "SCARF_NO_ANALYTICS": "true"},
     "segreto": "WEBUI_SECRET_KEY", "router": True, "argomenti": ["bash", "-c", _CSV_GIUSTI],
     "nota": "Alla prima apertura crei il tuo utente, che diventa l'amministratore. Il primo avvio può durare qualche minuto."},
    {"id": "pdf", "gruppo": "Documenti", "icona": "📄", "nome": "Officina PDF", "programma": "Stirling PDF", "versione": "3.6.2",
     "immagine": "stirlingtools/stirling-pdf", "sha256": "0f41c2a866925e049394adcc1cd00347501038ee30cacddf4b3a74fb0aae9660",
     "mb": 691, "ram": 2048, "cpu": 2, "porta": 8481, "interna": 8080,
     "txt": "Unire, dividere, firmare, comprimere e convertire i PDF. I file restano in casa.",
     "dati": {"configs": "/configs"},
     "env": {"SECURITY_ENABLELOGIN": "false", "DISABLE_ADDITIONAL_FEATURES": "true", "SYSTEM_DEFAULTLOCALE": "it-IT", "SYSTEM_ENABLEANALYTICS": "false"},
     "nota": "Senza password: lo può aprire chi è collegato alla rete di casa. Il primo avvio dura circa un minuto."},
    {"id": "ufficio", "gruppo": "Documenti", "icona": "📝", "nome": "Ufficio: testi, fogli, presentazioni", "programma": "LibreOffice", "versione": "25.8.7",
     "immagine": "linuxserver/libreoffice", "sha256": "b29ad44a9336a7df17e33cd1581cf592212b07d92a0718ce7d83d371618ed148",
     "mb": 878, "ram": 2048, "cpu": 4, "porta": 8487, "interna": 3001, "https": True, "attesa": 240,
     "txt": "Il programma per ufficio completo: apre e salva i file di Word, Excel e PowerPoint.",
     "dati": {"config": "/config"}, "env": {"PUID": "1000", "PGID": "1000", "TZ": "Europe/Rome", "LC_ALL": "it_IT.UTF-8", "CUSTOM_USER": "ufficio", "TITLE": "Ufficio"},
     "segreto": "PASSWORD", "mostra_segreto": True,
     "nota": "Si apre in una scheda. La prima volta il browser avvisa che il certificato è fatto in casa: scegli di proseguire. Utente: ufficio, la password è in «Password»."},
    {"id": "fogli", "gruppo": "Documenti", "icona": "📊", "nome": "Fogli e archivi", "programma": "Grist", "versione": "1.7.23",
     "immagine": "gristlabs/grist", "sha256": "5a64d8ab13357582e7846a0fb12b18b23f3273416a62b524d73f174b4353d827",
     "mb": 324, "ram": 1024, "cpu": 2, "porta": 8488, "interna": 8484,
     "txt": "Fogli di calcolo che sono anche un archivio: clienti, inventari, spese, con schede, moduli e grafici.",
     "dati": {"persist": "/persist"}, "env": {"GRIST_SINGLE_ORG": "casa", "GRIST_IN_SERVICE": "true", "GRIST_DEFAULT_EMAIL": "casa@alisa.local", "GRIST_SANDBOX_FLAVOR": "unsandboxed", "GRIST_TELEMETRY_LEVEL": "off", "GRIST_ALLOW_AUTOMATIC_VERSION_CHECKING": "false", "TZ": "Europe/Rome"},
     "segreto": "GRIST_SESSION_SECRET",
     "nota": "Senza password: lo può aprire chi è collegato alla rete di casa. Importa ed esporta Excel e CSV."},
    {"id": "converti", "gruppo": "Documenti", "icona": "🔄", "nome": "Convertitore di file", "programma": "ConvertX", "versione": "0.20.0",
     "immagine": "ghcr.io/c4illin/convertx", "sha256": "6259e0c1e063120b1ddbc6937372a83be58182b2c9dc82264f58e100907b3e51",
     "mb": 1533, "ram": 2048, "cpu": 4, "porta": 8489, "interna": 3000,
     "txt": "Trasforma documenti, immagini, audio e video da un formato all'altro, senza siti esterni.",
     "dati": {"data": "/app/data"}, "env": {"HTTP_ALLOWED": "true", "ACCOUNT_REGISTRATION": "false", "AUTO_DELETE_EVERY_N_HOURS": "24", "TZ": "Europe/Rome"},
     "segreto": "JWT_SECRET",
     "nota": "Alla prima apertura crei il tuo utente. I file convertiti si cancellano da soli dopo 24 ore."},
    {"id": "lavagna", "gruppo": "Idee e attività", "icona": "✏️", "nome": "Lavagna", "programma": "Excalidraw", "versione": "maggio 2026",
     "immagine": "excalidraw/excalidraw", "sha256": "f7ee194addd607bf831d2af0f0a34463dd4225e426cf35199ef0b12a803398e9",
     "mb": 43, "ram": 128, "cpu": 1, "porta": 8482, "interna": 80,
     "txt": "Schemi, disegni e mappe a mano libera.",
     "nota": "I disegni restano nel browser che usi: salvali su file per portarli altrove."},
    {"id": "diagrammi", "gruppo": "Idee e attività", "icona": "🔷", "nome": "Diagrammi", "programma": "draw.io", "versione": "33.0.3",
     "immagine": "jgraph/drawio", "sha256": "f9ef8906a8079f5f87fe0ccdf26a15af323d6e41988cc03f768d2b939a9e6933",
     "mb": 123, "ram": 768, "cpu": 2, "porta": 8490, "interna": 8080,
     "txt": "Schemi precisi: processi, reti, piante, organigrammi.",
     "nota": "I diagrammi si salvano come file sul tuo computer."},
    {"id": "appunti", "gruppo": "Idee e attività", "icona": "🗒️", "nome": "Appunti", "programma": "Memos", "versione": "26.11.3",
     "immagine": "neosmemo/memos", "sha256": "544d36b5f2a0747addb16e320bd601fddf626e29d71ddcbd371c3443c2636274",
     "mb": 31, "ram": 256, "cpu": 1, "porta": 8491, "interna": 5230,
     "txt": "Note veloci con etichette, caselle da spuntare e allegati, sempre a portata.",
     "dati": {"memos": "/var/opt/memos"}, "env": {"TZ": "Europe/Rome"},
     "nota": "Alla prima apertura crei il tuo utente."},
    {"id": "attivita", "gruppo": "Idee e attività", "icona": "✅", "nome": "Attività e progetti", "programma": "Vikunja", "versione": "2.9.1",
     "immagine": "vikunja/vikunja", "sha256": "16a1048ae97df4a591b5f58e7481445c96a1fbc66bf63c0d76533259612f200a",
     "mb": 61, "ram": 256, "cpu": 1, "porta": 8483, "interna": 3456, "utente": 1000,
     "txt": "Liste, scadenze, lavagna a colonne e calendario dei lavori.",
     "dati": {"db": "/db", "files": "/app/vikunja/files"},
     "env": {"VIKUNJA_DATABASE_PATH": "/db/vikunja.db", "VIKUNJA_CORS_ENABLE": "false", "VIKUNJA_SERVICE_TIMEZONE": "Europe/Rome", "VIKUNJA_DEFAULTSETTINGS_LANGUAGE": "it-IT"},
     "segreto": "VIKUNJA_SERVICE_SECRET",
     "nota": "Alla prima apertura crei il tuo utente: scegli tu nome e password."},
    {"id": "cerca", "gruppo": "Web", "icona": "🔎", "nome": "Ricerca privata", "programma": "SearXNG", "versione": "19 dicembre 2026",
     "immagine": "searxng/searxng", "sha256": "fef6fc765bbf465797b1aa22373b0f034ed2b92943f39ded6d91ab6a7704b84d",
     "mb": 104, "ram": 512, "cpu": 2, "porta": 8492, "interna": 8080,
     "txt": "Cerca su molti motori insieme, senza profilo e senza pubblicità.",
     "dati": {"config": "/etc/searxng", "cache": "/var/cache/searxng"}, "segreto": "SEARXNG_SECRET"},
    {"id": "notizie", "gruppo": "Web", "icona": "📰", "nome": "Notizie e siti seguiti", "programma": "FreshRSS", "versione": "1.31.0",
     "immagine": "freshrss/freshrss", "sha256": "31b0acfcb8e11600aa6ce697ff8d9d7ea620c85d766e5e764f487b433d20d066",
     "mb": 91, "ram": 256, "cpu": 1, "porta": 8493, "interna": 80,
     "txt": "Le novità dei siti che segui in un posto solo, in ordine di arrivo.",
     "dati": {"data": "/var/www/FreshRSS/data"}, "env": {"TZ": "Europe/Rome", "CRON_MIN": "13,43"},
     "nota": "Alla prima apertura una procedura breve ti fa scegliere lingua e utente."},
    {"id": "codice", "gruppo": "Programmare", "icona": "💻", "nome": "Programmare nel browser", "programma": "code-server (VS Code)", "versione": "4.151.0",
     "immagine": "codercom/code-server", "sha256": "b38b1610d4571f3d63ef45ee6382ec5737fc333224f3e2e5a10e53bcead028ea",
     "mb": 376, "ram": 2048, "cpu": 4, "porta": 8484, "interna": 8080, "utente": 1000,
     "txt": "L'editor Visual Studio Code dentro il browser, con il terminale e i tuoi progetti.",
     "dati": {"casa": "/home/coder"}, "env": {"CS_DISABLE_GETTING_STARTED_OVERRIDE": "1"}, "segreto": "PASSWORD", "mostra_segreto": True,
     "argomenti": ["--disable-telemetry", "--disable-update-check"],
     "nota": "Protetto da una password creata apposta: la vedi qui con «Password». Vede solo la sua cartella."},
    {"id": "utilita", "gruppo": "Programmare", "icona": "🧰", "nome": "Cassetta degli attrezzi", "programma": "IT-Tools", "versione": "ottobre 2024",
     "immagine": "corentinth/it-tools", "sha256": "8b8128748339583ca951af03dfe02a9a4d7363f61a216226fc28030731a5a61f",
     "mb": 22, "ram": 128, "cpu": 1, "porta": 8485, "interna": 80,
     "txt": "Convertitori, codici QR, date, testi, reti: tante piccole utilità in una pagina."},
]

# programmi che molti hanno già sul server: si riconoscono dall'immagine e da qui si possono solo aprire
CONOSCIUTI = [("n8n", "⚙️", "n8n", "Automazioni", 5678), ("immich-server", "🖼️", "Immich", "Foto e video", 2283), ("frigate", "📹", "Frigate", "Videocamere", 5000),
              ("uptime-kuma", "📈", "Uptime Kuma", "Controllo dei servizi", 3001), ("homepage", "🏠", "Pannello di casa", "Tutti i servizi in una pagina", 3000),
              ("guacamole/guacamole", "🖥️", "Guacamole", "Computer a distanza", 8080), ("vaultwarden", "🔑", "Vaultwarden", "Password", 80),
              ("dufs", "📁", "File", "Cartelle condivise", 5000)]

# chi ha anche un ingresso protetto da password (https) si apre da lì: la porta senza password spesso è chiusa verso la rete, ed è giusto così
PORTA_PROTETTA = {"frigate": 8971}

STATO: dict[str, dict] = {}
_lock = threading.Lock()
_cfg = None
_RX_SEGRETO = re.compile(r"^[\w-]{20,100}$")


def configura(cfg) -> None:
    global _cfg
    _cfg = cfg


def _cartella() -> str:
    c = str((_cfg.get_path("suite.cartella", "") if _cfg else "") or CARTELLA).rstrip("/")
    return c if re.fullmatch(r"/mnt/[\w./-]+", c) and ".." not in c else CARTELLA


def disponibile() -> bool:
    return sys.platform == "linux" and os.path.exists("/.dockerenv") and bool((host("command -v docker") or "").strip())


def _c(pid: str) -> dict | None:
    return next((c for c in CATALOGO if c["id"] == pid), None)


def _immagine(c: dict) -> str:
    return f"{c['immagine']}@sha256:{c['sha256']}"


def _ok(cmd: str, timeout: int = 60) -> str:
    """Comando sul server che deve riuscire: l'ultima riga dice com'è andata, perché `host` non restituisce il codice d'uscita."""
    out = host(f"( {cmd} ) 2>&1; echo __ESITO_$?", timeout)
    testo, _, esito = out.rpartition("__ESITO_")
    if esito.strip() != "0":
        raise RuntimeError(testo.strip()[-300:] or "comando non riuscito")
    return testo.strip()


# ---------------------------------------------------------------- stato
def _contenitori() -> list[dict]:
    """Tutti i contenitori con immagine, stato, etichetta della Suite e porte. Le variabili (che possono contenere password) non si leggono."""
    fmt = ('{"nome":{{json .Name}},"img":{{json .Config.Image}},"stato":{{json .State.Status}},"et":{{json (index .Config.Labels "' + ETICHETTA
           + '")}},"rete":{{json .HostConfig.NetworkMode}},"porte":{{json .HostConfig.PortBindings}},'
           + '"web":{{json (index .Config.Labels "net.unraid.docker.webui")}},"ip":"{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"}')
    out = []
    for riga in host(f"ids=$(docker ps -aq); [ -n \"$ids\" ] && docker inspect --format {shlex.quote(fmt)} $ids").splitlines():
        try:
            out.append(json.loads(riga))
        except ValueError:
            continue
    return out


def _porta(k: dict, interna: int) -> tuple[str, int] | None:
    """(indirizzo, porta) con cui si apre dal browser; indirizzo vuoto = lo stesso con cui si apre Alisa."""
    for v in ((k.get("porte") or {}).get(f"{interna}/tcp") or []):
        if str(v.get("HostPort", "")).isdigit():
            ip = v.get("HostIp") or ""
            return ("" if ip in ("", "0.0.0.0", "::") else ip), int(v["HostPort"])
    return ("", interna) if k.get("rete") == "host" else None


def _gia_presenti(tutti: list[dict]) -> list[dict]:
    out = []
    for chiave, icona, nome, txt, interna in CONOSCIUTI:
        for k in tutti:
            if k.get("et") or k.get("stato") != "running" or chiave not in str(k.get("img", "")):
                continue
            sicura = _porta(k, PORTA_PROTETTA[chiave]) if chiave in PORTA_PROTETTA and k.get("rete") != "host" else None
            p = sicura or _porta(k, interna)
            if p and p[0] not in ("127.0.0.1", "::1"):
                x = {"icona": icona, "nome": nome, "txt": txt, "indirizzo": p[0], "porta": p[1], "https": bool(sicura)}
                if sicura and (aperta := _porta(k, interna)) and aperta[0] not in ("127.0.0.1", "::1"):
                    x["libera"] = {"porta": aperta[1]}   # la porta senza accesso: la pagina la usa solo se da quel dispositivo risponde davvero
                out.append(x)
                break
    return out


_lisci = re.compile(r"[^a-z0-9]+")
_NON_PAGINE = {11434, 11435}   # motori dei modelli: rispondono, ma non hanno una pagina da aprire


def _di_casa(host_: str) -> bool:
    """Indirizzo di casa o della rete privata Tailscale, non un sito pubblico."""
    try:
        ip = ipaddress.ip_address(host_)
        return ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")
    except ValueError:
        return "." not in host_ or host_.endswith((".ts.net", ".local", ".lan", ".home", ".internal", ".home.arpa"))


def _voce_url(nome: str, url: str, txt: str = "") -> dict | None:
    try:
        p = urlsplit(url)
        porta = p.port or (443 if p.scheme == "https" else 80)
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.query or not _di_casa(p.hostname) or porta in _NON_PAGINE:
        return None
    return {"icona": "🔗", "nome": " ".join(nome.split())[:60], "txt": " ".join(str(txt or "").split())[:120], "indirizzo": p.hostname, "porta": porta,
            "https": p.scheme == "https", "url": url}


def _dal_pannello(tutti: list[dict]) -> list[dict]:
    """Servizi già elencati nel pannello Homepage di casa: si leggono solo nome, descrizione e indirizzo (il file può contenere chiavi)."""
    k = next((k for k in tutti if k.get("stato") == "running" and not k.get("et") and "gethomepage/homepage" in str(k.get("img", ""))), None)
    if not k:
        return []
    try:
        dati = yaml.safe_load(host(f"docker exec {shlex.quote(k['nome'].lstrip('/'))} cat /app/config/services.yaml"))
    except yaml.YAMLError:
        return []
    out = []

    def scendi(x):
        for y in x if isinstance(x, list) else []:
            for nome, v in y.items() if isinstance(y, dict) else []:
                if isinstance(v, list):
                    scendi(v)
                elif isinstance(v, dict) and isinstance(v.get("href"), str):
                    out.append(_voce_url(str(nome), v["href"], v.get("description", "")))
    scendi(dati)
    return [x for x in out if x]


def _dalle_etichette(tutti: list[dict]) -> list[dict]:
    """Contenitori con una pagina web dichiarata a Unraid: http://[IP]:[PORT:8080]/."""
    out = []
    for k in tutti:
        m = re.fullmatch(r"(https?)://\[IP\](?::(?:\[PORT:(\d+)\]|(\d+)))?(/[\w./#-]*)?", str(k.get("web") or ""))
        if not m or k.get("et") or k.get("stato") != "running":
            continue
        interna = int(m[2] or m[3] or (443 if m[1] == "https" else 80))
        propria = k.get("rete") not in ("bridge", "host") and not k.get("porte")   # ha un suo indirizzo nella rete di casa
        ip = (str(k.get("ip") or "").split() or [""])[0] if propria else ""
        p = (ip, interna) if propria and ip else _porta(k, interna)
        if p and p[0] not in ("127.0.0.1", "::1") and p[1] not in _NON_PAGINE:
            nome = re.sub(r"[_-]+", " ", k["nome"].lstrip("/")).strip()
            out.append({"icona": "🔗", "nome": nome[:1].upper() + nome[1:], "txt": "", "indirizzo": p[0], "porta": p[1], "https": m[1] == "https", "via": m[4] or "/"})
    return out


def _trovati(tutti: list[dict]) -> list[dict]:
    """Tutti i servizi del server da mostrare sulla scrivania, senza doppioni e senza Alisa stessa."""
    out, nomi = [], []
    for x in _gia_presenti(tutti) + _dal_pannello(tutti) + [v for v in [_voce_url("Home Assistant", str((_cfg.get_path("home_assistant.url", "") if _cfg else "") or ""), "La casa")] if v] + _dalle_etichette(tutti):
        n = _lisci.sub("", x["nome"].lower())
        gia = next((y for y in out if y["porta"] == x["porta"] and x["porta"] not in (80, 443)), None)
        if gia and "url" not in gia and urlsplit(x.get("url", "")).path.strip("/"):
            gia["via"] = urlsplit(x["url"]).path   # il programma non sta nella prima pagina (es. /guacamole/)
        if gia or any(n in y or y in n for y in nomi if min(len(n), len(y)) > 4) or re.match(r"(alisa|alisai)(conmicrofono.*)?$", n):
            continue
        nomi.append(n)
        out.append(x)
    return out


_finestre: dict[tuple, tuple[float, dict]] = {}


def _prova(ip: str, porta: int, via: str = "/") -> dict:
    """Come risponde un programma: finestra (si lascia aprire dentro una finestra? lo dicono le sue intestazioni), accesso (chiede di entrare),
    errore («spento» se nessuno risponde, «chiave» se non ha una pagina ma vuole una chiave)."""
    ora = time.time()
    if (v := _finestre.get((ip, porta))) and ora - v[0] < 600:
        return v[1]
    try:
        with requests.get(f"http://{ip or '127.0.0.1'}:{porta}{via}", timeout=2.5, stream=True) as r:
            csp = re.search(r"frame-ancestors([^;]*)", r.headers.get("Content-Security-Policy", ""), re.I)
            d = {"finestra": r.status_code < 400 and not r.headers.get("X-Frame-Options") and (csp is None or "*" in csp[1].split()),
                 "accesso": r.status_code == 401 or bool(re.search(r"/(login|signin|sign-in|auth)\b", str(getattr(r, "url", "")), re.I)),
                 "errore": "chiave" if r.status_code == 401 and "json" in r.headers.get("Content-Type", "") else ""}
            va = r.status_code < 400
        if va:   # c'è chi risponde solo all'indirizzo numerico e rifiuta i nomi (per esempio quello di Tailscale): va aperto col numero
            try:
                with requests.get(f"http://{ip or '127.0.0.1'}:{porta}{via}", headers={"Host": f"nome-di-prova.ts.net:{porta}"}, timeout=2.5, stream=True) as r:
                    d["numero"] = r.status_code in (400, 403, 421)
            except requests.RequestException:
                pass
    except requests.Timeout:
        return {"finestra": False, "accesso": False, "errore": ""}   # lento: forse si sta ancora avviando, non si ricorda
    except requests.RequestException:
        return {"finestra": False, "accesso": False, "errore": "spento"}
    _finestre[(ip, porta)] = (ora, d)
    return d


def _in_finestra(ip: str, porta: int) -> bool:
    return _prova(ip, porta)["finestra"]


def _ascolti() -> tuple[set[str], dict[int, set[str]]]:
    """(indirizzi di questo server, porta -> indirizzi su cui risponde; «*» = tutti). Serve a dare a ogni dispositivo l'indirizzo che può raggiungere."""
    righe = host("ip -4 -o addr show scope global | awk '{print \"ip\", $4}'; ss -Hltn | awk '{print \"su\", $4}'").splitlines()
    miei, porte = set(), {}
    for r in righe:
        tipo, _, v = r.strip().partition(" ")
        if tipo == "ip":
            miei.add(v.split("/")[0])
        elif tipo == "su" and ":" in v:
            ip, _, p = v.rpartition(":")
            ip = ip.split("%")[0].strip("[]")
            if p.isdigit():
                porte.setdefault(int(p), set()).add("*" if ip in ("*", "0.0.0.0", "::") else ip)
    return miei, porte


def _situa(presenti: list[dict]) -> None:
    """Aggiunge a ogni servizio di questo server gli indirizzi su cui risponde (casa, Tailscale o tutti)."""
    miei, porte = _ascolti()
    if not miei:
        return
    def dove(porta):
        su = porte.get(porta, set())
        return ["*"] if "*" in su else sorted(i for i in su if i in miei)
    for x in presenti:
        if x.get("indirizzo") and x["indirizzo"] not in miei:
            continue   # sta su un'altra macchina o ha un suo nome
        x["indirizzi"] = dove(x["porta"])
        if x.get("libera"):
            x["libera"]["indirizzi"] = ["*"] if "*" in dove(x["libera"]["porta"]) else dove(x["libera"]["porta"])
            x["libera"]["altri"] = sorted(i for i in miei if _di_casa(i) and not i.startswith("172."))


def _libero() -> dict:
    r = host("awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; df -Pm /var/lib/docker | awk 'END{print $4}'").split()
    return {"ram_mb": int(r[0]), "disco_gb": int(r[1]) // 1024} if len(r) == 2 and all(x.isdigit() for x in r) else {"ram_mb": 0, "disco_gb": 0}


def elenco() -> dict:
    if not disponibile():
        return {"disponibile": False, "pacchetti": [], "presenti": []}
    tutti = _contenitori()
    miei = {k["et"]: k for k in tutti if k.get("et") and k["nome"].lstrip("/") == PREFISSO + k["et"]}
    out = []
    for c in CATALOGO:
        k, s = miei.get(c["id"]), STATO.get(c["id"], {})
        p = _porta(k, c["interna"]) if k else None
        out.append({**{x: c[x] for x in ("id", "gruppo", "icona", "nome", "programma", "versione", "mb", "ram", "txt")}, "nota": c.get("nota", ""),
                    "password": bool(c.get("mostra_segreto")), "https": bool(c.get("https")), "installato": bool(k), "acceso": bool(k and k["stato"] == "running"), "porta": p[1] if p else 0,
                    "fase": s.get("fase", ""), "pct": s.get("pct", 0), "errore": s.get("errore", "")})
    presenti = _trovati(tutti)
    aperti = [x for x in out if x["acceso"] and x["porta"]] + presenti
    _situa(presenti)
    def prova(x):
        if x.get("https"):
            return {"finestra": False}
        ip = next((i for i in x.get("indirizzi", []) if i != "*"), x.get("indirizzo", ""))
        return _prova(ip, x["porta"], x.get("via") or urlsplit(x.get("url", "")).path or "/")
    with ThreadPoolExecutor(12) as ex:
        for x, d in zip(aperti, ex.map(prova, aperti)):
            x.update(d)
    return {"disponibile": True, "pacchetti": out, "presenti": presenti, "libero": _libero()}


# ---------------------------------------------------------------- azioni
def _porta_libera(preferita: int) -> int:
    usate = {int(x) for x in re.findall(r":(\d+)\s", host("ss -ltnH | awk '{print $4\" \"}'") + " ")}
    for k in _contenitori():   # anche quelli spenti: alla riaccensione la porta serve a loro
        for v in (k.get("porte") or {}).values():
            usate |= {int(x["HostPort"]) for x in v or [] if str(x.get("HostPort", "")).isdigit()}
    for p in range(preferita, preferita + 200, 10):
        if p not in usate:
            return p
    raise RuntimeError("non trovo una porta libera sul server")


def _scarica(c: dict) -> None:
    """Scarica l'immagine seguendo i pezzi finiti. Docker controlla da solo l'impronta SHA-256."""
    argv = ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--", "docker", "pull", _immagine(c)]
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    pezzi, fatti, ultima = set(), set(), ""
    for riga in p.stdout:
        ultima = riga.strip() or ultima
        m = re.match(r"([0-9a-f]{12}): (.+)", riga.strip())
        if not m:
            continue
        pezzi.add(m[1])
        if m[2].startswith(("Pull complete", "Already exists")):
            fatti.add(m[1])
        STATO[c["id"]]["pct"] = 5 + int(80 * len(fatti) / max(len(pezzi), 1))
    if p.wait() != 0:
        raise RuntimeError("lo scaricamento non è riuscito: " + ultima[-160:])


def _file_segreto(c: dict) -> str:
    return f"{_cartella()}/{c['id']}/segreto.env"


def _prepara_dati(c: dict) -> None:
    base = f"{_cartella()}/{c['id']}"
    cmd = [f"mkdir -p {shlex.quote(base)}", f"chmod 700 {shlex.quote(base)}"]
    for d in c.get("dati", {}):
        q = shlex.quote(f"{base}/{d}")
        cmd.append(f"mkdir -p {q}")
        if c.get("utente"):
            cmd.append(f"chown {c['utente']}:{c['utente']} {q}")
    if c.get("segreto"):   # creato una volta sola: reinstallando si ritrovano gli stessi dati e la stessa password
        f = shlex.quote(_file_segreto(c))
        cmd.append(f"( [ -s {f} ] || ( umask 077; echo {c['segreto']}={secrets.token_urlsafe(24)} > {f} ) )")
    _ok(" && ".join(cmd))
    if c.get("router"):
        _chiave_router(c)


def _chiave_router(c: dict) -> None:
    """La chiave del programma per il Router: si riusa quella di prima se è ancora valida, perché il programma può averla già salvata nei suoi dati."""
    from alisai import router
    f = shlex.quote(_file_segreto(c))
    router.di_programma(c["id"], True)
    vecchia = host(f"sed -n 's/^OPENAI_API_KEYS=//p' {f}").strip()
    if vecchia and router.valida(vecchia):
        return
    r = router.crea_chiave(c["nome"], c["id"])
    if not r["ok"]:
        raise RuntimeError(r["errore"])
    _ok(f"umask 077; sed -i '/^OPENAI_API_KEYS=/d' {f} && echo OPENAI_API_KEYS={r['chiave']} >> {f}")


def comando(c: dict, porta: int) -> str:
    """Il comando che crea il contenitore: niente privilegi, niente accesso a Docker, tetto a memoria, processore e numero di processi."""
    a = ["docker", "run", "-d", "--name", PREFISSO + c["id"], "--label", f"{ETICHETTA}={c['id']}", "--restart", "unless-stopped",
         "--security-opt", "no-new-privileges", "--memory", f"{c['ram']}m", "--memory-swap", f"{c['ram']}m", "--cpus", str(c["cpu"]), "--pids-limit", "512",
         "--log-opt", "max-size=5m", "--log-opt", "max-file=2", "-p", f"{porta}:{c['interna']}"]
    for d, dentro in c.get("dati", {}).items():
        a += ["-v", f"{_cartella()}/{c['id']}/{d}:{dentro}"]
    env = dict(c.get("env", {}))
    if c.get("router"):   # parla col modello passando dal Router di Alisa, mai direttamente con Ollama
        a += ["--add-host", "host.docker.internal:host-gateway"]
        env["OPENAI_API_BASE_URLS"] = f"http://host.docker.internal:{int(_cfg.get_path('server.porta', 8765)) if _cfg else 8765}/v1"
    for k, v in env.items():
        a += ["-e", f"{k}={v}"]
    if c.get("segreto"):
        a += ["--env-file", _file_segreto(c)]
    return " ".join(shlex.quote(x) for x in [*a, _immagine(c), *c.get("argomenti", [])])


def _mio(c: dict) -> bool:
    """Il contenitore esiste ed è stato creato dalla Suite: uno con lo stesso nome ma senza etichetta non si tocca."""
    return any(k["nome"].lstrip("/") == PREFISSO + c["id"] and k.get("et") == c["id"] for k in _contenitori())


def _controlla_ram(c: dict) -> None:
    lib = _libero()["ram_mb"]
    serve = c["ram"] // 2 + MARGINE_RAM_MB   # il tetto è per i momenti di punta: di solito ne usano meno della metà
    if lib < serve:
        raise RuntimeError(f"sul server c'è poca memoria libera ({lib} MB, ne servono {serve}): spegni un altro programma della Suite e riprova")


def _aspetta(c: dict, porta: int, secondi: int = 150) -> None:
    """Pronto quando risponde davvero, non appena il contenitore esiste."""
    _ok(f"i=0; until curl -sk -o /dev/null -m 3 {'https' if c.get('https') else 'http'}://127.0.0.1:{porta}/; do i=$((i+1)); "
        f"[ \"$(docker inspect -f '{{{{.State.Running}}}} {{{{.RestartCount}}}}' {PREFISSO}{c['id']})\" = 'true 0' ] || {{ echo 'il programma si è fermato da solo'; exit 1; }}; "
        f"[ $i -ge {secondi // 2} ] && {{ echo 'il programma non risponde'; exit 1; }}; sleep 2; done", secondi * 3)


def _installa(c: dict) -> None:
    s = STATO[c["id"]]
    _controlla_ram(c)
    if _libero()["disco_gb"] < 3 * c["mb"] / 1000 + 5:
        raise RuntimeError("sul disco di Docker non c'è abbastanza spazio")
    s.update(fase="scarico", pct=5)
    _scarica(c)
    s.update(fase="preparo", pct=87)
    _prepara_dati(c)
    porta = _porta_libera(c["porta"])
    try:
        _ok(comando(c, porta), 120)
        s.update(fase="avvio", pct=93)
        _aspetta(c, porta, c.get("attesa", 150))
    except Exception:
        if _mio(c):   # un'installazione a metà non resta in giro
            log.warning("suite %s: %s", c["id"], host(f"docker logs --tail 5 {PREFISSO}{c['id']} 2>&1")[-400:])
            host(f"docker rm -f {PREFISSO}{c['id']}")
        raise


def _accendi(c: dict) -> None:
    _controlla_ram(c)
    _ok(f"docker start {PREFISSO}{c['id']}", 60)
    k = next(k for k in _contenitori() if k.get("et") == c["id"])
    _aspetta(c, _porta(k, c["interna"])[1], c.get("attesa", 150))


def _spegni(c: dict) -> None:
    _ok(f"docker stop {PREFISSO}{c['id']}", 60)


def _togli(c: dict) -> None:
    _ok(f"docker rm -f {PREFISSO}{c['id']}", 60)
    host(f"docker rmi {shlex.quote(_immagine(c))}", 120)   # i dati restano nella loro cartella
    if c.get("router"):
        from alisai import router
        router.di_programma(c["id"], False)


AZIONI = {"installa": (_installa, "avvio"), "accendi": (_accendi, "accendo"), "spegni": (_spegni, "spengo"), "togli": (_togli, "tolgo")}


def _lavoro(c: dict, azione: str) -> None:
    try:
        AZIONI[azione][0](c)
        STATO[c["id"]] = {}
        log.info("suite: %s %s", azione, c["nome"])
    except Exception as e:  # noqa: BLE001
        log.warning("suite: %s %s non riuscito: %s", azione, c["id"], e)
        STATO[c["id"]] = {"fase": "", "pct": 0, "errore": str(e)[:240]}


def esegui(pid: str, azione: str) -> dict:
    c = _c(pid)
    if not c or azione not in AZIONI:
        return {"ok": False, "errore": "richiesta non valida"}
    if not disponibile():
        return {"ok": False, "errore": "la Suite funziona solo quando Alisa gira sul server"}
    mio = _mio(c)
    if azione == "installa" and mio:
        return {"ok": False, "errore": "è già installato"}
    if azione != "installa" and not mio:
        return {"ok": False, "errore": "non è installato"}
    with _lock:
        if any(s.get("fase") for s in STATO.values()):
            return {"ok": False, "errore": "c'è già un lavoro in corso: aspetta che finisca"}
        STATO[pid] = {"fase": AZIONI[azione][1], "pct": 2, "errore": ""}
    threading.Thread(target=_lavoro, args=(c, azione), daemon=True, name=f"suite-{pid}").start()
    return {"ok": True}


def password(pid: str) -> dict:
    """La password creata per il programma (solo quelli che ne hanno una da digitare)."""
    c = _c(pid)
    if not c or not c.get("mostra_segreto") or not disponibile():
        return {"ok": False, "errore": "questo programma non ha una password"}
    v = host(f"cat {shlex.quote(_file_segreto(c))} 2>/dev/null").partition("=")[2].strip()
    return {"ok": True, "password": v} if _RX_SEGRETO.match(v) else {"ok": False, "errore": "password non trovata"}
