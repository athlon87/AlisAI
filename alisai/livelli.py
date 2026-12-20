"""Scelta automatica del modello (Impostazioni → «Scelta automatica del modello», chiave `cervello.scelta_modello`).

Tre livelli, dal meno al più costoso, decisi con regole semplici sulla frase:
  1 = stesso modello, ragionamento acceso (conti, logica, più passaggi);
  2 = modello piccolo e veloce per chiacchiera e risposte brevi (`cervello.modello_veloce`);
  3 = modello forte al posto del principale, solo per richieste scritte (`cervello.modello_forte`).
0 = tutto come sempre. Regola ferma: a voce il modello caricato sulla scheda non si cambia mai.
I nomi dei modelli stanno solo nella configurazione; questo file non parla con la rete."""
from __future__ import annotations

import logging
import re

log = logging.getLogger("alisai.livelli")

SCELTE = ("spenta", "pensa", "veloce", "forte")
NOMI = {0: "normale", 1: "ragionamento", 2: "veloce", 3: "forte"}
RAM_ABBONDANTE_GB = 24.0      # da qui in su si possono accendere gli aiuti che vivono nella memoria del sistema
MARGINE_RAM_GB = 6.0          # memoria che resta comunque al sistema e agli altri servizi

CONTI = re.compile(r"(?i)\d\s*(?:[+\-*/x×:^]|per|più|meno|diviso)\s*\d|\d\s*%|\bpercentual\w*|\bquanto fa\b|\bcalcol\w*|\bsomma\w*|\bmoltiplic\w*|\bdivid\w*|"
                   r"\bmedia d[ei]\b|\binteress[ei]\b|\bsconto\b|\bquant[oi] (?:cost|spend|risparmi|guadagn|mancan|servon|tempo ci)\w*|\bconverti\w*|\bequazion\w*|\bprobabilit\w*")
LOGICA = re.compile(r"(?i)\bse\b.{3,80}\b(?:allora|quindi|quant\w+|chi|cosa|quale)\b|\bindovinello\b|\brompicapo\b|\bdimostra\w*|\bpasso (?:per|dopo) passo\b|\bragiona\w*|"
                    r"\bpensaci\b|\bdeduc\w*|\bconviene\b|\bmeglio .{2,40} o \b|\bpro e contro\b|\bconfront\w*|\bche differenza\b|\bperch[éeè]\b.{25,}")
PASSAGGI = re.compile(r"(?i)\b(?:e poi|poi|dopodich[éeè]|dopo di che|infine|quindi|prima .{2,60} poi)\b")
CODICE = re.compile(r"(?i)```|\bdef \w+\(|\bfunction\s*\w*\(|\bclass \w+[:({]|\bimport \w+|#include|Traceback \(most recent|\bSyntaxError\b|"
                    r"\b(?:script|codice|funzione|programma|regex|query|yaml|dockerfile)\b")
ANALISI = re.compile(r"(?i)\b(?:analizz\w*|approfondi\w*|confront\w*|progett\w*|pianific\w*|riassum\w*|riscriv\w*|valuta\w*|spiega\w*|dimostra\w*|traduc\w*|relazione|strategi\w*)\b")
CHIEDE_FORTE = re.compile(r"(?i)\b(?:usa|con) il modello (?:forte|grande|migliore)\b|\bmodello forte\b")
# ciò che il modello piccolo non deve prendersi: azioni, ricordi, agenda, ricerche, numeri
SERVE_IL_PRINCIPALE = re.compile(r"(?i)\d|\b(?:accend\w*|spegn\w*|speng\w*|impost\w*|metti|alz\w*|abbass\w*|apri|chiudi|regol\w*|avvia|ferma|ricord\w*|promemoria|sveglia|"
                                 r"timer|appuntament\w*|agenda|calendari\w*|mail|cerca\w*|trova\w*|manda\w*|invia\w*|scriv\w*|salva\w*|cancell\w*|compra\w*|"
                                 r"meteo|tempo fa|temperatura|notizie|che ore|che giorno|chi è|quando|dove|quant\w+)\b")
PAROLE_VELOCE = 12            # una chiacchiera è corta
PAROLE_FORTE = 40             # una richiesta scritta «lunga»


