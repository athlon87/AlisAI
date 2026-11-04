"""Modalità «nodo del cluster»: questo PC presta la sua potenza al server di AlisAI, quando e finché può.

Niente interfaccia, niente voce, niente microfono: solo un piccolo servizio che parte con Windows, si collega al server
(anche da Tailscale) con la stessa chiave di accesso e risponde alle richieste di calcolo del modello. Se qui si gioca,
si lavora o si è fuori orario, il nodo si dichiara «occupato» e il server usa altro. Riusa il motore di agente_gpu.

Configurazione in dati/nodo.json (la scrive il wizard, "Aiuto al server"):
  server, chiave, nome, modello, ollama_url
  limiti: pausa (bool) · orario ("08:00-23:00", vuoto = sempre) · inattivo_min (minuti senza mouse/tastiera, 0 = ignora)
          soglia_gpu (% d'uso oltre cui la scheda è considerata impegnata)
          usa ("auto" | "gpu" | "cpu": dove lavora il modello) · cpu_pct (quota di processore, 10-100)
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dati"
FILE = DATA / "nodo.json"
LIMITI_BASE = {"pausa": False, "orario": "", "inattivo_min": 0, "soglia_gpu": 20, "usa": "auto", "cpu_pct": 100}
log = logging.getLogger("nodo")


def normalizza_server(testo: str) -> str:
    """Indirizzo scritto a mano (nome Tailscale, IP, link) -> indirizzo WebSocket del server."""
    t = (testo or "").strip().rstrip("/")
    if not t:
        return ""
    if t.startswith(("ws://", "wss://")):
        base = t
    elif t.startswith(("http://", "https://")):
        base = ("wss://" if t.startswith("https://") else "ws://") + t.split("://", 1)[1]
    else:
        host = t.split("/")[0]
        if ":" in host:
            base = ("wss://" if host.endswith(":8443") else "ws://") + host
        elif host.endswith(".ts.net"):
            base = f"wss://{host}:8443"        # lo stesso «tailscale serve» che usa l'accesso da fuori di AlisAI
        else:
            base = f"ws://{host}:8765"
    return base if base.split("://", 1)[1].count("/") else base + "/ws"


def leggi() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    d["limiti"] = {**LIMITI_BASE, **(d.get("limiti") or {})}
    return d


def salva(d: dict):
    DATA.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def attivo() -> bool:
    return bool(leggi().get("attivo"))


def minuti_inattivo() -> float | None:
    """Minuti da quando qualcuno ha toccato mouse o tastiera (Windows)."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        class LII(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        i = LII()
        i.cbSize = ctypes.sizeof(LII)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
        return (ctypes.windll.kernel32.GetTickCount() - i.dwTime) / 60000.0
    except Exception:  # noqa: BLE001
        return None


def in_orario(orario: str, adesso: time.struct_time | None = None) -> bool:
    """«08:00-23:00» (anche a cavallo della mezzanotte, es. «22:00-07:00»); vuoto = sempre."""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", orario or "")
    if not m:
        return True
    a, b = int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])
    t = adesso or time.localtime()
    n = t.tm_hour * 60 + t.tm_min
    return a <= n < b if a <= b else (n >= a or n < b)


def motivo_chiuso(limiti: dict) -> str:
    """Perché il nodo ora NON offre la sua potenza (stringa vuota = può aiutare)."""
    if limiti.get("pausa"):
        return "in pausa"
    if not in_orario(str(limiti.get("orario", ""))):
        return "fuori orario"
    soglia = float(limiti.get("inattivo_min") or 0)
    if soglia:
        m = minuti_inattivo()
        if m is not None and m < soglia:
            return "PC in uso"
    return ""


# ---------------------------------------------------------------- installazione
def _cartella_avvio() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def _comando_avvio() -> tuple[str, str]:
    py = ROOT / "python" / "pythonw.exe"
    if not py.exists():
        py = Path(sys.executable.replace("python.exe", "pythonw.exe"))
    return str(py), "-m alisai.avvia --nodo"


def avvio_con_windows(on: bool) -> bool:
    if os.name != "nt":
        return False
    lnk = _cartella_avvio() / "AlisAI nodo.lnk"
    try:
        if not on:
            lnk.unlink(missing_ok=True)
            return True
        exe, args = _comando_avvio()
        ico = ROOT / "alisai" / "web" / "brand" / "alisai.ico"
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';"
              "$s.IconLocation='%s';$s.Description='AlisAI nodo';$s.WindowStyle=7;$s.Save()" % (lnk, exe, args, ROOT, ico))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=20, creationflags=0x08000000)
        return lnk.exists()
    except Exception:  # noqa: BLE001
        return False


