"""La «mente» di AlisAI: impara da sola cosa vale la pena ricordare di te e come ti piace essere trattata.

Tutto avviene in locale: un piccolo modello sul server (mai servizi esterni) legge lo scambio appena avvenuto ed estrae SOLO cose
durevoli (chi sei, persone, preferenze, obiettivi, regole di comportamento). Ogni cosa imparata si vede nel pannello «Mente»
(dove si corregge o si cancella) e compare un avviso in chat. Si può spegnere con un interruttore. Dati sensibili (password,
carte, codici, chiavi) non si salvano mai.
"""
from __future__ import annotations

import json
import time
import logging
import re

log = logging.getLogger("mente")

# segnali che in una frase c'è qualcosa di durevole: così il modello si interroga solo quando serve (e la CPU resta libera)
SEGNALI = re.compile(
    r"\b(mi chiamo|sono (?:nato|nata|un|una|il|la)\b|ho \d+ anni|abito|vivo a|lavoro (?:come|a|per|in)|faccio (?:il|la|l')|studio|"
    r"mia (?:moglie|compagna|figlia|madre|mamma|sorella)|mio (?:marito|compagno|figlio|padre|papà|fratello)|ho (?:un|una|due|tre|quattro) "
    r"(?:gatt|can|figli|bambin)|preferisco|mi piace|non mi piace|adoro|odio|amo\b|"
    r"non (?:farlo|fare|dire|chiamarmi|ripetere|usare|mi interrompere)|smetti di|d'ora in poi|da ora in poi|in futuro|ogni volta|"
    r"(?:rispondi|parlami|scrivimi) (?:più|in modo|sempre)|chiamami|preferisco che|mi serve che|il mio (?:obiettivo|sogno|progetto)|"
    r"sto (?:imparando|costruendo|cercando|lavorando)|voglio (?:imparare|diventare|costruire|arrivare)|"
    # richieste esplicite di ricordare, gusti e fastidi, abitudini, persone e cose proprie (misura 8/12: passavano 41 frasi su 1600)
    r"ricorda(?:ti)? che|tieni (?:a mente|presente|conto)|sappi che|segnati che|non dimenticar\w+ che|"
    r"non voglio (?:che|più)|voglio che|vorrei che tu|mi d[àa] fastidio|non sopporto|detesto|la prossima volta|evita di|basta con|"
    r"di solito|in genere|tutti i giorni|tutte le (?:mattine|sere|settimane)|ogni (?:giorno|mattina|sera|settimana|mese)|"
    r"sono (?:allergic|intollerant|vegetarian|vegan|celiac)\w+|il mio compleanno|compio gli anni|tifo (?:per|la|il|l')|"
    r"mia (?:nonna|zia|cugina|amica|ragazza|fidanzata|nipote|suocera|collega)|mio (?:nonno|zio|cugino|amico|ragazzo|fidanzato|nipote|suocero|collega|capo)|"
    r"il mio (?:lavoro|cane|gatto|hobby|gioco preferito|piatto preferito)|la mia (?:macchina|auto|moto|passione|squadra))", re.I)
SENSIBILE = re.compile(r"password|passw|\bpin\b|iban|carta di credito|cvv|codice fiscale|token|api[ _-]?key|chiave|\b\d{9,}\b|@[\w.-]+\.\w+", re.I)
TIPI_OK = {"profilo", "persona", "preferenza", "regola", "obiettivo"}
PROMPT = """Leggi lo scambio tra un utente e il suo assistente personale. Estrai SOLO informazioni DUREVOLI che l'utente ha detto di sé \
o su come vuole essere trattato: chi è, il lavoro, le persone importanti, le sue preferenze, i suoi obiettivi, le regole di \
comportamento che chiede all'assistente. Ignora domande, comandi, chiacchiere, dati del momento, informazioni su cose esterne \
e rimproveri momentanei per un errore o una ripetizione appena avvenuta. \
NON scrivere MAI una regola che dica «smetta di rispondere» o «non risponda»: se l'utente dice «smetti di rispondermi capito», \
la regola corretta è «{nome} non vuole risposte di una sola parola come 'Capito'». \
NON estrarre mai password, codici, numeri di carta, chiavi o dati bancari.
Rispondi SOLO con JSON: {{"voci":[{{"tipo":"profilo|persona|preferenza|regola|obiettivo","testo":"frase breve in TERZA persona"}}]}}
L'utente si chiama {nome}: scrivi sempre "{nome} ..." (mai "io", "mio", "mia"). Tipi: profilo = chi è, lavoro, dove vive; persona = chi \
sono le persone che conosce; preferenza = cosa gli piace o no; obiettivo = cosa vuole ottenere; regola = COME DEVE COMPORTARSI \
l'assistente con lui (tono, lunghezza delle risposte, cose da non fare).
Se non c'è niente da ricordare: {{"voci":[]}}. Massimo 3 voci. Esempio completo di risposta valida:
{{"voci":[{{"tipo":"regola","testo":"{nome} vuole risposte brevi"}},{{"tipo":"persona","testo":"La compagna di {nome} si chiama Giada"}}]}}"""

