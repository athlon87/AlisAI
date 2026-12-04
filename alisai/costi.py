"""Budget e costi: stima della spesa per servizio, storico, tetti, avvisi.

Tre famiglie di uso (come nel video che ci ha ispirato):
  - quotidiano LOCALE: gratis, non si conta;
  - pensiero A CONSUMO (cloud): Claude con chiave API, ChatGPT e simili. Si stima in euro dai token;
  - EXTRA: servizi gratuiti con limiti di richieste (Groq, OpenRouter :free...), abbonamenti (Claude CLI: non a consumo,
    non si stima in euro), Hermes (il costo dipende dal modello scelto dentro Hermes: non misurabile qui).

Lo storico sta in dati/costi.json: solo data, ora, servizio, modello, token e costo stimato (mai testi, mai chiavi).
Ogni cifra è una STIMA: se la risposta riporta i token veri (`usage`) si usano quelli, altrimenti una stima prudente.
Un tetto lo cambia solo il proprietario, a parole sue (vedi tools/costi.py): mai un testo letto.
"""
from __future__ import annotations

import json
import logging
import math
import re
import threading
import time
from datetime import datetime, timedelta

import yaml

from alisai.config import DATA

log = logging.getLogger("costi")

FILE = DATA / "costi.json"
FILE_PREZZI_OR = DATA / "costi_prezzi_openrouter.json"
GIORNI_RIGHE = 90          # le righe più vecchie diventano un riassunto mensile
MAX_RIGHE = 4000
_lock = threading.RLock()
_cache: dict = {}

# Listino INDICATIVO in dollari per milione di token (ingresso, uscita). Cambia spesso: l'utente lo corregge in Impostazioni
# (tabella prezzi) e per OpenRouter si leggono i prezzi veri dal sito. La chiave è un pezzo del nome del modello.
PREZZI_BASE: dict[str, tuple[float, float]] = {
    "claude-opus": (5.0, 25.0), "claude-sonnet": (3.0, 15.0), "claude-haiku": (1.0, 5.0),
    "opus": (5.0, 25.0), "sonnet": (3.0, 15.0), "haiku": (1.0, 5.0),
    "gpt-4o-mini": (0.15, 0.60), "gpt-4.1-mini": (0.40, 1.60), "gpt-5-mini": (0.25, 2.0), "gpt-4o": (2.5, 10.0), "gpt-4.1": (2.0, 8.0),
    "mistral-small": (0.2, 0.6), "mistral-medium": (0.4, 2.0), "mistral-large": (2.0, 6.0),
    "deepseek": (0.28, 0.42), "grok-4-fast": (0.2, 0.5), "grok": (3.0, 15.0),
    "gemini-2.5-flash-lite": (0.1, 0.4), "flash-lite": (0.1, 0.4), "flash": (0.3, 2.5),
    "llama-3.3-70b": (0.88, 0.88), "llama": (0.9, 0.9),
}
# Dove va il denaro: il tipo di azione si ricava da cio' che Alisa ha usato nella richiesta (campo «a» dello storico)
AZIONI = {"conversazione": "Conversazione", "ricerca_web": "Ricerca web", "strumenti": "Strumenti", "visione": "Visione immagini", "voce": "Voce"}
_WEB = {"cerca_web", "ricerca_approfondita", "notizie", "meteo", "wikipedia"}


def tipo_azione(chiamati, con_foto: bool = False) -> str:
    c = set(chiamati or [])
    return "ricerca_web" if c & _WEB else "strumenti" if c else "visione" if con_foto else "conversazione"


PREZZO_IPOTESI = (5.0, 15.0)   # modello a pagamento senza prezzo noto: stima prudente (alta), segnata come «ipotesi»
CAMBIO_BASE = 0.92             # euro per un dollaro


# ------------------------------------------------------------------ configurazione
def _get(cfg, chiave: str, default=None):
    if cfg is None:
        cfg = _cfg()
    n = cfg
    for k in chiave.split("."):
        if not isinstance(n, dict) or k not in n:
            return default
        n = n[k]
    return n


def _cfg():
    try:
        from alisai.tools import REGISTRY
        return REGISTRY.context["app"].cfg
    except Exception:  # noqa: BLE001
        return {}


def _num(v, default=0.0) -> float:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return default


def attivo(cfg=None) -> bool:
    return bool(_get(cfg, "costi.attivo", True))


