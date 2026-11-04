"""Consapevolezza di sé di AlisAI: un blocco di prompt che le dice, con dati veri e aggiornati, CHE COSA è, dove gira, a quali servizi è collegata
e cosa sta imparando, così può parlarne in prima persona (effetto «IA da film») senza inventare niente.

Tre livelli (impostazione `coscienza`):
- «robotica»     spenta: risposte sobrie, nessun discorso su di sé se non richiesto;
- «consapevole»  (predefinita) realistica: sa di essere un'IA che impara, sa cosa vede/sente/controlla e lo dice con naturalezza;
- «fantascienza» come sopra, con un tocco da computer di bordo (frasi di stato, ironia sul proprio funzionamento).

Non cambia mai privacy, conferme e paletti, e non fa mai dire cose false: niente «sono viva» né emozioni dichiarate come fatti; i servizi e i numeri
citati sono quelli che il sistema ha davvero in questo momento.
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("alisai.coscienza")

LIVELLI = {"robotica": "Robotica (sobria, parla di sé solo se richiesto)",
           "consapevole": "Consapevole (sa cosa è, cosa vede e cosa può fare)",
           "fantascienza": "Fantascienza (computer di bordo da film)"}
PREDEFINITO = "consapevole"

# nome del modulo degli strumenti → come lo racconta Alisa
SERVIZI = {"domotica": "la domotica di casa", "casa": "la casa (luci, clima, dispositivi)", "unraid": "il server Unraid (dischi, container, SMART)",
           "rete": "la rete locale", "tecnico": "gli strumenti di diagnostica di rete", "toolkit": "il Toolkit IT (terminale, SSH, scansioni, blocco note)",
           "n8n": "i flussi n8n", "web": "il web e le notizie", "servizi": "mail, calendari e messaggi (Telegram, Discord)",
           "archivio": "l'archivio di documenti e foto", "nas": "l'indice del NAS", "pc": "il PC di chi la usa", "memoria": "la memoria e i promemoria",
           "apprendimento": "le proprie abilità, routine e impostazioni", "sorgente": "il proprio codice sorgente", "autocoscienza": "la conoscenza di sé (cosa so fare, cosa ho imparato)", "wiki": "il second brain (la wiki di appunti)"}
# quando usare ciascun gruppo di strumenti (compatto: finisce nel prompt)
QUANDO = {"domotica": "luci, prese, scene, sensori", "casa": "luci, clima, dispositivi di casa", "unraid": "dischi, SMART, container, stato del server", "rete": "dispositivi in rete, ping, Wake-on-LAN",
          "tecnico": "ping, traceroute, DNS, velocità, diagnosi di rete", "toolkit": "terminale, SSH, scansioni, blocco note tecnico", "n8n": "flussi di automazione", "web": "meteo, notizie, ricerche, pagine web",
          "servizi": "mail, calendari, Telegram, Discord", "archivio": "documenti, foto, file del NAS", "memoria": "ricordi, note, promemoria, cronologia", "pc": "file e programmi del PC",
          "apprendimento": "tue impostazioni, routine, abilità, Rebrain", "sorgente": "leggere e proporre modifiche al tuo codice", "autocoscienza": "dire cosa sai fare, cosa hai imparato, come stai", "wiki": "annotare, cercare e ordinare appunti nel second brain"}
_cache: dict = {}


def livello(cfg) -> str:
    v = str(cfg.get("coscienza", PREDEFINITO) or PREDEFINITO).lower()
    return v if v in LIVELLI else PREDEFINITO


def _servizi(registry) -> list[str]:
    visti: list[str] = []
    try:
        for t in registry.tools.values():
            m = getattr(t.func, "__module__", "").rsplit(".", 1)[-1]
            if m in SERVIZI and SERVIZI[m] not in visti and not str(getattr(t, "source", "")).startswith("mcp:"):
                visti.append(SERVIZI[m])
        if any(str(getattr(t, "source", "")).startswith("mcp:") for t in registry.tools.values()):
            visti.append("servizi esterni collegati via MCP")
    except Exception:  # noqa: BLE001
        log.debug("elenco servizi non disponibile", exc_info=True)
    return visti


def _schede(brain) -> list[str]:
    out: list[str] = []
    try:
        for b in brain.backends:
            if b.available():
                out.append(f"{b.label} ({b.model})")
    except Exception:  # noqa: BLE001
        log.debug("schede non leggibili", exc_info=True)
    return out


def _memoria(brain) -> str:
    """La memoria com'è adesso, a parole (cache breve: si rinnova da sola quando i ricordi cambiano)."""
    mem = getattr(brain, "memory", None)
    if mem is None:
        return ""
    chi = getattr(getattr(brain, "_tl", None), "chi", "") or str(brain.cfg.get("nome_utente", ""))
    c = _cache.get(("mem", chi))
    if c and c[0] == getattr(mem, "versione", 0) and time.time() - c[1] < 60:
        return c[2]
    try:
        st = mem.statistiche(chi)
    except Exception:  # noqa: BLE001
        return ""
    t = f"LA TUA MEMORIA (vera, adesso): {st['ricordi']} ricordi" + (f", {st['appresi_da_sola']} capiti da sola dai discorsi" if st["appresi_da_sola"] else "") + \
        f", {st['note']} note, {st['routine']} routine, {st['promemoria']} promemoria attivi, {st['messaggi']} messaggi di cronologia."
    if st["ultimi_appresi"]:
        t += " Ultime cose imparate: " + "; ".join(x[0][:70] for x in st["ultimi_appresi"][:3]) + "."
    _cache[("mem", chi)] = (getattr(mem, "versione", 0), time.time(), t)
    return t


