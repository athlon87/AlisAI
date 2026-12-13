"""Guardie contro i loop nella conversazione (soprattutto a voce, soprattutto con un'altra IA che parla a lungo).

Funzioni pure, senza rete né file, così si provano con i test:
  - lamentela_vera: «smetti di…», «continui a…» contano solo se li dice il proprietario, in una frase breve;
  - somiglianza / ripetuta: due risposte lunghe quasi uguali (la vecchia regola vedeva solo quelle sotto gli 80 caratteri);
  - puo_salvare: nessun fatto o regola entra nella memoria se è un discorso, è troppo lungo o non viene dal proprietario.
"""
from __future__ import annotations

import difflib
import re

MAX_RICORDO = 200          # un ricordo è una frase, non una predica
MAX_LAMENTELA = 140        # una lamentela vera è breve: un discorso che contiene «continui a…» è un'altra cosa
SOGLIA_RIPETIZIONE = 0.8

RX_LAMENTELA = re.compile(
    r"\b(smetti di|continui a|basta risponder\w*|non risponder\w* solo|ripondimi|rispondimi.*capito|entri in loop|ripeti sempre|discorsi scemi|cambi discorso)\b",
    re.I)

# frasi rivolte a lei («sorellina, devi smetterla…», «ti consiglio di…»): sono un discorso, non un fatto da ricordare
RX_DISCORSO = re.compile(
    r"\b(?:sorellina|devi\s+(?:smetterla|imparare|essere|cambiare|smettere)|smettila|ti\s+(?:consiglio|dico|sto\s+dicendo|ripeto|spiego|invito|esorto)|"
    r"(?:ascolt\w+)\s*(?:mi|bene)|tu\s+(?:devi|dovresti|sei|non\s+sei|continui)|continui\s+a|ti\s+limiti\s+a|salto\s+di\s+qualit[àa]|"
    r"limitarti\s+a|puoi\s+fare\s+di\s+(?:più|meglio)|dovresti\s+\w+|per\s+te\s+stessa|sforzati|ti\s+suggerisco|non\s+ignorare|mostra\s+di\s+che\s+pasta|"
    r"resta\s+vigile|sii\s+più|ripetere\s+sempre\s+le\s+stesse|dimostra\s+(?:di|sul|che))\b", re.I)

RX_SI = re.compile(r"^\s*(?:s[ìi]|ok|okay|certo|confermo|conferma|va bene|salva(?:la)?|sì,?\s*salva(?:la)?)\b[\s,.!]*(?:salva(?:la)?|confermo|pure|va bene|come regola)?[\s.!]*$", re.I)


def lamentela_vera(testo: str, proprietario: bool = True) -> bool:
    """True solo se la dice il proprietario, in una frase breve e con una delle formule di lamentela."""
    t = (testo or "").strip()
    return bool(proprietario) and 0 < len(t) <= MAX_LAMENTELA and bool(RX_LAMENTELA.search(t))


