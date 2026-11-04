"""Il saluto all'avvio: «Buongiorno Tommaso.» e una battuta che dice «sono pronta» in modo simpatico e tagliente.

Una sola frase, una sola voce. Le battute dipendono dal carattere scelto (stark = sarcastica, dolce, sobria) e non si ripetono due volte di fila.
"""
from __future__ import annotations

import random
from datetime import datetime

BATTUTE = {
    "stark": [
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
    "dolce": [
        "Sono qui, pronta ad aiutarti.",
        "Tutto è in ordine e io sono a tua disposizione.",
        "Sono operativa: quando vuoi, ci sono.",
        "Eccomi, in ascolto e con tutta la pazienza del mondo.",
        "Pronta quando lo sei tu, senza fretta.",
        "Sono qui con te: dimmi pure da dove cominciamo.",
    ],
    "sobria": [
        "Sistemi operativi.",
        "Pronta e in attesa.",
        "Operativa. In attesa di istruzioni.",
        "Disponibile.",
        "Tutto funziona: puoi cominciare.",
        "Pronta. Dimmi pure.",
    ],
}
_ultima: dict[str, str] = {}


def saluto_orario(ora: int | None = None) -> str:
    h = datetime.now().hour if ora is None else ora
    return "Buongiorno" if 5 <= h < 13 else "Buon pomeriggio" if h < 18 else "Buonasera"


def saluto(nome: str = "", personalita: str = "stark", ora: int | None = None) -> str:
    """«Buongiorno Tommaso. <battuta>»"""
    lista = BATTUTE.get(personalita) or BATTUTE["stark"]
    scelte = [b for b in lista if b != _ultima.get(personalita)] or lista
    b = random.choice(scelte)
    _ultima[personalita] = b
    return f"{saluto_orario(ora)} {nome}".strip() + f". {b}"
