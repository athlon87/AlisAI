"""Finestra HUD (pywebview) e modalità console."""
from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger("ui")
HTML = Path(__file__).parent / "hud.html"


class Api:
    """Metodi chiamabili dal JavaScript dell'HUD (window.pywebview.api.*)."""

    def __init__(self):
        self._app = None

    def send(self, text):
        if self._app and text.strip():
            self._app.submit(text, "testo")

    def toggle_mic(self):
        return self._app.toggle_voice() if self._app else False

    def confirm(self, ok):
        self._app.answer_confirm(bool(ok))

    def approve(self, name):
        self._app.submit(f"/approva {name}", "testo")

    def reject(self, name):
        self._app.submit(f"/rifiuta {name}", "testo")

    def stop_speaking(self):
        if self._app and self._app.voice:
            self._app.voice.stop_speaking()

    def ready(self):
        self._ready.set()


def _icona_finestra(titolo: str):
    """Windows: mette l'icona di AlisAI nella finestra e nella barra delle applicazioni (pywebview non la imposta)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        import time
        ico = str(Path(__file__).parent / "web" / "brand" / "alisai.ico")
        u = ctypes.windll.user32
        for _ in range(40):
            h = u.FindWindowW(None, titolo)
            if h:
                for grande, px in ((1, 32), (0, 16)):
                    ic = u.LoadImageW(None, ico, 1, px, px, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
                    if ic:
                        u.SendMessageW(h, 0x80, grande, ic)         # WM_SETICON
                return
            time.sleep(0.25)
    except Exception:  # noqa: BLE001
        pass


def run_window(cfg, use_voice, app_class):
    import webview

    ui = cfg.get("interfaccia", {})
    api = Api()
    api._ready = threading.Event()
    window = webview.create_window(
        "AlisAI", url=HTML.as_uri(), js_api=api,
        width=ui.get("larghezza", 460), height=ui.get("altezza", 760),
        on_top=ui.get("sempre_in_primo_piano", False), background_color="#03070d", min_size=(360, 520))

    def emit(evt):
        if api._ready.is_set():
            window.evaluate_js(f"window.hud && hud.event({json.dumps(evt, ensure_ascii=False)})")

    app = app_class(cfg, use_voice=use_voice, emit=emit)
    api._app = app

    def boot():
        _icona_finestra("AlisAI")
        api._ready.wait(15)
        app.start()

    window.events.closed += app.shutdown
    webview.start(boot, debug=False)


def run_console(cfg, use_voice, app_class):
    def emit(evt):
        t = evt["type"]
        if t == "message" and evt["role"] in ("alisai", "system"):
            print(f"\n\033[96mAlisAI\033[0m › {evt['text']}\n")
        elif t == "state" and evt["state"] in ("thinking", "boot", "listening"):
            print(f"  \033[90m[{evt['detail']}]\033[0m")
        elif t == "pending" and evt.get("new"):
            print(f"  \033[93mNuova skill in attesa: {evt['new']} → /approva {evt['new']}\033[0m")
        elif t == "info":
            print(f"  \033[90m[cervello: {evt['brain']} · {evt['tools']} strumenti]\033[0m")

    app = app_class(cfg, use_voice=use_voice, emit=None)
    app.emit_cb = emit
    app.start()
    print("AlisAI in modalità testo. Scrivi 'esci' per uscire, '/aiuto' per i comandi.\n")
    try:
        while True:
            text = input("Tu › ").strip()
            if text.lower() in ("esci", "exit", "quit"):
                break
            if text:
                app.submit(text, "testo").wait()
    except (KeyboardInterrupt, EOFError):
        pass
    app.shutdown()
