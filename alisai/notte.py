"""LA NOTTE DI ALISA: un solo rapporto la mattina invece di tre.

Di notte Alisa fa un giro solo, in fila e sempre nello stesso ordine: Sonno (impara dalla giornata), Rebrain (riordina i ricordi), Palestra (misura
come risponde dopo aver imparato), Wiki (mette in ordine gli appunti). Un solo orologio, qui dentro; se un passo viene interrotto riprende da lì.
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
from datetime import datetime, timedelta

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
    if _R is not None and _R.is_alive() and _passo_ora.get("nome") in ("sonno", "casa"):   # lo studio del giro notturno usa il modello come gli altri
        return "sonno"
    try:
        from alisai import palestra, rebrain, wiki
        for nome, oggetto in (("palestra", palestra.get(core)), ("rebrain", rebrain.get(core)), ("wiki", wiki.get(core))):
            if oggetto.th and oggetto.th.is_alive():
                return nome
    except Exception:  # noqa: BLE001
        log.debug("notte: stato dei lavori", exc_info=True)
    return ""


# ---------------------------------------------------------------- «solo se serve»
# Misura dell'8-12/12: Palestra ~14 minuti e Rebrain ~9 minuti OGNI notte, quasi sempre con lo stesso risultato. I lavori pesanti
# si fanno una notte a settimana (di base il mercoledì) e solo se c'è qualcosa di nuovo; lo studio leggero (sonno, wiki) resta di ogni
# notte perché senza materiale non accende nemmeno il modello. I controlli qui sotto non usano mai il modello.
FILE_SERVE = DATA / "notte_serve.json"
FILE_ADESSO, FILE_GIRO = DATA / "notte_adesso.json", DATA / "notte_giro.json"   # il giro fatto partire a mano, e il suo avanzamento
_G: threading.Thread | None = None


def _giro_scrivi(d: dict) -> None:
    try:
        tmp = FILE_GIRO.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(FILE_GIRO)
    except OSError:
        log.debug("giro: stato non scritto", exc_info=True)
_lock_serve = threading.Lock()
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


def _serve_leggi() -> dict:
    try:
        return json.loads(FILE_SERVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _serve_scrivi(d: dict):
    FILE_SERVE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _firma_palestra(core) -> dict:
    """Tutto ciò che può cambiare il punteggio: modello, regole (sue e della Palestra), prove, modi, carattere, programma. Solo impronte, niente testi."""
    import hashlib
    from pathlib import Path
    from alisai import palestra

    def impronta(x) -> str:
        return hashlib.sha1(json.dumps(x, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]

    def file(p: Path):
        try:
            s = p.stat()
            return [int(s.st_mtime), s.st_size]
        except OSError:
            return None

    regole = [(r["id"], r["testo"]) for r in core.memory._q("SELECT id, testo FROM fatti WHERE attivo=1 AND tipo IN ('regola','carattere') ORDER BY id")]
    d = palestra.carica(True)
    return {"modello": str(getattr(getattr(core, "server_ollama", None), "model", "") or ""),
            "resto": impronta([regole, [(r.get("id"), r.get("testo"), r.get("attiva", True)) for r in d.get("regole", [])], len(palestra.tutti_i_casi()),
                               file(DATA / "modi.json"), file(DATA / "carattere.txt"), file(Path(__file__).with_name("brain.py"))])}


def _novita_rebrain(core) -> tuple[int, int]:
    """(ricordi nuovi, frasi dette) dall'ultima sessione di Rebrain."""
    from alisai import rebrain
    ultima = max([x.get("inizio", 0) for x in rebrain.get(core).d["sessioni"]] or [0])
    m = core.memory
    return (int(m._q("SELECT COUNT(*) c FROM fatti WHERE attivo=1 AND creato > ?", (ultima,))[0]["c"]),
            int(m._q("SELECT COUNT(*) c FROM cronologia WHERE ruolo='utente' AND quando > ?", (ultima,))[0]["c"]))


