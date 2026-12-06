"""LA NOTTE DI ALISA: un solo rapporto la mattina invece di tre.

Di notte lavorano da sole la Palestra (prove e regole), Rebrain (ordine nei ricordi, regole di tono provate dalla Palestra) e la Wiki (appunti in ordine).
Alle 07:30 (modificabile) arriva su Telegram UN messaggio con quello che è successo e, solo dove serve il tuo parere, pochi pulsanti:
  ✅ / ❌ per le regole proposte dalla Palestra e per le poche proposte di Rebrain che toccano ricordi esistenti,
  ↩ per annullare con un tocco ciò che Alisa ha applicato da sola.
Se non tocchi niente, restano applicate solo le cose sicure o già provate: nessuna coda di approvazioni da smaltire.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import datetime

from alisai.config import DATA

log = logging.getLogger("notte")
FILE = DATA / "notte.json"
RECENTE = 18 * 3600


def _leggi() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _scrivi(d: dict):
    FILE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def occupata(core) -> str:
    """Quale lavoro notturno sta girando adesso («palestra», «rebrain», «wiki»), o vuoto: i lavori si mettono in fila, non si pestano i piedi sul modello."""
    if _M is not None and _M.th and _M.th.is_alive():
        return "maratona"
    try:
        from alisai import palestra, rebrain, wiki
        for nome, oggetto in (("palestra", palestra.get(core)), ("rebrain", rebrain.get(core)), ("wiki", wiki.get(core))):
            if oggetto.th and oggetto.th.is_alive():
                return nome
    except Exception:  # noqa: BLE001
        log.debug("notte: stato dei lavori", exc_info=True)
    return ""


def attivita(core) -> dict | None:
    """Il lavoro notturno in corso, per la home: {nome, fase, da, giro, giri} oppure None. Non fa niente di pesante."""
    try:
        from alisai import palestra, rebrain, wiki
        m = _M.stato if _M is not None and _M.th and _M.th.is_alive() else None
        for nome, th, fase, da in (("Palestra", palestra.get(core).th, palestra.get(core).stato.get("fase", ""), palestra.get(core).stato.get("inizio", 0)),
                                   ("Rebrain", rebrain.get(core).th, rebrain.get(core).s.get("fase", ""), rebrain.get(core).s.get("inizio", 0)),
                                   ("Wiki", wiki.get(core).th, wiki.get(core).stato.get("fase", ""), 0)):
            if th and th.is_alive():
                r = {"nome": nome, "fase": str(fase)[:90], "da": da or time.time()}
                if m:
                    r.update(nome="Notte di lavoro · " + nome, giro=m.get("giro", 0), giri=m.get("giri", 0), da=m.get("inizio", da))
                return r
        if m:
            return {"nome": "Notte di lavoro", "fase": str(m.get("fase", ""))[:90], "da": m.get("inizio", 0), "giro": m.get("giro", 0), "giri": m.get("giri", 0)}
    except Exception:  # noqa: BLE001
        log.debug("notte: attivita", exc_info=True)
    return None


def componi(core) -> dict:
    """{testo, palestra:[proposte], rebrain_decidi:[...], rebrain_annulla:[...], novita: bool} (non invia niente)."""
    from alisai import palestra, rebrain, wiki
    righe, novita = [f"🌅 La notte di Alisa · {datetime.now():%d/%m}"], False
    d = palestra.carica(True)
    corse = d["corse"]
    ult = corse[-1] if corse and time.time() - corse[-1]["t"] < RECENTE else None
    prop = [p for p in d["proposte"] if p["stato"] == "nuova" and time.time() - p["t"] < 3 * 86400][:3]
    if ult:
        novita = True
        prec = corse[-2] if len(corse) > 1 else None
        delta = (ult["passate"] - prec["passate"]) if prec and prec.get("totale") == ult.get("totale") else None
        r = f"🏋️ Palestra: {ult['passate']}/{ult['totale']} prove superate" + (f" ({'+' if delta > 0 else ''}{delta})" if delta else (" (come l'ultima volta)" if delta == 0 else ""))
        righe.append(r)
        fal = ult.get("falliti") or []
        if fal:
            righe.append("   da sistemare: " + "; ".join(str(f["id"] if isinstance(f, dict) else f) for f in fal[:6]) + ("…" if len(fal) > 6 else ""))
        if not ult.get("completa"):
            righe.append("   ⚠ prove interrotte: punteggio parziale")
    appresi_nuovi = [a for a in d.get("appresi", []) if time.time() - a["t"] < RECENTE]
    if appresi_nuovi:
        novita = True
        righe.append(f"📝 {len(appresi_nuovi)} nuova/e prova/e nate dagli errori che hai corretto: non devono più tornare.")
    reb = rebrain.get(core).sommario_notte()
    if reb:
        novita = True
        righe.append("🧠 Rebrain: cosa ha imparato Alisa stanotte")
        if reb["applicate"]:
            righe.append(f"   ✔ Imparato da sola ({len(reb['applicate'])}), senza chiederti niente. Se una non ti va, c'è «↩» qui sotto:")
            for a in reb["applicate"][:3]:
                righe.append(f"      • {a['testo'][:90]}")
        if reb["scartate"]:
            righe.append(f"   ✖ Scartate da sola ({len(reb['scartate'])}): le ho provate con la Palestra e peggioravano le risposte")
            for t in reb["scartate"][:2]:
                righe.append(f"      • {t[:90]}")
        if reb["da_decidere"]:
            righe.append(f"   ❓ Aspettano te: {len(reb['da_decidere'])} (le trovi qui sotto, con cosa cambia e il mio consiglio)")
        elif not reb["applicate"] and not reb["scartate"]:
            righe.append("   Niente di nuovo da proporre.")
        vecchie = reb.get("n_vecchie", 0)
        if vecchie > 20:
            righe.append(f"   🗂 In coda ci sono altre {vecchie} proposte vecchie (oltre 14 giorni): non servono per forza, le ignoro finché non le guardi")
    sn = _leggi().get("sonno") or {}
    if sn and time.time() - sn.get("t", 0) < RECENTE and (sn.get("studiate") or sn.get("casa")):
        novita = True
        if sn.get("studiate"):
            righe.append(f"😴 Sonno: ho ripensato a {sn['studiate']} frasi di Discord e ho imparato {sn.get('n_imparate', len(sn.get('imparate') or []))} cose"
                         + (f" ({sn['rimaste']} le studio domani)" if sn.get("rimaste") else ""))
            for t in (sn.get("imparate") or [])[:4]:
                righe.append(f"      • {t[:90]}")
        if sn.get("casa"):
            righe.append(f"🏠 Casa ieri: {sn['casa']}")
    wk = [x for x in wiki.elenco() if time.time() - x["agg"] < RECENTE]
    attesa = wiki.stato()["in_attesa"]
    if wk or attesa:
        novita = True
        righe.append(f"📚 Wiki: {len(wk)} pagine nuove o aggiornate" + (f", {attesa} appunti ancora in attesa" if attesa else ""))
    if prop or (reb and reb["da_decidere"]):
        righe.append("\n👇 Solo queste aspettano il tuo parere; il resto è già a posto.")
    elif novita:
        righe.append("\nNiente da decidere: è tutto a posto.")
    return {"testo": "\n".join(righe), "palestra": prop, "rebrain_decidi": (reb or {}).get("da_decidere", []), "rebrain_annulla": (reb or {}).get("applicate", [])[:5], "novita": novita}


def invia(core, forza: bool = False) -> str:
    from alisai import telegram
    c = componi(core)
    if not c["novita"] and not forza:
        return "Niente di nuovo da raccontare."
    if not telegram._token():
        return "Telegram non è collegato."
    dest = telegram.chat_proprietario(core.cfg)
    if not dest:
        return "Nessuna chat Telegram collegata per il proprietario."
    for cid in dest:
        telegram._scrivi(cid, c["testo"], True)
        for p in c["palestra"]:
            telegram._scrivi(cid, f"Regola proposta dalla Palestra: «{p['testo']}»\nPunteggio {p['prima']} → {p['dopo']} su {p['totale']}, nessuna prova peggiorata.", True,
                             reply_markup={"inline_keyboard": [[{"text": "✅ Approva", "callback_data": f"pal:ap:{p['id']}"}, {"text": "❌ Rifiuta", "callback_data": f"pal:ri:{p['id']}"}]]})
        for i, p in enumerate(c["rebrain_decidi"], 1):
            colore = {1: "🟢", 2: "🟡", 3: "🔴"}.get(p.get("rischio", 2), "🟡")
            testo = f"{colore} Da decidere {i}/{len(c['rebrain_decidi'])} · {p.get('categoria', 'Proposta')}\n\n📝 {p['testo']}"
            if p.get("altre"):
                testo += "\n\n↔ Dicono cose simili (anche in contrasto):\n" + "\n".join(f"   • {t[:110]}" for t in p["altre"][:3])
            if p.get("citazione"):
                testo += f"\n\n💬 Da cosa nasce: hai scritto «{p['citazione'][:120]}»"
            elif p.get("motivo"):
                testo += f"\n\n💬 Da cosa nasce: {p['motivo']}"
            testo += f"\n\n✅ Se approvi: {p.get('si', '')}\n❌ Se rifiuti: {p.get('no', '')}\n\n👉 Il mio consiglio: {p.get('consiglio', '🤔')} {p.get('perche', '')}"
            tasti = [{"text": "✅ Approva" + (" solo la prima" if p.get("altre") else ""), "callback_data": f"reb:ap:{p['id']}"}, {"text": "❌ Rifiuta", "callback_data": f"reb:ri:{p['id']}"}]
            righe_tasti = [tasti]
            if p.get("altre") and len(p.get("ids", [])) > 1:
                righe_tasti.append([{"text": f"❌ Rifiuta tutte e {len(p['ids'])}", "callback_data": ("reb:rg:" + ",".join(p["ids"]))[:64]}])
            telegram._scrivi(cid, testo, True, reply_markup={"inline_keyboard": righe_tasti})
        if c["rebrain_annulla"]:
            telegram._scrivi(cid, "↩ Imparate da sola stanotte: tocca quella che NON vuoi e torna come prima.", True,
                             reply_markup={"inline_keyboard": [[{"text": f"↩ {a['testo'][:38]}", "callback_data": f"reb:an:{a['id']}"}] for a in c["rebrain_annulla"]]})
    _scrivi({**_leggi(), "ultimo": datetime.now().strftime("%Y-%m-%d"), "testo": c["testo"], "t": time.time()})   # unisce: non cancella il sonno già fatto stanotte
    return "Rapporto inviato su Telegram."


def decisione_telegram(core, utente: str, sigla: str, az: str, pid: str) -> dict:
    """Pulsanti del rapporto: pal (Palestra) o reb (Rebrain); ap approva, ri rifiuta, an annulla."""
    if utente != str(core.cfg.get("nome_utente", "")):
        return {"ok": False, "errore": "Solo il proprietario può decidere."}
    if sigla == "pal":
        from alisai import palestra
        return palestra.azione(pid, {"ap": "approva", "ri": "rifiuta"}.get(az, ""))
    from alisai import rebrain
    if az == "rg":   # «rifiuta tutte»: un gruppo di proposte simili, id separati da virgola
        esiti = [rebrain.get(core).decidi(utente, i, "rifiuta") for i in pid.split(",") if i]
        return {"ok": all(e.get("ok") for e in esiti)} if esiti else {"ok": False, "errore": "Nessuna proposta."}
    return rebrain.get(core).decidi(utente, pid, {"ap": "approva", "ri": "rifiuta", "an": "annulla"}.get(az, ""))


class Maratona:
    """«Notte di lavoro»: invece di un solo giro, Palestra → Rebrain → Wiki si ripetono più volte di fila (un tasto in Impostazioni → Palestra).
    Serve per vedere se il punteggio migliora davvero e per capire come lavorano. Si ferma da sola alla fine dei giri o allo scadere delle ore,
    non parte mentre qualcuno sta scrivendo con Alisa, e alla fine manda un riepilogo con il punteggio prima/dopo."""

    def __init__(self, core):
        self.core = core
        self.stop_ev = threading.Event()
        self.th: threading.Thread | None = None
        self.stato: dict = {"attiva": False, "fase": "", "giri": 0, "giro": 0, "inizio": 0, "fine": 0, "righe": [], "punteggi": [], "esito": ""}

    def _say(self, m: str):
        self.stato["fase"] = m
        self.stato["righe"] = (self.stato["righe"] + [{"t": time.time(), "m": m}])[-60:]
        log.info("maratona: %s", m)

    def avvia(self, giri: int = 3, ore: float = 7.0) -> dict:
        if self.th and self.th.is_alive():
            return {"ok": False, "errore": "La notte di lavoro è già in corso."}
        if occupata(self.core):
            return {"ok": False, "errore": f"Sta già lavorando: {occupata(self.core)}. Aspetta che finisca."}
        try:
            giri = max(1, min(8, int(giri)))
            ore = max(0.5, min(12.0, float(ore)))
        except (TypeError, ValueError):
            giri, ore = 3, 7.0
        self.stop_ev.clear()
        self.stato = {"attiva": True, "fase": "Parto…", "giri": giri, "giro": 0, "inizio": time.time(), "fine": 0, "righe": [], "punteggi": [], "esito": "", "ore": ore, "giri_fatti": []}
        self.th = threading.Thread(target=self._corri, args=(giri, ore), daemon=True, name="notte-lavoro")
        self.th.start()
        return {"ok": True}

    def ferma(self) -> dict:
        self.stop_ev.set()
        try:
            from alisai import palestra, rebrain
            palestra.get(self.core).ferma()
            rebrain.get(self.core).ferma()
        except Exception:  # noqa: BLE001
            log.debug("maratona: stop", exc_info=True)
        self._say("Interruzione richiesta…")
        return {"ok": True}

    def _libero(self):
        """Non si parte mentre qualcuno sta usando Alisa (al massimo 10 minuti di attesa)."""
        from alisai import palestra
        t0 = time.time()
        while not self.stop_ev.is_set() and time.time() - t0 < 600 and palestra.get(self.core)._inattiva_da_min() < 1.5:
            self._say("Qualcuno sta scrivendo con Alisa: aspetto…")
            time.sleep(20)

    def _attendi(self, th, ferma):
        while th and th.is_alive():
            if self.stop_ev.is_set():
                ferma()
            time.sleep(5)
        if th:
            th.join(timeout=5)

    def _passo(self, nome: str, scadenza: float) -> str:
        """Fa un lavoro e aspetta che finisca; ritorna una frase breve sull'esito."""
        from alisai import palestra, rebrain, wiki
        if self.stop_ev.is_set() or time.time() > scadenza:
            return ""
        self._libero()
        owner = str(self.core.cfg.get("nome_utente", ""))
        if nome == "palestra":
            self._say(f"Giro {self.stato['giro']}: Palestra (prove e regole)…")
            t0 = time.time()
            p = palestra.get(self.core)
            r = p.avvia(True)
            if not r.get("ok"):
                return r.get("errore", "non partita")
            self._attendi(p.th, p.ferma)
            c = [x for x in palestra.carica(True)["corse"] if x["t"] >= t0 - 5]
            if c:
                self.stato["punteggi"].append({"giro": self.stato["giro"], "passate": c[-1]["passate"], "totale": c[-1]["totale"], "completa": bool(c[-1].get("completa"))})
                return f"{c[-1]['passate']}/{c[-1]['totale']} prove" + ("" if c[-1].get("completa") else " (parziali)")
            return "nessun risultato"
        if nome == "rebrain":
            self._say(f"Giro {self.stato['giro']}: Rebrain (ricordi e regole di tono)…")
            rb = rebrain.get(self.core)
            r = rb.avvia(owner, notturna=True)
            if not r.get("ok"):
                return r.get("errore", "non partito")
            self._attendi(rb.th, rb.ferma)
            sm = rb.sommario_notte() or {}
            return f"applicate {len(sm.get('applicate', []))}, scartate {len(sm.get('scartate', []))}, da decidere {len(sm.get('da_decidere', []))}"
        self._say(f"Giro {self.stato['giro']}: Wiki (appunti in ordine)…")
        w = wiki.get(self.core)
        r = w.avvia()
        if not r.get("ok"):
            return r.get("errore", "non partita")
        self._attendi(w.th, lambda: None)
        return str(w.stato.get("fase", ""))[:80]

    def _corri(self, giri: int, ore: float):
        scadenza = time.time() + ore * 3600
        scad_giri = scadenza - 70 * 60   # gli ultimi 70 minuti (una Palestra intera) sono riservati alla misura finale: senza, il confronto prima/dopo non c'e'
        esito = "finita"
        durate = []
        try:
            try:   # prima di tutto: Home Assistant (dispositivi nuovi, spariti, rinominati, non raggiungibili); sola lettura, niente modello
                from alisai.tools.casa import aggiorna_mappa_notturna
                self.stato["casa"] = aggiorna_mappa_notturna()
                self._say("Casa: " + self.stato["casa"])
            except Exception:  # noqa: BLE001
                log.debug("maratona: mappa casa", exc_info=True)
            for n in range(1, giri + 1):
                media = sum(durate) / len(durate) if durate else 0
                if self.stop_ev.is_set() or time.time() + media > scad_giri:   # non comincia un giro che non farebbe in tempo a finire
                    esito = "fermata" if self.stop_ev.is_set() else "tempo finito"
                    break
                self.stato["giro"] = n
                riga = {"giro": n}
                t_giro = time.time()
                for nome in ("palestra", "rebrain", "wiki"):
                    riga[nome] = self._passo(nome, scad_giri)
                durate.append(time.time() - t_giro)
                self.stato["giri_fatti"].append(riga)
            if not self.stop_ev.is_set():
                self.stato["giro"] = giri + 1
                self._say("Misura finale: Palestra…")
                self.stato["giri_fatti"].append({"giro": "finale", "palestra": self._passo("palestra", scadenza + 15 * 60)})
            elif self.stop_ev.is_set():
                esito = "fermata"
        except Exception as e:  # noqa: BLE001
            log.warning("maratona fallita", exc_info=True)
            esito = f"errore: {str(e)[:100]}"
        finally:
            self.stato.update(attiva=False, fine=time.time(), esito=esito)
            self._say(f"Finita ({esito}).")
            try:
                testo = self.riepilogo()
                _scrivi({**_leggi(), "maratona": {"t": time.time(), "testo": testo, "esito": esito}})
                if self.core.cfg.get_path("notte.telegram", True) in (True, "true", "True", 1):
                    self._invia(testo)
            except Exception:  # noqa: BLE001
                log.debug("maratona: riepilogo", exc_info=True)

    def riepilogo(self) -> str:
        s = self.stato
        durata = int(((s.get("fine") or time.time()) - s["inizio"]) / 60)
        righe = [f"🌙 Notte di lavoro: {len(s.get('giri_fatti', []))} passaggi in {durata // 60} h {durata % 60} min ({s.get('esito') or 'in corso'})"]
        if s.get("casa"):
            righe.append(f"🏠 Casa: {s['casa']}")
        pt = [p for p in s["punteggi"] if p["completa"]]
        if len(pt) >= 2:
            a, b = pt[0], pt[-1]
            d = b["passate"] - a["passate"]
            righe.append(f"🏋️ Punteggio: {a['passate']}/{a['totale']} all'inizio → {b['passate']}/{b['totale']} alla fine ({'+' if d > 0 else ''}{d})"
                         + (" · migliorato davvero" if d > 2 else " · piccolo aumento, dentro l'oscillazione normale: servono più notti per esserne sicuri" if d > 0 else " · uguale: nessun miglioramento misurabile" if d == 0 else " · peggiorato: guarda le regole applicate"))
            righe.append("   per misura: " + " → ".join(str(p["passate"]) for p in pt) + "  (da solo oscilla di ±2: conta solo se resta più alto)")
        elif pt:
            righe.append(f"🏋️ Punteggio: {pt[0]['passate']}/{pt[0]['totale']} (una sola misura completa)")
        for g in s.get("giri_fatti", []):
            righe.append(f"• giro {g['giro']}: " + " · ".join(f"{k} {g[k]}" for k in ("palestra", "rebrain", "wiki") if g.get(k)))
        return "\n".join(righe)

    def _invia(self, testo: str):
        from alisai import telegram
        if not telegram._token():
            return
        for cid in telegram.chat_proprietario(self.core.cfg):
            telegram._scrivi(cid, testo, True)
        invia(self.core, True)   # poi il rapporto solito, con i pulsanti per approvare o annullare


