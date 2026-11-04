"""Teardown di un sito: lo apre in un browser vero (Chrome/Edge senza finestra), osserva cosa carica e come è fatto, scatta
un'istantanea e scrive un report (stack tecnologico, risorse, domini, API, font, meta). Come un "reverse engineering" leggero.

Usa il DevTools Protocol del browser già installato: nessun programma da scaricare. Solo per analizzare siti pubblici."""
from __future__ import annotations

import json
import logging
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import requests

from alisai import browser_locale
from alisai.config import DATA

log = logging.getLogger("teardown")
PASSI = ["Apro il sito in un browser pulito", "Aspetto che si carichi", "Osservo mentre scorro la pagina", "Leggo il codice",
         "Scatto un'istantanea", "Elenco tutto ciò che ha caricato", "Riconosco lo stack tecnologico", "Scrivo il report"]

# firma -> nome (cercata negli indirizzi delle risorse e nel codice JavaScript scaricato)
FIRME = [
    ("Three.js", r"three(\.module|\.min)?\.js|THREE\.REVISION|from ['\"]three['\"]|WebGLRenderer"), ("GSAP", r"gsap|TweenMax|TweenLite"),
    ("ScrollTrigger", r"ScrollTrigger"), ("Lenis (scroll fluido)", r"lenis"), ("Locomotive Scroll", r"locomotive"), ("Framer Motion", r"framer-motion"),
    ("React", r"react(-dom)?(\.production|\.development)?(\.min)?\.js|__REACT_DEVTOOLS_GLOBAL_HOOK__|data-reactroot|_reactRootContainer"),
    ("Next.js", r"/_next/|__NEXT_DATA__"), ("Vue", r"vue(\.runtime)?(\.global)?(\.prod)?\.js|__VUE__|data-v-[0-9a-f]{6}"), ("Nuxt", r"/_nuxt/|__NUXT__"),
    ("Angular", r"ng-version|angular(\.min)?\.js|zone\.js"), ("Svelte / SvelteKit", r"svelte|/_app/immutable"), ("Astro", r"astro-island|/_astro/"),
    ("jQuery", r"jquery"), ("Alpine.js", r"alpinejs|x-data="), ("htmx", r"htmx"), ("Swiper", r"swiper"), ("Tailwind CSS", r"tailwind"),
    ("Bootstrap", r"bootstrap"), ("WordPress", r"wp-content|wp-includes"), ("Shopify", r"cdn\.shopify\.com|Shopify\."), ("Webflow", r"webflow"),
    ("Wix", r"wixstatic|wix\.com"), ("Squarespace", r"squarespace"), ("Framer", r"framer\.com|framerusercontent"),
    ("postprocessing", r"postprocessing|EffectComposer|RenderPass"), ("Bloom", r"UnrealBloomPass|BloomEffect|BloomPass"),
    ("Depth of field", r"BokehPass|DepthOfFieldEffect|DOFPass"), ("FXAA anti-aliasing", r"FXAAShader|FXAAEffect|SMAAEffect"),
    ("modelli glTF", r"GLTFLoader|\.gltf|\.glb"), ("compressione Draco", r"DRACOLoader|draco|\.drc"), ("shader GLSL personalizzati", r"ShaderMaterial|gl_FragColor|precision (high|medium)p float"),
    ("WebGL", r"getContext\(['\"](experimental-)?webgl"), ("WebGPU", r"navigator\.gpu"), ("Lottie", r"lottie"), ("Rive", r"rive\.app|rive-canvas"),
    ("Spline", r"spline\.design|splinetool"), ("Google Analytics / Tag Manager", r"googletagmanager|google-analytics|gtag\("), ("Meta Pixel", r"fbevents|connect\.facebook\.net"),
    ("Cloudflare", r"cloudflare|cf-ray|__cf_"), ("Vercel", r"vercel|x-vercel"), ("Stripe", r"js\.stripe\.com"), ("Hotjar", r"hotjar"), ("Sentry", r"sentry"),
]
IN_CODICE = {"Three.js", "GSAP", "ScrollTrigger", "Lenis (scroll fluido)", "postprocessing", "Bloom", "Depth of field", "FXAA anti-aliasing", "modelli glTF",
             "compressione Draco", "shader GLSL personalizzati", "WebGL", "WebGPU", "Lottie", "Framer Motion"}
