"""L'hardware vero del server, letto dalla macchina (niente nomi scritti nel codice): processore, RAM, schede video
e quali servizi stanno usando ciascuna scheda. Serve ad Alisa per sapere di cosa è fatta («STATO REALE DI TE STESSA»)."""
from __future__ import annotations

import logging
import re
import sys
import time

log = logging.getLogger("alisai")

_cache: dict = {"ts": 0.0, "dati": None}
DURATA = 600   # l'hardware non cambia spesso: si rilegge ogni 10 minuti

# nomi dei contenitori -> cosa fanno, solo per i più comuni (gli altri compaiono col loro nome)
RUOLI = {"ollama": "il tuo cervello (Ollama)", "ollama-cpu": "il cervello di riserva su CPU", "whisper": "la trascrizione della voce di Home Assistant (Whisper)",
         "alisai": "te stessa (trascrizione Discord e memoria)", "immich_machine_learning": "il riconoscimento delle foto (Immich)"}


def nome_cpu() -> str:
    """Il processore come lo vede il kernel (nel contenitore è quello dell'host), accorciato: «i7-12700K»."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as f:
            for r in f:
                if r.startswith("model name"):
                    return breve_cpu(r.split(":", 1)[1])
    except OSError:
        pass
    try:
        import platform
        return breve_cpu(platform.processor())
    except Exception:  # noqa: BLE001
        return ""


def breve_cpu(n: str) -> str:
    n = re.sub(r"\((?:R|TM|tm)\)|CPU|Processor|\d+(?:th|nd|rd|st) Gen|@.*$", "", n or "")
    n = re.sub(r"\s+", " ", n).strip()
    m = re.search(r"(i[3579]-\w+|Xeon\s+\S+(?:\s+\d\w*)?(?:\s+v\d)?|Ryzen \d+ \w+|EPYC \w+|Core Ultra \d+ \w+)", n)
    return (m.group(1) if m else n).strip()


def _mio_contenitore() -> str:
    """L'id corto del contenitore in cui gira Alisa (Docker lo usa come nome della macchina)."""
    try:   # il nome della macchina può essere cambiato: l'id vero sta nei punti di montaggio (…/docker/containers/<id>/hostname)
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            m = re.search(r"/containers/([0-9a-f]{64})/", f.read())
        if m:
            return m.group(1)[:12]
    except OSError:
        pass
    import socket
    h = socket.gethostname()
    return h[:12] if re.fullmatch(r"[0-9a-f]{12,64}", h) else ""


def _leggi() -> dict:
    from alisai.tools import unraid
    raw = unraid.host(
        "grep -m1 'model name' /proc/cpuinfo; nproc; grep MemTotal /proc/meminfo; echo '#GPU'; "
        "nvidia-smi --query-gpu=uuid,name,memory.total,memory.used,temperature.gpu --format=csv,noheader,nounits 2>/dev/null; echo '#APP'; "
        "for x in $(nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory --format=csv,noheader,nounits 2>/dev/null | tr -d ' '); do "
        "p=$(echo $x | cut -d, -f2); echo \"$x,$(grep -o -m1 '[0-9a-f]\\{64\\}' /proc/$p/cgroup 2>/dev/null | head -1 | cut -c1-12)\"; done; echo '#CT'; "
        "docker ps -a --no-trunc --format '{{.ID}} {{.Names}} {{.State}} {{.Image}}' 2>/dev/null", timeout=15)
    testa, _, resto = raw.partition("#GPU")
    gpu_txt, _, resto = resto.partition("#APP")
    app_txt, _, ct_txt = resto.partition("#CT")
    t = testa.strip().splitlines()
    cpu = breve_cpu(t[0].split(":", 1)[1]) if t and ":" in t[0] else nome_cpu()
    thread = int(t[1]) if len(t) > 1 and t[1].strip().isdigit() else 0
    ram = round(int(re.sub(r"\D", "", t[2])) / 1024 / 1024) if len(t) > 2 else 0
    nomi_ct, contenitori = {}, []
    for r in ct_txt.strip().splitlines():
        p = r.split(" ", 3)
        if len(p) >= 2:
            nomi_ct[p[0][:12]] = p[1].strip()
            contenitori.append({"nome": p[1].strip(), "acceso": (p[2].strip() == "running") if len(p) > 2 else True, "immagine": p[3].strip() if len(p) > 3 else ""})
    usi: dict[str, list] = {}
    for r in app_txt.strip().splitlines():
        p = r.split(",")
        if len(p) >= 4:
            ct = p[3] or _mio_contenitore()   # visto da dentro, il proprio contenitore ha il gruppo vuoto («0::/»)
            usi.setdefault(p[0], []).append((nomi_ct.get(ct, "fuori dai contenitori"), int(p[2]) if p[2].isdigit() else 0))
    gpu = []
    for r in gpu_txt.strip().splitlines():
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 5:
            gpu.append({"nome": p[1].replace("NVIDIA ", "").replace("GeForce ", ""), "vram_gb": round(int(p[2]) / 1024),
                        "usata_gb": round(int(p[3]) / 1024, 1), "temp": p[4], "usi": usi.get(p[0], [])})
    return {"cpu": cpu, "thread": thread, "ram_gb": ram, "gpu": gpu, "contenitori": sorted(contenitori, key=lambda c: c["nome"].lower())}


