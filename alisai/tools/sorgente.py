"""Alisa e il proprio codice sorgente: leggerlo, cercarci dentro, proporre modifiche e (solo con il tuo sì) applicarle e riavviarsi.

Il problema che risolve: il codice vive in posti diversi a seconda di chi lo guarda (sul NAS è /mnt/cache/alisai_ssd/app, dentro il container è /app,
sul PC è la cartella dove l'hai messo) e gli strumenti del PC non vedono nessuno dei primi due. Qui ogni percorso di questi viene tradotto da solo nella
cartella vera del codice, quindi «/mnt/cache/alisai-ssd/app/brain.py» e «brain.py» sono la stessa cosa.

Sicurezza: si toccano solo file di codice dentro la cartella del programma (mai `.env`, `dati/`, token, `.venv`, `.git`); una modifica è prima una PROPOSTA
(file in `dati/proposte_codice/`, già controllata nella sintassi), si applica solo con `sorgente_applica` (chiede conferma), conserva sempre l'originale in
`dati/backup_codice/` e si può annullare con `sorgente_ripristina`. Il riavvio del container (`sorgente_riavvia`) chiede conferma a parte.
"""
from __future__ import annotations

import ast
import difflib
import hashlib
import json
import re
import shutil
import time
import uuid
from pathlib import Path

from alisai.config import DATA
from alisai.tools import tool

RADICE = Path(__file__).resolve().parents[2]
PROPOSTE = DATA / "proposte_codice"
BACKUP = DATA / "backup_codice"
ESTENSIONI = {".py", ".js", ".html", ".css", ".json", ".md", ".yaml", ".yml", ".txt", ".ps1", ".cmd", ".sh"}
VIETATE = {".env", "dati", ".venv", ".git", "strumenti", "voci", "__pycache__", "node_modules", "android", "token.txt", "account.json"}
# prefissi con cui lo stesso codice viene chiamato da chi lo guarda (NAS, container, PC di sviluppo): tutti diventano la radice
ALIAS = re.compile(r"^(?:/mnt/(?:cache|user|disk\d+)/(?:appdata/)?alisai[-_ ]?(?:ssd)?(?:/app)?|/mnt/user/appdata/alisai(?:/app)?|/app|~?/?alisai[-_ ]?ssd(?:/app)?)(?=[\\/]|$)", re.I)
MAX_LETTURA = 14000


def _risolvi(p: str) -> Path:
    """Percorso (in qualsiasi forma si chiami) → file dentro la radice del codice. Solleva ValueError se è fuori o vietato."""
    s = (p or "").strip().strip("\"'`").replace("\\", "/")
    s = ALIAS.sub("", s).lstrip("/")
    m = re.match(r"^[a-zA-Z]:/+[^/]+(?:/|$)(.*)$", s)   # «C:/Cartella/alisai/brain.py»: su Windows il programma sta in una cartella qualunque, conta ciò che viene dopo
    if m:
        s = m.group(1)
    f = (RADICE / s).resolve()
    if f != RADICE and RADICE not in f.parents:
        raise ValueError(f"«{p}» è fuori dalla cartella del programma.")
    rel = f.relative_to(RADICE)
    if any(parte in VIETATE or parte.startswith(".env") or parte.lower().startswith("token") for parte in rel.parts):
        raise ValueError(f"«{rel.as_posix()}» è riservato: non si tocca.")
    return f


def _controlla(f: Path, testo: str) -> str:
    """'' se il testo è accettabile per quel tipo di file, altrimenti il motivo."""
    if f.suffix == ".py":
        try:
            ast.parse(testo, str(f))
        except SyntaxError as e:
            return f"errore di sintassi Python alla riga {e.lineno}: {e.msg}"
    elif f.suffix == ".json":
        try:
            json.loads(testo)
        except ValueError as e:
            return f"JSON non valido: {e}"
    return ""


@tool("Dice DOVE sta il codice sorgente di Alisa e come chiamarlo. Il percorso del NAS (/mnt/cache/alisai_ssd/app), quello del container (/app) e quello del PC "
      "(la cartella dove sta il programma) sono la STESSA cartella: gli strumenti sorgente_* li traducono da soli. Per il tuo codice usa SEMPRE sorgente_*, mai gli strumenti del PC.")
