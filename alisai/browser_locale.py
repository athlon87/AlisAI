"""Browser di Windows: quale è quello predefinito, quali ci sono, e come aprire AlisAI (finestra "app" o scheda normale)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# nome interno -> (nome da mostrare, file exe, basato su Chromium?)
NOTI = {
    "msedge": ("Microsoft Edge", "msedge.exe", True),
    "chrome": ("Google Chrome", "chrome.exe", True),
    "brave": ("Brave", "brave.exe", True),
    "vivaldi": ("Vivaldi", "vivaldi.exe", True),
    "opera": ("Opera", "opera.exe", True),
    "firefox": ("Firefox", "firefox.exe", False),
}


def _percorsi(exe: str) -> list[Path]:
    basi = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    rel = {"msedge.exe": [r"Microsoft\Edge\Application"], "chrome.exe": [r"Google\Chrome\Application"],
           "brave.exe": [r"BraveSoftware\Brave-Browser\Application"], "vivaldi.exe": [r"Vivaldi\Application"],
           "opera.exe": [r"Programs\Opera", r"Opera"], "firefox.exe": [r"Mozilla Firefox"]}.get(exe, [])
    return [Path(b) / r / exe for b in basi if b for r in rel]


def trova(nome: str) -> str:
    """Percorso dell'exe del browser indicato (o stringa vuota)."""
    if os.name != "nt":
        mac_app = {"chrome": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                   "brave": "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                   "msedge": "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                   "vivaldi": "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
                   "opera": "/Applications/Opera.app/Contents/MacOS/Opera",
                   "firefox": "/Applications/Firefox.app/Contents/MacOS/firefox"}.get(nome, "")
        if mac_app and Path(mac_app).exists():
            return mac_app
    exe = NOTI.get(nome, ("", nome if nome.endswith(".exe") else "", True))[1]
    if not exe:
        return ""
    p = shutil.which(exe)
    if p:
        return p
    for c in _percorsi(exe):
        if c.exists():
            return str(c)
    return ""


def installati() -> list[dict]:
    return [{"id": k, "nome": v[0]} for k, v in NOTI.items() if trova(k)]


def predefinito() -> str:
    """Nome interno del browser predefinito di Windows ("" se non si riesce a capirlo)."""
    if os.name != "nt":
        return ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k:
            progid = winreg.QueryValueEx(k, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\shell\open\command") as k:
            cmd = winreg.QueryValueEx(k, "")[0].lower()
        for nome, (_, exe, _) in NOTI.items():
            if exe in cmd:
                return nome
    except OSError:
        pass
    return ""


def apri(url: str, preferito: str = "predefinito", finestra_app: bool = True) -> str:
    """Apre l'indirizzo nel browser scelto. Ritorna il nome del browser usato."""
    nome = preferito if preferito and preferito != "predefinito" else (predefinito() or "")
    exe = trova(nome) if nome else ""
    if not exe:   # niente di riconosciuto: il browser predefinito di sistema
        import webbrowser
        webbrowser.open(url)
        return "predefinito"
    chromium = NOTI.get(nome, ("", "", True))[2]
    if chromium and finestra_app:   # finestra senza barra del browser, come un'app
        args = [exe, f"--app={url}", "--window-size=1280,860"]
        if (ROOT / "python" / "python.exe").exists():   # versione portatile: il profilo (tema, scelte, permessi) sta nella cartella di AlisAI
            args += [f"--user-data-dir={ROOT / 'dati' / 'browser'}", "--no-first-run", "--no-default-browser-check"]
        subprocess.Popen(args)
    elif nome == "firefox":
        subprocess.Popen([exe, "-new-window", url])
    else:
        subprocess.Popen([exe, url])
    return nome