PROMPT_ANALISI = """AlisAI ha appena analizzato un elemento del suo Cervello o del NAS ({tipo_nodo}: «{titolo}») per {nome}. \
Leggi l'analisi fatta da AlisAI ed estrai al massimo 2 informazioni DUREVOLI e utili da ricordare per il futuro \
(es. argomento e dati chiave di un documento, un progetto, una scadenza importante, il soggetto di una foto importante o un interesse di {nome}). \
NON estrarre mai password, codici, numeri di carta, chiavi o dati bancari. \
Rispondi SOLO con JSON: {{"voci":[{{"tipo":"fatto|preferenza|obiettivo|persona","testo":"frase chiara e sintetica"}}]}} \
Se non c'è nulla di durevole da imparare per il futuro: {{"voci":[]}}."""

RX_TOSSICA = re.compile(
    r"smetta di rispondere|non risponder[ea] quando|chiamato (\w+) o \1|ripete (?:spesso|chiaramente|le stesse)|"
    r"non può raggiungere s\.?m\.?a\.?r\.?t",
    re.I,
)


def candidato(testo: str) -> bool:
    t = (testo or "").strip()
    if re.search(r"\b(stai continuando a|smetti di risponder\w* capito|quindi la smetti)\b", t, re.I):
        return False
    from alisai import guardia   # una predica o un discorso lungo (anche di un'altra IA) non è qualcosa che lei ha detto di sé
    return 12 <= len(t) <= 300 and not t.startswith("/") and bool(SEGNALI.search(t)) and not guardia.discorso_a_lei(t)


def _backend(core, ruolo: str = "mente"):
    """Il motore più libero: la CPU del server, se c'è, per non toccare le schede video.
    Impostazioni → Modelli può scegliere l'unità (cpu / server) per questo ruolo."""
    scelta = str(core.cfg.get_path(f"modelli.ruoli.{ruolo}.unita", "") or "")
    # di serie la V100 (stesso modello delle risposte, già caricato): la CPU del server solo se scelta a mano, perché un modello sulla CPU
    # satura i 16 GB di RAM e blocca il server (e il DNS di casa)
    prima = {"cpu": (core.cpu_ollama, core.server_ollama)}.get(scelta, (core.server_ollama,))
    for b in prima:
        try:
            if b.available():
                return b
        except Exception:  # noqa: BLE001
            continue
    return None


def estrai(core, testo: str, risposta: str, nome: str = "l'utente") -> list[dict]:
    return _chiedi(core, PROMPT.format(nome=nome), f"UTENTE: {testo[:500]}\nASSISTENTE: {(risposta or '')[:300]}")


def _grezzo(core, sistema: str, contenuto: str) -> str:
    """La risposta JSON del modello locale così com'è ('' se il modello non c'è)."""
    b = _backend(core)
    if b is None:
        return ""
    r = b.chat({"model": str(core.cfg.get_path("modelli.ruoli.mente.modello", "") or "") or b.model, "stream": False, "think": False, "format": "json", "options": {"temperature": 0.1, "num_ctx": 2048},
                "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": contenuto}]})
    return r.get("message", {}).get("content", "{}") or "{}"


def _chiedi(core, sistema: str, contenuto: str) -> list[dict]:
    """Interroga il modello locale e restituisce solo le voci valide (tipo ammesso, lunghezza giusta, niente dati sensibili)."""
    grezzo = _grezzo(core, sistema, contenuto)
    if not grezzo:
        return []
    try:
        voci = json.loads(grezzo).get("voci", [])
    except (ValueError, AttributeError):
        voci = []
    if not voci:   # i modelli piccoli a volte sbagliano la struttura: si recuperano le coppie tipo/testo comunque
        voci = [{"tipo": a, "testo": b} for a, b in re.findall(r'"tipo"\s*:\s*"(\w+)"\s*,\s*"testo"\s*:\s*"([^"]+)"', grezzo)]
    out = []
    for v in voci[:3]:
        t, tipo = str(v.get("testo", "")).strip().rstrip("."), str(v.get("tipo", "")).strip().lower()
        if tipo in TIPI_OK and 8 <= len(t) <= 220 and not SENSIBILE.search(t) and not RX_TOSSICA.search(t):
            out.append({"tipo": tipo, "testo": t})
    return out


