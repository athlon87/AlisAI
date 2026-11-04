"""WIKI: il «second brain» di Alisa fatto di file di testo che puoi leggere e modificare (idea della «LLM Wiki», in versione AlisAI).

  dati/wiki/raw/        ← ingresso: appunti, trascrizioni, testi grezzi (anche da una cartella condivisa del NAS). Alisa non li riscrive:
                          a lavoro fatto aggiunge solo _COMPILED al nome
  dati/wiki/wiki/       ← la conoscenza: una cartella per argomento (kebab-case), un file per articolo, `indice_wiki.md` per ogni argomento
                          e `indice.md` generale; gli articoli si collegano con [[wikilink]]
  dati/wiki/output/     ← risultati effimeri: rapporti, sintesi, confronti (si possono cancellare)
  dati/wiki/agents.md   ← le regole (modificabili da te): ci puoi aggiungere le tue sotto «Regole personali»
  dati/wiki/log.md      ← il registro delle modifiche, dalla più recente

Tre azioni: COMPILA (da raw a wiki, senza duplicare: se l'articolo c'è già lo aggiorna), CONSULTA (parte dagli indici, apre solo le pagine giuste,
cita gli articoli, dice cosa manca) e CONTROLLA (doppioni, collegamenti rotti, articoli orfani, lacune, indici disallineati: propone, non cambia).

Sicurezza: dati riservati (IBAN, carte, password…) non vengono letti né salvati; niente si cancella (le pagine tolte vanno in `_cestino`, quelle
cambiate lasciano una copia in `_storico`); tutto resta sul tuo server. Struttura ispirata alla «LLM Wiki» di A. Karpathy e al metodo di A. Guadagno.
"""
from __future__ import annotations

import difflib
import json
import logging
import re
import shutil
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from alisai.config import DATA

log = logging.getLogger("wiki")
BASE = DATA / "wiki"
RAW, PAGINE, OUT = BASE / "raw", BASE / "wiki", BASE / "output"
CESTINO, STORICO = BASE / "_cestino", BASE / "_storico"
AGENTS, LOG, VISTI = BASE / "agents.md", BASE / "log.md", BASE / "_visti.json"
ESTENSIONI = {".md", ".txt"}
MAX_TESTO = 6000
INDICE_TEMA = "indice_wiki.md"
_lock = threading.RLock()
MARCA = "## Regole personali"

AGENTS_BASE = """# Regole di Alisa per la sua wiki

Queste regole guidano il lavoro di Alisa sui tuoi appunti. Le puoi leggere e cambiare: aggiungi le tue sotto «Regole personali» (le userà dalla volta dopo).

## Ruolo
Alisa è la bibliotecaria della tua conoscenza: tu porti il materiale e fai le domande, lei fa tutto il lavoro di archivio (sintesi, collegamenti, indici).

## Cartelle
- raw/: l'ingresso. Alisa non lo riscrive: a lavoro fatto aggiunge solo _COMPILED al nome del file.
- wiki/: la conoscenza ordinata, una cartella per argomento (minuscolo, con trattini, in italiano) con il suo indice_wiki.md.
- output/: risultati temporanei (sintesi, confronti). Si possono cancellare; se valgono nel tempo diventano un articolo.

## Come è fatto un articolo
Frontmatter (tags, data_creazione, data_aggiornamento, fonti), titolo, introduzione di 2-4 righe, «Punti chiave» (3-7 punti densi), «Articoli correlati» con [[collegamenti]]
e «Fonti» con i file di raw. Un articolo parla di un solo concetto. Stile chiaro e sintetico, niente preamboli; i termini tecnici si spiegano la prima volta.

## Compila
1. Leggi tutto il file. 2. Scegli l'argomento (riusa uno esistente se c'entra; ne crei uno nuovo solo se il materiale lo giustifica).
3. Cerca prima un articolo simile: se c'è, aggiornalo invece di crearne uno nuovo. 4. Mantieni SOLO i fatti presenti nel testo: non inventare.
5. Collega gli articoli che c'entrano con [[nome-articolo]]. 6. Aggiorna gli indici. 7. Registra tutto nel log. I dati riservati non entrano mai.

## Consulta
Parti dall'indice generale, poi dall'indice dell'argomento, e apri solo gli articoli che servono. Cita gli articoli come [[nome-articolo]].
Se non trovi la risposta, dillo e proponi quali appunti aggiungere per colmare il vuoto.

## Controlla
Cerca doppioni, collegamenti rotti, articoli orfani, argomenti isolati, concetti citati spesso senza articolo, indici disallineati e appunti dimenticati.
Segnala e proponi: non cambiare niente senza il tuo sì.

""" + MARCA + """
(scrivi qui le tue regole, per esempio: «le ricette vanno sempre nell'argomento cucina»)
"""


