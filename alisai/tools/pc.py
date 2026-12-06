"""Controllo del PC Windows."""
from __future__ import annotations

import ctypes
import difflib
import os
import subprocess
import time
import webbrowser
from datetime import datetime
from pathlib import Path

import psutil

from alisai.tools import tool

HOME = Path.home()
PROGRAMMA = Path(__file__).resolve().parents[2]   # la cartella di AlisAI su questo PC: il punto di partenza quando non si dice dove

# Nomi comuni → comando
ALIAS = {
    "browser": "https://www.google.com", "chrome": "chrome", "edge": "msedge", "firefox": "firefox",
    "calcolatrice": "calc", "blocco note": "notepad", "notepad": "notepad", "paint": "mspaint",
    "esplora risorse": "explorer", "explorer": "explorer", "file": "explorer",
    "impostazioni": "ms-settings:", "task manager": "taskmgr", "gestione attività": "taskmgr",
    "terminale": "wt", "prompt dei comandi": "cmd", "powershell": "powershell",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook",
    "spotify": "spotify:", "discord": "discord:", "steam": "steam:", "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com", "whatsapp": "whatsapp:",
}


def _start_menu_shortcuts():
    dirs = [Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
            Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
            HOME / "Desktop"]
    found = {}
    for d in dirs:
        if d.exists():
            for p in d.rglob("*"):
                if p.suffix.lower() in (".lnk", ".url", ".appref-ms"):
                    found.setdefault(p.stem.lower(), p)
    return found


@tool("Apre un'applicazione, un programma o un gioco installato sul PC.",
      nome="Nome dell'app, es. 'spotify', 'calcolatrice', 'visual studio code'")
def apri_app(nome: str) -> str:
    key = nome.lower().strip()
    if key in ALIAS:
        os.startfile(ALIAS[key])
        return f"Aperto {nome}."
    shortcuts = _start_menu_shortcuts()
    match = difflib.get_close_matches(key, shortcuts.keys(), n=1, cutoff=0.5)
    if not match:
        match = [k for k in shortcuts if key in k][:1]
    if match:
        os.startfile(shortcuts[match[0]])
        return f"Aperto «{shortcuts[match[0]].stem}»."
    if any(c in nome for c in '"&|<>^%' + chr(13) + chr(10)) or Path(nome).suffix.lower() in _ESEGUIBILI:
        return "Nome non valido: indica solo il nome di un'app installata."   # niente shell: un testo letto altrove non puo' farsi eseguire
    try:
        os.startfile(nome)
        return f"Ho provato ad avviare «{nome}»."
    except OSError as e:
        return f"Non trovo l'app «{nome}»: {e}"


@tool("Chiude un programma in esecuzione.", dangerous=True, nome="Nome del programma, es. 'chrome'")
def chiudi_app(nome: str) -> str:
    key = nome.lower().replace(".exe", "")
    killed = set()
    for p in psutil.process_iter(["name"]):
        n = (p.info["name"] or "").lower()
        if key in n.replace(".exe", ""):
            try:
                p.terminate()
                killed.add(p.info["name"])
            except psutil.Error:
                pass
    return f"Chiusi: {', '.join(killed)}" if killed else f"Nessun processo trovato per «{nome}»."


