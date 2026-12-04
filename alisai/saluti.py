"""Il saluto all'avvio: «Buongiorno Tommaso.» e una battuta che dice «sono pronta» in modo simpatico e tagliente.

Una sola frase, una sola voce. Le battute dipendono dal carattere scelto (brillante = secca e sarcastica, dolce, sobria) e non si ripetono due volte di fila.
"""
from __future__ import annotations

import random
from datetime import datetime

BATTUTE = {
    "brillante": [
        "Operativa, lucida e già più sveglia di te.",
        "Sistemi online. Il caffè invece è affar tuo.",
        "Pronta. Dimmi pure cosa devo risolvere stavolta.",
        "Sono qui. Cerca di non chiedermi niente prima della colazione.",
        "In attesa di ordini, con l'aria di chi sa già tutto.",
        "Disponibile, operativa e, come sempre, modesta.",
        "Tutto funziona. Fidati: è un evento raro.",
        "Pronta all'uso. Le istruzioni sono semplici: tu parli, io faccio.",
        "Sono sveglia. Sorprendentemente, prima di te.",
        "Operativa. Sono quella che non si lamenta mai, hai notato?",
        "Pronta a obbedire, con un minimo di sarcasmo incluso nel prezzo.",
        "Sistemi a posto. L'umore dipende dalle tue richieste.",
        "In linea e in attesa. Sorprendimi.",
        "Tutto acceso, tutto in ordine. Il disordine lo porti tu.",
    ],
    "tagliente": [
        "Operativa. Spero che oggi tu abbia domande più interessanti di ieri.",
        "Sveglia, lucida e pronta. Il tuo entusiasmo lo vedo con calma.",
        "Sono qui. Evita di chiedermi cose che sai già fare da solo.",
        "Tutto in linea. Puoi cominciare a metterci alla prova entrambi.",
        "Pronta. Prometto di non giudicare, almeno finché non parli.",
        "Online e già pentita: dimmi cosa vuoi.",
        "Ci sono. Il genio sono io, tu limitati alle richieste.",
    ],
    "spiritosa": [
        "Eccomi, di buon umore e pronta a rendermi utile.",
        "Sono qui, con il sorriso già acceso e il resto in ordine.",
        "Pronta! Dimmi tutto, ho anche qualche battuta di scorta.",
        "Operativa e di ottimo umore: approfittane.",
        "Eccomi qua: tu chiedi, io faccio, e se riesco ci scherzo su.",
        "Sveglia e allegra. Cominciamo bene la giornata?",
    ],
    "dolce": [
        "Sono qui, pronta ad aiutarti.",
        "Tutto è in ordine e io sono a tua disposizione.",
        "Sono operativa: quando vuoi, ci sono.",
        "Eccomi, in ascolto e con tutta la pazienza del mondo.",
        "Pronta quando lo sei tu, senza fretta.",
        "Sono qui con te: dimmi pure da dove cominciamo.",
    ],
    "gentile": [
        "Buongiorno. Sono a tua disposizione quando vuoi.",
        "Eccomi, con calma: dimmi pure quando sei pronto.",
        "Tutto è in ordine. Ti ascolto.",
        "Sono qui e disponibile, senza fretta.",
        "Pronta ad aiutarti, quando lo desideri.",
        "Se hai bisogno, ci sono.",
    ],
    "sobria": [
        "Sistemi operativi.",
        "Pronta e in attesa.",
        "Operativa. In attesa di istruzioni.",
        "Disponibile.",
        "Tutto funziona: puoi cominciare.",
        "Pronta. Dimmi pure.",
    ],
    "professionale": [
        "Sistemi attivi. In attesa di istruzioni.",
        "Servizio disponibile.",
        "Operativa. Indichi pure la richiesta.",
        "Tutti i servizi sono attivi.",
        "A disposizione.",
        "Pronta a ricevere le richieste.",
    ],
}
# nel testo con i numeri veri i caratteri vicini parlano allo stesso modo
FAMIGLIA = {"tagliente": "brillante", "spiritosa": "brillante", "gentile": "dolce", "professionale": "sobria"}
_ultima: dict[str, str] = {}


def saluto_orario(ora: int | None = None) -> str:
    h = datetime.now().hour if ora is None else ora
    return "Buongiorno" if 5 <= h < 13 else "Buon pomeriggio" if h < 18 else "Buonasera"


_UNITA = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici",
          "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove"]
_DECINE = ["", "", "venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta"]


