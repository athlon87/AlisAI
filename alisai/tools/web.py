"""Informazioni dal web: meteo, notizie, ricerche, Wikipedia, pagine."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests

from alisai import privacy
from alisai.tools import REGISTRY, tool

UA = {"User-Agent": "AlisAILocale/1.0 (assistente personale)"}

def _url_pubblico(url: str) -> None:
    """Difesa SSRF: si leggono solo pagine di internet. Indirizzi di casa, localhost, link-local (metadati cloud) e porte interne sono vietati,
    cosi' un testo letto sul web (o una richiesta manipolata) non fa leggere ad AlisAI il router, Ollama, Home Assistant o i file del PC."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    u = urlparse(str(url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("indirizzo non valido: servono http:// o https://")
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ValueError("indirizzo non raggiungibile") from None
    for i in infos:
        if not ipaddress.ip_address(i[4][0].split("%")[0]).is_global:
            raise ValueError("indirizzo non consentito: e' un indirizzo interno, non una pagina di internet")


def _get_sicuro(url: str, **kw):
    """requests.get con controllo SSRF a ogni passaggio (anche nei reindirizzamenti, massimo 5)."""
    for _ in range(6):
        _url_pubblico(url)
        r = requests.get(url, allow_redirects=False, **kw)
        if r.is_redirect and r.headers.get("location"):
            from urllib.parse import urljoin
            url = urljoin(url, r.headers["location"])
            continue
        return r
    raise ValueError("troppi reindirizzamenti")
NIENTE_USCITO = "Non l'ho cercato sul web: conteneva dati personali e non è uscito niente dal computer. Se vuoi riformula la richiesta senza quei dati."

METEO = {0: "sereno", 1: "prevalentemente sereno", 2: "parzialmente nuvoloso", 3: "coperto", 45: "nebbia",
         48: "nebbia con brina", 51: "pioviggine leggera", 53: "pioviggine", 55: "pioviggine intensa",
         61: "pioggia leggera", 63: "pioggia", 65: "pioggia forte", 66: "pioggia gelata", 67: "pioggia gelata forte",
         71: "neve leggera", 73: "neve", 75: "neve forte", 77: "nevischio", 80: "rovesci leggeri", 81: "rovesci",
         82: "rovesci violenti", 85: "rovesci di neve", 86: "forti rovesci di neve", 95: "temporale",
         96: "temporale con grandine", 99: "temporale forte con grandine"}


@tool("Meteo attuale e previsioni dei prossimi giorni per una città.",
      citta="Lascia VUOTO per il meteo di casa (la città è già impostata). Scrivi una città solo se l'utente ne nomina una diversa: mai tirare a indovinare.", giorni="Numero di giorni di previsione (1-7)")
def meteo(citta: str = "", giorni: int = 3) -> str:
    citta = citta or REGISTRY.context["cfg"].get("citta", "Roma")
    privacy.registra("meteo (Open-Meteo)", citta, {}, "esce solo il nome della città")
    geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                       params={"name": citta, "count": 1, "language": "it"}, timeout=10).json()
    if not geo.get("results"):
        return f"Città «{citta}» non trovata."
    g = geo["results"][0]
    d = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": g["latitude"], "longitude": g["longitude"], "timezone": "auto",
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": max(3, min(7, giorni))}, timeout=10).json()
    c = d["current"]
    out = [f"{g['name']} adesso: {METEO.get(c['weather_code'], '?')}, {c['temperature_2m']}°C "
           f"(percepiti {c['apparent_temperature']}°C), umidità {c['relative_humidity_2m']}%, "
           f"vento {c['wind_speed_10m']} km/h."]
    dd = d["daily"]
    labels = ["Oggi", "Domani", "Dopodomani"]
    for i, day in enumerate(dd["time"]):
        label = labels[i] if i < len(labels) else day
        out.append(f"{label} ({day}): {METEO.get(dd['weather_code'][i], '?')}, {dd['temperature_2m_min'][i]}–"
                   f"{dd['temperature_2m_max'][i]}°C, pioggia {dd['precipitation_probability_max'][i]}%")
    return "\n".join(out)