# ---------------------------------------------------------------- utilità
def slug(t: str, n: int = 60) -> str:
    s = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:n].strip("-")
    return s or "senza-titolo"


def prepara():
    for d in (RAW, PAGINE, OUT, CESTINO, STORICO):
        d.mkdir(parents=True, exist_ok=True)
    if not AGENTS.exists():
        AGENTS.write_text(AGENTS_BASE, encoding="utf-8")
    if not LOG.exists():
        LOG.write_text("# Registro delle modifiche\n\n", encoding="utf-8")


def registra(tipo: str, descrizione: str, modifiche: list[str] | None = None, note: str = "Nessuna anomalia rilevata."):
    """Una registrazione nel log, in cima (le più recenti prima): data e ora, tipo, descrizione, file toccati, note. Solo modifiche davvero eseguite."""
    prepara()
    voce = f"## {datetime.now():%Y-%m-%d %H:%M} - {tipo}\nOperazione: {descrizione}\n" + (("Modifiche:\n" + "\n".join(f"* {m}" for m in modifiche[:40]) + "\n") if modifiche else "") + f"Note: {note}\n\n"
    with _lock:
        t = LOG.read_text(encoding="utf-8", errors="replace")
        i = t.find("\n## ")
        testa, resto = (t[:i + 1], t[i + 1:]) if i >= 0 else (t.rstrip() + "\n\n", "")
        LOG.write_text(testa + voce + resto, encoding="utf-8")


def _dentro(base: Path, rel: str) -> Path:
    p = (base / str(rel).replace("\\", "/").lstrip("/")).resolve()
    if base.resolve() not in p.parents and p != base.resolve():
        raise ValueError("percorso fuori dalla wiki")
    return p


def _privato(testo: str) -> bool:
    from alisai import privacy
    r = privacy.rischio(testo or "")
    return any(x in privacy.ALTO or x == "documento riservato" for x in r)


def _pulito(testo: str) -> str:
    from alisai import privacy
    t = testo
    for tipo, rx in privacy.RX:
        t = rx.sub(f"[{tipo}]", t)
    return t


# ---------------------------------------------------------------- lettura degli articoli
def _senza_front(t: str) -> tuple[str, dict]:
    """(testo senza frontmatter, campi): tags, data_creazione, data_aggiornamento, fonti."""
    campi: dict = {"tags": [], "fonti": []}
    m = re.match(r"(?s)^---\s*\n(.*?)\n---\s*\n", t or "")
    if not m:
        old = re.search(r"(?m)^tag:\s*(.*)$", t or "")   # vecchio formato
        if old:
            campi["tags"] = [x.strip() for x in old.group(1).split(",") if x.strip()]
        return t or "", campi
    for r in m.group(1).splitlines():
        if r.startswith("tags:"):
            campi["tags"] = [x.strip().strip("'\"") for x in r.split(":", 1)[1].strip().strip("[]").split(",") if x.strip()]
        elif re.match(r"data_(creazione|aggiornamento):", r):
            k, v = r.split(":", 1)
            campi[k.strip()] = v.strip()
        elif r.strip().startswith("- "):
            campi["fonti"].append(r.strip()[2:].strip())
    return t[m.end():], campi


def _titolo(testo: str, nome: str) -> str:
    c, _ = _senza_front(testo)
    m = re.search(r"(?m)^#\s+(.+)$", c)
    return (m.group(1).strip() if m else nome.replace("-", " ").capitalize())[:100]


def _in_breve(testo: str) -> str:
    c, _ = _senza_front(testo)
    m = re.search(r"(?s)## In breve\s*\n(.*?)(?:\n## |\Z)", c)   # vecchio formato
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    m = re.search(r"(?s)^#\s+.+?\n\s*\n(.*?)(?:\n\s*\n|\n## |\Z)", c)
    if m and not m.group(1).lstrip().startswith(("##", "-", "argomento:")):
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def _collegamenti(testo: str) -> list[str]:
    out = []
    for m in re.findall(r"\[\[([^\]]+)\]\]", testo or ""):
        dest = m.split("|")[0].strip()
        out.append(slug(dest.split("/")[-1].replace(".md", "")))
    return out


def _pagina_info(p: Path) -> dict:
    t = p.read_text(encoding="utf-8", errors="replace")
    _, campi = _senza_front(t)
    return {"rel": p.relative_to(PAGINE).as_posix(), "argomento": p.parent.name, "titolo": _titolo(t, p.stem), "in_breve": _in_breve(t), "tag": campi["tags"],
            "agg": p.stat().st_mtime, "car": len(t), "link": _collegamenti(t), "fonti": campi["fonti"], "stem": p.stem}


def _articoli() -> list[Path]:
    return [p for p in PAGINE.rglob("*.md") if p.name not in ("indice.md", INDICE_TEMA)]


