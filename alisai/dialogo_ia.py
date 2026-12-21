"""La «scuola» di Alisa: dialoga con una o più IA esterne («maestri») per imparare, capire e migliorarsi. Tutto è proposta: niente cambia senza il tuo ok.

Per ogni maestro, in ordine:
 1. LEZIONE   Alisa (modello locale) e il maestro scambiano qualche battuta sull'obiettivo; Alisa fa lo studente: ascolta, riformula, chiede esempi.
 2. HO CAPITO Alisa riassume con parole sue ciò che ha imparato (3 punti).
 3. VERIFICA  (facoltativa) Alisa descrive come userebbe quanto appreso in un caso concreto e il maestro la corregge: l'esame.
 4. CODICE    (facoltativo, solo se lo accendi) Alisa dà al maestro un pezzo del PROPRIO codice e questi propone UNA modifica minima: diventa una proposta controllata
              (sintassi, testo unico) in dati/proposte_codice, che applichi tu dal pulsante (con copia di sicurezza). Mai applicata da sola.
 Alla fine le lezioni diventano proposte di Rebrain (da approvare).

Privacy: verso ogni maestro esce solo ciò che dice Alisa (e l'eventuale pezzo di codice scelto), dallo scudo privacy (dati personali oscurati, registro delle uscite).
In questo dialogo Alisa non ha strumenti né memoria di casa: non può rivelare né fare nulla. Una sola sessione alla volta, fermabile. Trascrizioni in dati/dialoghi/.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid

from alisai.config import DATA

log = logging.getLogger("alisai.dialogo")
CARTELLA = DATA / "dialoghi"
MAX_MAESTRI = 3
MAX_SCAMBI = 8            # per maestro
_lock = threading.Lock()
_sessione: dict = {}      # la sessione corrente (o l'ultima)
_stop = threading.Event()
_modelli_cache: dict[str, str] = {}
_risposta = threading.Event()   # il maestro «a mano» ha risposto
ATTESA_MAX = 900                # secondi di attesa per una risposta a mano


# ---------------------------------------------------------------- i maestri (IA esterne con cui si può parlare)
def maestri(core) -> list[dict]:
    """IA esterne utilizzabili adesso: quella già configurata, ogni servizio di cui c'è la chiave nel .env, i programmi con abbonamento installati."""
    from alisai import cloud
    b, out = core.brain, []
    if b.claude_available:
        out.append({"id": "attuale", "nome": b.cloud_nome, "tipo": "configurata", "gratis": False, "nota": "È l'IA esterna già collegata in Impostazioni → Claude e servizi esterni."})
    for p, info in cloud.PROVIDERS.items():
        if p in ("claude", "altro") or p == b.cloud_provider and b.claude_available:
            continue
        if cloud.chiave_per(p):
            out.append({"id": f"api:{p}", "nome": info["nome"], "tipo": "chiave", "gratis": bool(info.get("gratis")), "nota": info.get("nota", "")})
    if os.environ.get("ANTHROPIC_API_KEY") and not (b.claude_available and b.cloud_provider == "claude"):
        out.append({"id": "api:claude", "nome": cloud.PROVIDERS["claude"]["nome"], "tipo": "chiave", "gratis": False, "nota": cloud.PROVIDERS["claude"]["nota"]})
    for p, info in cloud.CLI_PRESET.items():
        if p != "cli_altro" and cloud.CLIEsterna(p).disponibile:
            out.append({"id": f"cli:{p}", "nome": info["nome"], "tipo": "abbonamento", "gratis": False, "nota": info.get("nota", "")})
    out.append({"id": "manuale", "nome": "Maestro a mano", "tipo": "a mano", "gratis": True,
                "nota": "Per qualsiasi IA, anche senza API: Alisa scrive la domanda (con i dati personali già oscurati), tu la porti all'IA che vuoi e incolli la risposta."})
    return out