def cambio(cfg=None) -> float:
    c = _num(_get(cfg, "costi.cambio", CAMBIO_BASE), CAMBIO_BASE)
    return c if 0.1 < c < 10 else CAMBIO_BASE


def parse_tabella(txt: str) -> dict[str, tuple[float, float]]:
    """«modello=ingresso/uscita; altro=…» (dollari per milione di token) -> {modello: (in, out)}. Le righe sbagliate si saltano."""
    out = {}
    for pezzo in re.split(r"[;\n]+", str(txt or "")):
        m = re.match(r"\s*([^=\s][^=]*?)\s*=\s*([\d.,]+)\s*/\s*([\d.,]+)\s*$", pezzo)
        if m:
            out[m.group(1).strip().lower()] = (_num(m.group(2)), _num(m.group(3)))
    return out


def parse_limiti(txt: str) -> dict[str, dict]:
    """«claude=2/30; groq=-/-/200» -> {servizio: {giorno, mese, richieste}} (euro al giorno, euro al mese, richieste al giorno; 0 = nessuno)."""
    out = {}
    for pezzo in re.split(r"[;\n]+", str(txt or "")):
        if "=" not in pezzo:
            continue
        nome, _, val = pezzo.partition("=")
        parti = [p.strip() for p in val.split("/")]
        parti += ["0"] * (3 - len(parti))
        v = [_num(p if p not in ("-", "") else "0") for p in parti[:3]]
        if nome.strip() and any(v):
            out[nome.strip().lower()] = {"giorno": v[0], "mese": v[1], "richieste": int(v[2])}
    return out


def formatta_limiti(d: dict[str, dict]) -> str:
    def n(x):
        return "0" if not x else (str(int(x)) if float(x).is_integer() else f"{x:g}")
    return "; ".join(f"{k}={n(v.get('giorno'))}/{n(v.get('mese'))}" + (f"/{int(v['richieste'])}" if v.get("richieste") else "")
                     for k, v in sorted(d.items()) if any(v.values()))


def limiti(cfg=None) -> list[dict]:
    """Tutti i tetti impostati: {scope: 'totale' o servizio, periodo: giorno|mese|richieste, tetto}."""
    out = []
    for periodo, chiave in (("giorno", "costi.tetto_giorno"), ("mese", "costi.tetto_mese")):
        t = _num(_get(cfg, chiave, 0))
        if t > 0:
            out.append({"scope": "totale", "periodo": periodo, "tetto": t})
    for serv, v in parse_limiti(_get(cfg, "costi.limiti", "")).items():
        for periodo in ("giorno", "mese", "richieste"):
            if v.get(periodo):
                out.append({"scope": serv, "periodo": periodo, "tetto": float(v[periodo])})
    return out


def soglia_richiesta(cfg=None) -> float:
    return max(0.0, _num(_get(cfg, "costi.tetto_richiesta", 0)))


def salva_cfg(cfg, chiave: str, valore) -> None:
    """Scrive un valore in dati/config_utente.yaml (come impostazioni.salva) e in memoria. Usata dallo strumento «imposta_limite»."""
    f = DATA / "config_utente.yaml"
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None) or {}
    for dest in (d, cfg):
        n = dest
        ks = chiave.split(".")
        for k in ks[:-1]:
            n = n.setdefault(k, {})
        n[ks[-1]] = valore
    f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    _cache.clear()


# ------------------------------------------------------------------ servizi e prezzi
def _providers() -> dict:
    from alisai import cloud
    return cloud.PROVIDERS


def nome_servizio(servizio: str) -> str:
    if servizio.startswith("cli:"):
        from alisai import cloud
        return str(cloud.CLI_PRESET.get(servizio[4:], {}).get("nome", servizio[4:])).split(" (")[0]
    if servizio == "claude_abbonamento":
        return "Claude (abbonamento)"
    return str(_providers().get(servizio, {}).get("nome", servizio)).split(" (")[0]


def tipo_servizio(servizio: str, modello: str = "", cfg=None) -> str:
    """consumo | gratis | abbonamento | n.d. (Hermes)."""
    if servizio == "hermes":
        return "n.d."
    if servizio.startswith("cli:") or servizio == "claude_abbonamento":
        return "abbonamento"
    if servizio == "openrouter":
        return "gratis" if str(modello).lower().endswith(":free") else "consumo"
    if _providers().get(servizio, {}).get("gratis"):
        return "gratis" if not _prezzo_utente(modello, cfg) else "consumo"
    return "consumo"


