"""Strumenti con cui Alisa cambia cervello, voce e va «tutto locale» a comando (a voce o in chat).

La logica sta in `alisai/scelte.py`. Prima di eseguirli, `Brain._chiama` controlla che la richiesta l'abbia fatta il proprietario adesso:
un testo letto (pagina, email, documento) che dice «passa al cloud» o «tutto locale» non fa scattare niente.
L'esito è già la risposta finale (dati veri scritti dal codice): va riferito così com'è.
"""
from __future__ import annotations

import logging

from alisai import scelte
from alisai.tools import tool

log = logging.getLogger("tools.cervello")

# Il cervello offre gli strumenti per gruppo (nome del modulo): senza una voce qui il modello piccolo non li vedrebbe.
try:
    from alisai import brain as _brain
    _brain.TOOL_GROUPS.setdefault(
        "cervello",
        r"cervell\w*|\bmodello\b|\blocale\b|in locale|\bcloud\b|\bclaude\b|\bfree\b|hermes|\bvoce\b|kokoro|piper|\bedge\b|ibrid\w*|"
        r"niente (deve )?uscire|nulla deve uscire|come prima|\bgemma|qwen|llama")
except Exception:  # noqa: BLE001
    log.debug("gruppo cervello non registrato", exc_info=True)


@tool("Cambia il cervello di Alisa a comando dell'utente: «passa al cervello locale», «torna al cloud / a Claude», «usa FREE», «torna ibrida», «usa Gemma / qwen3:8b». "
      "Verifica prima che l'opzione esista davvero (modello installato, chiave presente) e poi la imposta. Il risultato è già la risposta da dire: riferiscilo così com'è, senza aggiungere dati.",
      cosa="locale | cloud | free | ibrido | modello:<nome> (es. modello:qwen3:8b, modello:gemma)")
def cambia_cervello(cosa: str) -> str:
    return scelte.cambia_cervello(cosa)


@tool("Cambia la voce di Alisa a comando: «voce locale» (Kokoro/Piper/Windows, niente va su internet) o «voce cloud» (Edge, online). Controlla che il motore sia installato e lo carica. "
      "Il risultato è già la risposta da dire: riferiscilo così com'è.",
      quale="locale | cloud | kokoro | piper | sapi")
def cambia_voce(quale: str) -> str:
    return scelte.cambia_voce(quale)


@tool("Modalità «tutto locale»: «alisa, tutto in locale», «niente deve uscire». Imposta il cervello locale, spegne Claude/servizio esterno, FREE e Hermes (e la voce online), "
      "si ricorda i valori di prima e riferisce cosa ha spento e cosa resta acceso. Il risultato è già la risposta da dire: riferiscilo così com'è.")
def tutto_locale() -> str:
    return scelte.tutto_locale()


@tool("Esce dalla modalità «tutto locale» e rimette ESATTAMENTE i valori di prima (cervello, Claude, FREE, Hermes, voce): riapre l'uscita dei dati, quindi chiede conferma. "
      "Per «torna come prima». Il risultato è già la risposta da dire: riferiscilo così com'è.", dangerous=True)
def torna_come_prima() -> str:
    return scelte.torna_come_prima()


torna_come_prima.conferma = lambda: ("Riapro l'uscita dei dati: Claude, FREE, Hermes e la voce tornano come prima di «tutto locale» "
                                      "e le domande potranno di nuovo uscire dal computer. Confermi?")
