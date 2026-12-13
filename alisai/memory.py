"""Memoria persistente (SQLite): fatti, note, promemoria, routine, cronologia."""
from __future__ import annotations

import re
import sqlite3
import threading
import time
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS fatti (id INTEGER PRIMARY KEY, testo TEXT NOT NULL, creato REAL);
CREATE TABLE IF NOT EXISTS note (id INTEGER PRIMARY KEY, titolo TEXT, testo TEXT, creato REAL);
CREATE TABLE IF NOT EXISTS promemoria (id INTEGER PRIMARY KEY, testo TEXT, quando REAL, fatto INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS routine (id INTEGER PRIMARY KEY, frase TEXT UNIQUE, istruzioni TEXT, creato REAL);
CREATE TABLE IF NOT EXISTS cronologia (id INTEGER PRIMARY KEY, ruolo TEXT, testo TEXT, quando REAL);
CREATE TABLE IF NOT EXISTS dispositivi (mac TEXT PRIMARY KEY, ip TEXT, nome TEXT, produttore TEXT, alias TEXT,
                                        primo REAL, ultimo REAL);
"""


TIPI = ("carattere", "regola", "profilo", "persona", "preferenza", "obiettivo", "fatto")
# sempre nel prompt (compatti), nell'ordine in cui compaiono; «fatto» entra solo quando è pertinente alla domanda
TIPI_FISSI = {"carattere": "regola", "regola": "regola", "profilo": "utente", "persona": "utente", "preferenza": "utente", "obiettivo": "obiettivo"}
ETICHETTE = {"carattere": "Carattere", "regola": "Regole di comportamento", "profilo": "Chi sei", "persona": "Persone", "preferenza": "Preferenze",
             "obiettivo": "Obiettivi", "fatto": "Altri ricordi"}
_RX_TIPO = (("regola", r"\b(non (?:deve|devi|dire|fare|chiamar|ripet|usar)|sempre|mai\b|rispond\w+ (?:più|in modo)|vuole che|preferisce che|d'ora in poi|chiamalo|chiamarlo)\b"),
            ("persona", r"\b(moglie|marito|compagn[ao]|fidanzat[ao]|figli[oa]|madre|padre|mamma|papà|fratell\w+|sorell\w+|nonn[oa]|amic[oa]|collega|cane|gatto)\b"),
            ("obiettivo", r"\b(vuole|obiettivo|sta (?:imparando|costruendo|cercando)|progetto|deve (?:finire|consegnare)|sogna)\b"),
            ("preferenza", r"\b(preferisc\w+|gli piace|le piace|ama|adora|odia|non (?:gli|le) piace|colore preferito)\b"),
            ("profilo", r"\b(lavora|lavoro|abita|vive|è nato|è nata|ha \d+ anni|si chiama|fa il|fa la|è un|è una|studia|ha una|ha un)\b"))


def classifica(testo: str) -> str:
    """Tipo probabile di un ricordo (profilo, persona, preferenza, regola, obiettivo); altrimenti «fatto»."""
    import re
    t = (testo or "").lower()
    for tipo, rx in _RX_TIPO:
        if re.search(rx, t):
            return tipo
    return "fatto"


def _radici(testo: str) -> set[str]:
    """Parole ridotte alle prime 5 lettere e senza accenti: «risposte» e «rispondere» si somigliano."""
    import re
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", (testo or "").lower()) if not unicodedata.combining(c))
    return {w[:5] for w in re.findall(r"[a-z0-9]{4,}", t)}


# parole che stanno in quasi ogni frase: non dicono di cosa si parla, quindi non contano per scegliere i ricordi («quando», «cosa», il nome dell'assistente…)
VUOTE = _radici("quando quanto quale quali cosa cose come dove perché perche anche ancora allora adesso sono siamo siete essere stato stata hanno avere aveva "
                "questo questa questi queste quello quella quelli quelle della dello delle degli dalla dalle nella nelle sulla sulle alla alle agli "
                "deve devi devo dobbiamo vuole voglio vuoi vorrei puoi posso può potere fare fatto faccio fammi dire detto dimmi dico sempre "
                "prima dopo molto poco tutto tutti tutta tutte ogni senza solo anche però invece quindi cioè ecco bene male grazie prego scusa "
                "alisa alisai assistente utente volta volte ciao senti ascolta guarda sapere sai so")


RX_COME_CHIAMARE = re.compile(r"(?i)^\W*chiama(?:lo|la|mi|re)?\b|\bchiamal[oa]\b|\bchiamami\b|\bsi fa chiamare\b")


def _chiave(testo: str) -> set[str]:
    """Le radici che dicono di cosa parla una frase (senza le parole vuote)."""
    return _radici(testo) - VUOTE


class Memory:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.usati: list[int] = []
        self.path, self.proprietario = path, ""
        self.tl =threading.local()   # canale (web, telegram…) della richiesta in corso: finisce nella cronologia
        self.versione = 0                       # cresce a ogni scrittura: la cache del contesto si rinnova da sola
        self._cache_ctx: dict = {}              # (domanda, persona) → (versione, istante, testo, ricordi usati)
        self.embedder = None                    # funzione(lista di testi) → matrice normalizzata (la imposta il core se i vettori sono disponibili)
        self.embedder_pronto = lambda: False    # True solo quando il modello dei vettori è già in memoria (la ricerca non deve mai aspettarlo)
        self._vec_ok: dict[int, object] = {}    # id ricordo → vettore
        self._vec_lock = threading.Lock()
        self._migra()

    def _migra(self):
        """Aggiunge ai ricordi tipo, provenienza, persona, peso e uso (i ricordi vecchi restano com'erano)."""
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(fatti)")}
        for nome, ddl in (("tipo", "TEXT DEFAULT 'fatto'"), ("fonte", "TEXT DEFAULT 'utente'"), ("chi", "TEXT DEFAULT ''"),
                          ("peso", "REAL DEFAULT 1"), ("usi", "INTEGER DEFAULT 0"), ("ultimo", "REAL"), ("attivo", "INTEGER DEFAULT 1")):
            if nome not in cols:
                self.db.execute(f"ALTER TABLE fatti ADD COLUMN {nome} {ddl}")
        self.db.execute("CREATE TABLE IF NOT EXISTS fatti_vec (id INTEGER PRIMARY KEY, vec BLOB)")   # vettori dei ricordi: ricerca per significato
        self.db.execute("CREATE INDEX IF NOT EXISTS fatti_attivo ON fatti(attivo, tipo)")
        if "canale" not in {r[1] for r in self.db.execute("PRAGMA table_info(cronologia)")}:   # da dove arriva il messaggio (Rebrain legge Telegram solo se glielo permetti)
            self.db.execute("ALTER TABLE cronologia ADD COLUMN canale TEXT DEFAULT ''")
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 1:   # una tantum: i vecchi ricordi si classificano per tipo
            for r in self.db.execute("SELECT id, testo FROM fatti").fetchall():
                self.db.execute("UPDATE fatti SET tipo=? WHERE id=?", (classifica(r["testo"]), r["id"]))
            self.db.execute("PRAGMA user_version=1")
        self.db.commit()
        try:   # conversazioni salvate (tabelle, colonne nuove su cronologia): non perde nulla
            from alisai import conversazioni
            conversazioni.prepara(self)
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger("alisai.memory").exception("conversazioni: preparazione non riuscita")

    def imposta_proprietario(self, nome: str):
        """Chi è «l'utente principale»: le righe di cronologia senza firma sono sue. Fa anche la migrazione delle righe vecchie."""
        self.proprietario = (nome or "").strip()
        try:
            from alisai import conversazioni
            conversazioni.migra_vecchie(self)
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger("alisai.memory").exception("conversazioni: migrazione non riuscita")

    def _q(self, sql, args=(), commit=False):
        with self.lock:
            cur = self.db.execute(sql, args)
            if commit:
                self.db.commit()
                self.versione += 1
            return cur.fetchall() if not commit else cur.lastrowid

    # --- fatti --------------------------------------------------------------
    def add_fact(self, text, tipo=None, fonte="utente", chi=""):
        """Salva un ricordo. tipo: carattere, regola, profilo, persona, preferenza, obiettivo, fatto (se manca lo capisce da solo).
        fonte: utente (l'ha detto lui) o auto (l'ha dedotto AlisAI). chi: di chi è ('' = di casa, per tutti)."""
        import difflib
        text = text.strip()
        tipo = tipo if tipo in TIPI else classifica(text)
        for r in self._q("SELECT id, testo FROM fatti WHERE attivo=1 AND (chi='' OR chi=?) ORDER BY id DESC LIMIT 300", (chi,)):
            if difflib.SequenceMatcher(None, r["testo"].lower(), text.lower()).ratio() > .85:   # niente doppioni
                self._q("UPDATE fatti SET peso=peso+0.2 WHERE id=?", (r["id"],), True)   # confermato di nuovo: conta di più
                return r["id"]
        return self._q("INSERT INTO fatti(testo, creato, tipo, fonte, chi) VALUES(?,?,?,?,?)", (text, time.time(), tipo, fonte, chi), True)

    def facts(self, limit=80):
        return self._q("SELECT id, testo, tipo, fonte, chi FROM fatti WHERE attivo=1 ORDER BY id DESC LIMIT ?", (limit,))

    def mente(self, chi=""):
        """Tutti i ricordi visibili a una persona (i suoi e quelli di casa), per il pannello «Mente»."""
        return [dict(r) for r in self._q(
            "SELECT id, testo, tipo, fonte, chi, peso, usi, ultimo, creato FROM fatti WHERE attivo=1 AND (chi='' OR chi=?) ORDER BY tipo, id DESC", (chi,))]

    def fatto_aggiorna(self, fid, testo=None, tipo=None):
        if testo is not None:
            self._q("UPDATE fatti SET testo=?, fonte='utente' WHERE id=?", (testo.strip()[:600], fid), True)
        if tipo in TIPI:
            self._q("UPDATE fatti SET tipo=? WHERE id=?", (tipo, fid), True)

    def fatto_elimina(self, fid):
        self._q("DELETE FROM fatti WHERE id=?", (fid,), True)

    def sempre_nel_prompt(self, chi=""):
        """Id dei ricordi che AlisAI ha sempre in mente (carattere, regole, profilo, persone, preferenze, obiettivi)."""
        marche = ",".join("?" * len(TIPI_FISSI))
        return {r["id"] for r in self._q(f"SELECT id FROM fatti WHERE attivo=1 AND tipo IN ({marche}) AND (chi='' OR chi=?)", (*TIPI_FISSI, chi))}

    def delete_fact(self, query):
        rows = self._q("SELECT id, testo FROM fatti WHERE testo LIKE ?", (f"%{query}%",))
        for r in rows:
            self._q("DELETE FROM fatti WHERE id=?", (r["id"],), True)
        return [r["testo"] for r in rows]

    # --- note ---------------------------------------------------------------
    def add_note(self, title, text):
        return self._q("INSERT INTO note(titolo, testo, creato) VALUES(?,?,?)", (title, text, time.time()), True)

    def search_notes(self, query=""):
        return self._q("SELECT id, titolo, testo, creato FROM note WHERE titolo LIKE ? OR testo LIKE ? "
                       "ORDER BY id DESC LIMIT 20", (f"%{query}%", f"%{query}%"))

    def delete_note(self, note_id):
        self._q("DELETE FROM note WHERE id=?", (note_id,), True)

    # --- promemoria ----------------------------------------------------------
    def add_reminder(self, text, when_ts):
        return self._q("INSERT INTO promemoria(testo, quando) VALUES(?,?)", (text, when_ts), True)

    def pending_reminders(self):
        return self._q("SELECT id, testo, quando FROM promemoria WHERE fatto=0 ORDER BY quando")

    def due_reminders(self):
        return self._q("SELECT id, testo, quando FROM promemoria WHERE fatto=0 AND quando<=?", (time.time(),))

    def done_reminder(self, rid):
        self._q("UPDATE promemoria SET fatto=1 WHERE id=?", (rid,), True)

    # --- routine (istruzioni insegnate dall'utente) ---------------------------
    def add_routine(self, phrase, instructions):
        return self._q("INSERT OR REPLACE INTO routine(frase, istruzioni, creato) VALUES(?,?,?)",
                       (phrase.strip().lower(), instructions, time.time()), True)

    def routines(self):
        return self._q("SELECT frase, istruzioni FROM routine ORDER BY frase")

    def delete_routine(self, phrase):
        rows = self._q("SELECT frase FROM routine WHERE frase LIKE ?", (f"%{phrase.lower()}%",))
        self._q("DELETE FROM routine WHERE frase LIKE ?", (f"%{phrase.lower()}%",), True)
        return [r["frase"] for r in rows]

    # --- cronologia ----------------------------------------------------------
    def log(self, role, text):
        try:
            from alisai import conversazioni
            cid = conversazioni.per_log(self, role, text)
        except Exception:  # noqa: BLE001
            cid = None
        self._q("INSERT INTO cronologia(ruolo, testo, quando, canale, conversazione_id) VALUES(?,?,?,?,?)", (role, text, time.time(), getattr(self.tl, "canale", ""), cid), True)
        if cid:
            try:
                conversazioni.dopo_log(self, cid, role, text)
            except Exception:  # noqa: BLE001
                pass

    def recent(self, n):
        """Ultimi messaggi della conversazione corrente di chi sta parlando (quelli già compattati sono nel riassunto)."""
        try:
            from alisai import conversazioni
            cid = conversazioni.corrente(self, conversazioni.persona(self, getattr(self.tl, "persona", None)))
            rows = self._q("SELECT ruolo, testo FROM cronologia WHERE conversazione_id=? AND compattato=0 ORDER BY id DESC LIMIT ?", (cid, n))
        except Exception:  # noqa: BLE001
            rows = self._q("SELECT ruolo, testo FROM cronologia ORDER BY id DESC LIMIT ?", (n,))
        return list(reversed(rows))

    # --- dispositivi di rete ---------------------------------------------------
    def upsert_device(self, mac, ip, name, vendor) -> bool:
        """Aggiorna un dispositivo visto in rete. Ritorna True se è nuovo."""
        now = time.time()
        known = self._q("SELECT mac FROM dispositivi WHERE mac=?", (mac,))
        if known:
            self._q("UPDATE dispositivi SET ip=?, nome=COALESCE(NULLIF(?, ''), nome), "
                    "produttore=COALESCE(NULLIF(?, ''), produttore), ultimo=? WHERE mac=?",
                    (ip, name, vendor, now, mac), True)
            return False
        self._q("INSERT INTO dispositivi(mac, ip, nome, produttore, alias, primo, ultimo) VALUES(?,?,?,?,NULL,?,?)",
                (mac, ip, name, vendor, now, now), True)
        return True

    def devices(self, query=""):
        q = f"%{query}%"
        return self._q("SELECT * FROM dispositivi WHERE ? = '%%' OR mac LIKE ? OR ip LIKE ? OR nome LIKE ? "
                       "OR produttore LIKE ? OR alias LIKE ? ORDER BY ultimo DESC", (q, q, q, q, q, q))

    def set_device_alias(self, key, alias):
        rows = self._q("SELECT mac FROM dispositivi WHERE mac=? OR ip=? OR alias LIKE ? OR nome LIKE ?",
                       (key, key, key, key))
        for r in rows:
            self._q("UPDATE dispositivi SET alias=? WHERE mac=?", (alias, r["mac"]), True)
        return len(rows)

    # --- ricerca per significato (facoltativa: serve il modello dei vettori dell'archivio) ----------
    def indicizza_vettori(self):
        """In background: calcola i vettori dei ricordi che ne sono privi. Non blocca mai la risposta; senza vettori resta la ricerca per parole."""
        if self.embedder is None or not self._vec_lock.acquire(blocking=False):
            return
        try:
            import numpy as np
            mancanti = self._q("SELECT f.id, f.testo FROM fatti f LEFT JOIN fatti_vec v ON v.id=f.id WHERE f.attivo=1 AND v.id IS NULL LIMIT 300")
            if not mancanti:
                return
            mat = self.embedder([r["testo"][:400] for r in mancanti])
            if mat is None:   # il modello dei vettori non c'è: si resta alla ricerca per parole, senza riprovare ogni volta
                self.embedder = None
                return
            for r, vec in zip(mancanti, mat):
                self._q("INSERT OR REPLACE INTO fatti_vec(id, vec) VALUES(?,?)", (r["id"], np.asarray(vec, dtype=np.float32).tobytes()), True)
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger("alisai.memory").debug("vettori dei ricordi non calcolati", exc_info=True)
        finally:
            self._vec_lock.release()

    def somiglianze(self, query: str, ids: list[int]) -> dict[int, float]:
        """{id: somiglianza 0..1} tra la domanda e i ricordi indicati; {} se i vettori non sono pronti (nessuna attesa)."""
        if self.embedder is None or not self.embedder_pronto() or not query.strip() or not ids:
            return {}
        try:
            import numpy as np
            marche = ",".join("?" * len(ids))
            righe = self._q(f"SELECT id, vec FROM fatti_vec WHERE id IN ({marche})", tuple(ids))
            if not righe:
                return {}
            q = self.embedder([query[:400]])
            if q is None:
                return {}
            mat = np.stack([np.frombuffer(r["vec"], dtype=np.float32) for r in righe])
            sim = mat @ np.asarray(q[0], dtype=np.float32)
            return {r["id"]: float(x) for r, x in zip(righe, sim)}
        except Exception:  # noqa: BLE001
            return {}

    def statistiche(self, chi: str = "") -> dict:
        """Numeri sulla memoria, per sapere (e dire) cosa c'è: ricordi per tipo, quanti imparati da sola, gli ultimi appresi."""
        righe = self._q("SELECT id, testo, tipo, fonte, creato, usi FROM fatti WHERE attivo=1 AND (chi='' OR chi=?)", (chi,))
        per_tipo: dict[str, int] = {}
        for r in righe:
            per_tipo[r["tipo"]] = per_tipo.get(r["tipo"], 0) + 1
        appresi = sorted((r for r in righe if r["fonte"] in ("auto", "rebrain", "scuola")), key=lambda r: -(r["creato"] or 0))
        ult = self._q("SELECT COUNT(*) c FROM cronologia")[0]["c"]
        return {"ricordi": len(righe), "per_tipo": per_tipo, "appresi_da_sola": len(appresi), "ultimi_appresi": [(r["testo"], r["creato"]) for r in appresi[:4]],
                "piu_usati": [r["testo"] for r in sorted(righe, key=lambda r: -(r["usi"] or 0))[:3] if (r["usi"] or 0) > 0],
                "note": self._q("SELECT COUNT(*) c FROM note")[0]["c"], "routine": len(self.routines()), "promemoria": len(self.pending_reminders()), "messaggi": ult}

    # --- contesto per il prompt di sistema ------------------------------------
    def prompt_context(self, query: str = "", chi: str = "", solo_regole: bool = False, escludi: str = "", breve: bool = False) -> str:
        """La «mente» di AlisAI in un prompt compatto: come si comporta, chi è l'utente, cosa deve fare, e solo i ricordi
        PERTINENTI alla domanda (non un elenco a caso). Tutto resta sul computer."""
        adesso = time.time()
        chiave = ((query or "")[:300], chi, solo_regole, escludi, breve)
        c = self._cache_ctx.get(chiave)
        if c and c[0] == self.versione and adesso - c[1] < 12:   # la stessa domanda nello stesso istante (giri di strumenti): niente riletture né conteggi doppi
            self.usati = list(c[3])
            return c[2]
        testo = self._prompt_context(query, chi, solo_regole, escludi, breve)
        if len(self._cache_ctx) > 40:
            self._cache_ctx.clear()
        self._cache_ctx[chiave] = (self.versione, adesso, testo, list(self.usati))
        return testo

    def _prompt_context(self, query: str, chi: str, solo_regole: bool = False, escludi: str = "", breve: bool = False) -> str:
        parts = []
        marche = ",".join("?" * len(TIPI_FISSI))
        righe = self._q(f"SELECT id, testo, tipo, fonte, peso, usi, ultimo, creato, chi FROM fatti WHERE attivo=1 AND (chi='' OR chi=?) AND tipo IN ({marche})", (chi, *TIPI_FISSI))
        righe += self._q("SELECT id, testo, tipo, fonte, peso, usi, ultimo, creato, chi FROM fatti WHERE attivo=1 AND (chi='' OR chi=?) AND tipo NOT IN (%s) ORDER BY id DESC LIMIT 1500" % marche,
                         (chi, *TIPI_FISSI))
        if solo_regole:   # chiamata con un'altra IA o ospiti: niente ricordi sull'utente (nome, soprannome, preferenze, fatti); restano solo carattere e regole che non lo nominano
            rx = re.compile(escludi, re.I) if escludi else None
            righe = [r for r in righe if r["tipo"] in ("carattere", "regola") and not (rx and rx.search(r["testo"] or ""))]
        self.usati = []   # ricordi usati per questa risposta: l'app li fa «accendere» nella Sinapsi
        short = lambda t: t if len(t) <= 240 else t[:240].rstrip() + "…"   # noqa: E731

        def riga(r) -> str:
            """Il ricordo come lo legge il modello. Le cose imparate da sola su chi le sta parlando cominciano col suo nome («Mario vuole che…»):
            ripetuto dieci volte insegna a chiamarlo così anche quando una sua regola dice di chiamarlo in un altro modo. Il nome si toglie: di chi si parla lo dice il titolo."""
            t = r["testo"] or ""
            n = (r["chi"] or "").strip()
            if n and r["fonte"] != "utente" and t[:len(n) + 1].lower() == n.lower() + " " and len(t) > len(n) + 4:
                t = t[len(n) + 1:].lstrip()
                t = t[:1].upper() + t[1:]
            return short(t)

        canale = (getattr(self.tl, "canale", "") or "").lower()
        # a voce: budget piccoli ma per ricordi interi (prima si tagliava a valle e arrivavano solo le regole). Lo spazio va soprattutto alle regole,
        # che decidono come si comporta; il profilo è sfondo. Su Discord le istruzioni hanno un tetto più alto
        b = ((900, 340, 150) if canale == "discord" else (800, 260, 130)) if breve else (1100, 1100, 500)
        # a voce anche i titoli sono corti: ogni carattere di titolo è un carattere in meno di ricordi
        gruppi = {"regola": ([], b[0], "COME TI COMPORTI (regole dell'utente: HANNO LA PRECEDENZA su ogni stile e valgono in ogni risposta)" if breve else
                             "COME TI COMPORTI (carattere, tono e regole dell'utente: HANNO LA PRECEDENZA ASSOLUTA su qualunque stile base e vanno applicate in ogni risposta)"),
                  "utente": ([], b[1], "CHI È L'UTENTE (sfondo: da nominare SOLO se c'entra)" if breve else
                             "CHI È L'UTENTE (profilo, persone, preferenze: contesto di sfondo, da nominare SOLO se c'entra con ciò che ti chiede)"),
                  "obiettivo": ([], b[2], "COSE IN CORSO PER L'UTENTE" if breve else "COSA DEVI FARE PER L'UTENTE (obiettivi e cose in corso)")}

        def posto(r) -> int:   # una regola che comincia nominando un canale («Su Discord…», «Gli amici su Discord…»): +1 se è quello dove si parla adesso, -1 se è un altro
            t = (r["testo"] or "")[:40].lower()
            nominati = [c for c in ("discord", "telegram") if c in t]
            return 0 if not nominati else (1 if canale in nominati else -1)
        for r in righe:
            g = TIPI_FISSI.get(r["tipo"])
            if g:
                gruppi[g][0].append(r)
        domanda = _chiave(query)
        sim = self.somiglianze(query, [r["id"] for r in righe]) if righe else {}   # per significato, se i vettori sono pronti: serve ai ricordi fissi e a quelli di contorno
        if self.embedder is not None and len(sim) < len(righe):
            threading.Thread(target=self.indicizza_vettori, daemon=True, name="ricordi-vettori").start()

        def pertinenza(r) -> float:   # quanto un ricordo c'entra con ciò che le stanno chiedendo adesso (parole in comune e significato)
            return len(domanda & _chiave(r["testo"])) * 3 + max(0.0, sim.get(r["id"], 0.0) - 0.3) * 12

        for g, (rs, budget, titolo) in gruppi.items():
            # prima il carattere, poi le regole dette da te o approvate in Rebrain (pesano più di quelle dedotte da sole), poi i più confermati
            rs.sort(key=lambda r: (r["tipo"] != "carattere", r["fonte"] not in ("utente", "rebrain"), -(r["peso"] or 1), -r["id"]))
            if sum(len(riga(r)) for r in rs) > budget:
                # non ci stanno tutti (a voce lo spazio è poco): il carattere e ciò che ha detto l'utente restano comunque (fino a oltre metà dello spazio),
                # il resto lo decide la domanda — entra ciò che c'entra adesso, non i primi dell'elenco. Senza una domanda vale l'ordine di sempre
                presi, spazio = set(), budget
                # prima come chiamare le persone (sbagliare il nome è l'errore che si nota di più), poi le regole fatte per il posto dove si sta parlando
                for r in sorted(rs, key=lambda r: -(2 * bool(RX_COME_CHIAMARE.search(r["testo"] or "")) + posto(r))):
                    n = len(riga(r))
                    if (r["tipo"] == "carattere" or r["fonte"] == "utente") and posto(r) >= 0 and spazio - n >= budget * 0.4:
                        presi.add(r["id"])
                        spazio -= n
                for r in sorted((r for r in rs if r["id"] not in presi), key=lambda r: -(pertinenza(r) + (r["peso"] or 1) + 3 * posto(r))):   # a parità resta l'ordine di sempre
                    n = len(riga(r))
                    if spazio - n >= 0:   # uno lungo che non entra non chiude la porta a quelli corti dopo di lui
                        presi.add(r["id"])
                        spazio -= n
                rs = [r for r in rs if r["id"] in presi]
            out = []
            for r in rs:
                out.append(f"- {riga(r)}")
                self.usati.append(r["id"])
            if out:
                parts.append((g, titolo + ":\n" + "\n".join(out)))
        # ricordi «di contorno»: solo quelli che c'entrano con la domanda
        cand = sorted((r for r in righe if r["tipo"] == "fatto"), key=lambda r: -r["id"])
        adesso = time.time()

        def punti(r):
            sovrap = len(domanda & _chiave(r["testo"]))
            s = sim.get(r["id"], 0.0)
            eta = (adesso - (r["creato"] or adesso)) / 86400
            return sovrap * 3 + max(0.0, s - 0.3) * 12 + (r["peso"] or 1) + min(1.0, (r["usi"] or 0) * 0.1) + 1 / (1 + eta / 30), sovrap + (1 if s >= 0.42 else 0)
        ordinati = sorted(((punti(r), r) for r in cand), key=lambda x: -x[0][0])
        scelti = [r for (p, s), r in ordinati if s > 0][:4 if breve else 7]
        # (niente «ultimi ricordi a caso»: se non c'entrano con la domanda, restano fuori; Alisa li ritrova con cerca_ricordi quando servono)
        out, budget = [], (450 if breve else 800)
        for r in scelti:
            t = short(r["testo"])
            if budget - len(t) < 0:
                break
            budget -= len(t)
            out.append(f"- {t}")
            self.usati.append(r["id"])
        if out:
            parts.append(("fatti", ("RICORDI PERTINENTI (il resto con `cerca_ricordi`: usalo SEMPRE prima di dire «non ricordo»):\n" if breve else
                                    "RICORDI PERTINENTI (dal tuo database; il resto lo trovi con lo strumento cerca_ricordi: usalo SEMPRE prima di dire «non ricordo» o «non trovo»):\n") + "\n".join(out)))
        if self.usati:
            try:
                self._q(f"UPDATE fatti SET usi=usi+1, ultimo=? WHERE id IN ({','.join('?' * len(self.usati))})", (adesso, *self.usati), True)
            except sqlite3.Error:
                pass
        routines = self.routines()
        if routines:
            parts.append(("routine", "ROUTINE INSEGNATE DALL'UTENTE (quando la richiesta corrisponde, esegui le istruzioni):\n" +
                         "\n".join(f"- «{r['frase']}» → {r['istruzioni']}" for r in routines)))
        pend = self.pending_reminders()
        if pend:
            parts.append(("promemoria", "PROMEMORIA ATTIVI:\n" + "\n".join(
                f"- [{r['id']}] {datetime.fromtimestamp(r['quando']):%d/%m %H:%M} {r['testo']}" for r in pend[:5 if breve else 15])))
        try:   # cartella (istruzioni e note fisse) e riassunto della conversazione in corso: solo per questa persona e questa conversazione
            from alisai import conversazioni
            extra = conversazioni.contesto(self, conversazioni.persona(self, chi))
            if breve and extra and len(extra) > 600:
                extra = extra[:600].rsplit(" ", 1)[0] + "…"
            if extra:
                parts.append(("filo", extra))
        except Exception:  # noqa: BLE001
            pass
        if breve:
            # a voce le istruzioni hanno un tetto, e chi le compone taglierebbe la coda: proprio i ricordi pertinenti e il filo della conversazione.
            # Si accorcia qui, una riga alla volta e dal meno importante; le regole restano sempre
            tetto = 2300 if canale == "discord" else 1750
            for sacrificio in ("obiettivo", "utente", "promemoria", "routine", "filo", "fatti"):
                while sum(len(t) for _, t in parts) + 2 * (len(parts) - 1) > tetto:
                    i = next((k for k, (tp, _) in enumerate(parts) if tp == sacrificio), None)
                    if i is None:
                        break
                    rr = parts[i][1].split("\n")
                    if len(rr) <= 2:
                        parts.pop(i)
                    else:
                        parts[i] = (sacrificio, "\n".join(rr[:-1]))
        return "\n\n".join(t for _, t in parts)
