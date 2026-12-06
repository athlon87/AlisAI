"""Strumenti di memoria: fatti, note, promemoria, timer."""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta

from alisai.tools import REGISTRY, tool


def _mem():
    return REGISTRY.context["memory"]


@tool("Memorizza in modo permanente un'informazione sull'utente o una sua preferenza "
      "(es. 'il suo colore preferito è il blu', 'lavora come sviluppatore'). Usalo ogni volta che "
      "l'utente ti dice qualcosa di sé che vale la pena ricordare, e ogni volta che ti corregge o ti dice come vuole che ti comporti "
      "(allora tipo «regola», scritta breve e in prima persona: «Quando mi chiede il meteo, dico anche se serve l'ombrello»).",
      fatto="Il fatto in terza persona, oppure la regola in prima persona",
      tipo="profilo (chi è), persona (qualcuno che conosce), preferenza, regola (come vuole che ti comporti), obiettivo, fatto (altro). Vuoto = lo capisco io")
def ricorda(fatto: str, tipo: str = "") -> str:
    app = REGISTRY.context.get("app")
    c = getattr(getattr(app, "tl", None), "client", None)
    chi = (getattr(c, "user", "") or "").strip()
    t = tipo.strip().lower() or None
    esito = salva_con_guardia(fatto, t or "", fonte="utente")
    if isinstance(esito, str):
        return esito   # rifiutato (troppo lungo, discorso, voce non del proprietario) o in attesa di conferma
    return "Memorizzato."


def controlla_scrittura(fatto: str, tipo: str = "") -> tuple[bool, str]:
    """Guardia comune a tutte le scritture in memoria fatte da lei (ricorda, gestisci_miei_ricordi «aggiungi», /ricorda, apprendimento)."""
    from alisai import guardia
    cfg = REGISTRY.context.get("cfg")
    app = REGISTRY.context.get("app")
    chi, _ = _chi_richiede()
    brain = getattr(app, "brain", None)
    try:
        senza = bool(brain and brain.modo().get("senza_strumenti"))   # «Chiamata con un'altra IA»: niente scritture
    except Exception:  # noqa: BLE001
        senza = False
    return guardia.puo_salvare(fatto, tipo, chi, cfg.get("nome_utente", "") if cfg else "", (cfg.get("famiglia", []) if cfg else []) or [], senza)


RX_REGOLA_CHIESTA = re.compile(r"(?i)\b(ricorda\w*|memorizza\w*|salva\w*|segna(?:telo|lo)?|tieni(?:lo)? a mente|regola|d['’]ora in poi|da (?:adesso|ora) in poi|"
                               r"la prossima volta|ogni volta che|quando ti (?:chiedo|dico|parlo)|(?:non )?voglio che|vorrei che|mai più)\b")


def _regola_chiesta() -> bool:
    """Il proprietario, nel messaggio a cui sta rispondendo adesso, ha chiesto a parole di ricordare o di comportarsi in un certo modo?
    Conta solo ciò che ha scritto lui e solo se è breve: un documento incollato non è una richiesta."""
    brain = getattr(REGISTRY.context.get("app"), "brain", None)
    try:
        q = str(getattr(brain._tl, "q", "") or "")
        return bool(brain._e_proprietario() and 0 < len(q) <= 600 and RX_REGOLA_CHIESTA.search(q))
    except Exception:  # noqa: BLE001
        return False


