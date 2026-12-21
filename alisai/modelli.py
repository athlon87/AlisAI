"""Impostazioni → Modelli: gestire i modelli Ollama delle tre unità (PC con la 4070 Ti, 1050 Ti del server, Xeon CPU) senza saper nulla di Ollama.

Elenco e installazione dei modelli, cursori spiegati (velocità↔intelligenza, contesto, ragionamento, temperatura, tempo in memoria,
accelerazione, strumenti), profili pronti e personali, ruoli (a cosa serve ogni modello) e prova di velocità. Tutto in locale.
Le scelte finiscono in dati/config_utente.yaml (come le altre impostazioni) e valgono subito, senza riavvio."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from alisai import ollama_locale as ol
from alisai.config import DATA

log = logging.getLogger("modelli")
_lock = threading.Lock()
FILE = DATA / "modelli.json"          # profili dell'utente e ultime misure di velocità

# ---------------------------------------------------------------- catalogo dei modelli consigliati (dimensioni approssimative)
CATALOGO = [
    {"nome": "qwen3:1.7b", "gb": 1.4, "tipo": "veloce", "nota": "Piccolissimo: risponde in un lampo anche sulla CPU, ma capisce poco. Per comandi semplici."},
    {"nome": "qwen3:4b-instruct", "gb": 2.5, "tipo": "veloce", "nota": "Veloce e preciso con gli strumenti, non ragiona a voce alta. Ideale per la 1050 Ti e per lo Xeon."},
    {"nome": "llama3.2:3b", "gb": 2.0, "tipo": "veloce", "nota": "Leggero e scorrevole nella conversazione; con gli strumenti è meno sicuro di Qwen."},
    {"nome": "qwen3:8b", "gb": 5.2, "tipo": "intelligente", "nota": "Buon equilibrio: ragiona, usa bene gli strumenti. Perfetto per la 4070 Ti."},
    {"nome": "qwen3:8b-q4_K_M", "gb": 5.0, "tipo": "intelligente", "nota": "Lo stesso modello compresso in modo esplicito (Q4): leggermente più piccolo e veloce, qualità quasi uguale."},
    {"nome": "qwen3:14b", "gb": 9.3, "tipo": "intelligente", "ruolo": "ragionamento", "consigliato": True,
     "nota": "La scelta migliore per la 4070 Ti (12 GB): ragiona a fondo e usa bene gli strumenti. Sta tutto nella scheda, con poco contesto libero (tienilo a 8-16k)."},
    # --- per grafica integrata e PC modesti (CPU / iGPU, 8-16 GB di RAM)
    {"nome": "qwen3:0.6b", "gb": 0.5, "tipo": "veloce", "nota": "Minuscolo: gira ovunque, anche su un portatile con grafica integrata. Solo comandi semplicissimi."},
    {"nome": "llama3.2:1b", "gb": 1.3, "tipo": "veloce", "nota": "Leggerissimo per chiacchiere brevi su PC con grafica integrata. Con gli strumenti è poco affidabile."},
    {"nome": "smollm2:1.7b", "gb": 1.8, "tipo": "veloce", "nota": "Piccolo e scattante per PC senza scheda video dedicata; buono per risposte semplici."},
    {"nome": "qwen3:4b", "gb": 2.6, "tipo": "veloce", "nota": "Ragiona e usa gli strumenti con 8 GB di RAM anche senza scheda dedicata (grafica integrata o CPU): il miglior compromesso piccolo."},
    {"nome": "phi4-mini", "gb": 2.5, "tipo": "veloce", "nota": "Microsoft, 3,8B: ottimo in logica e strumenti per le sue dimensioni; va bene su CPU e iGPU."},
    {"nome": "granite3.3:2b", "gb": 1.5, "tipo": "veloce", "nota": "IBM, 2B: pensato per strumenti e uso aziendale, leggero su CPU."},
    # --- fascia media (schede da 6-8 GB e PC con 16 GB di RAM)
    {"nome": "llama3.1:8b", "gb": 4.9, "tipo": "intelligente", "nota": "Meta, 8B: conversazione molto naturale e strumenti decenti. Per schede da 6-8 GB."},
    {"nome": "deepseek-r1:8b", "gb": 5.2, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Ragiona a fondo (matematica, logica) ma è più lento a rispondere; poco adatto ai comandi rapidi."},
    {"nome": "granite3.3:8b", "gb": 4.9, "tipo": "intelligente", "nota": "IBM, 8B: sobrio e affidabile con gli strumenti."},
    {"nome": "qwen2.5-coder:7b", "gb": 4.7, "tipo": "intelligente", "nota": "Specializzato nel codice: ottimo per il modo Programmatore su schede da 6-8 GB."},
    # --- schede da 12-16 GB (4070 Ti, 5080, Tesla V100 16 GB…)
    {"nome": "qwen3:30b", "gb": 19.0, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Per schede da 24 GB (3090, 4090): 30B parametri ma ne attiva solo 3 alla volta, quindi è veloce come un modello piccolo."},
    {"nome": "qwen3:32b", "gb": 20.0, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Per schede da 24-32 GB (5090, V100 32 GB): il più capace tra i Qwen3, ottimo per codice e analisi lunghe."},
    # --- PROVATI con gli strumenti di Alisa (dicembre 2026, scheda da 16 GB): 28 comandi di casa, 53 prove di Palestra, ragionamento, codice, visione
    {"nome": "gemma4:12b", "gb": 8.0, "tipo": "intelligente", "consigliato": True,
     "nota": "PROVATO, il migliore per l'uso di tutti i giorni: 28 comandi su 28, 53 prove su 53, vede le immagini, circa 3 secondi a risposta. Occupa circa 10 GB di scheda: per schede da 12-16 GB."},
    {"nome": "gemma4:12b-it-qat", "gb": 7.2, "tipo": "intelligente",
     "nota": "PROVATO: quasi come gemma4:12b (26 comandi su 28, 52 prove su 53) con 1 GB in meno di scheda, un po' più lento a scrivere. Per schede da 10-12 GB."},
    {"nome": "gpt-oss:20b", "gb": 13.0, "tipo": "intelligente", "ruolo": "ragionamento",
     "nota": "PROVATO: fortissimo con gli strumenti (27 su 28) e nel ragionamento, il più veloce a scrivere tra i grandi. Non vede le immagini. Occupa 13 GB: sta intero solo in una scheda da 16 GB."},
    {"nome": "mimo-v2.6:9b-q4_K_M", "gb": 6.6, "tipo": "intelligente",
     "nota": "PROVATO: preciso con gli strumenti (27 su 28) e vede le immagini, ma risponde in circa 5 secondi. Occupa circa 7 GB di scheda."},
    {"nome": "granite4.2:8b", "gb": 5.3, "tipo": "intelligente",
     "nota": "PROVATO: sobrio e preciso con i comandi di casa (26 su 28) in 7,5 GB di scheda. Non vede le immagini ed è più debole nelle prove di Palestra (41 su 53)."},
    {"nome": "qwen3.5:4b", "gb": 3.3, "tipo": "veloce",
     "nota": "PROVATO, il miglior piccolo: 26 comandi su 28 dopo un secondo tentativo, vede le immagini, meno di 2 secondi a risposta. Occupa 4,5 GB: per schede da 6 GB."},
    {"nome": "qwen3.5:4b-mtp-q4_K_M", "gb": 4.1, "tipo": "veloce",
     "nota": "PROVATO: come qwen3.5:4b ma un po' più veloce a scrivere; occupa 1 GB in più."},
    {"nome": "lfm3:1.7b", "gb": 1.1, "tipo": "veloce",
     "nota": "PROVATO, piccolissimo: 26 comandi su 28 in meno di un secondo e meno di 2 GB di scheda. Non vede le immagini e nel codice è debole: per PC modesti e comandi di casa."},
    {"nome": "nemotron-3.5-bolt:e4b", "gb": 7.9, "tipo": "veloce",
     "nota": "PROVATO: veloce (1,5 secondi) e buono in ragionamento e visione, ma con i comandi di casa sbaglia più spesso (21 su 28). Meglio per le chiacchiere che per la domotica."},
    # --- provati e SCONSIGLIATI per la casa: a volte dicono «fatto» senza aver eseguito il comando
    {"nome": "qwen3.5:9b", "gb": 6.6, "tipo": "intelligente", "nota": "PROVATO, sconsigliato per la casa: in 4 comandi su 28 ha detto «fatto» senza eseguire. Va bene solo per conversazione e immagini."},
    {"nome": "gemma4:e4b-it-qat", "gb": 6.1, "tipo": "veloce", "nota": "PROVATO, sconsigliato per la casa: molto veloce ma esegue solo metà dei comandi e a volte dice «fatto» senza eseguire."},
    # --- più grandi di 16 GB: non provati qui
    {"nome": "qwen3.5:27b", "gb": 17.0, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Alibaba: per schede da 24 GB, strumenti e visione. Non provato con gli strumenti di Alisa."},
    {"nome": "gemma4:26b", "gb": 18.0, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Google: per schede da 24 GB, strumenti e visione. La versione compressa provata su 16 GB non ha reso più di gemma4:12b."},
    {"nome": "phi4", "gb": 9.1, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Microsoft, 14B: forte nel ragionamento e nel codice; sta in una scheda da 12-16 GB."},
    {"nome": "deepseek-r1:14b", "gb": 9.0, "tipo": "intelligente", "ruolo": "ragionamento", "nota": "Ragionamento profondo a 14B: ideale su 16 GB (V100, 5080) per analisi lunghe; più lento nelle risposte."},
    {"nome": "qwen2.5-coder:14b", "gb": 9.0, "tipo": "intelligente", "nota": "Il migliore per il codice che entra in 16 GB: per il modo Programmatore su V100 e 5080."},
    {"nome": "mistral-nemo", "gb": 7.1, "tipo": "intelligente", "nota": "Mistral AI (Francia), 12B: scrittura molto fluida in italiano, contesto lungo; per 12-16 GB."},
    {"nome": "mistral-small3.2", "gb": 15.0, "tipo": "intelligente", "nota": "24B: molto capace, occupa quasi tutta una scheda da 16 GB (V100, 5080) con poco contesto libero; tienilo a 4-8k."},
    {"nome": "gemma3:4b", "gb": 3.3, "tipo": "visione", "nota": "Guarda le foto e descrive ciò che vede (già in uso sullo Xeon). Non adatto agli strumenti."},
    {"nome": "gemma3:12b", "gb": 8.1, "tipo": "visione", "nota": "Visione molto più precisa e lettura del testo nelle foto: per la 4070 Ti."},
    {"nome": "qwen2.5vl:7b", "gb": 6.0, "tipo": "visione", "nota": "Visione ottima su documenti, scontrini e schermate."},
]
ORIGINI = (("qwen", "Alibaba (Cina)"), ("llama", "Meta (USA)"), ("gemma", "Google (USA)"), ("gpt-oss", "OpenAI (USA)"),
           ("deepseek", "DeepSeek (Cina)"), ("mistral", "Mistral AI (Francia)"), ("magistral", "Mistral AI (Francia)"),
           ("phi", "Microsoft (USA)"), ("granite", "IBM (USA)"), ("smollm", "Hugging Face (USA/Francia)"), ("lfm", "Liquid AI (USA)"), ("nemotron", "NVIDIA (USA)"), ("mimo", "Xiaomi (Cina)"), ("llava", "comunità open source"), ("minicpm", "OpenBMB (Cina)"))


def origine(modello: str) -> str:
    """Chi ha creato il modello (i pesi girano comunque in locale, ma la provenienza conta per chi vuole prudenza)."""
    m = (modello or "").lower()
    return next((o for k, o in ORIGINI if m.startswith(k)), "origine non nota")


for _m_ in CATALOGO:
    _m_["origine"] = origine(_m_["nome"])

NON_CHAT = re.compile(r"embed|nomic|bge|minilm|llava|moondream|minicpm|vl[:\-]|gemma(?!4)|whisper|rerank", re.I)   # modelli che non servono per la chat con strumenti
SOLO_VISIONE = re.compile(r"gemma(?!4)|llava|moondream|minicpm|vl[:\-]|qwen2\.5vl|llama3\.2-vision|mistral-small3", re.I)
THINK = re.compile(r"^(qwen3(?!.*instruct)|deepseek-r1|qwq|gpt-oss|magistral)", re.I)

BANDE = {"5090": 1792, "5080": 960, "5070 ti": 896, "5070": 672, "v100": 900, "4090": 1008, "4080": 716, "4070 ti super": 672, "4070 ti": 504, "4070": 504, "4060 ti": 288, "4060": 272, "3090": 936, "3080": 760,
         "3070": 448, "3060": 360, "2080": 448, "2070": 448, "2060": 336, "1660": 192, "1650": 128, "1060": 192, "1050 ti": 112, "1050": 112}

PROFILI = {
    "VELOCE": {"qualita": 1, "contesto": 4096, "ragionamento": "mai", "temperatura": 0.3, "keep_alive": "5m", "accelerazione": "auto", "max_strumenti": 8,
               "info": "Risposte rapide: modello leggero, niente ragionamento, pochi strumenti."},
    "BILANCIATO": {"qualita": 2, "contesto": 8192, "ragionamento": "auto", "temperatura": 0.4, "keep_alive": "3m", "accelerazione": "auto", "max_strumenti": 0,
                   "info": "Il compromesso di tutti i giorni: ragiona solo quando serve."},
    "INTELLIGENTE": {"qualita": 4, "contesto": 16384, "ragionamento": "sempre", "temperatura": 0.6, "keep_alive": "10m", "accelerazione": "gpu", "max_strumenti": 0,
                     "info": "Il modello più grande che sta nella scheda, sempre con ragionamento: più lento, più bravo."},
    "RISPARMIO": {"qualita": 1, "contesto": 4096, "ragionamento": "mai", "temperatura": 0.3, "keep_alive": "1m", "accelerazione": "cpu", "max_strumenti": 6,
                  "info": "Lascia libere le schede video (giochi, streaming) e consuma poco: tutto sul processore, più lento."},
}
CURSORI = {"qualita": 2, "contesto": 8192, "ragionamento": "auto", "temperatura": 0.4, "keep_alive": "3m", "accelerazione": "auto", "max_strumenti": 0}
KEEP = ["1m", "3m", "5m", "10m", "30m", "60m", "-1"]
ACCEL = ["auto", "gpu", "cpu", "misto"]

RUOLI = [
    {"id": "veloce", "nome": "Risposte veloci", "nota": "Chat e comandi di tutti i giorni (casa, ora, ricordi).", "unita": ["server", "cpu", "tutte"]},
    {"id": "ragionamento", "nome": "Ragionamento", "nota": "Domande difficili: gira sul PC, sulla scheda più potente.", "unita": ["pc"]},
    {"id": "visione", "nome": "Visione foto", "nota": "Descrive le foto che mandi (resta tutto in casa).", "unita": ["cpu", "server"]},
    {"id": "mente", "nome": "Apprendimento (Mente)", "nota": "Impara in silenzio da quello che dici.", "unita": ["cpu", "server"]},
    {"id": "rebrain", "nome": "Rebrain", "nota": "La sessione di auto-miglioramento: studia ricordi e propone cambi.", "unita": ["cpu", "server"]},
    {"id": "discord", "nome": "Voce di Discord", "nota": "Risposte nelle stanze vocali.", "unita": ["auto"], "collegato": False},
]


# ---------------------------------------------------------------- config e file dati
def _cfg(core, chiave, default=None):
    return core.cfg.get_path(chiave, default)


def _scrivi(core, valori: dict):
    """Scrive chiavi puntate (a.b.c) in config_utente.yaml e nella configurazione viva."""
    from alisai.impostazioni import _set
    with _lock:
        f = DATA / "config_utente.yaml"
        d = (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None) or {}
        for k, v in valori.items():
            _set(d, k, v)
            _set(core.cfg, k, v)
        f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _dati() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _salva_dati(d: dict):
    with _lock:
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def supporta_think(modello: str) -> bool:
    return bool(THINK.match(modello or ""))


def adatto_chat(modello: str) -> bool:
    return not NON_CHAT.search(modello or "")


# ---------------------------------------------------------------- unità di calcolo
def unita(core) -> list[dict]:
    pc = core.pc_client()
    o = (pc.ollama or {}) if pc else {}
    gpu = str(o.get("gpu") or "").replace("NVIDIA GeForce ", "")
    nome_pc = f"PC di {_cfg(core, 'nome_utente', '') or 'casa'}" + (f" ({gpu})" if gpu else "")
    vram_pc = round((o.get("vram_tot") or 0) / 1024, 1) or float(_cfg(core, "modelli.vram_pc_gb", 12))
    return [
        {"id": "pc", "nome": nome_pc, "url": None, "online": bool(pc), "gpu": gpu, "vram_gb": vram_pc, "banda": _banda(gpu or "4070 ti"), "cpu": False,
         "occupato": bool(o.get("occupato"))},
        {"id": "server", "nome": core.server_ollama.label or "Server", "url": core.server_ollama.url, "online": True, "gpu": str(_cfg(core, "modelli.gpu_server", "") or core.server_ollama.label or "1050 Ti"),
         "vram_gb": vram_server(core.cfg), "banda": _banda(core.server_ollama.label or "1050 ti"), "cpu": False},
        {"id": "cpu", "nome": "Xeon CPU del server", "url": core.cpu_ollama.url, "online": True, "gpu": "", "vram_gb": 0.0,
         "banda": float(_cfg(core, "modelli.banda_cpu", 40)), "cpu": True},
    ]


VRAM_NOTA = {"5090": 32, "5080": 16, "5070 ti": 16, "5070": 12, "4090": 24, "4080": 16, "4070 ti super": 16, "4070 ti": 12, "4070": 12, "4060 ti": 16, "4060": 8,
             "3090": 24, "3080": 10, "3070": 8, "3060": 12, "2080": 8, "v100": 16, "a100": 40, "p40": 24, "t4": 16, "1080 ti": 11, "1080": 8, "1070": 8,
             "1060": 6, "1050 ti": 4, "1050": 2}


def vram_da_nome(nome: str) -> float:
    """VRAM tipica di una scheda dal suo nome (0 se non la conosco)."""
    g = (nome or "").lower()
    return float(next((VRAM_NOTA[k] for k in sorted(VRAM_NOTA, key=len, reverse=True) if k in g), 0))


def vram_server(cfg) -> float:
    """VRAM della scheda del server: quella scritta nelle impostazioni, altrimenti dedotta dal nome, altrimenti 4 GB."""
    v = cfg.get_path("modelli.vram_server_gb", None)
    try:
        if v not in (None, "", 0):
            return float(v)
    except (TypeError, ValueError):
        pass
    b = cfg.get("cervello", {}) or {}
    return vram_da_nome(str(cfg.get_path("modelli.gpu_server", "") or "") + " " + str(b.get("etichetta_locale", ""))) or 4.0


def _banda(gpu: str) -> float:
    g = gpu.lower()
    for k in sorted(BANDE, key=len, reverse=True):
        if k in g:
            return float(BANDE[k])
    return 200.0


def _u(core, uid: str) -> dict:
    u = next((x for x in unita(core) if x["id"] == uid), None)
    if not u:
        raise ValueError(f"unità sconosciuta: {uid}")
    return u


def chiama(core, u: dict, nome: str, p: dict | None = None, timeout: int = 20):
    """Operazione Ollama sull'unità: dirette per il server, tramite il client per il PC."""
    if u["id"] == "pc":
        pc = core.pc_client()
        if pc is None:
            raise RuntimeError("Il PC è spento o AlisAI non è aperta sul PC.")
        try:
            return core.rpc(pc, "ollama_op", {"op": nome, "p": p or {}}, timeout=timeout)
        except RuntimeError as ex:
            if "sconosciuto" in str(ex) or "non supportato" in str(ex):
                raise RuntimeError("Il programma sul PC è vecchio: riavvialo (o rilancia l'installazione) per gestire qui i suoi modelli.") from ex
            raise
    return ol.op(u["url"], nome, p)