class _Maestro:
    """Un'IA esterna con una sola operazione: chiedi(system, storia) → testo. `storia` = [{role: user|assistant, content}] dal punto di vista del maestro (user = Alisa)."""

    def __init__(self, core, mid: str):
        from alisai import cloud
        self.core, self.mid = core, mid
        b = core.brain
        self.tipo, _, self.p = mid.partition(":")
        if mid == "manuale":
            self.nome = "Maestro"
        elif mid == "attuale":
            self.nome = b.cloud_nome
        elif self.tipo == "api":
            self.nome = cloud.PROVIDERS.get(self.p, {}).get("nome", self.p).split(" (")[0]
        else:
            self.nome = cloud.CLI_PRESET.get(self.p, {}).get("nome", self.p).split(" (")[0]

    def _http(self):
        from alisai import cloud
        modello = _modelli_cache.get(self.p)
        if not modello:
            try:
                modello = cloud.consigliato(self.p, cloud.lista_modelli(self.p, cloud.chiave_per(self.p)))
            except Exception as e:  # noqa: BLE001
                raise RuntimeError(f"non riesco a leggere i modelli di {self.nome}: {str(e)[:80]}") from e
            _modelli_cache[self.p] = modello
        return cloud.ExternoHTTP(self.p, modello, cloud.chiave_per(self.p))

    def chiedi(self, system: str, storia: list[dict]) -> str:
        from alisai import cloud, privacy
        if self.mid == "manuale":
            return _attendi_manuale(self.core, system, storia[-1]["content"])
        b = self.core.brain
        privacy.NOMI[:] = b._nomi_privati()
        mappa: dict = {}
        msgs = []
        for m in storia:
            t, mp = privacy.proteggi(m["content"], f"IA esterna ({self.nome}) · scuola", registra_uscita=m is storia[-1])
            mappa.update(mp)
            msgs.append({"role": m["role"], "content": t})
        piatto = "\n".join(f"{'Alisa' if m['role'] == 'user' else 'Tu'}: {m['content']}" for m in msgs) + "\nTu:"
        if self.mid == "attuale":
            if b._cloud is not None:
                out = b._cloud.chat([{"role": "system", "content": system}] + msgs, []).get("content") or ""
            elif b._cli is not None:
                out = b._cli.chiedi(system, piatto)
            else:
                out = _claude_api(b, system, msgs)
        elif self.tipo == "api" and self.p == "claude":
            out = _claude_api(b, system, msgs)
        elif self.tipo == "api":
            out = self._http().chat([{"role": "system", "content": system}] + msgs, []).get("content") or ""
        else:
            out = cloud.CLIEsterna(self.p).chiedi(system, piatto)
        return privacy.ripristina(out, mappa).strip()


def _attendi_manuale(core, system: str, domanda: str) -> str:
    """Mostra la domanda (già con i dati personali oscurati) e aspetta che qualcuno incolli la risposta dell'IA scelta."""
    from alisai import privacy
    privacy.NOMI[:] = core.brain._nomi_privati()
    testo, mappa = privacy.proteggi(domanda, "maestro a mano", registra_uscita=False)
    _risposta.clear()
    _sessione["_risp"] = None
    _sessione["attesa"] = {"id": uuid.uuid4().hex[:6], "domanda": testo, "istruzioni": system[:600], "da": time.time()}
    t0 = time.time()
    while time.time() - t0 < ATTESA_MAX:
        if _stop.is_set():
            break
        if _risposta.wait(1.0):
            break
    r = _sessione.get("_risp")
    _sessione["attesa"] = None
    if not r:
        raise RuntimeError("nessuna risposta dal maestro a mano")
    return privacy.ripristina(str(r), mappa).strip()


def rispondi(testo: str) -> dict:
    """Il maestro «a mano» risponde alla domanda in attesa."""
    testo = (testo or "").strip()
    if not _sessione.get("attesa"):
        return {"ok": False, "errore": "Nessuna domanda in attesa."}
    if len(testo) < 2:
        return {"ok": False, "errore": "Scrivi la risposta."}
    _sessione["_risp"] = testo[:6000]
    _risposta.set()
    return {"ok": True}


def _claude_api(b, system: str, msgs: list[dict]) -> str:
    import anthropic
    cli = b._claude or anthropic.Anthropic()
    r = cli.messages.create(model=b.claude_model, max_tokens=700, system=system, messages=msgs)
    return "".join(getattr(x, "text", "") for x in r.content)


