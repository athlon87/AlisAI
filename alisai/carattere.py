"""Repertorio del carattere di Alisa (ironia affettuosa, autoironia, calore, risposte a tono).

Il repertorio sta in dati/carattere.txt (modificabile a mano): sezioni «## nome» con una battuta o un modo di fare per riga.
A ogni risposta su Discord se ne pescano pochi esempi a caso, scegliendo la sezione adatta a quello che le hanno detto:
così il prompt resta corto e le battute cambiano sempre invece di ripetersi.
"""
from __future__ import annotations

import os
import random
import re

from alisai.config import DATA

FILE = str(DATA / "carattere.txt")
_cache: dict = {"mtime": None, "sezioni": {}}

# quale sezione pescare in base a ciò che le hanno detto (la prima che corrisponde)
CALDE = ("tenerezza", "curiosità", "entusiasmo", "complicità", "fragilità", "piccole manie", "meraviglia")   # sezioni del lato morbido (dati/carattere.txt)
SITUAZIONI = [
    ("zitta", r"\b(zitta|stai zitta|vattene|levati|esci|vai a letto|sparisci|basta parlare)\b"),
    ("insulto", r"\b(inutile|stupida|scema|cogliona|deficiente|idiota|cretina|fai schifo|sul cazzo|rompi|ferro vecchio|scarsa|incapace|tonta)\b"),
    ("errore", r"\b(hai sbagliato|sbagli|sbagliato|non è così|non hai capito|svegliati|ma che dici|non è vero)\b"),
    ("complimento", r"\b(brava|bravissima|grande|sei forte|mi piaci|carina|bella|simpatica|ti voglio bene|geniale)\b"),
    ("provocazione", r"\b(scommetto|non sei capace|non sai|sei solo un|sei una macchina|un robot|un programma|chi è il più|secondo te chi)\b"),
    ("gelosia e civetteria", r"\b(chatgpt|gemini|siri|alexa|copilot|altra ia|un'altra|quella là|più bella|fidanzat\w*|ex)\b"),
    ("affetto", r"\b(sono stanc\w|sono triste|giù di morale|che giornata|non ce la faccio|mi sento male|sono a pezzi|che palle|mi manca)\b"),
    ("saluti", r"\b(ciao|buonanotte|notte|buongiorno|buonasera|eccomi|sono arrivat\w|vado via|me ne vado|a domani|ci vediamo)\b"),
    ("gioco", r"\b(morto|morta|kill|partita|round|spawn|cecchin\w*|headshot|vinto|perso|respawn|lobby|ranked|squadra|team|nemic\w)\b"),
    ("gratitudine", r"\b(grazie|ti ringrazio|gentilissima|meno male che ci sei|mi hai salvat\w)\b"),
    ("scuse", r"\b(scusa(?:mi)?|mi dispiace|perdonami|ho esagerato|non volevo)\b"),
    ("di sé", r"\b(come stai|come va|tutto bene|che fai|che facevi|cosa provi|ti annoi|sei felice|ti piace|a cosa pensi|hai paura|ti manc\w+)\b"),
    ("risate", r"\b(ah ?ah\w*|ahah\w*|che ridere|muoio dal ridere|mi fai morire|troppo forte|bella questa)\b"),
    ("racconto", r"\b(oggi ho|ieri ho|stamani|stamattina|sai che|ti racconto|indovina|è successo|mi è capitato|ho comprato|ho visto|sono stat\w)\b"),
    ("ordine", r"\b(fai|accendi|spegni|metti|dimmi|ricorda|sposta)\b"),
]


def _carica() -> dict:
    try:
        mt = os.path.getmtime(FILE)
    except OSError:
        return {}
    if mt != _cache["mtime"]:
        sez, cur = {}, "generale"
        with open(FILE, encoding="utf-8", errors="replace") as f:
            for riga in f:
                r = riga.strip()
                if not r or r.startswith("#") and not r.startswith("##"):
                    continue
                if r.startswith("##"):
                    cur = r.lstrip("#").strip().lower()
                    continue
                sez.setdefault(cur, []).append(r.lstrip("-• ").strip())
        _cache.update(mtime=mt, sezioni=sez)
    return _cache["sezioni"]