def modello_attuale(core, uid: str) -> str:
    if uid == "pc":
        pc = core.pc_client()
        return str(_cfg(core, "cervello.ollama_pc_modello", "") or ((pc.ollama or {}).get("model") if pc else "") or "")
    return (core.server_ollama if uid == "server" else core.cpu_ollama).model


# ---------------------------------------------------------------- ruoli
def ruoli_correnti(core) -> dict:
    g = lambda k, d="": _cfg(core, k, d) or d  # noqa: E731
    visione_url = str(g("cervello.visione_url", ""))
    u_vis = "server" if visione_url and visione_url.rstrip("/") == core.server_ollama.url else "cpu"
    out = {
        "veloce": {"modello": core.server_ollama.model, "unita": "tutte" if core.cpu_ollama.model == core.server_ollama.model else "server"},
        "ragionamento": {"modello": modello_attuale(core, "pc"), "unita": "pc"},
        "visione": {"modello": str(g("cervello.visione_modello", "")) or core.server_ollama.model, "unita": u_vis if g("cervello.visione_modello", "") else "server"},
        "mente": {"modello": str(g("modelli.ruoli.mente.modello", "")) or core.server_ollama.model, "unita": str(g("modelli.ruoli.mente.unita", "server"))},
        "rebrain": {"modello": str(g("modelli.ruoli.rebrain.modello", "")) or str(g("rebrain.modello", "")) or core.server_ollama.model,
                    "unita": str(g("modelli.ruoli.rebrain.unita", "server"))},
        "discord": {"modello": str(g("modelli.ruoli.discord.modello", "")), "unita": "auto"},
    }
    return out


