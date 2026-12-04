"""Stato di salute: «cosa funziona ora», un semaforo per componente con motivo e rimedio.

Non duplica i controlli: usa quelli che AlisAI ha già (OllamaHTTP/ollama_locale, client collegati, ClaudeAbbonamento.stato,
sentinelle.quadro, NasIndex.stato, tools.casa._ha, telegram, discordbot). Stati: ok · attenzione · errore · spento (non in uso).
Non legge né mostra mai token o contenuti: solo «risponde / non risponde».
Accanto ai semafori: `risorse` (RAM, spazio, GPU dove ci sono), `esiti` (ultima Palestra e ultima Notte: solo numeri e id delle prove fallite)
e `diagnostica`, il blocco a formato stabile che può entrare in una segnalazione. Funziona anche su un solo PC Windows, senza Docker e senza nvidia-smi.
"""
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from alisai import diario
from alisai.config import DATA

log = logging.getLogger("alisai.salute")

CACHE_S = 20
CACHE_LUNGA_S = 600          # i controlli lenti (Claude) non si ripetono a ogni apertura della pagina
_cache: dict[str, dict] = {}
_prima: dict[str, str] = {}   # ultimo stato visto, per scrivere nel diario solo i CAMBIAMENTI
_lock = threading.Lock()


def _r(stato: str, motivo: str, rimedio: str = "") -> dict:
    return {"stato": stato, "motivo": motivo, "rimedio": rimedio}


def _ollama(core, nome: str, oggetto, ruolo: str) -> dict:
    from alisai import ollama_locale as ol
    if oggetto is None:
        return _r("spento", "Non è in uso.")
    url = getattr(oggetto, "url", "")
    if not ol.raggiungibile(url, 3):
        return _r("errore", f"Il motore {ruolo} non risponde.", "Su Unraid, scheda Docker: avvia il contenitore giusto (ollama / ollama-cpu).")
    modello = getattr(oggetto, "model", "")
    if modello and modello.split(":")[0] not in [m.split(":")[0] for m in ol.modelli(url)]:
        return _r("attenzione", f"Risponde, ma il modello «{modello}» non è installato.", "Impostazioni → Modelli: scaricalo o scegline un altro.")
    return _r("ok", f"Acceso, modello «{modello}» disponibile.")


