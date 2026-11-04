"""Motore di clonazione vocale (XTTS-v2, su CPU): gira nel suo ambiente (dati/clone_venv), NON dentro Alisa.

Uso:  python clone_worker.py <cartella modello> <porta>
Ascolta solo su 127.0.0.1. POST /tts {testo, riferimento, velocita} -> WAV 24 kHz. Si spegne da solo se resta inutilizzato
(libera la RAM): Alisa lo riaccende alla prossima frase.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import torch

MODELLO, PORTA = sys.argv[1], int(sys.argv[2])
INATTIVO_S = float(os.environ.get("CLONE_INATTIVO_S", "900"))
torch.set_num_threads(int(os.environ.get("CLONE_THREAD", str(max(2, (os.cpu_count() or 4) - 4)))))

from TTS.tts.configs.xtts_config import XttsConfig  # noqa: E402
from TTS.tts.models.xtts import Xtts  # noqa: E402

cfg = XttsConfig()
cfg.load_json(os.path.join(MODELLO, "config.json"))
modello = Xtts.init_from_config(cfg)
modello.load_checkpoint(cfg, checkpoint_dir=MODELLO, eval=True, use_deepspeed=False)
modello.cpu()
_lock = threading.Lock()
_latenti: dict = {}   # percorso riferimento -> (data modifica, latenti)
_ultimo = time.time()


def latenti(rif: str):
    m = os.path.getmtime(rif)
    if _latenti.get(rif, (0,))[0] != m:
        _latenti[rif] = (m, modello.get_conditioning_latents(audio_path=[rif]))
    return _latenti[rif][1]


def pezzi(testo: str, n: int = 190) -> list[str]:
    """XTTS regge ~200 caratteri a frase: si spezza a fine frase, poi a virgola/spazio."""
    out = []
    for frase in re.split(r"(?<=[.!?;:])\s+", testo.strip()):
        while len(frase) > n:
            k = max(frase.rfind(", ", 0, n), frase.rfind(" ", 0, n))
            k = k if k > 40 else n
            out.append(frase[:k].strip(" ,"))
            frase = frase[k:].strip()
        if frase:
            out.append(frase)
    return out or [testo]


def sintetizza(testo: str, rif: str, velocita: float) -> bytes:
    gpt, spk = latenti(rif)
    audio = []
    for p in pezzi(testo):
        o = modello.inference(p, "it", gpt, spk, temperature=0.65, speed=max(0.6, min(1.6, velocita)), enable_text_splitting=False)
        audio.append(np.asarray(o["wav"], dtype=np.float32))
        audio.append(np.zeros(int(24000 * 0.12), dtype=np.float32))   # piccola pausa tra le frasi
    a = np.clip(np.concatenate(audio), -1, 1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silenzioso
        pass

    def _rispondi(self, codice: int, corpo: bytes, tipo: str = "text/plain"):
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        self._rispondi(200 if self.path == "/ping" else 404, b"ok")

    def do_POST(self):
        global _ultimo
        if self.path != "/tts":
            return self._rispondi(404, b"")
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with _lock:   # un'inferenza alla volta: la CPU è già usata tutta
                wav = sintetizza(d["testo"][:2000], d["riferimento"], float(d.get("velocita", 1.0)))
            _ultimo = time.time()
            self._rispondi(200, wav, "audio/wav")
        except Exception as e:  # noqa: BLE001
            self._rispondi(500, str(e)[:300].encode())


def guardiano():
    while True:
        time.sleep(30)
        if time.time() - _ultimo > INATTIVO_S:
            os._exit(0)


threading.Thread(target=guardiano, daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", PORTA), H).serve_forever()