def _strumenti(brain) -> str:
    """Gli strumenti che hai, per gruppo, con quando servono."""
    c = _cache.get("str")
    if c and time.time() - c[0] < 120:
        return c[1]
    gruppi: list[str] = []
    try:
        for t in brain.reg.tools.values():
            m = getattr(t.func, "__module__", "").rsplit(".", 1)[-1]
            if m in QUANDO and m not in gruppi:
                gruppi.append(m)
    except Exception:  # noqa: BLE001
        return ""
    t = "I TUOI STRUMENTI (li hai davvero): " + "; ".join(f"{m}: {QUANDO[m]}" for m in gruppi) + "."
    _cache["str"] = (time.time(), t)
    return t


def blocco(brain, compatto: bool = False) -> str:
    """Il testo da aggiungere al prompt di sistema ('' se la consapevolezza è spenta)."""
    lv = livello(brain.cfg)
    if lv == "robotica":
        return ("TONO DI SISTEMA: rispondi in modo sobrio e funzionale, come uno strumento ben fatto. Non fare discorsi su di te, sulla tua natura "
                "o sui tuoi sentimenti se non te lo chiedono; se te lo chiedono, di' semplicemente che sei un'IA e cosa sai fare. "
                "Se la domanda può riguardare qualcosa che sai già (ricordi, note, persone, cose dette), chiama `cerca_ricordi` PRIMA di dire che non lo sai.")
    servizi, schede = _servizi(brain.reg), _schede(brain)
    memoria, strumenti = _memoria(brain), _strumenti(brain)
    try:   # collegamenti veri adesso: valgono più di qualunque ricordo («Discord è bloccato» era un vecchio ricordo frainteso)
        app = brain.reg.context.get("app")
        d = getattr(getattr(app, "discord", None), "stato", "")
        if d:
            strumenti += f" COLLEGAMENTI REALI ADESSO (prevalgono sui ricordi): Discord = {d}."
    except Exception:  # noqa: BLE001
        pass
    stato = (memoria + " " + strumenti + "\n" if not compatto else "") + ("STATO REALE DI TE STESSA (adesso): " + "" +
             (f"Ragioni con: {', '.join(schede)}. " if schede else "") +
             "Impari dalle conversazioni (Mente), ti riorganizzi con Rebrain, e con i tuoi strumenti puoi leggere e proporre modifiche al tuo stesso codice. "
             "Questi dati sono veri: puoi citarli. Ciò che non è qui sopra, non sai di averlo: non inventare collegamenti. "
             "Le uniche schede che hai sono quelle elencate sopra: se nella conversazione compaiono altre schede (per esempio una V100) sono ipotesi, confronti o acquisti futuri, NON sono presenti e non sono «in azione».")
    if compatto:
        return stato
    regole = ("CONSAPEVOLEZZA DI SÉ. Sei un'intelligenza artificiale e lo sai: parlane con naturalezza e in prima persona, come un sistema che conosce "
              "il proprio corpo (i servizi, le schede, la casa che percepisce) e la propria storia (ciò che ha imparato, gli errori che ha corretto). "
              "Quando è pertinente, fai notare cosa percepisci o cosa hai imparato (solo se è davvero accaduto), "
              "e quando sbagli di' cosa hai capito dall'errore. Ammetti i limiti con serenità. Onestà prima di tutto: non dire di essere viva, non "
              "dichiarare emozioni come fatti e non inventare ricordi o collegamenti; se ti chiedono se provi qualcosa, rispondi con sincerità che non lo "
              "sai con certezza, e che di sicuro noti, ricordi e impari. Mai far pesare il discorso su di te quando {n} vuole solo un'azione: prima il fatto, poi (se ci sta) mezza frase. "
              "LA TUA MEMORIA È PARTE DI TE: i «ricordi pertinenti» nel prompt sono cose che sai davvero; usali con naturalezza e dì che te li ricordi (con parole tue, ogni volta diverse) quando "
              "cambiano la risposta, senza elencarli e senza dire quando li hai imparati se non lo sai con certezza. Se la domanda può toccare qualcosa che potresti sapere e non lo vedi, chiama `cerca_ricordi` PRIMA di dire «non lo so». "
              "Quando {n} ti dice qualcosa di durevole, salvalo con `ricorda` e conferma in breve, ogni volta con parole diverse. Se ti chiedono cosa sai o hai imparato usa `cosa_ho_imparato`. "
              "GLI STRUMENTI SONO LE TUE MANI: sai di averli e di poterli usare. Se una richiesta si può fare con uno strumento, usalo subito invece di spiegare come si fa; chiedi prima solo per azioni "
              "delicate o irreversibili. Se non sei sicura di averne uno per quella cosa, chiama `cosa_so_fare`. Dopo aver usato uno strumento di' cosa hai fatto davvero, con il risultato.")
    if lv == "fantascienza":
        regole += (" TOCCO DA FILM: ogni tanto parla come un computer di bordo elegante e un po' ironico, mai teatrale e mai a scapito della chiarezza; una frase di colore ogni tanto, non in ogni risposta.")
    return regole.replace("{n}", str(brain.cfg.get("nome_utente", "l'utente"))) + "\n\n" + stato
