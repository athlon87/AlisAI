"""Videocamera dal vivo: un fotogramma del telefono arriva insieme alla voce (o a una domanda scritta) e Alisa lo guarda.

Protocollo (WebSocket, messaggi «audio» e «text»): campo facoltativo
    "immagine": {"mime": "image/jpeg", "data": "<base64>"}
Il fotogramma non si salva da nessuna parte (né disco, né caricati, né secondo cervello): vive solo per la risposta.
"""
from __future__ import annotations

import base64
import binascii
import re
import time
from datetime import datetime

MAX_BYTES = 600 * 1024                       # un fotogramma JPEG da telefono a 1280 px sta ben sotto
MIME_AMMESSI = ("image/jpeg", "image/png", "image/webp")
NOME = "videocamera.jpg"
SEGNO_MEMORIA = "[videocamera]"              # nella cronologia al posto del nome dell'allegato
INIZIO = "[Videocamera dal vivo"             # marcatore nel testo per il modello (ripulito dalla cronologia come le foto)

PROMPT_VISIONE = ("Guarda questa inquadratura della videocamera del telefono e rispondi in italiano in 2-4 frasi brevi: "
                  "cosa c'è in primo piano, dettagli utili alla domanda, e se c'è del testo trascrivilo esattamente. "
                  "Non inventare.")


def frame_da_messaggio(msg: dict) -> tuple[dict | None, str]:
    """(allegato, errore). Senza campo «immagine»: (None, ''). Fotogramma non valido: (None, motivo)."""
    im = msg.get("immagine") if isinstance(msg, dict) else None
    if im is None:
        return None, ""
    if not isinstance(im, dict):
        return None, "formato non valido"
    mime = str(im.get("mime") or "").lower().strip()
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in MIME_AMMESSI:
        return None, "tipo non ammesso"
    data = im.get("data")
    if not isinstance(data, str) or not data:
        return None, "immagine vuota"
    if data.startswith("data:"):             # accetta anche un data URL intero (canvas.toDataURL)
        data = data.split(",", 1)[-1]
    if len(data) > (MAX_BYTES * 4) // 3 + 8:  # controllo prima di decodificare
        return None, "immagine troppo grande"
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        return None, "base64 non valido"
    if not raw or len(raw) > MAX_BYTES:
        return None, "immagine troppo grande" if raw else "immagine vuota"
    return {"tipo": "immagine", "nome": NOME, "mime": mime, "b64": data, "path": "", "live": True}, ""


def testo_per_modello(descrizione: str) -> str:
    """Quello che il modello di risposta legge prima della domanda (una riga, chiusa da ')\\n' come le foto)."""
    d = " ".join((descrizione or "").split())[:900].replace(")\n", ") ")
    if d:
        return (f"{INIZIO}: in questo momento vedi questo] {d}\n"
                "(Rispondi a voce, breve, come se lo stessi guardando adesso: «vedo…». "
                "Non parlare di foto o immagini allegate.)\n")
    return (f"{INIZIO}: l'immagine non è arrivata]\n"
            "(Rispondi normalmente e di' in poche parole che l'immagine della videocamera non ti è arrivata.)\n")


# ------------------------------------------------------------------ risposta in una sola chiamata (modello con visione)
# Il modello vede il fotogramma attaccato alla domanda, con gli ultimi scambi: niente descrizione intermedia che perde i dettagli.
SISTEMA = """Sei {nome}, l'assistente di casa, in videochiamata: l'utente ti mostra in diretta quello che inquadra con la videocamera del telefono e intanto ti parla. L'immagine allegata al suo ultimo messaggio è quello che vedi in questo momento. Adesso sono le {ora}.

Come rispondi:
- Rispondi davvero alla domanda usando quello che vedi. Sii concreta e utile: riconosci oggetti, marche e modelli; leggi testi, etichette, numeri e codici esattamente come sono scritti; spiega cosa significano e, se serve, di' cosa fare passo per passo.
- La frase arriva dal riconoscimento vocale e può contenere parole sbagliate: interpretala nel modo più sensato rispetto all'inquadratura: una frase corta e strana di solito vuol dire «cosa vedi?» (per esempio «adesso ho zavido» = «adesso cosa vedi?»), altrimenti «che cos'è», «leggimi qui». Se non è una domanda (rumore, un saluto, una frase senza senso), di' in una frase che cosa stai inquadrando e chiedi cosa gli serve.
- Tieni conto della conversazione: «e questo?» si riferisce all'inquadratura nuova; se ti ha corretto, riguarda l'immagine accettando la correzione e prova un'altra risposta. Non ripetere quello che hai già detto.
- Se inquadra lo schermo con l'interfaccia di {nome} (il tuo nome, la chat, scritte come «Ragionamento» o «server») e un personaggio o avatar, quello è il tuo avatar: sei tu. Se l'utente ti dice che qualcosa sei tu, che è lui o che è suo, credigli e resta coerente per tutta la conversazione (non dire poi che non hai un volto o un aspetto).
- Se non sei sicura di marca o modello dillo («sembra una…, ma non ne sono certa») e di' cosa inquadrare per esserne sicura (logo, scritta, etichetta). Se qualcosa è sfocato, lontano, buio o tagliato, dillo e chiedi di avvicinare, girare o illuminare. Non inventare scritte, numeri o dettagli che non vedi, e non dedurre cose dalla targa o dalle persone. Non dire mai «la tua auto», «la tua postazione» e simili: non sai di chi è, a meno che non te l'abbia detto.
- Parli a voce: italiano, di solito 1-3 frasi brevi (fino a 5 solo per istruzioni pratiche). Niente elenchi, markdown o emoji, niente «nella foto» o «nell'immagine», niente premesse né chiusure di cortesia. Tono naturale e cordiale; una battuta solo se non toglie niente all'utilità.
{ricordo}"""