def elenco() -> list[dict]:
    prepara()
    return sorted((_pagina_info(p) for p in _articoli()), key=lambda x: (x["argomento"], x["titolo"].lower()))


def argomenti() -> list[str]:
    prepara()
    return sorted(d.name for d in PAGINE.iterdir() if d.is_dir())


# ---------------------------------------------------------------- indici (la bussola)
def aggiorna_indici():
    prepara()
    per_arg: dict[str, list[dict]] = {}
    for x in elenco():
        per_arg.setdefault(x["argomento"], []).append(x)
    for arg in list(PAGINE.iterdir()):
        if arg.is_dir() and arg.name not in per_arg:
            (arg / INDICE_TEMA).unlink(missing_ok=True)
    for arg, pagine in per_arg.items():
        righe = [f"# Indice · {arg}", "", f"Wiki su «{arg}»: {len(pagine)} articoli. Leggi la riga di ognuno per capire quale aprire.", "", "## Articoli", ""]
        for x in pagine:
            righe.append(f"- [[{x['stem']}]] — {x['titolo']}: {(x['in_breve'] or 'senza introduzione')[:140]}")
        (PAGINE / arg / INDICE_TEMA).write_text("\n".join(righe) + "\n", encoding="utf-8")
    radice = ["# Indice delle wiki", "", "Un argomento per cartella, in ordine alfabetico. Apri prima l'indice dell'argomento che ti serve.", ""]
    for arg, pagine in sorted(per_arg.items()):
        radice.append(f"- [[{arg}/indice_wiki|{arg}]] ({len(pagine)}): " + "; ".join(x["titolo"] for x in pagine[:6]) + ("…" if len(pagine) > 6 else ""))
    (PAGINE / "indice.md").write_text("\n".join(radice) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- cattura
def cattura(testo: str, titolo: str = "") -> str:
    """Mette un appunto grezzo in raw (verrà ordinato alla prossima compilazione)."""
    prepara()
    t = (testo or "").strip()
    if len(t) < 3:
        raise ValueError("testo vuoto")
    nome = f"{datetime.now():%Y%m%d-%H%M%S}-{slug(titolo or t[:40], 40)}.md"
    (RAW / nome).write_text((f"# {titolo.strip()}\n\n" if titolo.strip() else "") + t + "\n", encoding="utf-8")
    return nome


def _visti() -> dict:
    try:
        return json.loads(VISTI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _segna_visto(p: Path):
    v = _visti()
    v[str(p)] = f"{p.stat().st_mtime:.0f}:{p.stat().st_size}"
    VISTI.write_text(json.dumps(v), encoding="utf-8")


def _da_elaborare(core) -> list[tuple[Path, bool]]:
    """(file, esterno): raw interno (a lavoro fatto prende _COMPILED nel nome) e cartella condivisa dalle impostazioni (non si tocca: si ricorda l'impronta)."""
    prepara()
    out = [(p, False) for p in sorted(RAW.iterdir()) if p.is_file() and p.suffix.lower() in ESTENSIONI and "_COMPILED" not in p.name and not p.name.startswith("_")]
    est = str(core.cfg.get_path("wiki.inbox", "") or "").strip() if core else ""
    if est:
        try:
            vis = _visti()
            for p in sorted(Path(est).iterdir()):
                if p.is_file() and p.suffix.lower() in ESTENSIONI and "_COMPILED" not in p.name and vis.get(str(p)) != f"{p.stat().st_mtime:.0f}:{p.stat().st_size}":
                    out.append((p, True))
        except OSError:
            log.info("wiki: cartella condivisa non leggibile: %s", est)
    return out


# ---------------------------------------------------------------- compila
def _regole_personali() -> str:
    t = AGENTS.read_text(encoding="utf-8", errors="replace") if AGENTS.exists() else ""
    return t.split(MARCA, 1)[1].strip()[:1200] if MARCA in t else t[:1200]


def _modello(core, testo: str, esistenti: list[str], titoli: list[str]) -> dict | None:
    from alisai import mente
    b = mente._backend(core) if core else None
    if b is None:
        return None
    sistema = ("Sei la bibliotecaria della wiki personale di Alisa. Ti do un testo grezzo: scrivine la scheda. Mantieni SOLO i fatti presenti nel testo, non inventare. "
               "Rispondi SOLO con JSON: {\"titolo\":\"nome del concetto, breve\",\"argomento\":\"una o due parole minuscole\",\"introduzione\":\"2-4 righe\","
               "\"punti_chiave\":[\"3-7 punti densi\"],\"tag\":[\"...\"],\"correlati\":[\"titoli di articoli già esistenti che c'entrano (solo da questo elenco)\"]}. "
               + (f"Argomenti già esistenti (riusane uno se c'entra): {', '.join(esistenti)}. " if esistenti else "Non ci sono ancora argomenti. ")
               + (f"Articoli già esistenti: {'; '.join(titoli[:60])}. " if titoli else "")
               + (f"REGOLE PERSONALI DELL'UTENTE: {_regole_personali()}" if _regole_personali() else ""))
    with core.brain._lease(b.label, b.model, "🌙 Wiki"):
        r = b.chat({"model": str(core.cfg.get_path("modelli.ruoli.mente.modello", "") or "") or b.model, "stream": False, "think": False, "format": "json",
                    "options": {"temperature": 0.1, "num_ctx": 4096}, "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": testo[:MAX_TESTO]}]})
    try:
        d = json.loads(r.get("message", {}).get("content", "{}"))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _lista(v) -> list[str]:
    if isinstance(v, str):
        v = [x for x in re.split(r"\n|;|•", v) if x.strip()]
    return [re.sub(r"\s+", " ", str(x)).strip(" -•*") for x in (v or []) if str(x).strip()][:8]


