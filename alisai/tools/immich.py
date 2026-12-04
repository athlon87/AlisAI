"""Strumenti di Immich per Alisa: cercare le foto/video della libreria di casa e mandarli in chat (Telegram o app).

Sola lettura su Immich (nessuna modifica o cancellazione). La chiave API sta in dati/media.json (non qui).
"""
from __future__ import annotations

import re
import tempfile
import time
from pathlib import Path

import requests

from alisai.tools import REGISTRY, tool

_NON_CONF = ("Immich non è collegato ad Alisa: serve una chiave API (Immich → Impostazioni account → Chiavi API, "
             "permessi asset.read, asset.view, asset.download, album.read) da inserire nell'app, in Media → Immich.")


def _media():
    from alisai import media
    return media


_IT_EN = {"gatto": "cat", "gatta": "cat", "gatti": "cats", "gattino": "kitten", "cane": "dog", "cani": "dogs", "cagnolino": "puppy",
          "mare": "sea beach", "spiaggia": "beach", "montagna": "mountain", "neve": "snow", "tramonto": "sunset", "cibo": "food",
          "torta": "cake", "compleanno": "birthday party", "bambino": "child", "bambina": "child", "bambini": "children",
          "macchina": "car", "auto": "car", "moto": "motorcycle", "fiori": "flowers", "fiore": "flower", "albero": "tree",
          "lago": "lake", "città": "city", "citta": "city", "documento": "document", "scontrino": "receipt", "schermata": "screenshot"}


def _in_inglese(t: str) -> str:
    """Rete di sicurezza: se Alisa ha scritto la ricerca in italiano, traduce le parole più comuni."""
    return " ".join(_IT_EN.get(w, w) for w in re.findall(r"[\wàèéìòù']+", t.lower())) or t


def _riga(a: dict, i: int) -> str:
    quando = (a.get("fileCreatedAt") or a.get("localDateTime") or "")[:16].replace("T", " ")
    tipo = "video" if a.get("type") == "VIDEO" else "foto"
    return f"{i}. [{tipo}] {a.get('originalFileName') or a['id']} — {quando}\n   id: {a['id']}"


@tool("Manda su Telegram le ULTIME foto o video caricati su Immich (i più recenti per data di caricamento), in un solo passo. "
      "Usalo per 'mandami l'ultima foto', 'gli ultimi 3 video', 'l'ultima foto che ho caricato'.",
      quante="Quante (1-5)", tipo="foto, video o vuoto = entrambi",
      testo="Se l'utente vuole foto di un SOGGETTO (un gatto, il mare…) scrivilo qui IN INGLESE; vuoto = le ultime caricate")
def immich_manda_ultime(quante: int = 1, tipo: str = "", testo: str = "") -> str:
    elenco = immich_cerca(testo, tipo, max(1, min(int(quante or 1), 5)))
    ids = [r.strip()[4:] for r in elenco.splitlines() if r.strip().startswith("id: ")]
    if not ids:
        return elenco
    return " ".join(immich_invia(i) for i in ids)


@tool("Cerca nella libreria Immich di casa (foto e video del telefono, backup). Senza testo dà le ULTIME caricate "
      "('l'ultima foto', 'gli ultimi video'); con un testo cerca per SIGNIFICATO ('mare', 'compleanno in famiglia', "
      "'il gatto'). Poi usa immich_invia con l'id scelto.",
      testo="Cosa cercare, SCRITTO IN INGLESE perché il riconoscimento di Immich capisce solo l'inglese (es. 'cat', 'sea "
            "at sunset', 'birthday party'); vuoto = le più recenti", tipo="foto, video o vuoto = entrambi",
      quante="Quanti risultati (1-10)")
