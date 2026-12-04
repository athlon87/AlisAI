"""Componenti facoltativi di AlisAI (versione per un solo PC): cosa si può scaricare, a che prezzo, e l'installazione.

L'utente sceglie nella procedura guidata (e poi da Impostazioni) cosa mettere e cosa no. Ogni componente dice cosa si ottiene
(`se_si`) e cosa resta se non lo si prende (`se_no`). I pacchetti Python vanno nell'ambiente di AlisAI con pip; i file grandi
(voci, modelli) si scaricano da indirizzi ufficiali e si controllano con SHA-256 prima di usarli.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import logging
import subprocess
import sys
import threading
from pathlib import Path

from alisai.config import DATA, ROOT

log = logging.getLogger(__name__)

_KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/main/it/it_IT/"

CATALOGO: list[dict] = [
    {"id": "voce_kokoro", "gruppo": "Voce", "nome": "Voci naturali Kokoro (Sara e Nicola)", "mb": 340, "consigliato": True,
     "txt": "Le voci più naturali e calde, anche senza internet.",
     "se_si": "Voci Sara e Nicola, naturali e che funzionano offline.",
     "se_no": "Restano le voci Edge (naturali ma con internet), la voce di Windows e, se le prendi, quelle di Piper.",
     "pip": ["kokoro-onnx"], "moduli": ["kokoro_onnx"],
     "file": [{"url": _KOKORO + "kokoro-v1.0.onnx", "dest": "dati/kokoro/kokoro-v1.0.onnx", "size": 325532387,
               "sha256": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"},
              {"url": _KOKORO + "voices-v1.0.bin", "dest": "dati/kokoro/voices-v1.0.bin", "size": 28214398,
               "sha256": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}]},
    {"id": "voce_piper", "gruppo": "Voce", "nome": "Voci leggere Piper (Paola e Riccardo)", "mb": 95, "consigliato": False,
     "txt": "Voci più semplici ma leggerissime e velocissime, anche su computer lenti.",
     "se_si": "Voci Paola e Riccardo offline, e una voce di riserva se Kokoro non parte.",
     "se_no": "Nessuna voce Piper: si usano Kokoro, Edge o la voce di Windows.",
     "pip": ["piper-tts"], "moduli": ["piper"],
     "file": [{"url": _PIPER + "paola/medium/it_IT-paola-medium.onnx", "dest": "voci/it_IT-paola-medium.onnx", "size": 63511038,
               "sha256": "6fc918b5a0ea6137382833dddfa567bffbe6a5060c02043c87192ee59c04210c"},
              {"url": _PIPER + "paola/medium/it_IT-paola-medium.onnx.json", "dest": "voci/it_IT-paola-medium.onnx.json", "size": 7099,
               "sha256": "aea19c0a7fce29fbc359b93f10e7902854401e4c95ae2ea328ae516b15d296cf"},
              {"url": _PIPER + "riccardo/x_low/it_IT-riccardo-x_low.onnx", "dest": "voci/it_IT-riccardo-x_low.onnx", "size": 28130791,
               "sha256": "1368de15f123275a7ef951c9e5e30be0f58a032daa14a0da44037443c1d1d21b"},
              {"url": _PIPER + "riccardo/x_low/it_IT-riccardo-x_low.onnx.json", "dest": "voci/it_IT-riccardo-x_low.onnx.json", "size": 4161,
               "sha256": "146ab9c634afe524e9fb7530f2510df7a42fb1db56b52658ca1fb3d98001a62a"}]},
    {"id": "visione", "gruppo": "Capacità", "nome": "Guardare le foto (modello gemma3:4b)", "mb": 3300, "consigliato": False,
     "txt": "Alisa descrive le foto e legge il testo nelle immagini che le mandi.",
     "se_si": "Può guardare e descrivere le immagini. Resta tutto sul tuo PC.",
     "se_no": "Se le mandi una foto ti dice che non può guardarla.",
     "modello_ollama": "gemma3:4b"},
    {"id": "archivio", "gruppo": "Capacità", "nome": "Ricerca intelligente nei tuoi documenti", "mb": 300, "consigliato": False,
     "txt": "Trova i documenti per significato, non solo per parole esatte (il modello si scarica al primo uso).",
     "se_si": "Chiedi «il contratto dell'affitto» e lo trova anche se il nome del file è diverso.",
     "se_no": "La ricerca nei documenti cerca solo per nome e parole esatte.",
     "pip": ["fastembed"], "moduli": ["fastembed"]},
    {"id": "intel_npu", "gruppo": "Accelerazione", "nome": "Accelerazione Intel (NPU e grafica Intel) per l'ascolto", "mb": 380, "consigliato": False,
     "txt": "Per i portatili con processore Intel Core Ultra (NPU «AI Boost») o grafica Intel: l'ascolto della voce va sulla NPU, consuma meno e lascia libero il processore.",
     "se_si": "Il riconoscimento vocale gira sulla NPU/grafica Intel (modello Whisper ufficiale di Intel, OpenVINO). Se non parte, torna da solo al processore.",
     "se_no": "L'ascolto della voce gira sul processore: funziona uguale, un po' più lento e con più consumo.",
     "pip": ["openvino-genai==2026.4.1.0"], "moduli": ["openvino_genai"], "file": "__intel__"},
    {"id": "terminale_pc", "gruppo": "Strumenti", "nome": "Terminale del PC (PowerShell e SSH nell'app)", "mb": 3, "consigliato": False, "solo_windows": True,
     "txt": "Una vera finestra di terminale dentro AlisAI (Toolkit IT): PowerShell del tuo PC e collegamenti SSH ad altre macchine.",
     "se_si": "Terminale completo (anche per ssh, ping, comandi di rete) nel pannello Toolkit IT. Si apre solo da questo PC, mai da fuori.",
     "se_no": "Gli strumenti di rete del Toolkit IT funzionano uguale; manca solo il terminale. Puoi sempre usare quello di Windows.",
     "pip": ["pywinpty==3.1.2"], "moduli": ["winpty"]},
    {"id": "discord", "gruppo": "Collegamenti", "nome": "Discord (testo e voce)", "mb": 20, "consigliato": False,
     "txt": "Parla con Alisa da Discord, anche in un canale vocale. Serve un tuo bot Discord.",
     "se_si": "Il collegamento Discord si può attivare da Impostazioni → Discord.",
     "se_no": "Nessun collegamento Discord; il resto funziona uguale.",
     "pip": ["discord.py", "PyNaCl", "davey"], "moduli": ["discord"]},
]

# riconoscimento vocale (Whisper): la scelta cambia solo cosa si scarica la prima volta
WHISPER = [
    {"id": "base", "nome": "Base", "mb": 145, "txt": "Veloce e leggero, ma capisce meno bene l'italiano parlato in fretta o con rumore."},
    {"id": "small", "nome": "Equilibrato", "mb": 480, "txt": "Il compromesso migliore: capisce bene l'italiano anche con un po' di rumore."},
    {"id": "medium", "nome": "Preciso", "mb": 1500, "txt": "Il più bravo, ma lento su un computer senza scheda video e pesante da scaricare."},
]

def _file_intel() -> list[dict]:
    """File del modello Whisper di Intel (repository ufficiale OpenVINO, revisione fissata, SHA-256 verificati)."""
    from alisai import intel
    m = intel.modello()
    return [{"url": f"https://huggingface.co/{m['repo']}/resolve/{m['rev']}/{f['nome']}", "dest": f"dati/ov/whisper-small-int8-ov/{f['nome']}",
             "size": f["size"], "sha256": f["sha256"]} for f in m["file"]]


for _c_ in CATALOGO:
    if _c_.get("file") == "__intel__":
        _c_["file"] = _file_intel()

STATO: dict[str, dict] = {}   # id -> {"fase": "", "pct": 0, "errore": ""}
_lock = threading.Lock()


def _c(cid: str) -> dict | None:
    return next((c for c in CATALOGO if c["id"] == cid), None)


def _percorso(dest: str) -> Path:
    return ROOT / dest


def installato(c: dict) -> bool:
    if c.get("modello_ollama"):
        try:
            from alisai import ollama_locale as ol
            return ol.presente(c["modello_ollama"])
        except Exception:  # noqa: BLE001
            return False
    importlib.invalidate_caches()
    if any(importlib.util.find_spec(m) is None for m in c.get("moduli", [])):
        return False
    return all(_percorso(f["dest"]).exists() for f in c.get("file", []))


def elenco() -> list[dict]:
    out = []
    for c in CATALOGO:
        if c.get("solo_windows") and sys.platform != "win32":
            continue
        s = STATO.get(c["id"], {})
        sim = {k: v for k, v in c.items() if k not in ("pip", "moduli", "file")}
        if c["id"] == "intel_npu":   # avvertenze e consiglio dipendono dal computer
            from alisai import intel
            sim["avviso"] = intel.avviso()
            sim["consigliato"] = bool(intel.rileva()["npu"])
        out.append({**sim, "installato": installato(c), "fase": s.get("fase", ""), "pct": s.get("pct", 0), "errore": s.get("errore", "")})
    return out


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _scarica_file(cid: str, f: dict, base_pct: float, quota: float):
    import requests
    dest = _percorso(f["dest"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == f["size"] and _sha256(dest) == f["sha256"]:
        return
    parte = dest.with_suffix(dest.suffix + ".part")
    with requests.get(f["url"], stream=True, timeout=(15, 60), headers={"User-Agent": "AlisAI"}) as r:
        r.raise_for_status()
        tot = int(r.headers.get("Content-Length") or f["size"])
        fatti = 0
        with parte.open("wb") as out:
            for blocco in r.iter_content(1 << 20):
                out.write(blocco)
                fatti += len(blocco)
                STATO[cid]["pct"] = int(base_pct + quota * fatti / max(tot, 1))
    if parte.stat().st_size != f["size"] or _sha256(parte) != f["sha256"]:
        parte.unlink(missing_ok=True)
        raise RuntimeError(f"il file {dest.name} scaricato non è quello atteso (controllo SHA-256 fallito)")
    parte.replace(dest)


def _lavoro(c: dict):
    cid = c["id"]
    try:
        pacchetti = c.get("pip", [])
        file = c.get("file", [])
        quota_pip = 25 if file else 100
        if pacchetti and any(importlib.util.find_spec(m) is None for m in c.get("moduli", [])):
            STATO[cid].update(fase="installo i pacchetti Python", pct=3)
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary", *pacchetti],
                               capture_output=True, text=True, timeout=1800, creationflags=0x08000000 if sys.platform == "win32" else 0)
            if r.returncode != 0:
                log.warning("pip %s: %s", pacchetti, (r.stdout + r.stderr)[-600:])
                raise RuntimeError("l'installazione dei pacchetti non è riuscita (controlla la connessione a internet)")
            importlib.invalidate_caches()
        STATO[cid].update(pct=quota_pip)
        for i, f in enumerate(file):
            STATO[cid].update(fase=f"scarico {Path(f['dest']).name}")
            _scarica_file(cid, f, quota_pip + (100 - quota_pip) * i / len(file), (100 - quota_pip) / len(file))
        STATO[cid].update(fase="pronto", pct=100, errore="")
        log.info("componente installato: %s", c["nome"])
    except Exception as e:  # noqa: BLE001
        log.warning("componente %s non installato: %s", cid, e)
        STATO[cid].update(fase="errore", errore=str(e)[:200])


def installa(cid: str) -> dict:
    """Avvia l'installazione in un thread. I modelli Ollama li scarica la procedura guidata alla fine."""
    c = _c(cid)
    if not c:
        return {"ok": False, "errore": "componente sconosciuto"}
    if c.get("modello_ollama"):
        return {"ok": True, "nota": "Il modello si scarica alla fine della procedura guidata."}
    with _lock:
        if STATO.get(cid, {}).get("fase") not in (None, "", "pronto", "errore"):
            return {"ok": True, "nota": "già in corso"}
        STATO[cid] = {"fase": "avvio", "pct": 0, "errore": ""}
    threading.Thread(target=_lavoro, args=(c,), daemon=True).start()
    return {"ok": True}