def assegna_ruolo(core, ruolo: str, modello: str, uid: str) -> dict:
    r = next((x for x in RUOLI if x["id"] == ruolo), None)
    if not r:
        raise ValueError("ruolo sconosciuto")
    modello = modello.strip()
    if ruolo == "discord" and not modello:
        _scrivi(core, {"modelli.ruoli.discord.modello": ""})
        return {"ok": True, "msg": "Discord userà il modello della scheda scelta in quel momento."}
    if uid not in r["unita"]:
        uid = r["unita"][0]
    mess = []
    controlli = ["server", "cpu"] if uid == "tutte" else [uid] if uid in ("pc", "server", "cpu") else []
    for cu in controlli:
        presenti = {m["nome"] for m in chiama(core, _u(core, cu), "tags")["modelli"]}
        if modello not in presenti:
            if uid == "tutte" and cu == "cpu":
                mess.append(f"{modello} non è sullo Xeon: lì resta {core.cpu_ollama.model}")
                continue
            raise ValueError(f"{modello} non è installato su «{_u(core, cu)['nome']}»: scaricalo prima.")
    v: dict = {}
    mode = (_cfg(core, "modelli.cursori.ragionamento", "auto") or "auto")
    pensa = mode != "mai" and supporta_think(modello)
    if ruolo == "veloce":
        if uid in ("server", "tutte"):
            core.server_ollama.model, core.server_ollama.think = modello, pensa
            v.update({"cervello.ollama_server_modello": modello, "cervello.ollama_server_ragionamento": pensa})
        if uid == "cpu" or (uid == "tutte" and not mess):
            core.cpu_ollama.model = modello
            v["cervello.ollama_cpu_modello"] = modello
    elif ruolo == "ragionamento":
        v.update({"cervello.ollama_pc_modello": modello, "cervello.ollama_pc_ragionamento": pensa})
    elif ruolo == "visione":
        v.update({"cervello.visione_modello": modello, "cervello.visione_url": (core.server_ollama if uid == "server" else core.cpu_ollama).url})
    elif ruolo == "rebrain":
        v.update({"rebrain.modello": modello, "modelli.ruoli.rebrain.modello": modello, "modelli.ruoli.rebrain.unita": uid})
    elif ruolo == "mente":
        v.update({"modelli.ruoli.mente.modello": modello, "modelli.ruoli.mente.unita": uid})
    elif ruolo == "discord":
        v["modelli.ruoli.discord.modello"] = modello
    _scrivi(core, v)
    try:
        core.brain.on_change()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "msg": f"«{r['nome']}» ora usa {modello}." + ((" " + "; ".join(mess)) if mess else "")}


