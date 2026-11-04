"""Scudo della privacy: tutto ciò che esce dal computer verso servizi esterni (Claude e altre IA, ricerche sul web) passa di qui.

1. I dati personali dentro il testo vengono oscurati PRIMA di uscire: email, telefoni, IBAN, carte, codice fiscale, indirizzi, chiavi,
   e i nomi delle persone di casa. Nella risposta tornano i nomi veri (la sostituzione si rimette a posto solo sul tuo computer).
2. Ogni uscita finisce nel registro (dati/uscite.jsonl): cosa è uscito (già oscurato), verso chi, quanti dati sono stati nascosti.
La memoria (ricordi, carattere, profilo) e i documenti non escono mai: lo scudo si applica a ciò che esce, non a ciò che resta.
"""
from __future__ import annotations

import json
import re
import threading
import time

from alisai.config import DATA

FILE = DATA / "uscite.jsonl"
_lock = threading.Lock()
NOMI: list[str] = []   # nomi delle persone di casa: li aggiorna il cervello a ogni richiesta
# Parole con la maiuscola che nei ricordi non sono persone (nei ricordi i nomi si cercano tra le parole con la maiuscola). Solo termini che non
# possono essere un nome di battesimo; i nomi dichiarati (utente, famiglia) restano sempre oscurati, anche se fossero in questa lista.
NON_PERSONE = frozenset(("server", "computer", "desktop", "portatile", "notebook", "telefono", "cellulare", "tablet",
                         "gpu", "cpu", "ram", "nas", "ssd", "hdd", "disco", "scheda", "router", "rete", "internet", "wifi",
                         "ollama", "unraid", "docker", "windows", "linux", "android", "nvidia", "xeon", "telegram", "discord", "whatsapp"))

