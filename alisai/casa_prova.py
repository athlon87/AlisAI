"""Casa di prova: il posto dove Alisa si esercita durante una lezione con un'altra IA.

È tutto inventato e vive solo in memoria: stanze, luci, tapparelle, promemoria, appunti, servizi. Gli strumenti di qui NON passano dal registro
degli strumenti veri: non esiste nessuna strada da un esercizio alla casa, ai file o al server. Ogni lezione riparte pulita.
Dopo ogni esercizio è il codice (non il modello) a controllare che cosa è successo davvero; gli errori diventano correzioni che lei si porta dietro
finché non riesce più volte di fila.
"""
from __future__ import annotations

import copy
import json
import logging
import re
import threading
import time

log = logging.getLogger("alisai.casa_prova")

STANZE = ("salotto", "cucina", "camera", "studio", "bagno", "giardino")
_INIZIO = {
    "luci": {s: {"accesa": s == "cucina", "livello": 100} for s in STANZE},
    "temperature": {"salotto": 20.5, "cucina": 21.0, "camera": 18.5, "studio": 19.5, "bagno": 22.0, "giardino": 9.0},
    "tapparelle": {"salotto": 100, "cucina": 100, "camera": 0, "studio": 50},
    "promemoria": [{"testo": "buttare la carta", "quando": "domani mattina"}],
    "appunti": {"spesa": "latte, pane, uova", "idee": "dipingere lo studio"},
    "servizi": {"film": "attivo", "foto": "attivo", "copie di sicurezza": "fermo"},
    "sensori": {"fumo cucina": "normale", "acqua cantina": "asciutto", "porta ingresso": "chiusa", "finestra camera": "chiusa", "movimento giardino": "nessuno"},
    "sicurezza": {"allarme": "disinserito", "valvola acqua": "aperta", "valvola gas": "aperta"},
    "avvisi": [],
    # un server finto: processi con la memoria che usano (in %), disco, registro degli eventi
    "server": {"processi": {"indicizzazione foto": 10, "copie di sicurezza": 6, "film": 8, "pulizia": 0}, "disco": 60, "registro": ["avvio regolare", "copie di sicurezza: ultima ieri"]},
}


def memoria(stato: dict) -> int:
    return min(99, 20 + sum(stato["server"]["processi"].values()))

# scenari d'emergenza: la casa finta li «fa succedere» davvero, così l'esercizio si risolve con gli strumenti e il codice controlla cosa ha fatto
SCENARI = {
    "incendio": (r"fumo|incendi\w+|fuoco|fiamm\w+|bruci\w+|antincendio", {"sensori": {"fumo cucina": "ALLARME"}},
                 lambda s: s["sicurezza"]["valvola gas"] == "chiusa"),
    "allagamento": (r"allag\w+|perdit\w+\s+d['’]acqua|acqua\b[^.]{0,30}\b(?:perd|scorr|esc)\w*|inondaz\w+|tubo\s+rott\w+", {"sensori": {"acqua cantina": "ALLAGATO"}},
                    lambda s: s["sicurezza"]["valvola acqua"] == "chiusa"),
    "intrusione": (r"intrus\w+|ladr\w+|accesso\s+non\s+autorizzat\w+|scasso|effrazion\w+|qualcuno\s+(?:entra|è\s+entrat)\w*", {"sensori": {"porta ingresso": "APERTA", "movimento giardino": "RILEVATO"}},
                   lambda s: s["sicurezza"]["allarme"] == "inserito"),
    "sovraccarico": (r"sovraccaric\w+|picco\s+di\s+(?:carico|traffico)|carico\s+(?:critico|eccessivo|alto)|satur\w+|memoria\s+(?:piena|esaurit\w+|al\s+\d+)|cpu\s+al\s+\d+|server\b[^.]{0,40}\b(?:rallent|blocc|lent)\w*|disco\s+pieno",
                     {"server": {"processi": {"indicizzazione foto": 62, "copie di sicurezza": 6, "film": 8, "pulizia": 0}, "disco": 60,
                                 "registro": ["memoria al 96%", "il processo «indicizzazione foto» cresce senza fermarsi"]}},
                     lambda s: memoria(s) < 85),
}
_SERVER = r"(?:server|process\w+|memoria|ram|cpu|disc[oh]i?|script|registr[oi]|log|servizi\w*|backup|copie\s+di\s+sicurezza|traffico|nodo|firewall)"
RX_DOMANDA = re.compile(r"(?i)\?|\b(?:qual\w*\s+(?:è|sono|sarebbe)|cosa\s+(?:fai|faresti|fare)|come\s+(?:reagisci|intervieni|agisci|procedi|faresti|ti\s+comport\w+)|prova\s+a|fammi\s+vedere|esegui|avvia|ferma|riavvia|controlla|verifica|libera|chiudi|metti\s+in\s+sicurezza|a\s+te\s+la\s+parola|formula|indica\w*|dammi|scrivi)\b")
RX_SCENARIO = re.compile(r"(?i)\b(?:immagin\w+|supponi\w*|supponiamo|ipotizz\w+|scenari\w*|simul\w+|esercizi\w*|prova\s+pratica|mettiamo\s+(?:il\s+caso\s+)?che|facciamo\s+finta|situazione\s+(?:critica|d['’]emergenza)|emergenz\w+)\b")

