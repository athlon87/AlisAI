"""File manager: le azioni che cambiano qualcosa sul NAS (nuova cartella, rinomina, copia, sposta, carica, cestino) e le viste veloci
(recenti, più grandi, per tipo, cerca ovunque) prese dall'indice, senza svegliare i dischi.

Regole: solo il proprietario; mai fuori dalle cartelle del NAS e mai attraverso collegamenti; mai sovrascrivere (se il nome esiste
aggiunge «(2)»); niente si cancella: va nel cestino, in una cartella nascosta dello stesso NAS, e da lì si rimette a posto.
Solo lo svuotamento del cestino, chiesto a parte, elimina davvero. Ogni azione finisce nel registro."""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import shutil
import stat
import threading
import time
from pathlib import Path

from fastapi import HTTPException, Request   # qui e non dentro registra(): FastAPI legge i tipi dal modulo

from alisai.nas import norm, parole

log = logging.getLogger("alisai.file")
CESTINO = ".Cestino AlisAI"
MAX_VOCI = 500
_VIETATI = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_lock = threading.Lock()


# ------------------------------------------------------------------ percorsi
def base_scrivibile(nas) -> Path:
    """La prima cartella del NAS in versione scrivibile. Nel contenitore è montata in sola lettura: si passa dal server, come per i file salvati a parole."""
    if os.path.exists("/.dockerenv"):
        return Path("/proc/1/root" + nas.radice_host.rstrip("/"))
    return Path(nas.radici[0])


def scrivibile(nas) -> bool:
    b = base_scrivibile(nas)
    return b.is_dir() and os.access(b, os.W_OK)


def nome_valido(nome: str) -> str:
    n = str(nome or "").strip().rstrip(". ")
    if not n or n.startswith(".") or _VIETATI.search(n) or len(n.encode()) > 200:
        raise HTTPException(400, "Questo nome non va bene: evita \\ / : * ? \" < > | e il punto all'inizio.")
    return n


def _dentro(base: Path, rel: str, radice_ok: bool = False) -> Path:
    """Percorso dentro la base, un pezzo alla volta: niente «..», niente nascosti, niente collegamenti."""
    pezzi = [p for p in str(rel or "").replace("\\", "/").split("/") if p]
    if not pezzi and not radice_ok:
        raise HTTPException(400, "Scegli un file o una cartella.")
    p = base
    for x in pezzi:
        if x.startswith(".") or "\x00" in x or ":" in x and os.name == "nt":
            raise HTTPException(400, "Percorso non ammesso.")
        p = p / x
        try:
            m = os.lstat(p).st_mode
        except OSError:
            raise HTTPException(404, f"«{x}» non c'è più. Aggiorna la cartella.") from None
        if stat.S_ISLNK(m):
            raise HTTPException(400, "Percorso non ammesso.")
    return p


def _cartella(base: Path, rel: str) -> Path:
    d = _dentro(base, rel, True)
    if not d.is_dir():
        raise HTTPException(404, "La cartella non c'è più.")
    return d


def _libero(d: Path, nome: str, cartella: bool = False) -> Path:
    p, (b, e) = d / nome, (nome, "") if cartella else os.path.splitext(nome)
    i = 2
    while os.path.lexists(p):
        p = d / f"{b} ({i}){e}"
        i += 1
    return p


def _permessi(p: Path) -> None:
    """Come i file creati dalle cartelle condivise di Unraid: utente nobody, gruppo users."""
    if not hasattr(os, "chown"):
        return
    def uno(x, cart):
        try:
            os.chown(x, 99, 100)
            os.chmod(x, 0o777 if cart else 0o666)
        except OSError:
            pass
    if p.is_dir():
        for r, dd, ff in os.walk(p):
            uno(r, True)
            for f in ff:
                uno(os.path.join(r, f), False)
    else:
        uno(p, False)


def _scelti(base: Path, ids) -> list[Path]:
    if not isinstance(ids, list) or not ids or len(ids) > MAX_VOCI:
        raise HTTPException(400, f"Scegli da 1 a {MAX_VOCI} elementi.")
    return [_dentro(base, str(i)) for i in ids]