def _trova_simile(titolo: str, tag: list[str], intro: str, arg: str) -> Path | None:
    """Anti-duplicazione: un articolo già esistente sullo stesso concetto (titolo quasi uguale, o stessi tag e introduzione simile)."""
    migliore, punti = None, 0.0
    for p in _articoli():
        x = _pagina_info(p)
        r = difflib.SequenceMatcher(None, slug(titolo), slug(x["titolo"])).ratio()
        comuni = len({t.lower() for t in tag} & {t.lower() for t in x["tag"]})
        s = max(r if r >= .82 else 0, .9 if comuni >= 2 and difflib.SequenceMatcher(None, intro.lower()[:200], x["in_breve"].lower()[:200]).ratio() >= .55 else 0)
        if s > punti and (x["argomento"] == arg or s >= .82):
            migliore, punti = p, s
    return migliore


def _front(tag: list[str], creazione: str, aggiornamento: str, fonti: list[str]) -> str:
    return "---\ntags: [" + ", ".join(tag[:6]) + f"]\ndata_creazione: {creazione}\ndata_aggiornamento: {aggiornamento}\nfonti:\n" + "\n".join(f"  - {f}" for f in fonti) + "\n---\n"


def _scrivi_articolo(arg: str, titolo: str, intro: str, punti: list[str], tag: list[str], correlati: list[str], fonte: str, originale: str) -> tuple[Path, bool]:
    """Crea l'articolo, oppure (se c'è già un articolo sullo stesso concetto) lo aggiorna senza perdere niente. Ritorna (file, creato)."""
    oggi = f"{datetime.now():%Y-%m-%d}"
    esistente = _trova_simile(titolo, tag, intro, arg)
    if esistente is not None:
        STORICO.mkdir(parents=True, exist_ok=True)
        shutil.copy2(esistente, STORICO / f"{esistente.parent.name}-{esistente.stem}-{datetime.now():%Y%m%d-%H%M%S}.md")
        t = esistente.read_text(encoding="utf-8", errors="replace")
        corpo, campi = _senza_front(t)
        nuovi = [x for x in punti if not any(difflib.SequenceMatcher(None, x.lower(), y.lower()).ratio() > .8 for y in re.findall(r"(?m)^- (.+)$", corpo))]
        if nuovi:
            if re.search(r"(?m)^## Punti chiave\s*$", corpo):
                corpo = re.sub(r"(## Punti chiave[ \t]*\n(?:- [^\n]*\n)*)", lambda m: m.group(1) + "\n".join(f"- {x}" for x in nuovi) + "\n", corpo, count=1)
            else:
                corpo = corpo.rstrip() + "\n\n## Punti chiave\n" + "\n".join(f"- {x}" for x in nuovi) + "\n"
        for c in correlati:   # nuovi collegamenti
            if f"[[{slug(c)}]]" not in corpo and slug(c) != esistente.stem:
                corpo = (corpo.replace("## Fonti", f"## Articoli correlati\n- [[{slug(c)}]]\n\n## Fonti", 1) if "## Fonti" in corpo else corpo.rstrip() + f"\n\n## Articoli correlati\n- [[{slug(c)}]]\n") if "## Articoli correlati" not in corpo else re.sub(r"(## Articoli correlati[ \t]*\n(?:- [^\n]*\n)*)", lambda m: m.group(1) + f"- [[{slug(c)}]]\n", corpo, count=1)
        fonti = campi["fonti"] + ([fonte] if fonte not in campi["fonti"] else [])
        corpo = re.sub(r"## Fonti[ \t]*\n(?:- [^\n]*\n)*", lambda m: "## Fonti\n" + "\n".join(f"- {f}" for f in fonti) + "\n", corpo, count=1) if "## Fonti" in corpo else corpo.rstrip() + "\n\n## Fonti\n" + "\n".join(f"- {f}" for f in fonti) + "\n"
        corpo = corpo.rstrip() + f"\n\n### Testo originale · {fonte} · {oggi}\n{originale}\n"
        esistente.write_text(_front(sorted(set(campi["tags"] + tag))[:6], campi.get("data_creazione", oggi), oggi, fonti) + corpo, encoding="utf-8")
        return esistente, False
    cart = PAGINE / slug(arg, 30)
    cart.mkdir(parents=True, exist_ok=True)
    p = cart / f"{slug(titolo)}.md"
    gia = p.exists()
    corpo = (f"# {titolo}\n\n{intro}\n\n## Punti chiave\n" + "\n".join(f"- {x}" for x in punti[:7]) + "\n"
             + ("\n## Articoli correlati\n" + "\n".join(f"- [[{slug(c)}]]" for c in correlati[:6]) + "\n" if correlati else "")
             + f"\n## Fonti\n- {fonte}\n\n## Testo originale\n{originale}\n")
    if gia:
        STORICO.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, STORICO / f"{p.parent.name}-{p.stem}-{datetime.now():%Y%m%d-%H%M%S}.md")
    p.write_text(_front(tag, oggi, oggi, [fonte]) + corpo, encoding="utf-8")
    return p, not gia


