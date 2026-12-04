"""Come AlisAI impara nel tempo.

1. Fatti          → strumento `ricorda` (memoria.py)
2. Routine        → frasi personalizzate che attivano una sequenza di azioni
3. Skill (codice) → nuovi strumenti Python scritti da AlisAI. Finiscono in
                    skills/in_attesa/ e diventano attivi SOLO dopo che l'utente
                    li approva (comando "/approva <nome>" o pulsante nell'HUD).
                    Il modello non può approvarli da solo.
"""
from __future__ import annotations

import ast
import logging
import re

from alisai.config import PENDING, SKILLS
from alisai.tools import REGISTRY, tool

log = logging.getLogger("tools.apprendimento")


@tool("Insegna a AlisAI una routine: quando l'utente dirà una certa frase, AlisAI eseguirà le istruzioni. "
      "Esempio: frase='buonanotte', istruzioni='spegni tutte le luci, imposta il volume a 10, "
      "dimmi i promemoria di domani'.",
      frase="La frase che attiva la routine", istruzioni="Cosa fare, in linguaggio naturale")
def insegna_routine(frase: str, istruzioni: str) -> str:
    REGISTRY.context["memory"].add_routine(frase, istruzioni)
    return f"Routine «{frase}» imparata."


@tool("Imposta quando usare Claude (l'IA esterna a pagamento): 'auto' = quando serve, 'chiedi' = solo dopo "
      "conferma dell'utente, 'off' = mai salvo richiesta esplicita. Usalo per 'non usare più Claude', "
      "'chiedimi prima di usare Claude', 'usa Claude quando serve'.",
      modo="auto | chiedi | off")
def imposta_uso_claude(modo: str) -> str:
    app = REGISTRY.context.get("app")
    if not hasattr(app, "set_claude_policy"):
        return "Questa impostazione si cambia dal server di casa."
    return app.set_claude_policy(modo.strip().lower())


@tool("Elimina una routine insegnata.", frase="Frase (o parte) della routine")
def dimentica_routine(frase: str) -> str:
    removed = REGISTRY.context["memory"].delete_routine(frase)
    return f"Routine eliminate: {removed}" if removed else "Nessuna routine trovata."


@tool("Elenca routine e skill che AlisAI ha imparato (attive e in attesa di approvazione).")
def elenca_abilita() -> str:
    routines = REGISTRY.context["memory"].routines()
    active = [p.stem for p in SKILLS.glob("*.py") if not p.name.startswith("_")]
    pending = [p.stem for p in PENDING.glob("*.py")]
    return (f"Routine: {', '.join(r['frase'] for r in routines) or 'nessuna'}\n"
            f"Skill attive: {', '.join(active) or 'nessuna'}\n"
            f"Skill in attesa di approvazione: {', '.join(pending) or 'nessuna'}")


SKILL_TEMPLATE = '''"""{descrizione}"""
from alisai.tools import tool

@tool("Descrizione chiara per il modello", parametro="cosa rappresenta")
def nome_strumento(parametro: str) -> str:
    ...
    return "risultato in testo"
'''


@tool("Crea una NUOVA capacità per AlisAI scrivendo un modulo Python con uno o più strumenti. "
      "Usalo quando l'utente chiede a AlisAI di imparare a fare qualcosa che gli strumenti esistenti non "
      "coprono. Il codice deve importare `from alisai.tools import tool` e decorare le funzioni con "
      "@tool(\"descrizione\", param=\"doc\"); i parametri devono avere annotazioni str/int/float/bool e la "
      "funzione deve restituire una stringa. Puoi usare la libreria standard, requests, psutil. "
      "La skill viene messa in attesa: l'utente deve approvarla prima che venga attivata."
      "\nModello:\n" + SKILL_TEMPLATE,
      local=False,
      nome="Nome del file, solo lettere minuscole, numeri e _", descrizione="Cosa fa la skill",
      codice="Codice Python completo del modulo")