@tool("Ultime notizie (in italiano). Con un argomento cerca notizie su quel tema.",
      argomento="Tema delle notizie (vuoto = principali)", quante="Numero di titoli")
def notizie(argomento: str = "", quante: int = 6) -> str:
    if argomento:
        ok, argomento = privacy.chiedi_uscita(argomento, "notizie (Google News)")
        if not ok:
            return NIENTE_USCITO
    base = f"https://news.google.com/rss/search?q={quote(argomento)}&" if argomento else "https://news.google.com/rss?"
    url = base + "hl=it&gl=IT&ceid=IT:it"
    root = ET.fromstring(requests.get(url, headers=UA, timeout=10).content)
    items = root.findall(".//item")[:quante]
    return "\n".join(f"- {i.findtext('title')} ({i.findtext('pubDate', '')[:16]})" for i in items) or "Nessuna notizia."


@tool("Cerca informazioni sul web e restituisce i primi risultati (titolo, link, estratto).",
      query="Cosa cercare", risultati="Numero di risultati")
def cerca_web(query: str, risultati: int = 5) -> str:
    ok, query = privacy.chiedi_uscita(query, "ricerca web")   # nomi, telefoni, email, IBAN… prima si chiede, poi escono comunque oscurati
    if not ok:
        return NIENTE_USCITO
    res = cerca(query, max(risultati, 8))
    cb = REGISTRY.context.get("on_risultati")  # sul server: i risultati compaiono anche nel pannello WEB dell'app
    if cb:
        cb(query, res)
    return "\n\n".join(f"{r['titolo']}\n{r['url']}\n{r['estratto']}" for r in res[:risultati]) or "Nessun risultato."


@tool("Ricerca online APPROFONDITA e gratuita: cerca, apre le prime pagine e ne restituisce il contenuto utile. "
      "Usala per domande che richiedono informazioni aggiornate o dettagliate (prezzi, recensioni, guide, notizie "
      "recenti, confronti) invece di rispondere a memoria.",
      domanda="Cosa cercare", pagine="Quante pagine leggere (1-4)")