RX = (
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}[ ]?(?:[A-Z0-9]{4}[ ]?){3,7}[A-Z0-9]{1,4}\b")),
    ("codice fiscale", re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]\b", re.I)),
    ("carta", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")),
    ("chiave", re.compile(r"\b(?:sk|pk|ghp|gho|xox[bpa])[-_][A-Za-z0-9_-]{12,}\b|\b[A-Za-z0-9_-]{32,}\b|"
                          # segreti assegnati nel codice (API_KEY = "...", password: xyz, client_secret='...'): vale per ogni modo, soprattutto Programmatore
                          r"(?i:\bBearer\s+[A-Za-z0-9._~+/=-]{12,})|"
                          r"(?i:\b[\w.-]*(?:api[_-]?key|secret|token|passw(?:or)?d|pwd|credential|private[_-]?key)[\w.-]*[\"']?\s*[:=]\s*[\"']?[^\s\"',;)\]}]{6,})")),
    ("telefono", re.compile(r"(?<![\d.])(?:\+?39[ .-]?)?3\d{2}[ .-]?\d{6,7}(?!\d)|(?<![\d.])0\d{1,3}[ .-]?\d{5,8}(?!\d)")),
    ("indirizzo IP", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("indirizzo", re.compile(r"\b(?:via|viale|piazza|corso|vicolo|largo|strada)\s+[A-ZÀ-Ù][\w'’ ]{2,40}?,?\s*(?:n\.?\s*)?\d{1,4}[a-z]?\b", re.I)),
)


def proteggi(testo: str, dest: str, registra_uscita: bool = True) -> tuple[str, dict]:
    """(testo oscurato, mappa per rimettere a posto la risposta). Il testo originale non lascia mai il computer."""
    if not testo:
        return testo, {}
    mappa: dict[str, str] = {}
    oscurati: dict[str, int] = {}
    t = testo

    def sost(tipo):
        def f(m):
            chiave = next((k for k, v in mappa.items() if v == m.group(0) and k.startswith(f"[{tipo.upper()}_")), None)
            if chiave is None:
                chiave = f"[{tipo.upper()}_{sum(1 for k in mappa if k.startswith(f'[{tipo.upper()}_')) + 1}]"
                mappa[chiave] = m.group(0)
            oscurati[tipo] = oscurati.get(tipo, 0) + 1
            return chiave
        return f
    for tipo, rx in RX:
        t = rx.sub(sost(tipo.replace(" ", "_")), t)
    for nome in sorted({n for n in NOMI if n and len(n) > 2}, key=len, reverse=True):
        t = re.sub(rf"\b{re.escape(nome)}\b", sost("persona"), t, flags=re.I)
    if registra_uscita:
        registra(dest, t, oscurati)
    return t, mappa


def ripristina(testo: str, mappa: dict) -> str:
    """Rimette i nomi e i dati veri nella risposta (solo sul tuo computer)."""
    for k, v in mappa.items():
        testo = testo.replace(k, v)
    return testo


def registra(dest: str, testo: str, oscurati: dict | None = None, extra: str = ""):
    """Una riga nel registro delle uscite: il testo è già oscurato; si tiene l'anteprima, non tutto."""
    try:
        riga = {"t": time.time(), "dest": dest, "car": len(testo or ""), "anteprima": (testo or "")[:200], "oscurati": oscurati or {}, "nota": extra}
        with _lock:
            righe = FILE.read_text(encoding="utf-8").splitlines()[-499:] if FILE.exists() else []
            righe.append(json.dumps(riga, ensure_ascii=False))
            FILE.write_text("\n".join(righe) + "\n", encoding="utf-8")
    except OSError:
        pass


def leggi(n: int = 100) -> list[dict]:
    try:
        return [json.loads(r) for r in FILE.read_text(encoding="utf-8").splitlines()[-n:]][::-1] if FILE.exists() else []
    except (OSError, ValueError):
        return []


# ------------------------------------------------------------------ paletti: nel dubbio si chiede
ALTO = {"iban", "carta", "codice fiscale", "chiave"}   # dati bancari e segreti: non escono mai in chiaro, e anche oscurati si chiede
ETICHETTE_RISCHIO = {"iban": "un IBAN", "carta": "un numero di carta", "codice fiscale": "un codice fiscale", "chiave": "una chiave o un codice segreto",
                     "email": "un indirizzo email", "telefono": "un numero di telefono", "indirizzo": "un indirizzo", "nome e cognome": "un nome e cognome",
                     "documento riservato": "un riferimento a un documento riservato (contratto, busta paga, documenti di lavoro…)"}
NOME_COGNOME = re.compile(r"\b[A-ZÀ-Ù][a-zà-ù]{2,}\s+(?:(?:de|di|del|della|dei|da|van|von|la|lo)\s+)?[A-ZÀ-Ù][a-zà-ù]{2,}\b")
RISERVATO = re.compile(r"contratt\w*|busta\s+paga|cedolin\w*|\bcud\b|\b730\b|\bisee\b|estratto\s+conto|\bmutuo\b|testamento|referto|cartella\s+clinica|"
                       r"diagnosi|analisi\s+(?:del\s+sangue|cliniche)|passaport\w*|carta\s+d.?identit\w*|patente|tessera\s+sanitaria|codice\s+fiscale|"
                       r"credenzial\w*|password|riservat\w*|document\w*\s+(?:di\s+)?lavoro|lettera\s+di\s+(?:assunzione|licenziamento)|\bnda\b|"
                       r"segret\w*|\biban\b|dati\s+bancari|dichiarazione\s+dei\s+redditi", re.I)
FILE_PERSONALE = re.compile(r"curricul\w*|\bcv\b|identit\w*|scansion\w*|cedolin\w*|\bf24\b|\bunico\b|\bmodello\b|certificato|anagraf\w*|residenza|"
                            r"stato\s+di\s+famiglia|\bbanca\b|\bconto\b|assicuraz\w*|polizza|fattur\w*|ricevut\w*", re.I)   # documenti pieni di nomi, indirizzi, numeri


def rischio(testo: str) -> list[str]:
    """Quali dati sensibili ci sono nel testo (nomi dei tipi, in italiano chiaro)."""
    t = testo or ""
    trovati = [k.replace("_", " ") for k, rx in RX if rx.search(t) and k not in ("indirizzo IP",)]
    if NOME_COGNOME.search(t):
        trovati.append("nome e cognome")
    if RISERVATO.search(t):
        trovati.append("documento riservato")
    return trovati


def elenco_rischi(rischi: list[str]) -> str:
    return ", ".join(ETICHETTE_RISCHIO.get(r, r) for r in rischi)


def chiedi_uscita(testo: str, dest: str):
    """(permesso, testo da usare): se nel testo ci sono dati sensibili CHIEDE all'utente prima di farlo uscire, e lo manda comunque oscurato.
    Se non c'è nessuno a cui chiedere, o dice no, non esce niente."""
    rischi = rischio(testo)
    if rischi:
        from alisai.tools import REGISTRY
        app = REGISTRY.context.get("app")
        ok = False
        try:
            ok = bool(app and app.confirm(f"Questa richiesta uscirebbe dal tuo computer verso {dest} e contiene {elenco_rischi(rischi)}. "
                                          f"Lo nasconderei prima di mandarla, ma preferisco chiedertelo: procedo?"))
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            registra(dest, "[bloccata: " + ", ".join(rischi) + "]", {}, "non è uscito niente")
            return False, ""
    t, _ = proteggi(testo, dest)
    return True, t


def file_riservato(nome: str) -> bool:
    """Il nome del file (o la sua cartella) fa pensare a un documento riservato: contratti, lavoro, identità, banca, salute."""
    return bool(RISERVATO.search(nome or "") or FILE_PERSONALE.search(nome or ""))


_MASCHERE = (
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}[ ]?(?:[A-Z0-9]{4}[ ]?){3,7}[A-Z0-9]{1,4}\b"), lambda m: m.group(0)[:4] + " •••• " + m.group(0)[-3:]),
    ("carta", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"), lambda m: "•••• " + re.sub(r"\D", "", m.group(0))[-4:]),
    ("codice fiscale", re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]\b", re.I), lambda m: m.group(0)[:3] + "•••••••••••••"),
    ("chiave", re.compile(r"\b(?:sk|pk|ghp|gho|xox[bpa])[-_][A-Za-z0-9_-]{12,}\b"), lambda m: "[chiave nascosta]"),
    ("password", re.compile(r"(?i)\b(password|pass|pwd|pin)\b\s*(?:è|e'|:|=)?\s*[\"']?[^\s\"']{4,}"), lambda m: m.group(1) + " ••••"),
)


def maschera_riservati(testo: str) -> tuple[str, int]:
    """Per i messaggi che passano da servizi esterni (Telegram non è cifrato end-to-end): IBAN, carte, codice fiscale, chiavi e password
    escono mascherati; per vederli interi si usa l'app. Ritorna (testo, quanti dati nascosti)."""
    n, t = 0, testo or ""
    for _tipo, rx, f in _MASCHERE:
        t, k = rx.subn(f, t)
        n += k
    return t, n