def in_coda(core, testo: str, risposta: str, chi: str, canale: str) -> None:
    """Di giorno su Discord non si studia (la V100 serve alle risposte): la frase va nella coda e la studia il sonno notturno."""
    try:
        from alisai import privacy
        from alisai.config import DATA
        t = (testo or "").strip()
        if len(t) < 8 or [r for r in privacy.rischio(t) if r != "nome e cognome"] or SENSIBILE.search(t):   # nomi di persone, giochi e luoghi si imparano; il resto (telefono, IBAN, chiavi…) no
            return
        with open(DATA / "coda_studio.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "chi": chi, "canale": canale, "testo": t[:500], "risposta": (risposta or "")[:300]}, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        log.debug("coda di studio", exc_info=True)


def studia_coda(core, massimo: int = 80, scadenza: float = 0) -> dict:
    """Il sonno: rilegge le frasi messe da parte di giorno (Discord) e salva le cose durevoli, come farebbe `impara` sul momento.
    Ogni frase si studia una volta sola; quelle non studiate (tempo finito) tornano in coda per la notte dopo."""
    from alisai import guardia
    from alisai.config import DATA
    f = DATA / "coda_studio.jsonl"
    lav = DATA / "coda_studio.lavoro.jsonl"
    esito = {"studiate": 0, "imparate": [], "scartate": 0, "rimaste": 0}
    if lav.exists():   # notte precedente interrotta: si riparte da lì
        vecchie = lav.read_text(encoding="utf-8")
        with open(f, "a", encoding="utf-8") as fo:
            fo.write(vecchie)
        lav.unlink()
    if not f.exists() or not f.stat().st_size:
        return esito
    if core.cfg.get_path("mente.impara_auto", True) not in (True, "true", "True", 1):   # «Impara da sola» spento dopo: la coda resta lì, non si studia
        return esito
    f.replace(lav)
    righe, visti = [], set()
    for r in lav.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(r)
        except ValueError:
            continue
        t_norm = re.sub(r"\W+", " ", e.get("testo", "").lower()).strip()
        k = ((e.get("chi") or "").strip().lower(), t_norm)   # la stessa frase detta da due persone vale per tutte e due
        if t_norm and k not in visti:
            visti.add(k)
            righe.append(e)
    resto = []
    for i, e in enumerate(righe):
        if i >= massimo or (scadenza and time.time() > scadenza) or _backend(core) is None:   # modello non raggiungibile: la frase torna in coda, non va persa
            resto.append(e)
            continue
        esito["studiate"] += 1
        chi = e.get("chi") or ""
        try:
            for v in estrai(core, e.get("testo", ""), e.get("risposta", ""), chi or core.cfg.get("nome_utente", "l'utente")):
                ok_g, _m = guardia.puo_salvare(v["testo"], v["tipo"], chi, core.cfg.get("nome_utente", ""), core.cfg.get("famiglia", []) or [])
                if not ok_g:
                    esito["scartate"] += 1
                    continue
                fid = core.memory.add_fact(v["testo"], tipo=v["tipo"], fonte="auto", chi=chi if v["tipo"] in TIPI_OK else "")
                esito["imparate"].append(v["testo"])
                log.info("sonno: imparato (%s) %r [id %s]", v["tipo"], v["testo"][:80], fid)
        except Exception:  # noqa: BLE001
            log.debug("sonno: frase non studiata", exc_info=True)
            resto.append(e)
    if resto:
        with open(f, "a", encoding="utf-8") as fo:
            fo.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in resto))
    esito["rimaste"] = len(resto)
    lav.unlink(missing_ok=True)
    log.info("sonno: studiate %d frasi, imparate %d cose, %d rimaste per domani", esito["studiate"], len(esito["imparate"]), len(resto))
    return esito


PROMPT_CONV = """Leggi un pezzo di conversazione tra {nome} e la sua assistente personale AlisAI. Estrai SOLO cose DUREVOLI che {nome} \
ha detto di sé o su come vuole essere trattato: chi è, il lavoro, le persone importanti, gusti e abitudini, obiettivi e progetti, e le \
correzioni che valgono anche in futuro (se ha corretto l'assistente, scrivi la regola giusta). Conta solo ciò che dice {nome}: le frasi \
di AlisAI servono solo a capire il discorso. Ignora comandi, domande, chiacchiere, dati del momento, cose esterne e rimproveri per un \
errore appena avvenuto. Ignora anche dove si trova o cosa sta facendo in questo momento, e le parole che sembrano capite male (nomi \
strani, frasi senza senso): nel dubbio non scrivere niente. Un soprannome non è un mestiere né una qualità. \
NON scrivere MAI una regola che dica «smetta di rispondere» o «non risponda». \
NON estrarre mai password, codici, numeri di carta, chiavi o dati bancari.
Rispondi SOLO con JSON: {{"voci":[{{"tipo":"profilo|persona|preferenza|regola|obiettivo","testo":"frase breve in TERZA persona"}}]}}
Scrivi sempre "{nome} ..." (mai "io", "mio", "mia"). Tipi: profilo = chi è, lavoro, dove vive; persona = chi sono le persone che conosce; \
preferenza = cosa gli piace o no, abitudini; obiettivo = cosa vuole ottenere; regola = COME DEVE COMPORTARSI l'assistente con lui.
Se non c'è niente da ricordare (succede spesso): {{"voci":[]}}. Massimo 3 voci."""
CANALI_NO = ("discord", "chiamata_ia")   # la stanza Discord ha la sua coda (e ci sono gli amici); con un'altra IA non si impara
PEZZO_CAR, PEZZO_MIN = 3200, 120