def _peso(p: Path) -> int:
    if not p.is_dir():
        return p.stat().st_size
    return sum(os.lstat(os.path.join(r, f)).st_size for r, _, ff in os.walk(p) for f in ff)


# ------------------------------------------------------------------ azioni
def _rel(base: Path, p: Path) -> str:
    return p.relative_to(base).as_posix()


def nuova(base: Path, dove: str, nome: str) -> dict:
    p = _libero(_cartella(base, dove), nome_valido(nome), True)
    p.mkdir()
    _permessi(p)
    return {"ok": True, "id": _rel(base, p)}


def rinomina(base: Path, id: str, nome: str) -> dict:
    p, n = _dentro(base, id), nome_valido(nome)
    q = p.with_name(n)
    if os.path.lexists(q) and not (n.lower() == p.name.lower() and os.path.samefile(p, q)):
        raise HTTPException(409, f"Qui c'è già «{n}».")
    os.rename(p, q)
    return {"ok": True, "id": _rel(base, q)}


def trasferisci(base: Path, ids, dove: str, copia: bool) -> dict:
    d, fatti = _cartella(base, dove), []
    voci = _scelti(base, ids)
    for p in voci:
        if p.is_dir() and (d == p or p in d.parents):
            raise HTTPException(400, f"«{p.name}» non può finire dentro se stessa.")
    if copia and sum(_peso(p) for p in voci) > shutil.disk_usage(d).free - 2 * 1024**3:
        raise HTTPException(507, "Non c'è abbastanza spazio libero per la copia.")
    for p in voci:
        if not copia and p.parent == d:
            continue
        q = _libero(d, p.name, p.is_dir())
        if copia:
            try:
                shutil.copytree(p, q, symlinks=True) if p.is_dir() else shutil.copy2(p, q)
            except BaseException:
                shutil.rmtree(q, ignore_errors=True) if q.is_dir() else q.unlink(missing_ok=True)   # una copia a metà non resta in giro
                raise
            _permessi(q)
        else:
            shutil.move(str(p), str(q))
        fatti.append(_rel(base, q))
    return {"ok": True, "ids": fatti}