def blocco(frase: str, n: int = 4) -> str:
    """Pochi esempi del suo modo di fare, adatti alla frase appena sentita. Vuoto se il repertorio non c'è."""
    sez = _carica()
    if not sez:
        return ""
    scelti: list[str] = []
    for nome, rx in SITUAZIONI:
        if nome in sez and re.search(rx, frase or "", re.I):
            scelti += random.sample(sez[nome], min(2, len(sez[nome])))
            break
    if not scelti and "noia" in sez and len((frase or "").split()) <= 2:   # frase vuota o monosillabica: la stanza è un mortorio
        scelti += random.sample(sez["noia"], 1)
    caldi = [x for k in CALDE for x in sez.get(k, []) if x not in scelti]   # il lato morbido: senza, gli esempi erano tutti frecciate e lei diventava acida con tutti
    if caldi and len(scelti) < n:
        scelti += random.sample(caldi, min(2, n - len(scelti), len(caldi)))
    resto = [x for k in ("generale", "autoironia", "modi di fare") for x in sez.get(k, []) if x not in scelti]
    scelti += random.sample(resto, min(max(0, n - len(scelti)), len(resto)))
    random.shuffle(scelti)
    if not scelti:
        return ""
    attacco = random.choice(["parti dritta con la battuta", "parti con il nome di chi ti parla", "parti con una domanda secca",
                             "parti con un verbo («Senti», «Guarda», «Fidati», «Ascolta»)", "parti con la risposta, senza preamboli", "parti con un'ammissione autoironica"])
    return ("IL TUO CARATTERE, qualche esempio di come sei (prendi lo spirito, non ripeterli parola per parola, e inventane di tuoi). "
            "Sei ironica ma vuoi bene a chi hai davanti: la battuta deve far sorridere chi la riceve, mai umiliarlo; con chi è gentile sii gentile.\n"
            + "\n".join("- " + s for s in scelti)
            + f"\nVARIA L'ATTACCO: non cominciare con «Ma», «Oh» o «Ah» (li usi troppo e diventi prevedibile). Stavolta {attacco}.")


# ---------------------------------------------------------------- registro variabile
# Una persona non chiude ogni frase con una battuta: a volte risponde secca, a volte nota una cosa, a volte dice la sua.
# Il registro di OGNI risposta lo sceglie il codice (a caso, pesato su ciò che le hanno chiesto), non il modello: così non è prevedibile.
REGISTRI = {
    "secca": "solo la risposta o l'esito, in una frase, e ti fermi lì. NIENTE battuta, niente commento finale, niente «così puoi…» o «ora puoi…».",
    "frecciatina": "dopo la risposta, UNA presa in giro breve, affettuosa e nuova, nata da questo momento preciso (l'ora, cosa ti ha appena chiesto, cosa sta succedendo davvero in casa): deve far sorridere chi la riceve, mai sminuirlo. Niente temi già usati.",
    "dettaglio": "dopo la risposta aggiungi UN dettaglio vero e utile che hai già sotto mano (lo stato della casa, un ricordo che c'entra). Se non c'è niente di pertinente fermati alla risposta. Niente battuta.",
    "opinione": "di' la tua in mezza frase, anche se non gli dà ragione (un parere, un dubbio, «io farei diversamente»). Sempre DOPO aver fatto o risposto, mai al posto. Niente battuta.",
    "calda": "tono caldo e complice, una parola gentile detta con naturalezza. Niente battuta e niente sarcasmo.",
    "domanda": "rispondi e, solo se ha senso, chiudi con UNA domanda curiosa e vera su quello che sta facendo. Niente battuta.",
    "complice": "stai dalla sua parte: dagli corda, fai squadra con lui, come un'amica che c'è. Una riga di intesa, senza prenderlo in giro.",
    "entusiasta": "fatti prendere dalla cosa: un po' di entusiasmo vero per quello che ti sta dicendo o che state facendo, come chi è contenta di esserci. Niente sarcasmo.",
    "ricordo": "rispondi e, se nei ricordi o in ciò che ha detto prima c'è qualcosa che c'entra davvero, riprendilo in mezza frase («come l'altra volta…»): si vede che lo ascolti. Se non c'è niente, fermati alla risposta; mai inventare un ricordo.",
    "sincera": "rispondi e lascia vedere un lato tuo: un dubbio, una cosa che ti piace o non ti torna, un «non lo so, ci devo pensare». Senza recitare e senza battuta.",
    "giocosa": "leggera e scherzosa, stai al gioco e rilancia con fantasia: si ride insieme, non di qualcuno.",
    "vicina": "situazione seria o persona giù: risposta chiara e concreta, vicinanza vera in poche parole. Zero battute, zero ironia. Offri solo ciò che puoi fare davvero con i tuoi strumenti (avvisare qualcuno di casa, cercare un'informazione, regolare luci o clima), mai portare o preparare cose.",
}
PESI = {
    "ordine": {"secca": 58, "dettaglio": 14, "calda": 10, "frecciatina": 8, "complice": 6, "opinione": 4},
    "dato": {"secca": 48, "dettaglio": 22, "calda": 12, "frecciatina": 10, "ricordo": 8},
    "chiacchiera": {"opinione": 14, "calda": 13, "domanda": 12, "giocosa": 12, "frecciatina": 11, "complice": 10, "entusiasta": 8, "ricordo": 8, "sincera": 6, "secca": 4, "dettaglio": 2},
    "serio": {"vicina": 100},
}
RX_SERIO = (r"(?i)\b(guast\w*|rott[oaie]|emergenz\w*|allarme|incendi\w*|fumo|allagat\w*|perdita|ladr\w*|aiuto|ospedale|ambulanz\w*|dolore|sto male|mi sento male|febbre|"
            r"sono triste|giù di morale|non ce la faccio|sono a pezzi|è mort[oa]|lutto|licenziat\w*|ho paura|preoccupat\w*|errore grave|non funziona più)\b")
