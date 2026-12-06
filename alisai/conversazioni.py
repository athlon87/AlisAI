"""Conversazioni salvate (stile Claude): elenco, titolo automatico, rinomina, elimina con annulla, compattazione,
cartelle con contesto, ricerca. Tutto in memoria.db e in locale; la memoria a lungo termine (fatti/Mente/Rebrain) non si tocca.

- `conversazioni`: una per persona (Tommaso, Giada…), con titolo, cartella e riassunto (se compattata).
- `cartelle`: per persona, con istruzioni e note fisse che entrano nel prompt SOLO per le conversazioni della cartella.
- `correnti`: la conversazione in cui scrivono app, Telegram e Discord per ogni persona.
- `cronologia` ha in più `conversazione_id` e `compattato` (1 = già riassunto: resta salvato, ma non entra più nel prompt).
"""
from __future__ import annotations

import logging
import re
import sqlite3
import time

log = logging.getLogger("alisai.conversazioni")

TITOLO_VUOTO = "Nuova conversazione"
PAUSA_NUOVA = 4 * 3600      # migrazione: dopo 4 ore di silenzio le righe vecchie diventano un'altra conversazione
ANNULLA_S = 60              # una conversazione eliminata si può ripristinare per questo tempo, poi sparisce davvero
TENIEPPE = 6                # compattando restano intatti gli ultimi messaggi
RX_FIRMA = re.compile(r"^\[([^\]\n]{1,40})\]\s+")

DDL = """
CREATE TABLE IF NOT EXISTS cartelle (id INTEGER PRIMARY KEY, persona TEXT NOT NULL, nome TEXT NOT NULL,
                                     istruzioni TEXT DEFAULT '', note TEXT DEFAULT '', creato REAL);
CREATE TABLE IF NOT EXISTS conversazioni (id INTEGER PRIMARY KEY, persona TEXT NOT NULL, titolo TEXT, titolo_auto INTEGER DEFAULT 1,
                                          creato REAL, aggiornato REAL, canale TEXT DEFAULT '', cartella_id INTEGER,
                                          riassunto TEXT DEFAULT '', risparmio INTEGER DEFAULT 0, eliminata REAL);
CREATE TABLE IF NOT EXISTS correnti (persona TEXT PRIMARY KEY, conv_id INTEGER);
CREATE INDEX IF NOT EXISTS ix_cron_conv ON cronologia(conversazione_id);
CREATE INDEX IF NOT EXISTS ix_conv_persona ON conversazioni(persona, aggiornato);
"""


def prepara(mem) -> None:
    cols = {r[1] for r in mem.db.execute("PRAGMA table_info(cronologia)")}
    for nome, ddl in (("conversazione_id", "INTEGER"), ("compattato", "INTEGER DEFAULT 0")):
        if nome not in cols:
            mem.db.execute(f"ALTER TABLE cronologia ADD COLUMN {nome} {ddl}")
    mem.db.executescript(DDL)
    mem.db.commit()


def persona(mem, chi=None) -> str:
    """Nome della persona (vuoto = l'utente principale)."""
    return (chi or "").strip() or getattr(mem, "proprietario", "") or ""


def tok(testo: str) -> int:
    """Stima grossolana dei token (italiano: ~3,6 caratteri a token)."""
    return int(len(testo or "") / 3.6) + 1


def titolo_da(testo: str) -> str:
    t = RX_FIRMA.sub("", testo or "")
    t = re.sub(r"\s*\[allegati:[^\]]*\]\s*$", "", t)
    t = re.sub(r"\s+", " ", t).strip(" \t\"'«»")
    if len(t) <= 52:
        return t or TITOLO_VUOTO
    corto = t[:52].rsplit(" ", 1)[0] if " " in t[:52] else t[:52]
    return corto.rstrip(" ,;:.-") + "…"