def _pezzi(righe: list[dict], nome: str) -> tuple[list[str], int]:
    """Una conversazione diventa uno o più pezzi di testo «NOME: … / AlisAI: …». Le frasi con dati riservati restano fuori.
    Il secondo valore è la riga da cui comincia ciò che in fondo è rimasto troppo corto (0 = niente): aspetta il seguito, non si butta."""
    from alisai import privacy
    from alisai.conversazioni import RX_FIRMA
    pezzi, att, sue, primo = [], [], 0, 0

    def chiudi():
        nonlocal att, sue
        if sue >= PEZZO_MIN:   # due «accendi la luce» non valgono una domanda al modello
            pezzi.append("\n".join(att))
        att, sue = [], 0

    for r in righe:
        t, quanti = re.sub(r"\s+", " ", RX_FIRMA.sub("", r["testo"] or "")).strip(), 0
        if r["ruolo"] == "utente":
            if not t or t.startswith("/") or SENSIBILE.search(t) or [x for x in privacy.rischio(t) if x != "nome e cognome"]:
                continue
            riga = f"{nome}: {t[:400]}"
            quanti = len(t[:400])
        else:
            riga = f"AlisAI: {t[:200]}"
        if att and sum(len(x) for x in att) + len(riga) > PEZZO_CAR:
            chiudi()
        if not att:
            primo = r["id"]
        att.append(riga)
        sue += quanti   # dopo la chiusura: la frase conta nel pezzo in cui finisce
    resta = primo if 0 < sue < PEZZO_MIN else 0
    chiudi()
    return pezzi, resta


