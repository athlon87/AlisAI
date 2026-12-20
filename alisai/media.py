"""Centro multimediale di Alisa: radio online, musica/video/foto del NAS (sola lettura), Immich e Jellyfin.

Tutto passa dal server di Alisa: il browser non conosce mai le chiavi di Immich/Jellyfin (stanno in dati/media.json).
Il NAS e' sempre in SOLA LETTURA e si legge solo dentro le cartelle consentite (nas.ammesso / radici).
Servizi esterni: solo Radio Browser (ricerca delle radio) e, se l'utente li configura, Immich e Jellyfin di casa.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import quote, urlparse

import requests
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

from alisai.config import DATA

log = logging.getLogger("media")

FILE = DATA / "media.json"
CACHE_MINI = DATA / "media_mini"
WEB = Path(__file__).parent / "web"
_lock = threading.Lock()

MIRROR_RADIO = ["https://de1.api.radio-browser.info", "https://nl1.api.radio-browser.info", "https://at1.api.radio-browser.info"]
UA = {"User-Agent": "AlisAI/2.0b (assistente personale)"}
MAX_VOCI = 2000

FOTO = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff"}
VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
AUDIO = {".mp3", ".flac", ".wav", ".m4a", ".ogg", ".opus", ".aac", ".wma", ".aiff"}
DOCUMENTI = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".txt", ".rtf", ".csv", ".epub", ".md"}
INLINE = {".pdf", ".txt", ".csv", ".md", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".mp4", ".webm", ".m4v", ".mov", ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".opus", ".aac"}


# ------------------------------------------------------------------ impostazioni (dati/media.json)
def carica() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def salva(d: dict) -> None:
    with _lock:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, FILE)


def _servizio(nome: str) -> dict:
    s = carica().get(nome) or {}
    return {"url": str(s.get("url", "")).rstrip("/"), "key": str(s.get("key", "")), "utente": str(s.get("utente", ""))}


def configurato(nome: str) -> bool:
    s = _servizio(nome)
    return bool(s["url"] and s["key"] and s["url"].startswith(("http://", "https://")))


# ------------------------------------------------------------------ utilita'
def tipo_di(nome: str) -> str:
    e = os.path.splitext(nome)[1].lower()
    return "foto" if e in FOTO else "video" if e in VIDEO else "audio" if e in AUDIO else "documento" if e in DOCUMENTI else "altro"


def _riservato(testo: str) -> bool:
    try:
        from alisai import privacy
        return privacy.file_riservato(testo)
    except Exception:  # noqa: BLE001
        return False


def _ip_privato(host: str) -> bool:
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return True
    except (OSError, ValueError):
        return True
    return False


# ------------------------------------------------------------------ NAS (sola lettura)
def _radice_dir(nas, rel: str) -> Path | None:
    rel = (rel or "").replace("\\", "/").strip("/")
    for r in nas.radici:
        base = Path(r).resolve()
        try:
            cand = (base / rel).resolve()
        except OSError:
            continue
        if cand.is_dir() and (cand == base or base in cand.parents):
            return cand
    return None


def _rel(nas, p: Path) -> str:
    for r in nas.radici:
        base = Path(r).resolve()
        if p == base:
            return ""
        if base in p.parents:
            return p.relative_to(base).as_posix()
    return p.name


def ls_nas(nas, rel: str, q: str = "") -> dict:
    d = _radice_dir(nas, rel)
    if d is None:
        raise HTTPException(404, "cartella non disponibile")
    voci, q = [], (q or "").lower()
    try:
        with os.scandir(d) as it:
            for e in it:
                if e.name.startswith(".") or (q and q not in e.name.lower()):
                    continue
                try:
                    cartella = e.is_dir(follow_symlinks=False)
                    if not cartella and not e.is_file(follow_symlinks=False):
                        continue
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                r = f"{rel.strip('/')}/{e.name}".strip("/")
                voci.append({"nome": e.name, "id": r, "tipo": "cartella" if cartella else tipo_di(e.name),
                             "size": 0 if cartella else st.st_size, "data": int(st.st_mtime), "riservato": _riservato(r)})
                if len(voci) >= MAX_VOCI:
                    break
    except OSError as e:
        raise HTTPException(404, f"cartella non leggibile: {e.strerror}")
    voci.sort(key=lambda v: (v["tipo"] != "cartella", v["nome"].lower()))
    return {"sorgente": "nas", "percorso": _rel(nas, d), "voci": voci}


def miniatura_nas(nas, rel: str, lato: int = 256) -> Path | None:
    """Miniatura JPEG in cache (dati/media_mini, rigenerabile). None se non si puo' (formato non supportato o Pillow assente)."""
    f = nas.ammesso(rel)
    if f is None or tipo_di(f.name) != "foto" or _riservato(rel):
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        st = f.stat()
        chiave = hashlib.sha1(f"{f}|{st.st_mtime_ns}|{lato}".encode()).hexdigest()
        out = CACHE_MINI / chiave[:2] / f"{chiave}.jpg"
        if out.is_file():
            return out
        with Image.open(f) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((lato, lato))
            out.parent.mkdir(parents=True, exist_ok=True)
            im.convert("RGB").save(out, "JPEG", quality=78)
        return out
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ radio (Radio Browser)
_stazioni: dict[str, dict] = {}
_mirror_ok: list[str] = []