# ------------------------------------------------------------------ migrazione
def migra_vecchie(mem) -> None:
    """Le righe di cronologia senza conversazione si raggruppano per persona (firma «[Nome]» sul messaggio; le risposte
    seguono chi ha chiesto) e a ogni pausa lunga. Prima della prima migrazione si fa una copia del database. Non cancella nulla."""
    with mem.lock:
        n = mem.db.execute("SELECT count(*) FROM cronologia WHERE conversazione_id IS NULL").fetchone()[0]
    if not n:
        return
    try:   # copia di sicurezza una tantum
        import os
        bk = str(mem.path) + ".prima-conversazioni"
        if not os.path.exists(bk):
            with mem.lock:
                dst = sqlite3.connect(bk)
                mem.db.backup(dst)
                dst.close()
    except Exception:  # noqa: BLE001
        log.warning("copia di sicurezza non riuscita", exc_info=True)
    prop = persona(mem)
    with mem.lock:
        righe = mem.db.execute("SELECT id, ruolo, testo, quando, canale FROM cronologia WHERE conversazione_id IS NULL ORDER BY id").fetchall()
        aperte: dict[str, list] = {}     # persona -> [conv_id, ultimo istante]
        assegna: list[tuple] = []
        chi = prop
        for r in righe:
            if r["ruolo"] == "utente":
                m = RX_FIRMA.match(r["testo"] or "")
                chi = m.group(1).strip() if m and m.group(1).strip() != prop else prop
            q = r["quando"] or 0
            a = aperte.get(chi)
            if a is None or q - a[1] > PAUSA_NUOVA:
                cur = mem.db.execute("INSERT INTO conversazioni(persona, titolo, titolo_auto, creato, aggiornato, canale) VALUES(?,?,1,?,?,?)",
                                     (chi, titolo_da(r["testo"]) if r["ruolo"] == "utente" else TITOLO_VUOTO, q, q, r["canale"] or ""))
                a = aperte[chi] = [cur.lastrowid, q]
            elif r["ruolo"] == "utente":
                t = mem.db.execute("SELECT titolo FROM conversazioni WHERE id=?", (a[0],)).fetchone()[0]
                if t == TITOLO_VUOTO:
                    mem.db.execute("UPDATE conversazioni SET titolo=? WHERE id=?", (titolo_da(r["testo"]), a[0]))
            a[1] = q
            assegna.append((a[0], r["id"]))
            mem.db.execute("UPDATE conversazioni SET aggiornato=?, canale=COALESCE(NULLIF(?, ''), canale) WHERE id=?", (q, r["canale"] or "", a[0]))
        mem.db.executemany("UPDATE cronologia SET conversazione_id=? WHERE id=?", assegna)
        for p, (cid, _) in aperte.items():
            mem.db.execute("INSERT OR IGNORE INTO correnti(persona, conv_id) VALUES(?,?)", (p, cid))
        mem.db.commit()
    log.info("conversazioni: %d messaggi vecchi raggruppati in %d conversazioni", len(righe), sum(1 for _ in aperte))


# ------------------------------------------------------------------ corrente / scrittura
def _pulisci(mem) -> None:
    """Elimina davvero le conversazioni cancellate da più di ANNULLA_S secondi (messaggi compresi; i ricordi restano)."""
    mem._q("DELETE FROM conversazioni WHERE aggiornato<? AND eliminata IS NULL AND NOT EXISTS (SELECT 1 FROM cronologia WHERE conversazione_id=conversazioni.id) "
           "AND id NOT IN (SELECT conv_id FROM correnti)", (time.time() - 86400,), True)   # conversazioni vuote dimenticate
    sca = time.time() - ANNULLA_S
    ids = [r[0] for r in mem._q("SELECT id FROM conversazioni WHERE eliminata IS NOT NULL AND eliminata<?", (sca,))]
    for i in ids:
        mem._q("DELETE FROM cronologia WHERE conversazione_id=?", (i,))
        mem._q("DELETE FROM conversazioni WHERE id=?", (i,), True)
        mem._q("DELETE FROM correnti WHERE conv_id=?", (i,), True)


def _crea(mem, pers: str, cartella_id=None, canale="") -> int:
    adesso = time.time()
    return mem._q("INSERT INTO conversazioni(persona, titolo, titolo_auto, creato, aggiornato, canale, cartella_id) VALUES(?,?,1,?,?,?,?)",
                  (pers, TITOLO_VUOTO, adesso, adesso, canale, cartella_id), True)


def corrente(mem, pers: str) -> int:
    r = mem._q("SELECT c.conv_id FROM correnti c JOIN conversazioni v ON v.id=c.conv_id WHERE c.persona=? AND v.persona=? AND v.eliminata IS NULL", (pers, pers))
    if r:
        return r[0][0]
    u = mem._q("SELECT id FROM conversazioni WHERE persona=? AND eliminata IS NULL ORDER BY aggiornato DESC LIMIT 1", (pers,))
    cid = u[0][0] if u else _crea(mem, pers)
    imposta_corrente(mem, pers, cid)
    return cid


