"""Server web di AlisAI (gira su Unraid): WebSocket per PC e telefono + interfaccia web.

Avvio: python -m alisai.server   (porta da config server.porta, default 8765)
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import re
import secrets
import sys
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

from alisai.config import DATA, load_config
from alisai.core import Client, Core

log = logging.getLogger("server")
WEB = Path(__file__).parent / "web"


def _solo_proprietario(f) -> None:
    """File dei segreti: leggibili solo dal proprietario (Linux/Mac; su Windows vale l'ACL della cartella)."""
    try:
        os.chmod(f, 0o600)
    except OSError:
        pass


def get_token() -> str:
    tok = os.environ.get("ALISAI_TOKEN", "").strip()
    if tok:
        return tok
    f = DATA / "token.txt"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(24), encoding="utf-8")
        _solo_proprietario(f)
        log.warning("Creato un nuovo token di accesso in %s", f)
    return f.read_text(encoding="utf-8").strip()


def get_admin_token() -> str:
    """Token riservato al proprietario: serve solo per il terminale. Il token normale non basta."""
    tok = os.environ.get("ALISAI_ADMIN_TOKEN", "").strip()
    if tok:
        return tok
    f = DATA / "token_admin.txt"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(32), encoding="utf-8")
        _solo_proprietario(f)
        log.warning("Creato il token amministratore in %s", f)
    return f.read_text(encoding="utf-8").strip()


def get_n8n_token() -> str:
    """Token dedicato al webhook di n8n (diverso da quello dell'app e da quello amministratore): si copia dentro n8n, nient'altro."""
    tok = os.environ.get("ALISAI_N8N_TOKEN", "").strip()
    if tok:
        return tok
    f = DATA / "token_n8n.txt"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(32), encoding="utf-8")
        _solo_proprietario(f)
        log.warning("Creato il token del webhook n8n in %s", f)
    return f.read_text(encoding="utf-8").strip()


BOOT = secrets.token_hex(4)  # cambia a ogni avvio del servizio: la procedura guidata lo usa per capire che si è riavviato
cfg = load_config()
STANDALONE = bool(cfg.get_path("server.standalone", False))
TOKEN = get_token()
ADMIN_TOKEN = get_admin_token()
N8N_TOKEN = get_n8n_token()
core = Core(cfg)
app = FastAPI(title="AlisAI", docs_url=None, redoc_url=None)
from alisai import xiaozhi as _xiaozhi  # noqa: E402
_xiaozhi.registra(app, core, TOKEN, cfg)   # dispositivo XiaoZhi: spento finché xiaozhi.attivo non è true


from fastapi.staticfiles import StaticFiles  # noqa: E402
(WEB / "avatar").mkdir(exist_ok=True)
app.mount("/avatar", StaticFiles(directory=WEB / "avatar"), name="avatar")  # modelli dell'avatar (texture locali)
(DATA / "teardown").mkdir(exist_ok=True)
app.mount("/teardown", StaticFiles(directory=DATA / "teardown"), name="teardown")   # istantanee dei teardown
(DATA / "avatar").mkdir(exist_ok=True)
app.mount("/avatar_utente", StaticFiles(directory=DATA / "avatar"), name="avatar_utente")  # avatar aggiunti dall'utente


@app.on_event("startup")
async def _startup():
    core.start()
    try:
        from alisai import citofono_dialogo
        citofono_dialogo.avvia_servizio(core)   # solo dove il citofono è configurato: coda delle notifiche e frasi pronte
    except Exception:  # noqa: BLE001
        log.warning("servizio del citofono non avviato", exc_info=True)
    try:
        from alisai import mcp_client
        mcp_client.avvia_tutti()   # i server MCP esterni scelti (se ce ne sono) si collegano in sottofondo
    except Exception:  # noqa: BLE001
        log.warning("avvio dei server MCP non riuscito", exc_info=True)
    if True:   # accesso da fuori casa: si riattiva da solo il sistema scelto (Tailscale, link Cloudflare, VPN); se non hai scelto niente non cambia nulla
        import threading

        from alisai import accesso

        def _accesso():
            s = accesso.scelto()
            if s != "nessuno":
                accesso.avvia(s, int(cfg.get_path("server.porta", 8765)), str(cfg.get_path("server.host", "127.0.0.1")))
        threading.Thread(target=_accesso, daemon=True, name="accesso").start()


def _ok(token: str | None) -> bool:
    return bool(token) and hmac.compare_digest(token, TOKEN)


def _build() -> str:
    return str(int(max(p.stat().st_mtime for p in [WEB / "index.html", *(WEB / "parti").glob("*.*")])))


_PARTE = re.compile(r"/\*#parte ([a-z0-9_]+\.(?:js|css))\*/")