def _radio_get(percorso: str, params: dict) -> list:
    ordine = _mirror_ok + [m for m in MIRROR_RADIO if m not in _mirror_ok]
    ultimo = None
    for m in ordine:
        try:
            r = requests.get(m + percorso, params=params, headers=UA, timeout=8)
            if r.status_code == 200:
                _mirror_ok[:] = [m]
                return r.json()
            ultimo = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            ultimo = str(e)
    raise HTTPException(502, f"Radio Browser non risponde ({ultimo})")


def _staz(s: dict) -> dict | None:
    url = (s.get("url_resolved") or s.get("url") or "").strip()
    if not url.startswith(("http://", "https://")) or s.get("hls") or ".m3u8" in url.lower():   # HLS: Chrome/Edge non lo riproducono da soli
        return None
    sid = s.get("stationuuid") or hashlib.sha1(url.encode()).hexdigest()[:16]
    r = {"id": sid, "nome": (s.get("name") or "Radio").strip()[:80], "url": url, "logo": (s.get("favicon") or "")[:300] if str(s.get("favicon") or "").startswith("http") else "",
         "paese": s.get("countrycode") or s.get("country") or "", "codec": s.get("codec") or "", "kbps": s.get("bitrate") or 0}
    _stazioni[sid] = r
    if len(_stazioni) > 800:
        for k in list(_stazioni)[:200]:
            _stazioni.pop(k, None)
    return r


def cerca_radio(q: str = "", paese: str = "", tag: str = "", limite: int = 40) -> list[dict]:
    params = {"limit": max(1, min(limite * 2, 200)), "hidebroken": "true", "order": "clickcount", "reverse": "true"}
    if q:
        params["name"] = q[:80]
    if paese:
        params["countrycode"] = paese[:2].upper()
    if tag:
        params["tag"] = tag[:40]
    out = []
    for s in _radio_get("/json/stations/search", params):
        r = _staz(s)
        if r:
            out.append(r)
    return out[:limite]


def trova_radio(nome: str) -> dict | None:
    """Per Alisa: prima i preferiti (nome contenuto), poi la ricerca su Radio Browser."""
    n = (nome or "").strip().lower()
    for p in carica().get("radio_preferiti", []):
        if n and n in p.get("nome", "").lower():
            return p
    ris = cerca_radio(nome, limite=8)
    return ris[0] if ris else None


def radio_url(sid: str) -> str | None:
    s = _stazioni.get(sid) or next((p for p in carica().get("radio_preferiti", []) if p.get("id") == sid), None)
    return s["url"] if s else None


# ------------------------------------------------------------------ Immich
def _imm(percorso: str, metodo: str = "GET", **kw):
    s = _servizio("immich")
    r = requests.request(metodo, s["url"] + "/api" + percorso, headers={"x-api-key": s["key"], "Accept": "application/json", **kw.pop("headers", {})}, timeout=(5, 30), **kw)
    return r


def _voce_immich(a: dict) -> dict:
    nome = a.get("originalFileName") or a.get("id")
    return {"nome": nome, "id": a["id"], "tipo": "video" if a.get("type") == "VIDEO" else "foto" if a.get("type") == "IMAGE" else "altro",
            "size": 0, "data": _data_iso(a.get("fileCreatedAt") or a.get("localDateTime")), "riservato": False}