def imposta_corrente(mem, pers: str, cid: int) -> None:
    mem._q("INSERT OR REPLACE INTO correnti(persona, conv_id) VALUES(?,?)", (pers, cid), True)


def per_log(mem, ruolo: str, testo: str):
    """Conversazione in cui finisce questa riga. Il messaggio dell'utente la sceglie (e la ricorda per la risposta)."""
    tl = mem.tl
    if ruolo == "utente":
        pers = getattr(tl, "persona", None)
        m = RX_FIRMA.match(testo or "")
        # firma «[Nome]» (ospite Discord, Giada): vale se la richiesta non ha già una persona, o se arriva da Discord
        if m and (pers is None or getattr(tl, "canale", "") == "discord") and m.group(1).strip() != persona(mem):
            pers = m.group(1).strip()
        pers = persona(mem, pers)
        cid = corrente(mem, pers)
        tl.conv, tl.conv_persona = cid, pers
        return cid
    cid = getattr(tl, "conv", None)
    tl.conv = None
    if cid and mem._q("SELECT 1 FROM conversazioni WHERE id=? AND eliminata IS NULL", (cid,)):
        return cid
    return corrente(mem, persona(mem, getattr(tl, "conv_persona", None) or getattr(tl, "persona", None)))


def dopo_log(mem, cid: int, ruolo: str, testo: str) -> None:
    canale = getattr(mem.tl, "canale", "") or ""
    mem._q("UPDATE conversazioni SET aggiornato=?, canale=COALESCE(NULLIF(?, ''), canale) WHERE id=?", (time.time(), canale, cid), True)
    if ruolo == "utente":
        mem._q("UPDATE conversazioni SET titolo=? WHERE id=? AND titolo_auto=1 AND (titolo=? OR titolo IS NULL)", (titolo_da(testo), cid, TITOLO_VUOTO), True)


# ------------------------------------------------------------------ contesto per il prompt
def _conv(mem, pers: str, cid) -> sqlite3.Row | None:
    r = mem._q("SELECT * FROM conversazioni WHERE id=? AND persona=? AND eliminata IS NULL", (int(cid), pers))
    return r[0] if r else None


def contesto(mem, pers: str) -> str:
    c = _conv(mem, pers, corrente(mem, pers))
    if not c:
        return ""
    out = []
    if c["cartella_id"]:
        f = mem._q("SELECT nome, istruzioni, note FROM cartelle WHERE id=? AND persona=?", (c["cartella_id"], pers))
        if f and (f[0]["istruzioni"] or f[0]["note"]):
            out.append(f"CARTELLA «{f[0]['nome']}» (valgono solo in questa conversazione):"
                       + (f"\nIstruzioni: {f[0]['istruzioni'][:2000]}" if f[0]["istruzioni"] else "")
                       + (f"\nNote fisse: {f[0]['note'][:3000]}" if f[0]["note"] else ""))
    if c["riassunto"]:
        out.append("RIASSUNTO DELLA CONVERSAZIONE FINO A QUI (i messaggi più vecchi sono stati compattati):\n" + c["riassunto"])
    return "\n\n".join(out)


def stima_contesto(mem, pers: str, cid: int, max_turns: int = 12) -> dict:
    """Quanto pesa ciò che entra nel prompt di questa conversazione: riassunto + cartella + ultimi messaggi."""
    c = _conv(mem, pers, cid)
    if not c:
        return {"token": 0, "messaggi": 0}
    rows = mem._q("SELECT testo FROM cronologia WHERE conversazione_id=? AND compattato=0 ORDER BY id DESC LIMIT ?", (cid, max_turns * 2))
    tot_non = mem._q("SELECT count(*) FROM cronologia WHERE conversazione_id=? AND compattato=0", (cid,))[0][0]
    fuori = mem._q("SELECT coalesce(sum(length(testo)),0) FROM (SELECT testo FROM cronologia WHERE conversazione_id=? AND compattato=0 ORDER BY id DESC LIMIT -1 OFFSET ?)", (cid, max_turns * 2))[0][0]
    tutto = tok(c["riassunto"]) + sum(tok(r[0]) for r in rows)
    return {"token": tutto, "messaggi": tot_non, "fuori": tot_non > max_turns * 2, "compattabile": tot_non > TENIEPPE + 1,
            "token_fuori": int(fuori / 3.6)}