def usi(core) -> dict:
    """{unità: {modello: [nomi dei ruoli]}} per mostrare dove ogni modello è in uso."""
    out: dict = {"pc": {}, "server": {}, "cpu": {}}
    nome = {r["id"]: r["nome"] for r in RUOLI}
    rc = ruoli_correnti(core)

    def metti(uid, mod, ruolo):
        if mod:
            out[uid].setdefault(mod, []).append(nome[ruolo])
    metti("server", core.server_ollama.model, "veloce")
    metti("cpu", core.cpu_ollama.model, "veloce")
    metti("pc", rc["ragionamento"]["modello"], "ragionamento")
    for r in ("visione", "mente", "rebrain"):
        metti(rc[r]["unita"] if rc[r]["unita"] in out else "cpu", rc[r]["modello"], r)
    return out


# ---------------------------------------------------------------- cursori e stime
def cursori_correnti(core) -> dict:
    c = dict(CURSORI)
    c["contesto"] = int(_cfg(core, "cervello.ollama_server_contesto", 8192))
    c["temperatura"] = float(_cfg(core, "cervello.temperatura", 0.4))
    c["keep_alive"] = str(_cfg(core, "cervello.tieni_in_memoria", "3m"))
    c["accelerazione"] = str(_cfg(core, "accelerazione.llm", "auto"))
    c["max_strumenti"] = int(_cfg(core, "cervello.max_strumenti", 0) or 0)
    salvati = _cfg(core, "modelli.cursori", None)
    if isinstance(salvati, dict):
        c.update({k: v for k, v in salvati.items() if k in CURSORI})
    return _normalizza(c)


