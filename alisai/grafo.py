"""Grafo del "cervello" di Alisa (layout Sinapsi): strumenti, competenze, note, ricordi, cartelle e documenti con le loro
connessioni (gerarchia + somiglianza di significato tra i documenti). Serve alla vista a rete dell'app."""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
from pathlib import Path

import numpy as np

log = logging.getLogger("grafo")
_CACHE: dict = {"t": 0, "dati": None}

NOMI_SUITE = {"casa": "Casa", "web": "Web", "unraid": "Server", "pc": "Computer", "memoria": "Memoria", "archivio": "Documenti",
              "servizi": "Account", "apprendimento": "Apprendimento", "rete": "Rete", "core": "Altro"}
PAROLE_VUOTE = set("questo questa questi quelle come sono della delle degli dello nella nelle degli quando perché anche molto alla alle dalla dalle "
                   "tutti tutte ancora dopo prima fare fatto essere stato stata sempre cosa solo ogni altro altra".split())


def _parole(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-zà-ù]{5,}", (t or "").lower()) if w not in PAROLE_VUOTE}


_CACHE_MEM: dict = {"t": 0, "dati": None}


SUITE_ESTERNE = {"m:casa", "m:web", "m:unraid", "m:pc", "m:servizi", "m:rete", "m:sentinelle", "m:disp"}
TIPI_ESTERNI = {"servizio", "sentinella", "flusso", "dispositivo", "scheda"}


def _esterni(nodi: dict, archi) -> None:
    """Segna ciò che raggiunge l'esterno del cervello (servizi, sentinelle, dispositivi, strumenti di casa/web/server…): nella Sinapsi sta fuori dalla sagoma."""
    for n in nodi.values():
        if n["t"] in TIPI_ESTERNI or n["id"] in SUITE_ESTERNE:
            n["e"] = 1
    for a, b in archi:
        for x, y in ((a, b), (b, a)):
            if nodi[x]["t"] == "strumento" and y in SUITE_ESTERNE:
                nodi[x]["e"] = 1


def _tipo_ricordo(r) -> str:
    """I ricordi che formano il carattere e le regole di Alisa sono un tipo a parte nella Sinapsi."""
    try:
        return "carattere" if r["tipo"] in ("carattere", "regola") else "ricordo"
    except Exception:  # noqa: BLE001
        return "ricordo"