# ------------------------------------------------------------------ API (tutte per persona)
def elenco(mem, pers: str, max_turns: int = 12) -> dict:
    _pulisci(mem)
    cur = corrente(mem, pers)
    conv = mem._q("""SELECT v.id, v.titolo, v.titolo_auto, v.creato, v.aggiornato, v.canale, v.cartella_id, v.risparmio,
                            (v.riassunto<>'') AS compattata,
                            (SELECT count(*) FROM cronologia WHERE conversazione_id=v.id) AS n
                     FROM conversazioni v WHERE v.persona=? AND v.eliminata IS NULL ORDER BY v.aggiornato DESC LIMIT 500""", (pers,))
    cart = mem._q("SELECT id, nome, istruzioni, note FROM cartelle WHERE persona=? ORDER BY nome COLLATE NOCASE", (pers,))
    return {"corrente": cur, "conversazioni": [{**dict(r), "corrente": r["id"] == cur} for r in conv],
            "cartelle": [dict(r) for r in cart], "contesto": stima_contesto(mem, pers, cur, max_turns)}


def apri(mem, pers: str, cid: int, max_turns: int = 12, limite: int = 600) -> dict:
    c = _conv(mem, pers, cid)
    if not c:
        raise KeyError("conversazione non trovata")
    imposta_corrente(mem, pers, c["id"])
    rows = mem._q("SELECT id, ruolo, testo, quando, canale, compattato FROM cronologia WHERE conversazione_id=? ORDER BY id DESC LIMIT ?", (c["id"], limite))
    msgs = [dict(r, testo=RX_FIRMA.sub("", r["testo"] or "") if r["ruolo"] == "utente" else r["testo"]) for r in reversed(rows)]
    f = None
    if c["cartella_id"]:
        x = mem._q("SELECT id, nome FROM cartelle WHERE id=? AND persona=?", (c["cartella_id"], pers))
        f = dict(x[0]) if x else None
    return {"id": c["id"], "titolo": c["titolo"], "cartella": f, "riassunto": c["riassunto"], "risparmio": c["risparmio"],
            "messaggi": msgs, "contesto": stima_contesto(mem, pers, c["id"], max_turns)}


def nuova(mem, pers: str, cartella_id=None) -> int:
    if cartella_id and not mem._q("SELECT 1 FROM cartelle WHERE id=? AND persona=?", (int(cartella_id), pers)):
        cartella_id = None
    # niente conversazioni vuote a catena: se la corrente è ancora vuota si riusa
    cur = corrente(mem, pers)
    vuota = mem._q("SELECT 1 FROM conversazioni v WHERE v.id=? AND NOT EXISTS (SELECT 1 FROM cronologia WHERE conversazione_id=v.id)", (cur,))
    if vuota:
        mem._q("UPDATE conversazioni SET cartella_id=? WHERE id=?", (cartella_id, cur), True)
        return cur
    cid = _crea(mem, pers, int(cartella_id) if cartella_id else None)
    imposta_corrente(mem, pers, cid)
    return cid


def rinomina(mem, pers: str, cid: int, titolo: str) -> None:
    t = re.sub(r"\s+", " ", titolo or "").strip()[:100]
    if not t or not _conv(mem, pers, cid):
        raise KeyError("conversazione non trovata")
    mem._q("UPDATE conversazioni SET titolo=?, titolo_auto=0 WHERE id=?", (t, int(cid)), True)


def elimina(mem, pers: str, cid: int) -> None:
    """Messa da parte: sparisce dall'elenco e si può ripristinare per ANNULLA_S secondi, poi viene cancellata (solo i messaggi
    di questa conversazione: ricordi, Mente e Rebrain non si toccano)."""
    if not _conv(mem, pers, cid):
        raise KeyError("conversazione non trovata")
    mem._q("UPDATE conversazioni SET eliminata=? WHERE id=?", (time.time(), int(cid)), True)


def ripristina(mem, pers: str, cid: int) -> None:
    r = mem._q("SELECT 1 FROM conversazioni WHERE id=? AND persona=? AND eliminata IS NOT NULL", (int(cid), pers))
    if not r:
        raise KeyError("troppo tardi: la conversazione è già stata cancellata")
    mem._q("UPDATE conversazioni SET eliminata=NULL WHERE id=?", (int(cid),), True)


def sposta(mem, pers: str, cid: int, cartella_id) -> None:
    if not _conv(mem, pers, cid):
        raise KeyError("conversazione non trovata")
    if cartella_id and not mem._q("SELECT 1 FROM cartelle WHERE id=? AND persona=?", (int(cartella_id), pers)):
        raise KeyError("cartella non trovata")
    mem._q("UPDATE conversazioni SET cartella_id=? WHERE id=?", (int(cartella_id) if cartella_id else None, int(cid)), True)