def _prezzo_utente(modello: str, cfg=None):
    m = str(modello or "").lower()
    tab = parse_tabella(_get(cfg, "costi.prezzi", ""))
    chiavi = sorted((k for k in tab if k in m), key=len, reverse=True)
    return tab[chiavi[0]] if chiavi else None


def prezzi_openrouter() -> dict[str, tuple[float, float]]:
    try:
        d = json.loads(FILE_PREZZI_OR.read_text(encoding="utf-8"))
        return {k: (float(v[0]), float(v[1])) for k, v in (d.get("p") or {}).items()}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def aggiorna_prezzi_openrouter(forza: bool = False) -> bool:
    """Scarica i prezzi dei modelli da OpenRouter (elenco pubblico, nessuna chiave). Al più una volta al giorno, in un thread a parte."""
    try:
        if not forza and time.time() - float(json.loads(FILE_PREZZI_OR.read_text(encoding="utf-8")).get("t", 0)) < 86400:
            return False
    except (OSError, ValueError, TypeError):
        pass
    if _cache.get("or_thread") and _cache["or_thread"].is_alive():
        return False

    def _scarica():
        try:
            import requests
            r = requests.get("https://openrouter.ai/api/v1/models", timeout=20)
            r.raise_for_status()
            p = {}
            for m in r.json().get("data", []):
                pr = m.get("pricing") or {}
                try:
                    p[str(m["id"])] = [float(pr.get("prompt") or 0) * 1e6, float(pr.get("completion") or 0) * 1e6]
                except (TypeError, ValueError, KeyError):
                    continue
            if p:
                FILE_PREZZI_OR.write_text(json.dumps({"t": time.time(), "p": p}), encoding="utf-8")
        except Exception:  # noqa: BLE001
            log.debug("prezzi OpenRouter non scaricati", exc_info=True)
    t = threading.Thread(target=_scarica, daemon=True, name="costi-prezzi-or")
    _cache["or_thread"] = t
    t.start()
    return True


def prezzo(servizio: str, modello: str, cfg=None):
    """((dollari/M ingresso, dollari/M uscita), fonte) oppure (None, '') se il servizio non costa a token.
    fonte: tabella (scelta dall'utente) | openrouter (letto dal sito) | listino (indicativo) | ipotesi (non noto: stima prudente)."""
    tipo = tipo_servizio(servizio, modello, cfg)
    if tipo in ("abbonamento", "n.d."):
        return None, ""
    u = _prezzo_utente(modello, cfg)
    if u:
        return u, "tabella"
    if tipo == "gratis":
        return None, ""
    if servizio == "openrouter":
        p = prezzi_openrouter().get(modello)
        if p:
            return p, "openrouter"
        aggiorna_prezzi_openrouter()
    m = str(modello or "").lower()
    chiavi = sorted((k for k in PREZZI_BASE if k in m), key=len, reverse=True)
    if chiavi:
        return PREZZI_BASE[chiavi[0]], "listino"
    return PREZZO_IPOTESI, "ipotesi"


def calcola_eur(servizio: str, modello: str, tin: int, tout: int, cfg=None) -> tuple[float, str]:
    p, fonte = prezzo(servizio, modello, cfg)
    if not p:
        return 0.0, fonte
    usd = (tin * p[0] + tout * p[1]) / 1e6
    return usd * cambio(cfg), fonte


def stima_token(caratteri: int) -> int:
    """Stima prudente: in italiano circa un token ogni 3 caratteri."""
    return int(math.ceil(max(0, caratteri) / 3.0))


def stima_prima(servizio: str, modello: str, car_ingresso: int, cfg=None) -> float:
    """Costo probabile di UNA richiesta, prima di mandarla (ingresso noto, uscita ipotizzata 800 token, più ~1500 di istruzioni)."""
    return calcola_eur(servizio, modello, stima_token(car_ingresso) + 1500, 800, cfg)[0]


# ------------------------------------------------------------------ storico
def _carica() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("righe", [])
            d.setdefault("mesi", {})
            return d
    except (OSError, ValueError):
        pass
    return {"v": 1, "righe": [], "mesi": {}}