def ricerca_approfondita(domanda: str, pagine: int = 3) -> str:
    from concurrent.futures import ThreadPoolExecutor
    ok, domanda = privacy.chiedi_uscita(domanda, "ricerca approfondita")
    if not ok:
        return NIENTE_USCITO
    res = cerca(domanda, 8)
    cb = REGISTRY.context.get("on_risultati")
    if cb:
        cb(domanda, res)
    parole = {w for w in re.findall(r"\w{4,}", domanda.lower())}

    def estratto(r):
        try:
            par = [p["t"] for p in lettore(r["url"])["paragrafi"] if not p["h"]]
        except Exception:  # noqa: BLE001
            return None
        # i paragrafi che parlano della domanda, nell'ordine della pagina
        scelti = [p for p in par if sum(w in p.lower() for w in parole) >= max(1, len(parole) // 3)] or par[:6]
        return f"### {r['titolo']}\n{r['url']}\n" + "\n".join(scelti)[:2200]

    with ThreadPoolExecutor(4) as ex:
        testi = [t for t in ex.map(estratto, res[:max(1, min(4, pagine)) + 1]) if t][:max(1, min(4, pagine))]
    return "\n\n".join(testi) or "Nessuna pagina leggibile trovata."


def cerca(query: str, n: int = 10) -> list[dict]:
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS  # versione vecchia del pacchetto
    return [{"titolo": r["title"], "url": r["href"], "estratto": r["body"]}
            for r in DDGS().text(query, region="it-it", max_results=n)]


def lettore(url: str) -> dict:
    """Versione "da leggere" di una pagina per il pannello WEB: HTML pulito (titoli, paragrafi, elenchi, citazioni, link),
    senza menu, pubblicità e script. `paragrafi` resta per compatibilità con chi usa solo il testo."""
    r = _get_sicuro(url, headers=UA, timeout=15)
    r.encoding = r.apparent_encoding or r.encoding
    try:
        return _lettore_html(url, r.text)
    except Exception:  # noqa: BLE001
        pass
    t = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav|aside|form).*?</\1>", " ", r.text)
    titolo = html.unescape(re.sub(r"\s+", " ", (re.search(r"(?is)<title>(.*?)</title>", t) or [None, url])[1])).strip()
    blocchi = re.findall(r"(?is)<(h[1-3]|p|li)[^>]*>(.*?)</\1>", t)
    par = []
    for tag, b in blocchi:
        s = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", b))).strip()
        if len(s) > 30 or (tag.startswith("h") and s):
            par.append({"h": tag.startswith("h"), "t": s})
    if not par:
        testo = _strip_html(r.text)
        par = [{"h": False, "t": x} for x in _spezza(testo)]
    return {"url": url, "titolo": titolo[:200], "paragrafi": par[:300],
            "html": "".join(f"<h3>{html.escape(p['t'])}</h3>" if p["h"] else f"<p>{html.escape(p['t'])}</p>" for p in par[:300])}


def _spezza(testo: str, n: int = 450) -> list[str]:
    """Testo lungo senza struttura -> paragrafi di dimensione leggibile, spezzati a fine frase."""
    frasi, out, cur = re.split(r"(?<=[.!?])\s+", testo), [], ""
    for f in frasi:
        if len(cur) + len(f) > n and cur:
            out.append(cur.strip())
            cur = ""
        cur += f + " "
    if cur.strip():
        out.append(cur.strip())
    return out[:200]


def _inline(el, base: str) -> str:
    """Testo di un elemento con solo grassetto, corsivo, codice e link http(s): tutto il resto viene tolto."""
    from urllib.parse import urljoin
    out = html.escape(el.text or "")
    for ch in el:
        tag = str(ch.tag).lower() if isinstance(ch.tag, str) else ""
        inner = _inline(ch, base)
        if tag in ("b", "strong"):
            out += f"<strong>{inner}</strong>"
        elif tag in ("i", "em"):
            out += f"<em>{inner}</em>"
        elif tag == "code":
            out += f"<code>{inner}</code>"
        elif tag == "br":
            out += "<br>"
        elif tag == "a" and (ch.get("href") or "").strip():
            h = urljoin(base, ch.get("href").strip())
            out += (f'<a href="{html.escape(h, quote=True)}" target="_blank" rel="noopener noreferrer">{inner}</a>'
                    if h.startswith(("http://", "https://")) else inner)
        elif tag in ("script", "style"):
            pass
        else:
            out += inner
        out += html.escape(ch.tail or "")
    return out


def _lettore_html(url: str, testo: str) -> dict:
    import lxml.html
    doc = lxml.html.fromstring(testo)
    for bad in doc.xpath("//script|//style|//noscript|//svg|//iframe|//form|//nav|//footer|//aside|//button|//select|"
                         "//*[@aria-hidden='true']|//*[contains(@class,'cookie')]|//*[contains(@class,'advert')]"):
        bad.drop_tree()
    titolo = re.sub(r"\s+", " ", (doc.findtext(".//title") or url)).strip()
    cand = doc.xpath("//article") or doc.xpath("//main") or doc.xpath("//*[@role='main']") or [doc.body if doc.body is not None else doc]
    nodo = max(cand, key=lambda n: len(n.text_content()))
    blocchi, lista, fatti = [], None, set()
    for el in nodo.xpath(".//*[self::h1 or self::h2 or self::h3 or self::h4 or self::p or self::li or self::blockquote or self::pre]"):
        if any(id(a) in fatti for a in el.iterancestors()):
            continue
        tag = el.tag.lower()
        txt = re.sub(r"\s+", " ", el.text_content()).strip()
        if tag.startswith("h"):
            lista = None
            if txt:
                lv = {"h1": "h3", "h2": "h3", "h3": "h4", "h4": "h4"}[tag]
                blocchi.append(f"<{lv}>{html.escape(txt)}</{lv}>")
        elif tag == "li":
            if len(txt) < 3:
                continue
            fatti.add(id(el))
            par = el.getparent()
            kind = "ol" if par is not None and par.tag == "ol" else "ul"
            if lista != par:
                if lista is not None:
                    blocchi.append(f"</{lista_kind}>")
                blocchi.append(f"<{kind}>")
                lista, lista_kind = par, kind
            blocchi.append(f"<li>{_inline(el, url)}</li>")
        elif tag == "pre":
            fatti.add(id(el))
            blocchi.append(f"<pre>{html.escape(el.text_content())[:4000]}</pre>")
        elif tag == "blockquote":
            fatti.add(id(el))
            if len(txt) > 20:
                blocchi.append(f"<blockquote>{_inline(el, url)}</blockquote>")
        elif len(txt) > 25:
            if lista is not None:
                blocchi.append(f"</{lista_kind}>")
                lista = None
            blocchi.append(f"<p>{_inline(el, url)}</p>")
        if len(blocchi) > 500:
            break
    if lista is not None:
        blocchi.append(f"</{lista_kind}>")
    corpo = "".join(blocchi)

    def utile(m):   # elenchi lunghi di voci brevissime (lingue, menu, tag): rumore, non contenuto
        voci = re.findall(r"(?s)<li>(.*?)</li>", m.group(0))
        return m.group(0) if len(voci) < 12 or sum(len(re.sub(r"<[^>]+>", "", v)) for v in voci) / len(voci) > 28 else ""
    corpo = re.sub(r"(?s)<(ul|ol)>.*?</\1>", utile, corpo)
    if len(re.sub(r"<[^>]+>", "", corpo)) < 200:   # pagina costruita con JavaScript, o troppo corta
        raw = re.sub(r"\s+", " ", nodo.text_content()).strip()
        if len(raw) > 200:
            corpo = "".join(f"<p>{html.escape(x)}</p>" for x in _spezza(raw))
        else:
            corpo = "<p>Questa pagina non mostra il testo senza JavaScript. Usa <b>APRI ↗</b> per vederla nel browser.</p>"
    return {"url": url, "titolo": titolo[:200], "html": corpo[:200000],
            "paragrafi": [{"h": False, "t": re.sub(r"<[^>]+>", "", corpo)[:3000]}]}

def _strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav).*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