def cartella_salva(mem, pers: str, fid, nome: str, istruzioni: str = "", note: str = "") -> int:
    nome = re.sub(r"\s+", " ", nome or "").strip()[:60]
    if not nome:
        raise ValueError("dai un nome alla cartella")
    istruzioni, note = (istruzioni or "").strip()[:4000], (note or "").strip()[:8000]
    if fid:
        if not mem._q("SELECT 1 FROM cartelle WHERE id=? AND persona=?", (int(fid), pers)):
            raise KeyError("cartella non trovata")
        mem._q("UPDATE cartelle SET nome=?, istruzioni=?, note=? WHERE id=?", (nome, istruzioni, note, int(fid)), True)
        return int(fid)
    return mem._q("INSERT INTO cartelle(persona, nome, istruzioni, note, creato) VALUES(?,?,?,?,?)", (pers, nome, istruzioni, note, time.time()), True)


def cartella_elimina(mem, pers: str, fid: int) -> None:
    """Le conversazioni della cartella NON si cancellano: tornano fuori dalle cartelle."""
    if not mem._q("SELECT 1 FROM cartelle WHERE id=? AND persona=?", (int(fid), pers)):
        raise KeyError("cartella non trovata")
    mem._q("UPDATE conversazioni SET cartella_id=NULL WHERE cartella_id=? AND persona=?", (int(fid), pers), True)
    mem._q("DELETE FROM cartelle WHERE id=?", (int(fid),), True)


def cerca(mem, pers: str, q: str, limite: int = 40) -> list[dict]:
    """Cerca nei titoli e nei messaggi della persona (tutte le parole, in qualunque ordine)."""
    parole = [p for p in re.findall(r"\w+", (q or "").lower()) if len(p) > 1][:6]
    if not parole:
        return []
    cond = " AND ".join("(lower(h.testo) LIKE ? ESCAPE '\\')" for _ in parole)
    args = [f"%{p.replace(chr(92), '').replace('%', '').replace('_', '')}%" for p in parole]
    out: dict[int, dict] = {}
    for r in mem._q(f"""SELECT h.id AS mid, h.testo, h.quando, h.conversazione_id AS cid, v.titolo
                        FROM cronologia h JOIN conversazioni v ON v.id=h.conversazione_id
                        WHERE v.persona=? AND v.eliminata IS NULL AND {cond} ORDER BY h.id DESC LIMIT 300""", (pers, *args)):
        if r["cid"] in out:
            out[r["cid"]]["trovati"] += 1
            continue
        t = RX_FIRMA.sub("", r["testo"] or "")
        i = max(0, t.lower().find(parole[0]) - 40)
        out[r["cid"]] = {"id": r["cid"], "titolo": r["titolo"], "mid": r["mid"], "quando": r["quando"],
                         "brano": ("…" if i else "") + t[i:i + 140].replace("\n", " "), "trovati": 1}
    for r in mem._q("SELECT id, titolo, aggiornato FROM conversazioni WHERE persona=? AND eliminata IS NULL AND " + " AND ".join("lower(titolo) LIKE ?" for _ in parole) + " LIMIT 20",
                    (pers, *args)):
        out.setdefault(r["id"], {"id": r["id"], "titolo": r["titolo"], "mid": 0, "quando": r["aggiornato"], "brano": "", "trovati": 0})
    return sorted(out.values(), key=lambda x: -(x["quando"] or 0))[:limite]


# ------------------------------------------------------------------ compattazione
PROMPT_RIASSUNTO = """Sei AlisAI. Riassumi in italiano, in modo fedele e compatto, una conversazione tra {nome} e te, \
così da poterla continuare senza rileggere i messaggi. Tieni: decisioni prese, fatti e numeri detti, richieste ancora aperte, \
preferenze espresse, nomi e luoghi. Togli saluti e ripetizioni. Non inventare nulla. Massimo {parole} parole, elenco puntato breve. \
Rispondi SOLO con il riassunto."""