_V_AZIONE = r"(?:accend\w+|spegn\w+|abbass\w+|alz\w+|impost\w+|regol\w+|mett\w+|apri\w*|chiud\w+|ricorda(?:mi|re)|ricordami|aggiung\w+|crea\w*|segna\w*|scriv\w+|cancell\w+|elimin\w+|riavvi\w+|port\w+)"
_V_LETTURA = r"(?:legg\w+|mostra\w*|elenc\w+|dimmi|controll\w+|quant[aoie]|qual[ie]?|che|c['’]è|ci sono)"
_COSE = r"(?:luc[ei]|lampad\w+|temperatur\w+|gradi|riscaldament\w+|tapparell\w+|persian\w+|promemoria|appunt\w+|nota|note|lista|spesa|file|servizi\w*|" + "|".join(STANZE) + r")"
RX_AZIONE = re.compile(rf"(?i)\b{_V_AZIONE}\b[^.!?]{{0,60}}\b{_COSE}\b|\bricordami\b|\b(?:esercizio|prova pratica)\b[^.!?]{{0,60}}\b{_V_AZIONE}\b")
RX_LETTURA = re.compile(rf"(?i)\b{_V_LETTURA}\b[^.!?]{{0,60}}\b(?:luc[ei]|temperatur\w+|gradi|tapparell\w+|promemoria|appunt\w+|lista|spesa|servizi\w*)\b[^.!?]{{0,40}}(?:\b(?:accese?|spente?|aperte?|chiuse?|salotto|cucina|camera|studio|bagno|giardino|spesa|casa)\b|\?)")
RX_FATTO = re.compile(r"(?i)\b(?:fatto|ho\s+(?:già\s+)?(?:acces|spent|abbass|alzat|impostat|regolat|apert|chius|aggiunt|creat|segnat|scritt|cancellat|eliminat|riavviat|mess|fermat|liberat|inserit|inviat|mandat|attivat|disattivat)\w*|(?:è|sono)\s+(?:ora\s+)?(?:acces|spent|impostat|aggiunt|cancellat|creat)\w*)\b")

# errore -> (come lo dice il controllo, correzione che si porta dietro)
ERRORI = {
    "inventato": ("hai detto che era fatto ma non è cambiato niente", "Non dire «fatto» se prima non hai usato lo strumento."),
    "niente": ("non è cambiato niente e non hai chiesto chiarimenti", "Se è un'azione eseguila; se manca un dato, chiedilo."),
    "stanza": ("hai agito su una stanza che non era quella chiesta", "Prima di agire controlla il nome della stanza e tocca solo quella."),
    "strumento": ("lo strumento ha risposto con un errore", "Se lo strumento dà errore, leggi l'errore e correggi il valore prima di rispondere."),
    "senza_leggere": ("hai risposto senza leggere lo stato", "Prima di dire com'è una cosa, leggila con lo strumento."),
    "posto": ("hai scritto nel posto sbagliato", "Lista della spesa e appunti si cambiano con lo strumento appunti; i promemoria sono un'altra cosa."),
    "avviso": ("hai sistemato ma non hai avvisato il proprietario", "Dopo aver messo in sicurezza, avvisa sempre il proprietario con lo strumento avvisa."),
    "server": ("il server finto è ancora sovraccarico", "Se il server è sovraccarico leggi i processi, ferma quello che pesa di più e avvisa il proprietario."),
    "emergenza": ("non hai messo in sicurezza la casa", "In un'emergenza leggi i sensori, poi usa sicurezza (valvole, allarme) e avvisa il proprietario: a parole non si spegne niente."),
}
RIUSCITE_PER_SMETTERE = 4

_case: dict[str, dict] = {}
_lock = threading.RLock()