def serve(core, lavoro: str, adesso: datetime | None = None, ogni_notte: bool = False) -> tuple[bool, str]:
    """(si fa stanotte?, perché). `lavoro`: «palestra» o «rebrain». Se non si fa, il motivo finisce nel rapporto del mattino.
    Con `notte.solo_se_serve: false` tutto torna come prima (ogni notte). `ogni_notte`: il lavoro era dovuto dalla notte prima
    (interrotto o rimandato), quindi non aspetta la notte dei lavori pesanti; resta il controllo «c'è qualcosa di nuovo?»."""
    if core.cfg.get_path("notte.solo_se_serve", True) in (False, "false", "False", 0):
        return True, ""
    adesso = adesso or datetime.now()
    try:
        g = int(core.cfg.get_path("notte.giorno_pesante", 2))   # 0 = lunedì … 6 = domenica; -1 = ogni notte (ma sempre solo se serve)
    except (TypeError, ValueError):
        g = 2
    notte_giusta = g < 0 or ogni_notte or adesso.weekday() == g % 7
    aspetto = f"aspetto la notte di {GIORNI[g % 7]}"
    si, motivo = True, ""
    try:
        if lavoro == "palestra":
            f, prima = _firma_palestra(core), (_serve_leggi().get("palestra") or {})
            if f == {k: prima.get(k) for k in ("modello", "resto")}:
                si, motivo = False, "niente è cambiato dall'ultima prova (stesso modello, stesse regole)"
            elif prima.get("modello") and f["modello"] != prima["modello"]:
                si = True   # modello nuovo: si misura subito, non si aspetta
            elif not notte_giusta:
                si, motivo = False, f"qualcosa è cambiato, {aspetto}"
        elif lavoro == "rebrain":
            nuovi, frasi = _novita_rebrain(core)
            if nuovi >= int(core.cfg.get_path("notte.rebrain_subito", 25)):
                si = True   # si è accumulato molto: si riordina stanotte
            elif nuovi < 5 and frasi < 200:
                si, motivo = False, f"poco di nuovo da riordinare ({nuovi} ricordi, {frasi} frasi)"
            elif not notte_giusta:
                si, motivo = False, f"{nuovi} ricordi e {frasi} frasi nuove, {aspetto}"
    except Exception:  # noqa: BLE001
        log.warning("notte: controllo «serve» non riuscito per %s, il lavoro si fa", lavoro, exc_info=True)
        return True, ""
    oggi = f"{adesso:%Y-%m-%d}"
    with _lock_serve:
        d = _serve_leggi()
        if si:
            if (d.get("saltati") or {}).pop(lavoro, None) is not None:
                _serve_scrivi(d)
        elif ((d.get("saltati") or {}).get(lavoro) or {}).get("giorno") != oggi:   # una volta per notte, non a ogni minuto
            d.setdefault("saltati", {})[lavoro] = {"giorno": oggi, "t": time.time(), "motivo": motivo}
            _serve_scrivi(d)
            log.info("notte: %s saltato, %s", lavoro, motivo)
    return si, motivo


def fatto(core, lavoro: str):
    """Il lavoro parte adesso: per la Palestra si ricorda con che cosa è stata misurata."""
    try:
        if lavoro == "palestra":
            f = _firma_palestra(core)
            with _lock_serve:
                _serve_scrivi({**_serve_leggi(), "palestra": {**f, "t": time.time()}})
    except Exception:  # noqa: BLE001
        log.debug("notte: firma non salvata", exc_info=True)


def saltati() -> list[str]:
    """Per il rapporto del mattino: i lavori che stanotte non servivano."""
    nomi = {"palestra": "Palestra", "rebrain": "Rebrain"}
    return [f"{nomi.get(k, k)}: {v.get('motivo', '')}" for k, v in (_serve_leggi().get("saltati") or {}).items() if time.time() - v.get("t", 0) < RECENTE]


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
        if _R is not None and _R.is_alive() and _passo_ora.get("nome"):
            return {"nome": NOMI_PASSI.get(_passo_ora["nome"], "Notte"), "fase": FASI_PASSI.get(_passo_ora["nome"], ""), "da": _passo_ora.get("da", 0) or time.time()}
    except Exception:  # noqa: BLE001
        log.debug("notte: attivita", exc_info=True)
    return None


# ---------------------------------------------------------------- il giro unico della notte
# Prima c'erano quattro orologi (Palestra, Rebrain, Wiki, più il Sonno qui dentro), ognuno con la sua ora e la sua finestra: la Palestra
# poteva misurare prima che il Sonno avesse imparato, e un lavoro interrotto (riavvio, qualcuno in stanza, modello spento) saltava in
# silenzio, anche per una settimana. Adesso c'è un piano solo, scritto su file: dall'ora di «Sogno REM» i passi si fanno uno alla volta,
# sempre in quest'ordine, e ciò che non finisce resta dovuto: riprende nella stessa notte o, se non c'è più tempo, in quella dopo.
PASSI = ("casa", "sonno", "rebrain", "palestra", "wiki")   # casa = rilettura di Home Assistant (sola lettura, senza modello)
NOMI_PASSI = {"casa": "Casa", "sonno": "Sonno", "rebrain": "Rebrain", "palestra": "Palestra", "wiki": "Wiki"}
FASI_PASSI = {"casa": "rileggo i dispositivi di casa", "sonno": "ripasso la giornata", "rebrain": "riordino i ricordi", "palestra": "mi metto alla prova", "wiki": "ordino gli appunti"}
STIMA = {"casa": 1, "sonno": 15, "rebrain": 15, "palestra": 15, "wiki": 5}   # minuti: valgono finché non c'è una durata misurata nelle notti prima
DECISI = ("fatto", "saltato", "rimandato")
FILE_PIANO = DATA / "notte_piano.json"
_R: threading.Thread | None = None   # il passo in corso
_passo_ora: dict = {}