def compila(core, on=lambda m: None) -> dict:
    """Ordina tutti i file in attesa. Ritorna {elaborati, saltati, pagine:[...]}."""
    prepara()
    esito = {"elaborati": 0, "saltati": 0, "pagine": []}
    modifiche: list[str] = []
    anomalie: list[str] = []
    for p, esterno in _da_elaborare(core):
        try:
            testo = p.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if len(testo) < 10:
            continue
        if _privato(testo):
            anomalie.append(f"{p.name}: contiene dati riservati, non ordinato nella wiki")
            esito["saltati"] += 1
            if esterno:
                _segna_visto(p)
            else:
                (RAW / "_saltati").mkdir(exist_ok=True)
                shutil.move(str(p), RAW / "_saltati" / p.name)
            continue
        testo = _pulito(testo)
        on(f"ordino «{p.name}»…")
        d = None
        try:
            d = _modello(core, testo, argomenti(), [x["titolo"] for x in elenco()])
        except Exception:  # noqa: BLE001
            log.info("wiki: modello non disponibile per %s", p.name, exc_info=True)
        primo = next((r.strip("# ").strip() for r in testo.splitlines() if r.strip()), p.stem)
        titolo = re.sub(r"\s+", " ", str((d or {}).get("titolo") or primo))[:90]
        arg = slug(str((d or {}).get("argomento") or "varie"), 30)
        intro = re.sub(r"\s+", " ", str((d or {}).get("introduzione") or testo[:300])).strip()[:600]
        punti = _lista((d or {}).get("punti_chiave")) or [intro[:160]]
        tag = [str(x).strip().lower()[:24] for x in ((d or {}).get("tag") or []) if str(x).strip()][:6]
        esistenti = {x["titolo"].lower(): x["stem"] for x in elenco()}
        correlati = [esistenti[str(c).lower()] for c in ((d or {}).get("correlati") or []) if str(c).lower() in esistenti][:5]
        fonte = f"raw/{p.stem}_COMPILED{p.suffix}" if not esterno else f"{p.name} (cartella condivisa)"
        pagina, creato = _scrivi_articolo(arg, titolo, intro, punti, tag, correlati, fonte, testo[:20000])
        rel = pagina.relative_to(PAGINE).as_posix()
        modifiche.append(f"{'Creato' if creato else 'Aggiornato'} wiki/{rel} (da {p.name})" + ("" if d else " [senza modello: riassunto semplice]"))
        try:   # l'articolo entra anche nella ricerca per significato dei documenti (cerca_documenti lo trova per concetto)
            from alisai.tools import REGISTRY
            arch = REGISTRY.context.get("archivio")
            if arch is not None:
                arch.aggiungi_testo(f"Wiki · {titolo}", f"{intro}\n\n{testo[:4000]}")
        except Exception:  # noqa: BLE001
            log.debug("wiki: indicizzazione per significato non riuscita", exc_info=True)
        if esterno:
            _segna_visto(p)
        else:
            nuovo = p.with_name(f"{p.stem}_COMPILED{p.suffix}")
            p.rename(nuovo)
            modifiche.append(f"Rinominato raw/{p.name} in {nuovo.name}")
        esito["elaborati"] += 1
        esito["pagine"].append(rel)
    if esito["elaborati"] or esito["saltati"]:
        aggiorna_indici()
        modifiche.append("Aggiornati gli indici (indice.md e indice_wiki.md degli argomenti toccati)")
        registra("Compile", f"Compilazione di {esito['elaborati']} appunti" + (f" ({esito['saltati']} saltati)" if esito["saltati"] else "") + ".", modifiche,
                 "; ".join(anomalie) or "Nessuna anomalia rilevata.")
    return esito