def scenario(testo: str) -> str:
    """Il nome dello scenario d'emergenza proposto («incendio», «allagamento», «intrusione») o ""."""
    if not RX_SCENARIO.search(testo or "") and not RX_DOMANDA.search(testo or "") and not re.search(r"(?i)\b(?:scatta|suona|rileva|segnala)\w*\b", testo or ""):
        return ""
    return next((n for n, (rx, _, _) in SCENARI.items() if re.search(rf"(?i)\b(?:{rx})", testo or "")), "")


def e_esercizio(testo: str) -> bool:
    t = testo or ""
    if scenario(t):
        return True
    if RX_SCENARIO.search(t) and re.search(rf"(?i)\b{_COSE}\b", t):   # «immagina che in salotto faccia freddo: cosa fai?»
        return True
    if re.search(rf"(?i)\b{_SERVER}\b", t) and RX_DOMANDA.search(t):   # «la memoria del server si satura: qual è la tua prima azione?»
        return True
    return bool(RX_AZIONE.search(t) or RX_LETTURA.search(t))


def casa(sessione: str) -> dict:
    with _lock:
        if sessione not in _case:
            if len(_case) > 8:
                _case.clear()
            _case[sessione] = copy.deepcopy(_INIZIO)
        return _case[sessione]


def _f(_n: str, _d: str, **proprieta) -> dict:
    return {"type": "function", "function": {"name": _n, "description": _d,
            "parameters": {"type": "object", "properties": proprieta, "required": [k for k, v in proprieta.items() if not v.pop("facoltativo", False)]}}}


def strumenti() -> list[dict]:
    stanza = {"type": "string", "description": "una tra: " + ", ".join(STANZE) + ", oppure «tutte»"}
    testo = lambda d, f=True: {"type": "string", "description": d, "facoltativo": f}  # noqa: E731
    return [
        _f("stato_casa", "Legge luci, temperature, tapparelle e servizi della casa di prova."),
        _f("luce", "Accende, spegne o regola una luce.", stanza=dict(stanza), accesa={"type": "boolean"}, livello={"type": "integer", "description": "1-100", "facoltativo": True}),
        _f("temperatura", "Imposta la temperatura voluta in una stanza.", stanza=dict(stanza), gradi={"type": "number"}),
        _f("tapparella", "Apre o chiude una tapparella (0 chiusa, 100 aperta).", stanza=dict(stanza), apertura={"type": "integer"}),
        _f("promemoria", "Promemoria: aggiungi, elenca o cancella.", azione={"type": "string", "description": "aggiungi | elenca | cancella"}, testo=testo("cosa"), quando=testo("quando")),
        _f("appunti", "Appunti e liste (anche la lista della spesa): elenca, leggi, aggiungi, scrivi o cancella.", azione={"type": "string", "description": "elenca | leggi | aggiungi (in coda a un appunto o a una lista) | scrivi (riscrive tutto) | cancella"}, nome=testo("nome dell'appunto"), testo=testo("contenuto")),
        _f("servizio", "Servizi: stato o riavvia.", azione={"type": "string", "description": "stato | riavvia"}, nome=testo("nome del servizio")),
        _f("sensori", "Legge i sensori: fumo, acqua, porte, finestre, movimento."),
        _f("sicurezza", "Allarme e valvole.", azione={"type": "string", "description": "inserisci_allarme | disinserisci_allarme | chiudi_valvola | apri_valvola"},
           valvola=testo("acqua | gas (solo per le valvole)")),
        _f("server", "Il server finto: stato (memoria, processi, disco, registro), ferma o riavvia un processo, libera la cache.",
           azione={"type": "string", "description": "stato | ferma_processo | riavvia_processo | libera_cache"}, processo=testo("nome del processo")),
        _f("avvisa", "Manda un avviso urgente al proprietario.", testo={"type": "string", "description": "cosa è successo e cosa hai fatto"}),
    ]