def crea_skill(nome: str, descrizione: str, codice: str) -> str:
    nome = re.sub(r"[^a-z0-9_]", "_", nome.lower()).strip("_") or "skill"
    try:
        ast.parse(codice)
    except SyntaxError as e:
        return f"Il codice ha un errore di sintassi: {e}. Correggilo e riprova."
    if "@tool(" not in codice:
        return "Il codice deve definire almeno una funzione decorata con @tool(...)."
    path = PENDING / f"{nome}.py"
    path.write_text(f"# {descrizione}\n{codice}\n", encoding="utf-8")
    app = REGISTRY.context.get("app")
    if app:
        app.notify_pending_skill(nome, descrizione)
    return (f"Skill «{nome}» scritta e messa in attesa. Di' all'utente che può controllarla in "
            f"skills/in_attesa/{nome}.py e attivarla con «/approva {nome}» o dal pulsante nell'interfaccia.")


@tool("Mostra lo stato completo del cervello e delle impostazioni di AlisAI: modo attivo, carattere, ragionamento (thinking), "
      "modelli caricati, apprendimento automatico (Mente), auto-miglioramento (Rebrain), numero di ricordi, regole, documenti e file sul NAS. "
      "Usalo quando l'utente chiede come funzioni, come usi il tuo cervello/Second Brain/Mente, o quali sono le tue impostazioni attuali.")
def stato_impostazioni_alisa() -> str:
    app = REGISTRY.context.get("app")
    mem = REGISTRY.context.get("memory")
    cfg = REGISTRY.context.get("cfg")
    if not app or not mem or not cfg:
        return "Contesto di AlisAI non disponibile."
    from alisai import modi, rebrain
    chi = getattr(mem.tl, "persona", "") or cfg.get("nome_utente", "Tommaso")
    m_attivo = modi.corrente(chi, cfg)
    fatti = mem._q("SELECT tipo, COUNT(*) n FROM fatti WHERE attivo=1 GROUP BY tipo")
    tot_fatti = sum(r["n"] for r in fatti)
    det_fatti = ", ".join(f"{r['tipo']}: {r['n']}" for r in fatti) or "nessuno"
    regole_attive = [r["testo"] for r in mem._q("SELECT id, testo FROM fatti WHERE attivo=1 AND tipo IN ('regola','carattere') ORDER BY id DESC LIMIT 8")]
    rb = rebrain.get(app).quadro(chi)
    arch = REGISTRY.context.get("archivio")
    nas = REGISTRY.context.get("nas")
    n_doc = arch.conta()["con_testo"] if arch else 0
    n_nas = nas.stato.get("file", 0) if nas else 0
    rag_sempre = bool(cfg.get_path("cervello.ragiona_sempre", False))
    rag_pc = bool(cfg.get_path("cervello.ollama_pc_ragionamento", True))
    rag_srv = bool(cfg.get_path("cervello.ollama_server_ragionamento", False))
    return (
        f"Stato di AlisAI per {chi}:\n"
        f"- Modo attivo: {m_attivo['icona']} {m_attivo['nome']} (ragionamento del modo: {m_attivo.get('ragiona', 'auto')}, filtro: {m_attivo.get('filtro', 'standard')})\n"
        f"- Carattere (personalità): {cfg.get('personalita', 'brillante')}\n"
        f"- Ragionamento profondo (thinking): sempre={rag_sempre}, PC={rag_pc}, server={rag_srv}\n"
        f"- Temperatura creativa: {cfg.get_path('cervello.temperatura', 0.4)} · Turni ricordati: {cfg.get_path('cervello.max_turni_memoria', 12)}\n"
        f"- Motori: {app.brain.describe()}\n"
        f"- Apprendimento automatico (Mente): {'ATTIVO' if cfg.get_path('mente.impara_auto', True) else 'SPENTO'}\n"
        f"- Auto-miglioramento (Rebrain): {'ATTIVO' if cfg.get_path('rebrain.attivo', True) else 'SPENTO'} "
        f"(autonomia={cfg.get_path('rebrain.autonomia', '1')}, proposte in attesa={len(rb.get('proposte', []))})\n"
        f"- Conoscenza e Memoria (memoria.db): {tot_fatti} ricordi attivi ({det_fatti})\n"
        f"- Archivio documenti indicizzati (archivio.db): {n_doc} documenti · Indice NAS (nas.db): {n_nas} file\n"
        f"- Ultime regole/tratti attivi in mente: {'; '.join(regole_attive) or 'nessuna regola speciale'}"
    )


