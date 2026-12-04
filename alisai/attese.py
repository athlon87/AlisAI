"""«Cosa aspetta te»: tutto ciò che chiede una decisione dell'utente, in un solo elenco.

Ogni voce è {id, tipo, titolo, dettaglio, dove, peso}. `dove` dice alla pagina dove portare («imp:Rebrain» = Impostazioni > Rebrain,
«skill» = le nuove abilità da approvare, «casa» = chiedere a Alisa). Nei titoli e nei dettagli ci sono solo conteggi e nomi di
componenti: mai nomi di persone, mai testi di conversazioni, mai il contenuto di un promemoria.

Le voci del proprietario (Rebrain di tutti, Palestra, Diario, Salute, skill, promemoria, casa) le vede solo lui;
gli altri vedono soltanto le proposte di Rebrain che li riguardano.
"""
from __future__ import annotations

import json
import logging
import re
import time

from alisai.config import DATA, PENDING

log = logging.getLogger("attese")
FILE_LETTO = DATA / "attese_letto.json"   # quando il proprietario ha guardato il Diario: gli errori gravi sono «non letti» solo dopo
FINESTRA_GRAVI = 3 * 86400
_cache: dict = {}


def _plurale(n: int, uno: str, molti: str) -> str:
    return f"{n} {uno if n == 1 else molti}"


def _voce(tipo: str, titolo: str, dettaglio: str, dove: str, peso: int, femminile: bool = False) -> dict:
    return {"id": tipo, "tipo": tipo, "titolo": titolo, "dettaglio": dettaglio, "dove": dove, "peso": peso, "f": femminile}


