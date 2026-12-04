"""«Cosa aspetta me?»: a voce, quante decisioni aspettano l'utente e le prime due-tre (conteggi e nomi di componenti, mai testi di conversazioni)."""
from __future__ import annotations

import logging

from alisai import attese
from alisai.tools import REGISTRY, tool

log = logging.getLogger("tools.attese")

try:
    from alisai import brain as _brain
    _brain.TOOL_GROUPS.setdefault("attese", r"decid\w+|approv\w+|in sospeso|aspett\w+|da fare per me|cosa devo")
except Exception:  # noqa: BLE001
    log.debug("gruppo attese non registrato", exc_info=True)


@tool("Dice cosa aspetta una decisione dell'utente: proposte di Rebrain e della Palestra da approvare, nuove abilità, promemoria scaduti, dispositivi nuovi di casa, "
      "componenti che non funzionano, errori gravi non letti. Per «cosa devo decidere?», «cosa aspetta me?», «ho qualcosa da approvare?». "
      "Il risultato è già la risposta da dire: riferiscilo così com'è, senza aggiungere dati.")
def cosa_aspetta_me() -> str:
    app = REGISTRY.context["app"]
    chi = str(getattr(app.brain._tl, "chi", "") or "")
    nome = str(app.cfg.get("nome_utente", ""))
    prop = chi in ("", nome)
    return attese.a_voce(attese.quadro(app, chi, prop, forza=True)["voci"])
