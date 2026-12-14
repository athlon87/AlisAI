"""Auto-configurazione: dalla scheda video (o dalla sola RAM) deduce quali modelli e impostazioni conviene usare, e lo spiega a parole.

Usato dal wizard (dopo la scansione del sistema: consiglia e preseleziona) e da Impostazioni → Cervello e modelli («Auto-configura»).
Non scarica e non scrive niente da solo: restituisce un PIANO; chi lo accetta lo applica (wizard: salvataggio finale; Impostazioni: POST /api/autoconfig).

Regole di fondo (numeri dalla libreria ufficiale Ollama, quantizzazione Q4):
- il modello deve stare INTERO nella VRAM con ~2-4 GB liberi per il contesto: fuori dalla scheda la velocità crolla (10-20 volte più lento);
- su schede con meno di 3 GB, senza scheda dedicata o con grafica integrata si usa la RAM e il processore: modelli piccoli;
- i modelli provati a dicembre 2026 con gli strumenti di Alisa (gemma4:12b, qwen3.5:4b, lfm3:1.7b…) sono offerti come alternative in testa, ma NON preselezionati:
  le prove sono state fatte su una sola scheda da 16 GB.
"""
from __future__ import annotations

import re

# (chiave di ricerca nel nome, nome mostrato, VRAM GB, banda GB/s, famiglia)
# più voci con la stessa chiave = varianti di memoria diverse (si sceglie la più vicina alla VRAM letta)
SCHEDE: list[tuple[str, str, float, int, str]] = [
    # --- NVIDIA GeForce serie 50
    ("5090", "GeForce RTX 5090", 32, 1792, "NVIDIA GeForce"), ("5080", "GeForce RTX 5080", 16, 960, "NVIDIA GeForce"),
    ("5070 ti", "GeForce RTX 5070 Ti", 16, 896, "NVIDIA GeForce"), ("5070", "GeForce RTX 5070", 12, 672, "NVIDIA GeForce"),
    ("5060 ti", "GeForce RTX 5060 Ti 16 GB", 16, 448, "NVIDIA GeForce"), ("5060 ti", "GeForce RTX 5060 Ti 8 GB", 8, 448, "NVIDIA GeForce"),
    ("5060", "GeForce RTX 5060", 8, 448, "NVIDIA GeForce"), ("5050", "GeForce RTX 5050", 8, 320, "NVIDIA GeForce"),
    # --- serie 40
    ("4090", "GeForce RTX 4090", 24, 1008, "NVIDIA GeForce"), ("4080 super", "GeForce RTX 4080 Super", 16, 736, "NVIDIA GeForce"),
    ("4080", "GeForce RTX 4080", 16, 717, "NVIDIA GeForce"), ("4070 ti super", "GeForce RTX 4070 Ti Super", 16, 672, "NVIDIA GeForce"),
    ("4070 ti", "GeForce RTX 4070 Ti", 12, 504, "NVIDIA GeForce"), ("4070 super", "GeForce RTX 4070 Super", 12, 504, "NVIDIA GeForce"),
    ("4070", "GeForce RTX 4070", 12, 504, "NVIDIA GeForce"), ("4060 ti", "GeForce RTX 4060 Ti 16 GB", 16, 288, "NVIDIA GeForce"),
    ("4060 ti", "GeForce RTX 4060 Ti 8 GB", 8, 288, "NVIDIA GeForce"), ("4060", "GeForce RTX 4060", 8, 272, "NVIDIA GeForce"),
    # --- serie 30
    ("3090 ti", "GeForce RTX 3090 Ti", 24, 1008, "NVIDIA GeForce"), ("3090", "GeForce RTX 3090", 24, 936, "NVIDIA GeForce"),
    ("3080 ti", "GeForce RTX 3080 Ti", 12, 912, "NVIDIA GeForce"), ("3080", "GeForce RTX 3080 12 GB", 12, 912, "NVIDIA GeForce"),
    ("3080", "GeForce RTX 3080 10 GB", 10, 760, "NVIDIA GeForce"), ("3070 ti", "GeForce RTX 3070 Ti", 8, 608, "NVIDIA GeForce"),
    ("3070", "GeForce RTX 3070", 8, 448, "NVIDIA GeForce"), ("3060 ti", "GeForce RTX 3060 Ti", 8, 448, "NVIDIA GeForce"),
    ("3060", "GeForce RTX 3060 12 GB", 12, 360, "NVIDIA GeForce"), ("3060", "GeForce RTX 3060 8 GB", 8, 240, "NVIDIA GeForce"),
    ("3050", "GeForce RTX 3050", 8, 224, "NVIDIA GeForce"),
    # --- serie 20 e GTX
    ("2080 ti", "GeForce RTX 2080 Ti", 11, 616, "NVIDIA GeForce"), ("2080", "GeForce RTX 2080", 8, 448, "NVIDIA GeForce"),
    ("2070", "GeForce RTX 2070", 8, 448, "NVIDIA GeForce"), ("2060", "GeForce RTX 2060 12 GB", 12, 336, "NVIDIA GeForce"),
    ("2060", "GeForce RTX 2060 6 GB", 6, 336, "NVIDIA GeForce"), ("1660", "GeForce GTX 1660", 6, 192, "NVIDIA GeForce"),
    ("1650", "GeForce GTX 1650", 4, 128, "NVIDIA GeForce"), ("1080 ti", "GeForce GTX 1080 Ti", 11, 484, "NVIDIA GeForce"),
    ("1080", "GeForce GTX 1080", 8, 320, "NVIDIA GeForce"), ("1070", "GeForce GTX 1070", 8, 256, "NVIDIA GeForce"),
    ("1060", "GeForce GTX 1060 6 GB", 6, 192, "NVIDIA GeForce"), ("1050 ti", "GeForce GTX 1050 Ti", 4, 112, "NVIDIA GeForce"),
    ("1050", "GeForce GTX 1050", 2, 112, "NVIDIA GeForce"),
    # --- NVIDIA per server e workstation (anche usate: V100, P40…)
    ("v100", "Tesla V100 16 GB", 16, 900, "NVIDIA server"), ("v100", "Tesla V100 32 GB", 32, 900, "NVIDIA server"),
    ("p100", "Tesla P100 16 GB", 16, 732, "NVIDIA server"), ("p40", "Tesla P40 24 GB", 24, 346, "NVIDIA server"),
    ("t4", "Tesla T4 16 GB", 16, 320, "NVIDIA server"), ("a100", "A100 40 GB", 40, 1555, "NVIDIA server"),
    ("a100", "A100 80 GB", 80, 2039, "NVIDIA server"), ("l4", "L4 24 GB", 24, 300, "NVIDIA server"), ("a10", "A10 24 GB", 24, 600, "NVIDIA server"),
    ("rtx a4000", "RTX A4000 16 GB", 16, 448, "NVIDIA server"), ("rtx a5000", "RTX A5000 24 GB", 24, 768, "NVIDIA server"),
    ("rtx a6000", "RTX A6000 48 GB", 48, 768, "NVIDIA server"), ("l40", "L40S 48 GB", 48, 864, "NVIDIA server"),
    # --- AMD Radeon (servono ROCm o Vulkan: Ollama non le supporta tutte)
    ("7900 xtx", "Radeon RX 7900 XTX", 24, 960, "AMD Radeon"), ("7900 xt", "Radeon RX 7900 XT", 20, 800, "AMD Radeon"),
    ("9070 xt", "Radeon RX 9070 XT", 16, 640, "AMD Radeon"), ("9070", "Radeon RX 9070", 16, 640, "AMD Radeon"),
    ("7800 xt", "Radeon RX 7800 XT", 16, 624, "AMD Radeon"), ("7700 xt", "Radeon RX 7700 XT", 12, 432, "AMD Radeon"),
    ("7600", "Radeon RX 7600", 8, 288, "AMD Radeon"), ("6900", "Radeon RX 6900 XT", 16, 512, "AMD Radeon"),
    ("6800", "Radeon RX 6800 XT", 16, 512, "AMD Radeon"), ("6700 xt", "Radeon RX 6700 XT", 12, 384, "AMD Radeon"),
    # --- Intel Arc
    ("a770", "Arc A770 16 GB", 16, 560, "Intel Arc"), ("a750", "Arc A750", 8, 512, "Intel Arc"),
    ("b580", "Arc B580", 12, 456, "Intel Arc"), ("b570", "Arc B570", 10, 380, "Intel Arc"),
]
# nessuna scheda dedicata: si usa la RAM del computer (grafica integrata, Apple Silicon, solo processore)
SENZA_SCHEDA = [("integrata", "Grafica integrata / nessuna scheda dedicata", "Solo processore e RAM"),
                ("apple", "Apple Silicon (M1–M4): memoria unificata", "Solo processore e RAM")]