def scelta(cfg) -> str:
    """La voce scelta nelle Impostazioni; qualunque valore sconosciuto vale «spenta»."""
    try:
        v = str(cfg.get_path("cervello.scelta_modello", "spenta") or "spenta").strip().lower()
    except Exception:  # noqa: BLE001
        return "spenta"
    return v if v in SCELTE else "spenta"


def modello(cfg, quale: str) -> str:
    """Il nome scritto nella configurazione per «veloce» o «forte» (vuoto = quel livello resta spento)."""
    try:
        return str(cfg.get_path(f"cervello.modello_{quale}", "") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def decidi(testo: str, scelta_utente: str = "spenta", vocale: bool = False, casa: bool = False, foto: bool = False,
           ha_veloce: bool = False, veloce_residente: bool = False, ha_forte: bool = False, forte_vede: bool = False,
           occupato: bool = False) -> tuple[int, str]:
    """Il livello per QUESTA frase e il motivo (per il registro).
    casa = è un comando di casa (lo dice chi chiama: usa i nomi veri di quella casa); veloce_residente = il modello veloce sta in memoria
    accanto al principale (senza, usarlo vorrebbe dire scaricare il principale); occupato = un'altra richiesta sta usando la scheda."""
    t = (testo or "").strip()
    if scelta_utente not in SCELTE or scelta_utente == "spenta" or not t:
        return 0, ""
    if casa:
        return 0, "comando di casa: sempre il modello principale"
    parole = len(t.split())
    codice = bool(CODICE.search(t))
    conti, logica = bool(CONTI.search(t)), bool(LOGICA.search(t))
    piu_passi = len(PASSAGGI.findall(t)) >= 2
    # 3: il modello forte, solo per iscritto
    if scelta_utente == "forte" and ha_forte and not vocale:
        perche = ("richiesta esplicita" if CHIEDE_FORTE.search(t) else "codice" if codice and parole >= 8
                  else "richiesta scritta lunga e difficile" if parole >= PAROLE_FORTE and (ANALISI.search(t) or logica or conti) else "")
        if perche:
            if foto and not forte_vede:
                return 1, f"{perche}, ma c'è una foto e il modello forte non vede: ragiona il principale"
            if occupato:
                return 1, f"{perche}, ma la scheda è occupata: ragiona il principale senza cambiare modello"
            return 3, perche
    # 1: stesso modello, ragionamento acceso (mai a voce)
    if not vocale:
        perche = "conti" if conti else "logica" if logica else "più passaggi" if piu_passi else "codice" if codice else ""
        if perche:
            return 1, perche
    # 2: chiacchiera e risposte brevi sul modello piccolo
    if scelta_utente in ("veloce", "forte") and ha_veloce and veloce_residente and not foto:
        if parole <= PAROLE_VELOCE and not SERVE_IL_PRINCIPALE.search(t) and not (conti or logica or codice):
            return 2, "chiacchiera breve a voce" if vocale else "chiacchiera breve"
    return 0, ""


URGENTE_S = 180.0              # dopo il citofono o la videocamera, per tre minuti niente modello forte
_urgente: dict = {"t": 0.0, "motivo": "", "ritorno": None}


def serve_il_principale(motivo: str) -> None:
    """Citofono, campanello, videocamera: chi parla adesso usa il modello principale e non può aspettare che si ricarichi.
    Se il modello forte è ancora in memoria il principale torna subito (non dopo i soliti due minuti), e per un po' il forte non scatta."""
    import time
    _urgente.update(t=time.time(), motivo=motivo)
    ritorno = _urgente["ritorno"]
    if ritorno is not None:
        _urgente["ritorno"] = None
        log.info("scelta automatica: %s, rimetto subito il modello principale", motivo)
        try:
            ritorno()
        except Exception:  # noqa: BLE001
            log.debug("ritorno immediato al modello principale", exc_info=True)


def principale_richiesto(secondi: float = URGENTE_S) -> str:
    """Il motivo, se citofono o videocamera hanno chiesto il principale da poco (vuoto altrimenti)."""
    import time
    return _urgente["motivo"] if _urgente["t"] and time.time() - _urgente["t"] < secondi else ""


def quando_serve_il_principale(ritorno) -> None:
    """Il cervello lascia qui come rimettere il principale finché nella scheda c'è il modello forte (None quando è già tornato)."""
    _urgente["ritorno"] = ritorno


def torna_al_principale(livello_prima: int) -> bool:
    """Dopo una risposta del modello forte il principale va rimesso in memoria subito, così la prossima frase a voce non aspetta il cambio."""
    return livello_prima == 3


def registra(da: int, a: int, motivo: str, modello_usato: str = "", secondi: float | None = None) -> str:
    """Una riga nel registro a ogni cambio di livello, con il motivo. Restituisce la riga (comoda per le prove)."""
    riga = f"scelta automatica: livello {da} ({NOMI.get(da, '?')}) → {a} ({NOMI.get(a, '?')})"
    if motivo:
        riga += f" · motivo: {motivo}"
    if modello_usato:
        riga += f" · modello {modello_usato}"
    if secondi is not None:
        riga += f" · cambio {secondi:.1f} s"
    log.info(riga)
    return riga


# ---------------------------------------------------------------- memoria: la combinazione ci sta nella scheda?
def combinazione(scelta_utente: str, principale_gb: float, veloce_gb: float, forte_gb: float, vram_gb: float, voce_gb: float = 0.0,
                 caricabili: int = 1) -> dict:
    """Quanta memoria della scheda occupa la combinazione scelta, e se ci sta.
    I pesi sono già le stime in scheda (modelli.stima_memoria_gb). caricabili = quanti modelli il server tiene caricati insieme.
    Il modello forte PRENDE IL POSTO del principale: conta il caso peggiore tra «principale (+ veloce)» e «forte (+ veloce)»."""
    from alisai.modelli import esito_ci_sta
    insieme = scelta_utente in ("veloce", "forte") and veloce_gb > 0
    base = principale_gb + (veloce_gb if insieme else 0.0)
    pezzi = [f"principale {_gb(principale_gb)}"] + ([f"veloce {_gb(veloce_gb)}"] if insieme else [])
    peggiore = base
    if scelta_utente == "forte" and forte_gb > 0:
        col_forte = forte_gb + (veloce_gb if insieme else 0.0)
        if col_forte > base:
            peggiore = col_forte
            pezzi = [f"forte {_gb(forte_gb)}"] + ([f"veloce {_gb(veloce_gb)}"] if insieme else [])
    totale = round(peggiore + voce_gb, 1)
    if voce_gb > 0:
        pezzi.append(f"voce {_gb(voce_gb)}")
    esito = esito_ci_sta(totale, vram_gb)
    manca = []
    if insieme and caricabili < 2:
        manca.append("il server tiene in memoria un modello solo: il modello veloce resta spento finché non se ne possono caricare due")
    if scelta_utente in ("veloce", "forte") and veloce_gb <= 0:
        manca.append("nessun modello veloce indicato")
    if scelta_utente == "forte" and forte_gb <= 0:
        manca.append("nessun modello forte indicato")
    parola = {"ci_sta": "ci sta", "stretto": "ci sta appena", "no": "non ci sta"}[esito]
    testo = f"{' + '.join(pezzi)} = {_gb(totale)} su {_gb(vram_gb)}: {parola}"
    if manca:
        testo += ". " + "; ".join(manca).capitalize() + "."
    return {"totale_gb": totale, "vram_gb": vram_gb, "esito": esito, "testo": testo,
            "veloce_attivo": bool(insieme and caricabili >= 2 and esito != "no"),
            "forte_attivo": bool(scelta_utente == "forte" and forte_gb > 0 and esito_ci_sta(round(forte_gb + voce_gb, 1), vram_gb) != "no")}


def _gb(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") + " GB"


# ---------------------------------------------------------------- memoria del sistema: ci si adatta a quella che si trova
def ram_gb() -> float:
    """RAM totale della macchina in GB (0 se non si riesce a leggerla). Nessun valore fisso di una casa."""
    try:
        with open("/proc/meminfo", encoding="ascii", errors="ignore") as f:
            for riga in f:
                if riga.startswith("MemTotal:"):
                    return round(int(riga.split()[1]) / 1048576, 1)
    except OSError:
        pass
    try:
        import ctypes

        class _Stato(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in (
                "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]
        s = _Stato()
        s.dwLength = ctypes.sizeof(_Stato)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return round(s.ullTotalPhys / 1073741824, 1)
    except Exception:  # noqa: BLE001
        pass
    return 0.0


def aiuti_ram(ram: float, modelli_gb: float = 0.0) -> dict:
    """Cosa si può accendere con la RAM trovata: l'aiutante piccolo sul processore (smistatore e giudice) e i file dei modelli
    tenuti nella memoria del sistema per un cambio più rapido. Con poca RAM restano spenti da soli."""
    abbondante = ram >= RAM_ABBONDANTE_GB
    libera = max(0.0, ram - MARGINE_RAM_GB)
    return {"ram_gb": ram, "abbondante": abbondante, "aiutante_cpu": abbondante,
            "modelli_in_ram": bool(abbondante and modelli_gb > 0 and modelli_gb <= libera),
            "testo": ("Memoria del sistema non leggibile: aiuti spenti." if ram <= 0 else
                      f"Memoria del sistema {_gb(ram)}: " + ("abbastanza per l'aiutante sul processore" + (" e per tenere pronti i file dei modelli." if modelli_gb and modelli_gb <= libera else ".")
                                                             if abbondante else "poca per gli aiuti in memoria, restano spenti."))}


# ---------------------------------------------------------------- stato vero: cosa è installato e cosa ci sta (per il cervello e per le Impostazioni)
_stato: dict = {"t": 0.0, "dati": None}
VUOTO = {"scelta": "spenta", "veloce": "", "forte": "", "veloce_attivo": False, "forte_attivo": False, "forte_vede": False, "testo": "", "esito": ""}


def stato(core, forza: bool = False, eta: float = 600.0) -> dict:
    """Legge dal server quali modelli sono installati e quanto pesano, e dice quali livelli possono scattare davvero.
    Il risultato vale dieci minuti (non si interroga il server a ogni frase). Se il server non risponde: nessun cambio di modello."""
    import time
    if not forza and _stato["dati"] is not None and time.time() - _stato["t"] < eta:
        return _stato["dati"]
    cfg = core.cfg
    sc, veloce, forte = scelta(cfg), modello(cfg, "veloce"), modello(cfg, "forte")
    dati = {**VUOTO, "scelta": sc, "veloce": veloce, "forte": forte}
    try:
        from alisai import modelli
        srv = core.server_ollama
        ctx = int(getattr(srv, "num_ctx", 8192) or 8192)
        installati = {m["nome"].removesuffix(":latest"): m for m in modelli.chiama(core, {"id": "server", "url": srv.url}, "tags", timeout=6)["modelli"]}

        def peso(nome: str) -> float:
            m = installati.get((nome or "").removesuffix(":latest"))
            return modelli.stima_memoria_gb(m.get("gb") or 0, modelli.parametri_mld(m["nome"], m.get("param", "")), ctx) if m else 0.0
        caricabili = int(cfg.get_path("cervello.modelli_caricabili", 1) or 1)
        altri = float(cfg.get_path("cervello.scheda_altri_gb", 1.0) or 0)   # ciò che vive già nella scheda accanto al modello (riconoscimento vocale)
        c = combinazione(sc, peso(srv.model), peso(veloce), peso(forte), modelli.vram_server(cfg), altri, caricabili)
        mancano = [n for n in (veloce, forte) if n and not peso(n)]
        if mancano:
            c["testo"] += " Non installato sul server: " + ", ".join(mancano) + "."
        dati.update(c)
        dati["forte_vede"] = cfg.get_path("cervello.modello_forte_vede", False) in (True, "true", "True", 1)
        aiuti = aiuti_ram(ram_gb(), peso(srv.model) + peso(veloce) + peso(forte))
        dati["ram"] = aiuti
        dati["testo"] += " " + aiuti["testo"]
    except Exception:  # noqa: BLE001
        log.debug("stato dei livelli non leggibile", exc_info=True)
        dati["testo"] = "Non riesco a leggere i modelli del server: per ora nessun cambio di modello."
    _stato.update(t=time.time(), dati=dati)
    return dati


def riga() -> str:
    """L'ultima riga calcolata sulla memoria (per la nota nelle Impostazioni). Vuota finché non è stata calcolata."""
    return str((_stato["dati"] or {}).get("testo") or "")


def nota_cambio(modello_usato: str, load_ns) -> None:
    """Quanto è costato caricare il modello (Ollama lo dice nella risposta): sotto mezzo secondo era già in memoria."""
    try:
        s = float(load_ns or 0) / 1e9
    except (TypeError, ValueError):
        return
    log.info("scelta automatica: %s %s", modello_usato, f"caricato in {s:.1f} s" if s >= 0.5 else "era già in memoria")