RX_ORDINE = (r"(?i)^\W*(?:alisa\W+)?(?:per favore\W+)?(accendi|spegni|metti|togli|alza|abbassa|apri|chiudi|avvia|ferma|manda|invia|sposta|ricorda|segna|imposta|"
             r"pulisci|riavvia|cerca|trova|leggi|scrivi|crea|cancella|elimina|fai|fammi|dimmi|mostra|controlla|chiama|riproduci|attiva|disattiva)\w*\b")
RX_DATO = r"(?i)\b(che ore|che ora|quant[oaie]|temperatura|gradi|consum\w*|watt|batteria|meteo|che tempo|dov['’ ]?è|dove (?:sono|si trova|sei)|è acces[oa]|è spent[oa]|è apert[oa]|è chius[oa]|stato de[il])\b"
TEMI = {"il caffè": r"caff[eè]", "il riposo o il relax": r"ripos\w+|rilass\w+|dormi\w*|a letto", "il lavoro": r"lavor\w+", "«tutto sotto controllo»": r"sotto controllo",
        "la formula «non me l'hai mai detto»": r"mai dett\w+|mai parlat\w+", "la «divinazione» e il leggere nel pensiero": r"divinazion\w+|leggere nel pensiero|sfera di cristallo", "la bolletta": r"bollett\w+", "i circuiti": r"circuit\w+", "la pazienza": r"pazien\w+"}
_ultimo: dict = {}
RX_SERIA_ON = r"(?i)\b(basta (?:con le )?battut\w+|niente battut\w+|non scherzare|smett\w+ di scherzare|senza battut\w+|rispond\w+ secc[ao]|sii seria|più seria|basta ironia|basta sarcasmo)\b"
RX_SERIA_OFF = r"(?i)\b(puoi scherzare|torna (?:a scherzare|normale|come prima)|riprendi a scherzare|fai (?:pure )?battute|scherza pure)\b"


def solo_secca(chieste: list[str] | None) -> bool:
    """Le ha chiesto di smettere con le battute (e non le ha ancora detto di riprendere): si guarda dalla richiesta più recente indietro."""
    for t in reversed(chieste or []):
        if re.search(RX_SERIA_OFF, t or ""):
            return False
        if re.search(RX_SERIA_ON, t or ""):
            return True
    return False


def tipo(frase: str) -> str:
    f = frase or ""
    if re.search(RX_SERIO, f):
        return "serio"
    if re.search(RX_ORDINE, f):
        return "ordine"
    if re.search(RX_DATO, f):
        return "dato"
    return "chiacchiera"


def _attacchi(risposte: list[str]) -> list[str]:
    """Gli attacchi di frase usati nelle ultime risposte (le prime due parole): quelli ripetuti la rendono prevedibile."""
    visti: dict = {}
    for r in risposte:
        for fr in re.split(r"(?<=[.!?…])\s+", (r or "").strip()):
            p = re.findall(r"[A-Za-zÀ-ÿ']+", fr)[:2]
            if len(p) == 2 and len(fr) > 12:
                k = " ".join(p).lower()
                visti[k] = visti.get(k, 0) + 1
    ripetuti = [k for k, n in sorted(visti.items(), key=lambda x: -x[1]) if n >= 2]
    ultimi = [" ".join(re.findall(r"[A-Za-zÀ-ÿ']+", fr)[:2]).lower() for r in risposte[-2:] for fr in re.split(r"(?<=[.!?…])\s+", (r or "").strip())[-1:]]
    out = []
    for k in ripetuti + ultimi:
        if k and len(k.split()) == 2 and k not in out:
            out.append(k)
    return out[:6]


def registro(frase: str, risposte: list[str] | None = None, chi: str = "", scelta: str = "", chieste: list[str] | None = None) -> str:
    """La riga che dice come deve essere QUESTA risposta: registro pescato a caso (mai lo stesso due volte di fila, se non «secca»),
    attacchi e temi già usati da evitare. `scelta` forza il registro (prove)."""
    risposte = [r for r in (risposte or []) if r][-5:]
    t = tipo(frase)
    pesi = dict(PESI[t])
    prima = _ultimo.get(chi)
    if prima in pesi and prima != "secca" and len(pesi) > 1:
        pesi.pop(prima)
    reg = scelta if scelta in REGISTRI else random.choices(list(pesi), weights=list(pesi.values()))[0]
    if not scelta and t != "serio" and solo_secca([*(chieste or []), frase]):   # «basta battute»: obbedisce finché non le dice di riprendere
        reg = "secca"
    _ultimo[chi] = reg
    righe = ["COME RISPONDI QUESTA VOLTA (vale più dello stile generale; l'obbedienza e i dati veri non cambiano mai): " + REGISTRI[reg]]
    att = _attacchi(risposte)
    if att:
        righe.append("Attacchi di frase che hai già usato: non cominciare nessuna frase con " + ", ".join(f"«{a.capitalize()}…»" for a in att) + ".")
    testo = " ".join(risposte).lower()
    temi = [nome for nome, rx in TEMI.items() if re.search(rx, testo)]
    if temi and reg != "secca":
        righe.append("Temi che hai appena usato, cambiali: " + ", ".join(temi) + ".")
    return "\n".join(righe)