def _data_iso(s) -> int:
    try:
        from datetime import datetime
        return int(datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp())
    except (ValueError, TypeError):
        return 0


def ls_immich(p: str, q: str = "") -> dict:
    if not configurato("immich"):
        raise HTTPException(400, "Immich non e' configurato")
    voci: list[dict] = []
    try:
        if not p and not q:
            voci.append({"nome": "Recenti", "id": "recenti", "tipo": "cartella", "size": 0, "data": 0, "riservato": False})
            r = _imm("/albums")
            if r.status_code == 200:
                for a in r.json():
                    voci.append({"nome": a.get("albumName", "Album"), "id": "a:" + a["id"], "tipo": "cartella", "size": a.get("assetCount", 0), "data": _data_iso(a.get("updatedAt")), "riservato": False})
        elif p.startswith("a:"):
            r = _imm("/albums/" + quote(p[2:], safe=""))
            if r.status_code == 200:
                voci = [_voce_immich(a) for a in r.json().get("assets", [])][:MAX_VOCI]
        else:
            corpo = {"size": 200, "page": 1, "order": "desc", "withDeleted": False}
            if q:
                corpo["originalFileName"] = q
            r = _imm("/search/metadata", "POST", json=corpo)
            if r.status_code == 200:
                voci = [_voce_immich(a) for a in r.json().get("assets", {}).get("items", [])]
        if r.status_code in (401, 403):
            raise HTTPException(502, "Immich rifiuta la chiave (servono i permessi asset.read, album.read)")
    except requests.RequestException as e:
        raise HTTPException(502, f"Immich non risponde: {e}")
    return {"sorgente": "immich", "percorso": p, "voci": voci}


# ------------------------------------------------------------------ Jellyfin
_jf_uid: dict = {}


def _jf(percorso: str, **kw):
    s = _servizio("jellyfin")
    return requests.get(s["url"] + percorso, headers={"X-Emby-Token": s["key"], "Accept": "application/json"}, timeout=(5, 30), **kw)


def _jf_utente() -> str:
    s = _servizio("jellyfin")
    k = s["url"] + "|" + s["utente"]
    if k not in _jf_uid:
        r = _jf("/Users")
        if r.status_code != 200:
            raise HTTPException(502, "Jellyfin rifiuta la chiave API")
        utenti = r.json()
        scelto = next((u for u in utenti if s["utente"] and u.get("Name", "").lower() == s["utente"].lower()), utenti[0] if utenti else None)
        if not scelto:
            raise HTTPException(502, "Jellyfin non ha utenti")
        _jf_uid[k] = scelto["Id"]
    return _jf_uid[k]


def _voce_jf(i: dict) -> dict:
    t = i.get("Type", "")
    if i.get("IsFolder") or t in ("Folder", "CollectionFolder", "MusicAlbum", "MusicArtist", "Series", "Season", "BoxSet", "PhotoAlbum", "UserView", "Playlist"):
        tipo = "cartella"
    else:
        tipo = {"Audio": "audio", "Movie": "video", "Episode": "video", "Video": "video", "MusicVideo": "video", "Photo": "foto"}.get(t, "altro")
    nome = i.get("Name", "?")
    if t == "Audio" and i.get("IndexNumber"):
        nome = f"{i['IndexNumber']:02d}. {nome}"
    return {"nome": nome, "id": i["Id"], "tipo": tipo, "size": 0, "data": _data_iso(i.get("DateCreated")), "riservato": False,
            "extra": (i.get("AlbumArtist") or (i.get("Artists") or [""])[0] or "") if tipo == "audio" else ""}


def ls_jellyfin(p: str, q: str = "") -> dict:
    if not configurato("jellyfin"):
        raise HTTPException(400, "Jellyfin non e' configurato")
    try:
        uid = _jf_utente()
        if not p and not q:
            r = _jf(f"/Users/{uid}/Views")
        else:
            par = {"Fields": "DateCreated", "SortBy": "IsFolder,SortName", "SortOrder": "Descending,Ascending", "Limit": MAX_VOCI}
            if q:
                par.update({"SearchTerm": q, "Recursive": "true", "IncludeItemTypes": "Audio,Movie,Episode,Video,Photo,MusicAlbum"})
            else:
                par["ParentId"] = p
            r = _jf(f"/Users/{uid}/Items", params=par)
        if r.status_code != 200:
            raise HTTPException(502, f"Jellyfin risponde {r.status_code}")
        voci = [_voce_jf(i) for i in r.json().get("Items", [])]
    except requests.RequestException as e:
        raise HTTPException(502, f"Jellyfin non risponde: {e}")
    return {"sorgente": "jellyfin", "percorso": p, "voci": voci}