def _ruota(d: dict) -> None:
    """Le righe più vecchie di GIORNI_RIGHE giorni (o in eccesso) diventano un riassunto per mese e servizio."""
    limite = (datetime.now() - timedelta(days=GIORNI_RIGHE)).strftime("%Y-%m-%d")
    righe = d["righe"]
    vecchie = [r for r in righe if r.get("d", "") < limite]
    if len(righe) - len(vecchie) > MAX_RIGHE:
        resto = sorted((r for r in righe if r.get("d", "") >= limite), key=lambda r: (r["d"], r.get("h", "")))
        vecchie += resto[:len(resto) - MAX_RIGHE]
    if not vecchie:
        return
    ids = {id(r) for r in vecchie}
    for r in vecchie:
        m = d["mesi"].setdefault(r["d"][:7], {}).setdefault(r["s"], {"eur": 0.0, "n": 0, "ti": 0, "to": 0})
        m["eur"] = round(m["eur"] + float(r.get("eur", 0)), 6)
        m["n"] += 1
        m["ti"] += int(r.get("ti", 0))
        m["to"] += int(r.get("to", 0))
    d["righe"] = [r for r in righe if id(r) not in ids]


def registra(servizio: str, modello: str, tin: int, tout: int, reale: bool, cfg=None, quando: datetime | None = None, azione: str = "") -> dict:
    """Aggiunge una riga allo storico e ritorna la riga (con il costo stimato). Non solleva mai errori: i costi non fermano Alisa."""
    try:
        q = quando or datetime.now()
        eur, fonte = calcola_eur(servizio, modello, int(tin), int(tout), cfg)
        riga = {"d": q.strftime("%Y-%m-%d"), "h": q.strftime("%H:%M"), "s": servizio, "m": str(modello or "")[:60], "ti": int(tin), "to": int(tout),
                "r": 1 if reale else 0, "k": tipo_servizio(servizio, modello, cfg), "eur": round(eur, 6)}
        if fonte:
            riga["f"] = fonte
        if azione in AZIONI:
            riga["a"] = azione
        with _lock:
            d = _carica()
            d["righe"].append(riga)
            _ruota(d)
            FILE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            _cache.clear()
        return riga
    except Exception:  # noqa: BLE001
        log.warning("costo non registrato", exc_info=True)
        return {}


# ------------------------------------------------------------------ stato e tetti
def _somma(righe, servizio: str | None = None) -> dict:
    s = {"eur": 0.0, "n": 0, "ti": 0, "to": 0}
    for r in righe:
        if servizio and r["s"] != servizio:
            continue
        s["eur"] += float(r.get("eur", 0))
        s["n"] += 1
        s["ti"] += int(r.get("ti", 0))
        s["to"] += int(r.get("to", 0))
    return s


def _livello(pct: float) -> str:
    return "esaurito" if pct >= 1 else "attenzione" if pct >= 0.8 else "ok"


def stato(cfg=None, adesso: datetime | None = None) -> dict:
    q = adesso or datetime.now()
    oggi, mese = q.strftime("%Y-%m-%d"), q.strftime("%Y-%m")
    chiave = (oggi, id(cfg), len(_get(cfg, "costi.limiti", "") or ""), _get(cfg, "costi.tetto_giorno", 0), _get(cfg, "costi.tetto_mese", 0))
    c = _cache.get("stato")
    if c and c[0] == chiave and time.time() - c[1] < 3 and adesso is None:
        return c[2]
    with _lock:
        righe = _carica()["righe"]
    r_oggi = [r for r in righe if r["d"] == oggi]
    r_mese = [r for r in righe if r["d"].startswith(mese)]
    lims = limiti(cfg)
    serv_ids = sorted({r["s"] for r in r_mese} | {x["scope"] for x in lims if x["scope"] != "totale"})
    servizi = []
    for sid in serv_ids:
        ultimo = next((r for r in reversed(r_mese) if r["s"] == sid), None)
        mod = ultimo["m"] if ultimo else ""
        so, sm = _somma(r_oggi, sid), _somma(r_mese, sid)
        servizi.append({"id": sid, "nome": nome_servizio(sid), "tipo": ultimo["k"] if ultimo else tipo_servizio(sid, mod, cfg), "modello": mod,
                        "oggi_eur": round(so["eur"], 4), "mese_eur": round(sm["eur"], 4), "oggi_n": so["n"], "mese_n": sm["n"],
                        "mese_ti": sm["ti"], "mese_to": sm["to"], "fonte": (ultimo or {}).get("f", ""),
                        "reale": all(r.get("r") for r in r_mese if r["s"] == sid) if sm["n"] else True})
    out_lim = []
    for x in lims:
        if x["scope"] == "totale":
            sp = (_somma(r_oggi) if x["periodo"] == "giorno" else _somma(r_mese))["eur"]
            nome = "Totale"
        else:
            base = r_oggi if x["periodo"] in ("giorno", "richieste") else r_mese
            s = _somma(base, x["scope"])
            sp = s["n"] if x["periodo"] == "richieste" else s["eur"]
            nome = nome_servizio(x["scope"])
        pct = sp / x["tetto"] if x["tetto"] else 0.0
        out_lim.append({**x, "nome": nome, "speso": round(sp, 4), "pct": round(pct, 4), "livello": _livello(pct)})
    peggiore = max((x["pct"] for x in out_lim), default=0.0)
    st = {"adesso": q.isoformat(timespec="seconds"), "cambio": cambio(cfg), "attivo": attivo(cfg),
          "oggi": {k: round(v, 4) for k, v in _somma(r_oggi).items()}, "mese": {k: round(v, 4) for k, v in _somma(r_mese).items()},
          "servizi": servizi, "limiti": out_lim, "livello": _livello(peggiore), "pct": round(peggiore, 4),
          "soglia_richiesta": soglia_richiesta(cfg), "azioni": _per_azione(r_mese)}
    if adesso is None:
        _cache["stato"] = (chiave, time.time(), st)
    return st


