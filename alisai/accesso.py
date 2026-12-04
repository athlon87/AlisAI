"""Accesso da fuori casa (versione per un solo PC): AlisAI sta acceso sul PC di casa e la raggiungi dall'ufficio, dal telefono, da un altro PC.

Tre scelte, dalla più privata alla più comoda:
  nessuno     solo questo PC (predefinito: niente esce dal computer)
  tailscale   rete privata tua: solo i tuoi dispositivi con Tailscale (gratis); serve installare Tailscale (programma di sistema)
  cloudflare  link temporaneo senza account (Cloudflare Tunnel «quick»): cloudflared portatile dentro la cartella di AlisAI

In ogni caso per entrare serve la chiave di accesso di AlisAI (dati/token.txt): il link che mostriamo la contiene dopo il «#»
(il browser non la manda mai al server nell'indirizzo). Il sistema scelto si riavvia da solo con AlisAI.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

from alisai.config import DATA, ROOT

log = logging.getLogger("accesso")

SISTEMI = [
    {"id": "nessuno", "nome": "Solo questo PC", "consigliato": False,
     "txt": "AlisAI si apre solo su questo computer. Niente esce di casa.",
     "pro": "Massima privacy: nessuna porta aperta, nessun servizio esterno.",
     "contro": "Non la raggiungi da fuori (ufficio, telefono, altri PC)."},
    {"id": "tailscale", "nome": "Tailscale (rete privata tua)", "consigliato": True,
     "txt": "Una rete privata fra i tuoi dispositivi: il PC di casa e il tuo telefono o il PC dell'ufficio, e nessun altro.",
     "pro": "Privata e cifrata da un capo all'altro, gratis per uso personale, indirizzo fisso, nessun link pubblico.",
     "contro": "Va installato Tailscale (tailscale.com/download) con un account gratuito su ogni dispositivo da cui vuoi entrare."},
    {"id": "vpn", "nome": "La mia VPN o la rete di casa (OpenVPN, WireGuard, router)", "consigliato": False,
     "txt": "Se hai già una VPN (OpenVPN o WireGuard del router, del NAS o di un server) entri in quella e raggiungi AlisAI come se fossi a casa.",
     "pro": "Nessun servizio esterno: usi la tua VPN. Ottima se l'hai già, anche per più dispositivi.",
     "contro": "La VPN la configuri tu (AlisAI non fa da server VPN). AlisAI ascolta sulla rete di casa: Windows chiede di consentire l'accesso e dentro la tua rete entra chi ha la chiave."},
    {"id": "cloudflare", "nome": "Link temporaneo (Cloudflare)", "consigliato": False,
     "txt": "Crea un indirizzo internet temporaneo che puoi aprire da qualunque browser, senza installare nulla sull'altro dispositivo.",
     "pro": "Comodissimo: nessun account, nessuna installazione dall'altra parte; basta il link.",
     "contro": "Meno privato: il traffico passa dai server di Cloudflare e chiunque abbia il link e la chiave entra. L'indirizzo cambia a ogni avvio."},
]

STATO: dict = {"sistema": "nessuno", "attivo": False, "url": "", "errore": "", "fase": "", "creato_da_noi": False}
_proc: subprocess.Popen | None = None
_lock = threading.Lock()
SERVER = sys.platform == "linux"   # sul server Unraid (container): Tailscale sta sull'host, i comandi passano da nsenter
CF_DIR = (DATA if SERVER else ROOT) / "accesso"
CF_EXE = CF_DIR / ("cloudflared" if SERVER else "cloudflared.exe")
_NO_WIN = 0x08000000 if os.name == "nt" else 0
_HOST = ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--"] if SERVER and os.path.exists("/.dockerenv") else []


# ---------------------------------------------------------------- Tailscale
def tailscale_exe() -> str:
    if SERVER:   # sul server Tailscale è installato sull'host Unraid
        try:
            r = subprocess.run([*_HOST, "sh", "-c", "command -v tailscale"], capture_output=True, text=True, timeout=10)
            return r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
        except Exception:  # noqa: BLE001
            return ""
    p = shutil.which("tailscale")
    if p:
        return p
    for c in (Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tailscale" / "tailscale.exe",
              Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Tailscale" / "tailscale.exe"):
        if c.exists():
            return str(c)
    return ""


def _ts(args: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    if SERVER:
        return subprocess.run([*_HOST, "tailscale", *args], capture_output=True, text=True, timeout=timeout)
    return subprocess.run([tailscale_exe(), *args], capture_output=True, text=True, timeout=timeout, creationflags=_NO_WIN)


def tailscale_stato() -> dict:
    """{installato, connesso, nome}: nome è l'indirizzo di questo PC dentro la rete Tailscale (xxx.tailNNN.ts.net)."""
    if not tailscale_exe():
        return {"installato": False, "connesso": False, "nome": ""}
    try:
        import json
        r = _ts(["status", "--json"], 10)
        d = json.loads(r.stdout or "{}")
        nome = str((d.get("Self") or {}).get("DNSName", "")).rstrip(".")
        return {"installato": True, "connesso": d.get("BackendState") == "Running" and bool(nome), "nome": nome, "stato": d.get("BackendState", "")}
    except Exception as e:  # noqa: BLE001
        return {"installato": True, "connesso": False, "nome": "", "errore": str(e)[:100]}