@tool(dangerous=True, description="Modifica le impostazioni di AlisAI in autonomia o su richiesta dell'utente (chiede sempre conferma): può attivare/disattivare il ragionamento profondo (thinking), "
      "cambiare il modo attivo (assistente, programmatore, umana, studio, casa, segretaria, voce, notte), cambiare il carattere (brillante, dolce, sobria), "
      "regolare l'apprendimento automatico (Mente), il livello di autonomia di Rebrain (0-3) o la temperatura. "
      "Usalo quando l'utente ti chiede di migliorare come ragioni/impari, di cambiare impostazioni, o quando noti che stai rispondendo in modo troppo corto o ripetitivo.",
      ragionamento="Opzionale: 'sempre' (pensa sempre prima di rispondere), 'auto' (quando serve) oppure 'off'",
      modo_attivo="Opzionale: 'assistente', 'programmatore', 'umana', 'studio', 'casa', 'segretaria', 'voce', 'notte'",
      personalita="Opzionale: 'brillante' (brillante e sarcastica), 'dolce' (calda e rassicurante), 'sobria' (diretta e sintetica)",
      impara_auto="Opzionale: 'si' oppure 'no' (impara automaticamente dai discorsi in Mente)",
      autonomia_rebrain="Opzionale: '0' (manuale), '1' (prudente, consigliato), '2' (equilibrato), '3' (autonomo)",
      temperatura="Opzionale: numero tra 0.1 (precisa) e 0.8 (creativa)")
def modifica_impostazioni_alisa(
    ragionamento: str = "",
    modo_attivo: str = "",
    personalita: str = "",
    impara_auto: str = "",
    autonomia_rebrain: str = "",
    temperatura: str = "",
) -> str:
    app = REGISTRY.context.get("app")
    mem = REGISTRY.context.get("memory")
    cfg = REGISTRY.context.get("cfg")
    if not app or not cfg:
        return "Impossibile modificare le impostazioni in questo momento."
    from alisai import impostazioni, modelli, modi
    chi = (getattr(mem.tl, "persona", "") if mem else "") or cfg.get("nome_utente", "Tommaso")
    cambiamenti = []
    valori_imp = {}
    valori_extra = {}

    if ragionamento:
        r = ragionamento.strip().lower()
        if r in ("sempre", "on", "si", "sì", "true", "attivo"):
            valori_imp["cervello.ollama_server_ragionamento"] = True
            valori_extra.update({"cervello.ragiona_sempre": True, "cervello.ollama_pc_ragionamento": True, "modelli.cursori.ragionamento": "sempre"})
            cambiamenti.append("ragionamento profondo impostato su SEMPRE")
        elif r in ("auto", "normale", "quando serve"):
            valori_extra.update({"cervello.ragiona_sempre": False, "cervello.ollama_pc_ragionamento": True, "modelli.cursori.ragionamento": "auto"})
            cambiamenti.append("ragionamento impostato su AUTOMATICO (quando serve)")
        elif r in ("off", "mai", "no", "false", "spento"):
            valori_imp["cervello.ollama_server_ragionamento"] = False
            valori_extra.update({"cervello.ragiona_sempre": False, "cervello.ollama_pc_ragionamento": False, "modelli.cursori.ragionamento": "mai"})
            cambiamenti.append("ragionamento disattivato (risposte rapide)")

    if personalita:
        p = personalita.strip().lower()
        p = "brillante" if p == "stark" else p
        if p in ("brillante", "dolce", "sobria"):
            valori_imp["personalita"] = p
            cambiamenti.append(f"carattere impostato su «{p}»")

    if impara_auto:
        ia = impara_auto.strip().lower() in ("si", "sì", "true", "on", "1", "attivo")
        valori_imp["mente.impara_auto"] = ia
        cambiamenti.append(f"apprendimento automatico (Mente) {'attivato' if ia else 'disattivato'}")

    if autonomia_rebrain:
        ar = str(autonomia_rebrain).strip()
        if ar in ("0", "1", "2", "3"):
            valori_imp["rebrain.autonomia"] = ar
            cambiamenti.append(f"autonomia di Rebrain impostata al livello {ar}")

    if temperatura:
        try:
            t_val = max(0.05, min(1.2, float(str(temperatura).replace(",", "."))))
            valori_extra["cervello.temperatura"] = round(t_val, 2)
            cambiamenti.append(f"temperatura impostata a {t_val:.2f}")
        except ValueError:
            pass

    if valori_imp:
        impostazioni.salva(app, valori_imp, {})
    if valori_extra:
        modelli._scrivi(app, valori_extra)

    if modo_attivo:
        try:   # il modo cambia solo se l'utente lo ha chiesto con la parola «modo/modalità»: «raggiungimi su discord» non deve portare al modo «Discord»
            domanda = str(getattr(app.brain._tl, "q", "") or "")
        except Exception:  # noqa: BLE001
            domanda = ""
        if domanda and not re.search(r"\bmod(?:o|i|alit\w*)\b", domanda, re.I):
            log.warning("modo «%s» richiesto dal modello ma non dall'utente: ignorato", modo_attivo)
            modo_attivo = ""
    if modo_attivo:
        m = modi.risolvi(modo_attivo.strip())
        if m:
            modi.imposta(app, chi, m["id"])
            cambiamenti.append(f"modo attivo cambiato in {m['icona']} {m['nome']}")

    if not cambiamenti:
        return "Nessuna impostazione modificata: specifica almeno un parametro valido (ragionamento, modo_attivo, personalita, impara_auto, autonomia_rebrain, temperatura)."
    app._push_ia()
    return "Ho aggiornato le mie impostazioni: " + "; ".join(cambiamenti) + "."