def server() -> dict | None:
    """Dati dell'hardware del server (con cache). None se non si è sul server."""
    if sys.platform != "linux":
        return None
    if _cache["dati"] is not None and time.time() - _cache["ts"] < DURATA:
        return _cache["dati"]
    try:
        d = _leggi()
    except Exception:  # noqa: BLE001
        log.debug("hardware del server non letto", exc_info=True)
        return _cache["dati"]
    _cache.update(ts=time.time(), dati=d)
    return d


BREVI = {"ollama": "cervello", "ollama-cpu": "cervello di riserva", "whisper": "Whisper di Home Assistant", "alisai": "te", "immich_machine_learning": "foto"}


def testo(d: dict | None = None, breve: bool = False) -> str:
    """Una frase per il prompt: di cosa è fatto il server e chi usa ogni scheda (breve: per il prompt a voce)."""
    d = d if d is not None else server()
    if not d:
        return ""
    if breve:
        g = "; ".join(f"{x['nome']} {x['vram_gb']} GB" + (f" ({', '.join(sorted({BREVI.get(n, n) for n, _ in x['usi']}))})" if x["usi"] else "") for x in d["gpu"])
        nct = sum(1 for c in d.get("contenitori") or [] if c["acceso"])
        return f"HARDWARE: {d['cpu']}, {d['thread']} thread, {d['ram_gb']} GB RAM" + (f"; GPU: {g}" if g else "") + (f"; {nct} contenitori accesi sul server." if nct else ".")
    parti = []
    for g in d["gpu"]:
        chi = sorted({RUOLI.get(n, n) for n, _ in g["usi"]})
        parti.append(f"{g['nome']} da {g['vram_gb']} GB" + (f" (la usano: {', '.join(chi)})" if chi else " (libera adesso)"))
    s = f"IL TUO HARDWARE (letto adesso dal server): processore {d['cpu']} con {d['thread']} thread, {d['ram_gb']} GB di RAM"
    s += (f"; schede video: {'; '.join(parti)}." if parti else "; nessuna scheda video.")
    return s


# programmi diffusi, riconosciuti dal nome del contenitore o della sua immagine (niente di una casa precisa): gli altri compaiono col solo nome
NOTI = [("alisai", "te stessa e i tuoi servizi"), ("ollama", "il modello con cui ragioni"), ("whisper", "trascrizione della voce"), ("piper", "voce sintetica"),
        ("home-assistant", "la domotica di casa"), ("homeassistant", "la domotica di casa"), ("mosquitto", "messaggi tra i dispositivi di casa (MQTT)"),
        ("zigbee2mqtt", "dispositivi Zigbee"), ("esphome", "dispositivi ESP di casa"), ("frigate", "telecamere e riconoscimento"), ("go2rtc", "video delle telecamere"),
        ("immich", "le foto di casa"), ("jellyfin", "film e serie"), ("plex", "film e serie"), ("nextcloud", "file e calendario"), ("n8n", "automazioni e flussi"),
        ("hermes", "agente di supporto"), ("tailscale", "accesso da fuori casa"), ("wireguard", "accesso da fuori casa"), ("cloudflared", "accesso da fuori casa"),
        ("nginx", "pagine e accessi web"), ("traefik", "pagine e accessi web"), ("swag", "pagine e accessi web"), ("adguard", "filtro della rete"), ("pihole", "filtro della rete"),
        ("postgres", "database"), ("mariadb", "database"), ("mysql", "database"), ("redis", "memoria veloce di un altro servizio"), ("valkey", "memoria veloce di un altro servizio"),
        ("qbittorrent", "scaricamenti"), ("syncthing", "sincronizzazione dei file"), ("vaultwarden", "le password di casa"), ("uptime-kuma", "controllo dei servizi"),
        ("grafana", "grafici"), ("influxdb", "storico delle misure"), ("prometheus", "storico delle misure"), ("paperless", "documenti scansionati"), ("dashboard", "la pagina di casa"),
        ("homepage", "la pagina di casa"), ("scrypted", "telecamere di casa"), ("czkawka", "pulizia dei file doppi"), ("homey", "domotica"), ("searxng", "ricerca sul web"), ("comfyui", "generazione di immagini"), ("open-webui", "chat con i modelli")]


def cosa_fa(nome: str, immagine: str = "") -> str:
    """A cosa serve un contenitore, se è un programma diffuso ('' se non si sa: meglio il solo nome che un'invenzione)."""
    for dove in (nome.lower(), immagine.lower().rsplit("/", 1)[-1]):
        for chiave, cosa in NOTI:
            if chiave in dove.replace("_", "-"):
                return cosa
    return ""


def contenitori_testo(d: dict | None = None, massimo: int = 40) -> str:
    """Una frase per il prompt: quali contenitori sono accesi adesso sul server (con cosa fanno, se noto) e quali spenti."""
    d = d if d is not None else server()
    ct = (d or {}).get("contenitori") or []
    if not ct:
        return ""

    def voce(c):
        cosa = cosa_fa(c["nome"], c.get("immagine", ""))
        return c["nome"] + (f" ({cosa})" if cosa else "")

    accesi, spenti = [c for c in ct if c["acceso"]], [c for c in ct if not c["acceso"]]
    s = f"SUL TUO SERVER GIRANO ADESSO {len(accesi)} CONTENITORI (letti dalla macchina): " + ", ".join(voce(c) for c in accesi[:massimo]) + ("…" if len(accesi) > massimo else "") + "."
    if spenti:
        s += " Spenti: " + ", ".join(c["nome"] for c in spenti[:15]) + ("…" if len(spenti) > 15 else "") + "."
    return s