def studia_conversazioni(core, scadenza: float = 0, righe_max: int = 1500) -> dict:   # misura 8/12: ~80 righe al giorno fuori da Discord, 36 a pezzo
    """Il sonno, seconda parte: rilegge le conversazioni INTERE delle persone di casa (app, telefono, dispositivi) dall'ultima notte
    e ne tira fuori le cose durevoli. Frase per frase si perdeva quasi tutto: serve il discorso intorno. Tutto in locale."""
    from alisai import guardia
    from alisai.config import DATA
    esito = {"conversazioni": 0, "pezzi": 0, "imparate": [], "scartate": 0}
    if core.cfg.get_path("mente.impara_auto", True) not in (True, "true", "True", 1) or core.cfg.get_path("mente.studia_conversazioni", True) in (False, "false", "False", 0):
        return esito
    mem = core.memory
    segno = DATA / "sonno_conversazioni.json"
    try:
        letto = json.loads(segno.read_text(encoding="utf-8"))
        ultimo = int(letto.get("ultimo_id", -1))
        attese = {int(k): int(v) for k, v in (letto.get("attese") or {}).items()}   # conversazione -> riga da cui riprendere: era troppo corta
    except (OSError, ValueError, AttributeError, TypeError):
        ultimo, attese = -1, {}
    if ultimo < 0:   # prima volta: solo l'ultima settimana, non tutta la storia
        ultimo = (mem._q("SELECT MAX(id) m FROM cronologia WHERE quando < ?", (time.time() - 7 * 86400,))[0]["m"]) or 0
    proprietario = (core.cfg.get("nome_utente", "") or getattr(mem, "proprietario", "") or "").strip()
    famiglia = [str(x).strip() for x in (core.cfg.get("famiglia", []) or []) if x]
    noti = {x.lower(): x for x in [proprietario, (getattr(mem, "proprietario", "") or "").strip(), *famiglia] if x}
    rows = mem._q("SELECT c.id, c.ruolo, c.testo, c.canale, c.conversazione_id cid, v.persona FROM cronologia c JOIN conversazioni v ON v.id=c.conversazione_id "
                  "WHERE c.id>? AND v.eliminata IS NULL AND c.ruolo IN ('utente','alisai') AND COALESCE(c.canale,'') NOT IN ('discord','chiamata_ia') "
                  "ORDER BY c.id LIMIT ?", (ultimo, righe_max))
    if not rows:
        return esito
    gruppi: dict = {}
    for r in rows:
        if (r["canale"] or "") in CANALI_NO or (r["persona"] or "").strip().lower() not in noti:
            continue
        gruppi.setdefault(r["cid"], []).append(dict(r))
    finito = True
    for cid, righe in gruppi.items():
        chi = noti[(righe[0]["persona"] or "").strip().lower()]
        if cid in attese:   # la conversazione è andata avanti: si riprende anche il pezzetto lasciato in attesa
            prima_righe = mem._q("SELECT id, ruolo, testo, canale FROM cronologia WHERE conversazione_id=? AND id>=? AND id<=? AND ruolo IN ('utente','alisai') "
                                 "AND COALESCE(canale,'') NOT IN ('discord','chiamata_ia') ORDER BY id DESC LIMIT 200", (cid, attese[cid], ultimo))
            righe = [dict(r) for r in reversed(prima_righe)] + righe
        pezzi, resta = _pezzi(righe, chi)
        attese.pop(cid, None)
        if resta:
            attese[cid] = resta
        if not pezzi:
            continue
        esito["conversazioni"] += 1
        for p in pezzi:
            if (scadenza and time.time() > scadenza) or _backend(core) is None:
                finito = False
                break
            esito["pezzi"] += 1
            try:
                for v in _chiedi(core, PROMPT_CONV.format(nome=chi), p):
                    if v["tipo"] in ("profilo", "persona") and RX_MOMENTO.search(v["testo"]):   # «si trova a…», «oggi è in casa»: vale per un giorno, non si ricorda
                        esito["scartate"] += 1
                        continue
                    ok_g, _m = guardia.puo_salvare(v["testo"], v["tipo"], chi, proprietario, famiglia)
                    if not ok_g:
                        esito["scartate"] += 1
                        continue
                    prima = (mem._q("SELECT MAX(id) m FROM fatti")[0]["m"]) or 0
                    fid = mem.add_fact(v["testo"], tipo=v["tipo"], fonte="auto", chi=chi)
                    if fid > prima:   # già saputo = solo confermato (add_fact gli alza il peso)
                        esito["imparate"].append(v["testo"])
                        log.info("sonno: imparato da una conversazione (%s) %r [id %s]", v["tipo"], v["testo"][:80], fid)
            except Exception:  # noqa: BLE001
                log.warning("sonno: pezzo di conversazione non studiato", exc_info=True)
        if not finito:
            break
    if finito:   # tempo scaduto a metà: domani si riparte dallo stesso punto (i doppioni li ferma add_fact)
        try:
            segno.write_text(json.dumps({"ultimo_id": rows[-1]["id"], "t": time.time(), "attese": dict(list(attese.items())[-50:])}), encoding="utf-8")
        except OSError:
            log.debug("sonno: segno non scritto", exc_info=True)
    log.info("sonno: rilette %d conversazioni (%d pezzi), imparate %d cose, %d scartate%s", esito["conversazioni"], esito["pezzi"], len(esito["imparate"]), esito["scartate"],
             "" if finito else ", non finito")
    return esito


PROMPT_LEZIONE = """AlisAI, l'assistente di {nome}, ha dato una risposta sbagliata e {nome} l'ha corretta. Scrivi UNA regola breve che le eviti lo stesso \
errore anche in futuro: in prima persona di AlisAI («Quando …, …»), concreta, valida anche le prossime volte e non solo per questo momento. \
Se la correzione riguarda solo un dato di quel momento (lo stato di una luce, un numero, un fatto che cambia), è uno sfogo, oppure non se ne \
ricava una regola utile, rispondi con la regola vuota: succede spesso ed è la risposta giusta. Mai regole che dicano di non rispondere, di \
rifiutare o di ignorare qualcuno. Se l'errore era dire «non posso» o «non lo vedo» quando uno strumento c'era, la regola giusta è: prima \
provo con lo strumento adatto, poi riferisco l'esito vero. MAI una regola che faccia dire «fatto» o confermare un'azione senza averla \
eseguita davvero. Niente nomi di persone, password o codici.
Se tra le REGOLE CHE HA GIÀ ce n'è una che insegna la stessa cosa (anche con altre parole), non riscriverla: regola vuota e in "coperta" il \
numero di quella regola; altrimenti "coperta": 0.
Di' anche se era davvero una correzione rivolta ad AlisAI ("vera": true) oppure una frase qualunque, detta ad altri o capita male ("vera": false).
Rispondi SOLO con JSON: {{"vera":true,"regola":"...","coperta":0}} oppure {{"vera":true,"regola":"","coperta":2}} oppure {{"vera":false,"regola":"","coperta":0}}."""
RX_MOMENTO = re.compile(r"(?i)\b(si trova|in questo momento|adesso|proprio ora|oggi|stasera|stanotte|stamattina|domani|ieri)\b")   # un fatto di un momento non è un ricordo