def installa(d: dict) -> dict:
    """Salva la configurazione scritta nel wizard e fa partire il nodo con Windows. Restituisce {ok, msg}."""
    server = normalizza_server(str(d.get("server", "")))
    chiave = str(d.get("chiave", "")).strip()
    if not server or not chiave:
        return {"ok": False, "msg": "Servono l'indirizzo del server di AlisAI e la sua chiave di accesso."}
    lim = {**LIMITI_BASE, **{k: v for k, v in (d.get("limiti") or {}).items() if k in LIMITI_BASE}}
    lim["pausa"], lim["inattivo_min"] = bool(lim["pausa"]), max(0, min(240, int(lim["inattivo_min"] or 0)))
    lim["soglia_gpu"] = max(5, min(95, int(lim["soglia_gpu"] or 20)))
    lim["usa"] = lim["usa"] if lim["usa"] in ("auto", "gpu", "cpu") else "auto"
    lim["cpu_pct"] = max(10, min(100, int(lim["cpu_pct"] or 100)))
    if lim["orario"] and not re.fullmatch(r"\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\s*", str(lim["orario"])):
        return {"ok": False, "msg": "L'orario va scritto così: 08:00-23:00 (oppure lascialo vuoto per «sempre»)."}
    salva({"attivo": True, "server": server, "chiave": chiave, "nome": str(d.get("nome") or "").strip()[:40],
           "modello": str(d.get("modello") or "qwen3:8b").strip(), "ollama_url": "http://127.0.0.1:11434", "limiti": lim})
    ok = avvio_con_windows(True)
    return {"ok": True, "msg": "Fatto: questo PC aiuterà il server di AlisAI quando può." + ("" if ok else " (Non sono riuscita a farlo partire con Windows: avvialo a mano.)")}


def disinstalla() -> dict:
    d = leggi()
    d["attivo"] = False
    salva(d)
    avvio_con_windows(False)
    return {"ok": True, "msg": "Nodo disattivato."}


# ---------------------------------------------------------------- servizio
def _agente(c: dict):
    from alisai import agente_gpu

    class AgenteNodo(agente_gpu.Agente):
        """Come l'agente GPU, ma con i limiti scelti (pausa, orario, PC in uso) e senza finestra da seguire."""
        def status(self):
            s = super().status()
            perche = motivo_chiuso(leggi().get("limiti", LIMITI_BASE))
            if perche:
                agente_gpu.libera_vram(self.ollama)
                s.update({"ok": False, "occupato": True, "motivo": perche})
            return s

        def rpc(self, e):
            if e.get("method") == "ollama_chat" and motivo_chiuso(leggi().get("limiti", LIMITI_BASE)):
                self.send({"type": "rpc_result", "id": e["id"], "error": "nodo non disponibile ora"})
                return
            if e.get("method") == "ollama_chat":   # cosa può usare questo PC (scelto nel wizard): scheda video, processore, quanta parte del processore
                lim = leggi().get("limiti", LIMITI_BASE)
                opz = e.setdefault("params", {}).setdefault("options", {})
                if lim.get("usa") == "cpu":
                    opz["num_gpu"] = 0
                elif lim.get("usa") == "gpu":
                    opz["num_gpu"] = 999
                pct = int(lim.get("cpu_pct") or 100)
                if pct < 100:
                    opz["num_thread"] = max(1, int((os.cpu_count() or 4) * pct / 100))
            if e.get("method") in ("finestra",):
                self.send({"type": "rpc_result", "id": e["id"], "error": "non disponibile su un nodo"})
                return
            super().rpc(e)

    a = AgenteNodo({"server": c["server"], "token": c["chiave"], "nome": c.get("nome") or "", "modello": c.get("modello", "qwen3:8b"),
                    "ollama_url": c.get("ollama_url", "http://127.0.0.1:11434"), "soglia_uso_gpu": c["limiti"].get("soglia_gpu", 20)})
    return a


def esegui():
    """Avvia il nodo e l'icona vicino all'orologio (pausa, esci). Resta qui finché non si sceglie Esci."""
    logging.basicConfig(filename=DATA / "nodo.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    c = leggi()
    if not c.get("server") or not c.get("chiave"):
        return 1
    time.sleep(float(os.environ.get("ALISAI_NODO_ATTESA", "0") or 0))   # dopo l'installazione: lascia chiudere il servizio di prima
    try:
        from alisai import ollama_locale
        ollama_locale.avvia()
    except Exception:  # noqa: BLE001
        log.info("Ollama non partito", exc_info=True)
    fine = threading.Event()
    a = _agente(c)
    threading.Thread(target=a.run, daemon=True, name="nodo").start()

    if os.name == "nt":
        from alisai.vassoio import Vassoio

        def stato_testo():
            lim = leggi().get("limiti", LIMITI_BASE)
            perche = motivo_chiuso(lim)
            return f"AlisAI nodo: {perche or 'pronto ad aiutare'}"

        def pausa():
            d = leggi()
            d["limiti"] = {**LIMITI_BASE, **d.get("limiti", {})}
            d["limiti"]["pausa"] = not d["limiti"]["pausa"]
            salva(d)

        def esci():
            from alisai import agente_gpu, ollama_locale
            agente_gpu.libera_vram(a.ollama)
            ollama_locale.ferma()   # chiudendo il nodo non resta niente in memoria
            fine.set()

        v = Vassoio(0, None, None, None)
        v.voci = lambda: [(stato_testo(), None, None), None,
                          ("Metti in pausa il nodo", bool(leggi().get("limiti", {}).get("pausa")), pausa),
                          ("Disattiva il nodo e non farlo più partire", False, lambda: (disinstalla(), esci())),
                          None, ("Esci (chiude il nodo)", None, esci)]
        v.click = None
        v.tip = "AlisAI nodo: tasto destro per le opzioni"
        v.avvia()
        fine.wait()
        v.ferma()
    else:
        fine.wait()
    return 0


if __name__ == "__main__":
    sys.exit(esegui())