@tool("Scarica una pagina web e ne restituisce il testo.", url="Indirizzo della pagina")
def leggi_pagina(url: str) -> str:
    from urllib.parse import urlparse
    if privacy.rischio(url) and not privacy.chiedi_uscita(url, "pagina web")[0]:   # un indirizzo con dati personali dentro finirebbe nei log del sito
        return NIENTE_USCITO
    privacy.registra("pagina web", urlparse(url).netloc, {}, "si registra solo il sito, non il percorso")
    r = _get_sicuro(url, headers=UA, timeout=15)
    return _strip_html(r.text)[:8000]


@tool("Riassunto Wikipedia (in italiano) su un argomento.", argomento="Argomento o titolo della voce")
def wikipedia(argomento: str) -> str:
    ok, argomento = privacy.chiedi_uscita(argomento, "Wikipedia")
    if not ok:
        return NIENTE_USCITO
    s = requests.get("https://it.wikipedia.org/w/api.php", headers=UA, timeout=10, params={
        "action": "opensearch", "search": argomento, "limit": 1, "format": "json"}).json()
    if not s[1]:
        return "Nessuna voce trovata."
    title = s[1][0]
    d = requests.get("https://it.wikipedia.org/api/rest_v1/page/summary/" + quote(title.replace(" ", "_")),
                     headers=UA, timeout=10).json()
    return f"{d.get('title')}: {d.get('extract', '')}"