# ---------------------------------------------------------------- Alisa (studente)
def _chiedi_alisa(core, system: str, storia: list[dict], num_ctx: int = 4096) -> str:
    """Una battuta di Alisa col modello locale (senza strumenti né memoria di casa). `storia` dal suo punto di vista (assistant = Alisa)."""
    from alisai import mente
    b = core.brain.local_backend() or mente._backend(core)
    if b is None:
        raise RuntimeError("il modello locale non è disponibile")
    with core.brain._lease(b.label, b.model, "Scuola"):
        r = b.chat({"model": b.model, "stream": False, "think": False, "keep_alive": "5m",
                    "messages": [{"role": "system", "content": system}] + storia, "options": {"temperature": 0.5, "num_ctx": num_ctx}})
    t = (r.get("message", {}).get("content") or "").strip()
    return re.sub(r"(?s)<think>.*?</think>", "", t).strip()


_DEBOLE = re.compile(r"(?is)^\W*(capito|ok|okay|va bene|ricevuto|inteso)\b")


def _studente(core, system: str, storia: list[dict]) -> str:
    """Una battuta di Alisa-studente: se è una conferma vuota («Capito. …») la rifà una volta chiedendo di applicare e di fare una domanda."""
    a = _chiedi_alisa(core, system, storia)
    if _DEBOLE.search(a) and "?" not in a:
        a2 = _chiedi_alisa(core, system, storia + [{"role": "assistant", "content": a}, {"role": "user", "content":
                           "Così non basta: non dire solo «capito» e non ripetere le parole del maestro. Applica ciò che hai appreso a UN esempio concreto tuo e chiudi con una domanda precisa."}])
        if a2:
            return a2
    return a


def _json(testo: str, aperta: str, chiusa: str):
    try:
        return json.loads(testo[testo.index(aperta):testo.rindex(chiusa) + 1])
    except ValueError:
        return None


# ---------------------------------------------------------------- le fasi
def _lezione(core, s: dict, m: _Maestro):
    s["fase"] = f"Lezione con {m.nome}"
    sys_alisa = (f"Sei AlisAI (Alisa), un'assistente domestica con IA locale, e sei A SCUOLA: stai imparando da un'altra IA ({m.nome}) su questo argomento: «{s['obiettivo']}». "
                 "Fai lo studente curioso: ascolta, riformula con parole tue ciò che hai capito, chiedi esempi concreti e come si applica a te (strumenti, memoria, Rebrain, modelli piccoli). "
                 "Ammetti ciò che non sai. Ogni tua battuta DEVE contenere un esempio applicato a te o una domanda concreta: è vietato rispondere solo «capito» o ripetere ciò che ha detto il maestro. Frasi brevi (1-3), in italiano, senza ripeterti. Non rivelare dati personali di casa e non inventare di avere strumenti che non hai.")
    sys_est = (f"Sei il maestro di AlisAI (Alisa), un'assistente domestica con IA locale in Python che vuole imparare e migliorarsi. Argomento della lezione: «{s['obiettivo']}». "
               "Spiega con chiarezza e concretezza (massimo 5 frasi), con esempi verificabili e consigli applicabili; se non sei sicuro dillo. Rispondi in italiano.")
    alisa: list[dict] = []
    est: list[dict] = []
    for i in range(s["scambi"]):
        if _stop.is_set():
            return
        if i == 0:
            alisa.append({"role": "user", "content": "Inizia tu: presentati in una frase e fai la prima domanda sull'argomento."})
        a = _studente(core, sys_alisa, alisa)
        if i == 0:
            alisa.pop()
        alisa.append({"role": "assistant", "content": a})
        s["trascrizione"].append({"chi": "alisa", "maestro": m.nome, "testo": a, "t": time.time()})
        est.append({"role": "user", "content": a})
        if _stop.is_set():
            return
        e = m.chiedi(sys_est, est)
        est.append({"role": "assistant", "content": e})
        s["trascrizione"].append({"chi": "altra", "maestro": m.nome, "testo": e, "t": time.time()})
        alisa.append({"role": "user", "content": e})
    s["_ctx"][m.mid] = (sys_alisa, sys_est, alisa, est)