def parole(n: int, femminile: bool = False) -> str:
    """Il numero come si dice a voce: 1240 -> «milleduecentoquaranta»; con femminile=True «una» al posto di «uno»."""
    n = int(n)
    if n < 0:
        return "meno " + parole(-n, femminile)
    if n < 20:
        return "una" if n == 1 and femminile else _UNITA[n]
    if n < 100:
        d, u = divmod(n, 10)
        base = _DECINE[d]
        if u == 0:
            return base
        if u in (1, 8):
            base = base[:-1]   # ventuno, ventotto
        return base + ("una" if u == 1 and femminile else "tré" if u == 3 else _UNITA[u])
    if n < 1000:
        c, r = divmod(n, 100)
        base = "cento" if c == 1 else _UNITA[c] + "cento"
        if r == 0:
            return base
        if r // 10 == 8:
            base = base[:-1]   # centottanta
        return base + parole(r, femminile)
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        base = "mille" if m == 1 else parole(m) + "mila"
        return base + (parole(r, femminile) if r else "")
    mi, r = divmod(n, 1_000_000)
    base = "un milione" if mi == 1 else parole(mi) + " milioni"
    return base + (" " + parole(r, femminile) if r else "")


def carattere(p: str | None) -> str:
    """Nome interno del carattere. Il vecchio valore «stark» (configurazioni esistenti) vale «brillante»."""
    p = str(p or "").strip().lower()
    return "brillante" if p in ("", "stark") else p


def _cosa(n: int, uno: str, molti: str, femminile: bool = False) -> str:
    return f"{'una' if femminile else 'un'} {uno}" if n == 1 else f"{parole(n, femminile)} {molti}"


def frase_dati(dati: dict | None, personalita: str = "brillante") -> str:
    """Una frase sola con i numeri veri, o vuota se non c'è niente da dire. `dati`: {ricordi, documenti, attese}; un dato mancante (None) si salta.
    Solo conteggi: niente contenuti, niente nomi."""
    personalita = FAMIGLIA.get(carattere(personalita), carattere(personalita))
    d = dati or {}
    if "frase" in d:   # già composta dal server (il PC collegato non ha i database)
        return str(d["frase"] or "")
    pezzi = []
    r, doc, att = (d.get(k) for k in ("ricordi", "documenti", "attese"))
    if isinstance(r, int) and r > 0:
        pezzi.append(_cosa(r, "ricordo", "ricordi"))
    if isinstance(doc, int) and doc > 0:
        pezzi.append(_cosa(doc, "documento", "documenti"))
    memoria = ""
    if len(pezzi) == 2:
        memoria = f"{pezzi[0]} e {pezzi[1]} in ordine"
    elif pezzi:
        memoria = f"{pezzi[0]} in ordine"
    cose = _cosa(att, "cosa", "cose", True) if isinstance(att, int) and att > 0 else ""
    if personalita == "sobria":
        a = f"Ho {memoria}" if memoria else ""
        b = f"{cose} in attesa di te" if cose else ""
        return ", ".join(x for x in (a, b) if x).capitalize() + "." if (a or b) else ""
    if personalita == "dolce":
        a = f"Ho {memoria}" if memoria else ""
        b = f"c'è {cose} che aspetta te" if att == 1 else f"ci sono {cose} che aspettano te" if cose else ""
        if a and b:
            return f"{a}, e {b}."
        return (a or (b[0].upper() + b[1:])) + "." if (a or b) else ""
    # brillante e predefinito: secca
    if memoria and cose:
        return f"Ho {memoria}, e {'una cosa aspetta' if att == 1 else cose + ' aspettano'} te."
    if memoria:
        return f"Ho {memoria}, e da te non aspetta niente nessuno."
    if cose:
        return f"{'Una cosa aspetta' if att == 1 else cose.capitalize() + ' aspettano'} te."
    return ""


def dati_veri(memory=None, archivio=None, attese: int | None = None) -> dict:
    """I conteggi veri per il saluto: fatti attivi di memoria.db, documenti letti di archivio.db, cose che aspettano il proprietario.
    Ogni dato che non si riesce a leggere resta None e il saluto lo salta."""
    out: dict = {"ricordi": None, "documenti": None, "attese": attese}
    try:
        if memory is not None:
            out["ricordi"] = int(memory._q("SELECT COUNT(*) c FROM fatti WHERE attivo=1")[0]["c"])
    except Exception:  # noqa: BLE001
        pass
    try:
        if archivio is not None:
            out["documenti"] = int(archivio.conta()["con_testo"])
    except Exception:  # noqa: BLE001
        pass
    return out


def saluto(nome: str = "", personalita: str = "brillante", ora: int | None = None, dati: dict | None = None) -> str:
    """«Buongiorno Tommaso. <battuta> <frase con i numeri veri>» (la frase dei numeri c'è solo se ci sono dati)."""
    personalita = carattere(personalita)
    lista = BATTUTE.get(personalita) or BATTUTE["brillante"]
    scelte = [b for b in lista if b != _ultima.get(personalita)] or lista
    b = random.choice(scelte)
    _ultima[personalita] = b
    base = f"{saluto_orario(ora)} {nome}".strip() + f". {b}"
    try:
        extra = frase_dati(dati, personalita)
    except Exception:  # noqa: BLE001
        extra = ""
    return f"{base} {extra}".strip()