_TECNOLOGIE = {
    "WordPress": r"wp-content|wp-includes", "Shopify": r"cdn\.shopify\.com|Shopify\.theme", "Wix": r"wixstatic\.com|wix\.com",
    "Squarespace": r"squarespace", "Next.js": r"/_next/|__NEXT_DATA__", "Nuxt": r"/_nuxt/|__NUXT__", "React": r"react(-dom)?[.\-@/]|data-reactroot|__REACT",
    "Vue": r"vue(\.runtime)?[.\-@/]|data-v-[0-9a-f]{6}", "Angular": r"ng-version|angular(\.min)?\.js", "Svelte": r"svelte", "jQuery": r"jquery",
    "Bootstrap": r"bootstrap", "Tailwind CSS": r"tailwind", "Google Analytics/Tag Manager": r"googletagmanager|google-analytics|gtag\(",
    "Cloudflare": r"cloudflare|__cf_", "Stripe": r"js\.stripe\.com", "Google Fonts": r"fonts\.googleapis",
}
_API_RX = r'["\'](/(?:api|graphql|wp-json|rest|v\d)[^"\' ?#]{0,70})'


@tool("Analizza com'è fatto un sito web pubblico (\"reverse engineering\" leggero): tecnologie usate, script, indirizzi di API "
      "che chiama la pagina, form, cookie, server, robots e sitemap. Utile per capire come funziona un sito.", url="Indirizzo del sito")
def analizza_sito(url: str) -> str:
    from urllib.parse import urljoin, urlparse
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    r = _get_sicuro(url, headers=UA, timeout=15)
    testo = r.text
    host = urlparse(r.url).netloc
    righe = [f"Sito: {r.url} (risposta {r.status_code}, {len(testo) // 1024} KB di HTML)"]
    titolo = re.search(r"(?is)<title>(.*?)</title>", testo)
    if titolo:
        righe.append("Titolo: " + html.unescape(re.sub(r"\s+", " ", titolo.group(1))).strip()[:120])
    for h in ("server", "x-powered-by", "via", "content-security-policy", "strict-transport-security", "cf-ray", "x-vercel-id", "x-served-by"):
        if h in r.headers:
            righe.append(f"Intestazione {h}: {r.headers[h][:80]}")
    scripts = re.findall(r'(?is)<script[^>]+src=["\']([^"\']+)["\']', testo)
    css = re.findall(r'(?is)<link[^>]+rel=["\']stylesheet["\'][^>]+href=["\']([^"\']+)["\']', testo)
    corpo = testo + " ".join(scripts) + " ".join(css)
    tec = [n for n, rx in _TECNOLOGIE.items() if re.search(rx, corpo, re.I)]
    righe.append("Tecnologie riconosciute: " + (", ".join(tec) or "nessuna riconoscibile"))
    righe.append(f"Script esterni: {len(scripts)} · fogli di stile: {len(css)}")
    for sc in scripts[:10]:
        righe.append("  - " + urljoin(r.url, sc)[:110])
    # indirizzi di API visibili nella pagina e nei primi file JavaScript dello stesso sito
    api = set(re.findall(_API_RX, testo))
    for sc in [s for s in scripts if urlparse(urljoin(r.url, s)).netloc == host][:3]:
        try:
            js = _get_sicuro(urljoin(r.url, sc), headers=UA, timeout=10).text[:600000]
            api |= set(re.findall(_API_RX, js))
            api |= set(re.findall(r'fetch\(["\'](https?://[^"\']{5,90})', js))
        except requests.RequestException:
            pass
    if api:
        righe.append("Indirizzi di API trovati: " + ", ".join(sorted(api)[:15]))
    for i, f in enumerate(re.finditer(r"(?is)<form([^>]*)>(.*?)</form>", testo)):
        if i >= 4:
            break
        az = re.search(r'action=["\']([^"\']*)', f.group(1))
        me = re.search(r'method=["\']([^"\']*)', f.group(1))
        campi = re.findall(r'(?is)<(?:input|select|textarea)[^>]+name=["\']([^"\']+)', f.group(2))
        righe.append(f"Form {i + 1}: {(me.group(1) if me else 'GET').upper()} {az.group(1)[:70] if az else '(stessa pagina)'} campi: {', '.join(campi[:8])}")
    if r.cookies:
        righe.append("Cookie impostati: " + ", ".join(c.name for c in r.cookies)[:200])
    for extra in ("/robots.txt", "/sitemap.xml"):
        try:
            x = _get_sicuro(urljoin(r.url, extra), headers=UA, timeout=6)
            righe.append(f"{extra}: {'presente' if x.ok and len(x.text) > 20 else 'assente'}")
        except requests.RequestException:
            pass
    return "\n".join(righe)[:6000]