VERSIONI = {"Three.js": r"REVISION\s*=\s*['\"]?(\d+)", "GSAP": r"gsap[^'\"]{0,40}?version['\"]?\s*[:=]\s*['\"]([\d.]+)", "jQuery": r"jQuery\s+v?([\d.]+)"}


def _porta_libera() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class _CDP:
    def __init__(self, ws_url: str):
        import websocket
        self.ws = websocket.create_connection(ws_url, timeout=30, max_size=64 * 1024 * 1024)
        self.n, self.eventi = 0, []

    def cmd(self, metodo: str, **par):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": metodo, "params": par}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == mid:
                return m.get("result", {})
            if "method" in m:
                self.eventi.append(m)

    def aspetta(self, secondi: float):
        import websocket
        fine = time.time() + secondi
        while time.time() < fine:
            self.ws.settimeout(max(.05, fine - time.time()))
            try:
                m = json.loads(self.ws.recv())
                if "method" in m:
                    self.eventi.append(m)
            except websocket.WebSocketTimeoutException:
                break
        self.ws.settimeout(30)


def disponibile() -> str:
    return browser_locale.trova("msedge") or browser_locale.trova("chrome") or browser_locale.trova("brave")


def analizza(url: str, avanza=lambda i, testo="": None, con_immagine: bool = False) -> dict:
    """Esegue il teardown. avanza(i, testo) viene chiamata a ogni passo (i = indice in PASSI)."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    exe = disponibile()
    if not exe:
        raise RuntimeError("Per il teardown serve un browser (Chrome o Edge) su questo computer.")
    t0 = time.time()
    porta, tmp = _porta_libera(), tempfile.mkdtemp(prefix="alisai_td_")
    avanza(0)
    proc = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={porta}", f"--user-data-dir={tmp}", "--window-size=1366,850", "--hide-scrollbars",
                             "--no-first-run", "--no-default-browser-check", "--mute-audio", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws = None
        for _ in range(60):
            try:
                ws = next(t["webSocketDebuggerUrl"] for t in requests.get(f"http://127.0.0.1:{porta}/json", timeout=1).json() if t.get("type") == "page")
                break
            except Exception:  # noqa: BLE001
                time.sleep(.25)
        if not ws:
            raise RuntimeError("Il browser non si è avviato")
        c = _CDP(ws)
        for d in ("Network", "Page", "Runtime"):
            c.cmd(d + ".enable")
        c.cmd("Network.setCacheDisabled", cacheDisabled=True)
        c.cmd("Page.navigate", url=url)
        avanza(1)
        fine = time.time() + 28
        caricata = False
        while time.time() < fine and not caricata:
            c.aspetta(.5)
            caricata = any(e["method"] == "Page.loadEventFired" for e in c.eventi)
        c.aspetta(1.5)
        avanza(2)
        alt = c.cmd("Runtime.evaluate", expression="Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)", returnByValue=True).get("result", {}).get("value", 850)
        for i in range(1, 5):
            c.cmd("Runtime.evaluate", expression=f"window.scrollTo(0, {int(alt * i / 4)})")
            c.aspetta(.7)
        c.cmd("Runtime.evaluate", expression="window.scrollTo(0, 0)")
        c.aspetta(.8)
        avanza(3)
        js = r"""(() => { const g = {}; for (const k of ['THREE','gsap','ScrollTrigger','Lenis','jQuery','React','Vue','angular','ng','Alpine','htmx','Swiper','Shopify','__NEXT_DATA__','__NUXT__','Webflow'])
          { try { if (window[k] !== undefined) g[k] = (window[k].REVISION || window[k].version || (window[k].fn && window[k].fn.jquery) || true) } catch (e) {} }
          const meta = {}; for (const m of document.querySelectorAll('meta[name],meta[property]')) { const k = m.getAttribute('name') || m.getAttribute('property'); if (/^(description|og:title|og:description|generator|theme-color|viewport|twitter:card|robots)$/.test(k)) meta[k] = (m.content || '').slice(0, 200) }
          const fonts = [...new Set([...document.fonts].map(f => f.family.replace(/["']/g, '')))].slice(0, 12);
          return JSON.stringify({ g, meta, fonts, titolo: document.title, lingua: document.documentElement.lang, canvas: document.querySelectorAll('canvas').length, video: document.querySelectorAll('video').length,
            img: document.images.length, svg: document.querySelectorAll('svg').length, scriptInline: [...document.scripts].filter(s => !s.src).length, form: document.forms.length,
            link: document.links.length, h1: [...document.querySelectorAll('h1')].map(h => h.innerText.trim()).slice(0, 3), alt: document.documentElement.scrollHeight,
            gen: (document.querySelector('meta[name=generator]') || {}).content || '', html: document.documentElement.outerHTML.length }) })()"""
        pag = json.loads(c.cmd("Runtime.evaluate", expression=js, returnByValue=True).get("result", {}).get("value", "{}") or "{}")
        avanza(4)
        shot = c.cmd("Page.captureScreenshot", format="jpeg", quality=72)
        cart = DATA / "teardown"
        cart.mkdir(exist_ok=True)
        tid = uuid.uuid4().hex[:10]
        if shot.get("data"):
            import base64
            (cart / f"{tid}.jpg").write_bytes(base64.b64decode(shot["data"]))
        avanza(5)
        c.aspetta(.6)
        ric, dim, stato = {}, {}, {}
        for e in c.eventi:
            p = e.get("params", {})
            if e["method"] == "Network.requestWillBeSent":
                ric[p["requestId"]] = {"url": p["request"]["url"], "tipo": p.get("type", "Other")}
            elif e["method"] == "Network.responseReceived" and p["requestId"] in ric:
                ric[p["requestId"]]["mime"] = p["response"].get("mimeType", "")
                ric[p["requestId"]]["server"] = p["response"].get("headers", {}).get("server", "")
            elif e["method"] == "Network.loadingFinished":
                dim[p["requestId"]] = p.get("encodedDataLength", 0)
        risorse = [{**v, "kb": dim.get(k, 0) / 1024} for k, v in ric.items() if v["url"].startswith("http")]
        per_tipo: dict[str, dict] = {}
        for r in risorse:
            d = per_tipo.setdefault(r["tipo"], {"n": 0, "kb": 0.0})
            d["n"] += 1
            d["kb"] += r["kb"]
        domini: dict[str, int] = {}
        for r in risorse:
            h = urlparse(r["url"]).netloc
            domini[h] = domini.get(h, 0) + 1
        avanza(6)
        # codice: i primi script (mime javascript) scaricati dal browser
        blocchi, scr = [], [(k, v) for k, v in ric.items() if "javascript" in v.get("mime", "") or v["url"].split("?")[0].endswith((".js", ".mjs"))]
        for k, v in sorted(scr, key=lambda kv: -dim.get(kv[0], 0))[:8]:
            try:
                b = c.cmd("Network.getResponseBody", requestId=k)
                blocchi.append((v["url"], (b.get("body") or "")[:900000]))
            except Exception:  # noqa: BLE001
                pass
        html_src = c.cmd("Runtime.evaluate", expression="document.documentElement.outerHTML.slice(0, 400000)", returnByValue=True).get("result", {}).get("value", "")
        base = " ".join(r["url"] for r in risorse) + " " + json.dumps(pag.get("g", {})) + " " + html_src
        codice = " ".join(b[1] for b in blocchi)
        corpo = base + " " + codice
        stack = []
        for nome, rx in FIRME:
            # le parole generiche si cercano solo negli indirizzi, negli oggetti globali e nell'HTML; il codice scaricato serve per le firme forti
            if re.search(rx, (corpo if nome in IN_CODICE else base), re.I):
                v = None
                if nome in VERSIONI:
                    m = re.search(VERSIONI[nome], corpo)
                    v = m.group(1) if m else (pag.get("g", {}).get({"Three.js": "THREE", "GSAP": "gsap", "jQuery": "jQuery"}[nome]) if isinstance(pag.get("g", {}).get({"Three.js": "THREE", "GSAP": "gsap", "jQuery": "jQuery"}[nome]), (str, int)) else None)
                stack.append(nome + (f" r{v}" if nome == "Three.js" and v else f" {v}" if v and v is not True else ""))
        api = sorted({m for _, s in blocchi for m in re.findall(r"""["'](/(?:api|graphql|wp-json|rest|v\d)[^"' ?#]{0,60})""", s)})[:15]
        script = [r for r in risorse if r["tipo"] == "Script"]
        res = {"id": tid, "url": url, "titolo": pag.get("titolo") or urlparse(url).netloc, "durata_s": round(time.time() - t0, 1), "passi": len(PASSI),
               "stack": stack, "richieste": len(risorse), "kb_totali": round(sum(r["kb"] for r in risorse)), "script_n": len(script),
               "script_kb": round(sum(r["kb"] for r in script)), "per_tipo": {k: {"n": v["n"], "kb": round(v["kb"])} for k, v in per_tipo.items()},
               "domini": sorted(domini.items(), key=lambda kv: -kv[1])[:12], "api": api, "pagina": pag, "schermata": f"teardown/{tid}.jpg" if shot.get("data") else ""}
        res["report"] = _report(res)
        if con_immagine and shot.get("data"):
            res["immagine_b64"] = shot["data"]   # per chi la deve salvare altrove (teardown eseguito sul PC)
        (cart / f"{tid}.md").write_text(res["report"], encoding="utf-8")
        avanza(7)
        return res
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def _report(r: dict) -> str:
    p = r["pagina"]
    righe = [f"# Teardown: {r['titolo']}", f"{r['url']}", "", f"Analizzato in {r['durata_s']} s.", "", "## Stack tecnologico", ", ".join(r["stack"]) or "nessuna tecnologia riconoscibile", "",
             "## Pagina", f"- Lingua: {p.get('lingua') or '?'} · altezza {p.get('alt', '?')} px · HTML {round(p.get('html', 0) / 1024)} KB",
             f"- Elementi: {p.get('img', 0)} immagini, {p.get('svg', 0)} SVG, {p.get('video', 0)} video, {p.get('canvas', 0)} canvas, {p.get('form', 0)} form, {p.get('link', 0)} link",
             f"- Script: {r['script_n']} file ({r['script_kb']} KB) + {p.get('scriptInline', 0)} in linea"]
    if p.get("h1"):
        righe.append("- Titoli principali: " + " | ".join(p["h1"]))
    if p.get("fonts"):
        righe.append("- Font: " + ", ".join(p["fonts"]))
    if p.get("meta"):
        righe += ["", "## Meta"] + [f"- {k}: {v}" for k, v in p["meta"].items()]
    righe += ["", f"## Risorse caricate ({r['richieste']} richieste, {r['kb_totali']} KB)"]
    righe += [f"- {k}: {v['n']} ({v['kb']} KB)" for k, v in sorted(r["per_tipo"].items(), key=lambda kv: -kv[1]["kb"])]
    righe += ["", "## Domini contattati"] + [f"- {d}: {n}" for d, n in r["domini"]]
    if r["api"]:
        righe += ["", "## Indirizzi di API trovati nel codice"] + [f"- {a}" for a in r["api"]]
    return "\n".join(righe)