def _normalizza(c: dict) -> dict:
    o = dict(CURSORI)
    o.update({k: v for k, v in (c or {}).items() if k in CURSORI})
    o["qualita"] = max(0, min(4, int(float(o["qualita"]))))
    o["contesto"] = max(2048, min(32768, int(round(float(o["contesto"]) / 1024) * 1024)))
    o["ragionamento"] = o["ragionamento"] if o["ragionamento"] in ("mai", "auto", "sempre") else "auto"
    o["temperatura"] = round(max(0.0, min(1.2, float(o["temperatura"]))), 2)
    o["keep_alive"] = str(o["keep_alive"]) if str(o["keep_alive"]) in KEEP else "3m"
    o["accelerazione"] = o["accelerazione"] if o["accelerazione"] in ACCEL else "auto"
    o["max_strumenti"] = max(0, min(30, int(float(o["max_strumenti"]))))
    return o


def _kv_gb(det: dict, gb: float, ctx: int) -> float:
    if det.get("layers") and det.get("kv_heads") and det.get("key_len"):
        return ctx * 2 * det["layers"] * det["kv_heads"] * det["key_len"] * 2 / 1e9
    return ctx / 1024 * max(0.04, gb * 0.025)      # stima grossolana se Ollama non dice la struttura


_det_cache: dict = {}


def _det(core, u, modello):
    k = (u["id"], modello)
    if k not in _det_cache:
        try:
            _det_cache[k] = chiama(core, u, "show", {"modello": modello}, timeout=15)
        except Exception:  # noqa: BLE001
            return {}
    return _det_cache[k]


def stima_unita(u: dict, modello: str, gb: float, ctx: int, accel: str, det: dict, ragiona: bool, misurato: dict | None = None) -> dict:
    kv = _kv_gb(det, gb, ctx)
    vram = gb + kv + 0.4
    cpu_tps = max(1.0, 40 * 0.5 / max(gb, .3))
    if u["cpu"] or accel == "cpu":
        tps, dove = cpu_tps, "processore"
        vram_usata = 0.0
    else:
        gpu_tps = u["banda"] * 0.6 / max(gb, .3)
        if accel == "gpu" or vram <= u["vram_gb"] * 0.96:
            tps, dove = gpu_tps, "scheda video"
            vram_usata = vram
        else:
            f = max(0.05, min(0.95, (u["vram_gb"] * 0.9 - kv) / max(gb, .3)))
            tps = 1 / (f / gpu_tps + (1 - f) / cpu_tps)
            dove = f"scheda video + processore ({round(f * 100)}% sulla scheda)"
            vram_usata = u["vram_gb"] * 0.9
    stimato = True
    if misurato and misurato.get("tps"):
        tps, stimato = float(misurato["tps"]), False
    prefill = tps * (4 if (u["cpu"] or accel == "cpu") else 14)
    primo = round(1500 / prefill + (0.4 if not (u["cpu"] or accel == "cpu") else 1.0), 1)
    if ragiona:
        primo = round(primo + 150 / max(tps, 1), 1)    # i «pensieri» prima della risposta
    entra = u["cpu"] or accel == "cpu" or vram <= u["vram_gb"] * 0.96
    return {"modello": modello, "vram_gb": round(vram, 1), "vram_usata_gb": round(vram_usata, 1), "tps": round(tps, 1), "stimato": stimato,
            "primo_s": primo, "dove": dove, "entra": bool(entra), "kv_gb": round(kv, 1)}


# ---------------------------------------------------------------- «ci sta / non ci sta» (STIMA prudente, non certezza)
GB_PER_MLD = 0.6   # regola pratica: circa 0,6 GB di memoria per miliardo di parametri a 4 bit (quantizzazione ridotta)
_RX_MLD = re.compile(r"(?:^|[:\-_e])(\d+(?:\.\d+)?)b\b", re.I)