_M: Maratona | None = None


def maratona(core) -> Maratona:
    global _M
    if _M is None:
        _M = Maratona(core)
    return _M


class Notte:
    def __init__(self, core):
        self.core = core
        threading.Thread(target=self._pianifica, daemon=True, name="notte-rapporto").start()

    def _pianifica(self):
        time.sleep(200)
        while True:
            try:
                time.sleep(60)
                self._sonno()
                if self.core.cfg.get_path("notte.telegram", True) not in (True, "true", "True", 1):
                    continue
                m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(self.core.cfg.get_path("notte.rapporto_ora", "07:30")))
                h0 = int(m[1]) * 60 + int(m[2]) if m else 450
                adesso = datetime.now()
                if h0 <= adesso.hour * 60 + adesso.minute < h0 + 240 and _leggi().get("ultimo") != f"{adesso:%Y-%m-%d}":
                    esito = invia(self.core)
                    log.info("notte: %s", esito)
                    _scrivi({**_leggi(), "ultimo": f"{adesso:%Y-%m-%d}", "esito": esito})   # una sola volta al giorno
            except Exception:  # noqa: BLE001
                log.debug("notte: rapporto", exc_info=True)


    def _sonno(self):
        """Studio notturno: le frasi di Discord messe da parte di giorno diventano ricordi, e il diario di casa del giorno diventa un riassunto."""
        adesso = datetime.now()
        if not (2 * 60 + 30 <= adesso.hour * 60 + adesso.minute < 6 * 60 + 30):
            return
        st = _leggi()
        if st.get("sonno_ultimo") == f"{adesso:%Y-%m-%d}":
            return
        dc = getattr(self.core, "discord", None)
        if dc is not None and getattr(dc, "_vc", None) is not None:   # qualcuno è ancora in stanza con lei: la V100 serve alle risposte
            return
        if occupata(self.core):   # palestra, rebrain o wiki stanno usando il modello: si riprova tra un minuto
            return
        from alisai import mente
        esito = {}
        try:
            esito = mente.studia_coda(self.core, scadenza=time.time() + 40 * 60)
        except Exception:  # noqa: BLE001
            log.warning("sonno: studio non riuscito", exc_info=True)
        casa = ""
        try:
            from alisai import sensi
            se = sensi.get()
            if se is not None:
                ev = se.eventi(24, peso_min=2, massimo=200)
                conta = {}
                for e in ev:
                    conta[e.get("tipo", "")] = conta.get(e.get("tipo", ""), 0) + 1
                nomi = {"arrivo": "rientri", "uscita": "uscite", "auto": "auto", "cancello": "cancello", "robot": "robot", "frigo": "frigo", "rete": "rete",
                        **{k: k for k in se.m["telecamere"]}}
                casa = ", ".join(f"{nomi.get(k, k)} {v}" for k, v in conta.items() if k in nomi)
                ab = se.abitudini()
                if ab:
                    casa += (" · " if casa else "") + "abitudini: " + "; ".join(ab[:3])
        except Exception:  # noqa: BLE001
            log.debug("sonno: diario di casa", exc_info=True)
        _scrivi({**_leggi(), "sonno_ultimo": f"{adesso:%Y-%m-%d}", "sonno": {"t": time.time(), **(esito or {}), "n_imparate": len((esito or {}).get("imparate", [])), "imparate": (esito or {}).get("imparate", [])[:8], "casa": casa}})


_N: Notte | None = None


def get(core) -> Notte:
    global _N
    if _N is None:
        _N = Notte(core)
    return _N