def trova(nome: str, vram_gb: float = 0) -> tuple | None:
    """La voce del catalogo per un nome di scheda letto dal sistema (con la VRAM, se nota, per scegliere la variante giusta)."""
    n = re.sub(r"(?i)nvidia|geforce|amd|radeon|intel|graphics|\(tm\)|\(r\)", " ", nome or "").lower()
    n = re.sub(r"\s+", " ", n)
    n = re.sub(r"(\d)(ti|super|xtx|xt)\b", r"\1 \2", n)   # «4070ti» = «4070 ti»
    if not vram_gb:
        m = re.search(r"(\d{1,2})\s*gb", n)
        vram_gb = float(m.group(1)) if m else 0
    candidati = [s for s in SCHEDE if re.search(rf"(?<![0-9a-z]){re.escape(s[0])}(?![0-9a-z])", n)]
    if not candidati:
        return None
    lunga = max(len(s[0]) for s in candidati)   # «5070 ti» prima di «5070»
    candidati = [s for s in candidati if len(s[0]) == lunga]
    return min(candidati, key=lambda s: abs(s[2] - vram_gb)) if vram_gb else candidati[0]


def catalogo() -> list[dict]:
    """Per la tendina «La tua scheda»: [{id, nome, vram_gb, banda, famiglia}]."""
    out = [{"id": f"{i}", "nome": s[1], "vram_gb": s[2], "banda": s[3], "famiglia": s[4]} for i, s in enumerate(SCHEDE)]
    out += [{"id": f"x{i}", "nome": s[1], "vram_gb": 0, "banda": 0, "famiglia": s[2]} for i, s in enumerate(SENZA_SCHEDA)]
    return out