def parametri_mld(nome: str, param: str = "") -> float:
    """Miliardi di parametri: dal dato di Ollama («8.2B», «751M») se c'è, altrimenti dal nome («qwen3:4b», «gemma4:e4b»). 0 = non noto."""
    p = (param or "").strip().upper()
    try:
        if p.endswith("B"):
            return round(float(p[:-1]), 1)
        if p.endswith("M"):
            return round(float(p[:-1]) / 1000, 2)
    except ValueError:
        pass
    m = _RX_MLD.search((nome or "").lower())
    return float(m.group(1)) if m else 0.0


def stima_memoria_gb(gb: float, mld: float, ctx: int = 8192, det: dict | None = None) -> float:
    """Memoria stimata per tenere il modello in una scheda: il maggiore tra il peso dichiarato e la regola 0,6 GB per miliardo,
    più il margine per il contesto (al massimo il 15 % del peso se Ollama non dice la struttura) e 0,4 GB di servizio."""
    base = max(float(gb or 0), GB_PER_MLD * float(mld or 0))
    kv = _kv_gb(det or {}, base, ctx)
    if not (det or {}).get("layers"):
        kv = min(kv, base * 0.15)
    return round(base + kv + 0.4, 1)


def esito_ci_sta(stima: float, vram_gb: float) -> str:
    """ci_sta (con margine), stretto (entra ma con poco contesto libero), no (il resto andrebbe sul processore, molto più lento)."""
    if vram_gb <= 0:
        return "no"
    r = stima / vram_gb
    return "ci_sta" if r <= 0.85 else "stretto" if r <= 0.96 else "no"


def schede_in_arrivo(core) -> list[dict]:
    """Schede ancora non montate: config modelli.in_arrivo (lista di nomi); si scartano quelle già rilevate."""
    visti = " ".join(str(u.get("gpu") or "") for u in unita(core)).lower()
    out = []
    for nome in (_cfg(core, "modelli.in_arrivo", []) or []):
        n = str(nome).strip()
        v = vram_da_nome(n)
        if n and v and n.lower() not in visti:
            out.append({"id": "in_arrivo:" + n.lower(), "nome": n, "vram_gb": v, "in_arrivo": True})
    return out


def ci_sta_schede(schede: list[dict], gb: float, mld: float, ctx: int = 8192) -> list[dict]:
    """Per ogni scheda: ci sta? (stima, mai certezza)."""
    stima = stima_memoria_gb(gb, mld, ctx)
    return [{"scheda": s["nome"], "vram_gb": s["vram_gb"], "in_arrivo": bool(s.get("in_arrivo")), "stima_gb": stima,
             "esito": esito_ci_sta(stima, s["vram_gb"])} for s in schede]


def schede_gpu(core) -> list[dict]:
    """Le schede video rilevate (PC e server) più quelle in arrivo, con la VRAM."""
    s = [{"id": u["id"], "nome": u["gpu"] or u["nome"], "vram_gb": u["vram_gb"], "in_arrivo": False}
         for u in unita(core) if not u["cpu"] and u["vram_gb"]]
    return s + schede_in_arrivo(core)


def scegli_modello(u: dict, installati: list[dict], q: int, ctx: int, accel: str = "auto") -> str | None:
    """Tra i modelli di chat installati sull'unità, quello per la posizione del cursore velocità↔intelligenza che sta nella scheda."""
    cand = sorted((m for m in installati if adatto_chat(m["nome"])), key=lambda m: m["gb"])
    if not cand:
        return None
    limite = u["vram_gb"] * 0.95 if not u["cpu"] else 6.0
    stanno = [m for m in cand if m["gb"] + 0.4 + _kv_gb({}, m["gb"], ctx) <= limite] or cand[:1]
    return stanno[round(q / 4 * (len(stanno) - 1))]["nome"]


def stato_unita(core, u: dict, ruoli_uso: dict) -> dict:
    d = {k: u[k] for k in ("id", "nome", "gpu", "vram_gb", "cpu")}
    d.update({"online": u["online"], "occupato": u.get("occupato", False), "modelli": [], "scarichi": [], "errore": "", "disco": None})
    if not u["online"]:
        d["errore"] = "PC spento o AlisAI chiusa sul PC."
        return d
    try:
        t = chiama(core, u, "tags", timeout=10)
    except Exception as ex:  # noqa: BLE001
        d["errore"] = str(ex)[:200] if u["id"] == "pc" else f"Ollama non risponde ({str(ex)[:80]})"
        return d
    car = {c["nome"]: c for c in t["caricati"]}
    for m in t["modelli"]:
        m["caricato"] = m["nome"] in car
        m["vram_ora_gb"] = car.get(m["nome"], {}).get("vram_gb", 0)
        m["usi"] = ruoli_uso.get(u["id"], {}).get(m["nome"], [])
        m["chat"] = adatto_chat(m["nome"])
        m["visione"] = bool(SOLO_VISIONE.search(m["nome"]))
        m["mld"] = parametri_mld(m["nome"], m.get("param", ""))
        if not u["cpu"] and u["vram_gb"]:   # sulla CPU non c'è il limite della VRAM: ci sta sempre (cambia solo la velocità)
            m["ci_sta"] = ci_sta_schede([{"nome": u["gpu"] or u["nome"], "vram_gb": u["vram_gb"]}], m["gb"], m["mld"])[0]
        d["modelli"].append(m)
    d["modelli"].sort(key=lambda m: (not m["usi"], m["nome"]))
    try:
        d["scarichi"] = chiama(core, u, "pull_stato", timeout=10)["scarichi"]
        if u["id"] == "pc":
            d["disco"] = chiama(core, u, "disco", timeout=10)
    except Exception:  # noqa: BLE001
        pass
    return d


def stato(core) -> dict:
    us = unita(core)
    uso = usi(core)
    with ThreadPoolExecutor(3) as ex:
        elenco = list(ex.map(lambda u: stato_unita(core, u, uso), us))
    dati = _dati()
    schede = schede_gpu(core)
    catalogo = [{**m, "mld": parametri_mld(m["nome"]), "ci_sta": ci_sta_schede(schede, m["gb"], parametri_mld(m["nome"]))} for m in CATALOGO]
    return {"unita": elenco, "cursori": cursori_correnti(core), "profili": {k: {**v} for k, v in PROFILI.items()},
            "profili_utente": dati.get("profili", {}), "ruoli": RUOLI, "ruoli_correnti": ruoli_correnti(core), "catalogo": catalogo,
            "scheda_pc_sempre": _cfg(core, "governor.scheda_pc_sempre", True) in (True, "true", "True", 1),
            "misure": dati.get("misure", {})}