# ---------------------------------------------------------------- consulta
def consulta(domanda: str, k: int = 3) -> list[dict]:
    """Parte dagli indici: dà un punteggio a titolo, tag e introduzione di ogni articolo e apre solo i migliori."""
    parole = {w for w in re.findall(r"\w{4,}", (domanda or "").lower())}
    if not parole:
        return []
    ris = []
    for x in elenco():
        testo = f"{x['titolo']} {' '.join(x['tag'])} {x['argomento']} {x['in_breve']}".lower()
        punti = sum(3 if w in x["titolo"].lower() else 1 for w in parole if w in testo or (len(w) > 5 and w[:5] in testo))
        if punti:
            ris.append((punti, x))
    ris.sort(key=lambda t: -t[0])
    out = []
    for punti, x in ris[:k]:
        t = (PAGINE / x["rel"]).read_text(encoding="utf-8", errors="replace")
        c, _ = _senza_front(t)
        pk = re.search(r"(?s)## Punti chiave\s*\n((?:- .*\n?)*)", c)
        out.append({"rel": x["rel"], "stem": x["stem"], "titolo": x["titolo"], "punti": punti, "estratto": ((x["in_breve"] + " " + (pk.group(1).replace("\n", " ") if pk else "")).strip() or c[:500])[:800]})
    return out


def leggi(rel: str) -> str:
    p = _dentro(PAGINE, rel)
    if not p.is_file():
        raise FileNotFoundError("pagina non trovata")
    return p.read_text(encoding="utf-8", errors="replace")


def salva_pagina(rel: str, testo: str):
    p = _dentro(PAGINE, rel)
    if p.suffix != ".md" or p.name in ("indice.md", INDICE_TEMA) or _privato(testo):
        raise ValueError("pagina non valida o con dati riservati")
    STORICO.mkdir(parents=True, exist_ok=True)
    esisteva = p.exists()
    if esisteva:
        shutil.copy2(p, STORICO / f"{p.parent.name}-{p.stem}-{datetime.now():%Y%m%d-%H%M%S}.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(testo, encoding="utf-8")
    aggiorna_indici()
    registra("Aggiornamento", "Pagina modificata a mano." if esisteva else "Pagina creata a mano.", [f"{'Modificato' if esisteva else 'Creato'} wiki/{rel}", "Aggiornati gli indici"])


def elimina(rel: str):
    p = _dentro(PAGINE, rel)
    if not p.is_file() or p.name in ("indice.md", INDICE_TEMA):
        raise FileNotFoundError("pagina non trovata")
    CESTINO.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), CESTINO / f"{p.parent.name}-{p.stem}-{datetime.now():%Y%m%d-%H%M%S}.md")
    aggiorna_indici()
    registra("Manutenzione", "Articolo tolto (copia nel cestino).", [f"Eliminato wiki/{rel}", "Aggiornati gli indici"])


def salva_agents(testo: str):
    prepara()
    if len(testo) > 12000:
        raise ValueError("troppo lungo")
    shutil.copy2(AGENTS, STORICO / f"agents-{datetime.now():%Y%m%d-%H%M%S}.md")
    AGENTS.write_text(testo, encoding="utf-8")
    registra("Manutenzione", "Regole (agents.md) modificate a mano.", ["Modificato agents.md"])


def archivia(titolo: str, testo: str, dove: str = "output") -> str:
    """Salva un'analisi o una sintesi: in output/ (risultato puntuale, cancellabile) o in raw/ perché diventi un articolo alla prossima compilazione."""
    prepara()
    if _privato(testo):
        raise ValueError("contiene dati riservati")
    nome = f"{datetime.now():%Y%m%d-%H%M}-{slug(titolo, 40)}.md"
    if dove == "wiki":
        (RAW / nome).write_text(f"# {titolo}\n\n{testo.strip()}\n", encoding="utf-8")
        return f"raw/{nome} (diventerà un articolo alla prossima compilazione)"
    (OUT / nome).write_text(f"# {titolo}\n\n{testo.strip()}\n", encoding="utf-8")
    registra("Manutenzione", "Risultato salvato in output.", [f"Creato output/{nome}"])
    return f"output/{nome}"


