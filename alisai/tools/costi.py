"""Budget e costi a voce: «quanto ho speso?» e «metti un limite di 5 euro al mese».

La logica sta in `alisai/costi.py`. Le cifre sono sempre STIME dallo storico (mai inventate dal modello): l'esito è già la risposta.
Cambiare un tetto è un'azione delicata: solo il proprietario, a parole sue (Brain._chiama controlla), con conferma.
"""
from __future__ import annotations

import logging

from alisai import costi
from alisai.tools import REGISTRY, tool

log = logging.getLogger("tools.costi")

try:
    from alisai import brain as _brain
    _brain.TOOL_GROUPS.setdefault("costi", r"spes\w+|spend\w+|\bcost[io]\b|budget|\btett\w+|\blimit\w+|\beuro\b|€")
except Exception:  # noqa: BLE001
    log.debug("gruppo costi non registrato", exc_info=True)


def _proprietario(app) -> bool:
    chi = str(getattr(app.brain._tl, "chi", "") or "").strip().lower()
    nome = str(app.cfg.get("nome_utente", "") or "").strip().lower()
    return not chi or chi == nome


@tool("Dice quanto è stato speso con i servizi a pagamento (Claude a consumo, ChatGPT, OpenRouter…) oggi e questo mese, per servizio, e a che punto sono i tetti. "
      "Per «quanto ho speso?», «quanto ho speso oggi con Claude?», «a che punto sono con il budget?». Le cifre sono stime. "
      "Il risultato è già la risposta da dire: riferiscilo così com'è, senza aggiungere dati.",
      periodo="oggi | mese | (vuoto = entrambi)", servizio="facoltativo: claude, openai, groq, openrouter, hermes…")
def quanto_ho_speso(periodo: str = "", servizio: str = "") -> str:
    app = REGISTRY.context["app"]
    if not _proprietario(app):
        return "I costi li può vedere solo il proprietario."
    return costi.a_voce(periodo, servizio, app.cfg)


@tool("Mette, cambia o toglie un tetto di spesa (importo 0 = toglie): «metti un limite di 5 euro al mese», «tetto di 2 euro al giorno per Claude», «togli il limite». "
      "Solo se l'utente lo chiede lui adesso a parole sue. Il risultato è già la risposta da dire.", dangerous=True,
      importo="euro (0 per togliere)", periodo="giorno | mese", servizio="vuoto = totale, oppure claude, openai, groq…")
def imposta_limite(importo: float, periodo: str = "mese", servizio: str = "") -> str:
    app = REGISTRY.context["app"]
    ok, r = costi.verifica_modifica(app.brain, {"importo": importo, "periodo": periodo, "servizio": servizio})
    if not ok:
        return str(r)
    return costi.imposta_limite(app.cfg, r["importo"], r["periodo"], r["servizio"])   # valori presi dalla frase dell'utente, non dal modello