def riepilogo(core, cur: dict, elenco: list[dict] | None = None) -> dict:
    """Cosa cambia con questi cursori: modello scelto per unità, VRAM stimata, token al secondo e tempo al primo token, in italiano."""
    cur = _normalizza(cur)
    elenco = elenco or stato(core)["unita"]
    misure = _dati().get("misure", {})
    righe, proposte = [], {}
    for e in elenco:
        u = _u(core, e["id"])
        if not e["modelli"]:
            righe.append({"unita": e["nome"], "testo": "Nessun modello leggibile su questa unità." if e["online"] else "Spenta o non raggiungibile: nessuna stima."})
            continue
        ctx = cur["contesto"] if e["id"] != "cpu" else min(cur["contesto"], 8192)
        scelto = scegli_modello(u, e["modelli"], cur["qualita"], ctx, cur["accelerazione"])
        proposte[e["id"]] = scelto
        m = next((x for x in e["modelli"] if x["nome"] == scelto), None)
        if not m:
            continue
        ragiona = cur["ragionamento"] != "mai" and supporta_think(scelto)
        s = stima_unita(u, scelto, m["gb"], ctx, cur["accelerazione"], _det(core, u, scelto), ragiona and cur["ragionamento"] == "sempre",
                        misure.get(f"{e['id']}:{scelto}"))
        giudizio = "scattante" if s["tps"] >= 30 else "fluida" if s["tps"] >= 12 else "lenta ma usabile" if s["tps"] >= 5 else "molto lenta"
        t = f"{scelto}: {s['dove']}, circa {s['vram_usata_gb']} GB di VRAM" if not u["cpu"] and cur["accelerazione"] != "cpu" else f"{scelto}: sul processore (RAM circa {s['vram_gb']} GB)"
        t += f" · {s['tps']} token/s {'(misurati)' if not s['stimato'] else '(stima)'} → risposta {giudizio}, primo testo dopo ~{s['primo_s']} s"
        if not s["entra"] and cur["accelerazione"] != "gpu":
            t += f" · ⚠ non sta tutto nella scheda ({s['vram_gb']} GB serviti, {u['vram_gb']} disponibili): riduci il contesto o scegli un modello più piccolo"
        if ragiona and cur["ragionamento"] == "sempre":
            t += " · ragiona sempre: più preciso, più lento"
        righe.append({"unita": e["nome"], "testo": t, "modello": scelto, "stima": s, "cambia": scelto != modello_attuale(core, e["id"])})
    frasi = [f"Contesto {cur['contesto']} token (≈ {round(cur['contesto'] * 0.75 / 1000, 1)}k parole di conversazione ricordate).",
             {"mai": "Non ragiona mai: risposte immediate.", "auto": "Ragiona solo sulle domande difficili; comandi e frasi brevi vanno diretti.",
              "sempre": "Ragiona su ogni richiesta (più lento)."}[cur["ragionamento"]],
             f"Creatività {cur['temperatura']}: " + ("molto precisa e ripetibile." if cur["temperatura"] < .3 else "equilibrata." if cur["temperatura"] < .7 else "più libera e varia."),
             f"I modelli restano in memoria {('per sempre' if cur['keep_alive'] == '-1' else cur['keep_alive'].replace('m', ' minuti'))} dopo l'ultima domanda.",
             {"auto": "Accelerazione automatica.", "gpu": "Tutto sulla scheda video.", "cpu": "Tutto sul processore: le schede restano libere per i giochi.",
              "misto": "Parte sulla scheda e parte sul processore."}[cur["accelerazione"]],
             ("Al massimo " + str(cur["max_strumenti"]) + " strumenti per richiesta: prompt più corto, risposta più rapida.") if cur["max_strumenti"] else "Tutti gli strumenti pertinenti alla richiesta."]
    return {"righe": righe, "frasi": frasi, "proposte": proposte}


# ---------------------------------------------------------------- applicazione
def applica(core, cur: dict, cambia_modelli: bool = True) -> dict:
    cur = _normalizza(cur)
    cambi: list[str] = []
    v = {
        "cervello.ollama_server_contesto": cur["contesto"], "cervello.ollama_pc_contesto": cur["contesto"],
        "cervello.ollama_cpu_contesto": min(cur["contesto"], 8192),
        "cervello.temperatura": cur["temperatura"], "cervello.ragiona_sempre": cur["ragionamento"] == "sempre",
        "cervello.max_strumenti": cur["max_strumenti"], "cervello.tieni_in_memoria": cur["keep_alive"],
        "accelerazione.llm": cur["accelerazione"], "modelli.cursori": cur,
    }
    if cambia_modelli:
        r = riepilogo(core, cur)
        for uid, m in r["proposte"].items():
            if not m or m == modello_attuale(core, uid):
                continue
            if uid == "pc":
                v["cervello.ollama_pc_modello"] = m
                cambi.append(f"PC: {m}")
            elif uid == "server":
                core.server_ollama.model = m
                v["cervello.ollama_server_modello"] = m
                cambi.append(f"Server: {m}")
            else:
                core.cpu_ollama.model = m
                v["cervello.ollama_cpu_modello"] = m
                cambi.append(f"Xeon: {m}")
    modello_srv = v.get("cervello.ollama_server_modello", core.server_ollama.model)
    modello_pc = v.get("cervello.ollama_pc_modello", modello_attuale(core, "pc"))
    v["cervello.ollama_server_ragionamento"] = cur["ragionamento"] != "mai" and supporta_think(modello_srv)
    v["cervello.ollama_pc_ragionamento"] = cur["ragionamento"] != "mai" and supporta_think(modello_pc)
    _scrivi(core, v)
    # subito, senza riavvio
    from alisai.impostazioni import opzioni_accelerazione
    s, c = core.server_ollama, core.cpu_ollama
    s.num_ctx, c.num_ctx = cur["contesto"], min(cur["contesto"], 8192)
    s.think = v["cervello.ollama_server_ragionamento"]
    b = core.brain
    b.keep_alive = cur["keep_alive"]   # vale per le schede dei PC (che servono anche ai giochi); la scheda del server ha la sua impostazione a parte
    b.llm_opzioni = opzioni_accelerazione(cur["accelerazione"])
    try:
        b.on_change()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "cambi": cambi, "msg": ("Applicato. " + ("Modelli cambiati: " + ", ".join(cambi) + "." if cambi else "I modelli restano gli stessi."))}


