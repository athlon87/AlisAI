"""Agente GPU: presta la scheda video di un PC di casa a AlisAI, SOLO quando nessuno la sta usando.

Gira da solo (serve solo Python + `pip install websocket-client requests` + Ollama), per esempio sul PC
di Giada con la RTX 3080. Si collega al server di casa e risponde alle richieste di calcolo del modello
locale; se la GPU è impegnata (giochi, stream, render...) si dichiara "occupato" e AlisAI usa un'altra scheda.

Avvio:  pythonw agente_gpu.py        (configurazione in agente.json accanto a questo file)
"""
from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import requests

log = logging.getLogger("agente")


NVSMI_CAMPI = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,utilization.memory,fan.speed,clocks.current.graphics"


def leggi_nvsmi(out: str) -> dict:
    """Prima riga dell'output di nvidia-smi --query-gpu=NVSMI_CAMPI."""
    v = [x.strip() for x in out.strip().splitlines()[0].split(",")]
    num = lambda s: float(s) if s.replace(".", "", 1).isdigit() else 0  # noqa: E731
    opt = lambda i: int(float(v[i])) if len(v) > i and v[i].replace(".", "", 1).isdigit() else None  # noqa: E731
    d = {"gpu": v[0], "uso": int(num(v[1])), "vram_usata": int(num(v[2])), "vram_tot": int(num(v[3])),
         "temp": int(num(v[4])), "watt": round(num(v[5])), "uso_totale": int(num(v[1]))}
    if opt(6) is not None:
        d["mem_ctrl"] = opt(6)
    if opt(7) is not None:
        d["fan"] = opt(7)
    if opt(8) is not None:
        d["clock_mhz"] = opt(8)
    return d