def _media_nas(core, nodo, arco, hub_padre: str, tipo: str, id_hub: str, nome_hub: str, pref_m: str, pref_n: str, quante: int = 160) -> int:
    """Ricordi sensoriali del NAS (foto, video, audio): raggruppati per epoca (mese) come nella memoria autobiografica."""
    nas = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("nas")
    if nas is None:
        return 0
    con = nas._db()
    try:
        tot = con.execute("SELECT count(*) FROM f WHERE tipo=?", (tipo,)).fetchone()[0]
        righe = con.execute("SELECT percorso, nome, mtime, size FROM f WHERE tipo=? ORDER BY mtime DESC LIMIT ?", (tipo, quante)).fetchall()
    finally:
        con.close()
    if not righe:
        return 0
    h = nodo(id_hub, nome_hub, "suite")
    arco(hub_padre, h)
    mesi: dict[str, str] = {}
    for perc, nome, mt, sz in righe:
        mese = time.strftime("%Y-%m", time.localtime(mt or 0))
        if mese not in mesi:
            mesi[mese] = nodo(f"{pref_m}:{mese}", mese, "mese")
            arco(h, mesi[mese])
        arco(mesi[mese], nodo(f"{pref_n}:{perc}", nome or tipo, tipo, p=perc, w=mt or 0, kb=int((sz or 0) // 1024)))
    return tot


def _foto(core, nodo, arco, hub_padre: str, quante: int = 250) -> int:
    """Le foto del NAS più recenti (campione): solo nome e data, mai il contenuto. L'anteprima la serve /api/nas/file, che accetta solo cartelle consentite."""
    return _media_nas(core, nodo, arco, hub_padre, "foto", "m:foto", "Foto", "o", "i", quante)


def _doc_nas(core, nodi, nodo, arco, quante: int = 160) -> int:
    """Documenti indicizzati sul NAS che non sono già presenti come nodi dell'archivio vettoriale."""
    nas = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("nas")
    if nas is None:
        return 0
    con = nas._db()
    try:
        tot = con.execute("SELECT count(*) FROM f WHERE tipo='documento'").fetchone()[0]
        righe = con.execute("SELECT percorso, nome, mtime, size FROM f WHERE tipo='documento' ORDER BY mtime DESC LIMIT ?", (quante,)).fetchall()
    finally:
        con.close()
    if not righe:
        return 0
    gia = {n.get("p") for n in nodi.values() if n.get("t") == "documento" and n.get("p")}
    nuovi = [(p, n, m, s) for p, n, m, s in righe if p not in gia]
    if not nuovi:
        return tot
    suite = nodo("m:archivio", "Documenti", "suite")
    arco("r:alisa", suite)
    cart: dict[str, str] = {}
    for perc, nome, mt, sz in nuovi:
        rel = nas.relativo(perc).replace("\\", "/")
        parti = [x for x in rel.split("/")[:-1] if x][:2]
        padre = suite
        for k in range(1, len(parti) + 1):
            chiave = "nas:/" + "/".join(parti[:k])
            if chiave not in cart:
                cart[chiave] = nodo("c:" + chiave, parti[k - 1], "cartella")
                arco(padre, cart[chiave])
            padre = cart[chiave]
        d = nodo(f"dn:{perc}", nome or Path(perc).name, "documento", p=perc, w=mt or 0, kb=int((sz or 0) // 1024))
        arco(padre, d)
    return tot


def _sentinelle(core, nodo, arco):
    """Le sentinelle (meteo, traffico, consegne, mail, calendari…) e i flussi n8n collegati."""
    q = core.sentinelle.quadro() if getattr(core, "sentinelle", None) else None
    if not q:
        return
    h = nodo("m:sentinelle", "Sentinelle", "suite")
    arco("r:alisa", h)
    for f in q["fonti"]:
        arco(h, nodo("z:" + f["id"], f["nome"], "sentinella", x=f"{f['nome']}: {f['esito']}", c=int(bool(f["attiva"]))))
    try:
        from alisai import n8n as ponte
        for nome in ponte.flussi(core.cfg):
            arco(h, nodo("x:" + nome, nome, "flusso", x=f"Flusso n8n: {nome}"))
    except Exception:  # noqa: BLE001
        log.debug("flussi n8n nel grafo", exc_info=True)


VISTE = ("cervello", "second", "ricordi", "memoria", "dati")
_CACHE_CERV: dict = {}
_CACHE_DATI: dict = {}
_CACHE_SB: dict = {}   # una copia per ogni persona che guarda: ognuno vede solo i propri ricordi
CANALI = {"web": "Web", "pc": "Computer", "telegram": "Telegram", "discord": "Discord"}
FONTI = {"utente": "detto da te", "auto": "imparato da sola", "rebrain": "approvato in Rebrain", "discord": "imparato su Discord"}


def _costruttore():
    """(nodi, archi, nodo, arco): i quattro attrezzi per costruire un grafo."""
    nodi: dict[str, dict] = {}
    archi: set[tuple[str, str]] = set()

    def nodo(i, nome, tipo, **extra):
        if i not in nodi:
            nodi[i] = {"id": i, "n": nome[:60], "t": tipo, **extra}
        return i

    def arco(a, b):
        if a != b and a in nodi and b in nodi:
            archi.add((a, b) if a < b else (b, a))
    return nodi, archi, nodo, arco


def _chiudi(nodi, archi, **extra) -> dict:
    _esterni(nodi, archi)
    grado: dict[str, int] = {}
    for a, b in archi:
        grado[a] = grado.get(a, 0) + 1
        grado[b] = grado.get(b, 0) + 1
    for i, n in nodi.items():
        n["g"] = grado.get(i, 0)
    return {"nodi": list(nodi.values()), "archi": [list(a) for a in archi],
            "conteggi": {t: sum(1 for n in nodi.values() if n["t"] == t) for t in {n["t"] for n in nodi.values()}}, **extra}


def _collega_simili(nodi, arco, testi: dict) -> None:
    ids = list(testi)   # ricordi e note con parole in comune sono collegati
    for a in range(len(ids)):
        comuni = sorted(((len(testi[ids[a]] & testi[ids[b]]), b) for b in range(len(ids)) if b != a), reverse=True)[:2]
        for n, b in comuni:
            if n >= 2:
                arco(ids[a], ids[b])


def _proprietario(core, utente: str) -> bool:
    """Il proprietario (chi ha installato AlisAI) vede tutto; gli altri solo ciò che è loro e ciò che è di casa."""
    u = (utente or "").strip().lower()
    return u in ("", (core.cfg.get("nome_utente", "") or "").strip().lower())


def _casa(core) -> set[str]:
    return {str(p).strip().lower() for p in [core.cfg.get("nome_utente", ""), *(core.cfg.get("famiglia", []) or [])] if p}


def _json_dati(nome: str):
    from alisai.config import DATA
    try:
        return json.loads((DATA / nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _dispositivi(core, nodo, arco) -> None:
    disp = core.memory._q("SELECT mac, ip, nome, produttore, alias FROM dispositivi ORDER BY ultimo DESC LIMIT 40")
    if not disp:
        return
    h = nodo("m:disp", "Dispositivi di rete", "suite")
    arco("r:alisa", h)
    for r in disp:
        nome = r["alias"] or r["nome"] or r["produttore"] or r["ip"] or r["mac"]
        arco(h, nodo("v:" + r["mac"], str(nome), "dispositivo", x=f"{nome} · {r['ip'] or ''} · {r['produttore'] or ''}"))


# --------------------------------------------------------------------------------------------- SECOND BRAIN
def _chiave_vista(core, vista: str, utente: str) -> str:
    return vista + ":" + ("*" if _proprietario(core, utente) else (utente or "").strip().lower())


def _costruisci_second(core, forza: bool, utente: str, vista: str = "second") -> dict:
    """«Second brain» (tutta la conoscenza) e «Ricordi» (solo i ricordi, con tipi, persone e fonti)."""
    chiave = _chiave_vista(core, vista, utente)
    c = _CACHE_SB.get(chiave)
    if not forza and c and time.time() - c["t"] < 120:
        return c["dati"]
    nodi, archi, nodo, arco = _costruttore()
    nodo("r:alisa", "Alisa", "router")
    stat, docs_tot = _conoscenza(core, nodi, archi, nodo, arco, utente, solo_ricordi=(vista == "ricordi"))
    out = _chiudi(nodi, archi, documenti=docs_tot, vista=vista, stat=stat)
    _CACHE_SB[chiave] = {"t": time.time(), "dati": out}
    return out


def _conoscenza(core, nodi, archi, nodo, arco, utente: str, solo_ricordi: bool = False) -> tuple[dict, int]:
    """Tutto ciò che Alisa SA: ricordi (per tipo, proprietario e fonte), note, routine, promemoria, conversazioni per canale,
    documenti e foto indicizzati, consultazioni dell'archivio e le persone da cui ha imparato. Ognuno vede i propri ricordi e quelli di casa;
    il proprietario vede quelli di tutti. Note, documenti e archivio sono del proprietario."""
    pro = _proprietario(core, utente)
    mem = core.memory
    nome_pro = core.cfg.get("nome_utente", "") or "Tu"
    chi_guarda = nome_pro if pro else utente.strip()
    casa = _casa(core)
    canon = {str(x).lower(): str(x) for x in [nome_pro, *(core.cfg.get("famiglia", []) or [])] if x}   # nome «ufficiale» dei membri di casa
    chiave = (utente or "").strip().lower()   # chi guarda (solo per i non proprietari)
    nodo("r:alisa", "Alisa", "router")
    stat: dict = {}

    def hub(i, nome, padre="r:alisa"):
        nodo(i, nome, "suite")
        arco(padre, i)
        return i

    testi: dict[str, set[str]] = {}
    persone: dict[str, dict] = {}   # nome -> {tipi: {tipo: n}, n, ospite}

    def persona(nome):
        return persone.setdefault(nome, {"n": 0, "tipi": {}, "ospite": nome.lower() not in casa and nome != "Casa"})

    try:
        nel = mem.sempre_nel_prompt(chi_guarda)
        if pro:
            fatti = mem._q("SELECT id, testo, tipo, fonte, chi FROM fatti WHERE attivo=1 ORDER BY id DESC LIMIT 500")
        else:
            fatti = mem._q("SELECT id, testo, tipo, fonte, chi FROM fatti WHERE attivo=1 AND (chi='' OR lower(chi)=?) ORDER BY id DESC LIMIT 500", (chiave,))
        h = hub("m:ricordi", "Ricordi")
        h_car = None
        for r in fatti:
            tipo = r["tipo"] or "fatto"
            chi = (r["chi"] or "").strip() or "Casa"
            chi = canon.get(chi.lower(), chi)
            fonte = r["fonte"] if r["fonte"] in ("utente", "auto", "rebrain") else "utente"
            if chi != "Casa" and chi.lower() not in casa and fonte != "rebrain":
                fonte = "discord"
            if tipo in ("carattere", "regola"):
                h_car = h_car or hub("m:carattere", "Carattere e regole")
                padre_t = h_car
            else:
                padre_t = h
            th = hub(f"t:{tipo}", __import__("alisai.memory", fromlist=["ETICHETTE"]).ETICHETTE.get(tipo, tipo.capitalize()), padre_t)
            i = nodo(f"f:{r['id']}", r["testo"][:48], _tipo_ricordo(r), c=int(r["id"] in nel), x=r["testo"][:240], k=tipo, a=int(fonte != "utente"), o=chi, f=fonte)
            arco(th, i)
            p = persona(chi)
            p["n"] += 1
            p["tipi"][tipo] = p["tipi"].get(tipo, 0) + 1
            testi[i] = _parole(r["testo"])
        try:
            from alisai import modi
            st_m = modi.stato(chi_guarda, core.cfg)
            att = next((m for m in st_m.get("modi", []) if m.get("id") == st_m.get("attivo")), None)
            if att:
                h_car = h_car or hub("m:carattere", "Carattere e regole")
                th_c = hub("t:carattere", "Carattere", h_car)
                arco(th_c, nodo("f:modo_attivo", f"Modo: {att.get('nome', 'Alisa')}", "carattere", c=1,
                                x=f"Modo di comportamento attivo ({att.get('nome', '')}): {att.get('descrizione', '')}\n\n{att.get('prompt', '')}"[:320],
                                k="carattere", a=0, o=chi_guarda, f="utente"))
        except Exception:  # noqa: BLE001
            pass
        if pro:   # le regole che la Palestra ha provato e tu hai approvato sono parte del carattere (sempre nel prompt)
            try:
                from alisai import palestra
                for r in palestra.carica().get("regole", []):
                    h_car = h_car or hub("m:carattere", "Carattere e regole")
                    th_r = hub("t:regola_imparata", "Regole imparate (Palestra)", h_car)
                    arco(th_r, nodo(f"f:pal{r['id']}", r["testo"][:48], "carattere", c=1, x=f"{r['testo']}\n\nProvata dalla Palestra (prove {r.get('prima', '?')} → {r.get('dopo', '?')}) e approvata da te.",
                                    k="regola", a=1, o=nome_pro, f="palestra"))
            except Exception:  # noqa: BLE001
                log.debug("regole della Palestra nel grafo", exc_info=True)
        stat["ricordi"], stat["nel_prompt"] = len(fatti), len([r for r in fatti if r["id"] in nel])
        if pro and not solo_ricordi:
            note = mem._q("SELECT id, titolo, testo FROM note ORDER BY id DESC LIMIT 300")
            h = hub("m:note", "Note")
            for r in note:
                i = nodo(f"n:{r['id']}", r["titolo"] or "nota", "nota", o=nome_pro)
                arco(h, i)
                testi[i] = _parole((r["titolo"] or "") + " " + (r["testo"] or ""))
            stat["note"] = len(note)
            routine = mem.routines()
            h = hub("m:routine", "Routine")
            for r in routine:
                arco(h, nodo("k:rt" + r["frase"], r["frase"], "competenza", x=r["istruzioni"][:240], o=nome_pro))
            stat["routine"] = len(routine)
            prom = mem.pending_reminders()
            if prom:
                h = hub("m:prom", "Promemoria")
                for r in prom:
                    arco(h, nodo(f"p:{r['id']}", r["testo"], "promemoria", x=r["testo"][:240], o=nome_pro))
            stat["promemoria"] = len(prom)
        if pro and not solo_ricordi:
            try:
                _wiki_e_notte(core, nodi, arco, nodo, hub, testi, nome_pro, stat)
            except Exception:  # noqa: BLE001
                log.warning("second brain: wiki e notte", exc_info=True)
        # conversazioni, per canale: ognuno vede le proprie (i messaggi delle altre persone hanno il prefisso [Nome])
        righe = [] if solo_ricordi else mem._q("SELECT id, testo, canale FROM cronologia WHERE ruolo='utente' ORDER BY id DESC LIMIT 800")
        per_canale: dict[str, list] = {}
        tot_conv = 0
        for r in righe:
            m = re.match(r"\[([^\]]{1,40})\]\s*(.*)", r["testo"] or "", re.S)
            chi, testo = (m.group(1), m.group(2)) if m else (nome_pro, r["testo"] or "")
            if (r["canale"] or "") == "chiamata_ia":
                chi = "Altra IA"
            if not pro and chi.lower() != chiave:
                continue
            tot_conv += 1
            canale = (r["canale"] or "web").lower()
            lista = per_canale.setdefault(canale, [])
            if len(lista) < 40:
                lista.append((r["id"], chi, testo))
        if per_canale:
            h = hub("m:cron", "Conversazioni")
            for canale, lista in per_canale.items():
                ch = hub(f"ch:{canale}", "Chiamate con un'altra IA" if canale == "chiamata_ia" else CANALI.get(canale, canale.capitalize()), h)
                for rid, chi, testo in lista:
                    arco(ch, nodo(f"h:{rid}", testo, "cronologia", x=testo[:240], o=chi, ch=canale))
        stat["conversazioni"] = tot_conv if not pro else mem._q("SELECT count(*) c FROM cronologia")[0]["c"]
        stat["canali"] = {k: len(v) for k, v in per_canale.items()}
        _collega_simili(nodi, arco, testi)
    except Exception:  # noqa: BLE001
        log.warning("second brain: memoria", exc_info=True)
    # --- le persone da cui Alisa ha imparato (Tommaso, Giada, ospiti di Discord): ognuna con i suoi ricordi
    try:
        for p in casa:
            if pro or p == chiave:
                persona(next((x for x in [nome_pro, *(core.cfg.get("famiglia", []) or [])] if str(x).lower() == p), p.capitalize()))
        if pro:
            for nome in (_json_dati("ospiti.json") or {}):
                persona(str(nome)[:40])
        voce = _json_dati("voce_profilo.json") if pro else None
        ospiti = (_json_dati("ospiti.json") or {}) if pro else {}
        h = hub("m:persone", "Persone")
        for nome, p in persone.items():
            if not pro and nome.lower() != chiave and nome != "Casa":
                continue
            righe_x = [("Ospite su Discord: " if p["ospite"] else "") + f"{p['n']} ricordi" +
                       (" (" + ", ".join(f"{n} {t}" for t, n in sorted(p["tipi"].items(), key=lambda kv: -kv[1])) + ")" if p["tipi"] else "")]
            if p["ospite"] and nome in ospiti:
                righe_x.append(f"Ha parlato con Alisa {ospiti[nome].get('n', 0)} volte (le frasi restano nel file degli ospiti, non qui).")
            if voce and nome.lower() == nome_pro.lower() and voce.get("n"):
                righe_x.append(f"Voce imparata da {voce['n']} frasi: circa {voce.get('ritmo', 0):.1f} parole al secondo, {voce.get('db', 0):.0f} dB"
                               + (f", tono {voce['f0']:.0f} Hz" if voce.get("f0") else "") + " (solo medie: l'audio non viene salvato).")
            if nome == "Casa":
                righe_x = [f"Ricordi di casa, validi per tutti: {p['n']}"]
            pn = nodo(f"u:{nome}", nome, "persona", x="\n".join(righe_x), o=nome, g0=p["n"])
            arco(h, pn)
            for i, n in list(nodi.items()):
                if n["t"] in ("ricordo", "carattere") and n.get("o") == nome:
                    arco(pn, i)
        stat["persone"] = len([n for n in nodi.values() if n["t"] == "persona"])
    except Exception:  # noqa: BLE001
        log.warning("second brain: persone", exc_info=True)
    docs_tot = 0
    if pro and not solo_ricordi:
        try:
            stat["foto"] = _foto(core, nodo, arco, "r:alisa", 150)
            stat["video"] = _media_nas(core, nodo, arco, "r:alisa", "video", "m:video", "Video", "mv", "vid", 100)
            stat["audio"] = _media_nas(core, nodo, arco, "r:alisa", "audio", "m:audio", "Audio", "ma", "aud", 120)
            for n in nodi.values():
                if n["t"] in ("foto", "video", "audio", "mese"):
                    n["o"] = nome_pro
        except Exception:  # noqa: BLE001
            log.debug("media del NAS nel grafo", exc_info=True)
        try:
            nas = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("nas")
            if nas is not None:
                con = nas._db()
                try:
                    stat["nas"] = dict(con.execute("SELECT tipo, count(*) FROM f GROUP BY tipo").fetchall())
                finally:
                    con.close()
        except Exception:  # noqa: BLE001
            log.debug("nas nel grafo", exc_info=True)
        try:
            arch = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("archivio")
            if arch is not None:
                con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True)
                try:
                    cons = con.execute("select id, quando, domanda, file_ids from consultazioni order by id desc limit 300").fetchall()
                    stat["pezzi"] = con.execute("select count(*) from pezzi").fetchone()[0]
                except sqlite3.Error:
                    cons = []
                finally:
                    con.close()
                uso: dict[int, int] = {}
                for _i, _t, _d, fi in cons:
                    for f in filter(None, fi.split(",")):
                        uso[int(f)] = uso.get(int(f), 0) + 1
                recenti = cons[:40]
                extra = {int(f) for _i, _t, _d, fi in recenti for f in filter(None, fi.split(","))}
                docs_tot = _documenti(arch, core, nodi, archi, nodo, arco, extra_ids=extra, uso=uso)
                stat["documenti"], stat["consultazioni"] = docs_tot, len(cons)
                if recenti:
                    h = hub("m:cons", "Consultazioni recenti")
                    for cid, quando, dom, fi in recenti:
                        q = nodo(f"q:{cid}", dom, "consultazione", x=dom, w=quando, o=nome_pro)
                        arco(h, q)
                        for f in filter(None, fi.split(",")):
                            arco(q, f"d:{f}")
            docs_nas = _doc_nas(core, nodi, nodo, arco, 120)
            if docs_nas > docs_tot:
                docs_tot = docs_nas
                stat["documenti"] = docs_tot
            for n in nodi.values():
                if n["t"] in ("documento", "cartella"):
                    n["o"] = nome_pro
        except Exception:  # noqa: BLE001
            log.warning("archivio nel grafo", exc_info=True)
    return stat, docs_tot


def _wiki_e_notte(core, nodi, arco, nodo, hub, testi: dict, nome_pro: str, stat: dict) -> None:
    """La Wiki (articoli per argomento, con i loro [[collegamenti]]), la Palestra (punteggio e prove nate dagli errori corretti) e i tre lavori notturni."""
    from alisai import palestra, wiki
    pagine = wiki.elenco()
    if pagine:
        h = hub("m:wiki", "Wiki (second brain)")
        idx: dict[str, str] = {}
        for arg in sorted({x["argomento"] for x in pagine}):
            hub(f"w:t:{arg}", arg.replace("-", " ").capitalize(), h)
        for x in pagine:
            nid = f"w:{x['argomento']}/{x['stem']}"
            idx.setdefault(x["stem"], nid)
            arco(f"w:t:{x['argomento']}", nodo(nid, x["titolo"], "wiki", x=(x["in_breve"] or x["titolo"])[:240], k=x["argomento"], o=nome_pro, rel=x["rel"], w=x["agg"]))
            testi[nid] = _parole(f"{x['titolo']} {x['in_breve']} {' '.join(x['tag'])}")
        for x in pagine:   # i [[wikilink]] veri tra gli articoli
            for l in set(x["link"]):
                if l in idx and idx[l] != f"w:{x['argomento']}/{x['stem']}":
                    arco(f"w:{x['argomento']}/{x['stem']}", idx[l])
        stat["wiki"] = len(pagine)
    d = palestra.carica()
    h = hub("m:notte", "La notte di Alisa")
    ult = d["corse"][-1] if d["corse"] else None
    if ult:
        quando = time.strftime("%d/%m %H:%M", time.localtime(ult["t"]))
        pal = nodo("p:palestra", f"Palestra: {ult['passate']}/{ult['totale']} prove", "processo",
                   x=f"Ultime prove ({quando}): {ult['passate']} su {ult['totale']} superate.\n" + "\n".join(f"{k}: {v[0]}/{v[1]}" for k, v in (ult.get("per_categoria") or {}).items() if v[1])
                   + ("\nDa sistemare: " + ", ".join(str(f["id"] if isinstance(f, dict) else f) for f in (ult.get("falliti") or [])[:8]) if ult.get("falliti") else ""), o=nome_pro)
        arco(h, pal)
        arco(pal, "m:carattere") if "m:carattere" in nodi else None
        for a in d.get("appresi", [])[:20]:   # errori che hai corretto: ognuno è una prova che non deve più fallire
            arco(pal, nodo(f"p:{a['id']}", "Errore corretto: " + a["q"][:34], "prova", x=f"Domanda: «{a['q']}»\nNon deve più contenere: {', '.join(a['evita'])}\nDopo la tua correzione: «{a.get('correzione', '')}»", o=nome_pro, w=a["t"]))
        stat["prove"] = ult["totale"]
    attesa = [p for p in d["proposte"] if p["stato"] == "nuova"]
    if attesa:
        arco(h, nodo("p:prop_palestra", f"{len(attesa)} regole da approvare", "prova", x="Regole proposte dalla Palestra che migliorano il punteggio senza peggiorare nulla: le approvi dal rapporto del mattino o da Impostazioni → Palestra.", o=nome_pro))
    try:
        from alisai import rebrain
        rb = rebrain.get(core)
        s30 = [p for p in rb.d["proposte"] if time.time() - p.get("quando", p.get("creata", 0)) < 30 * 86400]
        applicate = sum(1 for p in s30 if p["stato"] == "applicata")
        in_att = sum(1 for p in rb.d["proposte"] if p["stato"] == "nuova")
        r = nodo("p:rebrain", f"Rebrain: {applicate} applicate", "processo", x=f"Ultimi 30 giorni: {applicate} proposte applicate, {sum(1 for p in s30 if p['stato'] == 'rifiutata')} rifiutate, {in_att} in attesa.\nUnisce i doppioni, corregge i ricordi smentiti dai fatti e prova le regole di tono con la Palestra.", o=nome_pro)
        arco(h, r)
        arco(r, "m:ricordi")
    except Exception:  # noqa: BLE001
        log.debug("rebrain nel grafo", exc_info=True)
    attesa_w = wiki.stato()["in_attesa"]
    w = nodo("p:wiki", "Wiki: appunti in ordine", "processo", x=f"{len(pagine)} articoli. {attesa_w} appunti in attesa di essere ordinati. Ogni notte (e quando glielo chiedi) li trasforma in articoli con punti chiave, collegamenti e indici.", o=nome_pro)
    arco(h, w)
    arco(w, "m:wiki") if "m:wiki" in nodi else None


# --------------------------------------------------------------------------------------------- MEMORIA & DB
DESCR = {
    "fatti": "I ricordi di Alisa (tipo, fonte, proprietario). Quelli di carattere, regole, profilo, persone, preferenze e obiettivi sono sempre nel prompt; gli altri solo se pertinenti.",
    "note": "Le note salvate.", "promemoria": "I promemoria, con data e ora.", "routine": "Le routine insegnate: frase e istruzioni.",
    "cronologia": "Ogni messaggio scambiato, col canale (web, Telegram, Discord). Gli ultimi entrano nel prompt come contesto.",
    "dispositivi": "I dispositivi visti in rete.", "file": "I documenti indicizzati: percorso, pagine, errori.",
    "pezzi": "I brani dei documenti con il loro vettore di significato: la ricerca per significato legge da qui.",
    "consultazioni": "Le ricerche fatte da Alisa nell'archivio e i file che ha usato.",
    "f": "L'indice dei file del NAS: solo nome, cartella, data e tipo (non guarda dentro le foto).", "d": "L'elenco delle cartelle del NAS.",
}
FILE_STATO = (("ospiti.json", "Ospiti di Discord", "Per ogni ospite: quante volte ha parlato e poche frasi generali, per rispondergli meglio."),
              ("voce_profilo.json", "Profilo della voce", "Medie di ritmo, volume e tono della voce del proprietario. Niente audio."),
              ("rebrain.json", "Proposte di Rebrain", "Ricordi e regole proposti dalla sessione di auto-miglioramento, in attesa di approvazione."),
              ("sentinelle.json", "Stato delle sentinelle", "Cosa è già stato segnalato (per non ripetere gli avvisi)."))


def _tabelle(con) -> list[tuple[str, int]]:
    out = []
    for (nome,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 30").fetchall():
        try:
            out.append((nome, con.execute(f'SELECT count(*) FROM "{nome}"').fetchone()[0]))
        except sqlite3.Error:
            out.append((nome, 0))
    return out


def _mb(path) -> str:
    try:
        b = Path(path).stat().st_size
    except OSError:
        return "?"
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} KB"


def _costruisci_db(core, forza: bool) -> dict:
    """Vista «Memoria & DB»: la parte tecnica dell'archiviazione. Database, tabelle, quante righe e quanto spazio, chi scrive e chi legge.
    Mai il contenuto: quello sta nel SECOND BRAIN."""
    if not forza and _CACHE_MEM["dati"] and time.time() - _CACHE_MEM["t"] < 120:
        return _CACHE_MEM["dati"]
    nodi, archi, nodo, arco = _costruttore()
    nodo("r:alisa", "Alisa", "router")
    stat: dict = {"tabelle": 0, "righe": 0}
    reg = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context
    h = nodo("m:db", "Database", "suite")
    arco("r:alisa", h)

    def database(i, nome, path, tabelle, ruolo):
        b = nodo("b:" + i, nome, "db", x=f"{ruolo}\nFile: {Path(path).name} · {_mb(path)}", w=0)
        arco(h, b)
        for t, righe in tabelle:
            tid = nodo(f"a:{i}.{t}", f"{t} · {righe}", "tabella", x=f"{DESCR.get(t, 'Tabella di ' + nome)}\n{righe} righe · database {nome}")
            arco(b, tid)
            stat["tabelle"] += 1
            stat["righe"] += righe
        return b
    try:
        mem = core.memory
        path = mem._q("PRAGMA database_list")[0]["file"]
        tab = [(r["name"], mem._q(f'SELECT count(*) c FROM "{r["name"]}"')[0]["c"]) for r in
               mem._q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        database("memoria", "memoria.db", path, tab, "La memoria: ricordi, note, promemoria, routine, conversazioni, dispositivi.")
    except Exception:  # noqa: BLE001
        log.warning("db memoria", exc_info=True)
    try:
        arch = reg.get("archivio")
        if arch is not None:
            con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True)
            try:
                database("archivio", "archivio.db", arch.db_path, _tabelle(con), "I documenti che Alisa può leggere e le sue ricerche.")
            finally:
                con.close()
    except Exception:  # noqa: BLE001
        log.warning("db archivio", exc_info=True)
    try:
        nas = reg.get("nas")
        if nas is not None:
            con = nas._db()
            try:
                tabs = _tabelle(con)
                tipi = dict(con.execute("SELECT tipo, count(*) FROM f GROUP BY tipo").fetchall())
            finally:
                con.close()
            b = database("nas", "nas.db", nas.db_path, tabs, "L'indice del NAS (foto, documenti, video, cartelle): aggiornato ogni 12 ore.")
            nodi[b]["x"] += "\n" + ", ".join(f"{n} {t}" for t, n in sorted(tipi.items(), key=lambda kv: -kv[1]))
    except Exception:  # noqa: BLE001
        log.warning("db nas", exc_info=True)
    # file di stato fuori dai database
    from alisai.config import DATA
    h2 = None
    for fn, nome, ruolo in FILE_STATO:
        p = DATA / fn
        if p.exists():
            h2 = h2 or nodo("m:json", "File di stato", "suite")
            arco("r:alisa", h2)
            arco(h2, nodo("b:" + fn, nome, "db", x=f"{ruolo}\nFile: {fn} · {_mb(p)}"))
    # chi legge e chi scrive
    legge = [("p:prompt", "Il prompt di Alisa", "A ogni risposta entrano: carattere, regole, profilo, persone, preferenze e obiettivi (sempre), poi i ricordi pertinenti alla domanda e gli ultimi messaggi.", ["a:memoria.fatti", "a:memoria.cronologia"]),
             ("p:ricerca", "Ricerca nell'archivio", "Quando chiedi di un documento Alisa cerca per significato nei brani e annota la ricerca.", ["a:archivio.pezzi", "a:archivio.file", "a:archivio.consultazioni"]),
             ("p:file", "Ricerca file a parole", "«Mandami il curriculum»: cerca per nome e cartella nell'indice del NAS.", ["a:nas.f", "a:nas.d"])]
    scrive = [("w:chat", "Chat (web, Telegram, Discord)", "Ogni scambio finisce nella cronologia con il suo canale.", ["a:memoria.cronologia"]),
              ("w:mente", "Mente (apprendimento)", "Deduce ricordi da ciò che dici, in locale; quelli sensibili vengono scartati.", ["a:memoria.fatti"]),
              ("w:rebrain", "Rebrain", "Propone ricordi e regole; entrano solo se approvati (o sotto la soglia scelta).", ["a:memoria.fatti", "b:rebrain.json"]),
              ("w:discord", "Discord", "Impara dalla voce del proprietario e dagli ospiti (ricordi col loro nome).", ["a:memoria.fatti", "b:ospiti.json", "b:voce_profilo.json"]),
              ("w:nas", "Indicizzatore del NAS", "Rilegge il NAS ogni 12 ore.", ["a:nas.f", "a:nas.d"]),
              ("w:arch", "Indicizzatore dei documenti", "Legge i documenti nuovi e ne calcola il significato.", ["a:archivio.file", "a:archivio.pezzi"]),
              ("w:sent", "Sentinelle", "Ricordano cosa hanno già segnalato.", ["b:sentinelle.json"])]
    hl = nodo("m:legge", "Chi legge", "suite")
    arco("r:alisa", hl)
    for i, nome, x, da in legge:
        if any(d in nodi for d in da):
            arco(hl, nodo(i, nome, "processo", x=x))
            for d in da:
                arco(i, d)
    hs = nodo("m:scrive", "Chi scrive", "suite")
    arco("r:alisa", hs)
    for i, nome, x, a in scrive:
        if any(d in nodi for d in a):
            arco(hs, nodo(i, nome, "processo", x=x))
            for d in a:
                arco(i, d)
    out = _chiudi(nodi, archi, documenti=0, vista="memoria", stat=stat)
    _CACHE_MEM.update(t=time.time(), dati=out)
    return out


# --------------------------------------------------------------------------------------------- CERVELLO
# --------------------------------------------------------------------------------------------- DATI
TIPI_DATI = {"foto": "Foto", "documento": "Documenti", "video": "Video", "audio": "Audio", "altro": "Altro"}
MESI_MAX = 18      # mesi mostrati per tipo (i più recenti); il resto finisce in «Prima»
CARTELLE_MAX = 12  # cartelle di primo livello mostrate per fonte; il resto in «Altre cartelle»


def _tipo_ext(percorso: str) -> str:
    from alisai.nas import TIPI
    e = Path(str(percorso).replace("\\", "/")).suffix.lower()
    return next((t for t, es in TIPI.items() if e in es), "altro")


def _aggrega(righe, rel) -> dict:
    """Conta (percorso, tipo, mtime) per tipo, mese, cartella di primo livello e riservati. Nessun nome esce da qui se non nelle chiavi delle cartelle."""
    from alisai.privacy import file_riservato
    tot: dict[str, int] = {}
    mesi: dict[str, dict[str, int]] = {}
    cart: dict[str, dict[str, int]] = {}
    riserv = 0
    for perc, tipo, mt in righe:
        tipo = tipo if tipo in TIPI_DATI else "altro"
        tot[tipo] = tot.get(tipo, 0) + 1
        if mt:
            m = time.strftime("%Y-%m", time.localtime(mt))
            mesi.setdefault(tipo, {})[m] = mesi.setdefault(tipo, {}).get(m, 0) + 1
        r = str(rel(perc) or "").replace("\\", "/").strip("/")
        c = r.split("/", 1)[0] if "/" in r else ""
        cart.setdefault(c, {})[tipo] = cart.setdefault(c, {}).get(tipo, 0) + 1
        if file_riservato(r):
            riserv += 1
    return {"tot": tot, "mesi": mesi, "cart": cart, "riserv": riserv}


def _nodi_fonte(nodo, arco, sid: str, nome: str, agg: dict, nomi: bool, prefisso_tipo: str = "", extra_cart: dict | None = None) -> None:
    """Hub della fonte → nodi per tipo (conteggio vero) → mesi; cartelle di primo livello (le più grandi, il resto raggruppato). Etichette anonime."""
    from alisai.privacy import file_riservato
    totale = sum(agg["tot"].values())
    if not totale:
        return
    h = nodo(f"m:{sid}", f"{nome} · {totale}", "suite", x=f"{nome}: {totale} file")
    arco("r:dati", h)
    for tipo, n in sorted(agg["tot"].items(), key=lambda kv: -kv[1]):
        et = TIPI_DATI[tipo]
        tn = nodo(f"{sid}:t:{tipo}", f"{prefisso_tipo}{et} · {n}", tipo, x=f"{et}: {n} file", k=n)
        arco(h, tn)
        mesi = sorted(agg["mesi"].get(tipo, {}).items(), reverse=True)
        resto = sum(n2 for _, n2 in mesi[MESI_MAX:])
        for m, n2 in mesi[:MESI_MAX]:
            arco(tn, nodo(f"{sid}:m:{tipo}:{m}", f"{et} {m} · {n2}", tipo, x=f"{et} di {m}: {n2} file", k=n2, m=1))
        if resto:
            arco(tn, nodo(f"{sid}:m:{tipo}:prima", f"{et} · prima · {resto}", tipo, x=f"{et} più vecchi: {resto} file", k=resto, m=1))
    cart = sorted(((sum(v.values()), c, v) for c, v in agg["cart"].items()), key=lambda r: (-r[0], r[1]))
    visibili, altre = cart[:CARTELLE_MAX], cart[CARTELLE_MAX:]
    for i, (n, c, v) in enumerate(visibili, 1):
        dettagli = " · ".join(f"{TIPI_DATI[t]} {k}" for t, k in sorted(v.items(), key=lambda kv: -kv[1]))
        if (extra_cart or {}).get(c):
            lab = extra_cart[c]
        elif nomi and c and not file_riservato(c):
            lab = c
        else:
            lab = f"Cartella {i}" if c else "Cartella principale"
        arco(h, nodo(f"{sid}:c:{i}", f"{lab} · {n}", "cartella", x=f"{n} file · {dettagli}", k=n, **({"cart": c} if lab == c else {})))
    if altre:
        n = sum(r[0] for r in altre)
        arco(h, nodo(f"{sid}:c:altre", f"Altre cartelle · {n}", "cartella", x=f"{len(altre)} cartelle, {n} file", k=n))
    if agg["riserv"]:
        arco(h, nodo(f"{sid}:riservati", f"Riservati · {agg['riserv']}", "suite", x=f"{agg['riserv']} file dal nome riservato: solo contati, mai nominati", k=agg["riserv"]))


def _costruisci_dati(core, forza: bool, utente: str, nomi: bool = False) -> dict:
    """Vista «dati»: solo i dati (NAS e archivio) raggruppati per fonte e tipo, con etichette anonime e conteggi veri.
    Mai memoria personale (ricordi, note, conversazioni, routine). Le fonti sono quelle configurate; i dati sono del proprietario."""
    pro = _proprietario(core, utente)
    nomi = bool(nomi and pro)   # i nomi delle cartelle li vede solo il proprietario, e solo se li chiede
    chiave = ("*" if pro else (utente or "").strip().lower()) + (":nomi" if nomi else "")
    c = _CACHE_DATI.get(chiave)
    if not forza and c and time.time() - c["t"] < 120:
        return c["dati"]
    nodi, archi, nodo, arco = _costruttore()
    nodo("r:dati", "Dati", "router")
    stat: dict = {}
    reg = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context
    if pro:
        nas = reg.get("nas")
        if nas is not None and any(str(r).strip() for r in (nas.radici or [])):
            try:
                con = nas._db()
                try:
                    righe = con.execute("SELECT percorso, tipo, mtime FROM f").fetchall()
                finally:
                    con.close()
                agg = _aggrega(righe, nas.relativo)
                _nodi_fonte(nodo, arco, "nas", "NAS", agg, nomi, "NAS · ")
                stat["nas"] = agg["tot"]
            except Exception:  # noqa: BLE001
                log.warning("dati: nas", exc_info=True)
        arch = reg.get("archivio")
        cartelle = [str(x).rstrip("/\\") for x in (core.cfg.get_path("archivio.cartelle", []) or []) if str(x).strip()]
        if arch is not None and cartelle:
            try:
                con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True)
                try:
                    righe = con.execute("SELECT percorso, mtime FROM file WHERE errore IS NULL OR errore=''").fetchall()
                finally:
                    con.close()
                norm_c = [x.replace("\\", "/").rstrip("/") for x in cartelle]

                def rel(p):
                    q = str(p).replace("\\", "/")
                    for i, b in enumerate(norm_c):
                        if q == b or q.startswith(b + "/"):
                            return f"{i}/" + q[len(b):].lstrip("/")
                    return "caricati/" + Path(q).name   # fuori dalle cartelle configurate: file caricati
                agg = _aggrega(((p, _tipo_ext(p), m) for p, m in righe), rel)
                # le cartelle dell'archivio sono quelle configurate: «Cartella N» col loro numero, «Caricati» a parte
                nomi_c = {k: ("Caricati" if k == "caricati" else f"Cartella {int(k) + 1}") for k in agg["cart"] if k == "caricati" or k.isdigit()}
                _nodi_fonte(nodo, arco, "arch", "Archivio", agg, False, "", extra_cart=nomi_c)
                stat["archivio"] = agg["tot"]
            except Exception:  # noqa: BLE001
                log.warning("dati: archivio", exc_info=True)
        nome_pro = (core.cfg.get("nome_utente", "") or "").strip()
        for n in nodi.values():
            if n["t"] != "router":
                n["o"] = nome_pro
    out = _chiudi(nodi, archi, documenti=sum((stat.get("archivio") or {}).values()), vista="dati", stat=stat, nomi=nomi)
    _CACHE_DATI[chiave] = {"t": time.time(), "dati": out}
    return out


def costruisci(core, forza: bool = False, vista: str = "cervello", utente: str = "", nomi: bool = False) -> dict:
    """Cinque viste: «cervello» (TUTTO: macchina + conoscenza), «second» (solo ciò che sa), «ricordi» (solo i ricordi), «memoria» (database e tabelle),
    «dati» (solo i dati per fonte e tipo, anonimi)."""
    if vista == "dati":
        return _costruisci_dati(core, forza, utente, nomi)
    if vista in ("second", "ricordi"):
        return _costruisci_second(core, forza, utente, vista)
    if vista == "memoria":
        return _costruisci_db(core, forza)
    chiave = _chiave_vista(core, "cervello", utente)
    c = _CACHE_CERV.get(chiave)
    if not forza and c and time.time() - c["t"] < 120:
        return c["dati"]
    nodi, archi, nodo, arco = _costruttore()
    nodo("r:alisa", "Alisa", "router")
    # --- strumenti raggruppati per suite
    from alisai.tools import REGISTRY
    for t in REGISTRY.tools.values():
        mod = getattr(t.func, "__module__", "").rsplit(".", 1)[-1]
        if t.source.startswith("skill:"):
            k = nodo("k:" + t.source[6:], t.source[6:].replace("_", " "), "competenza")
            arco("r:alisa", k)
            continue
        if t.source.startswith("agent:"):
            mod = "pc"
        s = nodo("m:" + mod, NOMI_SUITE.get(mod, mod.capitalize()), "suite")
        arco("r:alisa", s)
        arco(s, nodo("s:" + t.name, t.name.replace("_", " "), "strumento"))
    # --- competenze apprese (skill nella cartella skills); le routine insegnate arrivano con la conoscenza
    try:
        from alisai.config import SKILLS
        for f in SKILLS.glob("*.py"):
            if not f.name.startswith("_"):
                arco("r:alisa", nodo("k:" + f.stem, f.stem.replace("_", " "), "competenza"))
    except Exception:  # noqa: BLE001
        log.debug("competenze", exc_info=True)
    # --- schede e servizi
    try:
        for n in core._ia_nodes():
            arco("r:alisa", nodo("g:" + n["nome"], (n.get("gpu") or n["nome"]).replace("NVIDIA GeForce ", ""), "scheda", stato=n.get("stato", "")))
    except Exception:  # noqa: BLE001
        pass
    for nome, ok in (("Home Assistant", bool(core.cfg.get_path("home_assistant.url"))), ("Telegram", True), ("Web", True),
                     ("Claude / IA esterna", core.brain.claude_available)):
        if ok:
            arco("r:alisa", nodo("v:" + nome, nome, "servizio"))
    # --- sentinelle e flussi n8n, dispositivi di rete
    for fn in (lambda: _sentinelle(core, nodo, arco), lambda: _dispositivi(core, nodo, arco)):
        try:
            fn()
        except Exception:  # noqa: BLE001
            log.debug("sentinelle/dispositivi nel grafo", exc_info=True)
    # --- e poi tutto ciò che sa (la stessa conoscenza del SECOND BRAIN, con le stesse regole di privacy)
    stat, docs_tot = {}, 0
    try:
        stat, docs_tot = _conoscenza(core, nodi, archi, nodo, arco, utente)
    except Exception:  # noqa: BLE001
        log.warning("cervello: conoscenza", exc_info=True)
    out = _chiudi(nodi, archi, documenti=docs_tot, vista="cervello", stat=stat)
    _CACHE_CERV[chiave] = {"t": time.time(), "dati": out}
    return out


def _documenti(arch, core, nodi, archi, nodo, arco, extra_ids=(), uso=None) -> int:
    con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True) if hasattr(arch, "db_path") else sqlite3.connect(str(arch.path))
    try:
        file = con.execute("select id, percorso, pagine from file where errore is null or errore=''").fetchall()
        tot = len(file)
        tutti = sorted(file, key=lambda r: -(r[2] or 0))
        file = tutti[:1500]   # i più corposi: il grafo resta leggero
        file += [r for r in tutti[1500:] if r[0] in extra_ids]   # ma i file consultati da Alisa ci sono sempre
        ids = {r[0]: i for i, r in enumerate(file)}
        radici = [str(c).rstrip("/\\") for c in (core.cfg.get_path("archivio.cartelle", []) or [])]
        suite = nodo("m:archivio", "Documenti", "suite")
        arco("r:alisa", suite)
        cart: dict[str, str] = {}
        for fid, perc, _pg in file:
            p = Path(perc.replace("\\", "/"))
            base = next((r for r in radici if perc.replace("\\", "/").startswith(r.replace("\\", "/"))), "")
            rel = p.parent.relative_to(base.replace("\\", "/")) if base else p.parent
            parti = list(rel.parts)[:3]
            padre = suite
            for k in range(1, len(parti) + 1):
                chiave = (base or "") + "/" + "/".join(parti[:k])
                if chiave not in cart:
                    cart[chiave] = nodo("c:" + chiave, parti[k - 1], "cartella")
                    arco(padre, cart[chiave])
                padre = cart[chiave]
            d = nodo(f"d:{fid}", p.name, "documento", p=perc, pg=_pg or 0, **({"u": uso.get(fid, 0)} if uso is not None else {}))
            arco(padre, d)
        # somiglianza: vettore medio per file
        righe = con.execute("select file_id, vec from pezzi where vec is not null").fetchall()
        if righe:
            dim = len(righe[0][1]) // 2
            somma = np.zeros((len(file), dim), dtype=np.float32)
            n = np.zeros(len(file), dtype=np.float32)
            for fid, blob in righe:
                if fid in ids:
                    somma[ids[fid]] += np.frombuffer(blob, dtype=np.float16).astype(np.float32)
                    n[ids[fid]] += 1
            ok = n > 0
            somma[ok] /= n[ok, None]
            somma /= np.maximum(np.linalg.norm(somma, axis=1, keepdims=True), 1e-6)
            sim = somma @ somma.T
            np.fill_diagonal(sim, 0)
            for a in range(len(file)):
                if not ok[a]:
                    continue
                for b in np.argsort(-sim[a])[:2]:
                    if sim[a, b] > 0.78 and ok[b]:
                        arco(f"d:{file[a][0]}", f"d:{file[b][0]}")
        return tot
    finally:
        con.close()


def invalida() -> None:
    """Svuota la cache del grafo dopo modifiche a ricordi, note o routine."""
    _CACHE_CERV.clear()
    _CACHE_SB.clear()
    _CACHE_MEM.clear()
    _CACHE_DATI.clear()


def dettaglio(core, nid: str, vista: str = "cervello", utente: str = "", nomi: bool = False) -> dict:
    """Testo e collegamenti di un nodo, per l'ispettore. Si cerca solo tra i nodi che la persona può vedere (vedi _costruisci_second)."""
    dati = costruisci(core, vista=vista, utente=utente, nomi=nomi)
    nodi = {n["id"]: n for n in dati["nodi"]}
    n = nodi.get(nid)
    if not n:
        return {"titolo": "?", "testo": "", "vicini": []}
    vicini = [b if a == nid else a for a, b in dati["archi"] if nid in (a, b)]
    if vista == "dati":   # solo aggregati: mai percorsi, nomi di file o brani di testo
        return {"id": nid, "titolo": n["n"], "tipo": n["t"], "testo": n.get("x", ""),
                "vicini": [{"id": v, "n": nodi[v]["n"], "t": nodi[v]["t"]} for v in vicini if v in nodi][:40]}
    testo = ""
    extra: dict = {}
    try:
        t = n["t"]
        if t == "strumento":
            from alisai.tools import REGISTRY
            tool = REGISTRY.tools.get(nid[2:])
            testo = (tool.description if tool else "") + ("\n\nParametri: " + ", ".join(tool.schema.get("properties", {}).keys()) if tool else "")
        elif t == "nota":
            r = core.memory._q("SELECT titolo, testo FROM note WHERE id=?", (int(nid[2:]),))
            tit_n = (r[0]["titolo"] or "") if r else ""
            txt_n = (r[0]["testo"] or "") if r else ""
            testo = (tit_n + "\n\n" + txt_n) if r else ""
            if nid[2:].isdigit():
                extra.update(nid_db=int(nid[2:]), raw_titolo=tit_n, raw_testo=txt_n)
        elif t in ("ricordo", "carattere"):
            raw_t = n.get("x") or n["n"]
            testo = raw_t
            if nid.startswith("f:") and nid[2:].isdigit():
                extra.update(fid=int(nid[2:]), k=n.get("k", "fatto"), chi=n.get("o", ""), sempre=bool(n.get("c")), raw_testo=raw_t)
            if "c" in n:
                from alisai.memory import ETICHETTE
                tipo = ETICHETTE.get(n.get("k", "fatto"), "Ricordo")
                testo = (f"{tipo} · di {n.get('o', 'Casa')} · {FONTI.get(n.get('f', 'utente'), '')}" + "\n"
                         + ("● Sempre in mente: Alisa lo sa in ogni risposta.\n\n" if n["c"] else
                            "○ Appare solo quando serve alla domanda: Alisa lo ritrova da sola quando c'entra.\n\n")) + testo
        elif t in ("promemoria", "dispositivo", "sentinella", "flusso", "sintesi", "db", "tabella", "processo", "persona", "prova"):
            testo = n.get("x") or n["n"]
        elif t == "wiki":
            from alisai import wiki
            testo = f"Wiki · {n.get('k', '')} · pagina {n.get('rel', '')}\n\n" + wiki.leggi(n["rel"])[:2200]
            extra["pagina_wiki"] = n.get("rel", "")
        elif t == "cronologia":
            testo = f"Detto da {n.get('o', '')} su {CANALI.get(n.get('ch', ''), n.get('ch', ''))}:\n" + (n.get("x") or n["n"])
        elif t in ("foto", "video", "audio"):
            dt = time.strftime("%d/%m/%Y", time.localtime(n["w"])) if n.get("w") else ""
            dim = f"{n['kb'] / 1024:.1f} MB" if n.get("kb", 0) >= 1024 else (f"{n['kb']} KB" if n.get("kb") else "")
            area = {"foto": "Corteccia visiva (Lobo occipitale) · Memoria fotografica del NAS",
                    "video": "Area temporo-occipitale · Memoria episodica in movimento del NAS",
                    "audio": "Corteccia uditiva (Lobo temporale) · Memoria sonora e musicale del NAS"}[t]
            testo = f"{area}\n{n['n']}\n" + " · ".join(x for x in (dt, dim, n.get("p", "")) if x)
        elif t == "consultazione":
            quando = time.strftime("%d/%m %H:%M", time.localtime(n["w"])) if n.get("w") else ""
            testo = f"Alisa ha cercato nel database ({quando}):\n«{n.get('x') or n['n']}»\n\nHa usato questi documenti per rispondere:\n" + \
                "\n".join("• " + nodi[v]["n"] for v in vicini if v in nodi and nodi[v]["t"] == "documento")
        elif t == "documento":
            dt = time.strftime("%d/%m/%Y", time.localtime(n["w"])) if n.get("w") else ""
            dim = f" · {n['kb']} KB" if n.get("kb") else ""
            pg = f"\n{n.get('pg', 0)} pagine" if n.get("pg") else (f"\nData: {dt}{dim}" if dt or dim else "")
            testo = "Area di Wernicke (Parieto-temporale) · Memoria semantica e documentale\n"
            testo += (f"Consultato {n['u']} volte da Alisa.\n" if n.get("u") else "") + n.get("p", "") + pg
            estratto = ""
            if nid.startswith("d:") and nid[2:].isdigit():
                try:
                    arch = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("archivio")
                    if arch:
                        con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True)
                        r_p = con.execute("SELECT testo FROM pezzi WHERE file_id=? ORDER BY pagina LIMIT 2", (int(nid[2:]),)).fetchall()
                        con.close()
                        estratto = "\n".join(x[0] for x in r_p).strip()[:650]
                except Exception:  # noqa: BLE001
                    pass
            if estratto:
                extra["estratto"] = estratto
                testo += f"\n\n─── Anteprima del testo ───\n{estratto}" + ("…" if len(estratto) >= 640 else "")
            else:
                testo += "\n\n(Usa «↗ Apri file» per visualizzarlo o «✦ Analizza e impara» per farlo studiare ad Alisa.)"
        elif t == "competenza" and n.get("x"):
            testo = "Routine insegnata: quando la richiesta corrisponde, Alisa esegue:\n" + n["x"]
            extra["routine_frase"] = n["n"]
        elif t == "competenza":
            from alisai.config import SKILLS
            f = SKILLS / (nid[2:] + ".py")
            testo = f.read_text(encoding="utf-8")[:900] if f.exists() else "Routine imparata da Alisa."
        elif t == "scheda":
            testo = f"Stato: {n.get('stato', '')}"
    except Exception:  # noqa: BLE001
        log.debug("dettaglio", exc_info=True)
    return {"id": nid, "titolo": n["n"], "tipo": n["t"], "testo": testo[:2500],
            **({"p": n["p"]} if n["t"] in ("foto", "video", "audio", "documento") and n.get("p") else {}),
            **extra,
            "vicini": [{"id": v, "n": nodi[v]["n"], "t": nodi[v]["t"]} for v in vicini if v in nodi][:40]}


def contenuto(core, nid: str, limite: int = 9000, vista: str = "cervello", utente: str = "") -> tuple[str, str, str]:
    """(titolo, testo completo, percorso file) di un nodo, per farlo analizzare dall'IA o aprire."""
    if vista == "dati":   # i nodi dati sono aggregati: niente file da aprire
        return "", "", ""
    d = dettaglio(core, nid, vista, utente)
    nodi = {n["id"]: n for n in costruisci(core, vista=vista, utente=utente)["nodi"]}
    n = nodi.get(nid, {})
    testo, perc = d.get("testo", ""), n.get("p", "") if n.get("t") in ("documento", "foto", "video", "audio") else ""
    if n.get("t") == "documento" and nid.startswith("d:"):
        try:
            arch = __import__("alisai.tools", fromlist=["REGISTRY"]).REGISTRY.context.get("archivio")
            con = sqlite3.connect(f"file:{arch.db_path}?mode=ro", uri=True)
            r = con.execute("select testo from pezzi where file_id=? order by pagina", (int(nid[2:]),)).fetchall()
            con.close()
            testo = f"File: {perc}\n\n" + "\n\n".join(x[0] for x in r)
        except Exception:  # noqa: BLE001
            log.debug("contenuto documento", exc_info=True)
    vic = ", ".join(v["n"] for v in d.get("vicini", [])[:25])
    return d.get("titolo", nid), (testo[:limite] + (f"\n\nCollegato a: {vic}" if vic else "")), perc