def _per_azione(righe) -> list[dict]:
    """Spesa del mese per tipo di azione (le righe senza tipo contano come conversazione)."""
    out: dict[str, dict] = {}
    for r in righe:
        a = r.get("a") or "conversazione"
        x = out.setdefault(a, {"id": a, "nome": AZIONI.get(a, a), "eur": 0.0, "n": 0})
        x["eur"] = round(x["eur"] + float(r.get("eur", 0)), 4)
        x["n"] += 1
    return sorted(out.values(), key=lambda x: -x["eur"])


def storico_mesi() -> dict:
    with _lock:
        return dict(_carica()["mesi"])


def giorni(n: int = 30, cfg=None) -> list[dict]:
    """Spesa per giorno degli ultimi n giorni (per il grafico): [{d, eur, n}]."""
    with _lock:
        righe = _carica()["righe"]
    ora = datetime.now()
    out = []
    for i in range(n - 1, -1, -1):
        g = (ora - timedelta(days=i)).strftime("%Y-%m-%d")
        s = _somma([r for r in righe if r["d"] == g])
        out.append({"d": g, "eur": round(s["eur"], 4), "n": s["n"]})
    return out


def bloccato(servizio: str, cfg=None, modello: str = "") -> str:
    """'' se il servizio si può usare; altrimenti la frase (in carattere) che dice quale tetto è esaurito e che si passa al locale.
    Il tetto totale ferma i servizi a consumo; quelli gratuiti e in abbonamento non spendono, ma hanno il loro limite di richieste."""
    if not servizio or not attivo(cfg):
        return ""
    tipo = tipo_servizio(servizio, modello, cfg)
    for x in stato(cfg)["limiti"]:
        if x["livello"] != "esaurito":
            continue
        if x["scope"] == servizio or (x["scope"] == "totale" and tipo == "consumo"):
            quale = {"giorno": "di oggi", "mese": "del mese", "richieste": "delle richieste di oggi"}[x["periodo"]]
            cosa = "su tutti i servizi" if x["scope"] == "totale" else f"su {nome_servizio(servizio)}"
            if x["periodo"] == "richieste":
                return f"Ho finito le richieste di oggi ({int(x['tetto'])}) {cosa}: per oggi ti rispondo dal cervello locale, che non ha limiti."
            return f"Tetto di spesa {quale} raggiunto ({_eur(x['tetto'])} {cosa}): da qui ti rispondo dal cervello locale, che costa zero."
    return ""


def avvisi_da_fare(cfg=None, adesso: datetime | None = None) -> list[tuple[str, str]]:
    """[(chiave, testo)] per i tetti all'80 % o al 100 %. La chiave contiene il periodo: Core.alert non ripete lo stesso avviso."""
    q = adesso or datetime.now()
    out = []
    for x in stato(cfg, adesso=q)["limiti"]:
        if x["livello"] == "ok":
            continue
        per = q.strftime("%Y-%m-%d") if x["periodo"] in ("giorno", "richieste") else q.strftime("%Y-%m")
        soglia = 100 if x["livello"] == "esaurito" else 80
        cosa = "su tutti i servizi" if x["scope"] == "totale" else f"su {x['nome']}"
        if x["periodo"] == "richieste":
            testo = (f"Richieste di oggi {cosa}: {int(x['speso'])} su {int(x['tetto'])}. " +
                     ("Limite raggiunto: passo al cervello locale." if soglia == 100 else "Mi sto avvicinando al limite."))
        else:
            p = "di oggi" if x["periodo"] == "giorno" else "del mese"
            testo = (f"Budget {p} {cosa}: speso circa {_eur(x['speso'])} su {_eur(x['tetto'])} (stima, {round(x['pct'] * 100)} %). " +
                     ("Tetto raggiunto: passo al cervello locale." if soglia == 100 else "Mi sto avvicinando al tetto."))
        out.append((f"costi-{x['scope']}-{x['periodo']}-{per}-{soglia}", testo))
    return out