# ---------------------------------------------------------------- controlla (audit)
def controlla(core=None, scrivi: bool = True) -> dict:
    """Health-check: propone, non cambia. Problemi raggruppati per categoria, ognuno con un suggerimento concreto."""
    prepara()
    pagine = elenco()
    per: dict[str, list[str]] = {}

    def p(cat: str, msg: str):
        per.setdefault(cat, []).append(msg)
    stems = {x["stem"] for x in pagine} | {slug(x["titolo"]) for x in pagine}
    entranti: dict[str, int] = {x["stem"]: 0 for x in pagine}
    mancanti: dict[str, int] = {}
    titoli: dict[str, list[str]] = {}
    for x in pagine:
        titoli.setdefault(x["titolo"].lower(), []).append(x["rel"])
        if not x["in_breve"]:
            p("Articoli incompleti", f"{x['rel']}: manca l'introduzione → riscrivi le prime righe.")
        if time.time() - x["agg"] > 365 * 86400:
            p("Contenuti vecchi", f"{x['rel']}: non aggiornato da più di un anno → verifica se è ancora vero.")
        for l in x["link"]:
            if l in stems:
                for y in pagine:
                    if l in (y["stem"], slug(y["titolo"])):
                        entranti[y["stem"]] += 1
            else:
                mancanti[l] = mancanti.get(l, 0) + 1
                p("Collegamenti rotti", f"{x['rel']} punta a [[{l}]] che non esiste → crea l'articolo o correggi il link.")
    for t, r in titoli.items():
        if len(r) > 1:
            p("Doppioni", f"Titolo «{t}» in {', '.join(r)} → unisci in un solo articolo.")
    for i, a in enumerate(pagine):
        for b in pagine[i + 1:]:
            if a["in_breve"] and b["in_breve"] and difflib.SequenceMatcher(None, a["in_breve"].lower(), b["in_breve"].lower()).ratio() > .85:
                p("Doppioni", f"{a['rel']} e {b['rel']} si sovrappongono → candidati al merge.")
    for x in pagine:
        if len(pagine) > 3 and entranti[x["stem"]] == 0 and not x["link"]:
            p("Articoli orfani", f"{x['rel']}: nessun collegamento in entrata né in uscita → collegalo a un articolo affine.")
    temi = {x["argomento"] for x in pagine}
    if len(temi) > 2:
        for t in temi:
            if not any(any(l in {y["stem"] for y in pagine if y["argomento"] != t} for l in x["link"]) for x in pagine if x["argomento"] == t):
                p("Argomenti isolati", f"«{t}» non rimanda a nessun altro argomento → aggiungi collegamenti dove c'entra.")
    for l, n in sorted(mancanti.items(), key=lambda kv: -kv[1]):
        if n >= 2:
            p("Lacune", f"«{l}» è citato {n} volte ma non ha un articolo → scrivi un articolo (o aggiungi un appunto in raw).")
    for arg in argomenti():
        ind = PAGINE / arg / INDICE_TEMA
        testo = ind.read_text(encoding="utf-8", errors="replace") if ind.exists() else ""
        for x in (y for y in pagine if y["argomento"] == arg):
            if f"[[{x['stem']}]]" not in testo:
                p("Indici disallineati", f"{x['rel']} non è in {arg}/{INDICE_TEMA} → rigenera gli indici.")
        for l in re.findall(r"\[\[([^\]|]+)", testo):
            if slug(l) not in stems:
                p("Indici disallineati", f"{arg}/{INDICE_TEMA} cita [[{l}]] che non c'è più → rigenera gli indici.")
    vecchi = [q.name for q in RAW.iterdir() if q.is_file() and "_COMPILED" not in q.name and not q.name.startswith("_") and time.time() - q.stat().st_mtime > 7 * 86400]
    if vecchi:
        p("Appunti dimenticati", f"In raw da più di una settimana: {', '.join(vecchi[:5])} → premi «Ordina adesso».")
    problemi = [f"{cat}: {m}" for cat, ms in per.items() for m in ms]
    nome = f"controllo-{datetime.now():%Y-%m-%d}.md"
    if scrivi:
        OUT.mkdir(parents=True, exist_ok=True)
        corpo = "\n".join(f"## {cat} ({len(ms)})\n" + "\n".join(f"- {m}" for m in ms) + "\n" for cat, ms in per.items())
        (OUT / nome).write_text(f"# Controllo della wiki · {datetime.now():%d/%m/%Y}\n\n{len(pagine)} articoli in {len(temi)} argomenti. Alisa propone, non cambia niente senza il tuo sì.\n\n"
                                + (corpo if per else "Tutto in ordine: nessun problema trovato.\n"), encoding="utf-8")
        registra("Audit", f"Controllo della wiki: {len(problemi)} segnalazioni.", [f"Creato output/{nome}"], "Nessuna modifica applicata: le correzioni aspettano la tua conferma.")
    return {"pagine": len(pagine), "problemi": problemi, "categorie": {c: len(m) for c, m in per.items()}, "file": nome}