# ------------------------------------------------------------------ proxy con Range (seek)
def _proxy(url: str, headers: dict, range_h: str | None, chiavi_header_in: str = "") -> Response:
    h = dict(headers)
    if range_h:
        h["Range"] = range_h
    try:
        r = requests.get(url, headers=h, stream=True, timeout=(6, 60))
    except requests.RequestException as e:
        raise HTTPException(502, f"origine non raggiungibile: {e}")
    if r.status_code >= 400 and r.status_code != 416:
        r.close()
        raise HTTPException(404 if r.status_code == 404 else 502, f"origine risponde {r.status_code}")
    out = {k: r.headers[k] for k in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges") if k in r.headers}
    return StreamingResponse(r.iter_content(65536), status_code=r.status_code, headers=out, background=BackgroundTask(r.close))


def _origine(s: str, id: str, orig: bool, mini: bool, range_h: str | None) -> Response:
    if s == "immich" and configurato("immich"):
        c = _servizio("immich")
        h = {"x-api-key": c["key"]}
        a = quote(id, safe="")
        if mini:
            return _proxy(f"{c['url']}/api/assets/{a}/thumbnail?size=thumbnail", h, None)
        info = _imm(f"/assets/{a}")
        video = info.status_code == 200 and info.json().get("type") == "VIDEO"
        if video:
            return _proxy(f"{c['url']}/api/assets/{a}/video/playback", h, range_h)
        return _proxy(f"{c['url']}/api/assets/{a}/" + ("original" if orig else "thumbnail?size=preview"), h, range_h)
    if s == "jellyfin" and configurato("jellyfin"):
        c = _servizio("jellyfin")
        h = {"X-Emby-Token": c["key"]}
        a = quote(id, safe="")
        if mini:
            return _proxy(f"{c['url']}/Items/{a}/Images/Primary?maxWidth=256&quality=70", h, None)
        r = _jf(f"/Users/{_jf_utente()}/Items/{a}")
        t = r.json().get("Type", "") if r.status_code == 200 else ""
        if t == "Audio":
            return _proxy(f"{c['url']}/Audio/{a}/stream?static=true", h, range_h)
        if t in ("Movie", "Episode", "Video", "MusicVideo"):
            return _proxy(f"{c['url']}/Videos/{a}/stream?static=true", h, range_h)
        return _proxy(f"{c['url']}/Items/{a}/Images/Primary?maxWidth=1600", h, None)
    raise HTTPException(404, "sorgente non disponibile")


# ------------------------------------------------------------------ più file insieme: uno zip creato mentre si scarica (niente copie su disco)
MAX_ZIP, _zip = 5000, {}


def _nome_zip(nome: str) -> str:
    """Nome sicuro dentro lo zip: niente percorsi assoluti, risalite o caratteri che Windows rifiuta."""
    pezzi = [re.sub(r'[\x00-\x1f<>:"|?*]', "_", x).strip(" .") for x in str(nome).replace("\\", "/").split("/")]
    return "/".join(x[:150] for x in pezzi if x) or "file"


def prepara_zip(nas, s: str, voci: list) -> dict:
    """voci: [{id, tipo, nome}]. Le cartelle (solo NAS) entrano con tutto il contenuto visibile. Ritorna la chiave per scaricare, valida 15 minuti."""
    if s not in ("nas", "immich", "jellyfin") or not isinstance(voci, list) or not voci:
        raise HTTPException(400, "niente da scaricare")
    if s == "nas" and nas is None:
        raise HTTPException(404, "il NAS non e' collegato")
    righe, presi, totale = [], set(), 0

    def metti(nome: str, fonte, size: int = 0):
        nonlocal totale
        if len(righe) >= MAX_ZIP:
            raise HTTPException(413, f"Troppi file: al massimo {MAX_ZIP} per volta.")
        nome, n = _nome_zip(nome), 2
        radice, punto, est = nome.rpartition(".") if "." in nome.rsplit("/", 1)[-1] else (nome, "", "")
        while nome.lower() in presi:
            nome, n = f"{radice} ({n}){punto}{est}", n + 1
        presi.add(nome.lower())
        righe.append((nome, fonte))
        totale += size

    for v in voci[:MAX_ZIP]:
        id = str((v or {}).get("id", ""))
        if not id:
            continue
        if s != "nas":
            if v.get("tipo") != "cartella":
                metti(str(v.get("nome") or id), id)
            continue
        if v.get("tipo") != "cartella":
            f = nas.ammesso(id)
            if f is not None:
                metti(f.name, f, f.stat().st_size)
            continue
        base = _radice_dir(nas, id)
        if base is None or not _rel(nas, base):   # la radice intera no
            continue
        for d, cartelle, files in os.walk(base):
            cartelle[:] = sorted(x for x in cartelle if not x.startswith(".") and not os.path.islink(os.path.join(d, x)))
            for nome in sorted(files):
                f = Path(d) / nome
                if nome.startswith(".") or f.is_symlink() or (vero := nas.ammesso(str(f))) is None:
                    continue
                metti(f"{base.name}/{f.relative_to(base).as_posix()}", vero, vero.stat().st_size)
    if not righe:
        raise HTTPException(404, "niente da scaricare")
    ora = time.time()
    for k in [k for k, v in _zip.items() if ora - v[0] > 900]:
        _zip.pop(k, None)
    chiave = secrets.token_urlsafe(18)
    _zip[chiave] = (ora, s, righe)
    return {"chiave": chiave, "file": len(righe), "size": totale}


class _Tubo:
    """Quello che lo zip scrive, pronto da spedire: in memoria resta solo l'ultimo pezzo."""
    def __init__(self):
        self.pezzi = []

    def write(self, b):
        self.pezzi.append(bytes(b))
        return len(b)

    def flush(self):
        pass

    def prendi(self) -> bytes:
        b, self.pezzi = b"".join(self.pezzi), []
        return b


async def flusso_zip(s: str, righe: list):
    import asyncio
    tubo, saltati = _Tubo(), []

    async def leggi(fonte):
        if isinstance(fonte, Path):
            with open(fonte, "rb") as f:
                while b := await asyncio.to_thread(f.read, 262144):
                    yield b
            return
        r = await _run(_origine, s, fonte, True, False, None)
        try:
            async for b in r.body_iterator:
                yield b
        finally:
            if r.background:
                await r.background()

    with zipfile.ZipFile(tubo, "w", zipfile.ZIP_STORED) as z:   # foto, video e PDF sono già compressi: ricomprimerli costa e non serve
        for nome, fonte in righe:
            try:
                grande, quando = False, time.localtime()
                if isinstance(fonte, Path):
                    st = fonte.stat()
                    grande, quando = st.st_size > 1_900_000_000, time.localtime(st.st_mtime)
                corpo = leggi(fonte)
                primo = await anext(corpo, b"")   # se il file non si apre lo si sa qui, prima di metterlo nello zip
            except (OSError, HTTPException):
                saltati.append(nome)
                continue
            info = zipfile.ZipInfo(nome, (max(1980, quando.tm_year), *quando[1:6]))
            info.external_attr = 0o644 << 16
            with z.open(info, "w", force_zip64=grande or not isinstance(fonte, Path)) as dentro:
                dentro.write(primo)
                yield tubo.prendi()
                try:
                    async for b in corpo:
                        dentro.write(b)
                        yield tubo.prendi()
                except (OSError, requests.RequestException):
                    saltati.append(nome + " (incompleto)")
        if saltati:
            z.writestr("File non scaricati.txt", "Questi file non si sono potuti leggere:\r\n" + "\r\n".join(saltati))
    yield tubo.prendi()


# ------------------------------------------------------------------ analisi di una foto: SOLO modello locale (mai cloud)
def _bytes_foto(nas, s: str, id: str) -> tuple[bytes, str, str]:
    """(byte JPEG ridotti, nome, cartella). Solleva HTTPException se non si puo' (riservato, non foto, troppo grande)."""
    if s == "nas":
        f = nas.ammesso(id) if nas else None
        if f is None or tipo_di(f.name) != "foto":
            raise HTTPException(404, "foto non disponibile")
        if _riservato(id):
            raise HTTPException(403, "il nome fa pensare a un documento riservato: non lo analizzo")
        if f.stat().st_size > 60 * 1024 * 1024:
            raise HTTPException(413, "file troppo grande")
        raw, nome, cart = f.read_bytes(), f.name, id.rsplit("/", 1)[0] if "/" in id else ""
    elif s == "immich" and configurato("immich"):
        r = _imm(f"/assets/{quote(id, safe='')}/thumbnail?size=preview", headers={"Accept": "image/jpeg"})
        if r.status_code != 200:
            raise HTTPException(404, "foto non disponibile")
        raw, nome, cart = r.content, id, "Immich"
    else:
        raise HTTPException(400, "analisi disponibile per le foto del NAS e di Immich")
    try:
        import io
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((1024, 1024))
            b = io.BytesIO()
            im.convert("RGB").save(b, "JPEG", quality=82)
            return b.getvalue(), nome, cart
    except Exception:  # noqa: BLE001
        if s == "nas" and nome.lower().endswith((".jpg", ".jpeg", ".png")) and len(raw) < 8 * 1024 * 1024:
            return raw, nome, cart
        raise HTTPException(415, "formato non leggibile (HEIC o Pillow mancante)")


def _metadati(raw: bytes, nome: str, cart: str) -> str:
    righe = [f"Nome: {nome}", f"Cartella: {cart or '(radice)'}"]
    try:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            righe.append(f"Dimensioni: {im.width}x{im.height}")
            ex = im.getexif()
            for tag, et in ((0x010F, "Marca"), (0x0110, "Modello"), (0x9003, "Scattata il"), (0x0132, "Data")):
                v = ex.get(tag) or (ex.get_ifd(0x8769).get(tag) if hasattr(ex, "get_ifd") else None)
                if v:
                    righe.append(f"{et}: {v}")
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(righe)


def descrivi_foto(nas, cfg, s: str, id: str) -> dict:
    jpg, nome, cart = _bytes_foto(nas, s, id)
    import base64
    b = (cfg.get("cervello", {}) if hasattr(cfg, "get") else {}) or {}
    modello = b.get("visione_modello", "gemma3:4b")
    urls = [b.get("visione_url")] if b.get("visione_url") else [b.get("ollama_cpu_url", "http://127.0.0.1:11435"), b.get("ollama_server_url", "http://127.0.0.1:11434")]
    richiesta = ("Descrivi in italiano ciò che vedi in questa foto: soggetti, ambiente, azioni, colori. Se c'e' del testo scrivilo fedelmente. "
                 "Sii concreto, breve (5-8 righe) e non inventare.")
    for url in [u for u in urls if u]:
        try:
            r = requests.post(f"{url}/api/chat", timeout=300, json={"model": modello, "stream": False, "keep_alive": "1m", "options": {"num_ctx": 4096, "temperature": 0.2},
                                                                       "messages": [{"role": "user", "content": richiesta, "images": [base64.b64encode(jpg).decode()]}]})
            if r.status_code == 200:
                t = (r.json().get("message", {}).get("content") or "").strip()
                if t:
                    return {"testo": t, "fonte": f"modello locale ({modello})"}
        except requests.RequestException:
            log.info("visione locale non raggiungibile su %s", url)
    return {"testo": "Non c'e' un modello con visione disponibile in casa (serve ad esempio gemma3:4b su Ollama): la foto non e' stata inviata a nessun servizio esterno.\n\nQuello che so dai dati del file:\n" + _metadati(jpg, nome, cart),
            "fonte": "metadati"}


# ------------------------------------------------------------------ route
def registra(app, ok, nas_fn, cfg_fn=lambda: {}, ok_imp=lambda token, admin="": False):
    """ok(token) -> bool ; nas_fn_() -> NasIndex | None ; cfg_fn() -> configurazione"""

    def auth(token: str):
        if not ok(token):
            raise HTTPException(401)

    try:   # gli strumenti di Alisa per il player (metti_radio, metti_musica, controllo_player)
        import importlib
        importlib.import_module("alisai.tools.media")
    except Exception:  # noqa: BLE001
        log.warning("strumenti media non caricati", exc_info=True)

    _min: dict = {}

    def nas_fn_() -> object | None:
        """Il NAS dell'archivio; se l'archivio e' spento ma in configurazione ci sono nas.radici, un accesso minimo alle stesse cartelle (sola lettura)."""
        n = nas_fn()
        if n is not None:
            return n
        try:
            radici = [r for r in (cfg_fn().get_path("nas.radici", None) or []) if r]
        except Exception:  # noqa: BLE001
            radici = []
        if not radici:
            return None
        if "n" not in _min:
            from alisai.nas import NasIndex
            _min["n"] = NasIndex(DATA / "media_nas.db", radici)
        return _min["n"]

    from alisai import file_azioni
    file_azioni.registra(app, ok, ok_imp, nas_fn_)
    app.state.nas_fn = nas_fn_   # lo stesso accesso ai file per chi ci salva qualcosa (hermes.py)

    for nome in ("player.js", "filemanager.js"):
        def _mk(n=nome):
            async def js():
                return FileResponse(WEB / n, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
            return js
        app.add_api_route("/" + nome, _mk(), methods=["GET"])

    @app.get("/api/media/stato")
    async def media_stato(token: str = "", admin: str = ""):
        auth(token)
        c = carica()
        nas = nas_fn_()
        return {"nas": nas is not None, "scrive": nas is not None and ok_imp(token, admin) and file_azioni.scrivibile(nas), "immich": configurato("immich"), "jellyfin": configurato("jellyfin"),
                "immich_url": _servizio("immich")["url"], "jellyfin_url": _servizio("jellyfin")["url"], "jellyfin_utente": _servizio("jellyfin")["utente"],
                "preferiti": c.get("radio_preferiti", []), "ultima": c.get("ultima", {})}

    @app.post("/api/media/config")
    async def media_config(request: Request, token: str = ""):
        auth(token)
        d = await request.json()
        c = carica()
        for nome in ("immich", "jellyfin"):
            if nome not in d:
                continue
            n = d[nome] or {}
            if n.get("rimuovi"):
                c.pop(nome, None)
                continue
            vecchio = c.get(nome, {})
            url = str(n.get("url", vecchio.get("url", ""))).strip().rstrip("/")
            if url and not url.startswith(("http://", "https://")):
                raise HTTPException(400, "l'indirizzo deve iniziare con http:// o https://")
            c[nome] = {"url": url, "key": str(n.get("key") or vecchio.get("key", "")).strip(), "utente": str(n.get("utente", vecchio.get("utente", ""))).strip()}
        _jf_uid.clear()
        salva(c)
        return {"ok": True}

    @app.get("/api/media/prova")
    async def media_prova(token: str = "", s: str = ""):
        auth(token)

        def prova():
            if not configurato(s):
                return {"ok": False, "msg": "Non configurato."}
            try:
                if s == "immich":
                    r = _imm("/albums")
                    return {"ok": r.status_code == 200, "msg": "Immich collegato." if r.status_code == 200 else f"Immich risponde {r.status_code}: controlla la chiave API."}
                _jf_uid.clear()
                _jf_utente()
                return {"ok": True, "msg": "Jellyfin collegato."}
            except HTTPException as e:
                return {"ok": False, "msg": e.detail}
            except requests.RequestException as e:
                return {"ok": False, "msg": f"Non raggiungibile: {e}"}
        return await _run(prova)

    @app.get("/api/media/ls")
    async def media_ls(token: str = "", s: str = "nas", p: str = "", q: str = ""):
        auth(token)
        if s == "nas":
            nas = nas_fn_()
            if nas is None:
                raise HTTPException(404, "il NAS non e' collegato")
            return await _run(ls_nas, nas, p, q)
        if s == "immich":
            return await _run(ls_immich, p, q)
        if s == "jellyfin":
            return await _run(ls_jellyfin, p, q)
        raise HTTPException(404, "sorgente sconosciuta")

    @app.get("/api/media/mini")
    async def media_mini(token: str = "", s: str = "nas", id: str = ""):
        auth(token)
        if s == "nas":
            nas = nas_fn_()
            m = await _run(miniatura_nas, nas, id) if nas else None
            if m is None:
                raise HTTPException(404)
            return FileResponse(m, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})
        return await _run(_origine, s, id, False, True, None)

    @app.get("/api/media/file")
    async def media_file(request: Request, token: str = "", s: str = "nas", id: str = "", orig: int = 0, scarica: int = 0):
        auth(token)
        if s == "nas":
            nas = nas_fn_()
            f = nas.ammesso(id) if nas else None
            if f is None:
                raise HTTPException(404, "file non disponibile")
            inline = f.suffix.lower() in INLINE and not scarica
            return FileResponse(f, filename=f.name, content_disposition_type="inline" if inline else "attachment")   # Starlette gestisce Range (seek)
        return await _run(_origine, s, id, bool(orig), False, request.headers.get("range"))

    @app.post("/api/media/zip")
    async def media_zip(request: Request, token: str = ""):
        """{s, voci: [{id, tipo, nome}]} -> {chiave, file, size}: poi si scarica con GET /api/media/zip?k=chiave."""
        auth(token)
        d = await request.json()
        return await _run(prepara_zip, nas_fn_(), str(d.get("s", "nas")), d.get("voci"))

    @app.get("/api/media/zip")
    async def media_zip_scarica(token: str = "", k: str = ""):
        auth(token)
        v = _zip.get(k)   # resta valida: alcuni telefoni chiedono lo stesso indirizzo due volte
        if v is None or time.time() - v[0] > 900:
            raise HTTPException(404, "scaduto: scegli di nuovo i file")
        nome = f"Alisa {time.strftime('%Y-%m-%d %H.%M')}.zip"
        return StreamingResponse(flusso_zip(v[1], v[2]), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})

    @app.get("/api/media/dove")
    async def media_dove(token: str = "", p: str = ""):
        """Dal Cervello: dato il percorso di un file del NAS (assoluto o relativo), dice cartella e id per il file manager."""
        auth(token)
        nas = nas_fn_()
        f = nas.ammesso(p) if nas else None
        if f is None:
            raise HTTPException(404)
        r = _rel(nas, f)
        return {"id": r, "cartella": r.rsplit("/", 1)[0] if "/" in r else ""}

    @app.post("/api/media/analizza")
    async def media_analizza(token: str = "", s: str = "nas", id: str = ""):
        auth(token)
        return await _run(descrivi_foto, nas_fn_(), cfg_fn(), s, id)

    @app.get("/api/media/radio/cerca")
    async def media_radio_cerca(token: str = "", q: str = "", paese: str = "", tag: str = ""):
        auth(token)
        return {"radio": await _run(cerca_radio, q, paese, tag)}

    @app.post("/api/media/radio/pref")
    async def media_radio_pref(request: Request, token: str = ""):
        auth(token)
        d = await request.json()
        c = carica()
        lista = c.get("radio_preferiti", [])
        sid = str(d.get("id", ""))
        if d.get("azione") == "del":
            lista = [p for p in lista if p.get("id") != sid]
        else:
            s = _stazioni.get(sid)
            if s is None:
                url = str(d.get("url", ""))
                if not url.startswith(("http://", "https://")):
                    raise HTTPException(400, "stazione sconosciuta")
                s = {"id": sid or hashlib.sha1(url.encode()).hexdigest()[:16], "nome": str(d.get("nome", "Radio"))[:80], "url": url, "logo": "", "paese": "", "codec": "", "kbps": 0}
            if not any(p.get("id") == s["id"] for p in lista):
                lista.append(s)
        c["radio_preferiti"] = lista[:100]
        salva(c)
        return {"preferiti": c["radio_preferiti"]}

    @app.post("/api/media/ultima")
    async def media_ultima(request: Request, token: str = ""):
        auth(token)
        d = await request.json()
        c = carica()
        c["ultima"] = {k: d.get(k) for k in ("s", "id", "nome", "tipo", "radio") if k in d}
        salva(c)
        return {"ok": True}

    @app.get("/api/media/radio/flusso")
    async def media_radio_flusso(request: Request, token: str = "", id: str = ""):
        """Per le radio http quando la pagina e' https (contenuto misto): il flusso passa dal server. Solo stazioni note, mai indirizzi di rete locale."""
        auth(token)
        url = radio_url(id)
        if not url:
            raise HTTPException(404, "stazione sconosciuta")
        host = urlparse(url).hostname or ""
        if await _run(_ip_privato, host):
            raise HTTPException(403, "indirizzo non consentito")
        return await _run(_proxy, url, UA, None)


async def _run(fn, *a):
    import asyncio
    return await asyncio.to_thread(fn, *a)