def _chiedi(core, system: str, testo: str) -> str:
    from alisai import mente
    b = mente._backend(core)   # SOLO modelli locali del server: la conversazione non esce mai dal computer
    if b is None:
        raise RuntimeError("Nessun modello locale disponibile per riassumere (server Ollama spento?).")
    r = b.chat({"model": b.model, "stream": False, "think": False, "options": {"temperature": 0.2, "num_ctx": 4096},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": testo}]})
    out = (r.get("message", {}).get("content") or "").strip()
    out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
    if not out:
        raise RuntimeError("Il modello non ha prodotto un riassunto.")
    return out


AUTO_MESSAGGI = 40          # compattazione automatica: oltre questi messaggi non ancora compattati...
AUTO_TOKEN = 6000           # ...o oltre questi token stimati (riassunto + messaggi), si compatta da sola
_auto_in_corso: set = set()


def auto_compatta(core, pers: str | None = None) -> None:
    """Dopo ogni risposta: se la conversazione corrente è diventata lunga la compatta in sottofondo (modello locale, niente esce)."""
    if not core.cfg.get_path("conversazioni.auto_compatta", True) in (True, "true", "True", 1):
        return
    mem = core.memory
    pers = persona(mem, pers)
    cid = corrente(mem, pers)
    if cid in _auto_in_corso:
        return
    st = stima_contesto(mem, pers, cid)
    if not st.get("compattabile") or (st.get("messaggi", 0) <= AUTO_MESSAGGI and st.get("token", 0) <= AUTO_TOKEN):
        return
    _auto_in_corso.add(cid)

    def _vai():
        try:
            r = compatta(core, pers, cid)
            log.info("conversazione %s di %s compattata da sola: %d messaggi, %d token risparmiati", cid, pers, r["messaggi"], r["risparmiati"])
        except Exception as e:  # noqa: BLE001
            log.info("compattazione automatica saltata: %s", e)
        finally:
            _auto_in_corso.discard(cid)
    import threading
    threading.Thread(target=_vai, daemon=True, name="auto-compatta").start()


def compatta(core, pers: str, cid: int) -> dict:
    mem = core.memory
    c = _conv(mem, pers, cid)
    if not c:
        raise KeyError("conversazione non trovata")
    righe = mem._q("SELECT id, ruolo, testo FROM cronologia WHERE conversazione_id=? AND compattato=0 ORDER BY id", (c["id"],))
    if len(righe) <= TENIEPPE + 1:
        raise ValueError("La conversazione è ancora corta: non c'è niente da compattare.")
    da_fare = righe[:-TENIEPPE]
    # se il taglio cade tra domanda e risposta, la domanda resta con la sua risposta
    if da_fare and da_fare[-1]["ruolo"] == "utente":
        da_fare = da_fare[:-1]
    if not da_fare:
        raise ValueError("La conversazione è ancora corta: non c'è niente da compattare.")
    nome = pers or core.cfg.get("nome_utente", "l'utente")
    resto = sum(tok(r["testo"]) for r in righe[len(da_fare):])   # i messaggi recenti che restano intatti
    prima = tok(c["riassunto"]) + sum(tok(r["testo"]) for r in da_fare) + resto
    righe_txt = [f"{nome if r['ruolo'] == 'utente' else 'AlisAI'}: {RX_FIRMA.sub('', r['testo'] or '')[:700]}" for r in da_fare]
    riassunto = c["riassunto"] or ""
    pezzo, lung = [], 0
    blocchi = []
    for t in righe_txt:
        if lung + len(t) > 5500 and pezzo:
            blocchi.append("\n".join(pezzo)); pezzo, lung = [], 0
        pezzo.append(t); lung += len(t)
    if pezzo:
        blocchi.append("\n".join(pezzo))
    for b in blocchi:   # a blocchi: ogni giro fonde il riassunto fin qui con i messaggi nuovi
        testo = (f"RIASSUNTO FINORA:\n{riassunto}\n\n" if riassunto else "") + f"NUOVI MESSAGGI:\n{b}"
        riassunto = _chiedi(core, PROMPT_RIASSUNTO.format(nome=nome, parole=220), testo)[:2500]
    ids = [r["id"] for r in da_fare]
    with mem.lock:
        mem.db.executemany("UPDATE cronologia SET compattato=1 WHERE id=?", [(i,) for i in ids])
        dopo = tok(riassunto) + resto
        risp = max(0, prima - dopo)
        mem.db.execute("UPDATE conversazioni SET riassunto=?, risparmio=risparmio+? WHERE id=?", (riassunto, risp, c["id"]))
        mem.db.commit()
    return {"riassunto": riassunto, "prima": prima, "dopo": dopo, "risparmiati": risp, "messaggi": len(ids)}