def _lavoro_rimuovi(c: dict):
    cid = c["id"]
    try:
        STATO[cid].update(fase="rimuovo i file", pct=20)
        for f in c.get("file", []):
            p = _percorso(f["dest"])
            if p.is_file() and ROOT in p.resolve().parents:   # solo dentro la cartella di AlisAI
                p.unlink()
        if c.get("pip") and sys.platform != "linux":   # sul server i pacchetti fanno parte del contenitore: si tolgono solo i file scaricati
            STATO[cid].update(fase="rimuovo i pacchetti Python", pct=60)
            r = subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", *[p.split("[")[0] for p in c["pip"]]],
                               capture_output=True, text=True, timeout=600, creationflags=0x08000000 if sys.platform == "win32" else 0)
            if r.returncode != 0:
                log.warning("pip uninstall %s: %s", c["pip"], (r.stdout + r.stderr)[-400:])
                raise RuntimeError("alcuni pacchetti sono in uso: riavvia AlisAI e riprova")
        importlib.invalidate_caches()
        STATO[cid].update(fase="", pct=0, errore="")
        log.info("componente rimosso: %s", c["nome"])
    except PermissionError:
        STATO[cid].update(fase="errore", errore="un file è in uso: riavvia AlisAI e riprova")
    except Exception as e:  # noqa: BLE001
        log.warning("componente %s non rimosso: %s", cid, e)
        STATO[cid].update(fase="errore", errore=str(e)[:200])