def profilo(core, azione: str, nome: str, cur: dict | None = None) -> dict:
    nome = re.sub(r"\s+", " ", (nome or "").strip())[:30]
    dati = _dati()
    mio = dati.setdefault("profili", {})
    if azione == "applica":
        p = PROFILI.get(nome) or mio.get(nome)
        if not p:
            raise ValueError("profilo sconosciuto")
        return {**applica(core, p), "cursori": _normalizza(p)}
    if not nome:
        raise ValueError("Dai un nome al profilo.")
    if nome.upper() in PROFILI:
        raise ValueError("Questo nome è dei profili pronti: scegline un altro.")
    if azione == "salva":
        mio[nome] = _normalizza(cur or {})
        _salva_dati(dati)
        return {"ok": True, "msg": f"Profilo «{nome}» salvato."}
    if azione == "elimina":
        mio.pop(nome, None)
        _salva_dati(dati)
        return {"ok": True, "msg": f"Profilo «{nome}» eliminato."}
    raise ValueError("azione sconosciuta")


# ---------------------------------------------------------------- scarico, rimozione, prova
def _nome_valido(m: str) -> str:
    m = (m or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.\-/]*(:[A-Za-z0-9_.\-]+)?", m) or len(m) > 100:
        raise ValueError("Nome non valido: esempio qwen3:8b o gemma3:4b-it-q4_K_M.")
    return m


def scarica(core, uid: str, modello: str) -> dict:
    modello = _nome_valido(modello)
    u = _u(core, uid)
    if uid == "pc":
        try:
            libero = chiama(core, u, "disco", timeout=10)["libero_gb"]
        except Exception:  # noqa: BLE001
            libero = None
        gb = next((m["gb"] for m in CATALOGO if m["nome"] == modello), 0)
        if libero is not None and gb and libero < gb + 3:
            raise ValueError(f"Spazio insufficiente sul PC: servono circa {gb} GB, liberi {libero} GB.")
    chiama(core, u, "pull_start", {"modello": modello}, timeout=15)
    return {"ok": True, "msg": f"Scarico di {modello} avviato su «{u['nome']}»."}


def ferma_scarico(core, uid: str, modello: str) -> dict:
    chiama(core, _u(core, uid), "pull_stop", {"modello": modello}, timeout=10)
    return {"ok": True, "msg": "Scarico fermato (se lo riavvii riprende da dove era arrivato)."}


def rimuovi(core, uid: str, modello: str) -> dict:
    u = _u(core, uid)
    uso = usi(core).get(uid, {}).get(modello)
    if uso:
        raise ValueError(f"{modello} è in uso per: {', '.join(uso)}. Assegna prima un altro modello a quei ruoli.")
    chiama(core, u, "delete", {"modello": modello}, timeout=40)
    _det_cache.pop((uid, modello), None)
    return {"ok": True, "msg": f"{modello} rimosso da «{u['nome']}»."}


def misura(core, uid: str, modello: str = "") -> dict:
    u = _u(core, uid)
    modello = modello or modello_attuale(core, uid)
    if not modello:
        raise ValueError("Nessun modello da provare.")
    cur = cursori_correnti(core)
    ctx = cur["contesto"] if uid != "cpu" else min(cur["contesto"], 8192)
    r = chiama(core, u, "bench", {"modello": modello, "opzioni": {"num_ctx": ctx, **core.brain.llm_opzioni}}, timeout=240)
    dati = _dati()
    dati.setdefault("misure", {})[f"{uid}:{modello}"] = {**r, "t": int(time.time())}
    _salva_dati(dati)
    giud = "scattante" if r["tps"] >= 30 else "fluida" if r["tps"] >= 12 else "lenta ma usabile" if r["tps"] >= 5 else "molto lenta"
    return {"ok": True, **r, "modello": modello, "unita": u["nome"], "giudizio": giud}


def azione(core, d: dict) -> dict:
    a = d.get("azione")
    if a == "stima":
        return riepilogo(core, d.get("cursori") or {})
    if a == "applica":
        return applica(core, d.get("cursori") or {}, bool(d.get("modelli", True)))
    if a == "profilo":
        return profilo(core, d.get("che", "applica"), d.get("nome", ""), d.get("cursori"))
    if a == "ruolo":
        return assegna_ruolo(core, d.get("ruolo", ""), d.get("modello", ""), d.get("unita", ""))
    if a == "scarica":
        return scarica(core, d.get("unita", ""), d.get("modello", ""))
    if a == "ferma":
        return ferma_scarico(core, d.get("unita", ""), d.get("modello", ""))
    if a == "rimuovi":
        return rimuovi(core, d.get("unita", ""), d.get("modello", ""))
    if a == "misura":
        return misura(core, d.get("unita", ""), d.get("modello", ""))
    if a == "scheda_pc":
        _scrivi(core, {"governor.scheda_pc_sempre": bool(d.get("valore"))})
        return {"ok": True, "msg": "Fatto."}
    raise ValueError("azione sconosciuta")


def scarichi(core) -> dict:
    """Solo l'avanzamento degli scarichi (leggero: la pagina lo chiede ogni secondo mentre scarica)."""
    out = {}
    for u in unita(core):
        if not u["online"]:
            continue
        try:
            out[u["id"]] = chiama(core, u, "pull_stato", timeout=8)["scarichi"]
        except Exception:  # noqa: BLE001
            out[u["id"]] = []
    return out