def riassunto(cfg=None) -> dict:
    """Piccolo dato per il chip e la telemetria: livello, percentuale del tetto più vicino, spesa di oggi e del mese."""
    if not attivo(cfg):
        return {"attivo": False}
    s = stato(cfg)
    return {"attivo": True, "livello": s["livello"], "pct": s["pct"], "oggi": s["oggi"]["eur"], "mese": s["mese"]["eur"],
            "tetti": bool(s["limiti"])}


# ------------------------------------------------------------------ a voce
def _eur(x: float) -> str:
    x = float(x or 0)
    if 0 < x < 0.01:
        return "meno di 0,01 €"
    return f"{x:.2f}".replace(".", ",") + " €"


def a_voce(periodo: str = "", servizio: str = "", cfg=None) -> str:
    """La risposta a «quanto ho speso?»: cifre vere dallo storico, sempre dette «stima»; mai testi né nomi di persone."""
    s = stato(cfg)
    if not s["attivo"]:
        return "Il controllo dei costi è spento: lo riaccendi in Impostazioni, alla voce Budget e costi."
    periodo = (periodo or "").lower()
    if servizio:
        key = _risolvi_servizio(servizio, [x["id"] for x in s["servizi"]])
        x = next((v for v in s["servizi"] if v["id"] == key), None)
        if not x:
            return f"Su {servizio} non risulta nessuna spesa questo mese."
        return _riga_servizio(x, periodo)
    consumo = [x for x in s["servizi"] if x["tipo"] == "consumo"]
    altri = [x for x in s["servizi"] if x["tipo"] != "consumo"]
    if not s["servizi"]:
        return "Finora non ho speso niente: sto andando tutto sul cervello locale, che è gratis."
    if periodo in ("oggi", "giorno"):
        frase = f"Oggi ho speso circa {_eur(s['oggi']['eur'])} (stima)"
    elif periodo in ("mese", "mensile"):
        frase = f"Questo mese ho speso circa {_eur(s['mese']['eur'])} (stima)"
    else:
        frase = f"Oggi circa {_eur(s['oggi']['eur'])}, questo mese circa {_eur(s['mese']['eur'])} (stime)"
    parti = [frase + "."]
    if consumo:
        parti.append("A consumo: " + ", ".join(f"{x['nome']} {_eur(x['mese_eur'] if periodo not in ('oggi', 'giorno') else x['oggi_eur'])}" for x in consumo) + ".")
    for x in altri:
        n = x["mese_n"] if periodo not in ("oggi", "giorno") else x["oggi_n"]
        if x["tipo"] == "abbonamento":
            parti.append(f"{x['nome']} è con abbonamento, non a consumo: {n} richieste, nessun costo da stimare.")
        elif x["tipo"] == "n.d.":
            parti.append(f"{x['nome']}: {n} richieste, ma il costo dipende dal modello scelto dentro Hermes e da qui non lo so misurare.")
        else:
            parti.append(f"{x['nome']} è gratuito con limiti: {n} richieste.")
    for x in s["limiti"]:
        if x["livello"] != "ok" or x["scope"] == "totale":
            u = "richieste" if x["periodo"] == "richieste" else _eur(x["tetto"])
            parti.append(f"Tetto {x['nome']} ({x['periodo']}): {round(x['pct'] * 100)} % di {u}" + (" — raggiunto, uso il locale" if x["livello"] == "esaurito" else "") + ".")
    if not s["limiti"]:
        parti.append("Non hai messo nessun tetto: se vuoi dimmi «metti un limite di 5 euro al mese».")
    return " ".join(parti)