def sorgente_percorso() -> str:
    n = sum(1 for x in RADICE.rglob("*.py") if not any(p in VIETATE for p in x.relative_to(RADICE).parts))
    return (f"Il mio codice è in: {RADICE.as_posix()} ({n} file Python). Sul NAS corrisponde a /mnt/cache/alisai_ssd/app, nel container a /app. "
            "Cartelle principali: alisai/ (programma), alisai/tools/ (strumenti), alisai/web/ (interfaccia), server/ (script di costruzione). "
            "Posso elencare, leggere e cercare; per modificare preparo una proposta che applico solo dopo il tuo ok.")


@tool("Elenca file e cartelle del codice sorgente di Alisa (cartella vuota = la radice; accetta anche percorsi del NAS o del PC).",
      cartella="Cartella, es. 'alisai' o '/mnt/cache/alisai_ssd/app/alisai/tools'")
def sorgente_elenca(cartella: str = "") -> str:
    try:
        d = _risolvi(cartella)
    except ValueError as e:
        return str(e)
    if not d.is_dir():
        return f"«{cartella}» non è una cartella (radice del codice: {RADICE.as_posix()})."
    voci = []
    for x in sorted(d.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
        if x.name in VIETATE or x.name.startswith("."):
            continue
        voci.append(f"{x.name}/" if x.is_dir() else f"{x.name} ({x.stat().st_size // 1024 or 1} KB)")
    return f"{d.relative_to(RADICE).as_posix() or '.'}:\n" + "\n".join(voci[:200])


@tool("Legge un file del codice sorgente di Alisa (a righe: i file grandi come index.html vanno letti a pezzi).",
      file="File, es. 'alisai/brain.py' o '/mnt/cache/alisai_ssd/app/alisai/brain.py'", da="Prima riga (da 1)", a="Ultima riga (0 = fino a ~300 righe)")
def sorgente_leggi(file: str, da: int = 1, a: int = 0) -> str:
    try:
        f = _risolvi(file)
    except ValueError as e:
        return str(e)
    if not f.is_file() or f.suffix not in ESTENSIONI:
        return f"File non trovato o non leggibile: {file}. Usa sorgente_elenca o sorgente_cerca."
    righe = f.read_text(encoding="utf-8", errors="replace").splitlines()
    da = max(1, int(da or 1))
    a = int(a) if a else min(len(righe), da + 299)
    testo = "\n".join(f"{i}: {r}" for i, r in enumerate(righe[da - 1:a], da))
    if len(testo) > MAX_LETTURA:
        testo = testo[:MAX_LETTURA] + f"\n… (tagliato: il file ha {len(righe)} righe, chiedi un intervallo più piccolo)"
    return f"{f.relative_to(RADICE).as_posix()} ({len(righe)} righe)\n{testo}"


@tool("Cerca un testo (o una funzione) in tutto il codice sorgente di Alisa e dice in quali file e righe compare.",
      testo="Testo o nome di funzione da cercare", tipo="Estensione opzionale, es. '.py' o '.js'")
def sorgente_cerca(testo: str, tipo: str = "") -> str:
    t = (testo or "").strip()
    if len(t) < 2:
        return "Indica cosa cercare."
    trovati = []
    for f in sorted(RADICE.rglob("*")):
        if not f.is_file() or f.suffix not in ESTENSIONI or (tipo and f.suffix != tipo):
            continue
        rel = f.relative_to(RADICE)
        if any(p in VIETATE or p.startswith(".") for p in rel.parts) or f.stat().st_size > 2_000_000:
            continue
        try:
            for i, r in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if t.lower() in r.lower():
                    trovati.append(f"{rel.as_posix()}:{i}: {r.strip()[:140]}")
        except OSError:
            continue
        if len(trovati) >= 60:
            break
    return "\n".join(trovati) or f"«{t}» non compare nel codice."


@tool("Prepara una MODIFICA al codice di Alisa senza applicarla: sostituisce un pezzo di testo con un altro in un file (oppure crea un file nuovo se 'vecchio' è vuoto). "
      "Controlla la sintassi e mostra la differenza. Per renderla attiva serve poi sorgente_applica (chiede il sì dell'utente).",
      file="File da modificare", vecchio="Testo esatto da sostituire (vuoto = file nuovo)", nuovo="Testo nuovo", motivo="Perché la modifica serve")
def sorgente_proponi(file: str, vecchio: str, nuovo: str, motivo: str = "") -> str:
    try:
        f = _risolvi(file)
    except ValueError as e:
        return str(e)
    if f.suffix not in ESTENSIONI:
        return f"Tipo di file non modificabile: {f.suffix}"
    if vecchio:
        if not f.is_file():
            return f"File non trovato: {file}"
        orig = f.read_text(encoding="utf-8")
        if orig.count(vecchio) != 1:
            return f"Il testo da sostituire compare {orig.count(vecchio)} volte: serve un frammento che compaia UNA sola volta (leggi il file con sorgente_leggi)."
        finale = orig.replace(vecchio, nuovo, 1)
    else:
        if f.exists():
            return "Il file esiste già: indica il testo da sostituire."
        orig, finale = "", nuovo
    errore = _controlla(f, finale)
    if errore:
        return f"Proposta scartata, non la preparo: {errore}."
    pid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4] + "-" + re.sub(r"\W+", "_", f.name)[:24]
    PROPOSTE.mkdir(parents=True, exist_ok=True)
    diff = "".join(difflib.unified_diff(orig.splitlines(True), finale.splitlines(True), f"prima/{f.name}", f"dopo/{f.name}", n=2))
    (PROPOSTE / f"{pid}.json").write_text(json.dumps({"id": pid, "file": f.relative_to(RADICE).as_posix(), "motivo": motivo, "nuovo_file": not f.exists(), "base": hashlib.sha256(orig.encode("utf-8")).hexdigest(),
                                                       "testo": finale, "diff": diff}, ensure_ascii=False), encoding="utf-8")
    return f"Proposta «{pid}» pronta (sintassi controllata, nulla è cambiato). Motivo: {motivo or '—'}\n{diff[:2500] or '(nessuna differenza)'}\nPer attivarla: sorgente_applica {pid}."