def rimuovi(cid: str) -> dict:
    c = _c(cid)
    if not c:
        return {"ok": False, "errore": "componente sconosciuto"}
    if c.get("modello_ollama"):
        return {"ok": False, "errore": "Il modello si toglie da Impostazioni → Modelli."}
    if sys.platform == "linux" and not c.get("file"):   # sul server i pacchetti stanno nel contenitore: si tolgono ricostruendolo, non da qui (romperebbe Discord, le voci…)
        return {"ok": False, "errore": "Sul server i componenti non si rimuovono da qui: sono parte del contenitore. Si possono aggiungere, non togliere."}
    with _lock:
        if STATO.get(cid, {}).get("fase") not in (None, "", "pronto", "errore"):
            return {"ok": False, "errore": "c'è già un'operazione in corso"}
        STATO[cid] = {"fase": "avvio", "pct": 0, "errore": ""}
    threading.Thread(target=_lavoro_rimuovi, args=(c,), daemon=True).start()
    return {"ok": True}


def riepilogo() -> list[tuple[str, str, str]]:
    """Per la finestra nera: (nome, stato, spiegazione). Stato: 'si', 'no'."""
    out = []
    for c in CATALOGO:
        ok = installato(c)
        out.append((c["nome"], "si" if ok else "no", c["se_si"] if ok else c["se_no"]))
    return out