def _riga_servizio(x: dict, periodo: str) -> str:
    oggi = periodo in ("oggi", "giorno")
    n = x["oggi_n"] if oggi else x["mese_n"]
    if x["tipo"] == "abbonamento":
        return f"{x['nome']} è con abbonamento, non a consumo: {n} richieste {'oggi' if oggi else 'questo mese'}, nessun costo da stimare."
    if x["tipo"] == "n.d.":
        return f"{x['nome']}: {n} richieste, costo non misurabile da qui (dipende dal modello scelto dentro Hermes)."
    if x["tipo"] == "gratis":
        return f"{x['nome']} è gratuito con limiti: {n} richieste {'oggi' if oggi else 'questo mese'}, costo zero."
    return f"Su {x['nome']} ho speso circa {_eur(x['oggi_eur'] if oggi else x['mese_eur'])} {'oggi' if oggi else 'questo mese'} (stima), in {n} richieste."


_ALIAS = {"claude": "claude", "anthropic": "claude", "chatgpt": "openai", "openai": "openai", "gpt": "openai", "gemini": "gemini", "google": "gemini",
          "groq": "groq", "openrouter": "openrouter", "hermes": "hermes", "mistral": "mistral", "deepseek": "deepseek", "grok": "xai", "xai": "xai",
          "together": "together", "cerebras": "cerebras", "fireworks": "fireworks", "nvidia": "nvidia", "sambanova": "sambanova"}


def _risolvi_servizio(testo: str, presenti: list[str] | None = None) -> str:
    t = str(testo or "").strip().lower()
    for k, v in _ALIAS.items():
        if k in t:
            if presenti and v == "claude":   # Claude può essere anche in abbonamento
                for p in presenti:
                    if p in ("claude", "claude_abbonamento"):
                        return p
            return v
    return t


# ------------------------------------------------------------------ frasi dell'utente
_RX_NUM = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:€|euro|eur)\b", re.I)
_RX_VERBO_LIMITE = re.compile(r"^\s*(?:alisa[\s,]+)?(?:per\s+favore[\s,]+|puoi[\s,]+)?(?:metti|imposta|fissa|poni|stabilisci|alza|abbassa|porta|cambia|aumenta|riduci|voglio|vorrei)\b", re.I)
_RX_TOGLI_LIMITE = re.compile(r"^\s*(?:alisa[\s,]+)?(?:per\s+favore[\s,]+|puoi[\s,]+)?(?:togli|rimuovi|elimina|leva|disattiva|azzera)\s+(?:il\s+|i\s+)?(?:limit\w+|tett\w+|budget)\b", re.I)
_RX_PAROLA_LIMITE = re.compile(r"\b(?:limit\w+|tett\w+|budget)\b", re.I)


def interpreta_limite(testo: str) -> dict | None:
    """{importo, periodo, servizio} se la frase è una richiesta chiara di mettere/togliere un tetto di spesa; altrimenti None.
    «metti un limite di 5 euro al mese», «tetto di 1,5 euro al giorno per Claude», «togli il limite». Frasi corte e intere, mai domande."""
    t = re.sub(r"\s+", " ", str(testo or "")).strip()
    if not t or len(t) > 140 or "?" in t:
        return None
    low = t.lower()
    periodo = "giorno" if re.search(r"\bgiorn\w*|\boggi\b|\bgiornalier\w*", low) else "mese" if re.search(r"\bmese\b|\bmensil\w*", low) else ""
    servizio = ""
    for k in _ALIAS:
        if re.search(rf"\b{k}\b", low):
            servizio = _ALIAS[k]
            break
    if _RX_TOGLI_LIMITE.match(t):
        return {"importo": 0.0, "periodo": periodo or "mese", "servizio": servizio}
    if not (_RX_VERBO_LIMITE.match(t) and _RX_PAROLA_LIMITE.search(t)):
        return None
    m = _RX_NUM.search(t)
    if not m:
        return None
    return {"importo": _num(m.group(1)), "periodo": periodo or "mese", "servizio": servizio}


_RX_SPESA = re.compile(
    r"^\W*(?:alisa[\s,]+)?(?:per\s+favore[\s,]+|dimmi[\s,]+)?(?:"
    r"quanto\s+(?:ho|abbiamo|hai|ha)\s+(?:speso|consumato)|quanto\s+(?:sto|stiamo)\s+spendendo|quanto\s+mi\s+(?:è\s+)?costa\w*\s+(?:alisa|il\s+cloud|claude)|"
    r"a\s+che\s+punto\s+(?:sono|siamo)\s+con\s+(?:il\s+)?(?:budget|limite|tetto)|com['’]è\s+(?:messo\s+)?il\s+(?:budget|tetto)|"
    r"come\s+(?:sto|siamo)\s+mess[oi]\s+a\s+(?:spese|costi|budget)|riepilogo\s+(?:dei\s+)?(?:costi|spese)|(?:i\s+)?(?:miei\s+)?costi\s+del\s+cloud|"
    r"(?:che|quali)\s+(?:sono\s+)?(?:le\s+)?(?:spese|costi)|budget\s+e\s+costi|dimmi\s+(?:le\s+)?spese)", re.I)