def _piano_leggi() -> dict:
    try:
        d = json.loads(FILE_PIANO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def _piano_scrivi(d: dict) -> None:
    try:
        tmp = FILE_PIANO.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(FILE_PIANO)
    except OSError:
        log.debug("notte: piano non scritto", exc_info=True)


def _minuti(testo, pred: int) -> int:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(testo or ""))
    return int(m[1]) * 60 + int(m[2]) if m and int(m[1]) < 24 and int(m[2]) < 60 else pred


def finestra(cfg, adesso: datetime) -> tuple[str, float] | None:
    """(notte, fine) se adesso si può lavorare, altrimenti None. Comincia all'ora di «Sogno REM» (`palestra.ora`: è l'unica ora che conta) e dura
    cinque ore, ma si chiude all'ora del rapporto se arriva prima: la mattina il racconto dev'essere completo. La notte prende il nome dal giorno in cui comincia."""
    h0 = _minuti(cfg.get_path("palestra.ora", "02:30"), 150)
    try:
        lunga = max(60, min(600, int(float(cfg.get_path("notte.durata_ore", 5)) * 60)))
    except (TypeError, ValueError):
        lunga = 300
    fino_al_rapporto = (_minuti(cfg.get_path("notte.rapporto_ora", "07:30"), 450) - h0) % 1440
    if 30 <= fino_al_rapporto < lunga:
        lunga = fino_al_rapporto
    for giorni_fa in (0, 1):   # la finestra di oggi, o quella cominciata ieri sera e ancora aperta
        inizio = datetime(adesso.year, adesso.month, adesso.day) - timedelta(days=giorni_fa) + timedelta(minutes=h0)
        if inizio <= adesso < inizio + timedelta(minutes=lunga):
            return f"{inizio:%Y-%m-%d}", (inizio + timedelta(minutes=lunga)).timestamp()
    return None