def salva_con_guardia(fatto: str, tipo: str = "", fonte: str = "utente"):
    """Salva se la guardia lo permette. Ritorna l'id del ricordo, oppure una frase (str) se rifiutato / se la regola attende la conferma."""
    from alisai.memory import classifica
    ok, motivo = controlla_scrittura(fatto, tipo)
    if not ok:
        return motivo
    mem = _mem()
    chi, _pro = _chi_richiede()
    tp = (tipo or "").strip().lower() or classifica(fatto)
    if tp == "regola" and fonte == "utente" and _regola_chiesta():   # l'ha chiesta il proprietario a parole («ricordalo come regola», «d'ora in poi…»): quella È la conferma
        return mem.add_fact(fatto, tipo="regola", fonte=fonte, chi=chi)
    if tp == "regola":   # una regola che decide di salvare lei entra nel prompt di ogni richiesta e cambia come si comporta: serve il «sì» del proprietario nel messaggio dopo
        mem.regola_attesa = {"testo": fatto.strip(), "tipo": "regola", "chi": chi, "fonte": fonte, "t": time.time()}
        return ("Questa è una regola: da adesso cambierebbe il mio modo di rispondere sempre. Non l'ho ancora salvata. "
                f"Il testo sarebbe: «{fatto.strip()}». Se la vuoi davvero, dimmi «sì, salvala».")
    return mem.add_fact(fatto, tipo=tp, fonte=fonte, chi=chi if tp in ("profilo", "persona", "preferenza", "obiettivo") else "")


@tool("Dimentica le informazioni memorizzate che contengono un certo testo.", testo="Testo da cercare")
def dimentica(testo: str) -> str:
    removed = _mem().delete_fact(testo)
    return f"Dimenticato: {removed}" if removed else "Nessun ricordo corrispondente."


@tool("Salva una nota.", titolo="Titolo breve", testo="Contenuto della nota")
def salva_nota(titolo: str, testo: str) -> str:
    return f"Nota salvata (id {_mem().add_note(titolo, testo)})."


@tool("Cerca o elenca le note salvate.", cerca="Testo da cercare (vuoto = tutte)")
def leggi_note(cerca: str = "") -> str:
    rows = _mem().search_notes(cerca)
    return "\n".join(f"[{r['id']}] {r['titolo']}: {r['testo']}" for r in rows) or "Nessuna nota."


@tool("Elimina una nota dato il suo id.", dangerous=True, id="Id della nota")
def elimina_nota(id: int) -> str:
    _mem().delete_note(id)
    return "Nota eliminata."


@tool("Crea un promemoria o un timer. AlisAI lo annuncerà a voce all'ora indicata.",
      testo="Cosa ricordare",
      quando="Data/ora nel formato 'AAAA-MM-GG HH:MM' oppure 'HH:MM' (oggi/domani)",
      tra_minuti="In alternativa: tra quanti minuti (es. 10). Usa 0 se hai indicato 'quando'.")
def promemoria(testo: str, quando: str = "", tra_minuti: float = 0) -> str:
    now = datetime.now()
    if tra_minuti and tra_minuti > 0:
        due = now + timedelta(minutes=tra_minuti)
    elif quando:
        due = None
        for fmt in ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M", "%H:%M", "%H.%M"):
            try:
                due = datetime.strptime(quando.strip(), fmt)
                break
            except ValueError:
                continue
        if due is None:
            return "Formato data non capito: usa 'AAAA-MM-GG HH:MM' oppure 'HH:MM'."
        if due.year == 1900:
            due = due.replace(year=now.year, month=now.month, day=now.day)
            if due < now:
                due += timedelta(days=1)
    else:
        return "Indica 'quando' oppure 'tra_minuti'."
    rid = _mem().add_reminder(testo, due.timestamp())
    return f"Promemoria {rid} impostato per {due:%d/%m %H:%M}."


@tool("Elenca i promemoria attivi.")
def elenca_promemoria() -> str:
    rows = _mem().pending_reminders()
    return "\n".join(f"[{r['id']}] {datetime.fromtimestamp(r['quando']):%d/%m %H:%M} - {r['testo']}"
                     for r in rows) or "Nessun promemoria."


@tool("Annulla un promemoria dato il suo id.", id="Id del promemoria")
def annulla_promemoria(id: int) -> str:
    _mem().done_reminder(id)
    return "Promemoria annullato."