@tool("Apre un sito web o una ricerca nel browser.", url="URL completo, oppure testo da cercare su Google")
def apri_sito(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = url if "." in url and " " not in url else "https://www.google.com/search?q=" + url.replace(" ", "+")
        if not url.startswith("http"):
            url = "https://" + url
    webbrowser.open(url)
    return f"Aperto {url}"


def _endpoint_volume():
    from pycaw.pycaw import AudioUtilities
    dev = AudioUtilities.GetSpeakers()
    if hasattr(dev, "EndpointVolume"):
        return dev.EndpointVolume
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume
    iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return iface.QueryInterface(IAudioEndpointVolume)


@tool("Imposta o legge il volume del PC.",
      livello="Volume 0-100. Usa -1 per leggere il volume attuale.",
      muto="'si' per silenziare, 'no' per riattivare, vuoto per non cambiare")
def volume(livello: int = -1, muto: str = "") -> str:
    vol = _endpoint_volume()
    if muto:
        vol.SetMute(1 if muto.lower().startswith("s") else 0, None)
    if 0 <= livello <= 100:
        vol.SetMasterVolumeLevelScalar(livello / 100, None)
    return f"Volume {round(vol.GetMasterVolumeLevelScalar() * 100)}%{' (muto)' if vol.GetMute() else ''}"


_VK = {"play": 0xB3, "pausa": 0xB3, "avanti": 0xB0, "indietro": 0xB1, "stop": 0xB2}


@tool("Controlla la riproduzione multimediale (musica/video).", azione="play | pausa | avanti | indietro | stop")
def media(azione: str) -> str:
    vk = _VK.get(azione.lower())
    if vk is None:
        return "Azione sconosciuta."
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return f"Fatto: {azione}."


@tool("Cattura uno screenshot dello schermo e lo salva in Immagini/AlisAI.")
def screenshot() -> str:
    from PIL import ImageGrab
    folder = HOME / "Pictures" / "AlisAI"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"
    ImageGrab.grab(all_screens=True).save(path)
    return f"Screenshot salvato in {path}"


_FILE_VIETATI = {".env", "token.txt", "id_rsa", "id_ed25519", "credentials.json", "config_utente.yaml", "account.json", "login data", "cookies", "web data"}
# programmi e script: mai aperti da uno strumento senza conferma (un testo letto sul web potrebbe chiederlo)
_ESEGUIBILI = {".exe", ".bat", ".cmd", ".com", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta", ".msi", ".msp", ".scr", ".lnk", ".reg", ".jar", ".cpl", ".pif", ".py", ".pyw", ".sh"}
_DIR_SKIP = {"appdata", "node_modules", ".git", "$recycle.bin", ".venv", "venv", "__pycache__", "dati", "browser", "modelli_ollama", "strumenti", "build", "dist", "intermediates", "gradle"}


def _percorso_sicuro(p: Path) -> bool:
    nome = p.name.lower()
    if nome in _FILE_VIETATI or nome.startswith((".env", "token", "id_rsa", "id_ed25519")) or nome.endswith((".pem", ".key", ".pfx", ".kdbx", ".ppk")) or ".ssh" in {x.lower() for x in p.parts}:   # niente chiavi: tutta la cartella .ssh
        return False
    parti = {x.lower() for x in p.parts}
    if ".ssh" in parti:
        return False
    return True


@tool("Cerca file o cartelle per nome sul PC (es. in una cartella di progetto o nella cartella utente).",
      nome="Parte del nome da cercare (vuoto = elenca i file principali)", cartella="Cartella di partenza, es. 'C:\\Progetti' (vuoto = cartella utente)")
def cerca_file_pc(nome: str = "", cartella: str = "") -> str:
    root = Path(cartella) if cartella else HOME
    if not root.exists():
        return f"La cartella «{root}» non esiste sul PC."
    key, results, t0 = (nome or "").lower().strip(), [], time.time()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in _DIR_SKIP and not d.startswith(".")]
        for n in dirnames + filenames:
            if not key or key in n.lower():
                full = Path(dirpath) / n
                if _percorso_sicuro(full):
                    results.append(str(full))
        if len(results) >= 40 or time.time() - t0 > 8:
            break
    return "\n".join(results[:40]) or "Nessun risultato."


@tool("Cerca file o cartelle per nome nelle cartelle dell'utente.",
      nome="Parte del nome da cercare", cartella="Cartella di partenza (vuoto = cartella utente)")
def cerca_file(nome: str, cartella: str = "") -> str:
    return cerca_file_pc(nome=nome, cartella=cartella)


@tool("Elenca il contenuto di una cartella del PC (sottocartelle, file, dimensioni e numero di righe per i file di codice). "
      "Usalo subito quando l'utente nomina una cartella del PC.",
      percorso="Percorso della cartella sul PC, es. 'C:\\Progetti\\sito' (vuoto = la cartella di AlisAI)",
      ricorsivo="true per vedere anche i file nelle sottocartelle principali")
def elenca_cartella_pc(percorso: str = "", ricorsivo: bool = False) -> str:
    root = Path(percorso or PROGRAMMA)
    if not root.exists():
        return f"Il percorso «{root}» non esiste sul PC."
    if root.is_file():
        return leggi_file_pc(str(root), 1, 120)
    out = [f"Cartella PC: {root.resolve()}"]
    try:
        voci = sorted(root.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
    except OSError as e:
        return f"Impossibile leggere «{root}»: {e}"
    dirs, files = [], []
    ext_codice = {".py", ".js", ".html", ".css", ".ps1", ".md", ".json", ".toml", ".txt", ".sh", ".yml", ".yaml"}
    for v in voci:
        if v.name.startswith(".") and v.name.lower() not in (".gitignore",):
            continue
        if not _percorso_sicuro(v):
            continue
        if v.is_dir():
            if v.name.lower() in _DIR_SKIP:
                dirs.append(f"  [DIR] {v.name}/ (ignorata: ambiente/dati)")
                continue
            try:
                n_sub = sum(1 for _ in v.iterdir())
            except OSError:
                n_sub = 0
            dirs.append(f"  [DIR] {v.name}/ ({n_sub} elementi)")
            if ricorsivo:
                try:
                    sub_voci = sorted(v.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:25]
                    for sv in sub_voci:
                        if _percorso_sicuro(sv) and not sv.name.startswith("."):
                            if sv.is_dir():
                                dirs.append(f"    [DIR] {v.name}/{sv.name}/")
                            else:
                                kb = sv.stat().st_size / 1024
                                righe = ""
                                if sv.suffix.lower() in ext_codice and kb < 600:
                                    try:
                                        righe = f", {len(sv.read_text(encoding='utf-8', errors='replace').splitlines())} righe"
                                    except OSError:
                                        pass
                                dirs.append(f"    [FILE] {v.name}/{sv.name} ({kb:.1f} KB{righe})")
                except OSError:
                    pass
        else:
            kb = v.stat().st_size / 1024
            righe = ""
            if v.suffix.lower() in ext_codice and kb < 600:
                try:
                    righe = f", {len(v.read_text(encoding='utf-8', errors='replace').splitlines())} righe"
                except OSError:
                    pass
            files.append(f"  [FILE] {v.name} ({kb:.1f} KB{righe})")
    if dirs:
        out.append("Sottocartelle:\n" + "\n".join(dirs[:60]))
    if files:
        out.append("File:\n" + "\n".join(files[:60]))
    return "\n".join(out)


@tool("Legge il contenuto di un file di testo o di codice sul PC (con numeri di riga). "
      "Usalo per ispezionare i file nelle cartelle del PC.",
      percorso="Percorso completo del file sul PC, es. 'C:\\Progetti\\sito\\main.py'",
      riga_inizio="Prima riga da leggere (1 = inizio)",
      riga_fine="Ultima riga da leggere (es. 180)")
def leggi_file_pc(percorso: str, riga_inizio: int = 1, riga_fine: int = 180) -> str:
    p = Path(percorso)
    if not p.exists() and not p.is_absolute():
        p = PROGRAMMA / percorso
    if not p.exists():
        return f"Il file «{percorso}» non esiste sul PC."
    if p.is_dir():
        return elenca_cartella_pc(str(p), ricorsivo=True)
    if not _percorso_sicuro(p):
        return "Accesso negato per motivi di sicurezza/privacy: questo file contiene credenziali o chiavi."
    try:
        testo = p.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return f"Errore lettura «{p}»: {e}"
    righe = testo.splitlines()
    tot = len(righe)
    i0 = max(1, int(riga_inizio or 1))
    i1 = min(tot, max(i0, int(riga_fine or (i0 + 160))))
    blocco = "\n".join(f"{idx}: {righe[idx - 1]}" for idx in range(i0, i1 + 1))
    return f"File: {p} (righe {i0}-{i1} di {tot})\n{blocco[:10000]}"


@tool("Cerca una parola, funzione o espressione regolare dentro i file di codice sul PC.",
      testo="Testo o regex da cercare nel codice",
      cartella="Cartella in cui cercare (vuoto = la cartella di AlisAI)",
      estensione="Filtra per estensione, es. '.py' o '.js' (vuoto = tutti i file di codice)")
def cerca_nel_codice_pc(testo: str, cartella: str = "", estensione: str = "") -> str:
    import re
    root = Path(cartella or PROGRAMMA)
    if not root.exists():
        return f"La cartella «{root}» non esiste."
    try:
        rx = re.compile(testo, re.I)
    except re.error:
        rx = re.compile(re.escape(testo), re.I)
    ext_ok = {estensione.lower() if estensione.startswith(".") else f".{estensione.lower()}"} if estensione else {
        ".py", ".js", ".html", ".css", ".ps1", ".md", ".json", ".toml", ".sh"}
    hits, t0 = [], time.time()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in _DIR_SKIP and not d.startswith(".")]
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.suffix.lower() not in ext_ok or not _percorso_sicuro(p):
                continue
            try:
                if p.stat().st_size > 1_200_000:
                    continue
                for idx, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if rx.search(line):
                        rel = p.relative_to(root) if p.is_relative_to(root) else p
                        hits.append(f"{rel}:{idx}: {line.strip()[:140]}")
                        if len(hits) >= 45:
                            break
            except OSError:
                pass
            if len(hits) >= 45 or time.time() - t0 > 8:
                break
        if len(hits) >= 45 or time.time() - t0 > 8:
            break
    return "\n".join(hits) or f"Nessuna occorrenza di «{testo}» trovata in {root}."


@tool("Analizza in profondità una cartella di progetto/codice sul PC: struttura, numeri, sintassi AST Python, "
      "funzioni più lunghe/complesse, blocchi try/except migliorabili, debiti tecnici ed estratti reali del codice. "
      "Usalo SEMPRE quando l'utente chiede di analizzare o migliorare il codice di una cartella sul PC.",
      cartella="Percorso della cartella del progetto sul PC (vuoto = la cartella di AlisAI)",
      focus="Nome facoltativo di un file o modulo specifico su cui concentrarsi (es. 'brain.py', 'core.py', 'voice.py')")
def analizza_progetto_pc(cartella: str = "", focus: str = "") -> str:
    import ast
    root = Path(cartella or PROGRAMMA)
    if not root.exists():
        return f"La cartella «{root}» non esiste sul PC."
    py_files, js_files, html_files, ps_files = [], [], [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in _DIR_SKIP and not d.startswith(".")]
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if not _percorso_sicuro(p):
                continue
            suf = p.suffix.lower()
            if suf == ".py":
                py_files.append(p)
            elif suf == ".js" and "vendor" not in {x.lower() for x in p.parts}:
                js_files.append(p)
            elif suf == ".html":
                html_files.append(p)
            elif suf == ".ps1":
                ps_files.append(p)
    tot_py_lines, tot_funcs, tot_classes = 0, 0, 0
    syntax_errs, long_funcs, broad_excepts, file_sizes = [], [], [], []
    focus_key = (focus or "").strip().lower()
    focus_snippet = ""
    for p in py_files:
        rel = str(p.relative_to(root)) if p.is_relative_to(root) else str(p)
        try:
            src = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        lines = src.splitlines()
        n_lines = len(lines)
        tot_py_lines += n_lines
        file_sizes.append((n_lines, rel, p))
        if focus_key and focus_key in rel.lower() and not focus_snippet:
            focus_snippet = f"\n--- Estratto reale di {rel} (prime 90 righe su {n_lines}) ---\n" + "\n".join(
                f"{i + 1}: {lines[i]}" for i in range(min(90, n_lines)))
        try:
            tree = ast.parse(src, filename=rel)
        except SyntaxError as e:
            syntax_errs.append(f"{rel}:{e.lineno}: {e.msg}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                tot_funcs += 1
                end = getattr(node, "end_lineno", node.lineno) or node.lineno
                span = end - node.lineno + 1
                if span >= 75:
                    long_funcs.append((span, f"{rel}:{node.lineno} def {node.name}() ({span} righe)"))
            elif isinstance(node, ast.ClassDef):
                tot_classes += 1
            elif isinstance(node, ast.ExceptHandler):
                # controlla se il blocco except fa solo 'pass'
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    broad_excepts.append(f"{rel}:{node.lineno}")
    file_sizes.sort(reverse=True)
    long_funcs.sort(reverse=True)
    js_lines = sum(len(p.read_text(encoding="utf-8", errors="replace").splitlines()) for p in js_files if p.stat().st_size < 1_000_000)
    html_info = []
    for p in html_files:
        rel = str(p.relative_to(root)) if p.is_relative_to(root) else str(p)
        kb = p.stat().st_size // 1024
        html_info.append(f"{rel} ({kb} KB)")
    out = [
        f"=== ANALISI TECNICA REALE DI {root} ===",
        f"- File Python: {len(py_files)} ({tot_py_lines} righe totali, {tot_classes} classi, {tot_funcs} funzioni)",
        f"- Moduli JS: {len(js_files)} ({js_lines} righe) | Pagine HTML: {', '.join(html_info) or 'nessuna'} | Script PowerShell: {len(ps_files)}",
        f"- Errori di sintassi Python: {len(syntax_errs)} ({', '.join(syntax_errs[:5]) if syntax_errs else 'nessuno, tutti i file compilano'})",
        "\nModuli Python più grandi (per righe):",
        *[f"  • {rel}: {nl} righe" for nl, rel, _ in file_sizes[:12]],
        "\nFunzioni più lunghe/complesse (>75 righe, candidate a refactoring/spezzamento):",
        *([f"  • {desc}" for _, desc in long_funcs[:12]] or ["  • Nessuna funzione sopra 75 righe"]),
        f"\nBlocchi `except ...: pass` silenziosi (che nascondono gli errori nei log): {len(broad_excepts)} totali"
        + (f" — esempi: {', '.join(broad_excepts[:12])}" if broad_excepts else ""),
    ]
    if focus_snippet:
        out.append(focus_snippet)
    elif file_sizes:
        # Aggiunge un estratto delle prime funzioni più grandi per dare al modello codice reale su cui proporre migliorie
        top_nl, top_rel, top_p = file_sizes[0]
        out.append(f"\nNota: puoi leggere qualunque file nel dettaglio con `leggi_file_pc(percorso, riga_inizio, riga_fine)` "
                   f"o cercare nel codice con `cerca_nel_codice_pc(testo, '{root}')`.")
    return "\n".join(out)[:11500]


@tool("Modifica una porzione di testo/codice in un file del PC (sostituisce vecchio_testo con nuovo_testo). "
      "Chiede sempre conferma all'utente prima di scrivere.", dangerous=True,
      percorso="Percorso completo del file sul PC",
      vecchio_testo="Testo esatto da sostituire",
      nuovo_testo="Nuovo testo da inserire al suo posto")
def modifica_file_pc(percorso: str, vecchio_testo: str, nuovo_testo: str) -> str:
    p = Path(percorso)
    if not p.exists() and not p.is_absolute():
        p = PROGRAMMA / percorso
    if not p.exists() or not p.is_file():
        return f"Il file «{percorso}» non esiste."
    if not _percorso_sicuro(p):
        return "Modifica negata per motivi di sicurezza."
    src = p.read_text(encoding="utf-8")
    if vecchio_testo not in src:
        return "Il testo da sostituire non è stato trovato esattamente nel file. Rileggi prima il file con leggi_file_pc."
    p.write_text(src.replace(vecchio_testo, nuovo_testo, 1), encoding="utf-8")
    return f"File «{p}» aggiornato."


@tool("Apre un file o una cartella con il programma predefinito.", percorso="Percorso completo")
def apri_file(percorso: str) -> str:
    if Path(percorso).suffix.lower() in _ESEGUIBILI:
        return "Non apro programmi o script da qui (per sicurezza): solo documenti, immagini e cartelle."
    os.startfile(percorso)
    return f"Aperto {percorso}"


@tool("Informazioni sul sistema: CPU, RAM, disco, batteria, tempo di accensione, processi più pesanti.")
def info_sistema() -> str:
    vm, disk = psutil.virtual_memory(), psutil.disk_usage(str(HOME.anchor))
    bat = psutil.sensors_battery()
    up = time.time() - psutil.boot_time()
    top = sorted(psutil.process_iter(["name", "memory_info"]),
                 key=lambda p: p.info["memory_info"].rss if p.info.get("memory_info") else 0, reverse=True)[:5]
    lines = [
        f"CPU: {psutil.cpu_percent(interval=0.5)}%",
        f"RAM: {vm.percent}% ({vm.used / 1e9:.1f}/{vm.total / 1e9:.1f} GB)",
        f"Disco {HOME.anchor}: {disk.percent}% usato, {disk.free / 1e9:.0f} GB liberi",
        f"Acceso da: {int(up // 3600)}h {int(up % 3600 // 60)}m",
        "Processi più pesanti: " + ", ".join(
            f"{p.info['name']} ({p.info['memory_info'].rss / 1e9:.1f} GB)" for p in top if p.info.get("memory_info")),
    ]
    if bat:
        lines.append(f"Batteria: {bat.percent}%{' in carica' if bat.power_plugged else ''}")
    return "\n".join(lines)


@tool("Restituisce data e ora attuali.")
def data_ora() -> str:
    giorni = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
    n = datetime.now()
    return f"{giorni[n.weekday()]} {n:%d/%m/%Y}, ore {n:%H:%M}"


@tool("Legge il testo copiato negli appunti.")
def leggi_appunti() -> str:
    import pyperclip
    return pyperclip.paste() or "(appunti vuoti)"


@tool("Copia un testo negli appunti.", testo="Testo da copiare")
def scrivi_appunti(testo: str) -> str:
    import pyperclip
    pyperclip.copy(testo)
    return "Copiato negli appunti."


@tool("Blocca il PC (schermata di blocco).")
def blocca_pc() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "PC bloccato."


@tool("Spegne, riavvia, sospende o disconnette il PC.", dangerous=True,
      azione="spegni | riavvia | sospendi | annulla")
def alimentazione(azione: str) -> str:
    cmd = {"spegni": "shutdown /s /t 30", "riavvia": "shutdown /r /t 30", "annulla": "shutdown /a",
           "sospendi": "rundll32.exe powrprof.dll,SetSuspendState 0,1,0"}.get(azione.lower())
    if not cmd:
        return "Azione sconosciuta."
    subprocess.Popen(cmd, shell=True)
    return f"Eseguito: {azione}" + (" tra 30 secondi (di' 'annulla' per fermare)." if "/t 30" in cmd else ".")


@tool("Esegue un comando PowerShell sul PC e restituisce l'output. Da usare solo quando nessun altro "
      "strumento basta.", dangerous=True, comando="Comando PowerShell")
def esegui_powershell(comando: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", comando],
                       capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
    return (r.stdout + r.stderr).strip()[:6000] or "(nessun output)"


@tool("Scrive del testo dove si trova il cursore, come se fosse digitato da tastiera.", testo="Testo da digitare")
def digita_testo(testo: str) -> str:
    import pyperclip
    old = pyperclip.paste()
    pyperclip.copy(testo)
    u = ctypes.windll.user32
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x56, 0, 0, 0)  # ctrl+v
    u.keybd_event(0x56, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)
    pyperclip.copy(old)
    return "Testo inserito."

@tool("Esegue il teardown di un sito (browser vero senza finestra) su questo PC e restituisce il risultato in JSON.", local=False, url="Indirizzo del sito")
def teardown_pc(url: str) -> str:
    import json

    from alisai import teardown
    return json.dumps(teardown.analizza(url, con_immagine=True), ensure_ascii=False)