def consolida_lezioni(core, massimo: int = 3, scadenza: float = 0, solo_controllo: bool = False) -> dict:
    """Il sonno, terza parte: le correzioni del proprietario (annotate di giorno in `lezioni`, che scadono dopo un mese) diventano regole
    che restano. Al massimo `massimo` regole per volta (le altre aspettano la notte dopo), e le vedi nel rapporto del mattino.
    Con `solo_controllo` (di giorno, a modello fermo) guarda solo se ogni frase annotata era davvero una correzione: quelle false escono
    subito dal prompt, le vere aspettano la notte per diventare regole."""
    from alisai import guardia, lezioni, palestra
    from alisai.memory import _chiave
    esito = {"viste": 0, "regole": [], "false": 0}
    if core.cfg.get_path("mente.impara_auto", True) not in (True, "true", "True", 1) or core.cfg.get_path("mente.regole_dalle_correzioni", True) in (False, "false", "False", 0):
        return esito
    proprietario = (core.cfg.get("nome_utente", "") or getattr(core.memory, "proprietario", "") or "").strip()
    if not proprietario:
        return esito
    elenco = lezioni.da_verificare if solo_controllo else lezioni.da_consolidare

    def regole_che_ha() -> list[str]:
        """Le regole già in memoria, quelle nate dalle correzioni per prime: il modello le vede e non ne scrive una seconda uguale."""
        righe = core.memory._q("SELECT testo FROM fatti WHERE attivo=1 AND tipo='regola' AND (chi='' OR chi=?) "
                               "ORDER BY (fonte='auto') DESC, (fonte='utente') DESC, id DESC LIMIT 14", (proprietario,))
        return [re.sub(r"\s+", " ", r["testo"]).strip()[:170] for r in righe]

    for v in (elenco(proprietario) + elenco(""))[:20]:   # senza firma = il proprietario (un solo utente)
        if (scadenza and time.time() > scadenza) or _backend(core) is None:
            break
        esito["viste"] += 1
        regola, vera, coperta = "", True, 0
        ha = regole_che_ha()
        try:
            grezzo = _grezzo(core, PROMPT_LEZIONE.format(nome=proprietario),
                             f"DOMANDA: {v.get('domanda', '')}\nRISPOSTA SBAGLIATA: {v.get('risposta', '')}\nCORREZIONE: {v.get('correzione', '')}"
                             + ("\nREGOLE CHE HA GIÀ:\n" + "\n".join(f"[{i}] {t}" for i, t in enumerate(ha, 1)) if ha else ""))
            d = json.loads(grezzo)
            regola, vera = re.sub(r"\s+", " ", str(d.get("regola", "") or "")).strip().rstrip("."), d.get("vera", True) is not False
            try:
                coperta = int(d.get("coperta") or 0)
            except (TypeError, ValueError):
                coperta = 0
        except (ValueError, AttributeError):
            regola = ""
        except Exception:  # noqa: BLE001
            log.warning("sonno: correzione non studiata", exc_info=True)
            continue   # modello in errore: la correzione si riguarda domani
        if not vera:
            lezioni.segna(v, False, False)
            esito["false"] += 1
            continue
        if "vera" not in v:   # controllata adesso per la prima volta: da qui nasce anche la prova di Palestra (prima nasceva da qualunque frase)
            try:
                palestra.prova_da_lezione(v.get("domanda", ""), v.get("risposta", ""), v.get("correzione", ""))
            except Exception:  # noqa: BLE001
                log.debug("prova da una correzione non creata", exc_info=True)
        if solo_controllo:
            lezioni.segna(v, None, True)
            continue
        if not regola and 1 <= coperta <= len(ha):   # la regola che serve c'è già: la correzione è a posto, niente doppione
            log.info("sonno: correzione già coperta dalla regola %r", ha[coperta - 1][:80])
            lezioni.segna(v, True, True)
            continue
        ok = (15 <= len(regola) <= 220 and not SENSIBILE.search(regola) and not RX_TOSSICA.search(regola) and not palestra.VIETATE.search(regola)
              and guardia.puo_salvare(regola, "regola", proprietario, proprietario, core.cfg.get("famiglia", []) or [])[0])
        if ok:
            k = _chiave(regola)
            gia = core.memory._q("SELECT testo FROM fatti WHERE attivo=1 AND tipo='regola' AND (chi='' OR chi=?)", (proprietario,))
            if any(k and len(k & _chiave(r["testo"])) / len(k | _chiave(r["testo"])) >= 0.5 for r in gia):   # la stessa regola con altre parole c'è già
                lezioni.segna(v, True, True)
                continue
            if len(esito["regole"]) >= massimo:   # poche per volta: questa aspetta la notte dopo
                lezioni.segna(v, None, True)
                continue
            prima = (core.memory._q("SELECT MAX(id) m FROM fatti")[0]["m"]) or 0
            fid = core.memory.add_fact(regola, tipo="regola", fonte="auto", chi=proprietario)
            if fid > prima:
                core.memory._q("UPDATE fatti SET peso=2 WHERE id=?", (fid,), True)   # nasce da una correzione detta a voce da chi comanda: pesa più di una regola dedotta da sola
                esito["regole"].append(regola)
                log.info("sonno: regola da una correzione %r [id %s]", regola[:80], fid)
        lezioni.segna(v, bool(ok), True)
    # le correzioni degli altri (familiari, ospiti) non diventano mai regole, ma si guarda se erano vere: quelle false (frasi dette ad
    # altri, capite male) non devono tornare per un mese nelle risposte a quella persona
    for v in lezioni.da_verificare_altri({proprietario, ""})[:10]:
        if (scadenza and time.time() > scadenza) or _backend(core) is None:
            break
        esito["viste"] += 1
        try:
            d = json.loads(_grezzo(core, PROMPT_LEZIONE.format(nome=str(v.get("chi", "") or "una persona")),
                                   f"DOMANDA: {v.get('domanda', '')}\nRISPOSTA SBAGLIATA: {v.get('risposta', '')}\nCORREZIONE: {v.get('correzione', '')}"))
            vera = d.get("vera", True) is not False
        except (ValueError, AttributeError):
            vera = True   # risposta illeggibile: nel dubbio resta
        except Exception:  # noqa: BLE001
            log.warning("sonno: correzione di un'altra persona non studiata", exc_info=True)
            continue
        lezioni.segna(v, False if not vera else None, vera)
        esito["false"] += 0 if vera else 1
    if esito["viste"]:
        log.info("%s: riviste %d correzioni, %d non lo erano, %d regole nuove", "veglia" if solo_controllo else "sonno", esito["viste"], esito["false"], len(esito["regole"]))
    return esito