@tool("Cerca nella cronologia delle conversazioni passate.", cerca="Testo da cercare")
def cerca_cronologia(cerca: str) -> str:
    rows = _mem()._q("SELECT ruolo, testo, quando FROM cronologia WHERE testo LIKE ? ORDER BY id DESC LIMIT 15",
                     (f"%{cerca}%",))
    return "\n".join(f"{time.strftime('%d/%m %H:%M', time.localtime(r['quando']))} {r['ruolo']}: {r['testo'][:300]}"
                     for r in rows) or "Niente trovato."


_META = set("ricordi ricordo ricorda cerca cercare cerchi trova trovare nella nelle nello dell della delle degli quello quella quelli cosa cose sai dimmi dimmelo "
            "parlato parlati detto dette tutto tutti tutte persone persona ospiti ospite conversazione conversazioni messaggi messaggio imparato imparata "
            "discord telegram canale canali memoria database second brain sono stati stato fatto fatti dentro ultimi ultime ultimo recenti".split())


def _chi_richiede() -> tuple[str, bool]:
    """(nome di chi chiede, è il proprietario?): ognuno cerca solo tra i ricordi suoi e di casa; il proprietario in tutti."""
    app = REGISTRY.context.get("app")
    c = getattr(getattr(app, "tl", None), "client", None)
    chi = (getattr(c, "user", "") or "").strip()
    if not c:   # nessun client (es. un Echo): vale chi ha fatto la richiesta al cervello
        chi = (getattr(getattr(getattr(app, "brain", None), "_tl", None), "chi", "") or "").strip()
    nome = (REGISTRY.context["cfg"].get("nome_utente", "") or "").strip()
    return chi, chi == "" or chi.lower() == nome.lower()


@tool("Cerca DAVVERO nei ricordi (cosa sai delle persone) e nelle conversazioni passate, anche per canale (web, pc, telegram, discord) o per persona. "
      "Usalo quando ti chiedono cosa ricordi, cosa sai di qualcuno, cosa è stato detto su Discord o Telegram, o prima di dire «non ricordo». "
      "Ritorna i ricordi con il loro id (per correggerli con correggi_ricordo) e le frasi trovate.",
      cerca="Parole da cercare (vuoto = i più recenti)", canale="web, pc, telegram o discord (vuoto = tutti)", persona="Nome della persona (vuoto = tutte)")