def _tailscale_avvia(porta: int) -> tuple[bool, str]:
    st = tailscale_stato()
    if not st["installato"]:
        return False, "Tailscale non è installato su questo PC: scaricalo da tailscale.com/download, accedi, poi riprova."
    if not st["connesso"]:
        return False, "Tailscale è installato ma non è collegato: aprilo, accedi al tuo account e riprova."
    try:   # già configurato (come sul server di casa): si usa così com'è, senza toccarlo
        gia = _ts(["serve", "status"], 10)
        if ":8443" in (gia.stdout or ""):
            STATO.update(url=f"https://{st['nome']}:8443", creato_da_noi=False)
            return True, ""
    except Exception:  # noqa: BLE001
        pass
    r = _ts(["serve", "--bg", "--https=8443", f"http://127.0.0.1:{porta}"], 25)
    STATO["creato_da_noi"] = r.returncode == 0
    if r.returncode != 0:
        return False, ("Tailscale non ha accettato il comando: " + (r.stderr or r.stdout).strip()[:200] +
                       " (se parla di HTTPS, attivalo dal pannello di Tailscale → DNS → HTTPS Certificates)")
    STATO.update(url=f"https://{st['nome']}:8443")
    return True, ""


def _tailscale_ferma():
    try:   # si spegne solo ciò che abbiamo acceso noi: una configurazione che c'era già resta com'è
        if STATO.get("creato_da_noi") and tailscale_exe():
            _ts(["serve", "--https=8443", "off"], 15)
            STATO["creato_da_noi"] = False
    except Exception:  # noqa: BLE001
        log.debug("tailscale serve off", exc_info=True)


# ---------------------------------------------------------------- Cloudflare (cloudflared portatile)
def cloudflared_installato() -> bool:
    return CF_EXE.exists()


def installa_cloudflared(scrivi=print) -> bool:
    """Scarica cloudflared.exe ufficiale da GitHub dentro ./accesso, controllando l'impronta SHA-256 dichiarata da GitHub."""
    if CF_EXE.exists():
        return True
    try:
        STATO.update(fase="scarico cloudflared", errore="")
        r = requests.get("https://api.github.com/repos/cloudflare/cloudflared/releases/latest", timeout=20, headers={"User-Agent": "AlisAI"})
        r.raise_for_status()
        nome_file = "cloudflared-linux-amd64" if SERVER else "cloudflared-windows-amd64.exe"
        a = next(x for x in r.json()["assets"] if x["name"] == nome_file)
        atteso = str(a.get("digest", "")).replace("sha256:", "").lower()
        if len(atteso) != 64:
            raise RuntimeError("GitHub non dichiara l'impronta del file: non lo installo")
        CF_DIR.mkdir(parents=True, exist_ok=True)
        part = CF_EXE.with_suffix(".part")
        h = hashlib.sha256()
        with requests.get(a["browser_download_url"], stream=True, timeout=(15, 60), headers={"User-Agent": "AlisAI"}) as d, part.open("wb") as out:
            d.raise_for_status()
            for blocco in d.iter_content(1 << 20):
                out.write(blocco)
                h.update(blocco)
        if h.hexdigest() != atteso:
            part.unlink(missing_ok=True)
            raise RuntimeError("l'impronta SHA-256 del file scaricato non corrisponde: lo scarto")
        part.replace(CF_EXE)
        if SERVER:
            CF_EXE.chmod(0o755)
        scrivi("cloudflared installato")
        STATO.update(fase="")
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("cloudflared non installato: %s", e)
        STATO.update(fase="", errore=f"cloudflared non installato: {str(e)[:150]}")
        return False


def _cloudflare_avvia(porta: int) -> tuple[bool, str]:
    global _proc
    if not CF_EXE.exists() and not installa_cloudflared():
        return False, STATO.get("errore") or "cloudflared non disponibile"
    with _lock:
        if _proc is not None and _proc.poll() is None:
            return True, ""
        _proc = subprocess.Popen([str(CF_EXE), "tunnel", "--url", f"http://127.0.0.1:{porta}", "--no-autoupdate"], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, errors="replace", creationflags=_NO_WIN)
        try:
            from alisai.ollama_locale import _lega_al_processo
            _lega_al_processo(_proc)   # si chiude da solo se AlisAI sparisce
        except Exception:  # noqa: BLE001
            pass
    trovato: list[str] = []

    def leggi(p=_proc):
        for riga in p.stderr:
            m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", riga)
            if m and not trovato:
                trovato.append(m.group(0))
    threading.Thread(target=leggi, daemon=True, name="cloudflared-log").start()
    for _ in range(90):
        if trovato:
            STATO.update(url=trovato[0])
            return True, ""
        if _proc.poll() is not None:
            break
        time.sleep(0.5)
    _cloudflare_ferma()
    return False, "Cloudflare non ha creato il link (controlla la connessione a internet)."