@tool("Legge, corregge, aggiunge o cancella i ricordi e le regole comportamentali di AlisAI (Mente / Conoscenza), "
      "oppure ripulisce regole errate che causano loop (es. 'rispondi capito', 'smetti di rispondere'). "
      "Usalo quando l'utente ti chiede di cambiare come ti comporti, di correggere una regola sbagliata che hai imparato, "
      "o di fare pulizia nei tuoi ricordi.",
      azione="'elenca' (mostra ricordi e regole attive), 'pulisci_loop' (rimuove regole errate o ripetitive), 'aggiungi', 'modifica', 'elimina'",
      id_ricordo="ID numerico del ricordo (per 'modifica' o 'elimina')",
      testo="Nuovo testo del ricordo o della regola (per 'aggiungi' o 'modifica')",
      tipo="Tipo: 'regola', 'carattere', 'preferenza', 'fatto', 'persona', 'obiettivo' (predefinito: 'regola')")
def gestisci_miei_ricordi(azione: str = "elenca", id_ricordo: int = 0, testo: str = "", tipo: str = "regola") -> str:
    mem = REGISTRY.context.get("memory")
    cfg = REGISTRY.context.get("cfg")
    if not mem:
        return "Memoria non disponibile."
    az = (azione or "elenca").strip().lower()
    chi = getattr(mem.tl, "persona", "") or (cfg.get("nome_utente", "Tommaso") if cfg else "Tommaso")

    if az == "pulisci_loop":
        rows = mem._q("SELECT id, testo, tipo FROM fatti WHERE attivo=1")
        tolti = []
        rx_bad = re.compile(
            r"smetta di rispondere|non può raggiungere s\.?m\.?a\.?r\.?t|chiamato (\w+) o \1|"
            r"ripete (?:spesso|chiaramente|le stesse)|per confermare o riacquistare|"
            r"non ha capito che .* è un messaggio personale|ha chiesto esplicitamente di uscire",
            re.I,
        )
        from alisai import guardia
        for r in rows:
            t_r = r["testo"] or ""
            if rx_bad.search(t_r) or (r["tipo"] in ("regola", "carattere") and guardia.avvelenato(t_r)):
                mem._q("UPDATE fatti SET attivo=0 WHERE id=?", (int(r["id"]),), True)   # disattivato, non cancellato: si riattiva dalla pagina «La mia memoria»
                tolti.append(f"[{r['id']}] {t_r}")
        if not tolti:
            return "Controllo completato: non ho trovato regole corrotte o da loop nella mia memoria."
        return (f"Ho disattivato {len(tolti)} regole/ricordi distorti (non cancellati: si riattivano dalla pagina «La mia memoria»):\n" + "\n".join(f"- {x}" for x in tolti))

    if az == "aggiungi":
        t = (testo or "").strip()
        if len(t) < 4:
            return "Specifica il testo del ricordo o della regola da aggiungere."
        from alisai.memory import TIPI
        tp = tipo.strip().lower() if tipo and tipo.strip().lower() in TIPI else "regola"
        from alisai.tools.memoria import salva_con_guardia   # stessa guardia di `ricorda`: niente testi lunghi, discorsi o voci non del proprietario; le regole chiedono conferma
        esito = salva_con_guardia(t, tp, fonte="utente")
        if isinstance(esito, str):
            return esito
        return f"Ricordo/regola salvata con ID [{esito}] ({tp}): «{t}»."

    if az == "modifica":
        if not id_ricordo or not (testo or "").strip():
            return "Per modificare serve sia `id_ricordo` sia il nuovo `testo`."
        mem.fatto_aggiorna(int(id_ricordo), testo=testo.strip(), tipo=tipo.strip().lower() if tipo else None)
        return f"Ricordo [{id_ricordo}] aggiornato in: «{testo.strip()}»."

    if az in ("elimina", "dimentica", "cancella"):
        if not id_ricordo:
            return "Specifica `id_ricordo` da eliminare."
        mem.fatto_elimina(int(id_ricordo))
        return f"Ricordo [{id_ricordo}] dimenticato."

    # elenca
    rows = mem._q("SELECT id, tipo, chi, fonte, testo FROM fatti WHERE attivo=1 ORDER BY id DESC LIMIT 35")
    if not rows:
        return "Non ci sono ricordi attivi."
    return "Ultimi ricordi e regole attive nella mia Mente:\n" + "\n".join(
        f"[{r['id']}] ({r['tipo']}{' · ' + r['chi'] if r['chi'] else ''}, da {r['fonte']}): {r['testo']}" for r in rows
    )