def cerca_ricordi(cerca: str = "", canale: str = "", persona: str = "") -> str:
    import re

    from alisai.memory import _radici
    mem = _mem()
    chi, pro = _chi_richiede()
    nome_pro = (REGISTRY.context["cfg"].get("nome_utente", "") or "").strip()
    casa = {str(p).lower() for p in [nome_pro, *(REGISTRY.context["cfg"].get("famiglia", []) or [])] if p}
    testo = (cerca or "").lower()
    canale = (canale or "").strip().lower()
    for k in ("discord", "telegram", "web", "pc"):
        if not canale and re.search(rf"\b{k}\b", testo):
            canale = k
    visibili = mem._q("SELECT id, testo, tipo, fonte, chi FROM fatti WHERE attivo=1 ORDER BY id DESC LIMIT 600")
    if not pro:
        visibili = [r for r in visibili if (r["chi"] or "") == "" or r["chi"].lower() == chi.lower()]
    nomi = {(r["chi"] or "").lower(): r["chi"] for r in visibili if r["chi"]} | {c: c.capitalize() for c in casa}
    persona = (persona or "").strip()
    parole = [w for w in re.findall(r"[a-zà-ù0-9]{3,}", testo) if w not in _META]
    if not persona:   # un nome nella frase = quella persona
        persona = next((nomi[w] for w in parole if w in nomi), "")
    parole = [w for w in parole if w != persona.lower()]
    radici = _radici(" ".join(parole))
    # ricordi
    def pertinente(r) -> bool:
        if persona and (r["chi"] or "").lower() != persona.lower():
            return False
        if canale == "discord" and not ((r["chi"] or "") and r["chi"].lower() not in casa):   # su Discord imparano soprattutto dagli ospiti
            return False
        return not radici or bool(radici & _radici(r["testo"]))
    ricordi = [r for r in visibili if pertinente(r)][:12]
    # conversazioni
    cond, args = ["ruolo IN ('utente','alisai')"], []
    if canale:
        cond.append("canale=?" if canale != "web" else "(canale='' OR canale='web')")
        args += [canale] if canale != "web" else []
    righe = mem._q(f"SELECT ruolo, testo, canale, quando FROM cronologia WHERE {' AND '.join(cond)} ORDER BY id DESC LIMIT 400", tuple(args))
    conv = []
    for r in righe:
        m = re.match(r"\[([^\]]{1,40})\]\s*(.*)", r["testo"] or "", re.S)
        autore, t = (m.group(1), m.group(2)) if m else (nome_pro or "utente", r["testo"] or "")
        if not pro and autore.lower() != chi.lower() and r["ruolo"] == "utente":
            continue
        if not pro and r["ruolo"] == "alisai":   # le risposte si vedono solo accanto a una domanda tua: qui le saltiamo
            continue
        if persona and autore.lower() != persona.lower():
            continue
        if radici and not (radici & _radici(t)):
            continue
        conv.append(f"{time.strftime('%d/%m %H:%M', time.localtime(r['quando']))} [{r['canale'] or 'web'}] {autore if r['ruolo'] == 'utente' else 'Alisa'}: {t[:240]}")
        if len(conv) >= 15:
            break
    if ricordi:   # cercarli li rinforza: contano di più e si accendono nella Sinapsi
        ids = [r["id"] for r in ricordi]
        mem._q(f"UPDATE fatti SET peso=peso+0.1, usi=usi+1, ultimo=? WHERE id IN ({','.join('?' * len(ids))})", (time.time(), *ids), True)
        mem.usati = list(getattr(mem, "usati", [])) + ids
    ambito = ", ".join(x for x in [f"canale {canale}" if canale else "", f"persona {persona}" if persona else "", f"parole «{' '.join(parole)}»" if parole else ""] if x) or "tutto"
    out = [f"Ho cercato ({ambito})."]
    if ricordi:
        out.append("RICORDI:\n" + "\n".join(f"[{r['id']}] ({r['tipo']}, di {r['chi'] or 'casa'}) {r['testo'][:240]}" for r in ricordi))
    if conv:
        out.append("CONVERSAZIONI (dalla più recente):\n" + "\n".join(conv))
    if not ricordi and not conv:
        tot = mem._q("SELECT canale, count(*) n FROM cronologia WHERE ruolo='utente' GROUP BY canale")
        out.append("Niente di corrispondente. Messaggi in memoria per canale: " + ", ".join(f"{r['canale'] or 'web'} {r['n']}" for r in tot) +
                   ". Riprova con meno parole o chiedi di una persona.")
    else:
        out.append("Se qualcosa è sbagliato o manca, l'utente può dirtelo: correggi con correggi_ricordo (id) oppure salva con ricorda.")
    return "\n\n".join(out)


@tool("Corregge il testo di un ricordo (id preso da cerca_ricordi). Usalo quando l'utente dice che un ricordo è sbagliato o incompleto.",
      id="Id del ricordo", testo="Il testo corretto, in terza persona", tipo="Nuovo tipo (profilo, persona, preferenza, regola, obiettivo, fatto) o vuoto")
def correggi_ricordo(id: int, testo: str, tipo: str = "") -> str:
    mem = _mem()
    chi, pro = _chi_richiede()
    r = mem._q("SELECT id, chi FROM fatti WHERE id=? AND attivo=1", (int(id),))
    if not r or (not pro and (r[0]["chi"] or "") not in ("", chi)):
        return "Non trovo un ricordo tuo con quell'id."
    mem.fatto_aggiorna(int(id), testo=testo, tipo=tipo.strip().lower() or None)
    return f"Ricordo {id} corretto."