# ---------------------------------------------------------------- piano
# classi per memoria utile (GB): modello principale (tag Ollama, peso GB), contesto, ragionamento, Whisper, visione
CLASSI = [
    # (memoria minima, etichetta, modello, gb, contesto, ragiona, whisper, visione, nota)
    (0, "Essenziale (poca memoria)", "qwen3:1.7b", 1.4, 4096, False, "base", False,
     "Computer molto limitato: Alisa risponde ma sbaglia spesso con gli strumenti. Conviene affiancare un servizio esterno gratuito."),
    (3.5, "Leggera", "qwen3:4b-instruct", 2.6, 8192, False, "base", False, "Veloce anche senza scheda potente; ragiona poco a fondo."),
    (7, "Equilibrata", "qwen3:8b", 5.2, 8192, True, "small", True, "Il compromesso migliore: capisce bene, usa gli strumenti, risponde in pochi secondi."),
    (11.5, "Potente", "qwen3:14b", 9.3, 16384, True, "small", True, "Ragiona a fondo e usa bene gli strumenti; sta tutto nella scheda."),
    (23, "Molto potente", "qwen3:30b", 19.0, 16384, True, "medium", True,
     "Modello da 30 miliardi di parametri (ne attiva solo 3 alla volta: veloce quanto uno piccolo ma più capace)."),
    (31, "Eccellente", "qwen3:32b", 20.0, 32768, True, "medium", True, "Il più capace tra quelli consigliati; con tanta memoria libera per lunghe conversazioni e codice."),
]
ALTERNATIVE = {  # per classe (etichetta) → modelli da offrire come alternative nel wizard
    # in testa quelli provati con gli strumenti di Alisa (dicembre 2026): vedi le note in modelli.CATALOGO
    "Essenziale (poca memoria)": ["lfm3:1.7b"],
    "Leggera": ["lfm3:1.7b", "qwen3.5:4b"],
    "Equilibrata": ["qwen3.5:4b", "lfm3:1.7b", "qwen3:4b-instruct", "llama3.1:8b", "deepseek-r1:8b", "qwen2.5-coder:7b"],
    "Potente": ["gemma4:12b", "gemma4:12b-it-qat", "granite4.2:8b", "qwen3:8b", "phi4", "deepseek-r1:14b", "qwen2.5-coder:14b", "mistral-nemo"],
    "Molto potente": ["gemma4:12b", "gpt-oss:20b", "qwen3:14b", "gemma4:26b", "mistral-small3.2"],
    "Eccellente": ["qwen3:30b", "gpt-oss:20b", "qwen3.5:27b", "gemma4:31b"],
}


