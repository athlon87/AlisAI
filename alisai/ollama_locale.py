"""Ollama sul PC (versione standalone): trovarlo, avviarlo, scaricare il modello e dire a che punto siamo."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import requests

log = logging.getLogger("ollama_locale")
URL = "http://127.0.0.1:11434"

# stato condiviso (letto dal wizard e dal cervello per spiegare cosa sta succedendo)
STATO: dict = {"fase": "", "pct": 0, "errore": "", "modello": ""}
_lock = threading.Lock()
_proc: subprocess.Popen | None = None


ROOT = Path(__file__).resolve().parent.parent
PORTATILE = ROOT / "ollama" / "ollama.exe"          # Ollama portatile, dentro la cartella di AlisAI
MODELLI_DIR = ROOT / "dati" / "modelli_ollama"       # i modelli scaricati restano dentro la cartella


def exe() -> str:
    if PORTATILE.exists():   # prima quello portatile (tutto nella cartella), poi un Ollama già presente sul PC
        return str(PORTATILE)
    p = shutil.which("ollama")
    if p:
        return p
    for c in (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
              Path("C:/Program Files/Ollama/ollama.exe"),
              Path("/usr/local/bin/ollama"), Path("/opt/homebrew/bin/ollama"),
              Path("/Applications/Ollama.app/Contents/Resources/ollama")):
        if c.exists():
            return str(c)
    return ""


_JOB: list = []


def _lega_al_processo(p: "subprocess.Popen"):
    """Windows: mette il processo in un «job» che lo chiude quando AlisAI sparisce (anche se chiudi la finestra con la X)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]

        class Base(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                        ("e", wintypes.DWORD), ("f", ctypes.c_size_t), ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

        class Io(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in "abcdef"]

        class Ext(ctypes.Structure):
            _fields_ = [("Base", Base), ("Io", Io), ("m1", ctypes.c_size_t), ("m2", ctypes.c_size_t), ("m3", ctypes.c_size_t), ("m4", ctypes.c_size_t)]
        job = k.CreateJobObjectW(None, None)
        info = Ext()
        info.Base.LimitFlags = 0x2000   # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if job and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) and k.AssignProcessToJobObject(job, int(p._handle)):
            _JOB.append(job)   # il job resta aperto finché vive AlisAI
    except Exception:  # noqa: BLE001
        log.debug("job non creato", exc_info=True)


def ferma():
    """Chiude l'Ollama avviato da AlisAI (non quello che l'utente ha già per conto suo): a programma chiuso non resta niente in memoria."""
    global _proc
    with _lock:
        if _proc is not None and _proc.poll() is None:
            try:
                _proc.terminate()
                _proc.wait(8)
            except Exception:  # noqa: BLE001
                try:
                    _proc.kill()
                except Exception:  # noqa: BLE001
                    pass
        _proc = None


def installa_portatile(scrivi=print) -> bool:
    """Scarica lo zip ufficiale di Ollama (GitHub, controllo SHA-256 dichiarato da GitHub) in ./ollama. Niente installatore, niente permessi."""
    import hashlib
    import zipfile
    if PORTATILE.exists():
        return True
    try:
        r = requests.get("https://api.github.com/repos/ollama/ollama/releases/latest", timeout=20, headers={"User-Agent": "AlisAI"})
        r.raise_for_status()
        asset = next(a for a in r.json()["assets"] if a["name"] == "ollama-windows-amd64.zip")
        atteso = str(asset.get("digest", "")).replace("sha256:", "").lower()
        if len(atteso) != 64:
            raise RuntimeError("GitHub non dichiara l'impronta del file: non lo installo")
        tmp = ROOT / "dati" / "temp"
        tmp.mkdir(parents=True, exist_ok=True)
        zpath = tmp / "ollama-windows-amd64.zip.part"
        tot = int(asset["size"])
        h = hashlib.sha256()
        scrivi(f"Scarico Ollama portatile ({tot / 2**30:.1f} GB): può servire una decina di minuti…")
        ultimo = 0
        with requests.get(asset["browser_download_url"], stream=True, timeout=(15, 60), headers={"User-Agent": "AlisAI"}) as d, zpath.open("wb") as out:
            d.raise_for_status()
            fatti = 0
            for blocco in d.iter_content(1 << 20):
                out.write(blocco)
                h.update(blocco)
                fatti += len(blocco)
                STATO.update(fase="scarico Ollama", pct=int(100 * fatti / max(tot, 1)))
                if fatti - ultimo > 100 * 2**20:
                    ultimo = fatti
                    scrivi(f"  {int(100 * fatti / max(tot, 1))}% ({fatti / 2**20:.0f} MB)")
        if h.hexdigest() != atteso:
            zpath.unlink(missing_ok=True)
            raise RuntimeError("l'impronta SHA-256 del file scaricato non corrisponde: lo scarto")
        scrivi("Controllo superato. Scompatto…")
        STATO.update(fase="scompatto Ollama", pct=100)
        dest = ROOT / "ollama"
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(dest)
        zpath.unlink(missing_ok=True)
        return PORTATILE.exists()
    except Exception as e:  # noqa: BLE001
        log.warning("Ollama portatile non installato: %s", e)
        scrivi(f"Non sono riuscita a installare Ollama: {e}")
        STATO.update(fase="errore", errore=f"Ollama non installato: {str(e)[:120]}")
        return False


def raggiungibile(url: str = URL, timeout: float = 1.5) -> bool:
    try:
        return requests.get(f"{url}/api/tags", timeout=timeout).ok
    except requests.RequestException:
        return False


def modelli(url: str = URL) -> list[str]:
    try:
        return [m["name"] for m in requests.get(f"{url}/api/tags", timeout=3).json().get("models", [])]
    except Exception:  # noqa: BLE001
        return []


def presente(modello: str, url: str = URL) -> bool:
    base = modello.split(":")[0]
    tag = modello.split(":")[1] if ":" in modello else "latest"
    return any(m == modello or (m.split(":")[0] == base and m.split(":")[1:] == [tag]) for m in modelli(url))


def avvia(attesa_s: int = 25) -> bool:
    """Se Ollama non risponde lo avvia (senza finestra) e aspetta che sia pronto."""
    global _proc
    if raggiungibile():
        return True
    e = exe()
    if not e:
        return False
    with _lock:
        if _proc is None or _proc.poll() is not None:
            log.info("avvio Ollama (%s)", e)
            env = dict(os.environ)
            if e == str(PORTATILE):   # portatile: i modelli stanno nella cartella di AlisAI, non in %USERPROFILE%\.ollama
                MODELLI_DIR.mkdir(parents=True, exist_ok=True)
                env["OLLAMA_MODELS"] = os.environ["OLLAMA_MODELS"] = str(MODELLI_DIR)
            _proc = subprocess.Popen([e, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                                     creationflags=0x08000000 if os.name == "nt" else 0)
            _lega_al_processo(_proc)
    for _ in range(attesa_s * 2):
        if raggiungibile():
            return True
        time.sleep(0.5)
    return False


def scarica(modello: str, url: str = URL) -> bool:
    """Scarica il modello aggiornando STATO. Ritorna True se alla fine è presente."""
    import json
    STATO.update(fase="avvio di Ollama", pct=0, errore="", modello=modello)
    try:
        if not avvia():
            raise RuntimeError("Ollama non è installato o non parte: installalo da ollama.com e riapri AlisAI")
        if presente(modello, url):
            STATO.update(fase="pronto", pct=100)
            return True
        STATO["fase"] = "scarico " + modello
        with requests.post(f"{url}/api/pull", json={"model": modello, "stream": True}, stream=True, timeout=None) as r:
            for line in r.iter_lines():
                if not line:
                    continue
                d = json.loads(line)
                if d.get("error"):
                    raise RuntimeError(d["error"])
                if d.get("total"):
                    STATO["pct"] = round(100 * d.get("completed", 0) / d["total"])
                STATO["fase"] = (d.get("status") or "")[:60]
        STATO.update(fase="pronto", pct=100)
        return True
    except Exception as ex:  # noqa: BLE001
        STATO.update(fase="errore", errore=str(ex)[:300])
        log.warning("scarico del modello fallito: %s", ex)
        return False


# ---------------------------------------------------------------- gestione modelli (pagina Impostazioni → Modelli)
# Le stesse operazioni girano sul server (Ollama :11434 e :11435) e, tramite il client, sul PC: op(url, nome, params).
PULLS: dict[tuple, dict] = {}   # (url, modello) -> {pct, fase, errore, fine, annulla, t}


def _gb(n) -> float:
    return round((n or 0) / 1e9, 2)


def _elenco(url: str) -> list[dict]:
    r = requests.get(f"{url}/api/tags", timeout=5)
    r.raise_for_status()
    out = []
    for m in r.json().get("models", []):
        d = m.get("details") or {}
        out.append({"nome": m["name"], "gb": _gb(m.get("size")), "famiglia": d.get("family", ""), "param": d.get("parameter_size", ""),
                    "quant": d.get("quantization_level", ""), "t": m.get("modified_at", "")})
    return out


def _caricati(url: str) -> list[dict]:
    try:
        return [{"nome": m["name"], "gb": _gb(m.get("size")), "vram_gb": _gb(m.get("size_vram"))}
                for m in requests.get(f"{url}/api/ps", timeout=3).json().get("models", [])]
    except Exception:  # noqa: BLE001
        return []


def _dettagli(url: str, modello: str) -> dict:
    """Layer e testine KV del modello: servono a stimare quanta VRAM costa il contesto."""
    try:
        i = requests.post(f"{url}/api/show", json={"model": modello}, timeout=8).json().get("model_info", {})
    except Exception:  # noqa: BLE001
        return {}
    def prendi(suffisso):
        return next((v for k, v in i.items() if k.endswith(suffisso) and isinstance(v, (int, float))), 0)
    return {"layers": int(prendi(".block_count")), "kv_heads": int(prendi(".attention.head_count_kv")),
            "key_len": int(prendi(".attention.key_length")), "ctx_max": int(prendi(".context_length")),
            "emb": int(prendi(".embedding_length")), "heads": int(prendi(".attention.head_count"))}


def _pull_thread(url: str, modello: str):
    import json
    st = PULLS[(url, modello)]
    try:
        with requests.post(f"{url}/api/pull", json={"model": modello, "stream": True}, stream=True, timeout=(10, 300)) as r:
            for line in r.iter_lines():
                if st["annulla"]:
                    st.update(fase="annullato", fine=True)
                    return
                if not line:
                    continue
                d = json.loads(line)
                if d.get("error"):
                    raise RuntimeError(d["error"])
                if d.get("total"):
                    st["pct"] = round(100 * d.get("completed", 0) / d["total"], 1)
                    st["gb"] = _gb(d["total"])
                st["fase"] = (d.get("status") or "")[:60]
                st["t"] = time.time()
        st.update(fase="pronto", pct=100, fine=True)
    except Exception as ex:  # noqa: BLE001
        st.update(fase="errore", errore=str(ex)[:300], fine=True)
        log.warning("pull %s fallito: %s", modello, ex)


def _bench(url: str, modello: str, opzioni: dict) -> dict:
    """Tempo al primo token e token al secondo, con una breve generazione in streaming."""
    import json
    t0 = time.time()
    primo = None
    opz = {"num_predict": 80, "temperature": 0.3, **(opzioni or {})}
    corpo = {"model": modello, "prompt": "Racconta in italiano, in modo semplice, come nasce un temporale.", "stream": True, "keep_alive": "2m", "options": opz, "think": False}
    ultimo = {}
    for tentativo in (0, 1):
        r = requests.post(f"{url}/api/generate", json=corpo, stream=True, timeout=(10, 240))
        if r.status_code == 400 and tentativo == 0:   # modello senza «think»
            corpo.pop("think", None)
            continue
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            d = json.loads(line)
            if primo is None and d.get("response"):
                primo = time.time() - t0
            if d.get("done"):
                ultimo = d
        break
    tps = round(ultimo.get("eval_count", 0) / max(ultimo.get("eval_duration", 1) / 1e9, .001), 1)
    return {"tps": tps, "primo_s": round(primo if primo is not None else time.time() - t0, 2),
            "carico_s": round(ultimo.get("load_duration", 0) / 1e9, 1), "totale_s": round(time.time() - t0, 1)}


def op(url: str, nome: str, p: dict | None = None) -> dict:
    """Operazione su un Ollama (locale o del server). Ritorna sempre un dict; gli errori sono sollevati."""
    p = p or {}
    url = url.rstrip("/")
    if nome == "tags":
        return {"modelli": _elenco(url), "caricati": _caricati(url)}
    if nome == "show":
        return _dettagli(url, p["modello"])
    if nome == "delete":
        r = requests.delete(f"{url}/api/delete", json={"model": p["modello"]}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(r.text[:200] or f"errore {r.status_code}")
        return {"ok": True}
    if nome == "disco":
        base = Path(os.environ.get("OLLAMA_MODELS") or (Path.home() / ".ollama" / "models"))
        while not base.exists() and base.parent != base:
            base = base.parent
        u = shutil.disk_usage(base)
        return {"libero_gb": round(u.free / 1e9, 1), "totale_gb": round(u.total / 1e9, 1)}
    if nome == "pull_start":
        k = (url, p["modello"])
        if k in PULLS and not PULLS[k]["fine"]:
            return {"ok": True}
        PULLS[k] = {"modello": p["modello"], "pct": 0, "fase": "avvio", "errore": "", "fine": False, "annulla": False, "t": time.time(), "gb": 0}
        threading.Thread(target=_pull_thread, args=k, daemon=True, name="pull").start()
        return {"ok": True}
    if nome == "pull_stato":
        return {"scarichi": [dict(v) for k, v in PULLS.items() if k[0] == url and (not v["fine"] or time.time() - v["t"] < 120)]}
    if nome == "pull_stop":
        st = PULLS.get((url, p["modello"]))
        if st:
            st["annulla"] = True
        return {"ok": True}
    if nome == "bench":
        return _bench(url, p["modello"], p.get("opzioni") or {})
    raise ValueError(f"operazione sconosciuta: {nome}")


def libera_tutto(url: str = URL):
    """Scarica dalla memoria (VRAM) tutti i modelli caricati."""
    try:
        for m in requests.get(f"{url}/api/ps", timeout=3).json().get("models", []):
            requests.post(f"{url}/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=15)
    except Exception:  # noqa: BLE001
        pass


def diagnosi(modello: str) -> str | None:
    """Frase che spiega perché il cervello locale non risponde (o None se tutto ok)."""
    if not raggiungibile():
        if not exe():
            return "Non trovo Ollama, il motore del mio cervello: va installato da ollama.com (poi riapri AlisAI)."
        return "Sto avviando il mio cervello (Ollama): riprova tra qualche secondo."
    if not presente(modello):
        if STATO.get("fase") == "errore":
            return f"Non riesco a scaricare il modello {modello}: {STATO.get('errore')}. Controlla la connessione e riavvia AlisAI."
        if STATO.get("fase") and STATO.get("fase") != "pronto":
            return f"Sto ancora scaricando il mio cervello ({modello}): {STATO.get('pct', 0)}%. Ci vuole un po', riprova tra poco."
        return f"Il modello {modello} non è ancora installato: lo scarico adesso."
    return None

if __name__ == "__main__":   # python -m alisai.ollama_locale installa  (lo usa INSTALLA.ps1)
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "installa":
        sys.exit(0 if installa_portatile() else 1)