def _cloudflare_ferma():
    global _proc
    with _lock:
        if _proc is not None and _proc.poll() is None:
            try:
                _proc.terminate()
                _proc.wait(6)
            except Exception:  # noqa: BLE001
                try:
                    _proc.kill()
                except Exception:  # noqa: BLE001
                    pass
        _proc = None


# ---------------------------------------------------------------- comandi comuni
def ip_lan() -> str:
    """Indirizzo di questo PC nella rete di casa (quello con cui lo raggiungi dalla VPN). Sul server: quello dell'host Unraid, non del container."""
    if SERVER:
        try:
            r = subprocess.run([*_HOST, "sh", "-c", "ip -4 route get 1.1.1.1"], capture_output=True, text=True, timeout=8)
            m = re.search(r"src (\d+\.\d+\.\d+\.\d+)", r.stdout)
            if m:
                return m.group(1)
        except Exception:  # noqa: BLE001
            pass
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def scelto() -> str:
    """Il sistema scelto (dalla configurazione guidata o dalle Impostazioni)."""
    try:
        import yaml
        return str((yaml.safe_load((DATA / "config_utente.yaml").read_text(encoding="utf-8")) or {}).get("accesso", {}).get("sistema", "nessuno"))
    except Exception:  # noqa: BLE001
        return "nessuno"


def memorizza(sistema: str):
    import yaml
    f = DATA / "config_utente.yaml"
    try:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        d = {}
    d["accesso"] = {"sistema": sistema if sistema in {s["id"] for s in SISTEMI} else "nessuno"}
    f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")


def host_ascolto(host_config: str) -> str:
    """Con «La mia VPN» AlisAI ascolta sulla rete di casa; in tutti gli altri casi solo su questo PC (i tunnel arrivano da 127.0.0.1)."""
    return "0.0.0.0" if scelto() == "vpn" else host_config


def avvia(sistema: str, porta: int, host_attuale: str = "127.0.0.1") -> tuple[bool, str]:
    ferma()
    if sistema == "vpn":
        if host_attuale not in ("0.0.0.0", "::"):
            STATO.update(sistema=sistema, attivo=False, url=f"http://{ip_lan()}:{porta}", errore="")
            return False, "Riavvia AlisAI: da ora ascolta anche sulla rete di casa (Windows ti chiederà di consentirlo)."
        STATO.update(url=f"http://{ip_lan()}:{porta}")
        ok, err = True, ""
    elif sistema == "tailscale":
        ok, err = _tailscale_avvia(porta)
    elif sistema == "cloudflare":
        ok, err = _cloudflare_avvia(porta)
    else:
        return True, ""
    STATO.update(sistema=sistema, attivo=ok, errore=err, url=STATO["url"] if ok else "")
    if ok:
        log.info("accesso da fuori attivo (%s): %s", sistema, STATO["url"])
    else:
        log.warning("accesso da fuori non attivo (%s): %s", sistema, err)
    return ok, err


def ferma():
    _cloudflare_ferma()
    if STATO.get("sistema") == "tailscale" and STATO.get("attivo"):
        _tailscale_ferma()
    STATO.update(attivo=False, url="")


def qr_svg(testo: str) -> str:
    """Codice QR in SVG (per aprire il link dal telefono). Se la libreria manca, nessun QR."""
    try:
        import io

        import segno
        buf = io.BytesIO()
        segno.make(testo, error="m").save(buf, kind="svg", scale=4, border=2, dark="#000000", light="#ffffff", xmldecl=False, nl=False)
        return buf.getvalue().decode("utf-8")
    except Exception:  # noqa: BLE001
        return ""


def locale_host_ok(host_header: str) -> bool:
    """Una richiesta arrivata dal tunnel (Tailscale/Cloudflare) ha come Host l'indirizzo pubblico: le pagine solo-locali la rifiutano."""
    h = (host_header or "").strip().lower()
    h = h.rsplit(":", 1)[0] if not h.startswith("[") else h.split("]")[0] + "]"
    return h in ("127.0.0.1", "localhost", "[::1]", "")


def origine_ok(origin: str, host: str, inoltrato: str = "") -> bool:
    """Difesa CSRF: una richiesta che CAMBIA qualcosa e arriva da un browser porta l'intestazione Origin; se non e' la stessa pagina di AlisAI
    (stesso indirizzo e porta) l'ha mandata un altro sito aperto nel browser dell'utente, e va rifiutata. Senza Origin (script, curl, app) passa."""
    if not origin:
        return True
    o = origin.strip().lower()
    if o == "null":
        return False
    n = o.split("://", 1)[-1].rstrip("/")
    return n in {x.strip().lower() for x in (host, inoltrato) if x and x.strip()}