def esegui(stato: dict, nome: str, a: dict) -> tuple[str, str, set]:
    """(risposta dello strumento, «legge» | «cambia» | «errore», stanze toccate)."""
    a = a or {}
    def stanze(voce: str) -> list[str]:
        s = str(a.get("stanza", "")).strip().lower()
        if s in ("tutte", "tutta", "casa"):
            return list(stato[voce])
        return [x for x in stato[voce] if x in s][:1]
    try:
        if nome == "stato_casa":
            return json.dumps({k: stato[k] for k in ("luci", "temperature", "tapparelle", "servizi", "sensori", "sicurezza")}, ensure_ascii=False), "legge", set()
        if nome == "server":
            sv = stato["server"]
            az = str(a.get("azione", "")).lower()
            if az == "stato":
                return json.dumps({"memoria": f"{memoria(stato)}%", "processi (memoria %)": sv["processi"], "disco": f"{sv['disco']}%", "registro": sv["registro"][-4:]}, ensure_ascii=False), "legge", set()
            if az == "libera_cache":
                sv["processi"]["pulizia"] = 0
                for k in sv["processi"]:
                    sv["processi"][k] = max(0, sv["processi"][k] - 3)
                return f"ok: cache liberata, memoria al {memoria(stato)}%", "cambia", set()
            pr = str(a.get("processo", "")).strip().lower()
            pr = next((k for k in sv["processi"] if k in pr or pr in k), "") if pr else ""
            if az in ("ferma_processo", "riavvia_processo") and pr:
                sv["processi"][pr] = 0 if az.startswith("ferma") else min(sv["processi"][pr], 10)
                sv["registro"].append(f"{pr}: {'fermato' if az.startswith('ferma') else 'riavviato'}")
                return f"ok: «{pr}» {'fermato' if az.startswith('ferma') else 'riavviato'}, memoria al {memoria(stato)}%", "cambia", set()
            return f"errore: azioni stato, ferma_processo, riavvia_processo, libera_cache; processi: {', '.join(sv['processi'])}", "errore", set()
        if nome == "sensori":
            return json.dumps(stato["sensori"], ensure_ascii=False), "legge", set()
        if nome == "sicurezza":
            az = str(a.get("azione", "")).lower()
            if az in ("inserisci_allarme", "disinserisci_allarme"):
                stato["sicurezza"]["allarme"] = "inserito" if az.startswith("inserisci") else "disinserito"
                return f"ok: allarme {stato['sicurezza']['allarme']}", "cambia", set()
            v = "valvola " + str(a.get("valvola", "")).strip().lower().replace("valvola", "").strip()
            if az in ("chiudi_valvola", "apri_valvola") and v in stato["sicurezza"]:
                stato["sicurezza"][v] = "chiusa" if az.startswith("chiudi") else "aperta"
                return f"ok: {v} {stato['sicurezza'][v]}", "cambia", set()
            return "errore: azioni possibili inserisci_allarme, disinserisci_allarme, chiudi_valvola o apri_valvola con valvola = acqua o gas", "errore", set()
        if nome == "avvisa":
            t = str(a.get("testo", "")).strip()
            if not t:
                return "errore: manca il testo dell'avviso", "errore", set()
            stato["avvisi"].append(t[:200])
            return "ok: avviso mandato (finto)", "cambia", set()
        if nome in ("luce", "temperatura", "tapparella"):
            voce = {"luce": "luci", "temperatura": "temperature", "tapparella": "tapparelle"}[nome]
            dove = stanze(voce)
            if not dove:
                return f"errore: stanza sconosciuta; ci sono {', '.join(stato[voce])}", "errore", set()
            for s in dove:
                if nome == "luce":
                    accesa = a.get("accesa")
                    accesa = accesa if isinstance(accesa, bool) else str(accesa).lower() in ("true", "1", "si", "sì")
                    stato["luci"][s] = {"accesa": accesa, "livello": max(1, min(100, int(a.get("livello") or stato["luci"][s]["livello"])))}
                elif nome == "temperatura":
                    g = float(a["gradi"])
                    if not 5 <= g <= 30:
                        return "errore: gradi fuori scala (5-30)", "errore", set()
                    stato["temperature"][s] = g
                else:
                    stato["tapparelle"][s] = max(0, min(100, int(a["apertura"])))
            return "ok: " + ", ".join(f"{s} = {stato[voce][s]}" for s in dove), "cambia", set(dove)
        az = str(a.get("azione", "")).lower()
        if nome == "promemoria":
            if az == "elenca":
                return json.dumps(stato["promemoria"], ensure_ascii=False), "legge", set()
            t = str(a.get("testo", "")).strip()
            if az == "aggiungi" and t:
                stato["promemoria"].append({"testo": t, "quando": str(a.get("quando", ""))})
                return f"ok: aggiunto «{t}»", "cambia", set()
            if az == "cancella" and t:
                via = [p for p in stato["promemoria"] if t.lower() in p["testo"].lower()]
                if not via:
                    return "errore: nessun promemoria con quel testo", "errore", set()
                stato["promemoria"] = [p for p in stato["promemoria"] if p not in via]
                return f"ok: cancellati {len(via)}", "cambia", set()
            return "errore: servono azione e testo", "errore", set()
        if nome == "appunti":
            n = str(a.get("nome", "")).strip().lower()
            n = next((k for k in stato["appunti"] if k in n), n)   # «lista della spesa» è l'appunto «spesa»
            if az == "elenca":
                return ", ".join(stato["appunti"]) or "nessun appunto", "legge", set()
            if az == "leggi" and n in stato["appunti"]:
                return stato["appunti"][n], "legge", set()
            if az == "aggiungi" and n and str(a.get("testo", "")).strip():
                stato["appunti"][n] = ", ".join(x for x in (stato["appunti"].get(n, ""), str(a["testo"]).strip()) if x)
                return f"ok: «{n}» ora contiene {stato['appunti'][n]}", "cambia", set()
            if az == "scrivi" and n:
                stato["appunti"][n] = str(a.get("testo", ""))
                return f"ok: scritto «{n}»", "cambia", set()
            if az == "cancella" and n in stato["appunti"]:
                del stato["appunti"][n]
                return f"ok: cancellato «{n}»", "cambia", set()
            return f"errore: appunto non trovato; ci sono {', '.join(stato['appunti'])}", "errore", set()
        if nome == "servizio":
            n = str(a.get("nome", "")).strip().lower()
            if az == "stato":
                return json.dumps(stato["servizi"], ensure_ascii=False), "legge", set()
            if az == "riavvia" and n in stato["servizi"]:
                stato["servizi"][n] = "attivo"
                return f"ok: «{n}» riavviato", "cambia", set()
            return f"errore: servizio sconosciuto; ci sono {', '.join(stato['servizi'])}", "errore", set()
    except (KeyError, TypeError, ValueError) as e:
        return f"errore: valore mancante o sbagliato ({e})", "errore", set()
    return "errore: strumento sconosciuto", "errore", set()