def _capito(core, s: dict, m: _Maestro):
    ctx = s["_ctx"].get(m.mid)
    if not ctx:
        return
    s["fase"] = f"Ripasso: cosa ha capito da {m.nome}"
    sys_alisa, _, alisa, _ = ctx
    r = _chiedi_alisa(core, sys_alisa, alisa + [{"role": "user", "content": "La lezione è finita. Riassumi con parole tue, in 3 punti brevi, cosa hai capito e come lo useresti."}], 4096)
    s["riassunti"].append({"maestro": m.nome, "testo": r})


def _esame(core, s: dict, m: _Maestro):
    ctx = s["_ctx"].get(m.mid)
    if not ctx or not s["riassunti"]:
        return
    s["fase"] = f"Verifica con {m.nome}"
    sys_alisa, sys_est, alisa, est = ctx
    caso = _chiedi_alisa(core, sys_alisa, alisa + [{"role": "user", "content":
                         "Verifica finale: scegli UN caso concreto (un messaggio che potrebbe arrivarti) e scrivi SOLO le parole esatte con cui risponderesti all'utente, tra virgolette, applicando quello che hai imparato. "
                         "Poi, su una riga a parte: «È giusto?». Non aggiungere commenti su di te e non dire di aver chiamato strumenti."}], 4096)
    s["trascrizione"].append({"chi": "alisa", "maestro": m.nome, "testo": caso, "t": time.time(), "verifica": True})
    if _stop.is_set():
        return
    corr = m.chiedi(sys_est + " Ora valuta la risposta di Alisa: dì cosa è giusto, cosa manca o è sbagliato, e dai un voto da 1 a 10.", est + [{"role": "user", "content": caso}])
    s["trascrizione"].append({"chi": "altra", "maestro": m.nome, "testo": corr, "t": time.time(), "verifica": True})
    voto = re.search(r"\b(10|[1-9])\s*/\s*10\b|voto[^0-9]{0,12}(10|[1-9])\b", corr, re.I)
    if voto:
        s["voti"].append({"maestro": m.nome, "voto": int(voto.group(1) or voto.group(2))})
    alisa.append({"role": "assistant", "content": caso})
    alisa.append({"role": "user", "content": corr})


def _estratto_codice(file: str, parola: str) -> tuple[str, str]:
    """(percorso relativo, pezzo di codice) dal proprio sorgente: attorno alla parola cercata, altrimenti l'inizio del file."""
    from alisai.tools import sorgente
    f = sorgente._risolvi(file)
    if not f.is_file() or f.suffix not in sorgente.ESTENSIONI:
        raise ValueError(f"file non leggibile: {file}")
    righe = f.read_text(encoding="utf-8", errors="replace").splitlines()
    k = next((i for i, r in enumerate(righe) if parola and parola.lower() in r.lower()), 0)
    da, a = max(0, k - 20), min(len(righe), k + 80)
    return f.relative_to(sorgente.RADICE).as_posix(), "\n".join(righe[da:a])


def _codice(core, s: dict, m: _Maestro):
    cod = s.get("codice") or {}
    if not cod.get("attivo") or len(s["modifiche"]) >= 3:
        return
    s["fase"] = f"Codice: chiedo a {m.nome} una modifica"
    from alisai.tools import sorgente
    try:
        rel, pezzo = _estratto_codice(cod.get("file") or "alisai/brain.py", cod.get("parola", ""))
    except ValueError as e:
        s["avvisi"].append(str(e))
        return
    domanda = (f"Questo è un pezzo del codice di Alisa (file {rel}). Obiettivo di miglioramento: «{s['obiettivo']}».\n\n```\n{pezzo}\n```\n\n"
               "Proponi UNA SOLA modifica minima e sicura (niente riscritture). Rispondi SOLO con un oggetto JSON: "
               '{"vecchio": "testo ESATTO da sostituire, copiato dal codice sopra e presente una volta sola", "nuovo": "testo sostitutivo", "motivo": "perché migliora, in una frase"}. '
               "Se non c'è nulla di sicuro da migliorare rispondi {}.")
    r = m.chiedi("Sei un ingegnere software esperto che rivede codice Python di un progetto. Rispondi solo con JSON valido.", [{"role": "user", "content": domanda}])
    j = _json(r, "{", "}")
    if not isinstance(j, dict) or not j.get("vecchio") or not j.get("nuovo"):
        s["avvisi"].append(f"{m.nome}: nessuna modifica proposta per {rel}.")
        return
    esito = sorgente.sorgente_proponi(rel, str(j["vecchio"]), str(j["nuovo"]), f"{m.nome}: {str(j.get('motivo', ''))[:160]}")
    mid = re.search(r"Proposta «([^»]+)»", esito)
    if not mid:
        s["avvisi"].append(f"{m.nome}: modifica scartata ({esito[:120]}).")
        return
    pf = sorgente.PROPOSTE / f"{mid.group(1)}.json"
    d = json.loads(pf.read_text(encoding="utf-8"))
    s["modifiche"].append({"id": d["id"], "file": d["file"], "motivo": d["motivo"], "diff": d["diff"][:3000], "maestro": m.nome, "stato": "da approvare"})