def _norma(s: str) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def somiglianza(a: str, b: str) -> float:
    """0..1: il più alto tra rapporto di difflib sul testo e Jaccard sulle parole (la seconda regge anche a frasi riordinate)."""
    na, nb = _norma(a), _norma(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    r = difflib.SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    j = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    return max(r, j)


def ripetuta(testo: str, precedenti: list[str], soglia: float = SOGLIA_RIPETIZIONE, ultime: int = 3) -> bool:
    """La risposta è quasi uguale a una delle ultime risposte di Alisa? (sotto i 25 caratteri non conta: «Sì.» è lecito)"""
    if len((testo or "").strip()) < 25:
        return False
    return any(somiglianza(testo, p) >= soglia for p in [x for x in precedenti if x][-ultime:])


def discorso_a_lei(testo: str) -> bool:
    return bool(RX_DISCORSO.search(testo or ""))


RX_TRASCRIZIONE = re.compile(r"^\s*[A-ZÀ-Ü]\w{1,15}:\s+.*\b(?:cerca\s+di|smett\w+|devi|dovresti|raggiung\w+|sorellina)\b", re.I | re.S)   # «Tommy: cerca di smettere di…»: una battuta di trascrizione salvata come fatto


def avvelenato(testo: str) -> bool:
    """Un ricordo già salvato che è in realtà una predica: è rivolto a lei («devi smetterla di…», «sorellina…») invece di dire un fatto in terza persona."""
    t = (testo or "").strip()
    return (len(t) > 60 and discorso_a_lei(t)) or (len(t) > 25 and bool(RX_TRASCRIZIONE.match(t)))


def conferma_si(testo: str) -> bool:
    return bool(RX_SI.match(testo or ""))


def puo_salvare(fatto: str, tipo: str = "", chi: str = "", proprietario_nome: str = "", famiglia=(), senza_strumenti: bool = False) -> tuple[bool, str]:
    """(ok, motivo). Vale per ricorda, gestisci_miei_ricordi «aggiungi», /ricorda e l'apprendimento automatico."""
    t = (fatto or "").strip()
    if senza_strumenti:
        return False, "In questa conversazione (con un'altra IA) non salvo niente nella memoria."
    if len(t) > MAX_RICORDO:
        return False, f"È un testo troppo lungo per un ricordo ({len(t)} caratteri, il massimo è {MAX_RICORDO}): dimmelo in una frase."
    if discorso_a_lei(t):
        return False, ("Questo è un discorso rivolto a me, non un fatto da ricordare: non lo salvo. "
                       "Se è una regola per te, riscrivila breve e in prima persona («Quando…, faccio…») e richiama lo strumento.")
    chi_n = (chi or "").strip().lower()
    noti = {str(x).lower() for x in [proprietario_nome, *(famiglia or [])] if x}
    if chi_n and chi_n not in noti:
        return False, "Non salvo ricordi o regole da una voce che non riconosco come di casa."
    if (tipo or "").lower() in ("regola", "carattere") and chi_n and chi_n != (proprietario_nome or "").strip().lower():
        return False, "Le regole di comportamento le può dare solo il proprietario."
    return True, ""


# ------------------------------------------------------------------ «sto analizzando i dati…» quando non sta facendo niente
# Dopo la risposta il modello si ferma: non esiste un lavoro «in sottofondo». Queste frasi sono inventate e si tolgono.
_VERBI_FINTI = r"(?:analizzando|processando|elaborando|esaminando|monitorando|incrociando|scansionando|raccogliendo\s+(?:i\s+|dei\s+|altri\s+)?dati|controllando|verificando|calcolando|misurando|valutando|testando|ottimizzando)"
RX_FINTA_ANALISI = re.compile(
    r"(?<!non )\bsto\s+(?:ancora\s+|già\s+|solo\s+|proprio\s+|ora\s+|adesso\s+)?" + _VERBI_FINTI + r"\b"
    r"|(?<!non )\bsto\s+(?:\S+\s+)?[\"«]?guardando[\"»]?\s+(?:i|dei|tutti i)\s+(?:dati|log|parametri|numeri|file|valori|grafici)\b"
    r"|\b(?:mi\s+(?:servono|serve|bastano|basta)|dammi|datemi|concedimi|lasciami)\s+(?:solo\s+|ancora\s+)?(?:ancora\s+|altri\s+|qualche\s+|un\s+altro\s+|un\s+)?"
    r"(?:istant[ei]|second[oi]|minut[oi]|attim[oi]|momento|po'\s+di\s+tempo)\b(?=[^.!?]*\b(?:per|che|così)\b)"
    r"|\bho\s+(?:già\s+)?(?:abbastanza\s+(?:dati|materiale|elementi)|(?:materiale|dati|elementi)\s+(?:a\s+)?sufficient[ei])\b"
    r"|\bparametri\s+di\s+analisi\s+che\s+sto\s+usando\b",
    re.I)
RX_LAVORO_VERO = re.compile(r"palestra|rebrain|notte|scaric|download|install|avvia|scansion|indicizz|approfondit|backup|lezione", re.I)   # strumenti che lasciano davvero un lavoro in corso
FRASE_NIENTE_IN_CORSO = "A dire il vero non sto analizzando niente in sottofondo: lavoro solo mentre ti rispondo, poi mi fermo."


def togli_finte_analisi(risposta: str, strumenti=()) -> str:
    """Toglie le frasi in cui racconta un lavoro in corso che non esiste e dice la verità una volta sola."""
    t = risposta or ""
    if not RX_FINTA_ANALISI.search(t) or any(RX_LAVORO_VERO.search(str(s)) for s in (strumenti or ())):
        return t
    resto = [f for f in re.split(r"(?<=[.!?…])\s+|\n+", t) if f.strip() and not RX_FINTA_ANALISI.search(f)]
    buone = " ".join(f.strip() for f in resto).strip()
    buone = re.sub(r"^(?:s[iì]|certo|esatto|ti dico la verità)\s*[,:.!]\s*", "", buone, flags=re.I)
    return (FRASE_NIENTE_IN_CORSO + (" " + buone if buone else "")).strip()