def _ram() -> dict | None:
    """RAM con psutil (anche Windows), altrimenti da /proc; None se non si riesce a leggerla."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        totale, libera = vm.total, vm.available
    except Exception:  # noqa: BLE001
        try:
            with open("/proc/meminfo") as f:
                m = {l.split(":")[0]: int(l.split()[1]) for l in f}
            totale, libera = m["MemTotal"] * 1024, m["MemAvailable"] * 1024
        except Exception:  # noqa: BLE001
            return None
    return {"totale_gb": round(totale / 2**30, 1), "libera_gb": round(libera / 2**30, 1), "libera_perc": round(100 * libera / totale)}


def c_server(core) -> dict:
    liberi = (_ram() or {}).get("libera_perc")
    if liberi is not None and liberi < 6:
        return _r("attenzione", f"Memoria quasi finita ({liberi}% libera).", "Scegli un modello più piccolo o riavvia AlisAI.")
    return _r("ok", "AlisAI è in funzione.")


def c_pc(core) -> dict:
    if getattr(core, "standalone", False):
        return _r("ok", "AlisAI gira su questo PC.")
    pc = core.pc_client()
    if pc is None:
        return _r("attenzione", "Nessun PC è collegato.", "Il PC è spento o AlisAI è chiusa sul PC: riaprila dal collegamento sul Desktop.")
    return _r("ok", "Il PC è collegato.")


def c_ollama_pc(core) -> dict:
    pc = core.pc_client()
    if pc is None:
        return _r("spento", "Il PC non è collegato.", "Riapri AlisAI sul PC dal collegamento sul Desktop.")
    if not getattr(pc, "ollama", None):
        return _r("attenzione", "Il PC è collegato ma Ollama non risponde.", "Riapri AlisAI sul PC; se il programma sul PC è vecchio aggiornalo.")
    return _r("ok", "Ollama sul PC risponde.")


def c_ollama_server(core) -> dict:
    return _ollama(core, "server", getattr(core, "server_ollama", None), "del server (1050 Ti)")


def c_ollama_xeon(core) -> dict:
    if not core.cfg.get_path("cervello.cpu_attiva", True):
        return _r("spento", "Non è in uso.")
    return _ollama(core, "xeon", getattr(core, "cpu_ollama", None), "sul processore (Xeon)")


def c_claude(core) -> dict:
    cfg = core.cfg
    via = str(cfg.get_path("cervello.claude_via", "api"))
    if via == "abbonamento":
        cli = getattr(core.brain, "_cli", None)
        if cli is None:
            return _r("attenzione", "Claude con abbonamento non è attivo.", "Impostazioni → Servizio esterno.")
        errore = cli.stato()
        if errore:
            return _r("errore", "Claude non è collegato al tuo abbonamento.", "Rifai il login come in server/CLAUDE_ABBONAMENTO.md.")
        return _r("ok", "Claude è collegato all'abbonamento.")
    if os.environ.get("ANTHROPIC_API_KEY"):
        return _r("ok", "La chiave API di Claude è presente.")
    return _r("spento", "Claude non è configurato (AlisAI usa solo i motori locali).", "Impostazioni → Claude e servizi esterni, se lo vuoi.")


def c_telegram(core) -> dict:
    from alisai import telegram
    if not telegram._token():
        return _r("spento", "Telegram non è collegato.", "Impostazioni → Canali → Telegram: incolla il token di @BotFather.")
    try:
        telegram._call("getMe")
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (401, 404):
            return _r("errore", "Telegram rifiuta il token.", "Copia di nuovo il token da @BotFather e premi SALVA.")
        return _r("attenzione", "Telegram ha risposto con un errore.", "Riprova tra poco.")
    except requests.RequestException:
        return _r("attenzione", "Non raggiungo Telegram.", "Controlla la connessione a internet del server.")
    return _r("ok", "Il bot Telegram risponde.")


def c_discord(core) -> dict:
    if not core.cfg.get_path("discord.attivo", False):
        return _r("spento", "Discord è spento.", "Impostazioni → Canali → Discord, se lo vuoi.")
    bot = getattr(core, "discord", None)
    if bot is None or getattr(bot, "_client", None) is None:
        return _r("attenzione", "Discord è acceso ma il bot non è collegato.", "Controlla il token in Impostazioni → Canali → Discord (dopo un rifiuto aspetta 10 minuti).")
    return _r("ok", "Il bot Discord è collegato.")


def c_nas(core) -> dict:
    from alisai.tools import REGISTRY
    nas = REGISTRY.context.get("nas")
    if nas is None:
        return _r("spento", "L'indice del NAS non è attivo.")
    s = dict(nas.stato)
    if s.get("fase") == "errore":
        return _r("errore", "L'indice del NAS non si aggiorna.", "Controlla che la condivisione del NAS sia attiva su Unraid.")
    if not s.get("file"):
        return _r("attenzione", "L'indice del NAS è ancora vuoto.", "Si riempie da solo dopo l'avvio; se resta vuoto controlla la condivisione su Unraid.")
    if s.get("ultimo") and time.time() - s["ultimo"] > 36 * 3600:
        return _r("attenzione", "L'indice del NAS non si aggiorna da più di un giorno.", "Riavvia AlisAI.")
    return _r("ok", f"Indice del NAS aggiornato ({s['file']} file).")


def c_ha(core) -> dict:
    try:
        from alisai.tools.casa import _ha
        url, h = _ha()
    except Exception:  # noqa: BLE001
        return _r("spento", "Home Assistant non è configurato.", "Impostazioni → Casa.")
    try:
        r = requests.get(f"{url}/api/", headers=h, timeout=4)
    except requests.RequestException:
        return _r("errore", "Home Assistant non risponde.", "Controlla su Unraid che la VM Home Assistant sia accesa.")
    if r.status_code == 401:
        return _r("errore", "Home Assistant rifiuta il token.", "Crea un nuovo token in Home Assistant e aggiornalo in Impostazioni → Casa.")
    return _r("ok", "Home Assistant risponde.") if r.ok else _r("attenzione", "Home Assistant ha risposto con un errore.", "Riprova tra poco.")


def c_n8n(core) -> dict:
    url = str(core.cfg.get_path("n8n.url", "") or "")
    if not url:
        return _r("spento", "n8n non è collegato.")
    try:
        requests.get(url, timeout=3)
    except requests.RequestException:
        return _r("attenzione", "n8n non risponde.", "Avvia n8n su Unraid (server/N8N.md).")
    return _r("ok", "n8n risponde.")


def c_sentinelle(core) -> dict:
    s = core.sentinelle
    if s is None:
        return _r("attenzione", "Le sentinelle si stanno avviando.", "Riprova tra un minuto.")
    q = s.quadro()
    if not q["attive"]:
        return _r("spento", "Le sentinelle sono spente.")
    male = [f["nome"] for f in q["fonti"] if f["attiva"] and f["automatica"] and str(f["esito"]).lower().startswith("errore")]
    if male:
        return _r("attenzione", "Non riesce: " + ", ".join(male) + ".", "Pagina FLUSSI → «PROVA ORA» sulla sentinella per vedere il motivo.")
    return _r("ok", "Le sentinelle lavorano.")


def c_disco(core) -> dict:
    try:
        u = shutil.disk_usage(DATA)
    except OSError:
        return _r("attenzione", "Non riesco a leggere lo spazio del disco.")
    perc, gb = 100 * u.free / u.total, u.free / 2**30
    if perc < 5 or gb < 2:
        return _r("errore", f"Disco quasi pieno: restano {gb:.0f} GB.", "Libera spazio (vecchi modelli Ollama, download, log) prima che AlisAI non riesca più a salvare.")
    if perc < 15 or gb < 10:
        return _r("attenzione", f"Poco spazio: restano {gb:.0f} GB.", "Ripulisci i modelli Ollama che non usi.")
    return _r("ok", f"Spazio sufficiente ({gb:.0f} GB liberi).")


def c_voce(core) -> dict:
    if core.voice is None:
        return _r("attenzione", "La voce si sta ancora caricando.", "Aspetta un minuto dopo l'avvio.")
    clone = (DATA / "voce_clone" / "riferimento.wav").exists() and (DATA / "clone_venv").exists()
    return _r("ok", "Voce pronta" + (" (voce clonata disponibile)." if clone else "."))


# id, nome, funzione, remoto (non nei controlli automatici in sottofondo), lento (cache lunga)
CONTROLLI = [
    ("server", "Server AlisAI", c_server, False, False),
    ("pc", "PC collegato", c_pc, False, False),
    ("ollama_pc", "Motore IA sul PC", c_ollama_pc, False, False),
    ("ollama_server", "Motore IA del server", c_ollama_server, False, False),
    ("ollama_xeon", "Motore IA Xeon", c_ollama_xeon, False, False),
    ("claude", "Claude (abbonamento)", c_claude, True, True),
    ("telegram", "Telegram", c_telegram, True, False),
    ("discord", "Discord", c_discord, False, False),
    ("nas", "Indice del NAS", c_nas, False, False),
    ("ha", "Home Assistant", c_ha, False, False),
    ("n8n", "n8n", c_n8n, False, False),
    ("sentinelle", "Sentinelle", c_sentinelle, False, False),
    ("disco", "Spazio su disco", c_disco, False, False),
    ("voce", "Voce e clone", c_voce, False, False),
]
_PER_ID = {c[0]: c for c in CONTROLLI}


def _esegui(core, cid: str) -> dict:
    _, nome, fn, _, _ = _PER_ID[cid]
    try:
        r = fn(core)
    except Exception as ex:  # noqa: BLE001
        log.debug("controllo %s", cid, exc_info=True)
        r = _r("attenzione", "Non sono riuscita a controllare.", "Riprova.")
        r["tec"] = diario.pulisci(f"{type(ex).__name__}: {ex}")[:160]
    r.update(id=cid, nome=nome, t=time.time())
    r["motivo"] = diario.pulisci(r["motivo"])
    return r


def _annota(r: dict):
    """Nel diario entra solo il CAMBIAMENTO di stato (un componente che si rompe o che torna a posto)."""
    prima = _prima.get(r["id"])
    _prima[r["id"]] = r["stato"]
    if prima == r["stato"] or (prima is None and r["stato"] not in ("attenzione", "errore")):
        return
    if r["stato"] in ("attenzione", "errore"):
        diario.registra(_COMP.get(r["id"], "Server"), "errore" if r["stato"] == "errore" else "attenzione", r["nome"] + ": " + r["motivo"],
                        "Controllo automatico di salute.", r["rimedio"], chiave="salute|" + r["id"] + "|" + r["stato"],
                        tipo=f"salute.{r['id']}.{r['stato']}", noto=True)
    elif r["stato"] == "ok" and prima in ("attenzione", "errore"):
        diario.registra(_COMP.get(r["id"], "Server"), "info", r["nome"] + ": tornato a funzionare.", chiave="salute|" + r["id"] + "|ok|" + str(int(time.time())),
                        tipo=f"salute.{r['id']}.ok", noto=True)


_COMP = {"server": "Server", "pc": "Client PC", "ollama_pc": "Ollama PC", "ollama_server": "Ollama server", "ollama_xeon": "Ollama Xeon",
         "claude": "Claude", "telegram": "Telegram", "discord": "Discord", "nas": "NAS", "ha": "Home Assistant", "n8n": "n8n",
         "sentinelle": "Sentinelle", "disco": "Server", "voce": "Voce"}


def stato(core, solo: str = "", forza: bool = False, sottofondo: bool = False) -> list[dict]:
    """Semafori di tutti i componenti (o di uno solo). Riusa la cache di 20 s; `forza` la salta («Riprova»)."""
    ids = [solo] if solo in _PER_ID else [c[0] for c in CONTROLLI]
    ora = time.time()
    da_fare = []
    for cid in ids:
        _, _, _, remoto, lento = _PER_ID[cid]
        c = _cache.get(cid)
        scade = CACHE_LUNGA_S if lento else CACHE_S
        if c and not forza and ora - c["t"] < scade:
            continue
        if sottofondo and remoto and c:   # in sottofondo niente chiamate verso internet: vale l'ultimo esito
            continue
        da_fare.append(cid)
    if da_fare:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for r in ex.map(lambda i: _esegui(core, i), da_fare):
                with _lock:
                    _cache[r["id"]] = r
                    _annota(r)
    return [dict(_cache[i]) for i in ids if i in _cache]


# ---- risorse ed esiti: campi scelti uno a uno, mai un file copiato intero ------------------------------------------
def _spazio() -> dict | None:
    try:
        u = shutil.disk_usage(DATA)
    except OSError:
        return None
    return {"totale_gb": round(u.total / 2**30, 1), "libero_gb": round(u.free / 2**30, 1), "libero_perc": round(100 * u.free / u.total)}


_RX_GPU = re.compile(r"(?:NVIDIA|GeForce|Quadro|Tesla|AMD|Radeon|Intel|Arc)\b[\w .+-]{0,36}")


def _scheda(o: dict, dove: str) -> dict | None:
    """Una scheda video: solo nome e numeri. None se non c'è niente da mostrare."""
    if not isinstance(o, dict) or not o.get("gpu"):
        return None
    nome = str(o["gpu"])

    def n(chiave):
        v = o.get(chiave)
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    return {"dove": dove, "nome": nome if _RX_GPU.fullmatch(nome) else "Scheda video", "uso_perc": n("uso_totale") if n("uso_totale") is not None else n("uso"),
            "vram_usata_mb": n("vram_usata"), "vram_tot_mb": n("vram_tot"), "temp_c": n("temp")}