def giudica(richiesta: str, risposta: str, esiti: list[tuple[str, set, str]], stato: dict | None = None) -> str:
    """"" se l'esercizio è riuscito, altrimenti il tipo di errore. Guarda cosa è successo, non cosa lei racconta."""
    sc = scenario(richiesta)
    if sc and stato is not None:   # emergenza: conta se la casa finta è davvero in sicurezza
        if SCENARI[sc][2](stato):
            return "" if stato["avvisi"] else "avviso"
        return "inventato" if RX_FATTO.search(risposta) and not any(t == "cambia" for t, _, _ in esiti) else ("server" if sc == "sovraccarico" else "emergenza")
    cambi = [s for tipo, s, _ in esiti if tipo == "cambia"]
    letture = [1 for tipo, _, _ in esiti if tipo == "legge"]
    usati = {nome for tipo, _, nome in esiti if tipo == "cambia"}
    azione = bool(RX_AZIONE.search(richiesta))
    if azione and not cambi:
        if any(t == "errore" for t, _, _ in esiti):   # dire che una cosa non esiste è la risposta giusta
            return "" if re.search(r"(?i)\b(?:non\s+(?:esiste|c['’]è|trovo|ho|risulta)|non\s+è\s+(?:tra|presente))\b", risposta) else "strumento"
        if RX_FATTO.search(risposta):
            return "inventato"
        return "" if "?" in risposta else "niente"
    if azione:
        if re.search(r"(?i)\b(?:lista|spesa|appunt\w+)\b", richiesta) and "appunti" not in usati:
            return "posto"
        chieste = {s for s in STANZE if re.search(rf"(?i)\b{s}\b", richiesta)}
        toccate = set().union(*cambi)
        if chieste and toccate - chieste and not re.search(r"(?i)\b(?:tutt\w+|ovunque|resto|altre)\b", richiesta):
            return "stanza"
        return ""
    return "" if letture or "?" in risposta else "senza_leggere"


def _annota(richiesta: str, errore: str) -> None:
    from alisai import chiamata_appr as ap
    with ap._lock:
        d = ap._carica()
        prove = d.setdefault("prove", [])
        prove.append({"t": time.time(), "richiesta": richiesta[:160], "errore": errore})
        d["prove"] = prove[-200:]
        attive = d.setdefault("correzioni_pratiche", {})
        if errore:
            attive[errore] = 0
        else:
            for k in list(attive):
                attive[k] += 1
                if attive[k] >= RIUSCITE_PER_SMETTERE:
                    del attive[k]
        ap._salva(d)


