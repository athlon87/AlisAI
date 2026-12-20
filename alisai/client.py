"""Client del PC: postazione vocale + HUD collegata al server di casa.

Il PC si collega al server (connessione in uscita, nessuna porta da aprire) e:
- inoltra al server ciò che dici o scrivi;
- presta al server la 4070 Ti (Ollama e Whisper grande) e i comandi del PC (app, volume, ...);
- legge ad alta voce risposte, avvisi e promemoria.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import queue
import socket
import threading
import time
import uuid
from urllib.parse import urlparse

import numpy as np

from alisai.agente_gpu import GpuWatch, libera_vram, ollama_caricati
from alisai.app import YES, VoiceMixin, _chime
from alisai.brain import OllamaHTTP
from alisai.tools import PC_MODULES, REGISTRY, load_core_tools

log = logging.getLogger("client")


def server_url(cfg) -> str:
    return cfg.get_path("server.url", "ws://127.0.0.1:8765/ws")


def server_reachable(cfg, timeout=3.0) -> bool:
    u = urlparse(server_url(cfg))
    try:
        with socket.create_connection((u.hostname, u.port or (443 if u.scheme == "wss" else 80)), timeout):
            return True
    except OSError:
        return False


_CPU_NOME_CACHE: str | None = None
_CPU_TEMP_CACHE: list = [0.0, None, False]


def _nome_cpu_pc() -> str:
    global _CPU_NOME_CACHE
    if _CPU_NOME_CACHE is not None:
        return _CPU_NOME_CACHE
    nome = ""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                nome = str(winreg.QueryValueEx(k, "ProcessorNameString")[0] or "").strip()
        except Exception:  # noqa: BLE001
            pass
    if not nome:
        import platform
        nome = (platform.processor() or "CPU").strip()
    import re
    nome = re.sub(r"\s+", " ", nome.replace("(R)", "").replace("(TM)", "").replace("CPU ", "").replace("Processor", "")).strip()
    _CPU_NOME_CACHE = nome[:44]
    return _CPU_NOME_CACHE


def _aggiorna_temp_cpu_bg():
    val: int | None = None
    try:
        import psutil
        if hasattr(psutil, "sensors_temperatures"):
            st = psutil.sensors_temperatures() or {}
            for entries in st.values():
                for e in entries:
                    if e.current and 15 <= e.current <= 115:
                        val = max(val or 0, round(e.current))
    except Exception:  # noqa: BLE001
        pass
    if val is None and os.name == "nt":
        try:
            import subprocess
            ps = ("$t=$null;"
                  "foreach($ns in 'root\\LibreHardwareMonitor','root\\OpenHardwareMonitor'){"
                  "if(!$t){$s=Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction SilentlyContinue|?{$_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU|Package|Core|Tctl|Tdie'};"
                  "if($s){$t=($s|Measure-Object Value -Maximum).Maximum}}};"
                  "if(!$t){$z=Get-CimInstance -Namespace root\\wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue;"
                  "if($z){$c=($z|%{($_.CurrentTemperature/10)-273.15}|?{$_ -ge 20 -and $_ -le 115}|Measure-Object -Maximum).Maximum;if($c){$t=$c}}};"
                  "if($t){[int][math]::Round($t)}")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=4, creationflags=0x08000000)
            s = r.stdout.strip()
            if s.isdigit() and 15 <= int(s) <= 115:
                val = int(s)
        except Exception:  # noqa: BLE001
            pass
    # Se non c'è un sensore WMI attivo, ricontrolla solo ogni 120s invece che ogni 10s
    _CPU_TEMP_CACHE[0] = time.time() + (0 if val is not None else 110)
    _CPU_TEMP_CACHE[1] = val
    _CPU_TEMP_CACHE[2] = False


def _temp_cpu_pc() -> int | None:
    now = time.time()
    if now - _CPU_TEMP_CACHE[0] >= 10 and not _CPU_TEMP_CACHE[2]:
        _CPU_TEMP_CACHE[2] = True
        threading.Thread(target=_aggiorna_temp_cpu_bg, daemon=True).start()
    return _CPU_TEMP_CACHE[1]


try:
    import psutil as _ps_init
    _ps_init.cpu_percent(interval=None, percpu=True)
except Exception:  # noqa: BLE001
    pass


def _cpu_pc() -> dict:
    try:
        import psutil
        per_core = psutil.cpu_percent(interval=None, percpu=True) or []
        uso = round(sum(per_core) / len(per_core)) if per_core else round(psutil.cpu_percent(interval=None))
        core_max = round(max(per_core)) if per_core else uso
        vm = psutil.virtual_memory()
        f = psutil.cpu_freq()
        ghz = round((f.current / 1000 if f.current > 50 else f.current), 2) if f and f.current else None
        d = {
            "uso": uso,
            "core_max": core_max,
            "core": [round(x) for x in per_core],   # ogni singolo core, per il pannello
            "core_fisici": psutil.cpu_count(logical=False) or psutil.cpu_count() or 1,
            "thread": psutil.cpu_count(logical=True) or 1,
            "freq_ghz": ghz,
            "cpu_nome": _nome_cpu_pc(),
            "ram": round(vm.percent),
            "ram_usata_gb": round((vm.total - vm.available) / 2**30, 1),
            "ram_tot_gb": round(vm.total / 2**30),
        }
        tc = _temp_cpu_pc()
        if tc is not None:
            d["temp"] = tc
        return d
    except Exception:  # noqa: BLE001
        return {}


class ClientApp(VoiceMixin):
    greeting = "Collegato al server di casa."

    def __init__(self, cfg, use_voice=True, emit=None):
        self.cfg = cfg
        self.emit_cb = emit or (lambda evt: None)
        load_core_tools(PC_MODULES)
        REGISTRY.context.update(cfg=cfg, app=self)
        b = cfg.get("cervello", {})
        self.ollama = OllamaHTTP("PC", b.get("ollama_url", "http://localhost:11434"),
                                 b.get("ollama_modello", "qwen3:8b"), bool(b.get("ollama_ragionamento", True)))
        # se giochi/streammi la 4070 Ti è "occupata": AlisAI usa le altre schede di casa
        self.gpu = GpuWatch(int(b.get("soglia_uso_gpu", 20)))
        self.gpu.ollama_url = self.ollama.url
        self.voice = None
        self.voice_wanted = use_voice and cfg.get_path("voce.attiva", True)
        self.voice_enabled = threading.Event()
        self.stop = threading.Event()
        self.ws = None
        self.connected = threading.Event()
        self._send_lock = threading.Lock()
        self._inbox: queue.Queue[str] = queue.Queue()
        self._tts_wait: dict[str, list] = {}
        self._ollama_proc = None
        self._app_aperta = True
        self.vista_app = False
        self.esci_senza_app = False  # True quando avviato dal file di avvio: vive solo con la finestra aperta
        self._pending: dict[str, tuple[threading.Event, str]] = {}
        self._confirm_id = None
        self.console_confirm = emit is None

    # ---------------------------------------------------------------- avvio
    def start(self):
        threading.Thread(target=self._dispatch_loop, daemon=True, name="dispatch").start()
        threading.Thread(target=self._ws_loop, daemon=True, name="ws").start()
        threading.Thread(target=self._status_loop, daemon=True, name="stato").start()
        if self.voice_wanted:
            threading.Thread(target=self._voice_boot, daemon=True, name="voce").start()
        else:
            self.state("idle", "pronto (solo testo)")

    def shutdown(self):
        self.stop.set()
        if self.ws:
            self.ws.close()
        if self.voice:
            self.voice.close()

    # ---------------------------------------------------------------- connessione
    def _ws_loop(self):
        import websocket
        token = os.environ.get("ALISAI_TOKEN", "")
        url = f"{server_url(self.cfg)}?token={token}"
        while not self.stop.is_set():
            self.ws = websocket.WebSocketApp(url, on_open=self._on_open, on_message=self._on_message,
                                             on_close=self._on_close, on_error=lambda ws, e: log.debug("ws: %s", e))
            self.ws.run_forever(ping_interval=20, ping_timeout=10)
            self.connected.clear()
            self.stop.wait(3)

    def _on_open(self, ws):
        specs = [{"name": t.name, "description": t.description, "schema": t.schema, "dangerous": t.dangerous}
                 for t in REGISTRY.tools.values()]
        self._send({"type": "hello", "kind": "pc", "name": socket.gethostname(), "tools": specs,
                    "ollama": self._ollama_status(), "stt": self.voice is not None})
        self.connected.set()
        self.emit("message", role="system", text="Collegato al server di casa.")
        log.info("collegato al server")

    def _on_close(self, ws, code, reason):
        if self.connected.is_set():
            self.emit("message", role="system", text="Connessione al server persa, riprovo…")
        if code == 4401:
            self.emit("message", role="system", text="Token rifiutato dal server: controlla ALISAI_TOKEN nel file .env.")
        self.connected.clear()
        for ev, _ in self._pending.values():
            ev.set()

    def _send(self, msg: dict):
        with self._send_lock:
            if self.ws and self.connected.is_set() or msg.get("type") == "hello":
                self.ws.send(json.dumps(msg))

    def state(self, s, detail=""):
        """Oltre che localmente, gli stati del microfono (ascolto, risposta) vanno alla finestra dell'app via server."""
        super().state(s, detail)
        if s in ("listening", "speaking", "idle") and self.connected.is_set():
            try:
                self._send({"type": "pcstate", "state": s, "detail": detail})
            except Exception:  # noqa: BLE001
                pass

    # ---------------------------------------------------------------- risorse elastiche
    def _ollama_exe(self):
        from pathlib import Path
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        return str(p) if p.exists() else None

    def _avvia_ollama(self):
        """Avvia Ollama sul PC se è spento (dopo un riavvio, per esempio) e aspetta che risponda."""
        if self.ollama.available():
            return
        exe = self._ollama_exe()
        if not exe:
            raise RuntimeError("Ollama non è installato sul PC")
        import subprocess
        if self._ollama_proc is None or self._ollama_proc.poll() is not None:
            self._ollama_proc = subprocess.Popen([exe, "serve"], creationflags=0x08000000)
            log.info("Ollama avviato su richiesta")
        for _ in range(40):
            self.ollama._ok = (0.0, False)
            if self.ollama.available():
                return
            time.sleep(0.5)
        raise RuntimeError("Ollama non è partito")

    def _presenza(self, aperta: bool):
        """Se il programma è legato alla finestra: chiusa la finestra (per 20 s) libera tutto ed esce."""
        self._app_aperta = aperta
        self.vista_app = self.vista_app or aperta
        if aperta or not self.esci_senza_app:
            return

        def forse_esci():
            time.sleep(90)   # tempo per riconnettersi se il server si è riavviato
            while not self._app_aperta:
                if time.time() >= getattr(self, "_ascolto_fino", 0) or not getattr(self, "_hey", True):   # «Ascolta Hey Alisa anche con la finestra chiusa» spento (o il server non lo rinnova più)
                    log.info("finestra dell'app chiusa: libero la GPU e mi spengo")
                    self.chiudi_tutto()
                    return
                libera_vram(self.ollama.url)   # resta in ascolto della parola di attivazione, ma la scheda video torna libera
                time.sleep(30)
        threading.Thread(target=forse_esci, daemon=True).start()

    def chiudi_tutto(self):
        try:
            libera_vram(self.ollama.url)
            if self._ollama_proc is not None:
                self._ollama_proc.terminate()
            if self.voice:
                self.voice.close()
        finally:
            os._exit(0)

    def _ascolto(self):
        """Il microfono del PC ascolta solo se non dorme, non è silenziato (tasto MUTO) e il bot Discord non sta già rispondendo."""
        if getattr(self, "_sonno", False) or getattr(self, "_muto_utente", False) or getattr(self, "_muto_discord", False) or not getattr(self, "_hey", True):
            self.voice_enabled.clear()
        else:
            self.voice_enabled.set()

    def _ollama_status(self):
        # il server dice «sono in una stanza vocale Discord con te» (rinnovato ogni minuto): per quel tempo la scheda resta disponibile
        # anche con condivisione schermo o gioco in corso (se l'hai scelto in Impostazioni → Discord)
        in_discord = time.time() < getattr(self, "_discord_fino", 0)
        # in stanza vocale risponde il bot: l'ascolto del microfono del PC si ferma, altrimenti la stessa frase avrebbe due risposte
        if in_discord != getattr(self, "_muto_discord", False):
            self._muto_discord = in_discord
            self._ascolto()
        forza = time.time() < getattr(self, "_gpu_fino", 0)   # scelta dell'utente: la scheda lavora per AlisAI anche con gioco o schermo condiviso
        busy = (self.gpu.busy() and not in_discord and not forza) or getattr(self, "_sonno", False)
        if busy:  # stai giocando: il modello di AlisAI esce subito dalla VRAM della 4070 Ti
            libera_vram(self.ollama.url)
        pronta = self.ollama.available() or bool(self._ollama_exe())  # spento ma avviabile = disponibile
        return {"model": self.ollama.model, "think": self.ollama.think, "ok": pronta and not busy,
                "occupato": busy, "caricati": ollama_caricati(self.ollama.url), "cpu": _cpu_pc(), **self.gpu.info}

    def _status_loop(self):
        while not self.stop.wait(2 if self.gpu.serving else 3):  # dati in tempo reale per il pannello HUD dell'app
            if self.connected.is_set():
                try:
                    self._send({"type": "status", "ollama": self._ollama_status(), "stt": self.voice is not None})
                except Exception:  # noqa: BLE001
                    pass

    # ---------------------------------------------------------------- messaggi dal server
    def _on_message(self, ws, raw):
        # il thread del websocket deve restare libero per rispondere ai ping del server: se si blocca
        # (es. mentre AlisAI parla) il server chiude la connessione. Il lavoro vero lo fa _dispatch_loop.
        if '"saluto_dati"' in raw[:40]:   # la frase con i numeri veri, composta dal server
            e = json.loads(raw)
            slot = self._tts_wait.get(e.get("id"))
            if slot:
                slot[1] = e
                slot[0].set()
            return
        if '"tts_wav"' in raw[:40]:  # audio della voce del server: va consegnato subito a chi lo aspetta
            e = json.loads(raw)
            slot = self._tts_wait.get(e.get("id"))
            if slot:
                slot[1] = e
                slot[0].set()
            return
        self._inbox.put(raw)

    def _frase_dati(self) -> str:
        """Il server compone la frase del saluto con i numeri veri (il PC non ha i database)."""
        if not self.connected.is_set():
            return ""
        rid = uuid.uuid4().hex
        slot = [threading.Event(), None]
        self._tts_wait[rid] = slot
        try:
            self._send({"type": "saluto_dati", "id": rid})
            return str((slot[1] or {}).get("frase", "")) if slot[0].wait(8) else ""
        finally:
            self._tts_wait.pop(rid, None)

    def _remote_tts(self, testo: str, tono_da: str | None = None) -> bytes:
        """Voce del server (Kokoro sullo Xeon): così PC, telefono e app hanno la stessa voce."""
        if not self.connected.is_set():
            raise RuntimeError("server non collegato")
        rid = uuid.uuid4().hex
        slot = [threading.Event(), None]
        self._tts_wait[rid] = slot
        try:
            self._send({"type": "tts", "id": rid, "testo": testo, **({"tono_da": tono_da[:1500]} if tono_da else {})})
            if not slot[0].wait(20) or not slot[1].get("audio"):
                raise RuntimeError("voce del server non arrivata")
            return base64.b64decode(slot[1]["audio"])
        finally:
            self._tts_wait.pop(rid, None)

    def _dispatch_loop(self):
        while not self.stop.is_set():
            try:
                raw = self._inbox.get(timeout=1)
            except queue.Empty:
                continue
            try:
                self._handle(json.loads(raw))
            except Exception:  # noqa: BLE001
                log.exception("messaggio dal server")

    def _handle(self, e: dict):
        t = e.get("type")
        if t == "rpc":
            threading.Thread(target=self._rpc, args=(e,), daemon=True).start()
        elif t in ("state", "info", "pending", "confirm_close"):
            self.emit_cb(e)
        elif t == "message":
            self.emit("message", role=e["role"], text=e["text"])
            slot = self._pending.get(e.get("rid") or "")
            if slot and e.get("final"):
                if e.get("speak") and self.voice:
                    self.say(e["text"])
                slot[0].set()
        elif t in ("alert", "reminder"):
            text = e["text"] if t == "alert" else f"Promemoria: {e['text']}"
            self.emit("message", role="alisai", text=("⚠ " if t == "alert" else "⏰ ") + text)
            self.emit("notify", text=text)
            if self.voice and t == "reminder":  # ad alta voce solo i promemoria: gli avvisi restano scritti nell'app
                threading.Thread(target=self._announce, args=(text,), daemon=True).start()
        elif t == "presenza":  # il server dice se la finestra dell'app di questa persona è aperta
            self._presenza(bool(e.get("app_aperta")))
        elif t == "sonno":   # tasto ⏻: niente ascolto e scheda libera finché dorme
            self._sonno = bool(e.get("on"))
            if self._sonno:
                libera_vram(self.ollama.url)
            self._ascolto()
        elif t == "hey":   # tasto HEY ALISA dell'app: il programma sul PC risponde (o no) alla parola di attivazione
            self._hey = bool(e.get("on"))
            self._ascolto()
        elif t == "muto":   # tasto MUTO dell'app: il microfono del PC smette di ascoltare (o riprende)
            self._muto_utente = bool(e.get("on"))
            self._ascolto()
        elif t == "pc":
            pass
        elif t == "confirm":
            self._confirm_id = e["id"]
            threading.Thread(target=self._confirm, args=(e,), daemon=True).start()

    def _announce(self, text):
        _chime(2)
        self.say(text)
        self.state("idle", "in ascolto della parola di attivazione" if self.voice_enabled.is_set() else "")

    def _confirm(self, e):
        source = next((src for ev, src in self._pending.values() if not ev.is_set()), "testo")
        if source == "voce" and self.voice:
            self.say(e["prompt"] + " Confermi?")
            self.state("listening", "sì o no?")
            ans = self.voice.listen()
            self.emit("message", role="user", text=ans or "(nessuna risposta)")
            self.answer_confirm(bool(YES.search(ans or "")))
        elif self.console_confirm:
            try:
                self.answer_confirm(input(f"\n⚠  {e['prompt']} [s/N] ").strip().lower().startswith("s"))
            except EOFError:
                self.answer_confirm(False)
        else:
            self.emit("confirm", prompt=e["prompt"])

    def answer_confirm(self, ok: bool):
        if self._confirm_id:
            self._send({"type": "confirm", "id": self._confirm_id, "ok": bool(ok)})
            self._confirm_id = None

    def _rpc(self, e):
        method, params = e["method"], e.get("params", {})
        try:
            if method == "tool":
                out, err = REGISTRY.call(params["name"], params.get("args", {}), confirmed=True)
                result = {"text": out, "is_error": err}
            elif method == "ollama_chat":
                self.state("thinking", "la 4070 Ti sta pensando")
                self._avvia_ollama()  # Ollama parte solo quando serve davvero
                with self.gpu.serve():
                    result = self.ollama.chat(params)
                try:
                    self._send({"type": "status", "ollama": self._ollama_status(), "stt": self.voice is not None})
                except Exception:  # noqa: BLE001
                    pass
            elif method == "ollama_op":   # pagina Impostazioni → Modelli: elenco, scarico, rimozione e prova di velocità sull'Ollama di questo PC
                from alisai import ollama_locale
                if params.get("op") in ("pull_start", "bench"):
                    self._avvia_ollama()
                result = ollama_locale.op(self.ollama.url, params["op"], params.get("p") or {})
            elif method == "scheda_pc":   # il server rinnova ogni minuto «usa sempre la scheda» (scade da sola dopo 3 minuti)
                self._gpu_fino = time.time() + 180 if params.get("attiva") else 0
                self._ascolto_fino = time.time() + 180 if params.get("ascolto_sempre") else 0
                if "hey" in params and bool(params["hey"]) != getattr(self, "_hey", True):
                    self._hey = bool(params["hey"])
                    self._ascolto()   # «Hey Alisa» anche con la finestra chiusa (scelta in Impostazioni → Voce)
                self._send({"type": "status", "ollama": self._ollama_status(), "stt": self.voice is not None})
                result = {"ok": True}
            elif method == "discord_voce":
                self._discord_fino = time.time() + 180 if params.get("attiva") else 0   # scade da sola se il server sparisce
                self._send({"type": "status", "ollama": self._ollama_status(), "stt": self.voice is not None})
                result = {"ok": True}
            elif method == "finestra":
                from alisai.agente_gpu import gestisci_finestra
                result = gestisci_finestra(self.cfg.get("nome_utente", ""), params)
            elif method == "stt":
                if not self.voice:
                    raise RuntimeError("voce non attiva sul PC")
                audio = np.frombuffer(base64.b64decode(params["audio"]), dtype=np.float32)
                result = {"text": self.voice.transcribe(audio)}
            else:
                raise ValueError(f"metodo sconosciuto: {method}")
            self._send({"type": "rpc_result", "id": e["id"], "result": result})
        except Exception as ex:  # noqa: BLE001
            log.exception("rpc %s", method)
            self._send({"type": "rpc_result", "id": e["id"], "error": str(ex)})

    # ---------------------------------------------------------------- richieste
    def submit(self, text: str, source="testo") -> threading.Event:
        done = threading.Event()
        text = text.strip()
        if not text:
            done.set()
            return done
        if not self.connected.is_set():
            self.emit("message", role="system", text="Il server non è raggiungibile in questo momento.")
            done.set()
            return done
        rid = uuid.uuid4().hex
        self._pending[rid] = (done, source)
        self._send({"type": "text", "text": text, "speak": source == "voce", "rid": rid})

        def cleanup():
            done.wait(300)
            self._pending.pop(rid, None)
            if self.voice and self.voice_enabled.is_set():
                self.state("idle", "in ascolto della parola di attivazione")

        threading.Thread(target=cleanup, daemon=True).start()
        return done
