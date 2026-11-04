"""Terminale del PC nell'app (Windows): PowerShell (e quindi anche ssh) in un vero pseudo-terminale (ConPTY, pacchetto pywinpty).

È una shell vera sul computer di chi usa AlisAI: per questo si apre solo da questo stesso computer (mai da tunnel, VPN o rete di casa),
con la chiave di accesso, e il pacchetto va installato dal componente «Terminale del PC» (facoltativo).
"""
from __future__ import annotations

import asyncio
import importlib.util
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger("termpc")


def disponibile() -> bool:
    return os.name == "nt" and importlib.util.find_spec("winpty") is not None


async def ponte(ws, cols: int = 100, rows: int = 30, comando: str = ""):
    """Collega un WebSocket già accettato a una shell. Messaggi in ingresso: {t:"in", d} e {t:"size", cols, rows}; in uscita: byte del terminale."""
    from winpty import PtyProcess
    p = PtyProcess.spawn(["powershell.exe", "-NoLogo"], cwd=str(Path.home()), dimensions=(max(rows, 5), max(cols, 20)))
    log.warning("terminale del PC aperto (pid %s)", getattr(p, "pid", "?"))
    loop = asyncio.get_running_loop()
    coda: asyncio.Queue = asyncio.Queue()
    chiuso = threading.Event()

    def lettore():
        while not chiuso.is_set():
            try:
                dati = p.read(65536)
            except Exception:  # noqa: BLE001
                break
            if not dati:
                if not p.isalive():
                    break
                continue
            loop.call_soon_threadsafe(coda.put_nowait, dati.encode("utf-8", "replace"))
        loop.call_soon_threadsafe(coda.put_nowait, b"")
    threading.Thread(target=lettore, daemon=True, name="termpc").start()

    async def invia():
        while True:
            dati = await coda.get()
            if not dati:
                await ws.close()
                return
            await ws.send_bytes(dati)
    task = asyncio.create_task(invia())
    if comando:
        p.write(comando + "\r")
    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("t") == "in":
                p.write(str(msg.get("d", "")))
            elif msg.get("t") == "size":
                p.setwinsize(max(int(msg.get("rows", 30)), 5), max(int(msg.get("cols", 100)), 20))
    except Exception:  # noqa: BLE001  (finestra chiusa)
        pass
    finally:
        chiuso.set()
        task.cancel()
        try:
            p.terminate(force=True)
        except Exception:  # noqa: BLE001
            pass
        log.warning("terminale del PC chiuso")