def _letto() -> dict:
    try:
        return json.loads(FILE_LETTO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def segna_letto(tipo: str) -> bool:
    """Il proprietario ha guardato quella voce (oggi solo «diario»): da adesso non conta più."""
    if tipo not in ("diario", "chiamata"):
        return False
    d = _letto()
    d[tipo] = time.time()
    try:
        FILE_LETTO.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        return False
    _cache.clear()
    return True


# ---------------------------------------------------------------- le fonti (ognuna può mancare senza rompere le altre)
def _rebrain(core, utente: str, proprietario: bool) -> dict | None:
    from alisai import rebrain
    r = rebrain.get(core)
    with r.lock:
        nuove = [p for p in r.d["proposte"] if p.get("stato") == "nuova" and (proprietario or (bool(utente) and p.get("chi", "") == utente))]
    if not nuove:
        return None
    alte = sum(1 for p in nuove if r._rischio(p) >= 3)
    det = f"{_plurale(alte, 'a rischio alto', 'a rischio alto')}, da guardare con calma" if alte else "tutte a rischio basso o medio"
    return _voce("rebrain", _plurale(len(nuove), "proposta di Rebrain da approvare", "proposte di Rebrain da approvare"), det, "imp:Rebrain", 3 if alte else 2, True)


def _palestra(core) -> dict | None:
    from alisai import palestra
    nuove = [p for p in palestra.carica()["proposte"] if p.get("stato") == "nuova"]
    if not nuove:
        return None
    return _voce("palestra", _plurale(len(nuove), "regola della Palestra da approvare", "regole della Palestra da approvare"),
                 "nate dalle prove di stile e di strumenti", "imp:Palestra", 2, True)


def _skill(core) -> dict | None:
    try:
        nomi = sorted(p.stem for p in PENDING.glob("*.py"))
    except OSError:
        return None
    if not nomi:
        return None
    return _voce("skill", _plurale(len(nomi), "nuova abilità da approvare", "nuove abilità da approvare"),
                 ", ".join(nomi[:3]) + ("…" if len(nomi) > 3 else ""), "skill", 3, True)


def _promemoria(core) -> dict | None:
    scaduti = core.memory.due_reminders()
    if not scaduti:
        return None
    return _voce("promemoria", _plurale(len(scaduti), "promemoria scaduto", "promemoria scaduti"), "non ancora detti", "chat", 3)


def _casa(core) -> dict | None:
    n = int(getattr(core, "scoperte_aperte", 0) or 0)
    if not n:
        return None
    return _voce("casa", _plurale(n, "dispositivo nuovo trovato da Home Assistant", "dispositivi nuovi trovati da Home Assistant"),
                 "chiedimi di aiutarti a configurarlo", "casa", 1)


def _salute(core) -> dict | None:
    from alisai import salute
    rossi = sorted(c.get("nome", "") for c in list(salute._cache.values()) if c.get("stato") == "errore")   # solo l'ultimo esito: non lancia controlli
    if not rossi:
        return None
    return _voce("salute", _plurale(len(rossi), "componente non funziona", "componenti non funzionano"),
                 ", ".join(rossi[:3]) + ("…" if len(rossi) > 3 else ""), "imp:Diagnostica", 3)


def _diario(core) -> dict | None:
    from alisai import diario
    da = max(time.time() - FINESTRA_GRAVI, float(_letto().get("diario", 0)))
    n = sum(1 for e in diario.eventi("grave", limite=200)["eventi"] if e.get("ultima", 0) > da)
    if not n:
        return None
    return _voce("diario", _plurale(n, "errore grave non letto", "errori gravi non letti"), "nel Diario, con il perché e come rimediare", "imp:Diario", 3)


def _costi(core) -> dict | None:
    """Un tetto di spesa all'80 % o raggiunto (solo nomi di servizi e percentuali, mai cifre di conversazioni)."""
    from alisai import costi
    s = costi.stato(core.cfg)
    if not s.get("attivo") or s["livello"] == "ok":
        return None
    peggio = max(s["limiti"], key=lambda x: x["pct"])
    cosa = "su tutti i servizi" if peggio["scope"] == "totale" else f"su {peggio['nome']}"
    per = {"giorno": "di oggi", "mese": "del mese", "richieste": "delle richieste di oggi"}[peggio["periodo"]]
    esaurito = s["livello"] == "esaurito"
    return _voce("costi", "Budget finito: uso il cervello locale" if esaurito else "Budget vicino al tetto",
                 f"Tetto {per} {cosa} al {round(peggio['pct'] * 100)} %", "costi", 3 if esaurito else 2)


def _chiamata(core) -> dict | None:
    from alisai import chiamata_appr
    r = chiamata_appr.ultimo_non_letto(float(_letto().get("chiamata", 0) or 0))
    if not r:
        return None
    return _voce("chiamata", "Riepilogo dell'ultima chiamata con un'altra IA", r["testo"][:160], "imp:Parla con un'altra IA", 1)


FONTI_PROPRIETARIO = (_palestra, _skill, _promemoria, _casa, _salute, _diario, _costi, _chiamata)


def raccogli(core, utente: str = "", proprietario: bool = True) -> list[dict]:
    """Le voci che aspettano una decisione, le più importanti per prime."""
    voci: list[dict] = []
    try:
        v = _rebrain(core, utente, proprietario)
        if v:
            voci.append(v)
    except Exception:  # noqa: BLE001
        log.debug("attese: rebrain", exc_info=True)
    if proprietario:
        for f in FONTI_PROPRIETARIO:
            try:
                v = f(core)
                if v:
                    voci.append(v)
            except Exception:  # noqa: BLE001
                log.debug("attese: %s", f.__name__, exc_info=True)
    voci.sort(key=lambda v: -v["peso"])
    return voci


def quadro(core, utente: str = "", proprietario: bool = True, forza: bool = False) -> dict:
    """{voci, conteggio}; in cache per 15 secondi (la telemetria lo chiede ogni 8)."""
    k = (utente, proprietario)
    c = _cache.get(k)
    if c and not forza and time.time() - c[0] < 15:
        return c[1]
    voci = raccogli(core, utente, proprietario)
    q = {"voci": voci, "conteggio": len(voci)}
    _cache[k] = (time.time(), q)
    return q


def conteggio(core) -> int:
    """Quante voci aspettano il proprietario (per la telemetria e per il saluto)."""
    try:
        return quadro(core)["conteggio"]
    except Exception:  # noqa: BLE001
        log.debug("attese: conteggio", exc_info=True)
        return 0


def _a_parole(v: dict) -> str:
    """Il titolo con il numero in lettere («due proposte di Rebrain da approvare»): le risposte si leggono a voce."""
    from alisai.saluti import parole
    return re.sub(r"^\d+", lambda m: "un" if m.group(0) == "1" and not v.get("f") else parole(int(m.group(0)), bool(v.get("f"))), v["titolo"])


def a_voce(voci: list[dict], quante: int = 3) -> str:
    """La risposta breve da dire: quante sono e le prime voci."""
    from alisai.saluti import parole
    if not voci:
        return "Niente: non c'è nessuna decisione che aspetta te."
    n = len(voci)
    testa = "; ".join(_a_parole(v) for v in voci[:quante])
    resto = f", più altre {parole(n - quante, True)}" if n > quante else ""
    apertura = "Una cosa aspetta te" if n == 1 else f"{parole(n, True).capitalize()} cose aspettano te"
    return f"{apertura}: {testa}{resto}. Le trovi nella scheda «Cosa aspetta te»."
