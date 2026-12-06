"""Strumenti con cui Alisa conosce se stessa: cosa sa fare, cosa ha imparato, come sta. Servono a rispondere con i fatti (non a memoria) a domande come
«cosa sai fare?», «cosa hai imparato di recente?», «come stai?», e a ritrovare da sola lo strumento giusto quando non è sicura di averlo."""
from __future__ import annotations

import re
import time

from alisai.coscienza import SERVIZI
from alisai.tools import REGISTRY, tool


def _mem():
    return REGISTRY.context["memory"]


def _fra(t: float) -> str:
    g = (time.time() - (t or time.time())) / 86400
    return "oggi" if g < 1 else "ieri" if g < 2 else f"{int(g)} giorni fa" if g < 60 else f"{int(g // 30)} mesi fa"


@tool("Elenca ciò che Alisa sa fare, a gruppi, con gli strumenti di ognuno e quando usarli. Usalo quando ti chiedono «cosa sai fare?», o quando non sei sicura di avere uno strumento per una richiesta. "
      "Con un argomento (es. «luci», «file», «rete», «memoria») mostra solo gli strumenti pertinenti.",
      argomento="Facoltativo: una parola per filtrare (es. 'rete', 'documenti', 'casa')")
def cosa_so_fare(argomento: str = "") -> str:
    gruppi: dict[str, list] = {}
    for t in sorted(REGISTRY.tools.values(), key=lambda t: t.name):
        if str(getattr(t, "source", "")).startswith("mcp:"):
            gruppi.setdefault("collegati via MCP", []).append(t)
            continue
        m = getattr(t.func, "__module__", "").rsplit(".", 1)[-1]
        gruppi.setdefault(SERVIZI.get(m, m), []).append(t)
    k = (argomento or "").strip().lower()
    righe = []
    for nome, ts in sorted(gruppi.items()):
        if k:
            ts = [t for t in ts if k in t.name.lower() or k in t.description.lower() or k in nome.lower()]
        if not ts:
            continue
        righe.append(f"{nome[:1].upper() + nome[1:]}: " + "; ".join(f"{t.name} ({re.split(r'(?<=[.!?])\s', t.description)[0][:90]})" for t in ts[:8]) + (f" … e altri {len(ts) - 8}" if len(ts) > 8 else ""))
    if not righe:
        return f"Per «{argomento}» non ho strumenti specifici: posso comunque ragionarci e cercare sul web."
    return f"Ho {len(REGISTRY.tools)} strumenti. " + "\n".join(righe)


@tool("Dice cosa ha imparato Alisa di recente (ricordi nuovi, cose capite dai discorsi, lezioni approvate, dalla scuola con altre IA), con la data. Usalo per «cosa hai imparato?», «cosa sai di me?», "
      "«cosa è cambiato in te?».", giorni="Quanti giorni indietro guardare (predefinito 14)")
def cosa_ho_imparato(giorni: int = 14) -> str:
    mem = _mem()
    chi = (REGISTRY.context["cfg"].get("nome_utente", "") or "")
    da = time.time() - max(1, min(365, int(giorni or 14))) * 86400
    righe = mem._q("SELECT testo, tipo, fonte, creato FROM fatti WHERE attivo=1 AND creato>=? AND (chi='' OR chi=?) ORDER BY creato DESC LIMIT 15", (da, chi))
    s = mem.statistiche(chi)
    origine = {"utente": "me l'hai detto tu", "auto": "l'ho capito dai tuoi discorsi", "rebrain": "approvato da te dopo una mia proposta", "scuola": "imparato a scuola da un'altra IA"}
    corr = ""
    try:   # le correzioni ricevute: sono la parte più utile di quello che impara
        from alisai import lezioni
        lz = [v for v in lezioni._leggi() if float(v.get("quando", 0)) >= da]
        if lz:
            corr = (f"\nCorrezioni ricevute e tenute davanti per non ripetere l'errore: {len(lz)}. Le ultime:\n" +
                    "\n".join(f"- {_fra(v['quando'])}: «{v['correzione'][:140]}»" for v in lz[-3:]))
    except Exception:  # noqa: BLE001
        pass
    if not righe:
        return f"Negli ultimi {giorni} giorni non ho salvato ricordi nuovi. In tutto ho {s['ricordi']} ricordi ({s['appresi_da_sola']} capiti da sola)." + corr
    return (f"Ho {s['ricordi']} ricordi in tutto, di cui {s['appresi_da_sola']} capiti da sola. Di recente:\n" +
            "\n".join(f"- {_fra(r['creato'])}: {r['testo'][:160]} ({origine.get(r['fonte'], r['fonte'])})" for r in righe) + corr)


@tool("Fa il punto su come sta Alisa adesso: schede e modelli pronti, memoria (quanti ricordi, note, routine, promemoria), proposte di miglioramento in attesa e problemi recenti. "
      "Usalo per «come stai?», «tutto a posto?», «che problemi hai?».")
def come_sto() -> str:
    mem, app = _mem(), REGISTRY.context.get("app")
    chi = (REGISTRY.context["cfg"].get("nome_utente", "") or "")
    s = mem.statistiche(chi)
    parti = [f"Memoria: {s['ricordi']} ricordi, {s['note']} note, {s['routine']} routine, {s['promemoria']} promemoria attivi, {s['messaggi']} messaggi in cronologia."]
    try:
        brain = app.brain
        pronte = [f"{b.label} ({b.model})" for b in brain.backends if b.available()]
        spente = [b.label for b in brain.backends if not b.available()]
        parti.append("Schede pronte: " + (", ".join(pronte) or "nessuna") + (f". Non disponibili: {', '.join(spente)}." if spente else "."))
        parti.append(f"IA esterna: {brain.cloud_nome if brain.claude_available else 'nessuna'}.")
    except Exception:  # noqa: BLE001
        parti.append("Non riesco a leggere lo stato delle schede.")
    try:
        from alisai import rebrain
        d = rebrain.get(app).d
        nuove = sum(1 for p in d.get("proposte", []) if p.get("stato") == "nuova")
        parti.append(f"Rebrain: {nuove} proposte di miglioramento in attesa del tuo ok." if nuove else "Rebrain: niente in attesa.")
    except Exception:  # noqa: BLE001
        pass
    try:
        from alisai.config import DATA
        lf = DATA / "alisai.log"
        if lf.exists():
            ult = [r for r in lf.read_text(encoding="utf-8", errors="replace").splitlines()[-400:] if re.search(r"\b(ERROR|Traceback)\b|^\S+ [!✗] ", r)]
            parti.append(f"Problemi recenti nel registro: {len(ult)}" + (f" (l'ultimo: {ult[-1][:140]})" if ult else "."))
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(parti)
