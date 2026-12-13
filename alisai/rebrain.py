"""REBRAIN: una sessione di auto-miglioramento di AlisAI.

Su richiesta (il tasto nell'app) AlisAI rilegge, a blocchi piccoli, ciò che ha già in casa: ricordi della Mente, conversazioni recenti,
consultazioni dell'archivio, log, indice del NAS (solo nomi e date), dispositivi di rete e di Home Assistant e, solo se l'interruttore
dedicato è acceso, i messaggi arrivati da Telegram. Un piccolo modello LOCALE sul server (mai servizi esterni) ne ricava PROPOSTE:
ricordi nuovi, fusioni di ricordi doppi o superati, regole di tono meno robotiche, abitudini (separate per persona), scorciatoie per
rispondere più in fretta, lacune da colmare.

Da sole si applicano solo le proposte fino al livello scelto («Quanto decide da solo», di giorno e di notte); le altre stanno in dati/rebrain.json
e compaiono nella revisione rapida, dove si approvano, si modificano o si rifiutano. Niente viene mai cancellato: una fusione disattiva i ricordi doppi (restano nel database) e si può annullare.
Privacy: i messaggi con IBAN, carte, codici fiscali, chiavi o documenti riservati non vengono letti; email, telefoni, IP e indirizzi sono
oscurati anche per il modello locale. Parte solo con l'app aperta, si ferma da sola alla chiusura e dopo il limite di tempo.
"""
from __future__ import annotations

import difflib
import json
import logging
import os
import re
import sqlite3
import threading
import time
import uuid
from collections import Counter

from alisai import guardia, privacy
from alisai.config import DATA
from alisai.mente import SENSIBILE, _backend
from alisai.memory import ETICHETTE, TIPI, _radici

log = logging.getLogger("rebrain")

FILE = DATA / "rebrain.json"
PRED = {"attivo": True, "max_min": 20, "cronologia_n": 300, "cronologia": True, "archivio": True, "log": True, "nas": True, "dispositivi": True,
        "telegram": False, "auto": True, "ogni_ore": 24, "alias": "", "autonomia": 1, "modello": "", "ricco": False, "notte": True, "ora_notte": "03:00"}
LIVELLI = {0: "Manuale: decido tutto io", 1: "Prudente: applica da sola solo le proposte 🟢", 2: "Equilibrato: applica 🟢 e 🟡, chiede per le 🔴",
           3: "Autonomo: applica tutto, con avviso (annullabile)"}
# una regola di tono dice cosa fare o non fare (o cosa qualcuno vuole): senza una di queste parole è solo un'osservazione
RX_ISTRUZIONE = re.compile(r"(?i)\b(preferisc\w+|vuole|vogliono|non vuole|desidera|chied\w+ (?:di|che)|gradisc\w+|(?:gli|le) piac\w+|odia|detesta|"
                           r"dev[ei]|dovrebbe|bisogna|meglio|mai|sempre|evit\w+|smett\w+|chiamal\w+|rispond(?:i|ere|a)\b|non usare|niente)\b")
CATEGORIE = {"ricordo": "Ricordo nuovo", "tono": "Tono e stile", "abitudine": "Abitudine", "scorciatoia": "Risposta più veloce",
             "lacuna": "Lacuna da colmare", "fondi": "Fusione di ricordi", "correggi": "Correzione"}
MEM_DI = {"scorciatoia": "", "tono": "regola", "abitudine": "preferenza", "lacuna": "obiettivo", "ricordo": "fatto"}   # tipo di ricordo se il modello non lo dice
PERSONALI = {"profilo", "persona", "preferenza", "regola", "obiettivo"}   # restano della persona; «fatto» e «carattere» sono di casa

PROMPT = """Sei la parte di AlisAI che studia come migliorarsi. Ti do una conversazione (fonte: @FONTE@) @SU@. @HINT@
Proponi SOLO cose che la persona ha DETTO ESPLICITAMENTE o che si ripetono chiaramente nei suoi messaggi, mai supposizioni. Ogni proposta DEVE avere \
"citazione": una frase copiata IDENTICA dal materiale che la giustifica (se non riesci a citarla, non proporla). Brevi, in terza persona, \
con il nome della persona (mai «io» o «mio»). Campo "tipo":
- ricordo: un fatto stabile su una persona o sulla casa
- tono: come la persona vuole essere trattata o come preferisce le risposte (stile, lunghezza, formalità)
- abitudine: un'abitudine che la persona ha detto o ripete chiaramente
- lacuna: qualcosa che la persona ha chiesto e AlisAI non ha saputo fare o non sapeva
Campo "mem": carattere|regola|profilo|persona|preferenza|obiettivo|fatto. Campo "chi": il nome della persona (vuoto = tutta la casa). \
Campo "motivo": una frase sul perché.
Mai password, codici, IBAN, carte, indirizzi, dati di salute. Nel dubbio NON proporre: meglio nessuna proposta che una sbagliata. \
Se il materiale non basta rispondi {"proposte":[]}. Massimo 3 proposte.
Rispondi SOLO con JSON: {"proposte":[{"tipo":"tono","mem":"regola","chi":"Nome","testo":"Nome preferisce risposte brevi e dirette","citazione":"frase identica dal materiale","motivo":"lo ha chiesto"}]}"""
PROMPT_FUSIONI = """Questi sono ricordi di un assistente personale, uno per riga come «[id] testo». Trova gruppi di 2 o più ricordi che dicono la STESSA cosa, \
si contraddicono o sono superati da uno più recente. Per ogni gruppo scrivi UNA versione unica, breve, corretta, in terza persona.
Se non ce ne sono: {"gruppi":[]}. Massimo 4 gruppi. Rispondi SOLO con JSON: {"gruppi":[{"ids":[3,9],"testo":"versione unica","motivo":"perché"}]}"""
# Lavoro di SVILUPPO (non vita di casa): percorsi di file/cartelle, nomi di file di codice, richieste di analizzare il codice o il progetto.
# Rebrain non ne ricava ricordi: sono spazzatura delle sessioni in cui si costruisce Alisa.
RX_SVILUPPO = re.compile(
    r"[A-Za-z]:[\\/]|\\\\[\w.$-]+\\|(?:^|[\s(\"'])/(?:mnt|app|usr|etc|home|var|root)/|%\w+%|~[\\/]"
    r"|\b(?:Desktop|AppData)\b|\bUsers[\\/]|\.(?:py|js|ps1|html|css|json|md|bat|exe|db|yml|yaml|toml)\b"
    r"|\b(?:codice sorgente|sorgenti|repository|github|docker|commit|branch|refactor\w*|debug\w*|traceback|stacktrace|pull request)\b"
    r"|\b(?:analizz\w+|control\w+|verific\w+|apr\w+|leg\w+|mostr\w+)\b[^.\n]{0,40}\b(?:il codice|le sezioni|nel codice|del codice|cartella del progetto|percorso del file|il percorso)\b"
    r"|\b(?:cartella|percorso|path|file)\b[^.\n]{0,30}\bprogetto\b", re.I)


def _di_sviluppo(testo: str) -> bool:
    return bool(RX_SVILUPPO.search(testo or ""))


RX_ERR = re.compile(r"\b(WARNING|ERROR|CRITICAL)\b")


# ---------------------------------------------------------------- utilità
def _pulisci(testo: str) -> str | None:
    """Testo pronto per il modello locale, oppure None se contiene dati che non vanno letti (IBAN, carte, CF, chiavi, documenti riservati)."""
    t = testo or ""
    r = privacy.rischio(t)
    if any(x in privacy.ALTO or x == "documento riservato" for x in r):
        return None
    for tipo, rx in privacy.RX:
        t = rx.sub(f"[{tipo}]", t)
    return t


