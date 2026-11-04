"""Avvio di AlisAI (versione per un solo PC): python -m alisai.avvia

Fa da "custode": avvia Ollama se serve, lancia il server, apre la finestra dell'app quando è pronto e lo
rilancia da solo quando chiede un riavvio (configurazione finita, risveglio dal sonno) o se si ferma per un errore.
"""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
os.environ.setdefault("ALISAI_CONFIG", str(ROOT / "config.yaml"))
os.environ["ALISAI_SUPERVISORE"] = "1"
sys.path.insert(0, str(ROOT))


def dire(testo: str):
    print(testo, flush=True)


def porta() -> int:
    try:
        m = re.search(r"porta:\s*(\d+)", Path(os.environ["ALISAI_CONFIG"]).read_text(encoding="utf-8"))
        return int(m.group(1)) if m else 8765
    except OSError:
        return 8765


def pronto(p: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", p), timeout=1):
            return True
    except OSError:
        return False


def impostazioni_avvio() -> dict:
    """Scelte su come aprire AlisAI (config.yaml + scelte della procedura guidata)."""
    import yaml
    out = {}
    for f in (Path(os.environ["ALISAI_CONFIG"]), ROOT / "dati" / "config_utente.yaml"):
        try:
            out.update((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("avvio", {}) or {})
        except (OSError, ValueError):
            pass
    return out


def apri_finestra(p: int):
    """Apre AlisAI nel browser scelto (di base quello predefinito di Windows) come finestra "app" senza barra del browser."""
    from alisai import browser_locale
    a = impostazioni_avvio()
    usato = browser_locale.apri(f"http://127.0.0.1:{p}/", str(a.get("browser", "predefinito")), bool(a.get("finestra_app", True)))
    dire(f"  Aperta nel browser: {usato}")

def senza_selezione():
    """Windows: cliccando dentro la finestra nera la «selezione» mette in pausa il programma (e il server, quando prova a scrivere) finché non premi Invio: la si spegne."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = ctypes.c_void_p
        h = k.GetStdHandle(-10)   # ingresso della console
        m = ctypes.c_uint32()
        if k.GetConsoleMode(ctypes.c_void_p(h), ctypes.byref(m)):
            k.SetConsoleMode(ctypes.c_void_p(h), (m.value & ~0x40) | 0x80)   # QuickEdit spento, modalità estesa accesa
    except Exception:  # noqa: BLE001
        pass


def collegamento():
    """Versione portatile: crea nella cartella di AlisAI il collegamento «AlisAI» con la sua icona (non sul Desktop)."""
    ico, avvia, lnk = ROOT / "alisai" / "web" / "brand" / "alisai.ico", ROOT / "AVVIA.cmd", ROOT / "AlisAI.lnk"
    if os.name != "nt" or lnk.exists() or not avvia.exists() or not ico.exists() or not (ROOT / "python" / "python.exe").exists():
        return
    try:
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');$s.TargetPath='%s';$s.WorkingDirectory='%s';"
              "$s.IconLocation='%s';$s.Description='AlisAI';$s.Save()" % (lnk, avvia, ROOT, ico))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=20)
    except Exception:  # noqa: BLE001
        pass


def main():
    senza_selezione()
    from alisai import nodo
    if "--nodo" in sys.argv or (nodo.attivo() and "--completo" not in sys.argv):
        sys.exit(nodo.esegui())   # PC installato come «nodo del cluster»: niente interfaccia né voce, solo il servizio che aiuta il server
    collegamento()
    senza_finestra = "--senza-finestra" in sys.argv
    p = porta()
    from alisai import console
    dire(console.intestazione())
    if pronto(p):
        dire("  AlisAI è già in esecuzione: apro la finestra.")
        if not senza_finestra:
            apri_finestra(p)
        return
    from alisai import ollama_locale
    dire("  Controllo il motore del cervello (Ollama)…")
    if not ollama_locale.avvia():
        dire("  ! Ollama non è installato o non parte. AlisAI si apre lo stesso e ti dirà cosa fare.")
    finestra_aperta = False
    crash = []
    stato = {"proc": None, "chiudi": False}

    def termina(riavvio: bool):
        stato["chiudi"] = not riavvio
        pr = stato["proc"]
        if pr and pr.poll() is None:
            if riavvio:   # lo stesso riavvio che chiede il servizio: il custode lo rilancia
                try:
                    import urllib.request
                    t = (ROOT / "dati" / "token.txt").read_text(encoding="utf-8").strip()
                    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{p}/api/riavvia?token={t}&admin={t}", method="POST"), timeout=5)
                    return
                except Exception:  # noqa: BLE001
                    pass
            pr.terminate()

    vassoio = None
    if os.name == "nt" and "--senza-icona" not in sys.argv:
        try:
            from alisai.vassoio import Vassoio
            vassoio = Vassoio(p, lambda: apri_finestra(p), lambda: termina(True), lambda: termina(False))
            vassoio.avvia()
        except Exception:  # noqa: BLE001
            vassoio = None
    while True:
        dire("  Avvio il servizio…")
        proc = subprocess.Popen([sys.executable, "-m", "alisai.server"], cwd=str(ROOT))
        stato["proc"] = proc
        t0 = time.time()
        while proc.poll() is None and not pronto(p):
            time.sleep(0.5)
            if time.time() - t0 > 120:
                break
        if proc.poll() is None and not finestra_aperta and not senza_finestra:
            dire("  Apro la finestra di AlisAI.")
            apri_finestra(p)
            finestra_aperta = True
        try:
            codice = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            ollama_locale.ferma()
            return
        if stato["chiudi"]:   # «Esci» dall'icona: chiude tutto, niente resta in ascolto né in memoria
            ollama_locale.ferma()
            if vassoio:
                vassoio.ferma()
            return
        if codice == 3:
            dire("  Riavvio del servizio richiesto…")
            ollama_locale.avvia()
            continue
        if codice == 0:
            ollama_locale.ferma()   # chiudendo AlisAI si chiude anche il suo Ollama: niente resta in memoria
            if vassoio:
                vassoio.ferma()
            return
        crash = [t for t in crash if time.time() - t < 60] + [time.time()]
        if len(crash) > 4:
            dire("  ! Il servizio continua a fermarsi. Guarda dati\\alisai.log e riprova (o chiedi aiuto).")
            input("  Premi Invio per chiudere…")
            return
        dire(f"  Il servizio si è fermato (codice {codice}): lo riavvio.")
        time.sleep(2)


if __name__ == "__main__":
    main()