def consiglia(vram_gb: float = 0, ram_gb: float = 8, scheda: str = "", banda: float = 0, famiglia: str = "", cpu_thread: int = 4, altre: list | None = None) -> dict:
    """Il piano consigliato. vram_gb = 0 vuol dire «nessuna scheda dedicata»: conta la RAM (circa la metà è utilizzabile dal modello)."""
    perche: list[str] = []
    dedicata = vram_gb >= 3
    if dedicata:
        mem = vram_gb
        perche.append(f"Scheda {scheda or 'video'} con {vram_gb:g} GB di memoria: il modello deve starci tutto dentro per essere veloce.")
        if famiglia == "AMD Radeon":
            perche.append("Le schede AMD funzionano con Ollama solo se supportate (ROCm/Vulkan): se la velocità è bassa, Alisa usa il processore.")
        if famiglia == "Intel Arc":
            perche.append("Le schede Intel Arc usano il supporto Intel di Ollama o OpenVINO: le prestazioni dipendono dai driver aggiornati.")
    else:
        mem = max(0.0, ram_gb * 0.45)   # senza scheda: il modello vive in RAM e il sistema ne vuole almeno metà
        perche.append(f"Nessuna scheda video dedicata (o troppo piccola): uso il processore e la RAM ({ram_gb:g} GB, circa {mem:.0f} GB utilizzabili). Più lento ma funziona.")
    cl = [c for c in CLASSI if mem >= c[0]][-1]
    if not dedicata and cl[2] in ("qwen3:8b", "qwen3:14b", "qwen3:30b", "qwen3:32b"):
        cl = CLASSI[1]   # sul solo processore un modello da 4B resta usabile; più grandi sono troppo lenti
        perche.append("Sul solo processore scelgo un modello piccolo: uno più grande risponderebbe in decine di secondi.")
    _, etichetta, modello, gb, ctx, ragiona, whisper, visione, nota = cl
    libera = mem - gb   # memoria che resta dopo il modello: ci vive il contesto (la «memoria della conversazione»)
    ctx = min(ctx, 4096 if libera < 1.5 else 8192 if libera < 3.5 else 16384 if libera < 7 else 32768)
    perche.append(f"Classe «{etichetta}»: {nota}")
    perche.append(f"Contesto {ctx} token (quanto testo tiene a mente): è il massimo che ci sta nella memoria che avanza dopo il modello, senza rallentare.")
    if ragiona:
        perche.append("Ragionamento attivo: usa meglio gli strumenti, costa qualche secondo in più.")
    leggera = not dedicata   # senza scheda dedicata gli effetti grafici pesano sul processore
    if leggera:
        perche.append("Interfaccia in modalità leggera: meno effetti e animazioni, più scatto sul tuo computer.")
    whisper_dev = "cuda" if dedicata and famiglia.startswith("NVIDIA") else "cpu"
    if whisper_dev == "cpu" and whisper == "medium":
        whisper = "small"
    perche.append(f"Riconoscimento vocale «{whisper}» su {'scheda video' if whisper_dev == 'cuda' else 'processore'}.")
    if visione:
        perche.append("Visione (analisi di foto e documenti) consigliata: gemma3:4b sta insieme al modello principale.")
    altro_hw = [f"{a['nome']} ({a['vram_gb']:g} GB)" for a in (altre or []) if a.get("vram_gb", 0) >= 2]
    if dedicata and cpu_thread >= 8:
        altro_hw.append(f"il processore ({cpu_thread} thread)")
    if altro_hw:
        perche.append("Hai anche altro hardware utilizzabile: " + ", ".join(altro_hw) + ". Il mio consiglio: per le risposte di tutti i giorni usa SOLO la scheda principale"
                      + (f" ({scheda})" if scheda else "") + ": è la più veloce e dà le risposte migliori, perché schede più piccole o il processore, usati insieme, rispondono più piano e con modelli meno capaci.")
        perche.append("Per le domande difficili o i calcoli lunghi c'è «✦ ULTRA ISTINTO» (tasto in alto): fa lavorare tutto l'hardware disponibile in parallelo e unisce le risposte. "
                      "Hai più potenza ma meno reattività (aspetta anche la più lenta) e consumi di più: conviene accenderlo solo quando serve.")
    return {"scheda": scheda, "vram_gb": vram_gb, "ram_gb": ram_gb, "classe": etichetta, "altro_hw": altro_hw, "solo_principale": True, "modello": modello, "modello_gb": gb, "contesto": ctx,
            "ragionamento": ragiona, "whisper": whisper, "whisper_device": whisper_dev, "visione": visione, "leggera": leggera,
            "tier": "grande" if dedicata and vram_gb >= 8 else "piccolo", "keep_alive": "30m" if dedicata and vram_gb >= 8 else "5m",
            "alternative": ALTERNATIVE.get(etichetta, []), "perche": perche}