def immich_cerca(testo: str = "", tipo: str = "", quante: int = 3) -> str:
    m = _media()
    if not m.configurato("immich"):
        return _NON_CONF
    n = max(1, min(int(quante or 3), 10))
    if re.fullmatch(r"(?:l[ae']?\s*|gli\s+|le\s+|i\s+)?(?:ultim\w*|recent\w*|nuov\w*)?\s*(?:foto|video|immagin\w*|file)?\s*(?:caricat\w*|su immich|di immich)?", (testo or "").strip().lower()):
        testo = ""   # «l'ultima foto», «le più recenti»…: non è un soggetto da cercare, è «le più recenti»
    t = (tipo or "").strip().lower()
    filtro = {"type": "VIDEO"} if t.startswith("vid") else {"type": "IMAGE"} if t.startswith("fot") or t.startswith("imm") else {}
    try:
        if (testo or "").strip():
            r = m._imm("/search/smart", "POST", json={"query": _in_inglese(testo.strip()), "size": n + 5, **filtro})
        else:
            # "ultime caricate" = per data di CARICAMENTO (createdAt), non di scatto: Immich ordina per scatto,
            # quindi prendo quelle caricate di recente e le riordino io; se non ce ne sono, allargo la finestra.
            from datetime import datetime, timedelta, timezone
            r = None
            for giorni in (2, 14, 120, 0):
                corpo = {"size": 200, "page": 1, "order": "desc", "withDeleted": False, **filtro}
                if giorni:
                    corpo["createdAfter"] = (datetime.now(timezone.utc) - timedelta(days=giorni)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
                r = m._imm("/search/metadata", "POST", json=corpo)
                if r.status_code != 200 or r.json().get("assets", {}).get("items"):
                    break
    except requests.RequestException as e:
        return f"Immich non risponde: {str(e)[:100]}"
    if r.status_code in (401, 403):
        return "Immich rifiuta la chiave: controlla i permessi (asset.read) o creane una nuova."
    if r.status_code != 200:
        return f"Immich ha risposto {r.status_code}."
    visti: set = set()
    items = [a for a in r.json().get("assets", {}).get("items", []) if not (a["id"] in visti or visti.add(a["id"]))]
    if not (testo or "").strip():
        items.sort(key=lambda a: a.get("createdAt") or a.get("fileCreatedAt") or "", reverse=True)
    items = items[:n]
    if not items:
        return "Su Immich non ho trovato niente."
    return "\n".join(_riga(a, i + 1) for i, a in enumerate(items))


@tool("Manda su Telegram, a chi sta chiedendo, una foto o un video di Immich trovato con immich_cerca (fino a 50 MB). "
      "Dopo l'invio conferma in modo breve; non dire di averlo mandato se lo strumento non lo conferma.",
      id="L'id esatto restituito da immich_cerca", originale="true = qualità piena (come documento)")
def immich_invia(id: str, originale: bool = False) -> str:
    from urllib.parse import quote

    from alisai import telegram
    m = _media()
    if not m.configurato("immich"):
        return _NON_CONF
    a = quote(str(id).strip(), safe="")
    try:
        info = m._imm(f"/assets/{a}")
        if info.status_code != 200:
            return "Non trovo quell'elemento su Immich."
        d = info.json()
        video = d.get("type") == "VIDEO"
        nome = d.get("originalFileName") or f"{id}.jpg"
        # foto: la versione "preview" (JPEG leggero) se non serve l'originale; video: sempre l'originale
        url = f"/assets/{a}/original" if (video or originale) else f"/assets/{a}/thumbnail?size=preview"
        r = m._imm(url, headers={"Accept": "*/*"}, stream=True)
        if r.status_code != 200:
            return f"Immich non mi dà il file (risposta {r.status_code})."
        cartella = Path(tempfile.mkdtemp(prefix="immich_"))
        if not video and not originale:
            nome = Path(nome).stem + ".jpg"
        p = cartella / Path(nome).name
        with p.open("wb") as f:
            for blocco in r.iter_content(262144):
                f.write(blocco)
    except requests.RequestException as e:
        return f"Immich non risponde: {str(e)[:100]}"
    try:
        utente = REGISTRY.context["cfg"].get("nome_utente", "")
        dest = [int(cid) for cid, u in telegram.chats().items() if u == utente]
        if not dest:
            return "Non c'è una chat Telegram collegata per questa persona: collegala dalla finestra Account dell'app."
        return " ".join(telegram.invia_file(cid, p, originale=originale or video) for cid in dest)
    finally:
        try:
            p.unlink(missing_ok=True)
            cartella.rmdir()
        except OSError:
            pass
