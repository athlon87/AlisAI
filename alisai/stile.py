"""Stile delle risposte di AlisAI: toglie i tic da assistente robotico, mai il contenuto.

Un filtro leggero e prudente sulla risposta finale (prima che finisca in cronologia, così non insegna i tic al modello): via le aperture
di cortesia vuote («Certamente!»), le chiusure standard («Se hai bisogno di altro, dimmelo»), le «azioni» tra asterischi
(«*accende la luce*») e il markdown che la voce leggerebbe a vanvera. Non tocca numeri, nomi, domande vere («Vuoi che lo faccia?»)
e non lascia mai una risposta vuota: nel dubbio il testo resta com'è.
"""
from __future__ import annotations

import re
from collections import Counter

# frasi finali di pura cortesia (senza domanda e senza dati): si tolgono solo se prima c'è già una risposta vera
_CHIUSURE = re.compile(
    r"^(?:(?:e\s+)?se\s+(?:hai|avete|vuoi|ti\s+serve|ti\s+servono|dovessi|dovesse)[^.!?]{0,80}?(?:bisogno|serve|servono|altro|aiuto|supporto|qualcosa|dettagli|di\s+più|ulteriori?)[^.!?]*|"
    r"(?:dimmelo|fammi\s+sapere|basta\s+(?:chiedere|dirmelo|un\s+messaggio|dire)|chiedimi\s+pure|sono\s+(?:qui|a\s+disposizione)[^.!?]*|"
    r"io\s+ci\s+sto[^.!?]*|sei\s+tu\s+a\s+comandare[^.!?]*|resto\s+(?:qui|a\s+disposizione)[^.!?]*|per\s+qualsiasi\s+cosa[^.!?]*|"
    r"non\s+esitare[^.!?]*|ti\s+rispondo\s+subito[^.!?]*))\s*[.!]*$", re.I)
_APERTURE = re.compile(r"^\s*(?:certamente|certo|assolutamente|ovviamente|perfetto|benissimo|ottimo|ecco(?:ti)?|d'accordo|capito|chiaro|volentieri|"
                       r"sicuro|senz'altro)\s*[!.]\s+", re.I)
_AZIONE = re.compile(r"\*[^*\n]{3,60}\*")   # «*accende la luce*»
_FRASI = re.compile(r"(?<=[.!?…])\s+")


_META = re.compile(r"(?im)(?:^|(?<=[.!?]\s))(?:Ho capito[.:]\s*)?(?:Non ho usato (?:alcuno )?strumenti?[^.!?\n]*[.!?]|Comprendo perfettamente[^.!?\n]*[.!?]|"
                   r"Risponder[òo] sempre[^.!?\n]*[.!?]|Rispondo direttamente[^.!?\n]*[.!?])\s*")


def pulisci(testo: str) -> str:
    """Il testo senza i tic. Nel dubbio (testo breve, domande, numeri nella frase da togliere) non cambia niente."""
    if not testo or len(testo) < 12:
        return testo
    if "```" in testo:   # il codice nei blocchi resta com'è (serve a chi programma): si ripulisce solo il testo fuori dai blocchi
        return "```".join(p if i % 2 else pulisci(p) for i, p in enumerate(testo.split("```")))
    t = testo.strip()
    # markdown che la voce legge male
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    t = re.sub(r"^\s*#{1,4}\s*", "", t, flags=re.M)
    t = t.replace("`", "")
    t = _AZIONE.sub("", t)
    senza_meta = _META.sub("", t).strip()   # frasi che spiegano il prompt o i propri strumenti invece di rispondere
    if len(senza_meta) >= 12:
        t = senza_meta
    t = re.sub(r"^[ \t]*[•*-][ \t]+", "", t, flags=re.M)   # segni degli elenchi: la voce li leggerebbe (le righe restano)    # apertura di cortesia
    nuovo = _APERTURE.sub("", t, count=1)
    if len(nuovo) >= 12:
        t = nuovo[0].upper() + nuovo[1:]
    # chiusure standard: via fino a due frasi finali, ma resta almeno una frase di risposta (le righe restano com'erano)
    for _ in range(2):
        inizi = [m.end() for m in re.finditer(r"[.!?…]+\s+", t)]
        if not inizi:
            break
        ultima = t[inizi[-1]:].strip()
        if "?" not in ultima and not re.search(r"\d", ultima) and _CHIUSURE.match(ultima):
            t = t[:inizi[-1]].rstrip()
        else:
            break
    out = re.sub(r"[ \t]{2,}", " ", t).strip()
    return out if len(out) >= 4 else testo

TIC = {"«chiedi a Claude» a fine risposta": re.compile(r"dimmi\s+«?chiedi a claude", re.I),
       "chiusura «se hai bisogno, dimmelo»": re.compile(r"\bse\s+(?:hai|vuoi|ti serve)[^.!?]{0,60}(?:bisogno|altro|aiuto|supporto)[^.!?]*(?:dimmelo|chiedere|chiedi)", re.I),
       "elenchi puntati e markdown": re.compile(r"^\s*(?:[-•*]\s|\d+\.\s)|\*\*", re.M),
       "azioni tra asterischi": _AZIONE,
       "aperture tipo «Certamente!»": re.compile(r"^\s*(?:certamente|assolutamente|ovviamente)\b", re.I)}
REGOLE_TIC = {"«chiedi a Claude» a fine risposta": "Non chiudere le risposte con «dimmi chiedi a Claude»: proponilo solo se davvero non sai rispondere",
              "chiusura «se hai bisogno, dimmelo»": "Non chiudere le risposte con «se hai bisogno dimmelo» o simili: finisci quando hai risposto",
              "elenchi puntati e markdown": "Rispondi a voce, a frasi brevi: niente elenchi puntati, grassetti o markdown",
              "azioni tra asterischi": "Non descrivere azioni tra asterischi (come *accende la luce*): fai la cosa e dì il risultato",
              "aperture tipo «Certamente!»": "Parti direttamente dalla risposta, senza «Certamente!» o «Assolutamente!»"}


def conta_tic(risposte: list[str]) -> Counter:
    """Quante volte, in una serie di risposte, compare ciascun tic (serve a Rebrain per proporre regole di tono)."""
    c: Counter = Counter()
    for r in risposte:
        for nome, rx in TIC.items():
            if rx.search(r or ""):
                c[nome] += 1
    return c