def da_sistema(info: dict) -> dict:
    """Piano dai dati del wizard (`/api/wizard/info`: gpu NVIDIA con vram_mb, gpu_altre, ram_gb, cpu_thread)."""
    g = max(info.get("gpu") or [None], key=lambda x: x["vram_mb"] if x else 0)   # con più schede conta la più capiente (la piccola resta di supporto)
    ram = float(info.get("ram_gb") or 8)
    if g and g.get("apple"):
        p = consiglia(round(g["vram_mb"] / 1024), ram, g["nome"], 0, "Apple Silicon", info.get("cpu_thread") or 4)
        p["perche"].insert(1, "Mac con memoria unificata: GPU e processore condividono la RAM, quindi più RAM = modelli più grandi.")
        return p
    if g:
        vram = g["vram_mb"] / 1024
        voce = trova(g["nome"], round(vram))
        altre = [{"nome": (trova(x["nome"], round(x["vram_mb"] / 1024)) or (0, x["nome"]))[1], "vram_gb": round(x["vram_mb"] / 1024)} for x in info.get("gpu", []) if x is not g]
        return consiglia(round(vram), ram, voce[1] if voce else g["nome"], voce[3] if voce else 0, voce[4] if voce else "NVIDIA GeForce", info.get("cpu_thread") or 4, altre)
    for nome in info.get("gpu_altre") or []:   # NVIDIA non lette dal driver, AMD, Intel: la VRAM la dà il catalogo (Windows ne riporta una sbagliata)
        voce = trova(nome)
        if voce:
            return consiglia(voce[2], ram, voce[1], voce[3], voce[4], info.get("cpu_thread") or 4)
    return consiglia(0, ram, "", 0, "", info.get("cpu_thread") or 4)


TAGLIE = [  # scelta semplice al posto del catalogo delle schede: (id, testo, memoria della scheda in GB; 0 = nessuna scheda dedicata)
    ("t0", "Nessuna scheda video dedicata (solo processore)", 0),
    ("t4", "Piccola: fino a 4 GB di memoria video", 4),
    ("t8", "Media: 8 GB", 8),
    ("t12", "Grande: 12 o 16 GB", 16),
    ("t24", "Molto grande: 24 GB", 24),
    ("t48", "Enorme: 32 GB o più", 48),
]


def taglie() -> list[dict]:
    return [{"id": i, "nome": n, "vram_gb": v} for i, n, v in TAGLIE]


def da_scheda_scelta(id_scheda: str, ram_gb: float = 16) -> dict:
    """Piano da una taglia scelta a mano (o da una scheda del vecchio catalogo): serve dove la scheda non è leggibile da qui."""
    t = next((x for x in TAGLIE if x[0] == id_scheda), None)
    if t:
        return consiglia(t[2], ram_gb, f"scheda da {t[2]} GB" if t[2] else "")
    c = next((x for x in catalogo() if x["id"] == id_scheda), None)
    if c is None:
        raise ValueError("scheda sconosciuta")
    return consiglia(c["vram_gb"], ram_gb, c["nome"], c["banda"], c["famiglia"])