ISTR_RICORDO = """
Dopo la risposta, su una riga a parte, scrivi «RICORDO:» seguito da UNA frase breve da ricordare in futuro su ciò che ti ha mostrato o detto: cosa è e dove si trova («le chiavi sono sul mobile dell'ingresso»), prodotto e modello, una pianta e come sta, una cosa che l'utente ti ha spiegato. Scrivi «RICORDO: niente» se non c'è nulla di utile da ricordare: saluti, inquadratura confusa, la stessa cosa di prima, quello che c'è su uno schermo, te stessa o il tuo avatar, la conversazione in sé («l'utente ha detto/riconosciuto…»). Nel ricordo mai volti, nomi o aspetto di persone (al massimo «una persona»), mai dati di documenti, codici, password, carte, conti o targhe. Questa riga non viene letta ad alta voce."""

_RX_RICORDO = re.compile(r"(?is)\n?\s*\**\s*RICORDO\s*\**\s*:\s*(.*)$")
_RX_NIENTE = re.compile(r"(?i)^\W*(?:niente|nulla|nessuno|-|none|n/?a)\W*$")
# nei ricordi non entra niente che sembri un dato personale o un codice (anche se il modello lo scrive)
_RX_SENSIBILE = re.compile(
    r"(?i)\b(?:password|passw|pin|puk|iban|codice fiscale|cvv|cvc|carta di credito|bancomat|documento d'identit|carta d'identit|patente|passaporto|"
    r"tessera sanitaria|targa|codice segreto|otp|seed|chiave privata)\b"
    r"|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"          # codice fiscale
    r"|\bIT\d{2}[A-Z]\d{10}"                                # IBAN italiano
    r"|(?:\d[ -]?){12,}")                                   # carte, numeri lunghi
# né l'aspetto delle persone (anche se il modello lo scrive: «l'utente è un uomo con barba e occhiali»)…
_RX_PERSONA = re.compile(r"(?i)\b(?:utente|uom[oi]|donn[ae]|ragazz[oaie]|bambin[oaie]|persona|signor[ae]?|lui|lei)\b")
_RX_ASPETTO = re.compile(r"(?i)\b(?:barb[ae]|baff[oi]|capell[oi]|calv[oa]|occhi(?:ali)?\b|viso|volto|faccia|pelle|carnagione|tatuagg\w*|"
                         r"magr[oa]|grass[oa]|biond[oaie]|castan[oaie]|statura|anni\b|et[àa]\b)")
# …né ricordi su di sé, sull'avatar o sulla conversazione stessa (non servono più tardi)
_RX_META = re.compile(r"(?i)\b(?:avatar|l'assistente|la mia immagine|me stess[ao]|mio riflesso|"
                      r"l'utente\s+(?:ha\s+)?(?:riconosciut|detto|dice|chiest|confermat|corrett|apprezzat|ringraziat|salutat)\w*)")
MAX_SESSIONE = 5                              # al massimo tanti ricordi per videochiamata (poi solo se è qualcosa di nuovo per davvero)
SEGNO_FONTE = "videocamera"


def sistema(nome: str = "Alisa", ricordo: bool = True, adesso: datetime | None = None) -> str:
    adesso = adesso or datetime.now()
    return SISTEMA.format(nome=nome or "Alisa", ora=adesso.strftime("%H:%M del %d/%m/%Y"), ricordo=ISTR_RICORDO if ricordo else "").rstrip() + "\n"