def _norma(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|\d+", " ", (t or "").lower())).strip()


def _simili(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


class Rebrain:
    def __init__(self, core):
        self.core = core
        self.lock = threading.RLock()
        self.stop_ev = threading.Event()
        self.th: threading.Thread | None = None
        self.s = {"stato": "inattivo", "fase": "", "fatto": 0, "totale": 0, "log": [], "inizio": 0, "fine": 0, "riepilogo": None, "sid": ""}
        self.d = self._carica()
        self.info: list[dict] = []
        self.nomi: set[str] = set()  # persone viste nelle conversazioni (Tommaso, Giada…)
        threading.Thread(target=self._pianifica, daemon=True, name="rebrain-auto").start()

    def _pianifica(self):
        """Parte da sola ogni N ore (scelte nelle impostazioni), ma solo con l'app aperta da qualche minuto e il modello libero."""
        aperta_da = 0.0
        while True:
            time.sleep(45)
            try:
                self._mappa_casa()   # prima del Rebrain, anche se poi la sessione salta perché qualcuno sta usando Alisa
                if self._notte_ora():   # di notte parte da sola anche con l'app chiusa: è il lavoro «silenzioso» di Alisa
                    self._say("Sessione notturna.")
                    self.avvia(self._proprietario(), notturna=True)
                    continue
                if not self._app_aperta():
                    aperta_da = 0.0
                    continue
                aperta_da = aperta_da or time.time()
                if not (self._c("attivo") and self._c("auto")) or time.time() - aperta_da < 180 or (self.th and self.th.is_alive()):
                    continue
                ultima = max([x.get("inizio", 0) for x in self.d["sessioni"]] or [0])
                if time.time() - ultima >= max(1, int(self._c("ogni_ore") or 24)) * 3600:
                    self._say("Sessione automatica.")
                    self.avvia(self._proprietario())
            except Exception:  # noqa: BLE001
                log.debug("rebrain: pianificazione", exc_info=True)

    _mappa_giorno = ""

    def _mappa_casa(self):
        """Una volta al giorno, dall'ora notturna del Rebrain in poi: rilegge Home Assistant (nuovi, spariti, rinominati). Sola lettura."""
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(self._c("ora_notte")))
        h0 = int(m[1]) * 60 + int(m[2]) if m else 180
        t = time.localtime()
        giorno = time.strftime("%Y-%m-%d", t)
        if self._mappa_giorno == giorno or not (h0 <= t.tm_hour * 60 + t.tm_min < h0 + 180):
            return
        self._mappa_giorno = giorno
        from alisai.config import DATA
        from alisai.tools.casa import _ha, aggiorna_mappa_notturna
        try:
            _ha()
        except RuntimeError:   # Home Assistant non configurato: niente da leggere
            return
        esito = aggiorna_mappa_notturna()
        (DATA / "casa_novita.txt").write_text(esito, encoding="utf-8")
        log.info("casa: %s", esito)

    notturna = False

    def _notte_ora(self) -> bool:
        """Vero se è la finestra notturna (di base dalle 03:00 per tre ore), l'ultima sessione è di più di 20 ore fa e nessuno usa Alisa da mezz'ora."""
        if not (self._c("attivo") and self._c("notte")) or (self.th and self.th.is_alive()):
            return False
        from alisai import notte
        if notte.occupata(self.core) in ("palestra", "wiki", "maratona"):   # in fila: prima la Palestra (la sua misura serve al cancello), poi Rebrain, poi la Wiki
            return False
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(self._c("ora_notte")))
        h0 = int(m[1]) * 60 + int(m[2]) if m else 180
        t = time.localtime()
        if not (h0 <= t.tm_hour * 60 + t.tm_min < h0 + 180):
            return False
        if time.time() - max([x.get("inizio", 0) for x in self.d["sessioni"]] or [0]) < 20 * 3600:
            return False
        try:
            r = self.core.memory._q("SELECT MAX(quando) AS m FROM cronologia")
            ultima = float(r[0]["m"] or 0) if r else 0.0
        except Exception:  # noqa: BLE001
            ultima = 0.0
        if (time.time() - ultima) / 60 < 30:
            return False
        return notte.serve(self.core, "rebrain")[0]   # solo se c'è abbastanza di nuovo, e nella notte dei lavori pesanti

    # ---------------------------------------------------------------- archivio delle proposte
    def _carica(self) -> dict:
        try:
            d = json.loads(FILE.read_text(encoding="utf-8-sig"))
            return {"proposte": d.get("proposte", []), "sessioni": d.get("sessioni", [])}
        except (OSError, ValueError):
            return {"proposte": [], "sessioni": []}

    def _salva(self):
        with self.lock:
            self.d["proposte"] = self.d["proposte"][-400:]
            self.d["sessioni"] = self.d["sessioni"][-20:]
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
            tmp.replace(FILE)

    def _c(self, k):
        return self.core.cfg.get_path("rebrain." + k, PRED[k])

    def _say(self, msg: str):
        with self.lock:
            self.s["log"].append({"t": time.time(), "m": msg})
            self.s["log"] = self.s["log"][-120:]
        log.info("rebrain: %s", msg)

    # ---------------------------------------------------------------- stato verso l'app
    def quadro(self, utente: str) -> dict:
        with self.lock:
            s = dict(self.s)
            vis = [p for p in self.d["proposte"] if p.get("chi", "") in ("", utente) or self._e_proprietario(utente)]   # il proprietario vede anche quelle sugli ospiti
        s["log"] = s["log"][-40:]
        s["pct"] = int(100 * s["fatto"] / s["totale"]) if s["totale"] else (100 if s["stato"] in ("finito", "interrotto") else 0)
        s["proposte"] = [dict(p, effetto=self._effetto(p), rischio=self._rischio(p)) for p in reversed(vis)]
        s["livelli"] = LIVELLI
        s["sessioni"] = [{k: x.get(k) for k in ("sid", "inizio", "fine", "stato", "nuove")} for x in reversed(self.d["sessioni"][-5:])]
        s["etichette"] = CATEGORIE
        s["tipi"] = {t: ETICHETTE[t] for t in TIPI}
        s["config"] = {k: self._c(k) for k in PRED}
        return s

    @staticmethod
    def _rischio(p: dict) -> int:
        """1 verde (tranquilla: aggiunge una cosa di contorno o una preferenza), 2 gialla (cambia come ti conosce o come risponde),
        3 rossa (tocca ricordi esistenti, regole di tutta la casa, lacune/regole comportamentali, scorciatoie o può contenere dati personali)."""
        mem, t = p.get("mem", ""), p["tipo"]
        if p.get("rischio_fisso"):
            return int(p["rischio_fisso"])
        if t in ("fondi", "scorciatoia", "correggi", "lacuna") or mem in ("carattere", "regola") or privacy.rischio(p.get("testo", "")):
            return 3
        if t in ("ricordo", "abitudine") and mem in ("fatto", "preferenza"):
            return 1
        return 2

    @staticmethod
    def _effetto(p: dict) -> dict:
        """Spiegazione in parole semplici di cosa cambia se si approva e se non si approva."""
        chi, t, mem = p.get("chi") or "tutta la casa", p["tipo"], p.get("mem", "")
        if t == "fondi":
            return {"si": f"I {len(p.get('ids', []))} ricordi diventano uno solo, con il testo qui sopra. Gli altri vengono disattivati (non cancellati) e li recuperi con «annulla».",
                    "no": "Restano doppi: occupano spazio nella sua mente e possono contraddirsi, e a volte darle risposte incoerenti."}
        if t == "correggi":
            if p.get("disattiva"):
                return {"si": "Questo ricordo viene disattivato (non cancellato): smette di comparire nei discorsi di AlisAI. Lo recuperi con «annulla».",
                        "no": "Resta tra i ricordi sempre presenti e continua a influenzare le sue risposte, anche quando non serve più."}
            return {"si": "Il ricordo viene riscritto con il testo qui sopra (il vecchio resta salvato: lo recuperi con «annulla»). AlisAI smette di fraintenderlo.",
                    "no": "Il ricordo resta com'è e AlisAI continua a ripetere ciò che dice, anche se non corrisponde più alla realtà."}
        if t == "scorciatoia":
            return {"si": f"Quando dici «{p.get('frase', '')}» seguirà direttamente queste istruzioni senza ragionare da capo: risposta più veloce e sempre uguale.",
                    "no": "Continua a ragionare ogni volta da zero: un po' più lenta, e la risposta può cambiare di volta in volta."}
        if t == "lacuna":
            return {"si": "Diventa un obiettivo che AlisAI tiene sempre presente: sa che gli manca questa cosa e ti aiuta a colmarla.",
                    "no": "Resta una cosa che non sa, e continuerà a non sapere dirti o fare a riguardo."}
        if mem in ("regola", "carattere"):
            return {"si": f"Entra nelle regole che AlisAI ha SEMPRE davanti ({chi}): da subito cambia il modo in cui risponde, anche in conversazioni nuove.",
                    "no": "Continua a rispondere come adesso: questo modo di fare non entra nella sua mente."}
        if mem in ("profilo", "persona", "preferenza", "obiettivo"):
            return {"si": f"Lo tiene sempre in mente su {chi}: risposte più personali e meno domande già fatte.",
                    "no": f"Non lo sa: dovrà ricavarlo ogni volta dai discorsi, o dovrai ridirglielo."}
        return {"si": "Lo ricorda e lo usa quando la domanda c'entra (non occupa spazio fisso).", "no": "Non lo ricorda: se serve dovrai ridirglielo."}

    # ---------------------------------------------------------------- avvio / arresto
    def avvia(self, utente: str, autonomia=None, notturna: bool = False) -> dict:
        try:
            self.livello = max(0, min(3, int(self._c("autonomia") if autonomia is None else autonomia)))
        except (TypeError, ValueError):
            self.livello = 1
        self.notturna = bool(notturna)
        self._scadute()
        if not self._c("attivo"):
            return {"ok": False, "errore": "Rebrain è spento nelle impostazioni."}
        with self.lock:
            if self.th and self.th.is_alive():
                return {"ok": False, "errore": "Una sessione è già in corso."}
            if _backend(self.core) is None:
                return {"ok": False, "errore": "Il modello locale del server non risponde: Rebrain usa solo quello."}
            self.stop_ev.clear()
            sid = uuid.uuid4().hex[:8]
            self.s = {"stato": "in corso", "fase": "Parto…", "fatto": 0, "totale": 0, "log": [], "inizio": time.time(), "fine": 0, "riepilogo": None, "sid": sid}
            self.th = threading.Thread(target=self._run, args=(sid, utente), daemon=True, name="rebrain")
            self.th.start()
        return {"ok": True}

    def _scadute(self, giorni: int = 7) -> int:
        """Le proposte rimaste in attesa più di una settimana si archiviano come scadute: la coda non cresce all'infinito e nessuno deve smaltirla a mano.
        Restano nell'elenco (stato «rifiutata», segnate scadute) e si possono riprendere."""
        limite, n = time.time() - giorni * 86400, 0
        with self.lock:
            for p in (getattr(self, "d", None) or {}).get("proposte", []):
                if p.get("stato") == "nuova" and 0 < float(p.get("creata") or 0) < limite:
                    p.update(stato="rifiutata", quando=time.time(), scaduta=True, motivo_rifiuto=f"scaduta: nessuno l'ha decisa in {giorni} giorni")
                    n += 1
        if n:
            self._salva()
            log.info("rebrain: %d proposte in attesa da più di %d giorni archiviate come scadute", n, giorni)
        return n

    def ferma(self):
        self.stop_ev.set()
        self._say("Interruzione richiesta…")

    def _app_aperta(self) -> bool:
        return any(getattr(c, "kind", "") == "web" for c in list(self.core.clients.values()))

    # ---------------------------------------------------------------- la sessione
    def _run(self, sid: str, utente: str):
        t0, nuove, esito = time.time(), [], "finito"
        limite = t0 + 60 * max(2, int(self._c("max_min") or 20))
        try:
            self._say("Raccolgo il materiale dalle fonti locali…")
            blocchi = self._raccogli()
            self.info = [x for x in blocchi if x.get("info")]
            blocchi = [x for x in blocchi if not x.get("info")]
            self.s["totale"] = len(blocchi)
            self._say(f"{len(blocchi)} blocchi da studiare, con il modello locale (limite {int(self._c('max_min'))} minuti).")
            sparita = 0.0
            for i, b in enumerate(blocchi):
                if self.stop_ev.is_set():
                    esito = "interrotto"; break
                if time.time() > limite:
                    self._say("Tempo massimo raggiunto: mi fermo qui."); esito = "interrotto"; break
                if not self.notturna and not self._app_aperta():
                    sparita = sparita or time.time()
                    if time.time() - sparita > 60:
                        self._say("L'app è chiusa: mi fermo per non occupare il server."); esito = "interrotto"; break
                else:
                    sparita = 0.0
                self.s["fase"] = b["etichetta"]
                try:
                    nuove += self._studia(b)
                except Exception as ex:  # noqa: BLE001
                    log.warning("rebrain: blocco saltato (%s)", ex, exc_info=True)
                    self._say(f"Blocco «{b['etichetta']}» saltato ({str(ex)[:60]}).")
                self.s["fatto"] = i + 1
            if esito == "finito":
                self.s["fase"] = "Controllo i ricordi doppi…"
                nuove += self._doppi()
                nuove += self._incoerenti()
                nuove += self._lacune_dispositivi()
                nuove += self._tic()
                self.s["fase"] = "Applico le cose tranquille…"
                self._auto(nuove)
                self.s["fase"] = "Provo le regole di tono con la Palestra…"
                self._cancello(nuove)
        except Exception as ex:  # noqa: BLE001
            log.exception("rebrain: errore")
            esito = "errore"; self._say(f"Errore: {str(ex)[:100]}")
        finally:
            try:   # libera subito il modello dalla memoria del server
                b = _backend(self.core)
                if b is not None and self.core.brain._ka(b) not in ("24h", "-1"):   # sulla scheda dedicata il modello resta: è lo stesso che risponde di giorno
                    b.chat({"model": b.model, "stream": False, "keep_alive": 0, "messages": [{"role": "user", "content": "ok"}], "options": {"num_predict": 1}})
            except Exception:  # noqa: BLE001
                pass
        riepilogo = self._riepilogo(nuove, esito, time.time() - t0)
        with self.lock:
            self.s.update(stato=esito, fase="Fatto" if esito == "finito" else esito.capitalize(), fine=time.time(), riepilogo=riepilogo)
            self.d["sessioni"].append({"sid": sid, "inizio": t0, "fine": time.time(), "stato": esito, "nuove": len(nuove), "utente": utente})
        self._salva()

    # ---------------------------------------------------------------- raccolta (nessun modello qui)
    def _raccogli(self) -> list[dict]:
        out: list[dict] = []
        for nome, fn in (("cronologia", self._b_cronologia), ("ricordi", self._b_ricordi), ("archivio", self._b_archivio), ("log", self._b_log),
                         ("nas", self._b_nas), ("dispositivi", self._b_dispositivi)):
            if nome == "ricordi" and not self._c("cronologia"):
                pass
            elif nome != "ricordi" and not self._c(nome):
                continue
            try:
                bl = fn()
                if nome in ("archivio", "log", "nas", "dispositivi") and not self._c("ricco"):   # fonti solo informative: il modello piccolo qui inventava, quindi niente proposte
                    for x in bl:
                        x["info"] = True
                self._say(f"{nome}: {len(bl)} blocchi.")
                out += bl
            except Exception as ex:  # noqa: BLE001
                log.warning("rebrain: fonte %s non letta", nome, exc_info=True)
                self._say(f"{nome}: non riesco a leggerla ({str(ex)[:50]}).")
        return out

    def _proprietario(self) -> str:
        return str(self.core.cfg.get("nome_utente") or "l'utente")

    def _e_proprietario(self, utente: str) -> bool:
        return (utente or "").strip().lower() in ("", self._proprietario().lower())

    def _b_cronologia(self) -> list[dict]:
        m, tg = self.core.memory, bool(self._c("telegram"))
        righe = list(reversed(m._q("SELECT ruolo, testo, canale FROM cronologia ORDER BY id DESC LIMIT ?", (int(self._c("cronologia_n")),))))
        righe = [r for r in righe if (r["canale"] or "") != "chiamata_ia"]   # chiamate con un'altra IA: non dicono niente sul proprietario
        prop, per_chi, chi = self._proprietario(), {}, None
        saltati = 0
        for r in righe:
            if (r["canale"] or "") in ("telegram", "discord") and not tg:
                saltati += 1
                continue
            t = r["testo"] or ""
            if r["ruolo"] == "utente":
                mm = re.match(r"^\[(.{1,30}?)\] (.*)", t, re.S)
                chi, t = (mm.group(1), mm.group(2)) if mm else (prop, t)
            t = _pulisci(re.sub(r"\s*\[allegati:.*\]$", "", t))
            if t is None or _di_sviluppo(t):
                saltati += 1
                continue
            self.nomi.add(chi or prop)
            per_chi.setdefault(chi or prop, []).append(f"{'UTENTE' if r['ruolo'] == 'utente' else 'ALISAI'}: {t[:280]}")
        if saltati:
            self._say(f"cronologia: {saltati} messaggi non letti (dati riservati o Telegram spento).")
        blocchi = []
        for chi, msgs in per_chi.items():
            for i in range(0, len(msgs), 14):
                pezzo = msgs[i:i + 14]
                if len(pezzo) >= 4:
                    blocchi.append({"fonte": "cronologia", "etichetta": f"Conversazioni con {chi}", "chi": chi, "testo": "\n".join(pezzo),
                                    "hint": "Sono messaggi recenti tra la persona e AlisAI: cerca com'è meglio risponderle, cosa chiede spesso, cosa le piace, "
                                            "dove AlisAI è stata troppo robotica o lenta, cosa non ha capito."})
        blocchi = blocchi[-10:]
        ripetute = self._ricorrenti(righe, tg)
        if ripetute:
            blocchi.append({"fonte": "cronologia", "etichetta": "Domande ricorrenti", "chi": prop, "testo": ripetute, "info": True,
                            "hint": "Sono domande che tornano più volte (con quante volte): proponi 'scorciatoia' solo per quelle ripetibili."})
        return blocchi

    def _ricorrenti(self, righe, tg: bool) -> str:
        cont: Counter = Counter()
        for r in righe:
            if r["ruolo"] == "utente" and ((r["canale"] or "") not in ("telegram", "discord") or tg):
                t = _norma(re.sub(r"^\[.{1,30}?\] ", "", r["testo"] or ""))
                if 8 <= len(t) <= 120:
                    cont[t] += 1
        top = [(t, n) for t, n in cont.most_common(8) if n >= 3]
        return "\n".join(f"- ({n}×) {_pulisci(t) or ''}" for t, n in top if _pulisci(t))

    def _b_ricordi(self) -> list[dict]:
        rows = self.core.memory._q("SELECT id, testo, tipo, chi FROM fatti WHERE attivo=1 ORDER BY chi, tipo, id")
        blocchi, per = [], {}
        for r in rows:
            per.setdefault(r["chi"] or "", []).append(r)
        for chi, rs in per.items():
            for i in range(0, len(rs), 25):
                pezzo = [r for r in rs[i:i + 25] if _pulisci(r["testo"]) is not None and not _di_sviluppo(r["testo"])]
                if len(pezzo) >= 3:
                    blocchi.append({"fonte": "ricordi", "modo": "fusioni", "etichetta": "Ricordi da riordinare" + (f" ({chi})" if chi else " (di casa)"),
                                    "chi": chi, "righe": pezzo, "testo": "\n".join(f"[{r['id']}] {_pulisci(r['testo'])[:240]}" for r in pezzo)})
        return blocchi[:4]

    def _apri_db(self, nome: str):
        p = DATA / nome
        if not p.exists():
            return None
        return sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, timeout=5)

    def _b_archivio(self) -> list[dict]:
        con = self._apri_db("archivio.db")
        if con is None:
            return []
        try:
            rows = con.execute("SELECT domanda, file_ids FROM consultazioni ORDER BY id DESC LIMIT 60").fetchall()
        except sqlite3.Error:
            return []
        finally:
            pass
        con.close()
        senza = [_pulisci(d) for d, f in rows if not (f or "").strip("[] ")]
        trovate = [_pulisci(d) for d, f in rows if (f or "").strip("[] ")]
        senza, trovate = [x for x in senza if x][:15], [x for x in trovate if x][:15]
        if not senza and not trovate:
            return []
        t = ("Domande all'archivio dei documenti SENZA risultato (lacune):\n" + "\n".join(f"- {x[:120]}" for x in senza) + "\n\nDomande con risultato:\n" +
             "\n".join(f"- {x[:120]}" for x in trovate))
        return [{"fonte": "archivio", "etichetta": "Ricerche nell'archivio", "chi": self._proprietario(), "testo": t,
                 "hint": "Sono le ultime ricerche nell'archivio dei documenti (solo le domande, mai il contenuto). Cerca lacune (cosa non trova) e interessi ricorrenti."}]

    def _b_log(self) -> list[dict]:
        p = DATA / "alisai.log"
        if not p.exists():
            return []
        with open(p, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 300_000))
            righe = f.read().decode("utf-8", "replace").splitlines()
        cont: Counter = Counter()
        for r in righe[-1500:]:
            if RX_ERR.search(r):
                msg = re.sub(r"^\S+ \S+ ", "", r)
                msg = re.sub(r"\d+", "N", msg)[:140]
                cont[msg] += 1
        top = [(m, n) for m, n in cont.most_common(10) if _pulisci(m)]
        if not top:
            return []
        return [{"fonte": "log", "etichetta": "Problemi ricorrenti nei log", "chi": "", "testo": "\n".join(f"- ({n}×) {_pulisci(m)}" for m, n in top),
                 "hint": "Sono errori e avvisi ricorrenti nel registro tecnico di AlisAI. Proponi 'lacuna' (cosa non funziona o manca) o 'tono' se riguardano le risposte; niente soluzioni di programmazione."}]

    def _b_nas(self) -> list[dict]:
        con = self._apri_db("nas.db")
        if con is None:
            return []
        try:
            tipi = con.execute("SELECT tipo, COUNT(*) FROM f GROUP BY tipo").fetchall()
            anni = con.execute("SELECT strftime('%Y', mtime, 'unixepoch') a, COUNT(*) FROM f WHERE tipo='foto' GROUP BY a ORDER BY a DESC LIMIT 8").fetchall()
            cart = [n for (n,) in con.execute("SELECT nome FROM d ORDER BY percorso LIMIT 400").fetchall()]
        except sqlite3.Error:
            return []
        finally:
            con.close()
        cart = [c for c in cart if c and not privacy.RISERVATO.search(c) and not privacy.FILE_PERSONALE.search(c) and not privacy.rischio(c)][:50]
        t = (f"File indicizzati per tipo: {', '.join(f'{a}: {n}' for a, n in tipi)}\nFoto per anno: {', '.join(f'{a}: {n}' for a, n in anni)}\n"
             f"Nomi di alcune cartelle: {', '.join(cart)}")
        return [{"fonte": "nas", "etichetta": "Cosa c'è sul NAS (solo nomi e date)", "chi": self._proprietario(), "testo": t,
                 "hint": "Sono solo nomi di cartelle e numeri: nessun contenuto di file. Deduci al massimo interessi o argomenti (hobby, progetti, viaggi) "
                         "come 'ricordo' o 'lacuna', senza esagerare."}]

    def _b_dispositivi(self) -> list[dict]:
        righe = []
        for d in self.core.memory.devices()[:40]:
            righe.append(f"- {d['alias'] or d['nome'] or 'senza nome'} ({d['produttore'] or '?'})")
        try:
            import requests

            from alisai.tools.casa import _ha
            url, h = _ha()
            stati = requests.get(f"{url}/api/states", headers=h, timeout=5).json()
            dom = Counter(s["entity_id"].split(".")[0] for s in stati)
            nomi = [s["attributes"].get("friendly_name", s["entity_id"]) for s in stati
                    if s["entity_id"].split(".")[0] in ("light", "switch", "climate", "cover", "media_player", "vacuum", "lock")][:40]
            righe.append("Home Assistant: " + ", ".join(f"{k} {n}" for k, n in dom.most_common(8)))
            righe.append("Dispositivi di casa: " + ", ".join(nomi))
        except Exception:  # noqa: BLE001
            self._say("dispositivi: Home Assistant non risponde, uso solo la rete.")
        if not righe:
            return []
        return [{"fonte": "dispositivi", "etichetta": "Dispositivi in rete e in casa", "chi": "", "testo": "\n".join(righe)[:2400],
                 "hint": "Sono i dispositivi di casa: AlisAI ne ha già l'elenco completo, quindi NON proporre ricordi del tipo «la casa dispone di…». "
                         "Proponi solo 'lacuna' per i dispositivi senza un nome chiaro o doppi."}]

    # ---------------------------------------------------------------- studio di un blocco con il modello locale
    def _modello(self, system: str, utente: str) -> dict:
        b = _backend(self.core, "rebrain")
        if b is None:
            raise RuntimeError("modello locale non disponibile")
        with self.core.brain._lease(b.label, b.model, "🌙 Rebrain"):   # la scheda che lavora si vede «per 🌙 Rebrain» nel pannello, nel quadratino e in «In uso»
            suo = str(self._c("modello") or "").strip()
            stesso = not suo or suo == b.model   # lo stesso modello che risponde di giorno: stesse opzioni e stessa permanenza, così non viene ricaricato né scaricato
            r = b.chat({"model": suo or b.model, "stream": False, "think": False, "format": "json", "keep_alive": self.core.brain._ka(b) if stesso else "2m",
                        "options": {"temperature": 0.2, "num_ctx": b.num_ctx if stesso else 4096, **((self.core.brain.llm_opzioni or {}) if stesso else {})},
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": utente[:5000]}]})
        grezzo = r.get("message", {}).get("content", "{}")
        try:
            return json.loads(grezzo)
        except ValueError:
            return {}

    def _studia(self, b: dict) -> list[dict]:
        prop = self._proprietario()
        if b.get("modo") == "fusioni":
            d = self._modello(PROMPT_FUSIONI, b["testo"])
            validi = {r["id"]: r for r in b["righe"]}
            nuove = []
            for g in (d.get("gruppi") or [])[:4]:
                ids = [int(i) for i in g.get("ids", []) if str(i).lstrip("-").isdigit() and int(i) in validi]
                testo = self._alias(str(g.get("testo", "")).strip().rstrip("."))
                # la versione unica deve davvero somigliare a uno dei ricordi (niente invenzioni) e non avere residui come «[7]»
                if (len(set(ids)) >= 2 and 8 <= len(testo) <= 260 and not SENSIBILE.search(testo) and not re.search(r"\[\d+\]", testo)
                        and max(_simili(testo, validi[i]["testo"]) for i in ids) > .55):
                    nuove.append(self._aggiungi({"tipo": "fondi", "mem": validi[ids[0]]["tipo"], "chi": validi[ids[0]]["chi"], "testo": testo, "ids": sorted(set(ids)),
                                                 "motivo": "Ricordi simili: " + " | ".join(validi[i]["testo"][:70] for i in sorted(set(ids))), "fonte": b["fonte"]}))
            return [n for n in nuove if n]
        sistema = (PROMPT.replace("@FONTE@", b["fonte"]).replace("@SU@", f"di {b['chi']}" if b.get("chi") else "sulla casa")
                   .replace("@HINT@", b.get("hint", "")).replace("Massimo 3 proposte", f"Massimo {self._max_prop()} proposte"))
        d = self._modello(sistema, b["testo"])
        nuove = []
        for v in (d.get("proposte") or [])[:self._max_prop()]:
            if isinstance(v, dict):
                n = self._normalizza(v, b)
                if n:
                    n = self._aggiungi(n)
                    if n:
                        nuove.append(n)
        return nuove

    def proponi_sessione(self, chi: str, materiale: str, etichetta: str) -> int:
        """Proposte dalle frasi dette da una persona in una sessione di apprendimento (Discord, avviata dal proprietario).
        Stesse regole di sempre: ogni proposta ha una citazione identica alle sue frasi, niente dati sensibili, la approva il proprietario."""
        b = {"fonte": f"Discord · {etichetta}", "chi": chi, "testo": materiale[:5000],
             "hint": "Sono frasi dette a voce in una stanza vocale da questa persona (un ospite): proponi solo ricordi stabili che la riguardano."}
        nuove = self._studia(b)
        for p in nuove:
            p["motivo"] = p.get("motivo", "").replace("Hai scritto:", "Ha detto:")
            p["sessione"] = etichetta
        if nuove:
            self._salva()
        return len(nuove)

    def _alias(self, testo: str) -> str:
        """I soprannomi con cui ti chiami (Tommy, Tom…) tornano al nome vero: impostazione «alias» (Tommy=Tommaso;…).
        Non sostituisce se la frase parla proprio di come chiamarti o se creerebbe ripetizioni («Tommaso o Tommaso»)."""
        if re.search(r"\b(chiamat[oaie]|chiamarmi|soprannom\w*|alias)\b", testo or "", re.I):
            return testo
        orig = testo
        for coppia in str(self._c("alias") or "").split(";"):
            if "=" in coppia:
                a, n = (x.strip() for x in coppia.split("=", 1))
                if a and n:
                    testo = re.sub(rf"\b{re.escape(a)}\b", n, testo, flags=re.I)
        if re.search(r"\b(\w+)\s+(?:o|e|oppure)\s+\1\b", testo, re.I):
            return orig
        return testo

    def _normalizza(self, v: dict, b: dict) -> dict | None:
        tipo = str(v.get("tipo", "")).strip().lower()
        if tipo not in ("ricordo", "tono", "abitudine", "lacuna") or b.get("info"):   # niente scorciatoie scritte dal modello: risposte finte fisse
            return None
        if b.get("fonte") == "dispositivi" and tipo != "lacuna":   # l'elenco dei dispositivi c'è già (mappa e inventario di casa): «la casa dispone di…» è solo peso
            return None
        cit = str(v.get("citazione", "")).strip()
        if _di_sviluppo(cit) or _di_sviluppo(str(v.get("testo", ""))):   # sessioni di sviluppo: niente ricordi
            return None
        if guardia.avvelenato(str(v.get("testo", ""))) or guardia.discorso_a_lei(cit):   # prediche rivolte a lei (anche di altre IA): non sono ricordi
            return None
        if len(cit) < 8 or _norma(cit) not in _norma(b["testo"]):   # senza una frase vera del materiale è un'invenzione
            return None
        testo = self._alias(str(v.get("testo", "")).strip().rstrip("."))
        # Scarta osservazioni meta-conversazionali inutili, frasi troncate, tautologie o citazioni intime
        if re.search(
            r"\b(non ha capito che|ha chiesto esplicitamente|ripet(?:e|ono|uto|ute|endo)|continua a ripetere|"
            r"per confermare o riacquistare|non può raggiungere|smetta di rispondere|in bagno\s*,?\s*nuda)\b|"
            r"\b(\w+)\s+(?:o|e|oppure)\s+\2\b|"
            r"\b(?:e|o|di|da|in|con|su|per|tra|fra|che|non|un|una|il|lo|la)\s*$",
            testo,
            re.I,
        ):
            return None
        v["motivo"] = f"Hai scritto: «{cit[:110]}»"
        mem = str(v.get("mem", "")).strip().lower()
        mem = mem if mem in TIPI else MEM_DI[tipo]
        if tipo == "tono" and not RX_ISTRUZIONE.search(testo):
            # «Tizio reagisce male», «Caio usa parole forti»: è com'è fatta una persona, non una cosa da fare. Come regola starebbe nel prompt senza dire niente
            tipo, mem = "abitudine", "persona"
        if tipo == "tono" and mem not in ("regola", "carattere"):
            mem = "regola"
        if tipo == "lacuna":
            mem = "obiettivo"
        chi = str(v.get("chi", "") or "").strip()
        noti = {x for x in (b.get("chi"), self._proprietario(), *privacy.NOMI, *self.nomi) if x}
        chi = next((n for n in noti if n.lower() == chi.lower()), None) or next((n for n in noti if re.search(rf"\b{re.escape(n)}\b", testo)), b.get("chi") or "")
        if mem not in PERSONALI or chi.lower() in ("", "casa", "tutti"):
            chi = chi if mem in PERSONALI else ""
        if mem == "fatto" and chi and chi.lower() != self._proprietario().lower() and re.match(rf"\s*{re.escape(chi)}\b", testo, re.I):
            mem = "persona"   # una frase che comincia col nome di qualcuno parla di lui: resta sua (prima diventava un «fatto di casa», visibile a tutti e doppio)
        if mem in ("fatto", "carattere"):
            chi = ""
        n = {"tipo": tipo, "mem": mem, "chi": chi, "motivo": str(v.get("motivo", ""))[:160], "fonte": b["fonte"]}
        if tipo == "scorciatoia":
            frase, istr = str(v.get("frase", "")).strip()[:100], str(v.get("istruzioni", "")).strip()[:300]
            if len(frase) < 6 or len(istr) < 10 or SENSIBILE.search(frase + istr) or privacy.rischio(frase + istr):
                return None
            n.update(frase=frase.lower(), testo=istr, mem="")
            return n
        if not (8 <= len(testo) <= 260) or SENSIBILE.search(testo) or any(x in privacy.ALTO for x in privacy.rischio(testo)):
            return None
        n["testo"] = testo
        return n

    def _aggiungi(self, n: dict) -> dict | None:
        """Mette la proposta in coda, salvo doppioni di ricordi già presenti o di proposte ancora aperte."""
        with self.lock:
            confronto = n["testo"]
            if n["tipo"] not in ("fondi", "scorciatoia", "correggi"):
                for r in self.core.memory._q("SELECT testo FROM fatti WHERE attivo=1 AND (chi='' OR chi=?) LIMIT 400", (n["chi"],)):
                    if _simili(r["testo"], confronto) > .8:
                        return None
            for p in self.d["proposte"]:
                if n["tipo"] == "fondi" and p["tipo"] == "fondi" and p["stato"] in ("nuova", "pausa") and set(p["ids"]) & set(n["ids"]):
                    return None
                if p["stato"] in ("nuova", "pausa", "approvata", "applicata") and p["tipo"] == n["tipo"] and _simili(p["testo"], confronto) > .8 and p.get("chi") == n["chi"]:
                    return None
                if p["stato"] == "rifiutata" and _simili(p["testo"], confronto) > .85:   # quello che hai già rifiutato non torna
                    return None
            n.update(v=2, id=uuid.uuid4().hex[:10], stato="nuova", creata=time.time(), sid=self.s.get("sid", ""))
            self.d["proposte"].append(n)
        self._salva()
        self._say(f"Proposta: {CATEGORIE[n['tipo']]} — {n['testo'][:70]}")
        return n

    # ---------------------------------------------------------------- controlli senza modello
    def _doppi(self) -> list[dict]:
        rows = self.core.memory._q("SELECT id, testo, tipo, chi FROM fatti WHERE attivo=1 ORDER BY id")
        visti, nuove = set(), []
        rad = {r["id"]: _radici(r["testo"]) for r in rows}
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                if (a["id"], b["id"]) in visti or a["chi"] != b["chi"] or a["tipo"] != b["tipo"]:
                    continue
                ra, rb = rad[a["id"]], rad[b["id"]]
                jac = len(ra & rb) / max(1, len(ra | rb))
                if _simili(a["testo"], b["testo"]) > .72 or (len(ra) >= 4 and jac > .7):
                    visti.add((a["id"], b["id"]))
                    tieni = a if len(a["testo"]) >= len(b["testo"]) else b
                    n = {"tipo": "fondi", "mem": a["tipo"], "chi": a["chi"], "testo": tieni["testo"], "ids": [a["id"], b["id"]],
                         "motivo": "due ricordi quasi uguali", "fonte": "ricordi"}
                    if _simili(a["testo"], b["testo"]) > .9:
                        n["rischio_fisso"] = 1   # praticamente identici: l'unione è sicura (i vecchi restano disattivati e si recuperano con «annulla»)
                    n = self._aggiungi(n)
                    if n:
                        nuove.append(n)
            if len(nuove) >= 6:
                break
        return nuove

    NEGATIVO = re.compile(r"(?i)\b(?:non\s+(?:si\s+)?(?:connett\w+|collega\w*|funzion\w+|riesc\w+|è\s+(?:ancora\s+)?(?:collegat\w+|attiv\w+|disponibil\w+|configurat\w+))|bloccat\w+|disattivat\w+|non\s+va\b|non\s+disponibil\w+)")
    EFFIMERO = re.compile(r"(?i)\b(?:ripete|ha\s+(?:appena\s+)?chiesto|chiede|richiede|sta\s+chiedendo)\b[^.]{0,60}\b(?:esplicitamente|di\s+nuovo|ancora)\b|\b(?:ripete|ripetono|ripetuto|ripetute)\b")
    DURATURO = re.compile(r"(?i)\b(?:sempre|mai|ogni\s+volta|preferisce|vuole\s+che|odia|ama|si\s+chiama|abita|lavora)\b")

    def _servizi_attivi(self) -> dict[str, bool]:
        """Quali collegamenti funzionano DAVVERO adesso (per confrontarli con ciò che dicono i ricordi)."""
        c, out = self.core, {}
        d = str(getattr(getattr(c, "discord", None), "stato", "") or "")
        out["discord"] = bool(d) and not re.match(r"(?i)spento|connessione|errore|libreria", d)
        try:
            from alisai import telegram
            out["telegram"] = bool(telegram.chats())
        except Exception:  # noqa: BLE001
            pass
        out["home assistant"] = bool(os.environ.get("HA_TOKEN"))
        try:
            out["claude"] = bool(c.brain.claude_available)
        except Exception:  # noqa: BLE001
            pass
        return out

    def _incoerenti(self) -> list[dict]:
        """Senza modello: propone di correggere i ricordi che dicono «X non funziona / è bloccato» mentre X funziona, e di disattivare quelli che sono solo
        una richiesta di un momento («ripete esplicitamente la richiesta di…»). Mai applica da solo sopra il livello scelto; tutto è annullabile."""
        attivi = self._servizi_attivi()
        nuove = []
        for r in self.core.memory._q("SELECT id, testo, tipo, chi FROM fatti WHERE attivo=1 AND tipo IN ('profilo','regola','fatto','preferenza','obiettivo','persona') ORDER BY id"):
            t = r["testo"] or ""
            n = None
            for nome, vivo in attivi.items():
                if vivo and re.search(rf"(?i)\b{re.escape(nome)}\b", t) and self.NEGATIVO.search(t) and "funziona ed è attivo" not in t:
                    n = {"tipo": "correggi", "mem": r["tipo"], "chi": r["chi"], "ids": [r["id"]], "testo": t.rstrip(". ") + f". Il collegamento di AlisAI a {nome.title() if nome != 'home assistant' else 'Home Assistant'} funziona ed è attivo.",
                         "orig": t, "motivo": f"Dice che {nome} non funziona, ma adesso è collegato", "fonte": "controllo coerenza", "rischio_fisso": 2}
                    break
            if n is None and r["tipo"] in ("regola", "carattere", "fatto", "profilo", "persona", "preferenza", "obiettivo") and guardia.avvelenato(t):   # predica di un'altra IA (o discorso lungo) salvata come ricordo: da disattivare
                n = {"tipo": "correggi", "mem": r["tipo"], "chi": r["chi"], "ids": [r["id"]], "testo": t, "disattiva": True,
                     "orig": t, "motivo": "Sembra un discorso rivolto a me (forse di un'altra IA), non un fatto o una regola tua", "fonte": "controllo coerenza", "rischio_fisso": 2}
            if n is None and self.EFFIMERO.search(t) and not self.DURATURO.search(t):
                n = {"tipo": "correggi", "mem": r["tipo"], "chi": r["chi"], "ids": [r["id"]], "testo": t, "disattiva": True,
                     "orig": t, "motivo": "È la richiesta di un momento, non qualcosa da ricordare per sempre", "fonte": "controllo coerenza", "rischio_fisso": 2}
            if n:
                p = self._aggiungi(n)
                if p:
                    nuove.append(p)
            if len(nuove) >= 8:
                break
        return nuove

    def _max_prop(self) -> int:
        """Con un modello grande («modalità ricca») si accettano più proposte per blocco e anche le fonti che col modello piccolo erano solo informative."""
        return 6 if self._c("ricco") else 3

    def _tic(self) -> list[dict]:
        """Rilegge le ultime risposte di AlisAI e, se ripete sempre gli stessi tic robotici, propone una regola di tono (senza modello)."""
        from alisai import stile
        tg = bool(self._c("telegram"))
        righe = self.core.memory._q("SELECT testo, canale FROM cronologia WHERE ruolo='alisai' ORDER BY id DESC LIMIT 200")
        testi = [r["testo"] for r in righe if (r["canale"] or "") != "telegram" or tg]
        nuove = []
        for tic, n in stile.conta_tic(testi).most_common(3):
            if n >= 5:
                p = self._aggiungi({"tipo": "tono", "mem": "regola", "chi": self._proprietario(), "testo": stile.REGOLE_TIC[tic],
                                    "motivo": f"Nelle ultime {len(testi)} risposte l'ho fatto {n} volte", "fonte": "stile"})
                if p:
                    nuove.append(p)
        return nuove

    def _lacune_dispositivi(self) -> list[dict]:
        if not self._c("dispositivi"):
            return []
        senza = [d for d in self.core.memory.devices() if not d["alias"] and not d["nome"]]
        if len(senza) < 2:
            return []
        marche = Counter((d["produttore"] or "sconosciuto") for d in senza)
        t = f"In rete ci sono {len(senza)} dispositivi senza nome ({', '.join(f'{m} {n}' for m, n in marche.most_common(4))}): vanno riconosciuti e battezzati"
        n = self._aggiungi({"tipo": "lacuna", "mem": "obiettivo", "chi": "", "testo": t, "motivo": "AlisAI non sa dire cosa siano", "fonte": "dispositivi"})
        return [n] if n else []

    def _auto(self, nuove: list[dict]):
        """Applica da sola le proposte fino al livello di rischio scelto, le segna come automatiche (annullabili) e avvisa in chat."""
        livello = getattr(self, "livello", 1)
        fatte: list[dict] = []
        for p in nuove:
            if livello and p["stato"] == "nuova" and self._rischio(p) <= livello:
                try:
                    with self.lock:
                        self._applica(p, p.get("chi", ""))
                        p.update(stato="applicata", quando=time.time(), auto=True)
                    fatte.append(p)
                except Exception as ex:  # noqa: BLE001
                    log.debug("rebrain: auto non riuscita (%s)", ex)
        if not fatte:
            return
        self._salva()
        self._say(f"Applicate da sola {len(fatte)} proposte.")
        for c in list(self.core.clients.values()):
            if getattr(c, "kind", "") != "web":
                continue
            mie = [p for p in fatte if p.get("chi", "") in ("", getattr(c, "user", ""))]
            if mie:
                try:
                    c.send({"type": "message", "role": "system", "final": True,
                            "text": f"🔁 Rebrain ha applicato da solo {len(mie)} cose: " + "; ".join(p["testo"][:80] for p in mie[:5]) +
                                    ". Puoi annullarle in Impostazioni → Memoria e Mente → Sogno REM."})
                except Exception:  # noqa: BLE001
                    pass

    def _cancello(self, nuove: list[dict], massimo: int = 3):
        """Le regole di tono non si decidono a occhio: si PROVANO con la Palestra. Se non peggiorano nessuna prova (e non sono vietate) entrano da sole
        (annullabili); se ne peggiorano una vengono scartate; se la prova non è possibile aspettano il tuo parere. Al massimo `massimo` a notte."""
        livello = getattr(self, "livello", 1)
        if livello == 0 or (not self.notturna and livello < 2):   # «decido io» vale sempre, anche di notte
            return
        from alisai import palestra
        provate = 0
        for p in nuove:
            if provate >= massimo or self.stop_ev.is_set():
                break
            if p["tipo"] != "tono" or p["stato"] != "nuova":
                continue
            if palestra.VIETATE.search(p["testo"]) or len(p["testo"]) > 220:   # toglierebbe capacità o tocca dati e sicurezza: scartata senza disturbarti
                p.update(stato="rifiutata", quando=time.time(), motivo_rifiuto="regola non ammessa")
                self._say(f"Regola di tono non ammessa, scartata: {p['testo'][:60]}")
                continue
            provate += 1
            try:
                v = palestra.valuta_regola(self.core, p["testo"], self.stop_ev)
            except Exception as ex:  # noqa: BLE001
                log.debug("rebrain: cancello Palestra non riuscito (%s)", ex)
                continue
            if v.get("ok"):
                try:
                    with self.lock:
                        self._applica(p, p.get("chi", ""))
                        p.update(stato="applicata", quando=time.time(), auto=True, gate=v)
                    self._say(f"Regola di tono provata e applicata ({v['prima']}→{v['dopo']} prove): {p['testo'][:60]}")
                except Exception as ex:  # noqa: BLE001
                    log.debug("rebrain: applicazione dopo cancello (%s)", ex)
            elif v.get("regressioni"):
                p.update(stato="rifiutata", quando=time.time(), gate=v, motivo_rifiuto="peggiorava le prove della Palestra")
                self._say(f"Regola di tono scartata (peggiorava le prove): {p['testo'][:60]}")
        if provate:
            self._salva()

    # parole troppo generiche per dire che due proposte parlano della stessa cosa
    _STOP = {"alisai", "alisa", "chiede", "chiedere", "richiede", "richiedono", "ripete", "ripetere", "esplicitamente", "vuole",
             "preferisce", "sempre", "spesso", "questo", "questa", "quella", "tutti", "nessuno", "volte", "invece", "quando", "perché"}

    @classmethod
    def _parole(cls, t: str) -> set:
        return {w for w in re.findall(r"[a-zàèéìòù]{5,}", (t or "").lower()) if w not in cls._STOP}

    def _gruppi(self, props: list[dict]) -> list[list[dict]]:
        """Proposte che parlano della stessa cosa (anche se dicono il contrario) si presentano insieme: una decisione sola."""
        gruppi: list[dict] = []
        for p in props:
            w = self._parole(p["testo"])
            for g in gruppi:
                comuni = w & g["w"]   # confronto solo con la prima del gruppo (niente catene che uniscono tutto)
                if len(g["p"]) < 4 and (any(len(x) >= 8 for x in comuni) or len(comuni) >= 2 or _simili(p["testo"], g["p"][0]["testo"]) > .55):
                    g["p"].append(p)
                    break
            else:
                gruppi.append({"p": [p], "w": set(w)})
        return [g["p"] for g in gruppi]

    def _consiglio(self, p: dict, n_gruppo: int) -> tuple[str, str]:
        """(simbolo, perché): cosa farei io, in una frase. Prudente: nel dubbio non spinge verso il sì."""
        t, testo = p["tipo"], p.get("testo", "")
        if n_gruppo > 1:
            return "🤔", f"Ci sono {n_gruppo} proposte simili, forse in contrasto: decidi una volta sola per tutte"
        if _di_sviluppo(testo) or _di_sviluppo(p.get("citazione", "")) or re.search(r"\b(?:funzion[ei]|struttura|codice|script|modulo)\b", testo, re.I):
            return "❌", "Riguarda il lavoro di sviluppo, non la vita di casa: non serve ricordarlo"
        if t == "lacuna":
            return "❌", "Non cambia come risponde: è solo un appunto di cosa manca. Lo gestisco io da sviluppo"
        if "ultime 200 risposte" in (p.get("motivo", "") or "") or "Nelle ultime" in (p.get("motivo", "") or ""):
            return "✅", "È basata su dati veri (successo davvero più volte)"
        if self._rischio(p) == 1:
            return "✅", "Innocua: aggiunge una cosa su di te, la togli con «annulla»"
        if t == "tono":
            return "🤔", "Cambia il modo di rispondere: va bene solo se è davvero come lo vuoi"
        return "🤔", "Decidi tu: tocca come ti conosce"

    def da_decidere(self, massimo: int = 3) -> list[dict]:
        """Le proposte che aspettano il tuo parere, già raggruppate e spiegate: a ognuna una frase semplice, cosa cambia se dici sì/no e un consiglio."""
        with self.lock:
            # al mattino solo quelle nate di recente: le vecchie restano in coda (e in Impostazioni), non si rovesciano tutte addosso a te
            attesa = [p for p in self.d["proposte"] if p["stato"] == "nuova" and p.get("v") == 2 and time.time() - p.get("creata", 0) < 3 * 86400]
        attesa.sort(key=lambda p: (self._rischio(p), -p.get("creata", 0)))
        out = []
        for g in self._gruppi(attesa)[:massimo]:
            p = g[0]
            simb, perche = self._consiglio(p, len(g))
            eff = self._effetto(p)
            out.append({"ids": [x["id"] for x in g], "id": p["id"], "testo": p["testo"], "tipo": p["tipo"], "categoria": CATEGORIE.get(p["tipo"], p["tipo"]),
                        "rischio": self._rischio(p), "motivo": p.get("motivo", ""), "citazione": p.get("citazione", ""), "si": eff["si"], "no": eff["no"],
                        "consiglio": simb, "perche": perche, "altre": [x["testo"] for x in g[1:]]})
        return out

    def sommario_notte(self) -> dict:
        """Per il rapporto del mattino: cosa ha fatto l'ultima sessione (se di meno di 18 ore fa)."""
        self._scadute()   # le proposte rimaste in attesa troppo a lungo scadono da sole (segnate «scaduta», niente si cancella)
        with self.lock:
            sess = self.d["sessioni"][-1] if self.d["sessioni"] else None
            if not sess or time.time() - sess.get("fine", 0) > 18 * 3600:
                return {}
            sid = sess["sid"]
            mie = [p for p in self.d["proposte"] if p.get("sid") == sid]
            attesa = [p for p in self.d["proposte"] if p["stato"] == "nuova"]
            tot = self.d["proposte"]
            ultimi30 = [p for p in tot if time.time() - p.get("quando", p.get("creata", 0)) < 30 * 86400]
            return {"stato": sess["stato"], "nuove": sess["nuove"],
                    "applicate": [dict(id=p["id"], testo=p["testo"], tipo=p["tipo"]) for p in mie if p["stato"] == "applicata" and p.get("auto")],
                    "scartate": [p["testo"] for p in mie if p["stato"] == "rifiutata" and p.get("gate")],
                    "da_decidere": self.da_decidere(), "n_vecchie": sum(1 for p in attesa if time.time() - p.get("creata", 0) > 14 * 86400),
                    "in_attesa": len(attesa),
                    "stat30": {"applicate": sum(1 for p in ultimi30 if p["stato"] == "applicata"), "rifiutate": sum(1 for p in ultimi30 if p["stato"] == "rifiutata"), "in_attesa": len(attesa)}}

    # ---------------------------------------------------------------- riepilogo finale
    def _riepilogo(self, nuove: list[dict], esito: str, secondi: float) -> dict:
        per = Counter(p["tipo"] for p in nuove)
        imparato, propongo = [], []
        s = self.s
        imparato.append(f"Ho studiato {s['fatto']} blocchi su {s['totale']} in {int(secondi // 60)} min {int(secondi % 60)} s, tutto in locale.")
        for p in nuove:
            if p["stato"] == "applicata":
                imparato.append("✓ Applicato da solo: " + p["testo"])
            elif p["tipo"] in ("ricordo", "abitudine"):
                imparato.append(p["testo"])
            else:
                propongo.append(f"{CATEGORIE[p['tipo']]}: " + (f"«{p['frase']}» → {p['testo']}" if p["tipo"] == "scorciatoia" else p["testo"]))
        for x in getattr(self, "info", []):   # osservazioni senza proposte: le leggi tu
            imparato.append(f"{x['etichetta']}: " + "; ".join(l.strip("- ")[:90] for l in x["testo"].splitlines() if l.strip())[:260])
        if not nuove:
            imparato.append("Niente di nuovo da proporre: quello che so è già in ordine, o il materiale era troppo poco.")
        return {"esito": esito, "imparato": imparato[:12], "propongo": propongo[:12], "numeri": dict(per), "totale": len(nuove)}

    # ---------------------------------------------------------------- approvazione
    def massa(self, utente: str, scelta: str, rischio: int = 0, vecchie: bool = False) -> dict:
        """Decide in blocco le proposte in attesa: per colore (1 🟢, 2 🟡, 3 🔴) oppure «vecchie» (generate prima dei filtri con citazione).
        scelta: approva | rifiuta | pausa. Le fusioni (🔴) non si approvano mai in blocco."""
        if scelta not in ("approva", "rifiuta", "pausa") or not (rischio or vecchie):
            return {"ok": False, "errore": "Richiesta non valida."}
        with self.lock:
            ids = [p["id"] for p in self.d["proposte"] if p["stato"] == "nuova" and p.get("chi", "") in ("", utente)
                   and ((vecchie and not p.get("v") and p["tipo"] != "fondi") or (rischio and self._rischio(p) == rischio))]
        if scelta == "approva":
            ids = [i for i in ids if next(p for p in self.d["proposte"] if p["id"] == i)["tipo"] not in ("fondi", "scorciatoia")]
        fatte = sum(1 for i in ids if self.decidi(utente, i, scelta).get("ok"))
        return {"ok": True, "fatte": fatte}

    def decidi(self, utente: str, pid: str, azione: str, testo: str | None = None) -> dict:
        m = self.core.memory
        with self.lock:
            p = next((x for x in self.d["proposte"] if x["id"] == pid), None)
            if p is None or (p.get("chi", "") not in ("", utente) and not self._e_proprietario(utente)):
                return {"ok": False, "errore": "Proposta non trovata."}
            if azione == "rifiuta":
                p.update(stato="rifiutata", quando=time.time())
            elif azione == "pausa":
                if p["stato"] != "nuova":
                    return {"ok": False, "errore": "Si può mettere in pausa solo una proposta in attesa."}
                p["stato"] = "pausa"
            elif azione == "riprendi":
                if p["stato"] != "pausa":
                    return {"ok": False, "errore": "Non è in pausa."}
                p["stato"] = "nuova"
            elif azione == "annulla":
                if p["stato"] != "applicata" or ("prima" not in p and not p.get("nuovo")):
                    return {"ok": False, "errore": "Questa non si può annullare."}
                for fid, (t, att) in p.get("prima", {}).items():
                    m._q("UPDATE fatti SET testo=?, attivo=? WHERE id=?", (t, att, int(fid)), True)
                if p.get("nuovo"):
                    m._q("UPDATE fatti SET attivo=0 WHERE id=?", (int(p["fid"]),), True)
                p.update(stato="rifiutata" if p.get("auto") else "nuova", quando=time.time()); p.pop("prima", None); p.pop("nuovo", None); p.pop("auto", None)
            elif azione == "approva":
                if p["stato"] not in ("nuova", "pausa"):
                    return {"ok": False, "errore": "Già decisa."}
                if testo is not None:
                    testo = testo.strip()[:600]
                    if len(testo) < 3 or SENSIBILE.search(testo):
                        return {"ok": False, "errore": "Testo non valido (o con dati sensibili)."}
                    p["testo"] = testo
                try:
                    self._applica(p, utente)
                except ValueError as ex:
                    return {"ok": False, "errore": str(ex)}
                p.update(stato="applicata", quando=time.time())
            else:
                return {"ok": False, "errore": "Azione sconosciuta."}
        self._salva()
        return {"ok": True}

    def _applica(self, p: dict, utente: str):
        m = self.core.memory
        if p["tipo"] == "fondi":
            ids = [int(i) for i in p.get("ids", [])]
            rows = {r["id"]: r for r in m._q(f"SELECT id, testo, chi, attivo FROM fatti WHERE id IN ({','.join('?' * len(ids))})", tuple(ids))}
            if len(rows) < 2 or any(r["chi"] not in ("", utente) for r in rows.values()):
                raise ValueError("I ricordi da fondere non ci sono più o non sono tuoi.")
            p["prima"] = {str(i): [r["testo"], r["attivo"]] for i, r in rows.items()}
            m._q("UPDATE fatti SET testo=?, fonte='rebrain', attivo=1 WHERE id=?", (p["testo"], ids[0]), True)
            for i in ids[1:]:
                m._q("UPDATE fatti SET attivo=0 WHERE id=?", (i,), True)   # disattivato, non cancellato: si recupera con «annulla»
        elif p["tipo"] == "correggi":
            ids = [int(i) for i in p.get("ids", [])]
            rows = {r["id"]: r for r in m._q(f"SELECT id, testo, chi, attivo FROM fatti WHERE id IN ({','.join('?' * len(ids))})", tuple(ids))} if ids else {}
            if not rows or any(r["chi"] not in ("", utente) for r in rows.values()):
                raise ValueError("Il ricordo da correggere non c'è più o non è tuo.")
            p["prima"] = {str(i): [r["testo"], r["attivo"]] for i, r in rows.items()}
            if p.get("disattiva"):
                for i in rows:
                    m._q("UPDATE fatti SET attivo=0 WHERE id=?", (i,), True)   # disattivato, non cancellato
            else:
                m._q("UPDATE fatti SET testo=?, fonte='rebrain', attivo=1 WHERE id=?", (p["testo"], ids[0]), True)
        elif p["tipo"] == "scorciatoia":
            m.add_routine(p["frase"], p["testo"])
        else:
            prima = (m._q("SELECT MAX(id) m FROM fatti")[0]["m"]) or 0
            p["fid"] = m.add_fact(p["testo"], tipo=p["mem"], fonte="rebrain", chi=p.get("chi", ""))
            if p["fid"] > prima:
                p["nuovo"] = True   # creato adesso: «annulla» lo disattiva (resta nel database)


_R: Rebrain | None = None


def get(core) -> Rebrain:
    global _R
    if _R is None or _R.core is not core:
        _R = Rebrain(core)
    return _R