@tool("Applica una proposta di modifica al codice (dopo il sì dell'utente). Salva prima l'originale in dati/backup_codice. Se è un file Python lo ricontrolla; "
      "la modifica diventa attiva al prossimo riavvio.", dangerous=True, proposta="Id della proposta (da sorgente_proponi)")
def sorgente_applica(proposta: str) -> str:
    pf = PROPOSTE / f"{re.sub(r'[^A-Za-z0-9_.-]', '', proposta or '')}.json"
    if not pf.is_file():
        return "Proposta non trovata: " + (proposta or "(vuoto)")
    p = json.loads(pf.read_text(encoding="utf-8"))
    f = _risolvi(p["file"])
    errore = _controlla(f, p["testo"])
    if errore:
        return f"Non applico: {errore}."
    attuale = f.read_text(encoding="utf-8") if f.is_file() else ""
    if p.get("base") and hashlib.sha256(attuale.encode("utf-8")).hexdigest() != p["base"]:
        return "Non applico: il file è cambiato dopo la proposta (un'altra modifica è già stata applicata). Rifai la proposta sul file aggiornato."
    if f.is_file():
        cartella = BACKUP / p["id"]
        cartella.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, cartella / f.name)
        (cartella / "percorso.txt").write_text(p["file"], encoding="utf-8")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(p["testo"], encoding="utf-8", newline="")
    pf.rename(pf.with_suffix(".applicata"))
    return f"Applicata: {p['file']}. L'originale è in dati/backup_codice/{p['id']}. Diventa attiva al riavvio (sorgente_riavvia); per annullare: sorgente_ripristina {p['id']}."


@tool("Annulla una modifica già applicata rimettendo l'originale salvato in dati/backup_codice.", dangerous=True, proposta="Id della proposta applicata")
def sorgente_ripristina(proposta: str) -> str:
    c = BACKUP / re.sub(r"[^A-Za-z0-9_.-]", "", proposta or "")
    if not (c / "percorso.txt").is_file():
        return "Nessun backup con questo id."
    rel = (c / "percorso.txt").read_text(encoding="utf-8").strip()
    f = _risolvi(rel)
    shutil.copy2(c / f.name, f)
    return f"Ripristinato {rel} com'era prima della modifica. Riavvia per renderlo attivo."


@tool("Riavvia il programma di Alisa (container Docker sul server) per rendere attive le modifiche al codice. Chiede conferma: durante il riavvio non risponde per circa 15 secondi.",
      dangerous=True)
def sorgente_riavvia() -> str:
    from alisai.tools import unraid
    if not Path("/.dockerenv").exists():
        return "Qui non c'è un container da riavviare: chiudi e riapri AlisAI per usare le modifiche."
    unraid.host("(sleep 4; docker restart alisai) >/dev/null 2>&1 &", 10)
    return "Riavvio tra pochi secondi. Tornerò operativa in circa 15 secondi con il codice nuovo."