def stato() -> dict:
    prepara()
    t = LOG.read_text(encoding="utf-8", errors="replace")
    voci = [(m.group(1), m.group(2).strip()) for m in re.finditer(r"(?m)^## (.+?)\n(?:Operazione:\s*)?(.*)$", t)]
    return {"in_attesa": sum(1 for q in RAW.iterdir() if q.is_file() and "_COMPILED" not in q.name and not q.name.startswith("_")), "pagine": elenco(), "argomenti": argomenti(),
            "log": [f"- {a} · {b}" for a, b in voci][:25][::-1], "agents": AGENTS.read_text(encoding="utf-8", errors="replace"),
            "rapporti": sorted((q.name for q in OUT.glob("*.md")), reverse=True)[:5]}


def riepilogo_settimana() -> str:
    """Testo per Telegram: cosa è entrato in wiki negli ultimi 7 giorni e cosa segnala il controllo."""
    prepara()
    nuove = [x for x in elenco() if time.time() - x["agg"] < 7 * 86400]
    c = controlla(None)
    r = [f"📚 La tua wiki questa settimana: {len(nuove)} articoli nuovi o aggiornati, {c['pagine']} in totale."]
    r += [f"• {x['titolo']} ({x['argomento']})" for x in nuove[:8]]
    attesa = stato()["in_attesa"]
    if attesa:
        r.append(f"⏳ {attesa} appunti aspettano di essere ordinati.")
    r.append(f"🔎 Controllo: {len(c['problemi'])} segnalazioni" + (" (" + ", ".join(f"{n} {k.lower()}" for k, n in list(c["categorie"].items())[:4]) + ")." if c["problemi"] else "."))
    return "\n".join(r)


# ---------------------------------------------------------------- pianificazione
class Wiki:
    def __init__(self, core):
        self.core = core
        self.th: threading.Thread | None = None
        self.stato = {"attiva": False, "fase": "", "fine": 0}
        threading.Thread(target=self._pianifica, daemon=True, name="wiki-notte").start()

    def _c(self, k, d):
        return self.core.cfg.get_path("wiki." + k, d)

    def _inattiva_da_min(self) -> float:
        try:
            r = self.core.brain.memory._q("SELECT MAX(quando) AS m FROM cronologia")
            q = float(r[0]["m"] or 0) if r else 0.0
        except Exception:  # noqa: BLE001
            q = 0.0
        return (time.time() - q) / 60 if q else 9999.0

    def _pianifica(self):
        time.sleep(180)
        ultimo_giorno, ultima_sett = "", ""
        while True:
            try:
                time.sleep(60)
                if self._c("attiva", True) not in (True, "true", "True", 1) or (self.th and self.th.is_alive()):
                    continue
                from alisai import notte
                if notte.occupata(self.core) in ("palestra", "rebrain", "maratona"):
                    continue
                m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(self._c("ora", "04:30")))
                h0 = int(m[1]) * 60 + int(m[2]) if m else 270
                adesso = datetime.now()
                n, oggi = adesso.hour * 60 + adesso.minute, f"{adesso:%Y-%m-%d}"
                if h0 <= n < h0 + 180 and oggi != ultimo_giorno and self._inattiva_da_min() >= 30:
                    ultimo_giorno = oggi
                    self.avvia(settimana=(adesso.weekday() == 6 and f"{adesso:%G-%V}" != ultima_sett))
                    if adesso.weekday() == 6:
                        ultima_sett = f"{adesso:%G-%V}"
            except Exception:  # noqa: BLE001
                log.debug("wiki: pianificazione", exc_info=True)

    def avvia(self, settimana: bool = False) -> dict:
        if self.th and self.th.is_alive():
            return {"ok": False, "errore": "Un lavoro è già in corso."}
        self.th = threading.Thread(target=self._corri, args=(settimana,), daemon=True, name="wiki")
        self.th.start()
        return {"ok": True}

    def _corri(self, settimana: bool):
        self.stato.update(attiva=True, fase="ordino gli appunti…")
        try:
            e = compila(self.core, lambda m: self.stato.update(fase=m))
            self.stato["fase"] = f"{e['elaborati']} appunti ordinati" + (f", {e['saltati']} saltati (dati riservati)" if e["saltati"] else "")
            if settimana and self._c("riepilogo", True) in (True, "true", "True", 1):
                from alisai import telegram
                owner = str(self.core.cfg.get("nome_utente", ""))
                testo = riepilogo_settimana()
                if telegram._token():
                    for cid in [int(c) for c, u in telegram.chats().items() if u == owner] or [int(c) for c in telegram.chats()]:
                        telegram._scrivi(cid, testo, True)
        except Exception as e:  # noqa: BLE001
            log.warning("wiki: lavoro fallito", exc_info=True)
            self.stato["fase"] = f"errore: {str(e)[:100]}"
        finally:
            self.stato.update(attiva=False, fine=time.time())


_istanza: Wiki | None = None


def get(core) -> Wiki:
    global _istanza
    if _istanza is None:
        _istanza = Wiki(core)
    return _istanza