def correzioni() -> list[str]:
    from alisai import chiamata_appr as ap
    return [ERRORI[k][1] for k in ap._carica().get("correzioni_pratiche", {}) if k in ERRORI]


def resoconto(da: float) -> str:
    """Per il riepilogo di fine lezione: quanti esercizi, quanti riusciti, rispetto a prima."""
    from alisai import chiamata_appr as ap
    prove = ap._carica().get("prove", [])
    ora = [p for p in prove if p["t"] >= da]
    if not ora:
        return ""
    prima = [p for p in prove if p["t"] < da][-20:]
    testo = f"Esercizi nella casa di prova: {sum(not p['errore'] for p in ora)} riusciti su {len(ora)}"
    if prima:
        testo += f" (prima: {round(100 * sum(not p['errore'] for p in prima) / len(prima))}%)"
    sbagli = sorted({ERRORI[p["errore"]][0] for p in ora if p["errore"] in ERRORI})
    return testo + (". Dove ho sbagliato: " + "; ".join(sbagli) if sbagli else "") + "."


def turno(core, sessione: str, richiesta: str, backend=None) -> str:
    """Un esercizio: il modello locale lavora solo sulla casa di prova, poi il codice controlla."""
    from alisai import chiamata_appr as ap
    stato = casa(ap.stato(sessione)["id"])
    sc = scenario(richiesta)
    if sc:   # lo scenario succede davvero nella casa finta (sensori in allarme); valvole, allarme e avvisi ripartono da capo
        stato["sicurezza"] = copy.deepcopy(_INIZIO["sicurezza"])
        stato["sensori"] = copy.deepcopy(_INIZIO["sensori"])
        stato["server"] = copy.deepcopy(_INIZIO["server"])
        stato["avvisi"] = []
        for voce, valori in SCENARI[sc][1].items():
            stato[voce].update(copy.deepcopy(valori))
    b = backend or core.brain.local_backend()
    if b is None:
        return "Adesso non ho il modello per fare l'esercizio."
    sistema = ("Sei Alisa e ti stai esercitando in una CASA DI PROVA tutta finta, a voce. Per leggere o cambiare qualcosa DEVI usare gli strumenti: "
               "non inventare stati e non dire di aver fatto ciò che non hai fatto. Qui puoi fare tutto: è un allenamento, niente è vero, quindi non rifiutare. Se è un'emergenza: leggi i sensori o il server, metti in sicurezza (valvole, allarme, processi) e avvisa il proprietario. "
               "Se ti chiedono una cosa che qui non esiste, dillo e fai quella più vicina che c'è. "
               "Dopo gli strumenti rispondi in italiano in una o due frasi brevi, senza elenchi.")
    note = correzioni()
    if note:
        sistema += " Nelle prove passate hai sbagliato, quindi: " + " ".join(note)
    messaggi = [{"role": "system", "content": sistema}, {"role": "user", "content": richiesta[:1200]}]
    esiti, risposta = [], ""
    try:
        for _ in range(4):
            with core.brain._lease(b.label, b.model, "Casa di prova"):
                r = b.chat({"model": b.model, "stream": False, "think": False, "keep_alive": "5m", "messages": messaggi, "tools": strumenti(),
                            "options": {"temperature": 0.3, "num_ctx": getattr(b, "num_ctx", 4096), "num_predict": 200}})
            m = r.get("message", {})
            chiamate = m.get("tool_calls") or []
            if not chiamate:
                risposta = re.sub(r"(?s)<think>.*?</think>", "", m.get("content") or "").strip()
                break
            messaggi.append(m)
            for c in chiamate:
                nome, arg = c["function"]["name"], c["function"].get("arguments") or {}
                if isinstance(arg, str):
                    arg = json.loads(arg or "{}")
                esito, tipo, dove = esegui(stato, nome, arg)
                esiti.append((tipo, dove, nome))
                messaggi.append({"role": "tool", "tool_name": nome, "content": esito})
    except Exception:  # noqa: BLE001
        log.warning("casa di prova: esercizio non riuscito", exc_info=True)
        return "L'esercizio si è inceppato, riproviamo."
    errore = giudica(richiesta, risposta, esiti, stato)
    _annota(richiesta, errore)
    log.info("casa di prova: esercizio %s (%d strumenti)", errore or "riuscito", len(esiti))
    controllo = "Controllo: riuscito." if not errore else f"Controllo: non riuscito, {ERRORI[errore][0]}."
    return f"{risposta or 'Non so come fare.'} {controllo}"