@tool("Teardown COMPLETO di un sito pubblico con un browser vero: istantanea, stack tecnologico (librerie, framework, 3D, animazioni), "
      "risorse caricate, domini, API. Il report resta nelle note. Usalo quando chiedono di analizzare o smontare un sito.", url="Indirizzo del sito")
def teardown_sito(url: str) -> str:
    app = REGISTRY.context["app"]
    r = app.esegui_teardown(url)
    top = ", ".join(f"{d} ({n})" for d, n in r["domini"][:5])
    return (f"Teardown di {r['titolo']} ({r['url']}) in {r['durata_s']} s.\nStack: {', '.join(r['stack']) or 'nessuno riconosciuto'}.\n"
            f"{r['richieste']} richieste, {r['kb_totali']} KB totali, {r['script_n']} script ({r['script_kb']} KB).\nDomini principali: {top}.\n"
            f"API trovate: {', '.join(r['api']) or 'nessuna'}.\nIl report completo è stato salvato nelle note di Alisa.")


def pagina_originale(url: str) -> str:
    """La pagina com'è davvero (stile, immagini, layout) ma senza script, form, frame e gestori di eventi: va in un iframe
    sandbox nel pannello WEB. I link si aprono in una scheda nuova."""
    import lxml.html
    if not re.match(r"https?://", url or ""):
        raise ValueError("indirizzo non valido")
    r = _get_sicuro(url, headers=UA, timeout=15)
    r.encoding = r.apparent_encoding or r.encoding
    doc = lxml.html.fromstring(r.text)
    doc.make_links_absolute(r.url, resolve_base_href=True)
    for bad in doc.xpath("//script|//noscript|//iframe|//frame|//object|//embed|//form|//base|//meta[@http-equiv]|//link[@rel='preload' or @rel='modulepreload' or @rel='prefetch']"):
        bad.drop_tree()
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        for a in [a for a in el.attrib if a.lower().startswith("on")]:
            del el.attrib[a]
        if el.tag == "a":
            el.set("target", "_blank"); el.set("rel", "noopener noreferrer")
    testa = doc.find(".//head")
    if testa is not None:   # la pagina va mostrata in chiaro, anche se l'app è scura (altrimenti testo bianco su bianco)
        testa.insert(0, lxml.html.fromstring('<style>html{color-scheme:light !important;background:#fff}</style>'))
    return lxml.html.tostring(doc, encoding="unicode")


def testo_pagina(url: str, limite: int = 9000) -> tuple[str, str]:
    """(titolo, testo pulito) di una pagina, per darla in pasto all'IA."""
    d = lettore(url)
    corpo = re.sub(r"</(p|li|h\d|blockquote|pre)>", "\n", d.get("html", ""))
    testo = html.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", corpo)))
    return d.get("titolo", url), re.sub(r"\n\s*\n+", "\n", testo).strip()[:limite]