def finestra_schermo_intero() -> bool:
    """Windows: la finestra in primo piano copre tutto lo schermo (gioco, video a schermo intero), escluso il desktop e AlisAI."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return False
    cls = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(hwnd, cls, 64)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return False
    tit = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(hwnd, tit, 128)
    if tit.value.startswith("AlisAI") or tit.value.startswith("AlisAI"):
        return False

    class MI(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    r = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    mi = MI()
    mi.cbSize = ctypes.sizeof(MI)
    if not u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(mi)):
        return False
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


class GpuWatch:
    """Misura in background l'uso della GPU NVIDIA. `busy()` è vero se qualcun altro la sta usando:
    si ignora il carico generato da AlisAI stesso (mentre `serving` > 0)."""

    def __init__(self, soglia_uso: int = 20, finestra_s: int = 30, attesa_s: int = 120):
        self.soglia, self.samples = soglia_uso, deque(maxlen=max(2, finestra_s // 5))
        self.attesa = attesa_s      # dopo l'ultimo segno di gioco la scheda resta «occupata» ancora per tanti secondi
        self._ultimo_occ = 0.0
        self.ollama_url = ""        # lo imposta chi ci usa: serve a distinguere la VRAM di Ollama da quella dei giochi
        self.serving = 0
        self.info = {}
        self._lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True, name="gpu").start()

    def _query(self):
        flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
        out = subprocess.run(["nvidia-smi", "--query-gpu=" + NVSMI_CAMPI, "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10, creationflags=flags).stdout
        return leggi_nvsmi(out)

    def _uso_altri(self) -> int | None:
        """Uso 3D della GPU da parte dei programmi ESTRANEI a AlisAI (giochi, render...), da Windows per processo.
        Così la grafica della finestra di AlisAI (aura, animazioni) e Ollama non fanno risultare la scheda «occupata»."""
        if os.name != "nt":
            return None
        ps = ("$ex=@(Get-CimInstance Win32_Process|?{$_.CommandLine -match 'AlisAIApp|alisai|agente_gpu|ollama|llama'}|%{$_.ProcessId});"
              "$s=(Get-Counter '\\GPU Engine(*engtype_3D)\\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples|"
              "?{$_.InstanceName -match 'pid_(\\d+)_' -and ($ex -notcontains [int]$matches[1])}|Measure-Object CookedValue -Sum;"
              "[int][math]::Min(100,[double]$s.Sum)")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20,
                           creationflags=0x08000000)
        try:
            return int(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return None

    def _uso_gestione_attivita(self) -> int | None:
        """Lo stesso numero di Gestione attività di Windows: per ogni tipo di motore (3D, Compute, Copy, Video...) si sommano
        i processi e si prende il più alto. nvidia-smi ne mostra un campione istantaneo e può dare 1% mentre la scheda lavora."""
        if os.name != "nt":
            return None
        ps = ("$c=(Get-Counter '\\GPU Engine(*)\\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples;"
              "if(-not $c){''}else{($c|Group-Object{if($_.InstanceName -match 'engtype_(\\w+)'){$matches[1]}else{'x'}}|"
              "%{[math]::Min(100,($_.Group|Measure-Object CookedValue -Sum).Sum)}|Measure-Object -Maximum).Maximum}")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20,
                               creationflags=0x08000000)
            return int(round(float(r.stdout.strip().splitlines()[-1].replace(",", "."))))
        except (ValueError, IndexError, subprocess.TimeoutExpired, OSError):
            return None

    def _loop(self):
        def _tm_loop():   # lettura lenta (1-2 s) in un filo a parte: non rallenta nvidia-smi
            while True:
                v = self._uso_gestione_attivita()
                if v is not None:
                    self._uso_tm = v
                time.sleep(1.5)
        if os.name == "nt":
            threading.Thread(target=_tm_loop, daemon=True, name="gpu-tm").start()
        while True:
            try:
                q = self._query()
                tm = getattr(self, "_uso_tm", None)
                if tm is not None:   # il valore mostrato è il più alto tra nvidia-smi e Gestione attività
                    q["uso"] = max(q["uso"], int(tm))
                uso_reale = q["uso"]
                q["uso_totale"] = uso_reale
                altri = getattr(self, "_ultimo_altri", None)
                if uso_reale >= self.soglia and self.serving == 0:
                    # controlla chi la sta usando davvero (senza mai sovrascrivere q["uso"] che serve alla telemetria!)
                    if time.time() - getattr(self, "_altri_ts", 0) > 8:
                        self._altri_ts = time.time()
                        altri = self._uso_altri()
                        self._ultimo_altri = altri
                    if altri is not None:
                        q["uso_altri"] = altri
                else:
                    self._ultimo_altri = None
                    altri = None
                with self._lock:
                    self.info = q
                    if self.serving == 0:  # campione valido per "occupata da gioco" solo se non stiamo lavorando noi
                        uso_ext = altri if altri is not None else uso_reale
                        self.samples.append(uso_ext)
                        if uso_ext >= self.soglia:
                            self._ultimo_occ = time.time()
                if self.serving == 0 and self._segni_di_gioco(q):
                    self._ultimo_occ = time.time()
            except Exception:  # noqa: BLE001
                pass
            time.sleep(2.5)

    def _segni_di_gioco(self, q: dict) -> bool:
        """Un gioco in corso si riconosce anche senza carico alto sulla GPU: finestra a schermo intero in primo piano,
        o molta VRAM occupata da qualcosa che non è Ollama (menu, caricamenti, partite ferme)."""
        try:
            if os.name == "nt" and finestra_schermo_intero():
                return True
            if self.ollama_url and q.get("vram_usata") is not None:
                mia = sum(m["gb"] * 1024 * m["in_gpu"] / 100 for m in ollama_caricati(self.ollama_url))
                return q["vram_usata"] - mia > 4096
        except Exception:  # noqa: BLE001
            pass
        return False

    def busy(self) -> bool:
        with self._lock:
            return time.time() - self._ultimo_occ < self.attesa   # isteresi: non si libera a ogni calo di carico

    def serve(self):
        watch = self

        class _Ctx:
            def __enter__(self):
                with watch._lock:
                    watch.serving += 1

            def __exit__(self, *a):
                with watch._lock:
                    watch.serving -= 1
        return _Ctx()


def ollama_caricati(url: str) -> list[dict]:
    """Modelli che Ollama tiene in memoria in questo momento: nome, peso, quantizzazione, GB e quota in VRAM."""
    try:
        out = []
        for m in requests.get(f"{url.rstrip('/')}/api/ps", timeout=2).json().get("models", []):
            size, vram = m.get("size", 0), m.get("size_vram", 0)
            d = m.get("details", {})
            out.append({"nome": m.get("name", ""), "peso": d.get("parameter_size", ""),
                        "quant": d.get("quantization_level", ""), "gb": round(size / 1e9, 1),
                        "in_gpu": round(100 * vram / size) if size else 0})
        return out
    except Exception:  # noqa: BLE001
        return []


def gestisci_finestra(utente: str, p: dict) -> str:
    """Controlla la finestra di AlisAI di questa persona su Windows: sempre in primo piano, trasparenza, dimensione.
    (Il browser non può farlo da solo.) Cerca la finestra con titolo «AlisAI · <utente>»."""
    if os.name != "nt":
        return "solo Windows"
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    trovate = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _l):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                if b.value.startswith("AlisAI") and utente.lower() in b.value.lower():
                    trovate.append(h)
        return True
    u.EnumWindows(cb, 0)
    if not trovate:
        return "finestra non trovata"
    h = trovate[0]
    if "topmost" in p:  # HWND_TOPMOST=-1, HWND_NOTOPMOST=-2; NOMOVE|NOSIZE|NOACTIVATE
        u.SetWindowPos(h, -1 if p["topmost"] else -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    if "opacita" in p:
        ex = u.GetWindowLongW(h, -20)
        a = max(.2, min(1.0, float(p["opacita"])))
        if a >= .99:   # opaca: togli del tutto lo stile «layered» (su Edge può rendere il contenuto bianco)
            if ex & 0x00080000:
                u.SetWindowLongW(h, -20, ex & ~0x00080000)
        else:
            u.SetWindowLongW(h, -20, ex | 0x00080000)   # WS_EX_LAYERED
            u.SetLayeredWindowAttributes(h, 0, int(255 * a), 0x2)
        u.RedrawWindow(h, None, None, 0x0001 | 0x0004 | 0x0080)  # INVALIDATE | UPDATENOW | ALLCHILDREN
    if "w" in p and "h" in p:
        u.ShowWindow(h, 9)  # SW_RESTORE
        u.SetWindowPos(h, 0, 0, 0, int(p["w"]), int(p["h"]), 0x0002 | 0x0004 | 0x0010)  # NOMOVE|NOZORDER|NOACTIVATE
    return "ok"


def libera_vram(url: str):
    """Scarica dalla VRAM i modelli di Ollama (es. quando parte un gioco). Si ricaricano da soli alla domanda dopo."""
    for m in ollama_caricati(url):
        try:
            requests.post(f"{url.rstrip('/')}/api/generate", json={"model": m["nome"], "keep_alive": 0}, timeout=10)
        except Exception:  # noqa: BLE001
            pass


class Agente:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.ollama = cfg.get("ollama_url", "http://127.0.0.1:11434").rstrip("/")
        self.model = cfg.get("modello", "qwen3:8b")
        self.gpu = GpuWatch(int(cfg.get("soglia_uso_gpu", 20)))
        self.gpu.ollama_url = self.ollama
        self.ws = None
        self.lock = threading.Lock()
        self.legato = False      # True se avviato dal file "AlisAI - Giada": vive solo con la finestra aperta
        self.app_aperta = True
        self.vista_app = False

    def ollama_ok(self) -> bool:
        try:
            r = requests.get(f"{self.ollama}/api/tags", timeout=2)
            return any(m["name"].split(":")[0] == self.model.split(":")[0] for m in r.json().get("models", []))
        except Exception:  # noqa: BLE001
            return False

    def status(self) -> dict:
        if self.gpu.busy():  # Giada sta giocando: libera subito la VRAM della 3080
            libera_vram(self.ollama)
        ok = self.ollama_ok() and not self.gpu.busy()
        return {"model": self.model, "think": bool(self.cfg.get("ragionamento", True)), "ok": ok,
                "occupato": self.gpu.busy(), "caricati": ollama_caricati(self.ollama), **self.gpu.info}

    def send(self, msg):
        with self.lock:
            if self.ws:
                self.ws.send(json.dumps(msg))

    def on_message(self, ws, raw):
        e = json.loads(raw)
        if e.get("type") == "presenza" and self.legato:
            self.app_aperta = bool(e.get("app_aperta"))
            self.vista_app = self.vista_app or self.app_aperta
            if not self.app_aperta:
                threading.Thread(target=self._forse_esci, daemon=True).start()
        if e.get("type") == "rpc":
            threading.Thread(target=self.rpc, args=(e,), daemon=True).start()

    def _forse_esci(self, attesa: int = 90):
        time.sleep(attesa)
        if not self.app_aperta:
            log.info("finestra di AlisAI chiusa: libero la GPU ed esco")
            libera_vram(self.ollama)
            os._exit(0)

    def rpc(self, e):
        if e["method"] == "finestra":
            try:
                self.send({"type": "rpc_result", "id": e["id"], "result": gestisci_finestra(self.cfg.get("utente", ""), e["params"])})
            except Exception as ex:  # noqa: BLE001
                self.send({"type": "rpc_result", "id": e["id"], "error": str(ex)})
            return
        if e["method"] == "ollama_op":   # pagina Impostazioni → Modelli
            try:
                from alisai import ollama_locale
                self.send({"type": "rpc_result", "id": e["id"], "result": ollama_locale.op(self.ollama, e["params"]["op"], e["params"].get("p") or {})})
            except Exception as ex:  # noqa: BLE001
                self.send({"type": "rpc_result", "id": e["id"], "error": str(ex)})
            return
        try:
            if e["method"] != "ollama_chat":
                raise ValueError(f"metodo non supportato: {e['method']}")
            with self.gpu.serve():
                r = requests.post(f"{self.ollama}/api/chat", json=e["params"], timeout=240)
                if r.status_code == 400 and "think" in r.text.lower():
                    r = requests.post(f"{self.ollama}/api/chat", timeout=240,
                                      json={k: v for k, v in e["params"].items() if k != "think"})
                r.raise_for_status()
                self.send({"type": "rpc_result", "id": e["id"], "result": r.json()})
        except Exception as ex:  # noqa: BLE001
            self.send({"type": "rpc_result", "id": e["id"], "error": str(ex)})

    def run(self):
        import websocket
        url = f"{self.cfg['server']}?token={self.cfg['token']}"
        name = self.cfg.get("nome") or socket.gethostname()

        def on_open(ws):
            self.send({"type": "hello", "kind": "gpu", "name": name, "utente": self.cfg.get("utente", ""),
                       "tools": [], "ollama": self.status()})
            log.info("collegato a %s come %s", self.cfg["server"], name)

        def status_loop():
            while True:
                time.sleep(2 if self.gpu.serving else 3)
                try:
                    self.send({"type": "status", "ollama": self.status()})
                except Exception:  # noqa: BLE001
                    pass
        threading.Thread(target=status_loop, daemon=True).start()
        while True:
            self.ws = websocket.WebSocketApp(url, on_open=on_open, on_message=self.on_message)
            self.ws.run_forever(ping_interval=20, ping_timeout=10)
            time.sleep(10)


def main():
    here = Path(__file__).resolve().parent
    logging.basicConfig(filename=here / "agente.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg = json.loads((here / "agente.json").read_text(encoding="utf-8"))
    a = Agente(cfg)
    if "--legato" in sys.argv:  # avviato dal file "AlisAI - Giada": vive solo finché la sua finestra è aperta
        a.legato = True
        a.app_aperta = False

        def nessuna_finestra():
            time.sleep(120)
            if not a.vista_app:
                a._forse_esci(0)
        threading.Thread(target=nessuna_finestra, daemon=True).start()
    a.run()


if __name__ == "__main__":
    sys.exit(main())
