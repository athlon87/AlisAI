r"""Finto dispositivo XiaoZhi per provare il lato server (istanza isolata): manda una frase da un file WAV e mostra cosa torna.
   python tests\prova_xiaozhi_dispositivo.py frase.wav [porta] [chiave-di-prova]"""
import asyncio
import hmac
import hashlib
import json
import sys
import time
import wave

import av
import numpy as np
import websockets


async def main(wav, porta, chiave):
    token = hmac.new(chiave.encode(), b"xiaozhi-dispositivo", hashlib.sha256).hexdigest()[:40]
    with wave.open(wav) as w:
        sr, n = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, n)[:, 0].astype(np.float32)
    if sr != 16000:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(16000, sr)
        x = resample_poly(x, 16000 // g, sr // g)
    x = np.concatenate([np.zeros(3200), x, np.zeros(16000 * 2)]).astype(np.int16)
    enc = av.CodecContext.create("libopus", "w")
    enc.sample_rate, enc.layout, enc.format, enc.bit_rate = 16000, "mono", "s16", 24000
    enc.options = {"frame_duration": "60"}
    enc.open()
    dec = av.CodecContext.create("libopus", "r")
    dec.sample_rate, dec.layout = 24000, "mono"
    dec.open()
    async with websockets.connect(f"ws://127.0.0.1:{porta}/xiaozhi/v1/", additional_headers={
            "Authorization": "Bearer " + token, "Protocol-Version": "1", "Device-Id": "aa:bb:cc:dd:ee:ff", "Client-Id": "prova"}) as ws:
        await ws.send(json.dumps({"type": "hello", "version": 1, "transport": "websocket", "features": {"mcp": True},
                                  "audio_params": {"format": "opus", "sample_rate": 16000, "channels": 1, "frame_duration": 60}}))
        print("hello server:", await ws.recv())
        await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "auto"}))
        t0 = None
        for i in range(0, len(x) - 959, 960):
            fr = av.AudioFrame.from_ndarray(x[i:i + 960].reshape(1, -1), format="s16", layout="mono")
            fr.sample_rate, fr.pts = 16000, i
            for p in enc.encode(fr):
                await ws.send(bytes(p))
            await asyncio.sleep(0.03)   # un po' più veloce del tempo reale
        t0 = time.time()
        nb = ms = 0
        t_primo = None
        try:
            while True:
                m = await asyncio.wait_for(ws.recv(), 90)
                if isinstance(m, bytes):
                    nb += 1
                    ms += 60
                    if t_primo is None:
                        t_primo = time.time() - t0
                        print(f"primo audio dopo {t_primo:.1f} s dalla fine dell'invio")
                else:
                    j = json.loads(m)
                    print("<-", json.dumps(j, ensure_ascii=True))
                    if j.get("type") == "tts" and j.get("state") == "stop":
                        break
        except asyncio.TimeoutError:
            print("timeout")
        print(f"audio ricevuto: {nb} pacchetti (~{ms/1000:.1f} s)")


asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "8791", sys.argv[3] if len(sys.argv) > 3 else "testtoken123"))