def bilancio(core) -> dict:
    """Quanto sbaglia e quanto impara, questa settimana e quella prima: frasi delle persone di casa, quante erano correzioni, cose imparate.
    Solo conteggi, senza modello. È la misura che dice se sta migliorando davvero."""
    from alisai import lezioni
    from alisai.conversazioni import RX_FIRMA
    mem = core.memory
    noti = {str(x).strip().lower() for x in [core.cfg.get("nome_utente", ""), getattr(mem, "proprietario", ""), *(core.cfg.get("famiglia", []) or [])] if x}
    ora = time.time()

    def finestra(da: float, a: float) -> dict:
        righe = mem._q("SELECT c.testo, v.persona FROM cronologia c JOIN conversazioni v ON v.id=c.conversazione_id "
                       "WHERE c.ruolo='utente' AND c.quando>? AND c.quando<=? AND COALESCE(c.canale,'')<>'chiamata_ia'", (da, a))
        testi = [RX_FIRMA.sub("", r["testo"] or "") for r in righe if (r["persona"] or "").strip().lower() in noti]
        return {"frasi": len(testi), "correzioni": sum(1 for t in testi if lezioni.e_correzione(t)),
                "imparate": int(mem._q("SELECT COUNT(*) c FROM fatti WHERE attivo=1 AND fonte IN ('auto','rebrain','scuola') AND creato>? AND creato<=?", (da, a))[0]["c"])}

    return {"t": ora, "sett": finestra(ora - 7 * 86400, ora), "prima": finestra(ora - 14 * 86400, ora - 7 * 86400)}


def bilancio_testo(b: dict, minimo: int = 40) -> str:
    """Il bilancio in una frase ('' se le frasi sono troppo poche per dire qualcosa)."""
    s, p = (b or {}).get("sett") or {}, (b or {}).get("prima") or {}
    if not s or s.get("frasi", 0) < minimo:
        return ""
    t = f"negli ultimi 7 giorni ti hanno corretta {s['correzioni']} volte su {s['frasi']} frasi e hai imparato {s['imparate']} cose"
    if p.get("frasi", 0) >= minimo:
        ora_, prima_ = s["correzioni"] / s["frasi"], p["correzioni"] / p["frasi"]
        t += f" (nei 7 giorni prima: {p['correzioni']} su {p['frasi']}"
        t += ": sbagli meno di prima)" if ora_ < prima_ * 0.8 else ": sbagli più di prima)" if ora_ > prima_ * 1.25 and s["correzioni"] - p["correzioni"] >= 2 else ": più o meno come prima)"
    return t