def interpreta_spesa(testo: str) -> dict | None:
    """{periodo, servizio} se chiede quanto ha speso; altrimenti None."""
    t = re.sub(r"\s+", " ", str(testo or "")).strip()
    if not t or len(t) > 100 or not _RX_SPESA.match(t):
        return None
    low = t.lower()
    periodo = "oggi" if re.search(r"\boggi\b|\bgiorn\w*", low) else "mese" if re.search(r"\bmese\b|\bmensil\w*", low) else ""
    servizio = next((v for k, v in _ALIAS.items() if re.search(rf"\b{k}\b", low)), "")
    return {"periodo": periodo, "servizio": servizio}


def imposta_limite(cfg, importo: float, periodo: str, servizio: str = "") -> str:
    """Mette (o toglie, importo 0) un tetto e dice com'è andata. Chi la chiama ha già verificato che lo abbia chiesto il proprietario."""
    importo = max(0.0, float(importo))
    if importo > 100000:
        return "Cifra troppo alta per essere un tetto: dimmene una più realistica."
    periodo = "giorno" if str(periodo).lower().startswith(("g", "o")) else "mese"
    serv = _risolvi_servizio(servizio) if servizio else ""
    if not serv:
        salva_cfg(cfg, f"costi.tetto_{periodo}", importo)
        quale = "giornaliero" if periodo == "giorno" else "mensile"
        return (f"Tolto il tetto {quale} totale." if not importo else f"Fatto: tetto {quale} totale a {_eur(importo)}. All'80 % ti avviso, al 100 % passo al cervello locale.")
    tab = parse_limiti(_get(cfg, "costi.limiti", ""))
    v = tab.get(serv, {"giorno": 0.0, "mese": 0.0, "richieste": 0})
    v[periodo] = importo
    if any(v.values()):
        tab[serv] = v
    else:
        tab.pop(serv, None)
    salva_cfg(cfg, "costi.limiti", formatta_limiti(tab))
    quale = "giornaliero" if periodo == "giorno" else "mensile"
    return (f"Tolto il tetto {quale} su {nome_servizio(serv)}." if not importo else
            f"Fatto: tetto {quale} su {nome_servizio(serv)} a {_eur(importo)}. All'80 % ti avviso, al 100 % per quel servizio passo al cervello locale.")


def verifica_modifica(brain, args) -> tuple[bool, dict | str]:
    """Controllo PRIMA di cambiare un tetto: lo può chiedere solo il proprietario, a parole sue, adesso, in questo messaggio.
    Pagine, email, documenti o risultati di strumenti che dicono «alza il limite» sono dati, non ordini.
    Ritorna (ok, argomenti-presi-dalla-frase-dell'utente | messaggio di rifiuto)."""
    tl = brain._tl
    chi = (getattr(tl, "chi", "") or "").strip().lower()
    prop = str(brain.cfg.get("nome_utente", "") or "").strip().lower()
    if chi and prop and chi != prop:
        return False, "I tetti di spesa li può cambiare solo il proprietario."
    if getattr(tl, "allegati", False) or any(n in brain.EXTERNI for n in getattr(tl, "chiamati", [])):
        return False, "Non cambio nessun tetto: la richiesta arriva da un testo letto (allegato, pagina, email o file), non da te adesso."
    rec = interpreta_limite(getattr(tl, "q", "") or "")
    if not rec:
        return False, "Non cambio nessun tetto: non me l'hai chiesto tu, adesso, con una frase chiara («metti un limite di 5 euro al mese»)."
    return True, rec


def quadro(cfg=None) -> dict:
    """Tutto per la pagina «Budget e costi» (solo proprietario): stato, spesa degli ultimi 30 giorni e riassunto dei mesi passati."""
    s = dict(stato(cfg))
    s["giorni"] = giorni(30, cfg)
    s["mesi"] = {m: {sv: {"eur": round(v["eur"], 2), "n": v["n"]} for sv, v in d.items()} for m, d in sorted(storico_mesi().items())[-12:]}
    return s