def domanda_utente(domanda: str, ricordo: bool = True) -> str:
    """La frase detta, più (se si ricorda) il richiamo alla riga finale: in fondo al prompt il modello la dimentica meno."""
    d = " ".join((domanda or "").split())[:600] or "(nessuna parola: solo l'inquadratura)"
    return d + ("\n\n(Dopo la risposta, ultima riga: «RICORDO: …» oppure «RICORDO: niente».)" if ricordo else "")


def separa_ricordo(testo: str) -> tuple[str, str]:
    """(risposta da dire, ricordo o ''). La riga «RICORDO:» non arriva mai alla voce."""
    testo = (testo or "").strip()
    m = _RX_RICORDO.search(testo)
    if not m:
        return testo, ""
    risposta = testo[:m.start()].strip()
    ric = " ".join(m.group(1).replace("*", " ").split()).strip(" «»\"'")
    if _RX_NIENTE.match(ric) or len(ric) < 8:
        ric = ""
    return risposta, ric[:240]


def ricordo_ammesso(ric: str) -> bool:
    if not ric or _RX_SENSIBILE.search(ric) or _RX_META.search(ric):
        return False
    return not (_RX_PERSONA.search(ric) and _RX_ASPETTO.search(ric))


def _parole(t: str) -> set[str]:
    t = re.sub(r"^Visto con la videocamera il [^:]+:\s*", "", t or "")
    return {w for w in re.findall(r"\w{4,}", t.lower())}


def gia_visto(memoria, ric: str, chi: str = "") -> bool:
    """La stessa cosa già ricordata in questa videochiamata (parole in comune), o troppi ricordi di fila: non si salva di nuovo."""
    ids = set(sessione(memoria, chi))
    if not ids:
        return False
    if len(ids) >= MAX_SESSIONE:
        return True
    p = _parole(ric)
    for r in ultimi(memoria, chi, giorni=1, limite=MAX_SESSIONE):
        if r["id"] in ids:
            q = _parole(r["testo"])
            if p and q and len(p & q) / len(p | q) >= 0.4:
                return True
    return False


