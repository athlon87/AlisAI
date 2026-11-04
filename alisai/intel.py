"""Accelerazione Intel (NPU dei Core Ultra e scheda grafica integrata/Arc) per il riconoscimento vocale, tramite OpenVINO.

Facoltativa: serve il componente «Accelerazione Intel» (pacchetto openvino-genai + modello Whisper ufficiale di Intel).
Se qualcosa manca o non va, il riconoscimento vocale torna da solo al processore (vedi voice._load_whisper).
Il cervello (la chat) resta su Ollama: la NPU qui accelera solo l'ascolto.
"""
from __future__ import annotations

import html
import importlib.util
import json
import logging
import os
import re
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
MODELLO = "small"
DIR_MODELLO = ROOT / "dati" / "ov" / f"whisper-{MODELLO}-int8-ov"
CACHE = ROOT / "dati" / "ov" / "cache"
_cache: dict = {}


def modello() -> dict:
    """Repository ufficiale OpenVINO, revisione fissata e file con SHA-256 (generati e verificati alla costruzione)."""
    return json.loads((Path(__file__).parent / "intel_modelli.json").read_text(encoding="utf-8"))[MODELLO]


def _ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=25,
                          creationflags=0x08000000).stdout


def rileva() -> dict:
    """Che Intel c'è in questo computer: processore, NPU, grafica integrata/Arc. Non usa internet."""
    if "r" in _cache:
        return _cache["r"]
    r = {"cpu": "", "ultra": False, "npu": False, "npu_nome": "", "grafica": [], "amd": []}
    try:
        if os.name == "nt":
            r["cpu"] = _ps("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name").strip()
            npu = [x.strip() for x in _ps("Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'AI Boost|\\bNPU\\b' } | "
                                          "ForEach-Object { $_.FriendlyName }").splitlines() if x.strip()]
            r["npu"], r["npu_nome"] = bool(npu), (npu[0] if npu else "")
            tutte = [x.strip() for x in _ps("(Get-CimInstance Win32_VideoController).Name").splitlines() if x.strip()]
            r["grafica"] = [x for x in tutte if "intel" in x.lower()]
            r["amd"] = [x for x in tutte if re.search(r"amd|radeon", x, re.I)]
        else:
            m = re.search(r"model name\s*:\s*(.+)", Path("/proc/cpuinfo").read_text(errors="ignore"))
            r["cpu"] = m.group(1).strip() if m else ""
            r["npu"] = Path("/dev/accel").exists()
    except Exception:  # noqa: BLE001
        log.debug("rilevamento Intel non riuscito", exc_info=True)
    r["ultra"] = "ultra" in r["cpu"].lower() and "intel" in r["cpu"].lower()
    _cache["r"] = r
    return r


def installato() -> bool:
    return importlib.util.find_spec("openvino_genai") is not None and (DIR_MODELLO / "openvino_encoder_model.xml").exists()


def dispositivi() -> list[str]:
    """Dispositivi OpenVINO utilizzabili (NPU, GPU, CPU). Vuoto se il componente non c'è."""
    if importlib.util.find_spec("openvino") is None:
        return []
    try:
        import openvino as ov
        return list(ov.Core().available_devices)
    except Exception:  # noqa: BLE001
        log.warning("OpenVINO non riesce a elencare i dispositivi", exc_info=True)
        return []


def scelta_dispositivo() -> str | None:
    """NPU se c'è, altrimenti la grafica Intel; il solo processore non porta vantaggi rispetto a faster-whisper."""
    d, r = dispositivi(), rileva()
    if "NPU" in d and r["npu"]:
        return "NPU"
    if "GPU" in d and r["grafica"]:   # la «GPU» di OpenVINO va bene solo se è davvero grafica Intel (non NVIDIA/AMD)
        return "GPU"
    return None


def _h(x) -> str:   # i nomi vengono da Windows: si mostrano come testo, mai come HTML
    return html.escape(str(x))


def avviso() -> str:
    """Testo di avvertenza per il wizard e per Impostazioni (onesto su cosa fa e cosa no)."""
    r = rileva()
    base = ("Accelera solo l'<b>ascolto della voce</b>: la chat (il cervello) resta su Ollama. Serve Windows con driver Intel aggiornati (Windows Update o intel.com). "
            "La <b>prima volta</b> il modello viene preparato per la NPU e ci mette 1-2 minuti. È una funzione in <b>beta</b>: se qualcosa non va, AlisAI torna da sola al processore.")
    if not r["npu"] and not r["grafica"] and (r["amd"] or "ryzen" in r["cpu"].lower()):
        return (f"Qui c'è hardware AMD ({_h(r['amd'][0] if r['amd'] else r['cpu'])}): questo componente è solo per Intel e non servirebbe. "
                "Con AMD la chat funziona su Ollama (le schede Radeon compatibili usano la GPU, le altre il processore) e l'ascolto della voce sul processore. "
                "La NPU dei Ryzen AI non è ancora supportata da AlisAI.")
    if r["npu"]:
        return f"✓ Trovata la NPU: {_h(r['npu_nome'])}. " + base
    if r["ultra"]:
        return (f"Il processore ({_h(r['cpu'])}) dovrebbe avere la NPU, ma Windows non la vede: installa il driver «Intel NPU» da Windows Update o da intel.com e riapri. " + base)
    if r["grafica"]:
        return (f"Nessuna NPU Intel trovata. C'è la grafica integrata ({_h(r['grafica'][0])}): può funzionare ma i vantaggi sono piccoli. " + base)
    return "Nessuna NPU né grafica Intel trovata su questo computer: questo componente non servirebbe. Sul processore, sulle schede NVIDIA e sul server l'ascolto funziona già com'è."


class WhisperOV:
    """Stessa interfaccia di faster-whisper (transcribe → (segmenti, info)), ma su NPU/grafica Intel."""

    class _Seg:
        def __init__(self, text: str):
            self.text = text

    def __init__(self, dispositivo: str):
        import openvino_genai as g
        CACHE.mkdir(parents=True, exist_ok=True)
        self.dispositivo = dispositivo
        self.pipe = g.WhisperPipeline(str(DIR_MODELLO), dispositivo, CACHE_DIR=str(CACHE))

    def transcribe(self, audio, language: str = "it", **_ignorati):
        import numpy as np
        a = np.asarray(audio, dtype=np.float32)
        passo = 30 * 16000   # Whisper lavora a pezzi di 30 secondi
        testi = []
        for i in range(0, max(len(a), 1), passo):
            r = self.pipe.generate(a[i:i + passo].tolist(), language=f"<|{language}|>", task="transcribe")
            testi.append((r.texts[0] if getattr(r, "texts", None) else str(r)).strip())
        return [self._Seg(" ".join(t for t in testi if t))], None


def carica(dispositivo_scelto: str = "intel"):
    """WhisperOV pronto e provato, oppure None (con il motivo nel log) se non si può usare."""
    if not installato():
        return None
    d = scelta_dispositivo()
    if not d:
        log.info("Intel/OpenVINO: nessuna NPU o grafica Intel disponibile, uso il processore")
        return None
    try:
        import numpy as np
        w = WhisperOV(d)
        list(w.transcribe(np.zeros(16000, dtype=np.float32), language="it")[0])   # prova a vuoto: compila il modello per il dispositivo
        log.info("Whisper %s su Intel %s (OpenVINO)", MODELLO, d)
        return w
    except Exception as e:  # noqa: BLE001
        log.warning("Whisper su Intel %s non riuscito (%s): torno al processore", d, e)
        return None