def valori_impostazioni(piano: dict, id_scheda: str = "") -> dict:
    """Le voci di Impostazioni (chiave → valore) che applicano il piano sul server di casa."""
    v = {"cervello.ollama_server_modello": piano["modello"], "cervello.ollama_server_contesto": piano["contesto"],
         "cervello.ollama_server_ragionamento": piano["ragionamento"], "cervello.tier_locale": piano["tier"],
         "cervello.tieni_in_memoria_server": "auto", "voce.whisper_modello": piano["whisper"], "governor.solo_principale": bool(piano.get("solo_principale", True))}
    if piano["scheda"]:
        v["cervello.etichetta_locale"] = f"server ({piano['scheda']})"
    if piano["vram_gb"]:
        v["modelli.vram_server_gb"] = piano["vram_gb"]
    return v


# ---------------------------------------------------------------- rilevazione (Windows, Mac, Linux, server in Docker/Unraid)
def _esegui(cmd: str | list, timeout: int = 8, host: bool = False) -> str:
    """Esegue un comando e ne dà l'output ('' se fallisce). host=True: in un container privilegiato lo esegue sull'host (nsenter), dove stanno driver e lspci."""
    import os
    import subprocess
    try:
        if isinstance(cmd, str) and host and os.path.exists("/.dockerenv"):
            cmd = ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--", "sh", "-c", cmd]
        elif isinstance(cmd, str):
            cmd = ["sh", "-c", cmd] if os.name != "nt" else ["powershell", "-NoProfile", "-Command", cmd]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)
        return r.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def _ram_thread() -> tuple[int, int]:
    import os
    try:
        import psutil
        return round(psutil.virtual_memory().total / 2**30), psutil.cpu_count() or 1
    except ImportError:
        try:
            from pathlib import Path
            kb = int(next(r.split()[1] for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemTotal")))
            return round(kb / 2**20), os.cpu_count() or 1
        except Exception:  # noqa: BLE001
            return 0, os.cpu_count() or 1


def rileva_hw() -> dict:
    """Scansione del computer su cui gira AlisAI (PC Windows, Mac, Linux o server in Docker/Unraid):
    {gpu: [{nome, vram_mb, apple?}] (con VRAM letta dal driver), gpu_altre: [nomi senza VRAM nota], ram_gb, cpu_thread, piattaforma}."""
    import os
    import platform
    sistema, docker = platform.system(), os.path.exists("/.dockerenv")
    gpus: list[dict] = []
    altre: list[str] = []
    ram, thread = _ram_thread()
    smi = "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits"
    out = _esegui(smi.split(), 8) if sistema != "Darwin" else ""
    if not out and sistema == "Linux":
        out = _esegui(smi, 8, host=True)   # container: il driver NVIDIA sta sull'host
    for riga in out.splitlines():
        try:
            n, m = [x.strip() for x in riga.rsplit(",", 1)]
            gpus.append({"nome": n.replace("NVIDIA GeForce ", ""), "vram_mb": int(float(m))})
        except ValueError:
            continue
    if sistema == "Windows":
        altre = [x.strip() for x in _esegui("(Get-CimInstance Win32_VideoController).Name").splitlines() if x.strip()]
    elif sistema == "Darwin":
        chip = _esegui(["sysctl", "-n", "machdep.cpu.brand_string"], 5)
        if "Apple" in chip:   # M1–M4: la GPU usa la memoria unificata, circa i tre quarti sono utilizzabili
            gpus.append({"nome": f"{chip} (memoria unificata)", "vram_mb": int(ram * 1024 * 0.75), "apple": True})
        elif chip:
            altre.append(chip)
        altre += [x.split(":", 1)[1].strip() for x in _esegui("system_profiler SPDisplaysDataType | grep 'Chipset Model'").splitlines() if ":" in x]
    else:
        for riga in _esegui("lspci 2>/dev/null | grep -iE 'vga|3d controller|display controller'", 8, host=True).splitlines():
            if ": " in riga:
                altre.append(riga.split(": ", 1)[1].strip())
    return {"gpu": gpus, "gpu_altre": altre, "ram_gb": ram, "cpu_thread": thread,
            "piattaforma": {"Windows": "PC Windows", "Darwin": "Mac"}.get(sistema, "Server Linux (container)" if docker else "Linux")}