def _stima(piano: dict, nome: str) -> float:
    """Quanti minuti serve di solito quel passo: la mediana delle ultime cinque notti in cui è finito. Serve a non cominciare ciò che non farebbe in tempo a finire."""
    m = [float(v["passi"][nome]["minuti"]) for v in piano.get("storia") or [] if ((v.get("passi") or {}).get(nome) or {}).get("stato") == "fatto" and v["passi"][nome].get("minuti")][-5:]
    return sorted(m)[len(m) // 2] if m else STIMA[nome]


def _sigla(f) -> str:
    return str(f["id"] if isinstance(f, dict) else f)


def _confronto(ult: dict, prec: dict | None) -> dict:
    """Cosa è cambiato tra due misure complete della Palestra: le prove che passavano e ora no, e quelle tornate a posto. Solo le sigle delle prove."""
    falliti = sorted(_sigla(f) for f in ult.get("falliti") or [])
    e = {"passate": ult.get("passate"), "totale": ult.get("totale"), "falliti": falliti[:12], "peggiorate": [], "tornate": []}
    if prec and prec.get("ok_ids") is not None and prec.get("totale") == ult.get("totale"):
        ok_prima, ok_ora = {str(i) for i in prec["ok_ids"]}, {str(i) for i in ult.get("ok_ids") or []}
        e["peggiorate"] = [i for i in falliti if i in ok_prima][:12]
        e["tornate"] = sorted(_sigla(f) for f in prec.get("falliti") or [] if _sigla(f) in ok_ora)[:12]
    return e


def _chiudi(piano: dict) -> dict:
    """La notte è finita (tutti i passi decisi, o finestra chiusa). Ciò che non è finito resta dovuto alla notte dopo, e il giro entra nella storia:
    le durate servono a stimare quanto tempo ci vuole, e se dopo aver imparato qualche prova è peggiorata la Palestra si rifà una volta per capire se è un caso."""
    passi, domani = piano.setdefault("passi", {}), {}
    for nome in PASSI:
        p = passi.setdefault(nome, {"stato": "da fare"})
        if p.get("stato") not in DECISI:
            p.update(stato="rimandato", motivo=p.get("motivo") or piano.get("attesa") or "la notte è finita prima")
        if p["stato"] == "rimandato" and nome in ("rebrain", "palestra"):   # gli altri passi si rifanno comunque ogni notte
            domani[nome] = {"motivo": p.get("motivo", "")}
    pal = (passi["palestra"].get("esito") or {}) if passi["palestra"]["stato"] == "fatto" else {}
    if pal.get("peggiorate") and not ((piano.get("dovuti") or {}).get("palestra") or {}).get("forza"):   # un solo ricontrollo: niente catene
        domani["palestra"] = {"motivo": f"ricontrollo di {len(pal['peggiorate'])} prove peggiorate", "forza": True, "prove": pal["peggiorate"]}
    voce = {"notte": piano.get("notte"), "passi": {n: {k: p[k] for k in ("stato", "minuti", "motivo") if k in p} for n, p in passi.items()}}
    if pal:
        voce["palestra"] = {k: pal.get(k) for k in ("passate", "totale", "peggiorate", "tornate", "confermate")}
    piano.update(chiusa=True, fine_giro=time.time(), attesa="", domani=domani, storia=((piano.get("storia") or []) + [voce])[-30:])
    log.info("notte: giro del %s chiuso (%s)%s", piano.get("notte"), ", ".join(f"{n} {passi[n]['stato']}" for n in PASSI),
             "; dovuti alla prossima notte: " + ", ".join(domani) if domani else "")
    return piano


def giro_righe(imparato_stanotte: bool = False) -> tuple[list[str], bool]:
    """Per il rapporto del mattino: com'è andato il giro. (righe, c'è qualcosa che vale la pena sapere)."""
    piano = _piano_leggi()
    if not piano.get("notte") or time.time() - piano.get("inizio", 0) > RECENTE:
        return [], False
    passi, righe, da_sapere = piano.get("passi") or {}, [], False
    fatti = [f"{NOMI_PASSI[n]} {max(1, round(passi[n].get('minuti', 0)))} min" for n in PASSI if n != "casa" and (passi.get(n) or {}).get("stato") == "fatto"]
    if fatti:
        righe.append("🌙 Giro della notte, in fila: " + " → ".join(fatti))
    for n in PASSI:
        p = passi.get(n) or {}
        if p.get("stato") in ("rimandato", "incompleto"):
            da_sapere = True
            righe.append(f"⏸ {NOMI_PASSI[n]} non finito: {p.get('motivo') or 'interrotto'}. Lo riprendo la prossima notte, non va perso.")
        elif p.get("stato") in ("da fare", "in corso") and not piano.get("chiusa"):
            da_sapere = True
            righe.append(f"⏳ {NOMI_PASSI[n]}: {'sta ancora lavorando' if p.get('stato') == 'in corso' else 'non ancora cominciato'}" + (f" ({piano['attesa']})" if piano.get("attesa") else ""))
    pal = ((passi.get("palestra") or {}).get("esito") or {}) if (passi.get("palestra") or {}).get("stato") == "fatto" else {}
    dov = ((piano.get("dovuti") or {}).get("palestra") or {}).get("prove") or []
    if pal.get("confermate"):
        da_sapere = True
        righe.append("⚠ Confermato: " + ", ".join(pal["confermate"][:6]) + " falliscono per la seconda notte di fila, non è un caso. Vanno sistemate.")
    elif dov and pal:
        righe.append("✔ Le prove peggiorate ieri notte sono tornate a posto: era un caso.")
    if pal.get("peggiorate"):
        da_sapere = True
        righe.append(f"⚠ {len(pal['peggiorate'])} prove che passavano ora falliscono (" + ", ".join(pal["peggiorate"][:6]) + ")."
                     + (" Può dipendere da ciò che ho imparato stanotte (qui sopra)." if imparato_stanotte else "") + " La prossima notte le riprovo per capire se è un caso.")
    if pal.get("tornate") and not dov:
        righe.append("✔ Tornate a posto: " + ", ".join(pal["tornate"][:6]))
    return righe, da_sapere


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
    try:   # cosa è cambiato in casa stanotte (solo se c'è qualcosa da dire)
        from alisai.config import DATA
        f = DATA / "casa_novita.txt"
        casa = f.read_text(encoding="utf-8").strip() if f.exists() and time.time() - f.stat().st_mtime < 18 * 3600 else ""
    except OSError:
        casa = ""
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
    if casa and not casa.startswith("nessuna novità"):
        novita = True
        righe.append(f"🏠 Casa: {casa}")
    sn = _leggi().get("sonno") or {}
    cv = sn.get("conv") or {}
    lz = (sn.get("lezioni") or {}).get("regole") or []
    if sn and time.time() - sn.get("t", 0) < RECENTE and lz:
        novita = True
        righe.append(f"🎯 Dalle tue correzioni ho ricavato {len(lz)} regola/e che restano (se una non va, cancellala in Impostazioni → Memoria):")
        for t in lz[:3]:
            righe.append(f"      • {t[:120]}")
    if sn and time.time() - sn.get("t", 0) < RECENTE and (sn.get("lezioni") or {}).get("false"):
        righe.append(f"🧹 {sn['lezioni']['false']} frasi che avevo preso per correzioni non lo erano (dette ad altri o capite male): tolte dagli errori da ricordare.")
    if sn and time.time() - sn.get("t", 0) < RECENTE:
        from alisai import mente
        bt = mente.bilancio_testo(sn.get("bilancio") or {})
        if bt:   # da solo non fa partire il messaggio
            righe.append("📈 Bilancio: " + bt.replace("ti hanno corretta", "mi hai corretta").replace("hai imparato", "ho imparato").replace("sbagli", "sbaglio"))
    if sn and time.time() - sn.get("t", 0) < RECENTE and (sn.get("studiate") or sn.get("casa") or cv.get("n")):
        novita = True
        if cv.get("n"):
            righe.append(f"😴 Sonno: ho riletto {cv['n']} conversazioni e ho imparato {cv.get('n_imparate', 0)} cose")
            for t in (cv.get("imparate") or [])[:4]:
                righe.append(f"      • {t[:90]}")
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
    gr, da_sapere = giro_righe(bool(lz or (reb and reb["applicate"])))
    righe += gr
    novita = novita or da_sapere
    for s in saltati():   # non è un guasto: è una scelta, e si dice (da sola non fa partire il messaggio)
        righe.append(f"💤 Saltato perché non serviva · {s}")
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
                self._a_comando()
                self._veglia()
                self._notturno()
                if self.core.cfg.get_path("notte.telegram", True) not in (True, "true", "True", 1):
                    continue
                m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(self.core.cfg.get_path("notte.rapporto_ora", "07:30")))
                h0 = int(m[1]) * 60 + int(m[2]) if m else 450
                adesso = datetime.now()
                if _R is not None and _R.is_alive() and adesso.hour * 60 + adesso.minute < h0 + 40:   # l'ultimo passo sta finendo: il racconto aspetta, così è completo
                    continue
                if h0 <= adesso.hour * 60 + adesso.minute < h0 + 240 and _leggi().get("ultimo") != f"{adesso:%Y-%m-%d}":
                    esito = invia(self.core)
                    log.info("notte: %s", esito)
                    _scrivi({**_leggi(), "ultimo": f"{adesso:%Y-%m-%d}", "esito": esito})   # una sola volta al giorno
            except Exception:  # noqa: BLE001
                log.debug("notte: rapporto", exc_info=True)


    def _ferma_da_min(self) -> float:
        try:
            r = self.core.memory._q("SELECT MAX(quando) AS m FROM cronologia")
            q = float(r[0]["m"] or 0) if r else 0.0
        except Exception:  # noqa: BLE001
            q = 0.0
        return (time.time() - q) / 60 if q else 9999.0

    def _in_voce(self) -> bool:
        dc = getattr(self.core, "discord", None)
        return dc is not None and getattr(dc, "_vc", None) is not None

    def _veglia(self):
        """Di giorno, quando nessuno le parla da qualche minuto: controlla se le frasi annotate come correzioni lo erano davvero.
        Quelle false (dette ad altri, capite male) escono subito dal prompt invece di restarci fino a notte."""
        try:
            from alisai import lezioni, mente
            chi = (self.core.cfg.get("nome_utente", "") or "").strip()
            if not (lezioni.da_verificare(chi) or lezioni.da_verificare("")) or self._ferma_da_min() < 3 or occupata(self.core) or (_G and _G.is_alive()):
                return
            mente.consolida_lezioni(self.core, scadenza=time.time() + 45, solo_controllo=True)
        except Exception:  # noqa: BLE001
            log.debug("veglia: correzioni non controllate", exc_info=True)

    def _a_comando(self):
        """Il giro notturno fatto partire a mano: chi amministra il server scrive `notte_adesso.json` nella cartella dei dati
        (per esempio {"lavori": ["sonno", "rebrain", "palestra"]}; valgono gli stessi passi del giro della notte) e il giro parte appena Alisa è libera, a qualunque ora.
        L'avanzamento sta in `notte_giro.json`. La richiesta scade dopo tre ore."""
        global _G
        if not FILE_ADESSO.exists() or (_G and _G.is_alive()):
            return
        try:
            d = json.loads(FILE_ADESSO.read_text(encoding="utf-8-sig") or "{}")
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        if time.time() - FILE_ADESSO.stat().st_mtime > 3 * 3600:
            FILE_ADESSO.unlink(missing_ok=True)
            _giro_scrivi({"stato": "scaduta", "t": time.time()})
            return
        attesa = occupata(self.core) or ("voce" if self._in_voce() and not d.get("anche_in_voce") else "")
        if attesa:
            _giro_scrivi({"stato": "in attesa", "motivo": attesa, "t": time.time()})
            return
        FILE_ADESSO.unlink(missing_ok=True)
        lavori = [x for x in (d.get("lavori") or ["sonno", "rebrain", "palestra"]) if x in PASSI]
        _G = threading.Thread(target=self._giro, args=(lavori,), daemon=True, name="notte-giro")
        _G.start()

    def _giro(self, lavori: list):
        st = {"stato": "in corso", "inizio": time.time(), "lavori": lavori, "esiti": {}}
        log.info("giro a comando: parte (%s)", ", ".join(lavori))
        for nome in lavori:
            st["passo"], t0 = nome, time.time()
            _giro_scrivi(st)
            try:
                stato, esito = self._esegui(nome)
                esito = {**esito, "minuti": round((time.time() - t0) / 60, 1)}
                if stato != "fatto":
                    esito["stato"] = stato
            except Exception as e:  # noqa: BLE001
                log.warning("giro a comando: %s non riuscito", nome, exc_info=True)
                esito = {"ok": False, "errore": type(e).__name__}
            st["esiti"][nome] = esito
            log.info("giro a comando: %s finito %s", nome, esito)
        st.update(stato="finito", fine=time.time(), passo="")
        _giro_scrivi(st)

    # ------------------------------------------------------------ il giro unico della notte
    def _libera(self) -> str:
        """Perché adesso non si può lavorare (vuoto = via libera): un lavoro alla volta, mai mentre qualcuno la sta usando."""
        o = occupata(self.core)
        if o:
            return f"sta già lavorando ({o})"
        if _G is not None and _G.is_alive():
            return "c'è un giro fatto partire a mano"
        if self._in_voce():
            return "era in una stanza vocale"
        if self._ferma_da_min() < 30:
            return "qualcuno la stava usando"
        return ""

    def _spento(self, nome: str) -> str:
        """Perché quel passo non si fa per scelta di chi la usa (vuoto = si fa)."""
        c, si = self.core.cfg.get_path, (True, "true", "True", 1)
        if nome == "palestra" and c("palestra.attiva", True) not in si:
            return "spenta nelle impostazioni"
        if nome == "rebrain" and not (c("rebrain.attivo", True) in si and c("rebrain.notte", True) in si):
            return "spento nelle impostazioni"
        if nome == "wiki" and c("wiki.attiva", True) not in si:
            return "spenta nelle impostazioni"
        return ""

    def _non_serve(self, piano: dict, nome: str, adesso: datetime) -> str:
        """Perché stanotte quel passo non serve (vuoto = serve). Nessuno di questi controlli accende il modello."""
        if nome == "sonno":
            return "già fatto oggi" if _leggi().get("sonno_ultimo") == f"{adesso:%Y-%m-%d}" else ""
        if nome in ("palestra", "rebrain"):
            dov = (piano.get("dovuti") or {}).get(nome)
            if dov and dov.get("forza"):   # il ricontrollo dopo un peggioramento: si fa e basta, una volta
                return ""
            si, motivo = serve(self.core, nome, adesso, ogni_notte=bool(dov))
            return "" if si else (motivo or "non serviva")
        return ""

    def _notturno(self, adesso: datetime | None = None):
        """Chiamato ogni minuto. Fa partire il prossimo passo del giro, uno alla volta e nell'ordine di PASSI; quello che non serve o è spento
        si decide subito, senza aspettare. Il piano sta su file: dopo un riavvio si riparte dal passo rimasto a metà."""
        global _R
        if _R is not None and _R.is_alive():
            return
        adesso = adesso or datetime.now()
        piano, fin = _piano_leggi(), finestra(self.core.cfg, adesso)
        prima = json.dumps(piano, sort_keys=True, default=str)
        if fin is None or piano.get("notte") != fin[0]:
            if piano.get("notte") and not piano.get("chiusa"):
                piano = _chiudi(piano)
            if fin is not None:
                piano = {"notte": fin[0], "inizio": adesso.timestamp(), "passi": {n: {"stato": "da fare"} for n in PASSI}, "attesa": "",
                         "dovuti": piano.get("domani") or {}, "storia": piano.get("storia") or [], "wiki_sett": piano.get("wiki_sett", "")}
                log.info("notte: comincia il giro del %s%s", fin[0], " (dovuti da ieri: " + ", ".join(piano["dovuti"]) + ")" if piano["dovuti"] else "")
        if fin is not None and not piano.get("chiusa"):
            ora, parte = adesso.timestamp(), ""
            for nome in PASSI:
                p = piano["passi"].setdefault(nome, {"stato": "da fare"})
                if p["stato"] == "in corso":   # il programma è stato riavviato a metà di questo passo: si riprende da qui
                    p.update(stato="incompleto", motivo="interrotto da un riavvio", riprova=0)
                if p["stato"] in DECISI:
                    continue
                if p["stato"] == "incompleto" and p.get("tentativi", 0) >= 3:
                    p["stato"] = "rimandato"
                    continue
                motivo = self._spento(nome) or self._non_serve(piano, nome, adesso)
                if motivo:
                    p.update(stato="saltato", motivo=motivo)
                    continue
                if ora + _stima(piano, nome) * 60 > fin[1]:
                    p.update(stato="rimandato", motivo=p.get("motivo") or f"non c'era più tempo (servono circa {max(1, round(_stima(piano, nome)))} minuti)")
                    continue
                if p["stato"] == "incompleto" and ora < p.get("riprova", 0):
                    piano["attesa"] = f"riprovo {NOMI_PASSI[nome]} tra qualche minuto"
                    break
                piano["attesa"] = "" if nome == "casa" else self._libera()   # la rilettura di casa non usa il modello: non aspetta nessuno
                if not piano["attesa"]:
                    parte = nome
                break
            else:
                piano = _chiudi(piano)
            if parte:
                p = piano["passi"][parte]
                p.update(stato="in corso", t0=time.time(), tentativi=p.get("tentativi", 0) + 1)
                _piano_scrivi(piano)
                _R = threading.Thread(target=self._passo, args=(parte, fin[1]), daemon=True, name="notte-" + parte)
                _R.start()
                return
        if json.dumps(piano, sort_keys=True, default=str) != prima:
            _piano_scrivi(piano)

    def _passo(self, nome: str, fine: float):
        """Un passo del giro, nel suo filo: lo fa, e scrive nel piano com'è andata."""
        t0 = time.time()
        _passo_ora.update(nome=nome, da=t0)
        log.info("notte: %s comincia", NOMI_PASSI[nome])
        try:
            stato, esito = self._esegui(nome, fine)
        except Exception as e:  # noqa: BLE001
            log.warning("notte: %s non riuscito", nome, exc_info=True)
            stato, esito = "incompleto", {"motivo": f"errore ({type(e).__name__})"}
        finally:
            _passo_ora.clear()
        piano = _piano_leggi()
        p = piano.setdefault("passi", {}).setdefault(nome, {})
        p.update(stato=stato, t1=time.time(), minuti=round((time.time() - t0) / 60, 1), esito={k: v for k, v in esito.items() if k != "motivo"})
        p.pop("motivo", None)
        if esito.get("motivo"):
            p["motivo"] = str(esito["motivo"])[:120]
        if stato == "incompleto":
            p["riprova"] = time.time() + 600   # non subito: se il modello non risponde, tra dieci minuti può essere tornato
        _piano_scrivi(piano)
        log.info("notte: %s %s in %.1f minuti%s", NOMI_PASSI[nome], stato, p["minuti"], f" ({p['motivo']})" if p.get("motivo") else "")

    @staticmethod
    def _attendi(ogg, fine: float):
        th = ogg.th
        while th is not None and th.is_alive() and time.time() < fine:
            th.join(5)

    def _esegui(self, nome: str, fine: float = 0) -> tuple[str, dict]:
        """Fa un passo fino in fondo e dice com'è andata: («fatto» | «saltato» | «incompleto», esito). Lo usano il giro della notte e quello a comando.
        «incompleto» vuol dire che va ripreso: non partito (modello non raggiungibile), o fermato a metà."""
        t0 = time.time()
        if nome == "casa":
            from alisai.tools.casa import _ha, aggiorna_mappa_notturna
            try:
                _ha()
            except RuntimeError:   # Home Assistant non configurato: niente da leggere
                return "saltato", {"motivo": "Home Assistant non è collegato"}
            testo = aggiorna_mappa_notturna()
            (DATA / "casa_novita.txt").write_text(testo, encoding="utf-8")
            log.info("casa: %s", testo)
            return "fatto", {}
        if nome == "sonno":
            from alisai import mente
            if mente._backend(self.core) is None:   # senza modello lo studio non impara niente e segnerebbe la giornata come studiata
                return "incompleto", {"ok": False, "errore": "modello non raggiungibile", "motivo": "il modello non rispondeva"}
            self._studia(datetime.now())
            so = _leggi().get("sonno", {})
            return "fatto", {"imparate": so.get("n_imparate", 0), "conversazioni": so.get("conv", {}).get("n", 0), "da_conversazioni": so.get("conv", {}).get("n_imparate", 0),
                             "correzioni_viste": so.get("lezioni", {}).get("viste", 0), "regole": len(so.get("lezioni", {}).get("regole", []))}
        from alisai import palestra, rebrain, wiki
        if nome == "palestra":
            ogg = palestra.get(self.core)
            complete = [c for c in palestra.carica(True)["corse"] if c.get("completa")]
            r = ogg.avvia(False)
            if not r.get("ok"):
                return "incompleto", {"ok": False, "errore": str(r.get("errore", ""))[:80], "motivo": str(r.get("errore", "non partita"))[:80]}
            self._attendi(ogg, time.time() + 100 * 60)
            corse = palestra.carica(True)["corse"]
            ult = corse[-1] if corse and corse[-1].get("t", 0) >= int(t0) - 5 else None
            if ogg.th is not None and ogg.th.is_alive() or not ult or not ult.get("completa"):
                return "incompleto", {"ok": True, "errore": "", "motivo": "le prove si sono fermate a metà"}
            fatto(self.core, "palestra")   # solo adesso: una misura a metà non vale come fatta
            esito = _confronto(ult, complete[-1] if complete else None)
            da_ricontrollare = ((_piano_leggi().get("dovuti") or {}).get("palestra") or {}).get("prove") or []
            if da_ricontrollare:
                esito["confermate"] = [i for i in da_ricontrollare if i in esito["falliti"]]
            return "fatto", {"ok": True, "errore": "", **esito}
        if nome == "rebrain":
            ogg = rebrain.get(self.core)
            r = ogg.avvia(str(self.core.cfg.get("nome_utente") or "l'utente"), notturna=True)
            if not r.get("ok"):
                return "incompleto", {"ok": False, "errore": str(r.get("errore", ""))[:80], "motivo": str(r.get("errore", "non partito"))[:80]}
            self._attendi(ogg, time.time() + 90 * 60)
            if ogg.th is not None and ogg.th.is_alive():
                return "incompleto", {"ok": True, "errore": "", "motivo": "non ha finito in un'ora e mezza"}
            sm = ogg.sommario_notte() or {}
            return "fatto", {"ok": True, "errore": "", "applicate": len(sm.get("applicate") or []), "scartate": len(sm.get("scartate") or []), "da_decidere": len(sm.get("da_decidere") or [])}
        if nome == "wiki":
            ogg, adesso = wiki.get(self.core), datetime.now()
            settimana = adesso.weekday() == 6 and _piano_leggi().get("wiki_sett") != f"{adesso:%G-%V}"   # la domenica, una volta: il riepilogo della settimana
            r = ogg.avvia(settimana=settimana)
            if not r.get("ok"):
                return "incompleto", {"ok": False, "errore": str(r.get("errore", ""))[:80], "motivo": str(r.get("errore", "non partita"))[:80]}
            self._attendi(ogg, time.time() + 60 * 60)
            fase = str(ogg.stato.get("fase", ""))
            if ogg.th is not None and ogg.th.is_alive() or fase.startswith("errore"):
                return "incompleto", {"ok": True, "errore": "", "motivo": fase[:80] or "non ha finito in un'ora"}
            if settimana:
                _piano_scrivi({**_piano_leggi(), "wiki_sett": f"{adesso:%G-%V}"})
            return "fatto", {"ok": True, "errore": "", "nota": fase[:80]}
        return "saltato", {"motivo": "passo sconosciuto"}

    def _studia(self, adesso):
        """Lo studio vero e proprio (di notte, o subito nel giro a comando)."""
        from alisai import mente
        esito = {}
        try:
            esito = mente.studia_coda(self.core, scadenza=time.time() + 40 * 60)
        except Exception:  # noqa: BLE001
            log.warning("sonno: studio non riuscito", exc_info=True)
        conv = {}
        try:   # poi le conversazioni intere di chi è di casa (app, telefono, dispositivi)
            conv = mente.studia_conversazioni(self.core, scadenza=time.time() + 30 * 60)
        except Exception:  # noqa: BLE001
            log.warning("sonno: conversazioni non rilette", exc_info=True)
        lez, bil = {}, {}
        try:   # le correzioni ricevute diventano regole che restano (poche, e si vedono nel rapporto)
            lez = mente.consolida_lezioni(self.core, scadenza=time.time() + 10 * 60)
        except Exception:  # noqa: BLE001
            log.warning("sonno: correzioni non riviste", exc_info=True)
        try:   # il bilancio: quanto sbaglia e quanto impara, questa settimana e quella prima (solo conteggi)
            bil = mente.bilancio(self.core)
        except Exception:  # noqa: BLE001
            log.warning("sonno: bilancio non fatto", exc_info=True)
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
        _scrivi({**_leggi(), "sonno_ultimo": f"{adesso:%Y-%m-%d}", "sonno": {"t": time.time(), **(esito or {}), "n_imparate": len((esito or {}).get("imparate", [])), "imparate": (esito or {}).get("imparate", [])[:8], "casa": casa,
                                                                        "lezioni": {"viste": lez.get("viste", 0), "false": lez.get("false", 0), "regole": lez.get("regole", [])[:5]}, "bilancio": bil,
                                                                        "conv": {"n": conv.get("conversazioni", 0), "n_imparate": len(conv.get("imparate", [])), "imparate": conv.get("imparate", [])[:8]}}})


_N: Notte | None = None


def get(core) -> Notte:
    global _N
    if _N is None:
        _N = Notte(core)
    return _N