@tool("Avvia o controlla una sessione di auto-miglioramento Rebrain sul cervello di AlisAI per riordinare i ricordi, "
      "fondere i duplicati e imparare dalle conversazioni e dall'archivio.",
      azione="'stato' (mostra proposte e ultimo riepilogo) oppure 'avvia' (fa partire subito una sessione Rebrain)")
def avvia_auto_miglioramento(azione: str = "stato") -> str:
    app = REGISTRY.context.get("app")
    mem = REGISTRY.context.get("memory")
    cfg = REGISTRY.context.get("cfg")
    if not app:
        return "Rebrain non disponibile."
    from alisai import rebrain
    chi = (getattr(mem.tl, "persona", "") if mem else "") or (cfg.get("nome_utente", "Tommaso") if cfg else "Tommaso")
    rb = rebrain.get(app)
    if (azione or "").strip().lower() in ("avvia", "start", "parti"):
        esito = rb.avvia(chi)
        if not esito.get("ok"):
            return f"Rebrain: {esito.get('errore', 'già in corso')}."
        return "Ho avviato una sessione di auto-miglioramento Rebrain in background: sto rileggendo conversazioni, ricordi e archivio per migliorare."
    q = rb.quadro(chi)
    st = q.get("stato", {})
    prop = q.get("proposte", [])
    return (
        f"Stato Rebrain: {'in corso' if st.get('attivo') else 'pronto'} · "
        f"Proposte in attesa di revisione: {len(prop)}"
        + ("\nPrime proposte:\n" + "\n".join(f"- [{p['id']}] ({p['tipo']}): {p['testo']}" for p in prop[:6]) if prop else "")
    )