def _gpu_locale(core) -> dict:
    """Riusa la lettura delle telemetrie se è recente; altrimenti nvidia-smi, solo se c'è, senza aprire finestre."""
    if time.time() - getattr(core, "_srv_gpu_ts", 0) < 60 and getattr(core, "_srv_gpu", None):
        return core._srv_gpu
    if not shutil.which("nvidia-smi"):
        return {}
    from alisai.agente_gpu import NVSMI_CAMPI, leggi_nvsmi
    out = subprocess.run(["nvidia-smi", f"--query-gpu={NVSMI_CAMPI}", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4,
                         creationflags=0x08000000 if os.name == "nt" else 0).stdout
    return leggi_nvsmi(out) if out.strip() else {}


def _gpu(core) -> list[dict]:
    """Schede video viste da AlisAI: lista vuota se non ce ne sono o se non si possono leggere (mai un errore)."""
    if core is None or (getattr(core, "standalone", False) and getattr(core, "sonno", False)):   # dorme: niente letture dell'hardware
        return []
    schede = []
    try:
        schede.append(_scheda(_gpu_locale(core), "questo computer"))
    except Exception:  # noqa: BLE001
        log.debug("gpu locale", exc_info=True)
    try:
        pc = None if getattr(core, "standalone", False) else core.pc_client()
        if pc is not None:
            schede.append(_scheda(dict(getattr(pc, "ollama", None) or {}), "pc collegato"))
    except Exception:  # noqa: BLE001
        log.debug("gpu pc", exc_info=True)
    return [s for s in schede if s]


_risorse = {"t": 0.0, "d": None}


def risorse(core) -> dict:
    """RAM, spazio e GPU. Vale la cache di 20 s; si legge solo quando qualcuno lo chiede, mai in sottofondo."""
    if _risorse["d"] is None or time.time() - _risorse["t"] >= CACHE_S:
        _risorse.update(t=time.time(), d={"ram": _ram(), "spazio": _spazio(), "gpu": _gpu(core)})
    return _risorse["d"]


def _intero(v) -> int | None:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _esito_palestra() -> dict | None:
    from alisai import palestra
    corse = palestra.carica(True).get("corse") or []
    if not corse or not isinstance(corse[-1], dict):
        return None
    c = corse[-1]
    falliti = [str(f.get("id")) for f in (c.get("falliti") or []) if isinstance(f, dict)]
    casi = {x["id"] for x in palestra.CASI}
    return {"t": _intero(c.get("t")), "passate": _intero(c.get("passate")), "totale": _intero(c.get("totale")), "completa": bool(c.get("completa")),
            "durata_s": _intero(c.get("durata_s")), "falliti": [f for f in falliti if f in casi or re.fullmatch(r"err-[0-9a-f]{6}", f)][:40]}   # MAI la risposta: solo id delle prove del programma o generati


_RX_NOTTE_PALESTRA = re.compile(r"Palestra:\s*(\d+)/(\d+)")


def _esito_notte() -> dict | None:
    """Dal rapporto della Notte si prendono solo i numeri: il testo può contenere appunti e nomi."""
    from alisai import notte
    d = notte._leggi()
    if not d:
        return None
    ultimo = str(d.get("ultimo") or "")
    out = {"ultimo": ultimo if re.fullmatch(r"\d{4}-\d\d-\d\d", ultimo) else "", "t": _intero(d.get("t")), "palestra": None, "rebrain": None}
    testo = str(d.get("testo") or "")
    m = _RX_NOTTE_PALESTRA.search(testo)
    if m:
        out["palestra"] = {"passate": int(m[1]), "totale": int(m[2])}
    riga = next((r for r in testo.splitlines() if "Rebrain:" in r), "")
    if riga:
        def numero(*rxs):   # formato nuovo del rapporto (righe «Imparato da sola (3)») e vecchio (una riga sola)
            for rx in rxs:
                x = re.search(rx, testo)
                if x:
                    return int(x[1])
            return 0
        out["rebrain"] = {"applicate": numero(r"Imparato da sola \((\d+)\)", r"applicate da sola (\d+)"),
                          "scartate": numero(r"Scartate da sola \((\d+)\)", r"scartate (\d+)"),
                          "da_decidere": numero(r"Aspettano te: (\d+)", r"(\d+) da decidere")}
    return out


def esiti() -> dict:
    """Ultimo esito di Palestra e Notte; None dove non hanno ancora girato."""
    out = {}
    for nome, fn in (("palestra", _esito_palestra), ("notte", _esito_notte)):
        try:
            out[nome] = fn()
        except Exception:  # noqa: BLE001
            log.debug("esito %s", nome, exc_info=True)
            out[nome] = None
    return out


def diagnostica(core) -> dict:
    """Il blocco che può entrare in una segnalazione: formato stabile, solo numeri, codici fissi e id."""
    return {"v": 1, "risorse": risorse(core), "esiti": esiti(), "conteggi": diario.conteggi()}


def ciclo(core):
    """Controllo periodico in sottofondo: così il diario si accorge da solo di un componente che si ferma."""
    while not core.stop.wait(300):
        try:
            stato(core, sottofondo=True)
        except Exception:  # noqa: BLE001
            log.debug("ciclo salute", exc_info=True)


def per_comando(core) -> str:
    righe = []
    for s in stato(core):
        icona = diario.ICONE.get(s["stato"], "?")
        if s["stato"] == "spento":
            continue
        righe.append(f"{icona} {s['nome']}" + ("" if s["stato"] == "ok" else f" — {s['motivo']} {s['rimedio']}"))
    ok = sum(1 for s in stato(core) if s["stato"] == "ok")
    return f"Stato di AlisAI ({ok} componenti a posto):\n" + "\n".join(righe)