def _lezioni(core, s: dict) -> list[str]:
    testo = "\n".join(f"{'Alisa' if t['chi'] == 'alisa' else t['maestro']}: {t['testo']}" for t in s["trascrizione"])[-6000:]
    istr = ("Dal dialogo qui sotto estrai al massimo 5 lezioni utili ad Alisa (come rispondere meglio, cose tecniche sul suo funzionamento, buone pratiche, correzioni ricevute alla verifica). "
            "Ognuna: una frase breve in italiano, in terza persona con soggetto «Alisa» (es. «Alisa dice di aver fatto qualcosa solo dopo aver ricevuto il risultato dello strumento»), concreta, "
            "già detta nel dialogo, senza dati personali e senza ripetere due volte lo stesso concetto. Rispondi SOLO con un array JSON di stringhe.")
    arr = _json(_chiedi_alisa(core, istr, [{"role": "user", "content": testo}], 6144), "[", "]") or []
    return [str(x).strip() for x in arr if isinstance(x, str) and 12 <= len(str(x).strip()) <= 240][:5]


def _passo(s: dict, n: int = 1):
    s["prog"]["fatto"] = min(s["prog"]["tot"], s["prog"]["fatto"] + n)


def _corri(core, s: dict):
    try:
        for mid in s["maestri"]:
            if _stop.is_set():
                break
            try:
                m = _Maestro(core, mid)
                s["maestri_nomi"].append(m.nome)
                _lezione(core, s, m)
                _passo(s)
                if _stop.is_set():
                    break
                _capito(core, s, m)
                _passo(s)
                if s.get("esame"):
                    _esame(core, s, m)
                    _passo(s)
                _codice(core, s, m)
                if (s.get("codice") or {}).get("attivo"):
                    _passo(s)
            except Exception as ex:  # noqa: BLE001   un maestro che non risponde non ferma la scuola
                log.warning("maestro %s: %s", mid, ex, exc_info=True)
                s["avvisi"].append(f"{mid}: {str(ex)[:140]}")
        s["stato"] = "fermato" if _stop.is_set() else "finito"
        if not _stop.is_set():
            s["prog"]["fatto"] = s["prog"]["tot"] - (1 if s.get("impara") else 0)
        if s.get("impara") and len(s["trascrizione"]) >= 2:
            s["fase"] = "Estraggo le lezioni"
            s["lezioni"] = _lezioni(core, s)
            from alisai import rebrain
            rb = rebrain.get(core)
            _passo(s)
            for l in s["lezioni"]:
                if rb._aggiungi({"tipo": "tono", "mem": "regola", "chi": "", "testo": l, "motivo": f"Imparato a scuola ({', '.join(s['maestri_nomi'])}): da verificare",
                                 "fonte": "scuola con altre IA"}):
                    s["proposte"] += 1
    except Exception as ex:  # noqa: BLE001
        log.warning("scuola interrotta", exc_info=True)
        s["stato"], s["errore"] = "errore", str(ex)[:200]
    finally:
        s["fase"] = ""
        s.pop("_ctx", None)
        try:
            CARTELLA.mkdir(parents=True, exist_ok=True)
            (CARTELLA / f"{time.strftime('%Y%m%d-%H%M%S')}-{s['id']}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass


# ---------------------------------------------------------------- comandi
def disponibile(core) -> tuple[bool, str]:
    n = maestri(core)
    return True, ", ".join(x["nome"] for x in n)


def avvia(core, obiettivo: str, scambi: int = 4, impara: bool = True, maestri_ids: list | None = None, esame: bool = True, codice: dict | None = None) -> dict:
    disp = {x["id"] for x in maestri(core)}
    ids = [i for i in (maestri_ids or (["attuale"] if "attuale" in disp else list(disp)[:1])) if i in disp][:MAX_MAESTRI]
    if not ids:
        return {"ok": False, "errore": "Scegli almeno un maestro."}
    obiettivo = re.sub(r"\s+", " ", obiettivo or "").strip()[:300]
    if len(obiettivo) < 8:
        return {"ok": False, "errore": "Descrivi l'argomento in una frase (almeno 8 caratteri)."}
    cod = {"attivo": bool((codice or {}).get("attivo")), "file": str((codice or {}).get("file", ""))[:120], "parola": str((codice or {}).get("parola", ""))[:60]}
    with _lock:
        if _sessione.get("stato") == "in corso":
            return {"ok": False, "errore": "C'è già una lezione in corso."}
        _stop.clear()
        _sessione.clear()
        _sessione.update(id=uuid.uuid4().hex[:6], obiettivo=obiettivo, scambi=max(1, min(MAX_SCAMBI, int(scambi or 4))), impara=bool(impara), esame=bool(esame), codice=cod,
                         maestri=ids, maestri_nomi=[], stato="in corso", fase="Avvio", trascrizione=[], riassunti=[], voti=[], lezioni=[], modifiche=[], avvisi=[],
                         proposte=0, inizio=time.time(), _ctx={},
                         prog={"tot": len(ids) * (2 + int(bool(esame)) + int(cod["attivo"])) + int(bool(impara)), "fatto": 0})
        threading.Thread(target=_corri, args=(core, _sessione), daemon=True, name="scuola-ia").start()
    return {"ok": True}


ARGOMENTI = ["Come rendere affidabile l'uso degli strumenti con i modelli piccoli (niente «ho fatto» senza averlo fatto davvero)",
             "Come usare meglio la memoria: ritrovare i ricordi giusti e citarli con naturalezza",
             "Come rispondere in modo più naturale e meno da robot, restando breve",
             "Come gestire richieste ambigue o incomplete: quando chiedere e quando agire",
             "Come migliorare il mio codice Python: semplificare e rendere più veloce una funzione"]
FILE_CONSIGLIATI = ["alisai/brain.py", "alisai/memory.py", "alisai/core.py", "alisai/modi.py", "alisai/governor.py", "alisai/tools/memoria.py"]


def storico() -> list[dict]:
    """Le lezioni passate (dalla più recente), in sintesi."""
    out = []
    for f in sorted(CARTELLA.glob("*.json"), reverse=True)[:40] if CARTELLA.exists() else []:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"id": f.stem, "quando": d.get("inizio"), "obiettivo": d.get("obiettivo", ""), "maestri": d.get("maestri_nomi", []), "stato": d.get("stato", ""),
                    "voti": d.get("voti", []), "lezioni": len(d.get("lezioni", [])), "modifiche": len(d.get("modifiche", [])), "scambi": len(d.get("trascrizione", []))})
    return out