def _pagina() -> str:
    """index.html con dentro i suoi pezzi: dove c'è il segnaposto /*#parte nome.js*/ entra il file web/parti/nome.js.
    Al browser arriva una pagina sola, come quando era un file unico; su disco i pezzi restano piccoli e separati."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    return _PARTE.sub(lambda m: (WEB / "parti" / m[1]).read_text(encoding="utf-8"), html).replace("__BUILD__", _build())


_401_recenti: dict[str, list[float]] = {}


@app.middleware("http")
async def _difese_http(request: Request, call_next):
    """Difese per tutte le richieste: (1) CSRF: le richieste che cambiano qualcosa devono arrivare dalla pagina di AlisAI stessa
    (un altro sito aperto nel browser non puo' usare le pagine di configurazione solo-locali); (2) intestazioni di sicurezza di base."""
    from fastapi.responses import JSONResponse

    from alisai import accesso
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not accesso.origine_ok(
            request.headers.get("origin", ""), request.headers.get("host", ""), request.headers.get("x-forwarded-host", "")):
        log.warning("richiesta %s %s rifiutata: Origin non coincide", request.method, request.url.path)
        return JSONResponse({"detail": "origine non consentita"}, status_code=403)
    # freno alla forza bruta sul token: troppe risposte 401 dallo stesso chiamante in un minuto -> si aspetta (la chiave e' lunga 192 bit: e' una difesa in piu')
    import time
    chi = request.headers.get("cf-connecting-ip") or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (request.client.host if request.client else "")
    ora = time.time()
    fall = _401_recenti.setdefault(chi, [])
    fall[:] = [x for x in fall if ora - x < 60]
    if len(fall) >= 40:
        return JSONResponse({"detail": "troppi tentativi: riprova tra un minuto"}, status_code=429)
    r = await call_next(request)
    if r.status_code == 401:
        fall.append(ora)
        if len(_401_recenti) > 2000:
            _401_recenti.clear()
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("Referrer-Policy", "no-referrer")   # il token puo' stare nell'indirizzo: non deve finire nel Referer
    r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return r


@app.get("/")
async def index():
    from fastapi.responses import HTMLResponse
    if STANDALONE and not (DATA / "utente.json").exists():   # primo avvio della versione per un solo PC: procedura guidata
        return FileResponse(WEB / "wizard.html", headers={"Cache-Control": "no-store"})
    return HTMLResponse(_pagina(), headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/app")
async def index_app():   # sempre l'app (la procedura guidata ci arriva da qui con un vero cambio di pagina)
    from fastapi.responses import HTMLResponse
    return HTMLResponse(_pagina(), headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/api/build")
async def build():
    return JSONResponse({"build": _build()}, headers={"Cache-Control": "no-store"})


@app.get("/manifest.json")
async def manifest():
    return FileResponse(WEB / "manifest.json", media_type="application/manifest+json")


@app.get("/icon.svg")
async def icon():
    return FileResponse(WEB / "icon.svg", media_type="image/svg+xml")


_BRAND = {"icon-512.png": "image/png", "icon-192.png": "image/png", "favicon.png": "image/png", "logo.jpg": "image/jpeg", "alisai.ico": "image/x-icon"}


@app.get("/brand/{nome}")
async def brand(nome: str):   # logo e icone di AlisAI (solo questi file)
    if nome not in _BRAND:
        raise HTTPException(404)
    return FileResponse(WEB / "brand" / nome, media_type=_BRAND[nome], headers={"Cache-Control": "public, max-age=86400"})


@app.get("/favicon.ico")
async def favicon():
    return FileResponse(WEB / "brand" / "alisai.ico", media_type="image/x-icon")


@app.get("/api/stato")
async def stato(token: str = ""):
    if not _ok(token):
        return JSONResponse({"errore": "non autorizzato"}, 401)
    return {"cervello": core.brain.describe(), "client": [{"tipo": c.kind, "nome": c.name} for c in core.clients.values()]}


@app.get("/api/camera/{entity_id}")
async def camera(entity_id: str, token: str = "", live: int = 0):
    """Immagine (o diretta MJPEG con live=1) di una telecamera di Home Assistant, passando dal server:
    il telefono non deve conoscere il token di Home Assistant."""
    import re
    import requests
    from fastapi.responses import Response, StreamingResponse
    from alisai.tools.casa import _ha
    if not _ok(token) or not re.match(r"^camera\.[\w]+$", entity_id):
        return JSONResponse({"errore": "non autorizzato"}, 401)
    url, h = _ha()
    if live:
        r = await asyncio.to_thread(requests.get, f"{url}/api/camera_proxy_stream/{entity_id}", headers=h, stream=True, timeout=(8, 40))

        def _flusso():   # se la telecamera si ferma o la pagina si chiude, il video finisce in silenzio (prima: «TimeoutError: timed out» nei log)
            try:
                yield from r.iter_content(64 * 1024)
            except (requests.RequestException, OSError):
                pass
            finally:
                r.close()
        return StreamingResponse(_flusso(), media_type=r.headers.get("content-type", "multipart/x-mixed-replace"))
    r = await asyncio.to_thread(requests.get, f"{url}/api/camera_proxy/{entity_id}", headers=h, timeout=15)
    return Response(r.content, media_type=r.headers.get("content-type", "image/jpeg"), status_code=r.status_code,
                    headers={"Cache-Control": "no-store"})


@app.get("/api/voce_casse/{vid}.wav")
async def voce_casse(vid: str):
    import time
    from fastapi.responses import Response
    from alisai import sensi
    se = sensi.get()
    v = se.clip.get(vid) if se is not None and re.fullmatch(r"[0-9a-f]{32}", vid or "") else None
    if not v or time.time() - v[0] > 300:
        return JSONResponse({"errore": "scaduto"}, 404)
    return Response(v[1], media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/voce_casse/{vid}.jpg")
async def foto_schermi(vid: str):
    """La fotografia del citofono per i televisori: stesso deposito temporaneo dell'audio (5 minuti, nome a caso)."""
    import time
    from fastapi.responses import Response
    from alisai import sensi
    se = sensi.get()
    v = se.clip.get(vid) if se is not None and re.fullmatch(r"[0-9a-f]{32}", vid or "") else None
    if not v or time.time() - v[0] > 300 or not v[1].startswith(b"\xff\xd8"):
        return JSONResponse({"errore": "scaduto"}, 404)
    return Response(v[1], media_type="image/jpeg", headers={"Cache-Control": "no-store"})


_citofono_richieste: list[float] = []


@app.get("/voce/citofono")
async def voce_citofono(testo: str = "", id: str = ""):
    """La voce di Alisa per il citofono: dato un testo breve, il WAV con la stessa voce della chat (con mezzo secondo di silenzio
    davanti: il citofono apre l'audio in ritardo e altrimenti si mangia l'inizio della frase).
    Senza token perché lo scarica go2rtc con ffmpeg (un token nell'indirizzo finirebbe nell'elenco degli stream):
    per questo fa solo sintesi vocale, al massimo 200 caratteri e 10 richieste al minuto. Le frasi uguali si riusano,
    e quelle del dialogo al citofono sono già pronte in memoria."""
    import time
    from fastapi.responses import Response

    from alisai import citofono_dialogo as cd
    if id:   # una frase del dialogo, già pronta in memoria (anche lunga: una risposta intera è un solo audio)
        wav = cd.CACHE.get(cd.PER_ID.get(id, ""))
        if wav is None:
            return JSONResponse({"errore": "frase non trovata"}, 404)
        return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})
    testo = re.sub(r"\s+", " ", testo or "").strip()
    if not testo or len(testo) > 200:
        return JSONResponse({"errore": "testo mancante o più lungo di 200 caratteri"}, 400)
    wav = cd.CACHE.get(testo)
    if wav is None:
        ora = time.time()
        _citofono_richieste[:] = [x for x in _citofono_richieste if ora - x < 60]
        if len(_citofono_richieste) >= 10:
            return JSONResponse({"errore": "troppe richieste: riprova tra un minuto"}, 429)
        _citofono_richieste.append(ora)
        try:
            wav = cd.con_silenzio(await asyncio.to_thread(core._voice().synth_wav, testo))
        except Exception:  # noqa: BLE001
            log.warning("voce del citofono non riuscita", exc_info=True)
            return JSONResponse({"errore": "sintesi non riuscita"}, 503)
        if len(cd.CACHE) >= 32:
            cd.CACHE.pop(next(iter(cd.CACHE)))
        cd.CACHE[testo] = wav
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/citofono/stato")
async def citofono_stato(request: Request):
    """Per Home Assistant: AlisAI risponde, c'è internet, c'è un dialogo in corso. Solo dalla rete di casa."""
    from alisai import citofono_dialogo as cd
    if not cd.dalla_rete_di_casa(request):
        return JSONResponse({"errore": "non consentito"}, 403)
    v = Path(__file__).resolve().parent.parent / "VERSIONE.txt"   # sul server non c'è: la data del codice pubblicato
    versione = v.read_text(encoding="utf-8-sig").strip() if v.exists() else "server " + __import__("time").strftime(
        "%Y-%m-%d %H:%M", __import__("time").localtime(Path(cd.__file__).stat().st_mtime))
    return {"ok": True, "internet": await asyncio.to_thread(cd.internet), "sessione_attiva": cd.stato()["attivo"], "versione": versione}


@app.get("/citofono/audio/{nome}")
async def citofono_audio(nome: str, request: Request):
    """Il messaggio lasciato al citofono da riascoltare. Solo dalla rete di casa; il nome contiene un id casuale non indovinabile."""
    from alisai import citofono_dialogo as cd
    if not cd.dalla_rete_di_casa(request):
        return JSONResponse({"errore": "non consentito"}, 403)
    f = cd.file_audio(nome)
    if f is None:
        return JSONResponse({"errore": "non trovato"}, 404)
    return FileResponse(f, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"})


@app.post("/citofono/stop")
async def citofono_stop(request: Request):
    """Da Home Assistant: ha risposto qualcuno di casa, Alisa tace e chiude senza notifiche."""
    from alisai import citofono_dialogo as cd
    if not cd.chiamante_ok(cfg, request):
        return JSONResponse({"errore": "non consentito"}, 403)
    return JSONResponse({"ok": True, "stato": cd.ferma_sessione()}, 202)


@app.post("/citofono/aggiorna")
async def citofono_aggiorna(request: Request):
    """Da Home Assistant: {"tipo", "descrizione"} arrivati dopo l'inizio (per esempio l'analisi che dice «corriere»)."""
    from alisai import citofono_dialogo as cd
    if not cd.chiamante_ok(cfg, request):
        return JSONResponse({"errore": "non consentito"}, 403)
    try:
        dati = await request.json()
    except Exception:  # noqa: BLE001
        dati = None
    if not isinstance(dati, dict):
        return JSONResponse({"errore": "serve un oggetto JSON"}, 400)
    return JSONResponse({"ok": True, "stato": cd.aggiorna_sessione(dati)}, 202)


@app.post("/citofono/consegna")
async def citofono_consegna(request: Request):
    """Da Home Assistant, dopo il tasto «Apri al corriere»: {"chi", "azione": "aperto"|"fine"}. Solo da Home Assistant e dalla macchina."""
    from alisai import citofono_dialogo as cd
    if not cd.chiamante_ok(cfg, request):
        return JSONResponse({"errore": "non consentito"}, 403)
    try:
        dati = await request.json()
    except Exception:  # noqa: BLE001
        dati = None
    if not isinstance(dati, dict) or dati.get("azione") not in ("aperto", "fine"):
        return JSONResponse({"errore": "serve un JSON con azione aperto o fine"}, 400)
    return JSONResponse({"ok": True, "stato": cd.consegna(core, dati)}, 202)


@app.post("/citofono/sessione")
async def citofono_sessione(request: Request):
    """Dialogo a voce al citofono (lo avvia Home Assistant quando suonano): {"chi", "tipo": famiglia|corriere|conosciuto|sconosciuto, "descrizione", "apertura_detta"}: la chiama solo se nessuno di casa ha risposto.
    Senza token ma solo da Home Assistant e da questa macchina (mai da un tunnel o un proxy). Risponde subito: la conversazione va avanti da sola."""
    from alisai import citofono_dialogo as cd
    if not cd.chiamante_ok(cfg, request):
        return JSONResponse({"errore": "non consentito"}, 403)
    try:
        dati = await request.json()
    except Exception:  # noqa: BLE001
        dati = None
    if not isinstance(dati, dict):
        return JSONResponse({"errore": "serve un oggetto JSON"}, 400)
    ok, msg = cd.avvia(core, dati)
    return JSONResponse({"ok": ok, "stato": msg}, 202 if ok else 409)


@app.websocket("/term")
async def terminal(ws: WebSocket, token: str = "", cols: int = 100, rows: int = 30):
    """Terminale nell'app: shell dell'host Unraid (come il terminale di Unraid). Solo con il token amministratore."""
    import fcntl
    import pty
    import struct
    import termios
    if not (token and hmac.compare_digest(token, ADMIN_TOKEN)):
        await ws.close(code=4401)
        return
    await ws.accept()
    pid, fd = pty.fork()
    if pid == 0:  # processo figlio: la shell
        os.environ.update(TERM="xterm-256color", LANG="C.UTF-8")
        if Path("/.dockerenv").exists():
            os.execvp("nsenter", ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--", "/bin/bash", "-l"])
        os.execvp("/bin/bash", ["/bin/bash", "-l"])
    log.warning("terminale aperto (pid %s)", pid)
    loop = asyncio.get_running_loop()
    out: asyncio.Queue = asyncio.Queue()

    def resize(c, r):
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", max(r, 5), max(c, 20), 0, 0))

    def readable():
        try:
            data = os.read(fd, 65536)
        except OSError:
            data = b""
        out.put_nowait(data)
        if not data:
            loop.remove_reader(fd)

    resize(cols, rows)
    loop.add_reader(fd, readable)

    async def pump():
        while True:
            data = await out.get()
            if not data:
                await ws.close()
                return
            await ws.send_bytes(data)

    task = asyncio.create_task(pump())
    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("t") == "in":
                os.write(fd, msg.get("d", "").encode())
            elif msg.get("t") == "size":
                resize(int(msg.get("cols", 100)), int(msg.get("rows", 30)))
    except Exception:  # noqa: BLE001  (chiusura della finestra)
        pass
    finally:
        task.cancel()
        try:
            loop.remove_reader(fd)
        except Exception:  # noqa: BLE001
            pass
        try:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
        except OSError:
            pass
        os.close(fd)
        log.warning("terminale chiuso (pid %s)", pid)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    if not _ok(token):
        await ws.close(code=4401)
        return
    await ws.accept()
    try:
        from alisai import collega
        collega.ricorda(ws.headers.get("x-forwarded-host") or ws.headers.get("host"))   # solo indirizzi Tailscale: serve al QR di «Collega un telefono»
    except OSError:
        pass
    loop = asyncio.get_running_loop()
    out: asyncio.Queue = asyncio.Queue()

    def send(evt: dict):  # chiamabile da qualsiasi thread
        loop.call_soon_threadsafe(out.put_nowait, evt)

    client = Client(id=uuid.uuid4().hex[:8], send=send)

    async def sender():
        while True:
            evt = await out.get()
            await ws.send_json(evt)

    task = asyncio.create_task(sender())
    core.add_client(client)
    try:
        while True:
            msg = await ws.receive_json()
            await asyncio.to_thread(core.on_message, client, msg)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        log.exception("websocket")
    finally:
        task.cancel()
        core.remove_client(client.id)


# ---------------------------------------------------------------- procedura guidata (solo versione standalone)
from fastapi import HTTPException, Request  # noqa: E402

from alisai import browser_locale as _bl  # noqa: E402
from alisai import ollama_locale as _ol  # noqa: E402


def _solo_locale(request: Request):
    """Le pagine di configurazione sono solo per chi sta davanti al PC: niente rete di casa, niente tunnel (Tailscale/Cloudflare
    arrivano da 127.0.0.1 ma con l'indirizzo pubblico nell'intestazione Host, o con intestazioni di inoltro)."""
    from alisai import accesso
    h = request.headers
    if (not STANDALONE or (request.client and request.client.host not in ("127.0.0.1", "::1")) or not accesso.locale_host_ok(h.get("host", ""))
            or any(k in h for k in ("x-forwarded-for", "cf-connecting-ip", "forwarded", "tailscale-user-login", "x-forwarded-host"))):
        raise HTTPException(404)


def _ps(cmd: str, timeout: int = 15) -> str:
    import subprocess
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=timeout,
                          creationflags=0x08000000 if os.name == "nt" else 0).stdout.strip()


def _norm_ha(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "http://" + url
    for suf in ("/api", "/lovelace", "/dashboard-home"):
        if url.endswith(suf):
            url = url[: -len(suf)]
    return url


@app.get("/wizard")
async def wizard_page(request: Request):
    _solo_locale(request)
    return FileResponse(WEB / "wizard.html", headers={"Cache-Control": "no-store"})


@app.get("/api/wizard/info")
async def wizard_info(request: Request):
    _solo_locale(request)
    import shutil

    from alisai import autoconfig
    hw = await asyncio.to_thread(autoconfig.rileva_hw)   # Windows, Mac, Linux o server in Docker/Unraid
    gpus, altre = hw["gpu"], hw["gpu_altre"]
    attuale = {"nome": cfg.get("nome_utente", ""), "citta": cfg.get("citta", ""), "personalita": cfg.get("personalita", "brillante"),
               "ha_url": cfg.get_path("home_assistant.url", ""), "modello": cfg.get_path("cervello.ollama_server_modello", ""),
               "voce": cfg.get_path("voce.kokoro_voce", ""), "configurato": (DATA / "utente.json").exists()}
    v = Path(DATA / "kokoro" / "kokoro-v1.0.onnx")
    from alisai import intel
    ram_gb, cpu_thread = hw["ram_gb"], hw["cpu_thread"]
    consiglio = autoconfig.da_sistema(hw)
    return {"consiglio": consiglio, "piattaforma": hw["piattaforma"], "taglie": autoconfig.taglie(), "intel": intel.rileva(), "gpu": gpus, "gpu_altre": altre, "ram_gb": ram_gb, "cpu_thread": cpu_thread,
            "disco_libero_gb": round(shutil.disk_usage(str(DATA)).free / 2**30), "ollama": bool(_ol.exe()),
            "ollama_attivo": _ol.raggiungibile(), "modelli": _ol.modelli(), "kokoro": v.exists(),
            "piper": (Path(__file__).resolve().parent.parent / "voci" / "it_IT-paola-medium.onnx").exists(),
            "supervisore": bool(os.environ.get("ALISAI_SUPERVISORE")), "attuale": attuale, "tailscale": __import__("alisai.accesso", fromlist=["x"]).tailscale_stato(), "accessi": __import__("alisai.accesso", fromlist=["x"]).SISTEMI,
            "browser": {"predefinito": _bl.predefinito(), "installati": _bl.installati()}}


@app.get("/api/wizard/consiglio")
async def wizard_consiglio(request: Request, scheda: str = "", ram: float = 16):
    """Piano consigliato per una scheda scelta a mano nel wizard (quando la scansione non la riconosce)."""
    _solo_locale(request)
    from alisai import autoconfig
    try:
        return autoconfig.da_scheda_scelta(scheda, ram)
    except ValueError:
        raise HTTPException(400, "scheda sconosciuta")


@app.get("/api/wizard/voce")
async def wizard_voce(request: Request, id: str = "sara", testo: str = "Ciao, sono Alisa. Come posso aiutarti oggi?"):
    _solo_locale(request)
    from fastapi.responses import Response

    from alisai.voice import VOCI, anteprima
    if id not in VOCI:
        raise HTTPException(400)
    wav = await asyncio.to_thread(anteprima, cfg, id, testo[:200])
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.post("/api/wizard/prova_ha")
async def wizard_prova_ha(request: Request):
    """Prova il collegamento a Home Assistant con indirizzo e token inseriti (nessun salvataggio)."""
    _solo_locale(request)
    import requests
    d = await request.json()
    url, tok = _norm_ha(d.get("url", "")), str(d.get("token", "")).strip()
    if not url or not tok:
        return {"ok": False, "msg": "Inserisci indirizzo e token."}

    def prova():
        try:
            r = requests.get(f"{url}/api/", headers={"Authorization": f"Bearer {tok}"}, timeout=6)
            if r.status_code == 200:
                n = requests.get(f"{url}/api/states", headers={"Authorization": f"Bearer {tok}"}, timeout=8).json()
                return {"ok": True, "msg": f"Collegato a Home Assistant ({len(n)} dispositivi trovati).", "url": url}
            if r.status_code in (401, 403):
                return {"ok": False, "msg": "Home Assistant risponde ma rifiuta il token: controlla di averlo copiato intero."}
            return {"ok": False, "msg": f"Risposta inattesa da Home Assistant (codice {r.status_code}). Controlla l'indirizzo."}
        except requests.RequestException as ex:
            return {"ok": False, "msg": f"Non riesco a raggiungere {url}. Controlla l'indirizzo, che Home Assistant sia acceso e che questo PC sia nella stessa rete."}
    return await asyncio.to_thread(prova)


def _url_di_casa(url: str) -> bool:
    """http(s) verso un indirizzo della rete di casa (privato, locale, Tailscale) o un nome corto/.local/.lan: mai verso Internet."""
    import ipaddress
    from urllib.parse import urlparse
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        h = u.hostname.lower()
        try:
            ip = ipaddress.ip_address(h)
            return ip.is_private or ip.is_loopback or ip.is_link_local or ip in ipaddress.ip_network("100.64.0.0/10")
        except ValueError:
            return "." not in h or h.endswith((".local", ".lan", ".home", ".home.arpa", ".ts.net"))
    except Exception:  # noqa: BLE001
        return False


@app.post("/api/wizard/prova_cloud")
async def wizard_prova_cloud(request: Request):
    """Verifica la chiave di un servizio IA esterno e ne elenca i modelli (nessun salvataggio)."""
    _solo_locale(request)
    from alisai import cloud
    d = await request.json()
    prov, chiave, url = str(d.get("provider", "")), str(d.get("key", "")).strip(), str(d.get("url", "")).strip()
    if prov not in cloud.PROVIDERS or not chiave:
        return {"ok": False, "msg": "Inserisci la chiave API."}
    if prov == "altro" and not url:
        return {"ok": False, "msg": "Inserisci l'indirizzo del servizio (es. https://…/v1)."}

    def prova():
        import requests
        try:
            mod = cloud.lista_modelli(prov, chiave, url)
            if not mod:
                return {"ok": False, "msg": "Chiave accettata, ma non trovo modelli utilizzabili."}
            return {"ok": True, "msg": f"Chiave valida: {len(mod)} modelli disponibili.", "modelli": mod[:80], "consigliato": cloud.consigliato(prov, mod)}
        except requests.HTTPError as ex:
            code = ex.response.status_code if ex.response is not None else 0
            return {"ok": False, "msg": "Il servizio rifiuta la chiave: controlla di averla copiata intera." if code in (401, 403)
                    else f"Il servizio risponde con un errore ({code})."}
        except requests.RequestException:
            return {"ok": False, "msg": "Non riesco a collegarmi al servizio: controlla internet e l'indirizzo."}
    return await asyncio.to_thread(prova)


@app.get("/api/wizard/provider")
async def wizard_provider(request: Request):
    _solo_locale(request)
    from alisai import cloud
    return {k: {"nome": v["nome"], "gratis": v["gratis"], "nota": v.get("nota", "")} for k, v in cloud.PROVIDERS.items()}


@app.post("/api/wizard/installa_ollama")
async def wizard_installa_ollama(request: Request):
    _solo_locale(request)
    import threading

    def lavoro():
        _ol.STATO.update(fase="installo Ollama", pct=0, errore="", modello="")
        try:   # versione portatile ufficiale dentro la cartella di AlisAI (niente installatore, niente permessi)
            ok = _ol.installa_portatile(lambda m: log.info("Ollama: %s", m))
            _ol.STATO.update(fase="pronto" if ok and _ol.exe() else "errore", pct=100, errore="" if ok and _ol.exe() else
                             _ol.STATO.get("errore") or "Installazione non riuscita: riprova o scarica Ollama da ollama.com")
        except Exception as ex:  # noqa: BLE001
            _ol.STATO.update(fase="errore", errore=f"Installazione non riuscita ({str(ex)[:80]}): scarica Ollama da ollama.com")
    threading.Thread(target=lavoro, daemon=True).start()
    return {"ok": True}


DISCORD_BOT = {
    "id": "discordbot", "nome": "Discord (bot personale)", "icona": "🤖", "link": "https://discord.com/developers/applications",
    "aiuto": "Un bot tuo, che risponde solo a te (anche a voce nelle stanze vocali). 1) Vai su discord.com/developers/applications → New Application. "
             "2) Scheda Bot → Reset Token e copia il token. 3) Sempre in Bot accendi «Message Content Intent». "
             "4) OAuth2 → URL Generator: spunta «bot», poi apri il link e invitalo nel tuo server. "
             "5) Il tuo ID: Discord → Impostazioni → Avanzate → Modalità sviluppatore, poi tasto destro su di te → Copia ID utente.",
    "campi": [{"id": "token", "etichetta": "Token del bot", "segreto": True, "impostato": False, "valore": ""},
              {"id": "utente_id", "etichetta": "Il tuo ID utente Discord", "segreto": False, "impostato": False, "valore": ""}]}


N8N_WIZARD = {
    "id": "n8n", "nome": "n8n (flussi di lavoro)", "icona": "🔗", "link": "https://docs.n8n.io/hosting/",
    "aiuto": "Facoltativo: se hai già n8n, Alisa può lanciare i tuoi flussi. Scrivi il suo indirizzo nella rete di casa, per esempio http://192.168.1.10:5678. "
             "Puoi aggiungerlo, cambiarlo o toglierlo quando vuoi in Impostazioni → Automazioni e avvisi.",
    "campi": [{"id": "url", "etichetta": "Indirizzo di n8n", "segreto": False, "impostato": False, "valore": ""}]}


@app.get("/api/wizard/collegamenti")
async def wizard_collegamenti(request: Request):
    """Elenco dei collegamenti facoltativi (con mini-guida) da mostrare nella procedura guidata."""
    _solo_locale(request)
    from alisai import servizi
    lista = [x for x in servizi.stato("") if x["id"] != "discord"] + [DISCORD_BOT, N8N_WIZARD]
    for x in lista:
        x["aiuto"] = x["aiuto"].replace("(il codice compare qui sotto dopo il salvataggio)", "(il codice lo trovi in Impostazioni → Account → Telegram)")
    return [{k: x[k] for k in ("id", "nome", "icona", "aiuto", "link", "campi")} for x in lista]


@app.post("/api/wizard/salva")
async def wizard_salva(request: Request):
    _solo_locale(request)
    import json
    import threading

    import yaml
    d = await request.json()
    nome = str(d.get("nome") or "Amico").strip()[:30]
    modello = str(d.get("modello") or "qwen3:4b-instruct")
    ragiona = bool(d.get("ragionamento", False))
    voce = str(d.get("voce") or "sara")
    prov = str(d.get("cloud") or "nessuno")
    from alisai.voice import VOCI
    motore, vid = VOCI.get(voce, VOCI["sara"])
    ov = {"nome_utente": nome, "citta": str(d.get("citta") or "Roma")[:40], "personalita": str(d.get("personalita") or "brillante"),
          "avatar_iniziale": str(d.get("avatar") or "alisa"),
          "avvio": {"browser": str(d.get("browser") or "predefinito"), "finestra_app": bool(d.get("finestra_app", True))},
          "cervello": {"ollama_server_modello": modello, "ollama_server_ragionamento": ragiona,
                       "claude_uso": ("off" if prov == "nessuno" else (str(d.get("cloud_uso") or "chiedi"))), "claude_privacy": True,
                       **({"cloud": {"provider": prov, "modello": str(d.get("cloud_modello") or ""), "url": str(d.get("cloud_url") or "").strip()}}
                          if prov != "nessuno" else {})},
          "voce": {"tts": motore, "kokoro_voce": vid if motore == "kokoro" else "if_sara",
                   "piper_voce": vid if motore == "piper" else "voci/it_IT-paola-medium.onnx",
                   "edge_voce": vid if motore == "edge" else "it-IT-ElsaNeural", "sapi_voce": vid if motore == "sapi" else ""}}
    hu, hk = str(d.get("hermes_url") or "").strip().rstrip("/"), str(d.get("hermes_key") or "").strip()
    hermes_ok = bool(hu and hk and _url_di_casa(hu))   # Hermes: facoltativo, solo rete di casa; senza indirizzo valido e chiave resta spento
    if hermes_ok:
        ov["cervello"]["hermes_url"] = hu
    try:
        ctx = int(d.get("contesto") or 0)
        if 2048 <= ctx <= 65536:
            ov["cervello"]["ollama_server_contesto"] = ctx
    except (TypeError, ValueError):
        pass
    ov["governor"] = {"solo_principale": bool(d.get("solo_principale", True))}   # altro hardware solo in Ultra Istinto (consigliato)
    whisper = str(d.get("whisper") or "small")
    whisper = whisper if whisper in ("base", "small", "medium") else "small"
    ov["voce"]["whisper_modello"] = whisper
    visione = bool(d.get("visione", False))
    if visione:
        ov["cervello"]["visione_modello"] = "gemma3:4b"
        ov["cervello"]["visione_url"] = _ol.URL
    ha = _norm_ha(d.get("ha_url", ""))
    if ha:
        ov["home_assistant"] = {"url": ha, "assist_veloce": True}
    coll = d.get("collegamenti") if isinstance(d.get("collegamenti"), dict) else {}
    bot = {k: str(v).strip() for k, v in (coll.get("discordbot") or {}).items()}
    if bot.get("token") and re.fullmatch(r"\d{15,22}", bot.get("utente_id", "")):
        ov["discord"] = {"attivo": True, "utente_id": bot["utente_id"]}
    n8n_url = str((coll.get("n8n") or {}).get("url", "")).strip()
    if n8n_url:
        ov["n8n"] = {"url": n8n_url}
    from alisai import servizi
    for sid, campi in coll.items():
        if sid in servizi.SERVIZI and isinstance(campi, dict) and any(str(v).strip() for v in campi.values()):
            try:
                servizi.salva(sid, nome, {k: str(v) for k, v in campi.items()})
            except Exception:  # noqa: BLE001
                log.warning("collegamento %s non salvato", sid, exc_info=True)
    try:   # indirizzo e chiave del server di segnalazione (messi alla costruzione della beta) restano; il consenso lo sceglie chi usa AlisAI
        vecchio = (yaml.safe_load((DATA / "config_utente.yaml").read_text(encoding="utf-8")) or {}).get("segnala", {})
    except (OSError, yaml.YAMLError):
        vecchio = {}
    cons = str(d.get("segnala") or "manuale")
    ov["segnala"] = {**{k: v for k, v in vecchio.items() if k in ("url", "chiave")}, "consenso": cons if cons in ("no", "manuale", "crash", "auto") else "manuale"}
    (DATA / "config_utente.yaml").write_text(yaml.safe_dump(ov, allow_unicode=True, sort_keys=False), encoding="utf-8")
    from alisai import accesso
    accesso.memorizza(str(d.get("accesso") or "nessuno"))   # accesso da fuori casa: si attiva al primo avvio
    env = Path(__file__).resolve().parent.parent / ".env"
    righe = [l for l in (env.read_text(encoding="utf-8").splitlines() if env.exists() else [])
             if not l.startswith(("ANTHROPIC_API_KEY=", "CLOUD_API_KEY=", "HA_TOKEN=", "HERMES_API_KEY=" if hermes_ok else "@@"))]
    if prov != "nessuno" and d.get("cloud_key"):
        righe.append(("ANTHROPIC_API_KEY=" if prov == "claude" else "CLOUD_API_KEY=") + str(d["cloud_key"]).strip())
    if hermes_ok:
        righe.append("HERMES_API_KEY=" + hk)
    if d.get("ha_token"):
        righe.append("HA_TOKEN=" + str(d["ha_token"]).strip())
    if "discord" in ov and bot.get("token"):
        righe = [l for l in righe if not l.startswith("DISCORD_BOT_TOKEN=")] + ["DISCORD_BOT_TOKEN=" + bot["token"]]
    env.write_text("\n".join(righe) + "\n", encoding="utf-8")
    (DATA / "utente.json").write_text(json.dumps({"nome": nome, "versione": "2.0.1b"}), encoding="utf-8")

    def scarica_e_prepara():
        if _ol.scarica(modello) and (not visione or _ol.scarica("gemma3:4b")):
            _ol.STATO.update(fase="scarico il riconoscimento vocale", pct=0)   # Whisper: serve la prima volta che parli
            try:
                from faster_whisper import download_model
                download_model(whisper)
            except Exception:  # noqa: BLE001
                log.warning("download Whisper rimandato al primo utilizzo", exc_info=True)
            _ol.STATO.update(fase="pronto", pct=100)
    threading.Thread(target=scarica_e_prepara, daemon=True).start()
    return {"ok": True, "token": TOKEN, "nome": nome}


@app.get("/api/wizard/stato")
async def wizard_stato(request: Request):
    _solo_locale(request)
    return {**_ol.STATO, "boot": BOOT}


@app.get("/api/wizard/componenti")
async def wizard_componenti(request: Request):
    _solo_locale(request)
    from alisai import componenti
    return {"componenti": componenti.elenco(), "whisper": componenti.WHISPER}


@app.post("/api/wizard/componente")
async def wizard_componente(request: Request):
    _solo_locale(request)
    from alisai import componenti
    d = await request.json()
    return componenti.installa(str(d.get("id", "")))


@app.post("/api/wizard/applica")
async def wizard_applica(request: Request):
    _solo_locale(request)
    import threading
    import time
    threading.Thread(target=lambda: (time.sleep(1), os._exit(3)), daemon=True).start()   # il custode (alisai.avvia) lo rilancia
    return {"ok": True, "supervisore": bool(os.environ.get("ALISAI_SUPERVISORE"))}

@app.get("/api/nodo/stato")
async def nodo_stato(request: Request):
    _solo_locale(request)
    modello = request.query_params.get("modello", "")
    return {"ollama": bool(_ol.exe()), "acceso": _ol.raggiungibile(), "modello": bool(modello and _ol.presente(modello)), "lavoro": _ol.STATO}


@app.post("/api/nodo/prepara")
async def nodo_prepara(request: Request):
    """Wizard «Aiuto al server»: scarica Ollama (versione ufficiale portatile) e il modello scelto, se mancano."""
    _solo_locale(request)
    import threading
    modello = str((await request.json()).get("modello", "")).strip()[:80]
    if not re.fullmatch(r"[A-Za-z0-9._:/-]+", modello or ""):
        return {"ok": False, "msg": "Nome del modello non valido."}

    def lavoro():
        try:
            if not _ol.exe():
                _ol.STATO.update(fase="installo Ollama", pct=0, errore="", modello="")
                if not _ol.installa_portatile(lambda m: log.info("Ollama: %s", m)) or not _ol.exe():
                    _ol.STATO.update(fase="errore", errore="Installazione di Ollama non riuscita: scaricalo da ollama.com e riprova.")
                    return
            _ol.avvia()
            if not _ol.presente(modello):
                _ol.STATO.update(fase=f"scarico {modello}", pct=0, errore="", modello=modello)
                if not _ol.scarica(modello):
                    _ol.STATO.update(fase="errore", errore=_ol.STATO.get("errore") or "Download del modello non riuscito.")
                    return
            _ol.STATO.update(fase="pronto", pct=100, errore="")
        except Exception as ex:  # noqa: BLE001
            _ol.STATO.update(fase="errore", errore=f"Preparazione non riuscita ({str(ex)[:80]}).")
    threading.Thread(target=lavoro, daemon=True).start()
    return {"ok": True, "msg": "Preparo…"}


@app.post("/api/nodo/installa")
async def nodo_installa(request: Request):
    """Wizard «Aiuto al server»: questo PC diventa un nodo del cluster (parte con Windows, niente interfaccia)."""
    _solo_locale(request)
    import subprocess
    import threading
    import time

    from alisai import nodo
    r = await asyncio.to_thread(nodo.installa, await request.json())
    if r["ok"] and os.name == "nt":
        exe, args = nodo._comando_avvio()
        subprocess.Popen([exe, *args.split()], cwd=str(nodo.ROOT), env={**os.environ, "ALISAI_NODO_ATTESA": "8"}, creationflags=0x08000000 | 0x00000008)
        threading.Thread(target=lambda: (time.sleep(2), os._exit(0)), daemon=True).start()   # questo servizio non serve più: resta solo il nodo
    return r


# ---------------------------------------------------------------- avatar personali
AVATAR_DIR = DATA / "avatar"
_IMG = (".png", ".jpg", ".jpeg", ".webp", ".gif")
_VID = (".mp4", ".webm")


def _lista_avatar() -> list[dict]:
    import json
    out = []
    for m in sorted(AVATAR_DIR.glob("*/manifest.json")):
        try:
            d = json.loads(m.read_text(encoding="utf-8"))
            d["base"] = f"avatar_utente/{m.parent.name}/"
            out.append(d)
        except (OSError, ValueError):
            pass
    return out


def _salva_avatar(nome: str, filename: str, data: bytes) -> dict:
    """Salva un avatar dell'utente: immagine (png/jpg/webp/gif), video (mp4/webm) o pacchetto ZIP di fotogrammi
    (nomi come quelli di Alisa: m0a, m1a… m4a, m0c… [+ pensa, ascolta, felice]; manca qualcuno? usa m0a)."""
    import io
    import json
    import re
    import secrets
    import zipfile
    if len(data) > 80 * 1024 * 1024:
        raise HTTPException(413, "File troppo grande (massimo 80 MB)")
    ext = Path(filename).suffix.lower()
    base = re.sub(r"[^a-z0-9]+", "-", (nome or Path(filename).stem).lower()).strip("-")[:30] or "avatar"
    aid = f"{base}-{secrets.token_hex(2)}"
    cart = AVATAR_DIR / aid
    cart.mkdir(parents=True)
    man = {"id": aid, "nome": (nome or Path(filename).stem)[:40]}
    if ext in _IMG:
        (cart / f"avatar{ext}").write_bytes(data)
        man.update(tipo="immagine", file=f"avatar{ext}")
    elif ext in _VID:
        (cart / f"avatar{ext}").write_bytes(data)
        man.update(tipo="video", file=f"avatar{ext}")
    elif ext == ".zip":
        frames, extra = [], None
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                n = Path(info.filename).name
                s = Path(n).suffix.lower()
                if info.is_dir() or info.file_size > 15 * 1024 * 1024 or not n or n.startswith("."):
                    continue
                if s in _IMG:
                    (cart / re.sub(r"[^A-Za-z0-9_.-]", "_", n)).write_bytes(z.read(info))
                    frames.append(re.sub(r"[^A-Za-z0-9_.-]", "_", n))
                elif n.lower() == "manifest.json":
                    try:
                        extra = json.loads(z.read(info).decode("utf-8"))
                    except ValueError:
                        pass
        if not frames:
            raise HTTPException(400, "Nello ZIP non ci sono immagini (png, jpg, webp)")
        nomi = {Path(f).stem: f for f in frames}
        man.update(tipo="pack", frames=nomi)
        if isinstance(extra, dict) and extra.get("nome"):
            man["nome"] = str(extra["nome"])[:40]
    else:
        raise HTTPException(400, "Formato non supportato: usa immagine (png, jpg, webp, gif), video (mp4, webm) o ZIP di fotogrammi")
    (cart / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    man["base"] = f"avatar_utente/{aid}/"
    return man


@app.get("/api/avatar/lista")
async def avatar_lista(token: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    return {"avatar": _lista_avatar()}


@app.post("/api/avatar/carica")
async def avatar_carica(request: Request, token: str = "", nome: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    data = await request.body()
    fn = request.headers.get("x-filename", "avatar.png")
    return await asyncio.to_thread(_salva_avatar, nome, fn, data)


@app.post("/api/avatar/rimuovi")
async def avatar_rimuovi(token: str = "", id: str = ""):
    import re
    import shutil
    if not _ok(token):
        raise HTTPException(401)
    if not re.fullmatch(r"[a-z0-9-]{1,50}", id) or not (AVATAR_DIR / id).is_dir():
        raise HTTPException(404)
    shutil.rmtree(AVATAR_DIR / id, ignore_errors=True)
    return {"ok": True}


@app.post("/api/wizard/avatar")
async def wizard_avatar(request: Request, nome: str = ""):
    _solo_locale(request)
    data = await request.body()
    return await asyncio.to_thread(_salva_avatar, nome, request.headers.get("x-filename", "avatar.png"), data)

# ---------------------------------------------------------------- impostazioni avanzate, voce, diagnostica
def _ok_imp(token: str, admin: str = "") -> bool:
    """Un solo PC: basta il token. Con più persone in casa solo il proprietario (token amministratore) cambia le impostazioni."""
    return _ok(token) and (STANDALONE or (bool(admin) and hmac.compare_digest(admin, ADMIN_TOKEN)))


@app.get("/api/impostazioni")
async def api_imp_leggi(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import impostazioni
    d = impostazioni.leggi(cfg)
    d["info"] = {"standalone": STANDALONE, "supervisore": bool(os.environ.get("ALISAI_SUPERVISORE"))}
    return d


@app.post("/api/impostazioni")
async def api_imp_salva(request: Request, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import impostazioni
    d = await request.json()
    return await asyncio.to_thread(impostazioni.salva, core, d.get("valori", {}), d.get("segreti", {}))


@app.get("/api/permessi")
async def api_permessi_leggi(token: str = "", admin: str = ""):
    """Centro permessi: carte con nome, descrizione e stato (mai chiavi, token o indirizzi). Solo proprietario, come le Impostazioni."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import permessi
    return await asyncio.to_thread(permessi.elenco, core)


@app.get("/api/riservatezza")
async def api_riservatezza(token: str = "", admin: str = ""):
    """Riservatezza: cosa resta in casa e cosa esce, a chi e con quali dati (mai chiavi, token o indirizzi). Sola lettura, solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import riservatezza
    return await asyncio.to_thread(riservatezza.elenco, core)


@app.post("/api/permessi")
async def api_permessi_cambia(request: Request, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import permessi
    d = await request.json()
    r = await asyncio.to_thread(permessi.imposta, core, str(d.get("id", "")), bool(d.get("on")), bool(d.get("conferma")))
    r["stato"] = await asyncio.to_thread(permessi.elenco, core)
    return r


@app.get("/api/attese")
async def api_attese(token: str = "", admin: str = "", utente: str = "", forza: int = 0):
    """«Cosa aspetta te»: le decisioni in sospeso. Il proprietario le vede tutte; gli altri solo le proposte di Rebrain che li riguardano."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import attese
    prop = _ok_imp(token, admin)
    return await asyncio.to_thread(attese.quadro, core, "" if prop else utente, prop, bool(forza))


@app.post("/api/attese")
async def api_attese_letto(request: Request, token: str = "", admin: str = ""):
    """azione: letto (tipo=diario): il proprietario ha guardato il Diario, gli errori gravi non contano più come non letti."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import attese
    d = await request.json()
    if str(d.get("azione", "")) != "letto" or not attese.segna_letto(str(d.get("tipo", ""))):
        raise HTTPException(400, "azione sconosciuta")
    return {"ok": True}


@app.get("/api/chiamate")
async def api_chiamate(token: str = "", admin: str = ""):
    """«Imparato dalle chiamate»: regole (Rebrain) e impostazioni cambiate dopo le chiamate con un'altra IA, con prova e annulla; riepiloghi recenti."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import chiamata_appr
    return await asyncio.to_thread(chiamata_appr.elenco, core)


@app.post("/api/chiamate")
async def api_chiamate_azione(request: Request, token: str = "", admin: str = ""):
    """azione: param_approva | param_rifiuta | param_annulla (id) per le impostazioni; le regole si annullano da /api/rebrain."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import chiamata_appr
    d = await request.json()
    az = str(d.get("azione", ""))
    if not az.startswith("param_"):
        raise HTTPException(400, "azione sconosciuta")
    return await asyncio.to_thread(chiamata_appr.azione_parametro, core, str(d.get("id", "")), az[6:])


@app.get("/attese.js")
async def pagina_attese_js():
    return FileResponse(WEB / "attese.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/costi")
async def api_costi(token: str = "", admin: str = ""):
    """«Budget e costi»: stima della spesa, tetti e storico per la pagina. Solo il proprietario; mai chiavi né testi."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import costi
    return await asyncio.to_thread(costi.quadro, cfg)


@app.get("/costi.js")
async def pagina_costi_js():
    return FileResponse(WEB / "costi.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/riservatezza.js")
async def pagina_riservatezza_js():
    return FileResponse(WEB / "riservatezza.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/permessi.js")
async def pagina_permessi_js():
    return FileResponse(WEB / "permessi.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/autoconfig")
async def api_autoconfig(token: str = "", admin: str = "", scheda: str = "", ram: float = 16):
    """Catalogo delle schede e, se ne scegli una, il piano consigliato (non applica niente)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import autoconfig
    hw = await asyncio.to_thread(autoconfig.rileva_hw)   # scansione: il server stesso (Docker/Unraid), il PC o il Mac su cui gira AlisAI
    out = {"taglie": autoconfig.taglie(), "hw": hw, "rilevato": autoconfig.da_sistema(hw)}
    if scheda:
        try:
            out["piano"] = autoconfig.da_scheda_scelta(scheda, ram)
        except ValueError:
            raise HTTPException(400, "scheda sconosciuta")
    return out


@app.post("/api/autoconfig")
async def api_autoconfig_applica(request: Request, token: str = "", admin: str = ""):
    """Applica il piano consigliato per la scheda scelta (scrive le impostazioni; i modelli si scaricano da «Modelli»)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import autoconfig, impostazioni
    d = await request.json()
    try:
        if str(d.get("scheda", "")) == "auto":
            piano = autoconfig.da_sistema(await asyncio.to_thread(autoconfig.rileva_hw))
        else:
            piano = autoconfig.da_scheda_scelta(str(d.get("scheda", "")), float(d.get("ram") or 16))
    except ValueError:
        raise HTTPException(400, "scheda sconosciuta")
    r = await asyncio.to_thread(impostazioni.salva, core, autoconfig.valori_impostazioni(piano), {})
    return {"ok": True, "piano": piano, **r}


@app.get("/modelli.js")
async def pagina_modelli_js():
    return FileResponse(WEB / "modelli.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/modelli")
async def api_modelli(token: str = "", admin: str = "", cosa: str = ""):
    """Impostazioni → Modelli: stato delle tre unità, cursori, profili, ruoli (cosa=scarichi: solo l'avanzamento degli scarichi)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import modelli
    return await asyncio.to_thread(modelli.scarichi if cosa == "scarichi" else modelli.stato, core)


@app.post("/api/modelli")
async def api_modelli_azione(request: Request, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import modelli
    try:
        return await asyncio.to_thread(modelli.azione, core, await request.json())
    except (ValueError, RuntimeError, TimeoutError) as ex:
        return {"ok": False, "errore": str(ex)[:300]}
    except Exception as ex:  # noqa: BLE001
        log.warning("modelli", exc_info=True)
        return {"ok": False, "errore": f"Non riuscito: {str(ex)[:200]}"}


@app.get("/diario.js")
async def pagina_diario_js():
    return FileResponse(WEB / "diario.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/diario")
async def api_diario(token: str = "", admin: str = "", gr: str = "", comp: str = "", giorni: float = 0, q: str = "", cosa: str = ""):
    """Pagina Diario (solo proprietario): eventi in italiano semplice, filtrabili. cosa=riepilogo: testo già oscurato per l'assistenza. cosa=storico: conteggi per tipo nel tempo."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import diario, salute
    if cosa == "riepilogo":
        s = await asyncio.to_thread(salute.stato, core)
        return {"testo": await asyncio.to_thread(diario.riepilogo, giorni or 3, s)}
    if cosa == "storico":
        return await asyncio.to_thread(diario.storico)
    return await asyncio.to_thread(diario.eventi, gr, comp, giorni, q)


@app.get("/api/salute")
async def api_salute(token: str = "", admin: str = "", id: str = "", forza: int = 0):
    """Semafori «cosa funziona ora»; con id e forza=1 è il tasto «Riprova» di quel componente."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import salute
    componenti = await asyncio.to_thread(salute.stato, core, id, bool(forza))
    if id:
        return {"componenti": componenti}
    return {"componenti": componenti, "risorse": await asyncio.to_thread(salute.risorse, core), "esiti": await asyncio.to_thread(salute.esiti)}


@app.get("/api/diario/scarica")
async def api_diario_scarica(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from fastapi.responses import Response
    from alisai import diario
    return Response(await asyncio.to_thread(diario.scarica), media_type="application/x-ndjson",
                    headers={"Content-Disposition": 'attachment; filename="diario-alisai.jsonl"'})


@app.get("/api/versione")
async def api_versione(token: str = ""):
    """Etichetta di versione per la barra in alto e avviso di aggiornamento."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import segnala
    return {**segnala.etichetta(), "versione": segnala.versione(), "aggiornamento": dict(segnala.AGG)}


@app.get("/api/segnala")
async def api_segnala(token: str = "", admin: str = "", file: str = ""):
    """Segnalazioni anonime: impostazioni di invio e (sul server dello sviluppatore) quelle ricevute. file=<nome> legge una segnalazione."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import segnala
    if file:   # solo nomi semplici dentro dati/segnalazioni/<giorno>/
        import re
        if not re.fullmatch(r"\d{4}-\d\d-\d\d/[\w.-]+\.json", file):
            raise HTTPException(400)
        p = DATA / "segnalazioni" / file
        if not p.is_file():
            raise HTTPException(404)
        return json.loads(p.read_text(encoding="utf-8"))
    ricevute = []
    base = DATA / "segnalazioni"
    if base.exists():
        for p in sorted(base.glob("*/*.json"), reverse=True)[:40]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                ricevute.append({"file": f"{p.parent.name}/{p.name}", "ora": d.get("ora", 0), "motivo": d.get("motivo", ""), "id": d.get("id", "")[:8],
                                 "versione": d.get("versione", ""), "eventi": len(d.get("eventi", [])), "commento": d.get("commento", "")[:120]})
            except (OSError, ValueError):
                continue
    return {"consenso": str(cfg.get_path("segnala.consenso", "no")), "url": str(cfg.get_path("segnala.url", "") or ""),
            "chiave": bool(cfg.get_path("segnala.chiave", "")), "id": segnala.id_anonimo(), "versione": segnala.versione(),
            "stato": segnala.stato(), "ricevute": ricevute}


@app.post("/api/segnala")
async def api_segnala_azione(request: Request, token: str = "", admin: str = ""):
    """azione: consenso {valore} · server {url, chiave} · anteprima {commento} · invia {commento}."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import modelli, segnala
    d = await request.json()
    a = d.get("azione")
    if a == "consenso":
        if d.get("valore") not in segnala.CONSENSI:
            raise HTTPException(400)
        modelli._scrivi(core, {"segnala.consenso": d["valore"]})
        return {"ok": True}
    if a == "server":
        url = str(d.get("url", "")).strip()[:200]
        if url and not url.startswith(("http://", "https://")):
            return {"ok": False, "errore": "L'indirizzo deve iniziare con http:// o https://"}
        vals = {"segnala.url": url}
        if str(d.get("chiave", "")).strip():
            vals["segnala.chiave"] = str(d["chiave"]).strip()[:100]
        modelli._scrivi(core, vals)
        return {"ok": True}
    if a == "anteprima":
        return {"ok": True, "pacchetto": await asyncio.to_thread(segnala.pacchetto, core, "manuale", str(d.get("commento", "")))}
    if a == "invia":
        ok, msg = await asyncio.to_thread(segnala.invia, core, "manuale", str(d.get("commento", "")))
        return {"ok": ok, "msg": msg}
    raise HTTPException(400)


@app.api_route("/api/hey", methods=["GET", "POST"])
async def api_hey(token: str = "", on: str = ""):
    """Icona vicino all'orologio: legge o cambia la risposta automatica a «Hey Alisa»."""
    if not _ok(token):
        raise HTTPException(401)
    if on in ("1", "0"):
        core.set_hey(on == "1")
    return {"on": bool(core.hey_attivo())}


@app.post("/api/riavvia")
async def api_riavvia(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    if not os.environ.get("ALISAI_SUPERVISORE"):
        if sys.platform == "linux" and os.path.exists("/.dockerenv"):   # sul server: riavvia il contenitore dall'host (come il comando /restart)
            import subprocess
            subprocess.Popen(["nsenter", "-t", "1", "-m", "--", "sh", "-c", "sleep 2; docker restart alisai"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True}
        raise HTTPException(400, "Il riavvio automatico non è disponibile in questa installazione: riavvia il programma a mano.")
    import threading
    import time
    threading.Thread(target=lambda: (time.sleep(1), os._exit(3)), daemon=True).start()
    return {"ok": True}


@app.get("/api/voce/prova")
async def api_voce_prova(token: str = "", id: str = "sara", testo: str = "Ciao, sono Alisa. Come posso aiutarti oggi?", velocita: float = 1.0):
    if not _ok(token):
        raise HTTPException(401)
    from fastapi.responses import Response

    from alisai.voice import VOCI, anteprima
    if id not in VOCI:
        raise HTTPException(400)
    c = type(cfg)(cfg)
    c["voce"] = {**cfg.get("voce", {}), "velocita": max(.6, min(1.6, velocita))}
    try:
        wav = await asyncio.to_thread(anteprima, c, id, testo[:200])
    except Exception as ex:  # noqa: BLE001
        raise HTTPException(500, f"Questa voce non è disponibile qui ({str(ex)[:80]})") from None
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/voce/campione")
async def api_voce_campione_leggi(token: str = "", audio: int = 0):
    """Voice Studio: c'è già un campione? Con audio=1 lo restituisce per riascoltarlo."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai.voice import clone_motore_installato, clone_riferimento
    rif = clone_riferimento()
    if audio:
        if not rif.exists():
            raise HTTPException(404)
        return FileResponse(rif, media_type="audio/wav")
    durata = 0.0
    if rif.exists():
        import wave
        with wave.open(str(rif)) as w:
            durata = round(w.getnframes() / w.getframerate(), 1)
    return {"presente": rif.exists(), "durata": durata, "motore": clone_motore_installato(),
            "attiva": cfg.get_path("voce.tts", "") == "clone"}


@app.post("/api/voce/campione")
async def api_voce_campione(request: Request, token: str = ""):
    """Voice Studio: campione della tua voce, registrato nell'app o caricato come file (mp3, wav, m4a, ogg, webm, anche un video).
    Si salva già pronto per la clonazione: WAV mono 24 kHz, 6-25 secondi, senza silenzi ai bordi."""
    if not _ok(token):
        raise HTTPException(401)
    data = await request.body()
    if len(data) > 80 * 1024 * 1024 or len(data) < 2000:
        raise HTTPException(400, "File troppo breve o troppo grande (massimo 80 MB)")
    from alisai.voice import clone_riferimento, prepara_riferimento
    try:
        durata = await asyncio.to_thread(prepara_riferimento, data, clone_riferimento())
    except ValueError as ex:
        raise HTTPException(400, str(ex)) from None
    return {"ok": True, "durata": round(durata, 1)}


@app.delete("/api/voce/campione")
async def api_voce_campione_elimina(token: str = ""):
    """Cancella il campione della voce (privacy: resta solo se lo vuoi)."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai.voice import clone_riferimento
    rif = clone_riferimento()
    for f in rif.parent.glob("*"):
        if f.is_file():
            f.unlink()
    return {"ok": True}


@app.get("/api/comandi")
async def api_comandi(token: str = ""):
    """La lista dei comandi con «/» che l'app mostra mentre scrivi."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import comandi
    extra = [("approva", "nome", "Attiva una nuova abilità in attesa"), ("rifiuta", "nome", "Scarta una nuova abilità")]
    return {"comandi": [{"nome": n, "arg": a, "desc": d} for n, a, d in comandi.ELENCO + extra]}


@app.get("/api/dialogo")
async def api_dialogo(token: str = "", admin: str = ""):
    """Stato della scuola di Alisa (dialogo con altre IA) e IA esterne utilizzabili come maestri."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import dialogo_ia
    ok, nomi = dialogo_ia.disponibile(core)
    return {"disponibile": ok, "con": nomi, "maestri": await asyncio.to_thread(dialogo_ia.maestri, core), "argomenti": dialogo_ia.ARGOMENTI,
            "file_consigliati": dialogo_ia.FILE_CONSIGLIATI, **dialogo_ia.stato()}


@app.get("/api/dialogo/storico")
async def api_dialogo_storico(token: str = "", admin: str = "", id: str = ""):
    """Lezioni passate: elenco, oppure (con id) una lezione intera."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import dialogo_ia
    if id:
        d = dialogo_ia.storico_get(id)
        if d is None:
            raise HTTPException(404)
        return d
    return {"lezioni": dialogo_ia.storico()}


@app.post("/api/dialogo")
async def api_dialogo_az(request: Request, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import dialogo_ia
    d = await request.json()
    az = d.get("azione")
    if az == "ferma":
        return dialogo_ia.ferma()
    if az == "rispondi":   # risposta del maestro «a mano»
        return dialogo_ia.rispondi(str(d.get("testo", "")))
    if az == "codice":   # applica o scarta una modifica proposta: solo su clic dell'utente
        return await asyncio.to_thread(dialogo_ia.codice_azione, str(d.get("id", "")), str(d.get("op", "")))
    return await asyncio.to_thread(dialogo_ia.avvia, core, str(d.get("obiettivo", "")), int(d.get("scambi") or 4), bool(d.get("impara", True)),
                                   [str(x) for x in (d.get("maestri") or [])], bool(d.get("esame", True)), d.get("codice") if isinstance(d.get("codice"), dict) else None)


@app.get("/api/rapporto")
async def api_rapporto(token: str = "", admin: str = ""):
    """Rapporto da passare a un'IA di sviluppo (Claude Code…): stato, errori e istruzioni per collegarla ad Alisa. Senza segreti, dati personali oscurati."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import dialogo_ia
    return {"testo": await asyncio.to_thread(dialogo_ia.rapporto, core)}


@app.get("/audio.js")
async def pagina_audio_js():
    return FileResponse(WEB / "audio.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/audio/dispositivi")
async def api_audio_dispositivi(token: str = "", admin: str = ""):
    """Dispositivi audio del computer su cui gira AlisAI (se ha il riconoscimento vocale incluso: PC con il programma completo)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    if not STANDALONE:
        return {"ok": False, "msg": "Il microfono della parola «Hey Alisa» è quello del programma sul PC: si sceglie lì (questo è il server)."}
    try:
        import sounddevice as sd
    except Exception:  # noqa: BLE001
        return {"ok": False, "msg": "Il componente audio del PC non è installato (si aggiunge da Impostazioni → Componenti)."}

    def elenco():
        devs = sd.query_devices()
        return {"ok": True, "ingressi": [{"id": i, "nome": d["name"]} for i, d in enumerate(devs) if d["max_input_channels"] > 0],
                "uscite": [{"id": i, "nome": d["name"]} for i, d in enumerate(devs) if d["max_output_channels"] > 0],
                "ingresso_attuale": str(cfg.get_path("voce.microfono", "") or ""), "uscita_attuale": str(cfg.get_path("voce.uscita", "") or "")}
    return await asyncio.to_thread(elenco)


@app.get("/wiki.js")
async def pagina_wiki_js():
    return FileResponse(WEB / "wiki.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/sogno.js")
async def pagina_sogno_js():
    return FileResponse(WEB / "sogno.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/palestra.js")
async def pagina_palestra_js():
    return FileResponse(WEB / "palestra.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/revisione.js")
async def pagina_revisione_js():
    return FileResponse(WEB / "revisione.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/widget.js")
async def pagina_widget_js():
    return FileResponse(WEB / "widget.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/dialogo.js")
async def pagina_dialogo_js():
    return FileResponse(WEB / "dialogo.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/senzafiltri.js")
async def pagina_senzafiltri_js():
    return FileResponse(WEB / "senzafiltri.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/modi.js")
async def pagina_modi_js():
    return FileResponse(WEB / "modi.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/componenti.js")
async def componenti_js():
    return FileResponse(WEB / "componenti.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/componenti")
async def api_componenti(token: str = "", admin: str = ""):
    """Impostazioni → Componenti (solo versione per un solo PC): cosa si può aggiungere o togliere."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    import shutil

    from alisai import componenti
    return {"componenti": componenti.elenco(), "disco_libero_gb": round(shutil.disk_usage(str(DATA)).free / 2**30)}


@app.post("/api/componenti")
async def api_componenti_azione(request: Request, token: str = "", admin: str = ""):
    """azione: installa | rimuovi, id del componente."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import componenti
    d = await request.json()
    if d.get("azione") == "installa":
        return componenti.installa(str(d.get("id", "")))
    if d.get("azione") == "rimuovi":
        return componenti.rimuovi(str(d.get("id", "")))
    raise HTTPException(400)


# ---------------------------------------------------------------- Router: il modello di casa per altri programmi (indirizzo compatibile OpenAI)
def _chiave_router(request: Request) -> dict:
    from alisai import router
    if router.da_fuori(request) and not cfg.get_path("router.da_fuori", False):
        raise router.Errore(403, "Il Router risponde solo dalla rete di casa.")
    tipo, _, chiave = (request.headers.get("authorization") or "").partition(" ")
    voce = router.valida(chiave.strip()) if tipo.lower() == "bearer" else None
    if not voce:
        raise router.Errore(401, "Chiave mancante o non valida: creane una dalla scrivania di Alisa, in Router.", "invalid_api_key")
    return voce


@app.get("/v1/models")
async def router_modelli(request: Request):
    from fastapi.responses import JSONResponse

    from alisai import router
    try:
        _chiave_router(request)
        return router.modelli(core)
    except router.Errore as e:
        return JSONResponse(e.corpo(), status_code=e.stato)


@app.post("/v1/chat/completions")
async def router_chat(request: Request):
    from fastapi.responses import JSONResponse, StreamingResponse

    from alisai import router
    try:
        voce = _chiave_router(request)
        if int(request.headers.get("content-length") or 0) > 32 * 1024 * 1024:
            raise router.Errore(413, "richiesta troppo grande")
        try:
            d = await request.json()
        except ValueError:
            raise router.Errore(400, "richiesta non valida") from None
        if not isinstance(d, dict):
            raise router.Errore(400, "richiesta non valida")
        if d.get("stream"):
            router.richiesta(core, d)   # gli errori di forma escono col loro codice, prima di cominciare a scrivere
            return StreamingResponse(router.a_pezzi(core, voce, d), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
        return await router.completa(core, voce, d)
    except router.Errore as e:
        return JSONResponse(e.corpo(), status_code=e.stato, headers={"Retry-After": "10"} if e.stato in (429, 503) else None)


@app.get("/api/router")
async def api_router(token: str = "", admin: str = ""):
    """Chiavi (senza mostrarle) e consumi dei programmi che usano il modello di casa. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import router
    return {**router.elenco(core), "porta": int(cfg.get_path("server.porta", 8765))}


@app.post("/api/router")
async def api_router_azione(request: Request, token: str = "", admin: str = ""):
    """azione: crea (nome) | togli (id). La chiave si vede solo alla creazione."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import router
    d = await request.json()
    if d.get("azione") == "crea":
        return router.crea_chiave(d.get("nome", ""))
    if d.get("azione") == "togli":
        return router.togli_chiave(str(d.get("id", "")))
    raise HTTPException(400)


@app.post("/api/scrivania/testo")
async def api_scrivania_testo(request: Request, token: str = "", admin: str = ""):
    """Post-it: riassumi | riscrivi | elenco | inglese. Solo testo: nessuno strumento e niente nella conversazione."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import router
    d = await request.json()
    try:
        return {"ok": True, "testo": await router.testo(core, str(d.get("azione", "")), str(d.get("testo", "")))}
    except router.Errore as e:
        return {"ok": False, "errore": e.testo}


@app.get("/api/scrivania/oggi")
async def api_scrivania_oggi(token: str = "", admin: str = "", utente: str = ""):
    """Riquadro «Oggi»: promemoria attivi e appuntamenti. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import scrivania
    return await asyncio.to_thread(scrivania.oggi, core, utente)


@app.get("/api/scrivania/salvataggi")
async def api_scrivania_salvataggi(token: str = "", admin: str = ""):
    """Salvataggi della scrivania, dal più recente. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import scrivania
    return {"salvataggi": await asyncio.to_thread(scrivania.salvataggi)}


@app.post("/api/scrivania/salvataggi")
async def api_scrivania_salvataggi_azione(request: Request, token: str = "", admin: str = ""):
    """azione: salva {nome, stato, auto} | apri {id} | ripristina {cose, stato} (post-it, attività e testi) | togli {id}. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import scrivania
    if int(request.headers.get("content-length") or 0) > 16 * 1024 * 1024:
        raise HTTPException(413)
    d = await request.json()
    a = d.get("azione")
    if a == "salva":
        return await asyncio.to_thread(scrivania.salva, d.get("nome", ""), d.get("stato"), bool(d.get("auto")))
    if a == "apri":
        return await asyncio.to_thread(scrivania.apri_salvataggio, d.get("id", ""))
    if a == "ripristina":
        return await asyncio.to_thread(scrivania.ripristina_cose, d.get("cose"), d.get("stato"))
    if a == "togli":
        return await asyncio.to_thread(scrivania.togli_salvataggio, d.get("id", ""))
    raise HTTPException(400)


@app.get("/api/scrivania/nas")
async def api_scrivania_nas(token: str = "", admin: str = "", programmi: int = 0):
    """Archiviazione: dischi, gruppi, cartelle, avvisi; con programmi=1 il peso dei contenitori. Sola lettura, solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import nas_stato
    return {"programmi": await asyncio.to_thread(nas_stato.programmi)} if programmi else await asyncio.to_thread(nas_stato.stato)


@app.get("/api/scrivania/mese")
async def api_scrivania_mese(token: str = "", admin: str = "", utente: str = "", anno: int = 0, mese: int = 0):
    """Calendario: appuntamenti di un mese (null se il calendario non è collegato). Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import scrivania
    return {"eventi": await asyncio.to_thread(scrivania.mese, utente, anno, mese)}


@app.post("/api/scrivania")
async def api_scrivania(request: Request, token: str = "", admin: str = ""):
    """Post-it e siti: riceve quelli cambiati, risponde con tutti. Oppure {ricorda: testo, ora} e {fatto: id} per i promemoria. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import scrivania
    if int(request.headers.get("content-length") or 0) > 4 * 1024 * 1024:
        raise HTTPException(413)
    d = await request.json()
    if "ricorda" in d:
        return await asyncio.to_thread(scrivania.ricorda, core, d["ricorda"], d.get("ora", ""), d.get("giorno", ""))
    if "fatto" in d:
        await asyncio.to_thread(core.memory.done_reminder, int(d["fatto"]))
        return {"ok": True}
    c = d.get("cose")
    return {"ok": True, "cose": await asyncio.to_thread(scrivania.cose, c if isinstance(c, list) else None)}


@app.get("/scrivania.js")
async def scrivania_js():
    return FileResponse(WEB / "scrivania.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/scrivania_strumenti.js")
async def scrivania_strumenti_js():
    return FileResponse(WEB / "scrivania_strumenti.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/suite.js")
async def suite_js():
    return FileResponse(WEB / "suite.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/suite")
async def api_suite(token: str = "", admin: str = ""):
    """Suite: programmi per lavorare da scaricare sul server, con il loro stato. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import suite
    suite.configura(cfg)
    return await asyncio.to_thread(suite.elenco)


@app.post("/api/suite")
async def api_suite_azione(request: Request, token: str = "", admin: str = ""):
    """azione: installa | accendi | spegni | togli | password, id del pacchetto (solo quelli del catalogo)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import suite
    suite.configura(cfg)
    d = await request.json()
    pid, azione = str(d.get("id", "")), str(d.get("azione", ""))
    if azione == "password":
        return await asyncio.to_thread(suite.password, pid)
    return await asyncio.to_thread(suite.esegui, pid, azione)


@app.get("/risorse.js")
async def risorse_js():
    return FileResponse(WEB / "risorse.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/collega.js")
async def collega_js():
    return FileResponse(WEB / "collega.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/collega")
async def collega_pagina():
    """Pagina che il telefono apre dal QR: da qui si passa all'app o si resta nel browser."""
    return FileResponse(WEB / "collega.html", headers={"Cache-Control": "no-store"})


@app.api_route("/alisai.apk", methods=["GET", "HEAD"])
async def app_android():
    """L'app Android, se è stata costruita: dentro non ci sono chiavi né indirizzi, quindi si scarica senza accesso."""
    f = WEB / "AlisAI.apk"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="application/vnd.android.package-archive", filename="AlisAI.apk", headers={"Cache-Control": "no-cache"})


@app.post("/api/collega/crea")
async def api_collega_crea(request: Request, token: str = "", admin: str = ""):
    """Un codice usa e getta con il suo QR. Solo proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import accesso, collega
    d = await request.json()
    ind = collega.ricorda(d.get("indirizzo")) or collega.indirizzo() or collega.pulito(accesso.STATO.get("url"))
    if not ind:
        return {"ok": False}
    mio = d.get("proprietario") is True   # il telefono del proprietario entra col suo nome vero, non con quello scritto nel browser: altrimenti Alisa lo crede un'altra persona
    codice = collega.crea((mio and core.cfg.get("nome_utente", "")) or collega.nome_vero(core.cfg, d.get("utente")), mio)
    return {"ok": True, "codice": codice, "indirizzo": ind, "qr": accesso.qr_svg(f"{ind}/collega#{codice}"), "minuti": collega.DURATA // 60}


@app.post("/api/collega")
async def api_collega(request: Request):
    """Il telefono consegna il codice e riceve le chiavi. Un codice sbagliato vale 401, quindi conta anche per il freno ai tentativi."""
    from alisai import collega
    d = await request.json()
    r = collega.usa(d.get("codice") if isinstance(d, dict) else None)
    if not r:
        raise HTTPException(401)
    log.warning("telefono collegato con un codice (%s)", "proprietario" if r["proprietario"] else "persona di casa")
    return JSONResponse({"token": TOKEN, "utente": r["utente"], "admin": ADMIN_TOKEN if r["proprietario"] else ""}, headers={"Cache-Control": "no-store"})


@app.get("/accesso.js")
async def accesso_js():
    return FileResponse(WEB / "accesso.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


def _info_accesso() -> dict:
    from alisai import accesso
    st = accesso.STATO
    porta = int(cfg.get_path("server.porta", 8765))
    link = (st["url"] + "/#token=" + TOKEN) if st.get("attivo") and st.get("url") else ""
    return {"sistemi": accesso.SISTEMI, "scelto": accesso.scelto(), "attivo": bool(st.get("attivo")), "url": st.get("url", ""), "errore": st.get("errore", ""),
            "fase": st.get("fase", ""), "tailscale": accesso.tailscale_stato(), "cloudflared": accesso.cloudflared_installato(),
            "ip_lan": accesso.ip_lan(), "porta": porta, "host": str(cfg.get_path("server.host", "127.0.0.1")), "link": link, "qr": accesso.qr_svg(link) if link else ""}


@app.websocket("/termpc")
async def terminale_pc(ws: WebSocket, token: str = "", cols: int = 100, rows: int = 30, host: str = ""):
    """Terminale (PowerShell) del PC dove gira AlisAI: solo versione per un solo PC, solo da questo stesso computer (mai da tunnel o rete), con la chiave."""
    from alisai import accesso, termpc
    h = ws.headers
    locale = (STANDALONE and ws.client and ws.client.host in ("127.0.0.1", "::1") and accesso.locale_host_ok(h.get("host", ""))
              and not any(k in h for k in ("x-forwarded-for", "cf-connecting-ip", "forwarded", "tailscale-user-login", "x-forwarded-host")))
    if not locale or not _ok(token):
        await ws.close(code=4401)
        return
    if not termpc.disponibile():
        await ws.accept()
        await ws.send_bytes("\r\n\x1b[33mIl terminale del PC non è ancora installato: Impostazioni → Componenti → «Terminale del PC».\x1b[0m\r\n".encode())
        await ws.close()
        return
    await ws.accept()
    from alisai import toolkit
    cmd = toolkit.comando_ssh(host) if host else None
    toolkit.registra("terminale", f"PC{' · ' + cmd if cmd else ''}", "aperto")
    await termpc.ponte(ws, cols, rows, cmd or "")


@app.get("/vendor/{nome}")
async def vendor(nome: str):   # xterm in locale: niente CDN, funziona anche senza internet
    tipi = {"xterm.js": "text/javascript", "xterm-addon-fit.js": "text/javascript", "xterm.css": "text/css"}
    if nome not in tipi:
        raise HTTPException(404)
    return FileResponse(WEB / "vendor" / nome, media_type=tipi[nome], headers={"Cache-Control": "public, max-age=86400"})


@app.post("/mcp")
async def mcp_endpoint(request: Request, token: str = ""):
    """Alisa come server MCP (JSON-RPC su HTTP). Spento di base; serve la chiave (Authorization: Bearer …)."""
    from alisai import mcp_cfg, mcp_server
    from alisai.tools import REGISTRY
    if not mcp_cfg.leggi()["server"].get("attivo"):
        raise HTTPException(404)
    h = request.headers.get("authorization", "")
    chiave = h[7:].strip() if h.lower().startswith("bearer ") else token
    if not _ok(chiave):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Chiave di accesso mancante o errata."}}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
    try:
        corpo = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON non valido"}}, status_code=400)
    if isinstance(corpo, list):
        ris = [r for r in [await asyncio.to_thread(mcp_server.gestisci, m, REGISTRY) for m in corpo] if r is not None]
        return JSONResponse(ris) if ris else JSONResponse(None, status_code=202)
    r = await asyncio.to_thread(mcp_server.gestisci, corpo, REGISTRY)
    return JSONResponse(r) if r is not None else JSONResponse(None, status_code=202)


@app.get("/mcp")
async def mcp_get():
    raise HTTPException(405)


@app.get("/mcp.js")
async def mcp_js():
    return FileResponse(WEB / "mcp.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/mcp")
async def api_mcp(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import mcp_cfg, mcp_client, mcp_server
    from alisai.tools import REGISTRY
    cfg_ = mcp_cfg.leggi()
    offerti = {t.name for t in mcp_server.scelti(REGISTRY, cfg_)}
    tools = [{"nome": t.name, "desc": t.description[:140], "pericoloso": bool(t.dangerous), "gruppo": mcp_server._modulo(t), "offerto": t.name in offerti}
             for t in mcp_server.esponibili(REGISTRY)]
    cl = [{**{k: v for k, v in c.items() if k != "header"}, "header": sorted((c.get("header") or {}).keys()), "stato": mcp_client.STATO.get(c.get("id"), {})} for c in cfg_["client"]]
    return {"server": {**cfg_["server"], "strumenti": None if cfg_["server"]["strumenti"] is None else list(cfg_["server"]["strumenti"])}, "tools": tools, "client": cl, "registro": mcp_server.registro(25)}


@app.post("/api/mcp")
async def api_mcp_azione(request: Request, token: str = "", admin: str = ""):
    """azione: server_salva · client_salva · client_elimina · client_toggle · client_tool · client_prova · client_ricollega."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    import shlex
    import threading
    from alisai import mcp_cfg, mcp_client
    d = await request.json()
    a = d.get("azione")
    cfg_ = mcp_cfg.leggi()
    if a == "server_salva":
        s = d.get("server") or {}
        cfg_["server"] = {"attivo": bool(s.get("attivo")), "pericolosi": bool(s.get("pericolosi")),
                          "strumenti": None if s.get("strumenti") is None else [str(x) for x in s["strumenti"]][:300]}
        mcp_cfg.scrivi(cfg_)
        return {"ok": True}
    if a in ("client_salva", "client_prova"):
        c = d.get("server") or {}
        tipo = "http" if c.get("tipo") == "http" else "stdio"
        nuovo = {"id": mcp_cfg.id_sicuro(str(c.get("id") or c.get("nome") or "")), "nome": str(c.get("nome") or "Server MCP").strip()[:40], "tipo": tipo, "attivo": bool(c.get("attivo", True)),
                 "disabilitati": [str(x) for x in c.get("disabilitati") or []], "fidati": [str(x) for x in c.get("fidati") or []]}
        if tipo == "http":
            nuovo["url"] = str(c.get("url") or "").strip()
            nuovo["header"] = {str(k): str(v) for k, v in (c.get("header") or {}).items() if str(k).strip()}
        else:
            if not c.get("confermo"):
                return {"ok": False, "msg": "Conferma di sapere che questo programma verrà eseguito su questo computer."}
            args = c.get("args")
            nuovo["comando"] = str(c.get("comando") or "").strip()
            nuovo["args"] = [str(x) for x in args] if isinstance(args, list) else shlex.split(str(args or ""), posix=(os.name != "nt"))
            nuovo["env"] = {str(k): str(v) for k, v in (c.get("env") or {}).items() if str(k).strip()}
        if a == "client_prova":
            return await asyncio.to_thread(mcp_client.prova, nuovo)
        vecchi = [x for x in cfg_["client"] if x.get("id") == nuovo["id"]]
        if vecchi:   # non si perdono le chiavi già salvate se il campo è lasciato vuoto
            if tipo == "http" and not nuovo.get("header"):
                nuovo["header"] = vecchi[0].get("header", {})
        cfg_["client"] = [x for x in cfg_["client"] if x.get("id") != nuovo["id"]][:19] + [nuovo]
        mcp_cfg.scrivi(cfg_)
        st = await asyncio.to_thread(mcp_client.collega, nuovo)
        return {"ok": True, "id": nuovo["id"], "stato": st}
    c = next((x for x in cfg_["client"] if x.get("id") == d.get("id")), None)
    if not c:
        raise HTTPException(404)
    if a == "client_elimina":
        mcp_client.scollega(c["id"]); cfg_["client"] = [x for x in cfg_["client"] if x is not c]; mcp_cfg.scrivi(cfg_); mcp_client.STATO.pop(c["id"], None)
        return {"ok": True}
    if a == "client_toggle":
        c["attivo"] = bool(d.get("attivo")); mcp_cfg.scrivi(cfg_)
        return {"ok": True, "stato": await asyncio.to_thread(mcp_client.collega, c)}
    if a == "client_tool":
        campo = "disabilitati" if d.get("campo") == "attivo" else "fidati"
        lista = set(c.get(campo) or []); nome = str(d.get("nome", ""))
        on = bool(d.get("valore"))
        if campo == "disabilitati":
            (lista.discard if on else lista.add)(nome)
        else:
            (lista.add if on else lista.discard)(nome)
        c[campo] = sorted(lista); mcp_cfg.scrivi(cfg_)
        return {"ok": True, "stato": await asyncio.to_thread(mcp_client.collega, c)}
    if a == "client_ricollega":
        return {"ok": True, "stato": await asyncio.to_thread(mcp_client.collega, c)}
    raise HTTPException(400)


@app.get("/sezioni.js")
async def sezioni_js():
    return FileResponse(WEB / "sezioni.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/pannelli.js")
async def pannelli_js():
    return FileResponse(WEB / "pannelli.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/toolkit.js")
async def toolkit_js():
    return FileResponse(WEB / "toolkit.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/toolkit")
async def api_toolkit(token: str = "", admin: str = ""):
    """Toolkit IT: catalogo degli strumenti, ambito delle scansioni, host SSH, stato di nmap e del terminale."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import termpc, toolkit
    return {"strumenti": toolkit.catalogo(), "ambito": {"locali": [str(n) for n in toolkit.reti_locali()], "extra": toolkit.reti_extra()},
            "ssh": toolkit.host_ssh(), "nmap": bool(toolkit.nmap_percorso()), "registro": toolkit.registro(40),
            "terminale": {"pc": STANDALONE and termpc.disponibile(), "pc_installabile": STANDALONE and os.name == "nt", "server": not STANDALONE}}


@app.post("/api/toolkit")
async def api_toolkit_azione(request: Request, token: str = "", admin: str = ""):
    """azione: esegui {id, params} · ambito_aggiungi {rete, confermo} · ambito_togli {rete} · ssh_salva {host:[…]}."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import toolkit
    d = await request.json()
    a = d.get("azione")
    try:
        if a == "esegui":
            return {"ok": True, "job": toolkit.avvia(str(d.get("id", "")), d.get("params") or {})}
        if a == "ambito_aggiungi":
            return {"ok": True, "rete": toolkit.aggiungi_ambito(str(d.get("rete", "")), bool(d.get("confermo")))}
        if a == "ambito_togli":
            toolkit.togli_ambito(str(d.get("rete", "")))
            return {"ok": True}
        if a == "ssh_salva":
            return {"ok": True, "ssh": toolkit.salva_host_ssh(d.get("host") or [])}
    except (ValueError, PermissionError) as e:
        return {"ok": False, "msg": str(e)}
    raise HTTPException(400)


@app.get("/api/toolkit/note")
async def api_toolkit_note(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import toolkit_extra
    return {"note": toolkit_extra.note_leggi()}


@app.post("/api/toolkit/note")
async def api_toolkit_note_salva(request: Request, token: str = "", admin: str = ""):
    """Salva tutte le note del blocco note del Toolkit (si sostituiscono)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import toolkit_extra
    try:
        return {"ok": True, "n": toolkit_extra.note_salva((await request.json()).get("note") or [])}
    except ValueError as e:
        return {"ok": False, "msg": str(e)}


@app.get("/api/toolkit/job")
async def api_toolkit_job(job: str = "", da: int = 0, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import toolkit
    return toolkit.job(job, max(0, da))


@app.get("/api/risorse")
async def api_risorse(token: str = "", admin: str = ""):
    """Impostazioni → Computer di casa: altri PC con Ollama che aiutano AlisAI (solo rete privata)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import risorse_casa
    return {"risorse": await asyncio.to_thread(risorse_casa.stato)}


@app.post("/api/risorse")
async def api_risorse_azione(request: Request, token: str = "", admin: str = ""):
    """azione: prova {url} · salva {risorse:[{id?,nome,url,modello,tier,attivo}]}."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import risorse_casa
    d = await request.json()
    if d.get("azione") == "prova":
        return await asyncio.to_thread(risorse_casa.prova, str(d.get("url", "")))
    if d.get("azione") == "salva":
        try:
            await asyncio.to_thread(risorse_casa.salva, d.get("risorse") or [])
        except ValueError as e:
            return {"ok": False, "msg": str(e)}
        return {"ok": True, "risorse": await asyncio.to_thread(risorse_casa.stato)}
    raise HTTPException(400)


@app.get("/api/accesso")
async def api_accesso(token: str = "", admin: str = ""):
    """Impostazioni → Accesso da fuori (solo versione per un solo PC). Il link contiene la chiave: si mostra solo a chi ha già la chiave."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    return _info_accesso()


@app.post("/api/accesso")
async def api_accesso_azione(request: Request, token: str = "", admin: str = ""):
    """azione: scegli {sistema} · ferma · installa_cloudflared."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    import threading

    from alisai import accesso
    d = await request.json()
    a = d.get("azione")
    porta = int(cfg.get_path("server.porta", 8765))
    host = str(cfg.get_path("server.host", "127.0.0.1"))
    if a == "scegli":
        s = str(d.get("sistema", "nessuno"))
        accesso.memorizza(s)
        if s == "nessuno":
            accesso.ferma()
            accesso.STATO.update(sistema="nessuno", errore="")
        else:   # l'avvio può durare (scarico, collegamento): in un thread; la pagina rilegge lo stato
            accesso.STATO.update(sistema=s, errore="", fase="avvio")
            threading.Thread(target=lambda: (accesso.avvia(s, porta, host), accesso.STATO.update(fase="")), daemon=True).start()
        return {"ok": True, "serve_riavvio": s == "vpn" and host not in ("0.0.0.0", "::")}
    if a == "ferma":
        accesso.ferma()
        return {"ok": True}
    if a == "installa_cloudflared":
        threading.Thread(target=accesso.installa_cloudflared, daemon=True).start()
        return {"ok": True}
    raise HTTPException(400)


@app.get("/api/modi")
async def api_modi(token: str = "", utente: str = ""):
    """I modi di AlisAI (profili di comportamento) e quello attivo di questa persona."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import modi
    st = modi.stato(utente, cfg)
    st["modelli"] = await asyncio.to_thread(modi.modelli_disponibili, core)   # per la tendina dei modelli
    return st


@app.post("/api/modi")
async def api_modi_azione(request: Request, token: str = "", utente: str = "", admin: str = ""):
    """Cambiare modo può farlo chiunque abbia il token (vale per la sua persona); creare/modificare/eliminare modi solo il proprietario."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import modi
    d = await request.json()
    if d.get("azione") != "imposta" and not _ok_imp(token, admin):
        raise HTTPException(401)
    try:
        return await asyncio.to_thread(modi.azione, core, utente, d)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/senzafiltri")
async def api_senza_filtri(request: Request, token: str = "", admin: str = ""):
    """Stato, accensione e spegnimento di «senza filtri»: solo il proprietario."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import senza_filtri
    d = await request.json()
    azione = d.get("azione")
    if azione == "accendi":
        try:
            return await asyncio.to_thread(senza_filtri.accendi, core, str(d.get("modello") or ""))
        except ValueError as e:
            raise HTTPException(400, str(e))
    if azione == "spegni":
        senza_filtri.spegni(core)
    return await asyncio.to_thread(senza_filtri.stato, core, str(d.get("chiave") or ""))


@app.get("/api/mente")
async def api_mente(token: str = "", utente: str = ""):
    """Pannello «Mente»: tutto ciò che AlisAI sa di te e come deve comportarsi, più il registro di ciò che è uscito dal computer."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import privacy
    from alisai.memory import ETICHETTE
    return {"voci": core.memory.mente(utente), "etichette": ETICHETTE, "impara_auto": bool(cfg.get_path("mente.impara_auto", True)),
            "uscite": privacy.leggi(40)}


def _conv_avvisa(pers: str, cid: int, motivo: str):
    """Gli altri schermi della stessa persona ricaricano la conversazione mostrata."""
    from alisai import conversazioni
    for o in list(core.clients.values()):
        if o.kind == "web" and conversazioni.persona(core.memory, o.user) == pers:
            o.send({"type": "conv_cambiata", "id": cid, "motivo": motivo})


@app.get("/api/conv")
async def api_conv(token: str = "", utente: str = ""):
    """Conversazioni salvate della persona + cartelle (ognuno vede solo le sue)."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import conversazioni as cv
    return await asyncio.to_thread(cv.elenco, core.memory, cv.persona(core.memory, utente), getattr(core.brain, "max_turns", 12))


@app.get("/api/conv/cerca")
async def api_conv_cerca(token: str = "", utente: str = "", q: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    from alisai import conversazioni as cv
    return {"trovate": await asyncio.to_thread(cv.cerca, core.memory, cv.persona(core.memory, utente), q)}


@app.get("/api/conv/{cid}")
async def api_conv_apri(cid: int, token: str = "", utente: str = ""):
    """Apre una conversazione (diventa quella corrente: è lì che scrivono anche Telegram e Discord)."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import conversazioni as cv
    try:
        return await asyncio.to_thread(cv.apri, core.memory, cv.persona(core.memory, utente), cid, getattr(core.brain, "max_turns", 12))
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.post("/api/conv")
async def api_conv_azione(request: Request, token: str = "", utente: str = ""):
    """azione: nuova | rinomina | elimina | ripristina | sposta | compatta | cartella_salva | cartella_elimina."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import conversazioni as cv
    d, mem = await request.json(), core.memory
    pers, az = cv.persona(mem, utente), d.get("azione")
    try:
        if az == "nuova":
            cid = await asyncio.to_thread(cv.nuova, mem, pers, d.get("cartella_id"))
            _conv_avvisa(pers, cid, "nuova")
            return {"ok": True, "id": cid}
        if az == "rinomina":
            await asyncio.to_thread(cv.rinomina, mem, pers, int(d["id"]), str(d.get("titolo", "")))
        elif az == "elimina":
            cid = int(d["id"])
            era = cv.corrente(mem, pers) == cid
            await asyncio.to_thread(cv.elimina, mem, pers, cid)
            if era:   # eliminata quella aperta: se ne apre un'altra (o una nuova), così Telegram e Discord non scrivono nel vuoto
                nuovo = await asyncio.to_thread(cv.nuova, mem, pers, None)
                _conv_avvisa(pers, nuovo, "eliminata")
                return {"ok": True, "corrente": nuovo}
        elif az == "ripristina":
            await asyncio.to_thread(cv.ripristina, mem, pers, int(d["id"]))
        elif az == "sposta":
            await asyncio.to_thread(cv.sposta, mem, pers, int(d["id"]), d.get("cartella_id"))
        elif az == "compatta":
            r = await asyncio.to_thread(cv.compatta, core, pers, int(d["id"]))
            _conv_avvisa(pers, int(d["id"]), "compattata")
            return {"ok": True, **r}
        elif az == "cartella_salva":
            fid = await asyncio.to_thread(cv.cartella_salva, mem, pers, d.get("id"), d.get("nome", ""), d.get("istruzioni", ""), d.get("note", ""))
            return {"ok": True, "id": fid}
        elif az == "cartella_elimina":
            await asyncio.to_thread(cv.cartella_elimina, mem, pers, int(d["id"]))
        else:
            raise HTTPException(400, "azione sconosciuta")
    except (KeyError, ValueError) as e:
        raise HTTPException(400, str(e.args[0] if e.args else e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    return {"ok": True}


@app.get("/api/notte")
async def api_notte(token: str = "", admin: str = ""):
    """Il rapporto della notte (anteprima di quello che arriverebbe su Telegram) e l'ultimo inviato."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import notte
    c = await asyncio.to_thread(notte.componi, core)
    m = notte.maratona(core)
    return {"anteprima": c["testo"], "novita": c["novita"], "ultimo": notte._leggi(), "impostazioni": {"giri": core.cfg.get_path("notte.giri", 3), "ore_max": core.cfg.get_path("notte.ore_max", 7), "solo_server": core.cfg.get_path("notte.solo_server", True) in (True, "true", "True", 1)}, "maratona": {**m.stato, "riepilogo": m.riepilogo() if m.stato.get("inizio") else ""}}


@app.post("/api/notte")
async def api_notte_azione(request: Request, token: str = "", admin: str = ""):
    """azione: invia (manda subito il rapporto su Telegram)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import notte
    d = await request.json()
    if d.get("azione") == "invia":
        return {"ok": True, "esito": await asyncio.to_thread(notte.invia, core, True)}
    if d.get("azione") == "maratona":
        return notte.maratona(core).avvia(d.get("giri") or core.cfg.get_path("notte.giri", 3), d.get("ore") or core.cfg.get_path("notte.ore_max", 7))
    if d.get("azione") == "maratona_ferma":
        return notte.maratona(core).ferma()
    raise HTTPException(400, "azione sconosciuta")


@app.get("/api/wiki")
async def api_wiki(token: str = "", admin: str = "", pagina: str = ""):
    """Second brain: stato, pagine, diario, regole; con pagina=… il testo di quella pagina."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import wiki
    if pagina:
        try:
            return {"testo": await asyncio.to_thread(wiki.leggi, pagina)}
        except (ValueError, FileNotFoundError):
            raise HTTPException(404)
    d = await asyncio.to_thread(wiki.stato)
    d["lavoro"] = wiki.get(core).stato
    d["impostazioni"] = {"attiva": core.cfg.get_path("wiki.attiva", True), "ora": core.cfg.get_path("palestra.ora", "02:30"), "inbox": core.cfg.get_path("wiki.inbox", "")}
    return d


@app.post("/api/wiki")
async def api_wiki_azione(request: Request, token: str = "", admin: str = ""):
    """azione: cattura (testo, titolo) | elabora | controlla | salva_pagina (pagina, testo) | elimina (pagina) | salva_agents (testo)."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import wiki
    d, az = await request.json(), None
    az = str(d.get("azione", ""))
    try:
        if az == "cattura":
            return {"ok": True, "file": await asyncio.to_thread(wiki.cattura, str(d.get("testo", ""))[:20000], str(d.get("titolo", ""))[:100])}
        if az == "elabora":
            return await asyncio.to_thread(wiki.get(core).avvia, False)
        if az == "controlla":
            c = await asyncio.to_thread(wiki.controlla, core)
            return {"ok": True, **c}
        if az == "salva_pagina":
            await asyncio.to_thread(wiki.salva_pagina, str(d.get("pagina", "")), str(d.get("testo", ""))[:60000])
            return {"ok": True}
        if az == "elimina":
            await asyncio.to_thread(wiki.elimina, str(d.get("pagina", "")))
            return {"ok": True}
        if az == "salva_agents":
            await asyncio.to_thread(wiki.salva_agents, str(d.get("testo", "")))
            return {"ok": True}
    except (ValueError, FileNotFoundError) as e:
        return {"ok": False, "errore": str(e)[:100]}
    raise HTTPException(400, "azione sconosciuta")


@app.get("/api/palestra")
async def api_palestra(token: str = "", admin: str = ""):
    """Palestra: stato, ultime prove, regole proposte da approvare e regole attive."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import palestra
    return palestra.get(core).quadro()


@app.post("/api/palestra")
async def api_palestra_azione(request: Request, token: str = "", admin: str = ""):
    """azione: avvia | ferma | approva (id) | rifiuta (id) | rimuovi (id) | cancella_raccolta."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from alisai import palestra
    p, d = palestra.get(core), await request.json()
    az = str(d.get("azione", ""))
    if az == "avvia":
        return await asyncio.to_thread(p.avvia, True)
    if az == "ferma":
        return p.ferma()
    if az in ("approva", "rifiuta", "rimuovi", "togli_appreso"):
        return await asyncio.to_thread(palestra.azione, str(d.get("id", "")), az)
    if az == "cancella_raccolta":
        try:
            palestra.RACCOLTA.unlink(missing_ok=True)
        except OSError as e:
            return {"ok": False, "errore": str(e)[:80]}
        return {"ok": True}
    raise HTTPException(400, "azione sconosciuta")


@app.get("/api/rebrain")
async def api_rebrain(token: str = "", utente: str = ""):
    """Rebrain: stato della sessione, avanzamento, proposte da approvare e riepilogo."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import rebrain
    return rebrain.get(core).quadro(utente)


@app.post("/api/rebrain")
async def api_rebrain_azione(request: Request, token: str = "", utente: str = ""):
    """azione: avvia | ferma | approva (id, testo facoltativo) | rifiuta (id) | annulla (id)."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import rebrain
    r, d = rebrain.get(core), await request.json()
    az = d.get("azione")
    if az == "avvia":
        return await asyncio.to_thread(r.avvia, utente, d.get("autonomia"))
    if az == "ferma":
        r.ferma()
        return {"ok": True}
    if az == "coerenza":   # controllo istantaneo (senza modello): ricordi che contraddicono la realtà o sono richieste di un momento
        nuove = await asyncio.to_thread(r._incoerenti)
        if nuove:
            await asyncio.to_thread(r._salva)
        return {"ok": True, "trovate": len(nuove)}
    if az == "massa":
        return await asyncio.to_thread(r.massa, utente, str(d.get("scelta", "")), int(d.get("rischio") or 0), bool(d.get("vecchie")))
    if az in ("approva", "rifiuta", "annulla", "pausa", "riprendi"):
        return await asyncio.to_thread(r.decidi, utente, str(d.get("id", "")), az, d.get("testo"))
    raise HTTPException(400)


@app.post("/api/mente")
async def api_mente_scrivi(request: Request, token: str = "", utente: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    from alisai import grafo
    from alisai.memory import TIPI
    d = await request.json()
    az, mem = d.get("azione"), core.memory
    prop = (cfg.get("nome_utente", "") or "").strip().lower()

    def mio(fid) -> bool:   # si toccano i ricordi propri, quelli di casa, o tutti se sei il proprietario
        r = mem._q("SELECT chi FROM fatti WHERE id=?", (int(fid),))
        return bool(r) and (r[0]["chi"] in ("", utente) or (utente or "").strip().lower() in ("", prop))
    if az == "aggiungi":
        testo, tipo = str(d.get("testo", "")).strip()[:600], d.get("tipo") if d.get("tipo") in TIPI else None
        if len(testo) < 3:
            raise HTTPException(400, "Scrivi qualcosa da ricordare")
        fid = mem.add_fact(testo, tipo=tipo, fonte="utente", chi=utente if (tipo or "fatto") not in ("fatto", "carattere") else "")
        grafo.invalida()
        return {"ok": True, "id": fid}
    elif az == "modifica" and mio(d.get("id", 0)):
        mem.fatto_aggiorna(int(d["id"]), testo=d.get("testo"), tipo=d.get("tipo"))
        grafo.invalida()
    elif az == "elimina" and mio(d.get("id", 0)):
        mem.fatto_elimina(int(d["id"]))
        grafo.invalida()
    elif az == "impara_auto":
        from alisai import impostazioni
        impostazioni.salva(core, {"mente.impara_auto": bool(d.get("valore"))}, {})
    else:
        raise HTTPException(400)
    return {"ok": True}


@app.get("/api/diagnostica")
async def api_diagnostica(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)

    def raccogli():
        import platform
        import shutil
        import subprocess

        from alisai import ollama_locale as ol
        try:
            import psutil
            vm = psutil.virtual_memory()
            cpu_txt, ram_txt = f"{psutil.cpu_count()} thread · uso {psutil.cpu_percent()}%", f"{round(vm.total / 2**30)} GB · uso {vm.percent}%"
        except ImportError:   # senza psutil (es. nel container): numeri essenziali da /proc
            cpu_txt, ram_txt = f"{os.cpu_count()} thread", "?"
            try:
                mi = {r.split(":")[0]: int(r.split()[1]) for r in Path("/proc/meminfo").read_text().splitlines() if len(r.split()) > 1}
                ram_txt = f"{round(mi['MemTotal'] / 2**20)} GB · uso {round(100 - 100 * mi['MemAvailable'] / mi['MemTotal'])}%"
            except Exception:  # noqa: BLE001
                pass
        out = {"sistema": f"{platform.system()} {platform.release()} · Python {platform.python_version()}",
               "cpu": cpu_txt, "ram": ram_txt, "disco_libero_gb": round(shutil.disk_usage(str(DATA)).free / 2**30)}
        try:
            out["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,temperature.gpu,utilization.gpu", "--format=csv,noheader"],
                                        capture_output=True, text=True, timeout=8,
                                        creationflags=0x08000000 if os.name == "nt" else 0).stdout.strip() or "nessuna scheda NVIDIA"
        except Exception:  # noqa: BLE001
            out["gpu"] = "nvidia-smi non disponibile"
        out["ollama"] = f"{'attivo' if ol.raggiungibile(core.server_ollama.url) else 'NON raggiungibile'} · modelli: {', '.join(ol.modelli(core.server_ollama.url)) or '-'}"
        out["modello_in_uso"] = core.server_ollama.model
        out["servizio_esterno"] = f"{core.brain.cloud_nome} · {'configurato' if core.brain.claude_available else 'non configurato'}"
        out["versione"] = (Path(__file__).resolve().parent.parent / "VERSIONE.txt").read_text(encoding="utf-8").strip() if (Path(__file__).resolve().parent.parent / "VERSIONE.txt").exists() else "?"
        log_f = DATA / "alisai.log"
        out["log"] = "\n".join(log_f.read_text(encoding="utf-8", errors="replace").splitlines()[-120:]) if log_f.exists() else ""
        return out
    return await asyncio.to_thread(raccogli)


@app.get("/api/bench")
async def api_bench(token: str = "", admin: str = ""):
    """Misura la velocità del cervello locale (token al secondo) e consiglia l'accelerazione."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)

    def misura():
        import time

        import requests
        b = core.server_ollama
        t0 = time.time()
        try:
            r = requests.post(f"{b.url}/api/generate", json={"model": b.model, "prompt": "Scrivi una frase lunga sul mare.", "stream": False,
                              "options": {"num_predict": 60, **core.brain.llm_opzioni}, "keep_alive": "2m"}, timeout=180)
            d = r.json()
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "msg": f"Il cervello locale non risponde ({str(ex)[:80]})"}
        tps = round(d.get("eval_count", 0) / max(d.get("eval_duration", 1) / 1e9, .001), 1)
        carico = round(d.get("load_duration", 0) / 1e9, 1)
        giudizio = "ottima" if tps >= 30 else "buona" if tps >= 12 else "lenta: prova un modello più piccolo o attiva la scheda video" if tps >= 5 else "molto lenta: usa il modello «Minimo/Leggero» o un servizio esterno"
        return {"ok": True, "tps": tps, "carico_s": carico, "totale_s": round(time.time() - t0, 1), "giudizio": giudizio, "modello": b.model}
    return await asyncio.to_thread(misura)


@app.get("/api/esporta")
async def api_esporta(token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    from fastapi.responses import Response
    f = DATA / "config_utente.yaml"
    return Response(f.read_text(encoding="utf-8") if f.exists() else "{}\n", media_type="text/yaml",
                    headers={"Content-Disposition": "attachment; filename=alisai-impostazioni.yaml"})


@app.post("/api/importa")
async def api_importa(request: Request, token: str = "", admin: str = ""):
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    import yaml
    try:
        d = yaml.safe_load((await request.body()).decode("utf-8"))
        assert isinstance(d, dict)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "File non valido (serve un file YAML di impostazioni)") from None
    d.pop("home_assistant_token", None)
    (DATA / "config_utente.yaml").write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return {"ok": True, "riavvio": True}


@app.get("/api/backup")
async def api_backup(token: str = "", admin: str = ""):
    """Copia di sicurezza dei dati personali (ricordi, impostazioni, avatar, account). Contiene dati privati: custodiscila."""
    if not _ok_imp(token, admin):
        raise HTTPException(401)
    import io
    import zipfile

    from fastapi.responses import Response

    def zippa():
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for nome in ("memoria.db", "config_utente.yaml", "account.json", "impostazioni.json"):
                if (DATA / nome).exists():
                    z.write(DATA / nome, nome)
            for cart in ("avatar", "voce_clone"):
                for f in (DATA / cart).rglob("*") if (DATA / cart).exists() else []:
                    if f.is_file():
                        z.write(f, f"{cart}/{f.relative_to(DATA / cart)}")
        return buf.getvalue()
    dati = await asyncio.to_thread(zippa)
    return Response(dati, media_type="application/zip", headers={"Content-Disposition": "attachment; filename=alisai-copia-dati.zip"})

# ---------------------------------------------------------------- pagina web com'è davvero, senza script (pannello WEB)
@app.get("/api/pagina")
async def api_pagina(token: str = "", url: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    from fastapi.responses import HTMLResponse
    from alisai.tools.web import pagina_originale
    try:
        corpo = await asyncio.to_thread(pagina_originale, url)
    except Exception as ex:  # noqa: BLE001
        corpo = f"<body style=\"font:16px sans-serif;padding:24px\">Non riesco a mostrare questa pagina: {str(ex)[:200]}</body>"
    return HTMLResponse(corpo, headers={"Content-Security-Policy": "default-src 'none'; img-src * data:; style-src * 'unsafe-inline'; font-src * data:; media-src *",
                                        "Referrer-Policy": "no-referrer"})

# ---------------------------------------------------------------- Sentinelle e ponte n8n
_n8n_recenti: list[float] = []


@app.post("/api/n8n/evento")
async def api_n8n_evento(request: Request):
    """n8n -> AlisAI. Intestazione `X-AlisAI-Token: <token n8n>` (o `Authorization: Bearer`), solo da indirizzi della rete locale,
    mai nell'URL. Corpo JSON: {"testo": "...", "titolo"?, "gravita"?: "info|attenzione|grave", "chiave"?, "ripeti_h"?}
    oppure {"hermes": "cosa cercare"} per affidare una ricerca a Hermes."""
    import time

    from alisai import n8n as ponte
    ip = request.client.host if request.client else ""
    if not ponte.ip_locale(ip):
        raise HTTPException(403, "solo dalla rete locale")
    tok = request.headers.get("x-alisai-token") or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not tok or not hmac.compare_digest(tok.encode(), N8N_TOKEN.encode()):
        log.warning("webhook n8n: token non valido da %s", ip)
        raise HTTPException(401, "token non valido")
    adesso = time.time()
    _n8n_recenti[:] = [t for t in _n8n_recenti if adesso - t < 60]
    if len(_n8n_recenti) >= 30:
        raise HTTPException(429, "troppi eventi: massimo 30 al minuto")
    _n8n_recenti.append(adesso)
    if int(request.headers.get("content-length") or 0) > 16384:
        raise HTTPException(413, "evento troppo grande")
    try:
        d = await request.json()
        return await asyncio.to_thread(ponte.ricevi, core, d)
    except (ValueError, TypeError) as ex:
        raise HTTPException(400, str(ex)) from None


@app.get("/api/flussi")
async def api_flussi(token: str = "", admin: str = ""):
    """Pagina Flussi: sentinelle attive, ultimo esito, avvisi recenti e flussi n8n collegati. Il token del webhook solo al proprietario."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import n8n as ponte
    if not core.sentinelle:
        raise HTTPException(503, "le sentinelle si stanno avviando")
    q = core.sentinelle.quadro()
    elenco = ponte.flussi(cfg)
    q["n8n"] = {"url": str(cfg.get_path("n8n.url", "") or ""), "flussi": [{"nome": n, "locale": await asyncio.to_thread(ponte.url_lan_ok, u)} for n, u in elenco.items()],
                "webhook": "/api/n8n/evento"}
    if _ok_imp(token, admin):
        q["n8n"]["token"] = N8N_TOKEN
    return q


@app.post("/api/flussi/prova")
async def api_flussi_prova(token: str = "", fonte: str = ""):
    """Esegue subito un controllo (meteo, consegne, mail, calendari, traffico) oppure manda un avviso grave di prova (fonte=grave)."""
    if not _ok(token):
        raise HTTPException(401)
    if not core.sentinelle:
        raise HTTPException(503)
    if fonte == "grave":
        import time
        esito = core.sentinelle.emetti("prova", "grave", "Prova delle sentinelle: se leggi questo avviso, il canale degli avvisi gravi funziona.",
                                       f"prova-{int(time.time())}", ripeti_h=0.01)
        return {"esito": "ok", "consegna": esito}
    from alisai.sentinelle import FONTI
    if fonte not in FONTI:
        raise HTTPException(400, "fonte sconosciuta")
    return await asyncio.to_thread(core.sentinelle.esegui, fonte)

# ---------------------------------------------------------------- grafo del cervello (layout Sinapsi)
@app.get("/api/grafo")
async def api_grafo(token: str = "", forza: int = 0, vista: str = "cervello", utente: str = "", nomi: int = 0):
    if not _ok(token):
        raise HTTPException(401)
    from alisai import grafo
    return await asyncio.to_thread(grafo.costruisci, core, bool(forza), vista if vista in grafo.VISTE else "cervello", utente, bool(nomi))


@app.get("/api/grafo/nodo")
async def api_grafo_nodo(token: str = "", id: str = "", vista: str = "cervello", utente: str = "", nomi: int = 0):
    if not _ok(token):
        raise HTTPException(401)
    from alisai import grafo
    return await asyncio.to_thread(grafo.dettaglio, core, id, vista if vista in grafo.VISTE else "cervello", utente, bool(nomi))

# ---------------------------------------------------------------- centro multimediale (player, radio, file manager, Immich/Jellyfin)
from alisai import media as _media  # noqa: E402
from alisai.tools import REGISTRY as _REG  # noqa: E402
_media.registra(app, _ok, lambda: _REG.context.get("nas"), lambda: core.cfg, _ok_imp, lambda: core.brain.occhi())

# ---------------------------------------------------------------- lavori affidati a Hermes (ricerche lunghe e ricorrenti): solo il proprietario
from alisai import hermes as _hermes  # noqa: E402
_hermes.registra(app, _ok_imp, lambda: core, app.state.nas_fn)


# ---------------------------------------------------------------- pulizia della cache (solo copie rigenerabili: mai ricordi, note, documenti o impostazioni)
def _cache_voci() -> list[tuple[str, Path, tuple]]:
    return [("Modelli Live2D e librerie scaricate (si riscaricano)", DATA / "cdn", ()),
            ("Istantanee dei teardown di siti", DATA / "teardown", (".png", ".jpg", ".jpeg", ".webp")),
            ("Miniature del file manager (si rigenerano)", DATA / "media_mini", (".jpg",))]


def _dim(cart: Path, estensioni: tuple) -> int:
    if not cart.exists():
        return 0
    return sum(f.stat().st_size for f in cart.rglob("*") if f.is_file() and (not estensioni or f.suffix.lower() in estensioni))


@app.get("/api/cache")
async def api_cache(token: str = ""):
    if not _ok(token):
        raise HTTPException(401)
    voci = [{"nome": n, "byte": await asyncio.to_thread(_dim, c, e)} for n, c, e in _cache_voci()]
    return {"voci": voci, "totale": sum(v["byte"] for v in voci)}


@app.post("/api/cache")
async def api_cache_pulisci(token: str = ""):
    if not _ok(token):
        raise HTTPException(401)

    def pulisci() -> int:
        liberati = 0
        for _, cart, est in _cache_voci():
            if not cart.exists():
                continue
            for f in cart.rglob("*"):
                if f.is_file() and (not est or f.suffix.lower() in est):
                    try:
                        liberati += f.stat().st_size
                        f.unlink()
                    except OSError:
                        pass
        try:
            from alisai import grafo
            grafo._cache.clear() if hasattr(grafo, "_cache") and hasattr(grafo._cache, "clear") else None
        except Exception:  # noqa: BLE001
            pass
        return liberati
    return {"liberati": await asyncio.to_thread(pulisci)}


@app.get("/api/nas/file")
async def api_nas_file(token: str = "", p: str = "", scarica: int = 0):
    """Un file del NAS mandato nella chat (anteprima per foto e PDF, altrimenti scaricamento). Solo file dentro le cartelle consentite."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai.tools import REGISTRY
    nas = REGISTRY.context.get("nas")
    f = nas.ammesso(p) if nas else None
    if f is None:
        raise HTTPException(404, "file non disponibile")
    inline = f.suffix.lower() in {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".txt", ".mp4", ".mov", ".webm", ".mkv", ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".opus", ".aac"} and not scarica
    return FileResponse(f, filename=f.name, content_disposition_type="inline" if inline else "attachment")


@app.get("/api/grafo/file")
async def api_grafo_file(token: str = "", id: str = "", vista: str = "cervello", utente: str = "", scarica: int = 0):
    """Apre o scarica il file di un nodo del cervello (documento dell'archivio o foto/video/audio/documento del NAS)."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import grafo
    from alisai.tools import REGISTRY
    titolo, _, perc = await asyncio.to_thread(grafo.contenuto, core, id, 10, vista if vista in grafo.VISTE else "cervello", utente)
    if not perc:
        raise HTTPException(404, "file non disponibile")
    f = Path(perc) if Path(perc).is_file() else None
    if f is None:
        nas = REGISTRY.context.get("nas")
        f = nas.ammesso(perc) if nas else None
    if f is None or not f.is_file():
        raise HTTPException(404, "file non disponibile")
    inline = f.suffix.lower() in {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".txt", ".csv", ".md", ".mp4", ".mov", ".webm", ".mkv", ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".opus", ".aac"} and not scarica
    return FileResponse(f, filename=f.name, content_disposition_type="inline" if inline else "attachment")


@app.post("/api/grafo/azione")
async def api_grafo_azione(request: Request, token: str = "", utente: str = ""):
    """Azioni dirette dall'ispettore del Cervello: modifica/elimina nota o routine."""
    if not _ok(token):
        raise HTTPException(401)
    from alisai import grafo
    d = await request.json()
    az, mem = d.get("azione"), core.memory
    if az == "nota_modifica":
        nid = int(d.get("id", 0))
        tit, txt = str(d.get("titolo", "")).strip()[:120], str(d.get("testo", "")).strip()[:8000]
        if not nid or not txt:
            raise HTTPException(400, "Testo mancante")
        mem._q("UPDATE note SET titolo=?, testo=? WHERE id=?", (tit or txt[:50], txt, nid), True)
        grafo.invalida()
        return {"ok": True}
    if az == "nota_elimina":
        nid = int(d.get("id", 0))
        mem._q("DELETE FROM note WHERE id=?", (nid,), True)
        grafo.invalida()
        return {"ok": True}
    if az == "routine_elimina":
        frase = str(d.get("frase", "")).strip()
        if frase:
            mem.delete_routine(frase)
            grafo.invalida()
        return {"ok": True}
    raise HTTPException(400, "Azione non valida")

# ---------------------------------------------------------------- copia locale dei file da internet degli avatar Live2D
_CDN_OK = ("cdn.jsdelivr.net", "cubism.live2d.com")
# solo i percorsi che servono davvero agli avatar Live2D, e solo tipi di file inoffensivi: senza questo /cdn/ servirebbe QUALSIASI file di jsDelivr
# (anche una pagina HTML scritta da un estraneo) dall'indirizzo di AlisAI, cioe' con accesso alla chiave salvata nel browser
_CDN_PERCORSI = ("gh/Live2D/CubismWebSamples/", "gh/guansss/pixi-live2d-display/", "npm/pixi.js@6.5.10/", "npm/pixi-live2d-display@0.4.0/", "sdk-web/cubismcore/")
_CDN_TIPI = (".js", ".json", ".moc3", ".png", ".jpg", ".jpeg", ".webp", ".mtn", ".wav", ".mp3", ".bin", ".exp3.json", ".motion3.json", ".physics3.json", ".pose3.json")


@app.get("/cdn/{host}/{path:path}")
async def cdn_cache(host: str, path: str):
    """Scarica una sola volta (e poi serve da disco) script e modelli degli avatar Live2D: più veloci, funzionano anche offline."""
    import hashlib
    import mimetypes

    import requests
    from fastapi.responses import Response
    if (host not in _CDN_OK or ".." in path or "\\" in path or not path.startswith(_CDN_PERCORSI)
            or not path.lower().endswith(_CDN_TIPI)):
        raise HTTPException(404)
    cart = DATA / "cdn"
    cart.mkdir(exist_ok=True)
    f = cart / (hashlib.sha1(f"{host}/{path}".encode()).hexdigest() + Path(path).suffix[:8])
    if not f.exists():
        def scarica():
            r = requests.get(f"https://{host}/{path}", timeout=25, headers={"User-Agent": "AlisAI"})
            r.raise_for_status()
            if len(r.content) > 40 * 1024 * 1024:
                raise ValueError("file troppo grande")
            return r.content
        try:
            f.write_bytes(await asyncio.to_thread(scarica))
        except Exception:  # noqa: BLE001
            raise HTTPException(502, "non raggiungibile") from None
    tipo = mimetypes.guess_type(path)[0] or ("application/json" if path.endswith(".json") else "application/octet-stream")
    return Response(f.read_bytes(), media_type=tipo, headers={"Cache-Control": "public, max-age=604800", "Content-Security-Policy": "sandbox"})

def main():
    try:
        from alisai import integrita
        r = integrita.verifica()
        if r and not r["ok"]:
            log.warning("Integrità: file del programma modificati o mancanti: %s", ", ".join((r["modificati"] + r["mancanti"])[:8]))
    except Exception:  # noqa: BLE001
        log.debug("controllo di integrità non eseguito", exc_info=True)
    port = int(cfg.get_path("server.porta", 8765))
    log.info("Interfaccia web: http://<server>:%d/  (token in dati/token.txt o variabile ALISAI_TOKEN)", port)
    host = str(cfg.get_path("server.host", "0.0.0.0"))
    if STANDALONE:
        from alisai import accesso
        host = accesso.host_ascolto(host)   # con «La mia VPN» ascolta sulla rete di casa; altrimenti solo su questo PC
    uvicorn.run(app, host=host, port=port, log_level="warning", ws_max_size=32 * 1024 * 1024,
                ws_ping_interval=20, ws_ping_timeout=60)


if __name__ == "__main__":
    main()