def impara(core, testo: str, risposta: str, c) -> None:
    """Chiamata in background dopo ogni scambio: se c'è qualcosa di durevole lo salva e avvisa."""
    if getattr(c, "kind", "") == "discord" and core.cfg.get_path("mente.studia_di_notte", True) in (True, "true", "True", 1):
        try:
            from alisai import modi
            if modi.corrente((getattr(c, "user", "") or "").strip(), core.cfg).get("senza_strumenti"):   # chiamata con un'altra IA: non si impara dalla sua voce
                return
        except Exception:  # noqa: BLE001
            pass
        if core.cfg.get_path("mente.impara_auto", True) and candidato(testo):
            in_coda(core, testo, risposta, (getattr(c, "user", "") or "").strip(), "discord")
        return
    try:
        if not core.cfg.get_path("mente.impara_auto", True) or not candidato(testo):
            return
        if re.fullmatch(r"(?i)\s*(?:capito|ok|okay|va bene|inteso|ricevuto)[.!…]*\s*", (risposta or "").strip()):
            return
        chi = (getattr(c, "user", "") or "").strip()
        try:
            from alisai import modi
            if modi.corrente(chi, core.cfg).get("senza_strumenti"):   # «Chiamata con un'altra IA»: non impara da sola
                return
        except Exception:  # noqa: BLE001
            pass
        from alisai import guardia
        nuove = []
        for v in estrai(core, testo, risposta, chi or core.cfg.get("nome_utente", "l'utente")):
            ok_g, _m = guardia.puo_salvare(v["testo"], v["tipo"], chi, core.cfg.get("nome_utente", ""), core.cfg.get("famiglia", []) or [])
            if not ok_g:
                log.info("mente: non salvo (%s): %r", _m, v["testo"][:60])
                continue
            # le cose personali restano della persona che le ha dette; il resto è di casa
            fid = core.memory.add_fact(v["testo"], tipo=v["tipo"], fonte="auto", chi=chi if v["tipo"] in TIPI_OK else "")
            nuove.append(v["testo"])
            log.info("mente: imparato (%s) %r [id %s]", v["tipo"], v["testo"][:80], fid)
        if not nuove:
            log.info("mente: frase studiata, niente di durevole")   # si conta nel log: senza questa riga non si capiva se studiava o no
        if nuove:
            c.send({"type": "message", "role": "system", "final": True,
                    "text": "🧠 Ho imparato: " + "; ".join(nuove) + ". Lo trovi nelle Impostazioni → Mente, dove puoi correggerlo o cancellarlo."})
    except Exception:  # noqa: BLE001
        log.warning("mente: apprendimento non riuscito", exc_info=True)


def impara_da_analisi(core, titolo: str, tipo_nodo: str, risposta: str, c) -> None:
    """Chiamata dopo che AlisAI analizza una foto, un documento o un nodo del Cervello: impara ciò che è utile per il futuro."""
    try:
        if not core.cfg.get_path("mente.impara_auto", True) or not risposta or len(risposta.strip()) < 35:
            return
        b = _backend(core)
        if b is None:
            return
        chi = (getattr(c, "user", "") or "").strip()
        nome = chi or core.cfg.get("nome_utente", "l'utente")
        r = b.chat({
            "model": str(core.cfg.get_path("modelli.ruoli.mente.modello", "") or "") or b.model,
            "stream": False,
            "think": False,
            "format": "json",
            "options": {"temperature": 0.15, "num_ctx": 2048},
            "messages": [
                {"role": "system", "content": PROMPT_ANALISI.format(tipo_nodo=tipo_nodo, titolo=titolo[:100], nome=nome)},
                {"role": "user", "content": f"Elemento: {titolo[:120]}\nAnalisi di AlisAI:\n{risposta[:1400]}"},
            ],
        })
        grezzo = r.get("message", {}).get("content", "{}")
        try:
            voci = json.loads(grezzo).get("voci", [])
        except (ValueError, AttributeError):
            voci = []
        if not voci:
            voci = [{"tipo": a, "testo": b} for a, b in re.findall(r'"tipo"\s*:\s*"(\w+)"\s*,\s*"testo"\s*:\s*"([^"]+)"', grezzo)]
        nuove = []
        tipi_validi = TIPI_OK | {"fatto"}
        for v in voci[:2]:
            t, tipo = str(v.get("testo", "")).strip().rstrip("."), str(v.get("tipo", "fatto")).strip().lower()
            if tipo not in tipi_validi:
                tipo = "fatto"
            if 10 <= len(t) <= 220 and not SENSIBILE.search(t) and not RX_TOSSICA.search(t):
                fid = core.memory.add_fact(t, tipo=tipo, fonte="auto", chi=chi if tipo in TIPI_OK else "")
                nuove.append(t)
                log.info("mente da analisi (%s): %r [id %s]", tipo, t[:80], fid)
        if nuove and c is not None:
            c.send({
                "type": "message",
                "role": "system",
                "final": True,
                "text": f"🧠 Ho imparato da «{titolo[:50]}»: " + "; ".join(nuove) + ". Salvato nella Conoscenza del Cervello.",
            })
    except Exception:  # noqa: BLE001
        log.debug("mente: apprendimento da analisi non riuscito", exc_info=True)