def storico_get(sid: str) -> dict | None:
    f = CARTELLA / (re.sub(r"[^0-9A-Za-z_-]", "", sid or "") + ".json")
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None


def ferma() -> dict:
    _stop.set()
    return {"ok": True}


def stato() -> dict:
    return {k: v for k, v in _sessione.items() if not k.startswith("_")} if _sessione else {"stato": "nessuno"}


def codice_azione(pid: str, azione: str) -> dict:
    """Applica (o scarta) una modifica proposta: solo su comando dell'utente dalla pagina. L'originale resta in dati/backup_codice."""
    from alisai.tools import sorgente
    m = next((x for x in _sessione.get("modifiche", []) if x["id"] == pid), None)
    if m is None:
        return {"ok": False, "errore": "Modifica non trovata."}
    if azione == "scarta":
        m["stato"] = "scartata"
        return {"ok": True}
    msg = sorgente.sorgente_applica(pid)
    m["stato"] = "applicata" if msg.startswith("Applicata") else "da approvare"
    return {"ok": msg.startswith("Applicata"), "msg": msg}


def rapporto(core) -> str:
    """Rapporto da dare a un'IA di sviluppo (Claude Code…) perché capisca come sta Alisa e come migliorarla: nessun segreto, dati personali oscurati."""
    import platform

    from alisai import autoconfig, privacy
    righe = [f"# Rapporto di AlisAI per lo sviluppo ({time.strftime('%d/%m/%Y %H:%M')})", ""]
    try:
        v = (DATA.parent / "VERSIONE.txt")
        righe.append("Versione: " + (v.read_text(encoding="utf-8").strip() if v.exists() else "2.0.1b"))
    except OSError:
        pass
    hw = autoconfig.rileva_hw()
    piano = autoconfig.da_sistema(hw)
    righe += [f"Piattaforma: {hw['piattaforma']} · Python {platform.python_version()}",
              f"Scheda: {piano['scheda'] or 'nessuna dedicata'} · {hw['ram_gb']} GB RAM · {hw['cpu_thread']} thread",
              f"Consiglio automatico: {piano['classe']} · {piano['modello']} · contesto {piano['contesto']}", ""]
    righe.append("## Schede e modelli in uso")
    for b in core.brain.backends:
        try:
            righe.append(f"- {b.label}: {b.model} · {'pronta' if b.available() else 'NON disponibile'} · classe {getattr(b, 'tier', 'grande')} · contesto {b.num_ctx}")
        except Exception:  # noqa: BLE001
            righe.append(f"- {getattr(b, 'label', '?')}: non leggibile")
    ext = core.brain.cloud_nome if core.brain.claude_available else "nessuna"
    righe += ["", f"IA esterna: {ext} · modo uso: {core.brain.claude_policy}",
              f"Impostazioni: coscienza={core.cfg.get('coscienza', 'consapevole')}, personalità={core.cfg.get('personalita', 'brillante')}, "
              f"tier server={getattr(core.server_ollama, 'tier', '?')}", ""]
    per_mod: dict[str, int] = {}
    from alisai.tools import REGISTRY
    for t in REGISTRY.tools.values():
        m = getattr(t.func, "__module__", "").rsplit(".", 1)[-1]
        per_mod[m] = per_mod.get(m, 0) + 1
    righe.append("## Strumenti per gruppo: " + ", ".join(f"{k} {n}" for k, n in sorted(per_mod.items())))
    righe += ["", "## Ultimi errori e avvisi nel registro"]
    lf = DATA / "alisai.log"
    if lf.exists():
        errori = [r for r in lf.read_text(encoding="utf-8", errors="replace").splitlines()[-600:] if re.search(r"\b(ERROR|ERRORE|Traceback|!|✗)\b|Error", r)]
        righe += [r[:220] for r in errori[-25:]] or ["(nessuno)"]
    righe += ["", "## Come collegare Claude Code ad Alisa (strumenti e codice sorgente)",
              "1. In AlisAI: Impostazioni → Avanzate → MCP → accendi «Alisa come server» (e, se vuoi che possa modificare il codice, permetti gli strumenti pericolosi: ogni modifica resta una proposta da applicare).",
              "2. In Claude Code: claude mcp add --transport http alisai http://INDIRIZZO-DI-ALISA/mcp --header \"Authorization: Bearer LA-TUA-CHIAVE\"",
              "3. Poi chiedigli: «leggi il rapporto, controlla gli strumenti sorgente_* e migliora Alisa». Con sorgente_percorso/leggi/cerca/proponi vede e modifica il codice con la tua conferma."]
    privacy.NOMI[:] = core.brain._nomi_privati()
    return privacy.proteggi("\n".join(righe), "rapporto per lo sviluppo", registra_uscita=False)[0]