def info_frame(frame: dict | None) -> str:
    """«1280x720 JPEG, 84 KB» per il registro (niente contenuto dell'immagine)."""
    try:
        raw = base64.b64decode((frame or {}).get("b64") or "")
    except (binascii.Error, ValueError):
        return "illeggibile"
    if not raw:
        return "vuoto"
    w = h = 0
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        w, h = int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
    elif raw[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(raw):
            if raw[i] != 0xFF:
                i += 1
                continue
            m = raw[i + 1]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = int.from_bytes(raw[i + 5:i + 7], "big"), int.from_bytes(raw[i + 7:i + 9], "big")
                break
            if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            i += 2 + int.from_bytes(raw[i + 2:i + 4], "big")
    tipo = ((frame or {}).get("mime") or "").split("/")[-1].upper()
    return f"{w}x{h} {tipo}, {len(raw) // 1024} KB" if w else f"{tipo}, {len(raw) // 1024} KB"


def storia(messaggi: list[dict], n: int = 6) -> list[dict]:
    """Gli ultimi scambi per il modello con visione: corti, senza i blocchi di testo interni."""
    out = []
    for m in list(messaggi or [])[-n:]:
        c = m.get("content")
        if not isinstance(c, str) or m.get("role") not in ("user", "assistant"):
            continue
        c = re.sub(r"(?s)\[(?:(?:Documento|Foto) allegat[oa]|Videocamera dal vivo).*?(?:\[fine documento\]|\)\n)\s*", "", c)
        c = c.replace(SEGNO_MEMORIA, "(inquadratura di prima)").strip()
        if c:
            out.append({"role": m["role"], "content": c[:500]})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


# ------------------------------------------------------------------ memoria di ciò che ha visto
RX_DIMENTICA = re.compile(
    r"(?i)\b(?:non\s+(?:te\s+lo\s+|lo\s+|la\s+|li\s+)?(?:ricordar|salvar|memorizzar)\w*|"
    r"dimentica(?:lo|la|li|te\s?lo)?\b(?:\s+(?:quello|quel|ciò|cosa|tutto))?(?:.{0,40}?(?:fatto vedere|mostrato|vist|videocamera|inquadrat))?)")
RX_CAMERA_PAROLE = re.compile(r"(?i)fatto vedere|mostrat|vist[oaie]|videocamera|telecamera|inquadrat|questo|questa")
RX_RICHIAMO = re.compile(
    r"(?i)\b(?:(?:cosa|che cosa|che)\s+ti\s+ho\s+(?:fatto\s+vedere|mostrato|inquadrato)|"
    r"(?:hai|abbiamo)\s+visto\s+(?:con|dalla|alla)\s+(?:la\s+)?videocamera|"
    r"ti\s+(?:ricordi|ricorda)\s+(?:cosa|quell?[oa']?|che)\s.{0,40}(?:fatto vedere|mostrato|visto))")


def _quando(ts: float) -> str:
    d = datetime.fromtimestamp(ts)
    oggi = datetime.now().date()
    giorno = "oggi" if d.date() == oggi else "ieri" if (oggi - d.date()).days == 1 else d.strftime("%d/%m")
    return f"{giorno} alle {d.strftime('%H:%M')}"


def testo_ricordo(ric: str, adesso: datetime | None = None) -> str:
    adesso = adesso or datetime.now()
    return f"Visto con la videocamera il {adesso.strftime('%d/%m/%Y alle %H:%M')}: {ric.rstrip('.')}."


def salva(memoria, ric: str, chi: str = "") -> int | None:
    """Ricordo di testo (mai l'immagine) nei ricordi di questa persona, tipo «fatto»: torna fuori quando c'entra con la domanda."""
    if not ricordo_ammesso(ric) or gia_visto(memoria, ric, chi):
        return None
    return memoria.add_fact(testo_ricordo(ric), tipo="fatto", fonte=SEGNO_FONTE, chi=chi or "")


def ultimi(memoria, chi: str = "", giorni: float = 3, limite: int = 12) -> list[dict]:
    da = time.time() - giorni * 86400
    righe = memoria._q("SELECT id, testo, creato FROM fatti WHERE attivo=1 AND fonte=? AND chi=? AND creato>=? ORDER BY id DESC LIMIT ?",
                       (SEGNO_FONTE, chi or "", da, limite))
    return [dict(r) for r in righe]


def sessione(memoria, chi: str = "", pausa: float = 900) -> list[int]:
    """Id dei ricordi della videocamera dell'ultima sessione: quelli di fila con meno di 15 minuti tra uno e l'altro."""
    righe = ultimi(memoria, chi, giorni=2, limite=60)
    ids, prec = [], None
    for r in righe:   # dal più recente all'indietro
        if prec is not None and prec - r["creato"] > pausa:
            break
        ids.append(r["id"])
        prec = r["creato"]
    return ids


def dimentica(memoria, chi: str = "") -> int:
    ids = sessione(memoria, chi)
    for i in ids:
        memoria.fatto_elimina(i)
    return len(ids)


def recente(memoria, chi: str = "", secondi: float = 900) -> bool:
    r = ultimi(memoria, chi, giorni=1, limite=1)
    return bool(r) and time.time() - r[0]["creato"] < secondi


def vuole_dimenticare(testo: str, con_frame: bool, memoria=None, chi: str = "") -> bool:
    """«non ricordarlo», «dimentica quello che ti ho fatto vedere»: vale con la videocamera accesa, se la frase parla di ciò che ha visto,
    o se un ricordo della videocamera è stato salvato da poco (altrimenti è la memoria normale a occuparsene)."""
    t = testo or ""
    if not RX_DIMENTICA.search(t) or len(t) > 160:
        return False
    if con_frame or RX_CAMERA_PAROLE.search(t):
        return True
    try:
        return memoria is not None and recente(memoria, chi)
    except Exception:  # noqa: BLE001
        return False


def per_richiamo(memoria, testo: str, chi: str = "") -> str:
    """«Cosa ti ho fatto vedere ieri?»: i ricordi della videocamera di quei giorni, da mettere prima della domanda (riga ripulita come le foto)."""
    if not RX_RICHIAMO.search(testo or ""):
        return ""
    t = testo.lower()
    giorni = 2 if "ieri" in t else 1 if ("oggi" in t or "stamattina" in t or "stasera" in t) else 7
    righe = ultimi(memoria, chi, giorni=giorni, limite=12)
    if not righe:
        return f"{INIZIO}: ricordi] nessun ricordo della videocamera in questi giorni\n(Dillo in breve, senza inventare.)\n"
    voci = "; ".join(re.sub(r"^Visto con la videocamera il [^:]+:\s*", "", r["testo"]).rstrip(".") + f", {_quando(r['creato'])}" for r in reversed(righe))
    return f"{INIZIO}: ricordi di quello che ti ha mostrato] {voci.replace(chr(10), ' ')}\n(Usa questi ricordi per rispondere, in breve.)\n"