def _indice(base: Path) -> dict:
    try:
        d = json.loads((base / CESTINO / "indice.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _scrivi_indice(base: Path, d: dict) -> None:
    f = base / CESTINO / "indice.json"
    t = f.with_suffix(".tmp")
    t.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(t, f)


def cestina(base: Path, ids) -> dict:
    with _lock:
        voci = _scelti(base, ids)
        c = base / CESTINO
        if c.is_symlink():
            raise HTTPException(400, "Percorso non ammesso.")
        if not c.is_dir():
            c.mkdir()
            _permessi(c)
        d, chiavi = _indice(base), []
        for p in voci:
            if not os.path.lexists(p):
                continue   # era dentro una cartella già cestinata in questo giro
            k = f"{int(time.time())}-{secrets.token_hex(4)}"
            (c / k).mkdir()
            d[k] = {"nome": p.name, "da": _rel(base, p.parent) if p.parent != base else "", "quando": int(time.time()), "cartella": p.is_dir(), "size": 0 if p.is_dir() else p.stat().st_size}
            _scrivi_indice(base, d)   # prima l'appunto, poi lo spostamento: un riavvio a metà non perde il posto d'origine
            os.rename(p, c / k / p.name)
            chiavi.append(k)
    return {"ok": True, "chiavi": chiavi}


def cestino(base: Path) -> list[dict]:
    d = _indice(base)
    return sorted(({"nome": v["nome"], "id": k, "tipo": "cartella" if v.get("cartella") else "altro", "size": v.get("size", 0), "data": v.get("quando", 0), "da": v.get("da", "")}
                   for k, v in d.items() if os.path.lexists(base / CESTINO / k / v["nome"])), key=lambda x: -x["data"])


def ripristina(base: Path, chiavi) -> dict:
    with _lock:
        d, fatti = _indice(base), []
        for k in chiavi if isinstance(chiavi, list) else []:
            v = d.get(str(k))
            if not v or not os.path.lexists(p := base / CESTINO / str(k) / v["nome"]):
                continue
            try:
                dest = _cartella(base, v.get("da", ""))
            except HTTPException:
                dest = base   # la cartella d'origine non c'è più: torna in cima
            q = _libero(dest, v["nome"], bool(v.get("cartella")))
            os.rename(p, q)
            (base / CESTINO / str(k)).rmdir()
            d.pop(str(k))
            fatti.append(_rel(base, q))
        _scrivi_indice(base, d)
    if not fatti:
        raise HTTPException(404, "Nel cestino non c'è più.")
    return {"ok": True, "ids": fatti}


def svuota(base: Path) -> dict:
    with _lock:
        d = _indice(base)
        for k in list(d):
            if re.fullmatch(r"\d+-[0-9a-f]{8}", k):
                shutil.rmtree(base / CESTINO / k, ignore_errors=True)
                if not (base / CESTINO / k).exists():
                    d.pop(k)
        _scrivi_indice(base, d)
    return {"ok": not d, "errore": "Qualche elemento non si è potuto eliminare." if d else ""}


async def carica(base: Path, dove: str, nome: str, pezzi, size: int) -> dict:
    """Riceve un file a pezzi: prima in un nome nascosto, poi gli dà il suo quando è intero."""
    d, n = _cartella(base, dove), nome_valido(nome)
    if size > shutil.disk_usage(d).free - 2 * 1024**3:
        raise HTTPException(507, "Non c'è abbastanza spazio libero.")
    t, letti = d / f".caricamento-{secrets.token_hex(6)}", 0
    try:
        with open(t, "xb") as f:
            async for b in pezzi:
                letti += len(b)
                f.write(b)
        if size and letti != size:
            raise HTTPException(400, "Il caricamento si è interrotto.")
        with _lock:
            q = _libero(d, n)
            os.rename(t, q)
    finally:
        t.unlink(missing_ok=True)
    _permessi(q)
    return {"ok": True, "id": _rel(base, q)}


# ------------------------------------------------------------------ viste veloci
def vista(nas, quale: str, testo: str = "") -> list[dict]:
    """recenti | grandi | foto | video | audio | documento | cerca. Dall'indice notturno: i file tolti nel frattempo non si mostrano."""
    tipi = {"foto", "video", "audio", "documento"}
    if quale not in tipi | {"recenti", "grandi", "cerca"}:
        raise HTTPException(404, "vista sconosciuta")
    sql, args = "SELECT percorso, nome, tipo, mtime, size FROM f WHERE 1=1", []
    q = parole(testo) or norm(testo).split()
    if quale == "cerca" and not q:
        return []
    for w in q:
        sql, args = sql + " AND chiave LIKE ?", args + [f"%{w}%"]
    if quale in tipi:
        sql, args = sql + " AND tipo=?", args + [quale]
    if not nas.stato["file"] and not nas.stato["ultimo"]:   # indice mai fatto: si comincia adesso, senza far aspettare troppo
        t = threading.Thread(target=nas.aggiorna, daemon=True)
        t.start()
        t.join(6)
    con = nas._db()
    try:
        righe = con.execute(sql + f" ORDER BY {'size' if quale == 'grandi' else 'mtime'} DESC LIMIT {2000 if quale == 'cerca' else 400}", args).fetchall()
        cart = con.execute("SELECT percorso, nome FROM d WHERE 1=1" + " AND chiave LIKE ?" * len(q) + " LIMIT 400", args).fetchall() if quale == "cerca" else []
    finally:
        con.close()
    nel_nome = lambda n: sum(w in norm(n) for w in q)  # noqa: E731
    if quale == "cerca":
        righe.sort(key=lambda r: -nel_nome(r[1]))
        cart = sorted((c for c in cart if nel_nome(c[1])), key=lambda c: (-nel_nome(c[1]), len(c[0])))[:60]
    from alisai.media import _riservato
    out = [{"nome": n, "id": nas.relativo(p), "tipo": "cartella", "size": 0, "data": 0, "dove": os.path.dirname(nas.relativo(p))} for p, n in cart if nas.relativo(p) and os.path.isdir(p)]
    for p, n, t, m, s in righe[:300]:
        if os.path.exists(p):
            r = nas.relativo(p).replace("\\", "/")
            out.append({"nome": n, "id": r, "tipo": t, "size": s, "data": int(m), "dove": os.path.dirname(r), "riservato": _riservato(r)})
    return out


def info(nas, base: Path, rel: str) -> dict:
    """Quanto pesa una cartella (al massimo 8 secondi di conteggio) e quanto spazio resta."""
    d = shutil.disk_usage(base)
    out = {"libero": d.free, "totale": d.total}
    if rel:
        p, n, b, fine = _dentro(base, rel), 0, 0, time.time() + 8
        for r, dd, ff in os.walk(p):
            dd[:] = [x for x in dd if not x.startswith(".")]
            for f in ff:
                try:
                    b += os.lstat(os.path.join(r, f)).st_size
                    n += 1
                except OSError:
                    pass
            if time.time() > fine:
                out["parziale"] = True
                break
        out.update(file=n, size=b)
    return out


# ------------------------------------------------------------------ rotte
def registra(app, ok_lettura, ok_scrittura, nas_fn):
    import asyncio

    def pronto(token: str, admin: str, scrive: bool = True):
        if not (ok_scrittura(token, admin) if scrive else ok_lettura(token)):
            raise HTTPException(401, "Solo il proprietario può cambiare i file.")
        nas = nas_fn()
        if nas is None:
            raise HTTPException(404, "il NAS non e' collegato")
        return nas, base_scrivibile(nas)

    async def giro(f, *a):
        try:
            return await asyncio.to_thread(f, *a)
        except PermissionError:
            raise HTTPException(403, "Il server non mi lascia scrivere qui.") from None
        except OSError as e:
            raise HTTPException(500, f"Non riuscito: {e.strerror or e}") from None

    @app.get("/api/media/vista")
    async def file_vista(token: str = "", v: str = "recenti", q: str = ""):
        nas, _ = pronto(token, "", False)
        return {"voci": await giro(vista, nas, v, q[:120])}

    @app.get("/api/media/info")
    async def file_info(token: str = "", p: str = ""):
        nas, base = pronto(token, "", False)
        base = base if base.is_dir() else Path(nas.radici[0])
        return await giro(info, nas, base, p)

    @app.get("/api/media/cestino")
    async def file_cestino(token: str = "", admin: str = ""):
        _, base = pronto(token, admin)
        return {"voci": await giro(cestino, base)}

    @app.post("/api/media/azione")
    async def file_azione(request: Request, token: str = "", admin: str = ""):
        """azione: nuova {dove, nome} | rinomina {id, nome} | copia/sposta {ids, dove} | cestina {ids} | ripristina {chiavi} | svuota. Solo proprietario."""
        _, base = pronto(token, admin)
        d = await request.json()
        a, dove = str(d.get("azione", "")), str(d.get("dove", ""))
        if a == "nuova":
            r = await giro(nuova, base, dove, d.get("nome"))
        elif a == "rinomina":
            r = await giro(rinomina, base, str(d.get("id", "")), d.get("nome"))
        elif a in ("copia", "sposta"):
            r = await giro(trasferisci, base, d.get("ids"), dove, a == "copia")
        elif a == "cestina":
            r = await giro(cestina, base, d.get("ids"))
        elif a == "ripristina":
            r = await giro(ripristina, base, d.get("chiavi"))
        elif a == "svuota":
            r = await giro(svuota, base)
        else:
            raise HTTPException(400, "azione sconosciuta")
        log.warning("file manager: %s (%d)", a, len(d.get("ids") or d.get("chiavi") or [1]))   # niente nomi di file nel registro
        return r

    @app.post("/api/media/carica")
    async def file_carica(request: Request, token: str = "", admin: str = "", dove: str = "", nome: str = ""):
        nas, base = pronto(token, admin)
        n = request.headers.get("content-length", "")
        try:
            r = await carica(base, dove, nome, request.stream(), int(n) if n.isdigit() else 0)
        except OSError as e:
            raise HTTPException(500, f"Non riuscito: {e.strerror or e}") from None
        await asyncio.to_thread(nas.aggiungi, str(Path(nas.radici[0]) / r["id"]))
        log.warning("file manager: caricato un file")
        return r
