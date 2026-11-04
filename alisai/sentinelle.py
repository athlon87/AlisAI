"""Sentinelle: controlli periodici in background che avvisano da soli (meteo, traffico, spedizioni, mail, calendari, monitor, n8n).

Ogni avviso ha una gravità:
  grave      -> subito, anche di notte (app + Telegram con suono + telefono): passa da core.alert()
  attenzione -> subito ma in silenzio (Telegram senza suono, app) se non è orario silenzioso; di notte aspetta il riepilogo
  info       -> solo nel riepilogo (un messaggio al giorno) e nella pagina Flussi
Niente raffiche: ogni avviso ha una chiave e non si ripete prima di `ripeti_h` ore (anche dopo un riavvio: lo stato sta in dati/sentinelle.json).

PRIVACY: la posta e il calendario si leggono SOLO (IMAP in sola lettura, intestazioni, mai il corpo delle mail) e il contenuto non esce dal
computer: su Telegram va solo una riga già oscurata dallo scudo (privacy.proteggi). Meteo e traffico mandano ai servizi esterni solo
coordinate arrotondate (circa 1 km), mai indirizzi."""
from __future__ import annotations

import email
import imaplib
import json
import logging
import re
import threading
import time
from datetime import date, datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime

import requests

from alisai import privacy, servizi
from alisai.config import DATA

log = logging.getLogger("sentinelle")
FILE = DATA / "sentinelle.json"
GRAVITA = ("info", "attenzione", "grave")
ICONE = {"meteo": "⛈", "traffico": "🚗", "consegne": "📦", "mail": "✉", "calendari": "📅", "monitor": "🖥", "n8n": "🔗", "prova": "🧪"}
NOMI = {"meteo": "Meteo", "traffico": "Traffico", "consegne": "Spedizioni", "mail": "Mail importanti", "calendari": "Calendari",
        "monitor": "Problemi del server", "n8n": "Eventi da n8n"}
# fonti che girano da sole: (attiva di default, ogni quanti minuti)
FONTI = {"meteo": (True, 60), "traffico": (False, 15), "consegne": (True, 30), "mail": (True, 10), "calendari": (True, 5)}
PROVIDER_MAIL = {"gmail.com", "googlemail.com", "libero.it", "outlook.com", "hotmail.com", "hotmail.it", "yahoo.it", "yahoo.com", "icloud.com", "live.it", "tiscali.it", "virgilio.it"}
IMPORTANTE = re.compile(r"urgent\w*|important\w*|scadenz\w*|sollecit\w*|ultimo\s+avviso|diffida|pagament\w*\s+(?:non\s+riuscit\w*|rifiutat\w*|fallit\w*)|"
                        r"fattura|bolletta|accesso\s+non\s+riconosciut\w*|nuovo\s+accesso|convocazion\w*|colloquio|multa|rimborso|"
                        r"password\s+reimpostat\w*|sicurezza\s+dell.account", re.I)
SPEDIZIONI = ("amazon", "deliveroo", "glovo", "justeat", "brt", "gls", "dhl", "poste", "sda", "ups", "fedex", "tnt", "inpost")
S_OGGI = re.compile(r"in\s+consegna\s+oggi|arriva\s+oggi|consegna\s+prevista\s+oggi|out\s+for\s+delivery|sar[àa]\s+consegnat\w*\s+oggi|in\s+arrivo\s+oggi|in\s+consegna", re.I)
S_RITARDO = re.compile(r"ritard\w*|problema\s+con\s+la\s+consegna|consegna\s+non\s+riuscita|mancata\s+consegna|delayed", re.I)
S_FATTA = re.compile(r"consegnat\w*|delivered", re.I)
S_SPEDITO = re.compile(r"spedit\w*|shipped|affidat\w*\s+al\s+corriere|in\s+transito", re.I)


# ---------------------------------------------------------------- utilità
def _hdr(v) -> str:
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:  # noqa: BLE001
        return v or ""


def _mask(t: str, n: int = 90) -> str:
    """Testo oscurato dallo scudo privacy (email, telefoni, IBAN, indirizzi, nomi di casa) e accorciato."""
    t = re.sub(r"\s+", " ", t or "").strip()
    t, _ = privacy.proteggi(t, "sentinella", registra_uscita=False)
    return t if len(t) <= n else t[: n - 1] + "…"


def _imap(utente: str):
    a = servizi.get("gmail", utente)
    if not a.get("email") or not a.get("password_app"):
        raise RuntimeError("Gmail non collegato")
    m = imaplib.IMAP4_SSL("imap.gmail.com", timeout=20)
    m.login(a["email"], a["password_app"].replace(" ", ""))
    m.select("INBOX", readonly=True)   # sola lettura: non segna nulla come letto, non cancella, non sposta
    return m


def _intestazioni(m, ids, tempo_max_h: float):
    """[(uid, mittente, oggetto, età in ore, non letta, newsletter)] — solo intestazioni, mai il corpo del messaggio."""
    out = []
    adesso = datetime.now().astimezone()
    for i in ids:
        _, d = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE LIST-UNSUBSCRIBE)] FLAGS)")
        if not d or not d[0] or not isinstance(d[0], tuple):
            continue
        msg = email.message_from_bytes(d[0][1])
        try:
            eta = (adesso - parsedate_to_datetime(msg["date"]).astimezone()).total_seconds() / 3600
        except Exception:  # noqa: BLE001
            eta = 0.0
        if eta > tempo_max_h:
            continue
        out.append((i.decode(), _hdr(msg["from"]), _hdr(msg["subject"]), eta, b"\\Seen" not in d[0][0], bool(msg["list-unsubscribe"])))
    return out


def _origine(mittente: str) -> str:
    """Di chi è la mail, senza nomi di persone: il dominio se è un'azienda, altrimenti «una persona»."""
    m = re.search(r"@([\w.-]+)", mittente or "")
    dom = (m.group(1).lower() if m else "")
    return "una persona" if not dom or dom in PROVIDER_MAIL else dom.split(".")[-2] if dom.count(".") else dom


def _ora_hm(s: str, predef: str) -> tuple[int, int]:
    try:
        h, mi = str(s).strip().split(":")
        return max(0, min(23, int(h))), max(0, min(59, int(mi)))
    except Exception:  # noqa: BLE001
        h, mi = predef.split(":")
        return int(h), int(mi)


class Sentinelle:
    def __init__(self, core):
        self.core = core
        self.lock = threading.RLock()
        self.stato = self._leggi()
        self._zona: tuple[float, float, str] | None = None
        self._zona_k: tuple = ()
        self._ultimo_run: dict[str, float] = {}

    # ---------------------------------------------------------------- configurazione
    def c(self, chiave: str, predef=None):
        return self.core.cfg.get_path(f"sentinelle.{chiave}", predef)

    def attiva(self, fonte: str) -> bool:
        return bool(self.c("attive", True)) and bool(self.c(f"{fonte}.attiva", FONTI.get(fonte, (True, 0))[0]))

    def ogni_min(self, fonte: str) -> float:
        try:
            return max(1.0, float(self.c(f"{fonte}.ogni_min", FONTI[fonte][1])))
        except (TypeError, ValueError):
            return float(FONTI[fonte][1])

    def adesso(self) -> datetime:
        try:
            from zoneinfo import ZoneInfo
            return datetime.now(ZoneInfo(str(self.c("fuso", "Europe/Rome"))))
        except Exception:  # noqa: BLE001
            return datetime.now()

    def in_silenzio(self, ora: datetime | None = None) -> bool:
        ora = ora or self.adesso()
        da, a = _ora_hm(self.c("silenzio_da", "22:30"), "22:30"), _ora_hm(self.c("silenzio_a", "07:30"), "07:30")
        x, d, f = (ora.hour, ora.minute), da, a
        return (d <= x or x < f) if d > f else (d <= x < f)

    # ---------------------------------------------------------------- stato su disco
    def _leggi(self) -> dict:
        try:
            s = json.loads(FILE.read_text(encoding="utf-8"))
            if isinstance(s, dict):
                s.setdefault("visti", {}), s.setdefault("coda", []), s.setdefault("log", []), s.setdefault("fonti", {})
                return s
        except (OSError, ValueError):
            pass
        return {"visti": {}, "coda": [], "log": [], "fonti": {}, "riepilogo": ""}

    def _salva(self):
        with self.lock:
            adesso = time.time()
            self.stato["visti"] = {k: v for k, v in self.stato["visti"].items() if adesso - v < 8 * 86400}
            self.stato["log"] = self.stato["log"][-120:]
            tmp = FILE.with_suffix(".tmp")
            try:
                tmp.write_text(json.dumps(self.stato, ensure_ascii=False), encoding="utf-8")
                tmp.replace(FILE)
            except OSError:
                log.debug("stato sentinelle non salvato", exc_info=True)

    # ---------------------------------------------------------------- consegna
    def emetti(self, fonte: str, gravita: str, testo: str, chiave: str, utente: str = "", ripeti_h: float = 24, solo_app: bool = False) -> str:
        """Registra e consegna un avviso (una sola volta per chiave). Ritorna come è stato consegnato ('' = già visto).
        solo_app=True: resta dentro il computer (app), per testi con dati riservati o dubbi che nessuno può confermare."""
        gravita = gravita if gravita in GRAVITA else "info"
        with self.lock:
            k = f"{fonte}:{chiave}"
            if time.time() - self.stato["visti"].get(k, 0) < ripeti_h * 3600:
                return ""
            self.stato["visti"][k] = time.time()
        icona = ICONE.get(fonte, "•")
        riga = f"{icona} {testo}"
        voce = {"t": time.time(), "fonte": fonte, "gravita": gravita, "testo": testo, "utente": utente}
        if solo_app:
            voce["consegna"] = "solo nell'app (dati riservati o dubbi: non esce)"
            self.core.broadcast({"type": "alert", "text": riga + " (non inoltrato: contiene dati riservati)"})
        elif gravita == "grave":
            voce["consegna"] = "subito (con suono)"
            self.core.alert(riga, key=f"sent-{k}", every_h=ripeti_h)
        elif gravita == "attenzione" and not self.in_silenzio():
            voce["consegna"] = "subito (in silenzio)"
            self._consegna(riga, utente, fonte, gravita)
        else:
            voce["consegna"] = "nel riepilogo"
            with self.lock:
                self.stato["coda"].append(voce)
        with self.lock:
            self.stato["log"].append(voce)
        self._salva()
        return voce["consegna"]

    def _consegna(self, riga: str, utente: str, fonte: str, gravita: str):
        """App (solo i client di quella persona) + Telegram senza suono. Il testo è già oscurato."""
        for c in list(self.core.clients.values()):
            if not utente or not c.user or c.user == utente:
                try:
                    c.send({"type": "alert", "text": riga})
                except Exception:  # noqa: BLE001
                    pass
        try:
            from alisai import telegram
            privacy.registra("Telegram (sentinella)", riga, {}, f"{fonte}/{gravita}, senza suono")
            telegram.invia(riga, utente=utente, silenzioso=True)
        except Exception:  # noqa: BLE001
            log.debug("sentinella non inviata su Telegram", exc_info=True)

    def nota_monitor(self, testo: str):
        """core.alert() ha già consegnato un problema del server (grave): qui lo si annota nel quadro."""
        if not (self.c("attive", True) and self.c("monitor.attiva", True)):
            return
        with self.lock:
            self.stato["log"].append({"t": time.time(), "fonte": "monitor", "gravita": "grave", "testo": testo[:300], "utente": "",
                                      "consegna": "subito (con suono)"})
            f = self.stato["fonti"].setdefault("monitor", {})
            f.update(ultimo=time.time(), esito="ok", avvisi=f.get("avvisi", 0) + 1)
        self._salva()

    def riepilogo_se_ora(self):
        ora = self.adesso()
        oggi = ora.strftime("%Y-%m-%d")
        with self.lock:
            coda = [v for v in self.stato["coda"] if time.time() - v["t"] < 30 * 3600]
            self.stato["coda"] = coda
            if not coda or self.stato.get("riepilogo") == oggi or self.in_silenzio(ora):
                return
            if (ora.hour, ora.minute) < _ora_hm(self.c("riepilogo_ora", "08:00"), "08:00"):
                return
            self.stato["coda"], self.stato["riepilogo"] = [], oggi
        gruppi: dict[str, list] = {}
        for v in coda:
            gruppi.setdefault(v.get("utente", ""), []).append(v)
        for utente, voci in gruppi.items():
            righe = [f"{ICONE.get(v['fonte'], '•')} {v['testo']}" for v in voci[:25]]
            testo = f"Riepilogo di AlisAI ({len(voci)} novità)\n" + "\n".join(righe)
            try:
                from alisai import telegram
                privacy.registra("Telegram (riepilogo sentinelle)", testo, {}, "senza suono")
                telegram.invia(testo, utente=utente, silenzioso=True)
            except Exception:  # noqa: BLE001
                log.debug("riepilogo non inviato", exc_info=True)
        self._salva()

    # ---------------------------------------------------------------- ciclo
    def loop(self):
        if self.core.stop.wait(40):
            return
        while not self.core.stop.wait(20):
            for fonte in FONTI:
                if self.core.stop.is_set():
                    return
                if self.attiva(fonte) and time.time() - self._ultimo_run.get(fonte, 0) >= self.ogni_min(fonte) * 60:
                    self.esegui(fonte)
            try:
                if self.c("attive", True):
                    self.riepilogo_se_ora()
            except Exception:  # noqa: BLE001
                log.exception("riepilogo sentinelle")

    def esegui(self, fonte: str) -> dict:
        """Un controllo. Ritorna {esito, avvisi: [...]}; non solleva mai eccezioni."""
        self._ultimo_run[fonte] = time.time()
        t0, consegnati, trovati, esito = time.time(), 0, [], "ok"
        try:
            trovati = getattr(self, f"_controlla_{fonte}")() or []
            for a in trovati:
                if self.emetti(fonte, a["gravita"], a["testo"], a["chiave"], a.get("utente", ""), a.get("ripeti_h", 24)):
                    consegnati += 1
        except Exception as ex:  # noqa: BLE001
            esito = f"errore: {str(ex)[:120]}"
            log.warning("sentinella %s: %s", fonte, esito, exc_info=log.isEnabledFor(logging.DEBUG))
        with self.lock:
            f = self.stato["fonti"].setdefault(fonte, {})
            f.update(ultimo=time.time(), esito=esito, durata=round(time.time() - t0, 1), trovati=len(trovati),
                     avvisi=f.get("avvisi", 0) + consegnati)
        self._salva()
        return {"esito": esito, "avvisi": [{k: a[k] for k in ("gravita", "testo")} for a in trovati]}

    # ---------------------------------------------------------------- METEO
    def zona(self) -> tuple[float, float, str]:
        """Coordinate GENERICHE della zona di casa (arrotondate a ~1 km) e nome della città: è tutto ciò che esce verso il servizio meteo."""
        citta = str(self.core.cfg.get("citta", "Roma"))
        prov = str(self.c("zona_provincia", "") or "").strip()
        k = (citta, prov, str(self.c("zona_lat", "")), str(self.c("zona_lon", "")))
        if self._zona and self._zona_k == k:
            return self._zona
        self._zona_k = k
        try:
            lat, lon = float(self.c("zona_lat", "")), float(self.c("zona_lon", ""))
        except (TypeError, ValueError):
            privacy.registra("meteo (Open-Meteo)", f"{citta} ({prov})" if prov else citta, {}, "esce solo il nome di città e provincia")
            g = requests.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": citta, "count": 20, "language": "it"}, timeout=10).json()
            ris = [r for r in g.get("results") or [] if r.get("country_code", "IT") == "IT"] or (g.get("results") or [])
            if prov:   # più paesi hanno lo stesso nome: si sceglie quello della provincia indicata (nome, anche parziale, o regione)
                p = prov.lower().replace("provincia di ", "").strip()
                sc = [r for r in ris if any(p in str(r.get(f"admin{n}", "")).lower() for n in (2, 3, 1))]
                if not sc:
                    raise RuntimeError(f"«{citta}» in provincia di {prov} non trovata: controlla il nome della città e della provincia")
                ris = sc
            if not ris:
                raise RuntimeError(f"città «{citta}» non trovata")
            lat, lon = ris[0]["latitude"], ris[0]["longitude"]
        self._zona = (round(lat, 2), round(lon, 2), f"{citta} ({prov})" if prov and len(prov) > 2 else citta)
        return self._zona

    def _controlla_meteo(self):
        lat, lon, citta = self.zona()
        privacy.registra("meteo (Open-Meteo)", f"previsioni per {lat},{lon}", {}, "solo coordinate arrotondate, nessun indirizzo")
        d = requests.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_hours": 30,
            "hourly": "weather_code,temperature_2m,precipitation,snowfall,wind_gusts_10m"}, timeout=12).json()["hourly"]
        from alisai.tools.web import METEO
        trovati, oggi = [], date.today().isoformat()
        ora_corr = datetime.now().strftime("%Y-%m-%dT%H:00")
        orari = [i for i, t in enumerate(d["time"]) if t >= ora_corr][:24]

        def quando(i):
            return f"verso le {d['time'][i][11:16]}" + ("" if d["time"][i][:10] == oggi else " di domani")

        def picco(campo):
            return max(orari, key=lambda i: d[campo][i] or 0) if orari else None
        regole = []   # (gravità, tipo, testo)
        i = picco("wind_gusts_10m")
        if i is not None:
            v = d["wind_gusts_10m"][i] or 0
            if v >= 100:
                regole.append(("grave", "vento", f"Raffiche fino a {v:.0f} km/h {quando(i)} a {citta}: vento pericoloso, metti al sicuro ciò che è fuori."))
            elif v >= 70:
                regole.append(("attenzione", "vento", f"Vento forte a {citta}: raffiche fino a {v:.0f} km/h {quando(i)}."))
        i = picco("precipitation")
        if i is not None:
            v = d["precipitation"][i] or 0
            if v >= 30:
                regole.append(("grave", "pioggia", f"Nubifragio previsto a {citta}: {v:.0f} mm in un'ora {quando(i)}."))
            elif v >= 10:
                regole.append(("attenzione", "pioggia", f"Pioggia molto intensa a {citta}: {v:.0f} mm in un'ora {quando(i)}."))
            elif v >= 2:
                regole.append(("info", "pioggia", f"Pioggia prevista a {citta} {quando(i)} ({v:.0f} mm/h)."))
        codici = {d["weather_code"][j]: j for j in reversed(orari)}   # prima occorrenza di ogni codice
        for cod, tipo, grav in ((99, "grandine", "grave"), (96, "grandine", "attenzione"), (95, "temporale", "attenzione"),
                                (66, "gelo", "attenzione"), (67, "gelo", "attenzione")):
            if cod in codici:
                regole.append((grav, tipo, f"{METEO.get(cod, 'maltempo').capitalize()} previsto a {citta} {quando(codici[cod])}."))
                break
        neve = picco("snowfall")
        if neve is not None and (d["snowfall"][neve] or 0) >= 2:
            regole.append(("attenzione", "neve", f"Neve intensa a {citta} {quando(neve)}: {d['snowfall'][neve]:.0f} cm/h."))
        tmax = max((d["temperature_2m"][j] for j in orari), default=0)
        tmin = min((d["temperature_2m"][j] for j in orari), default=0)
        if tmax >= 40:
            regole.append(("grave", "caldo", f"Caldo estremo a {citta}: fino a {tmax:.0f}°C."))
        elif tmax >= 35:
            regole.append(("attenzione", "caldo", f"Molto caldo a {citta}: fino a {tmax:.0f}°C."))
        if tmin <= -8:
            regole.append(("grave", "freddo", f"Freddo estremo a {citta}: fino a {tmin:.0f}°C."))
        elif tmin <= -2:
            regole.append(("attenzione", "freddo", f"Gelo previsto a {citta}: minima {tmin:.0f}°C."))
        for grav, tipo, testo in regole:
            trovati.append({"gravita": grav, "testo": testo, "chiave": f"{tipo}-{oggi if grav == 'info' else oggi + ('-' + str(datetime.now().hour // 12))}", "ripeti_h": 12})
        return trovati

    # ---------------------------------------------------------------- TRAFFICO
    def percorsi(self) -> list[dict]:
        """«Lavoro=41.90,12.49>41.85,12.50;Palestra=…»: coordinate approssimate scelte da te, mai indirizzi."""
        out = []
        for voce in str(self.c("traffico.percorsi", "") or "").split(";"):
            m = re.match(r"\s*([^=]+)=\s*(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)\s*>\s*(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)\s*$", voce)
            if m:
                a = [round(float(x), 2) for x in m.groups()[1:]]   # arrotondate: ~1 km
                out.append({"nome": m.group(1).strip(), "da": a[:2], "a": a[2:]})
        return out

    def _controlla_traffico(self):
        import os
        chiave = os.environ.get("TOMTOM_API_KEY", "")
        if not chiave:
            raise RuntimeError("manca la chiave TomTom (Impostazioni → Sentinelle)")
        percorsi = self.percorsi()
        if not percorsi:
            raise RuntimeError("nessun percorso configurato")
        ora = self.adesso()
        fasce = str(self.c("traffico.fasce", "06:30-09:30,16:30-19:30"))
        dentro = any(_ora_hm(a, "00:00") <= (ora.hour, ora.minute) < _ora_hm(b, "00:00") for a, b in
                     (f.split("-") for f in fasce.split(",") if "-" in f))
        if fasce.strip() and not dentro:
            return []   # fuori dalle fasce d'ora di punta non si interroga il servizio
        trovati = []
        for p in percorsi:
            privacy.registra("traffico (TomTom)", f"{p['da']} → {p['a']}", {}, "solo coordinate arrotondate, nessun indirizzo")
            r = requests.get(f"https://api.tomtom.com/routing/1/calculateRoute/{p['da'][0]},{p['da'][1]}:{p['a'][0]},{p['a'][1]}/json",
                             params={"key": chiave, "traffic": "true", "travelMode": "car", "computeTravelTimeFor": "all"}, timeout=15)
            r.raise_for_status()
            s = r.json()["routes"][0]["summary"]
            tot, libero = s["travelTimeInSeconds"] / 60, s.get("noTrafficTravelTimeInSeconds", s["travelTimeInSeconds"]) / 60
            ritardo = tot - libero
            if ritardo >= 10 and ritardo >= libero * 0.4:
                grav = "attenzione"
                trovati.append({"gravita": grav, "chiave": f"{p['nome']}-{ora:%Y%m%d}-{ora.hour // 3}", "ripeti_h": 3,
                                "testo": f"Traffico sul percorso «{p['nome']}»: {tot:.0f} minuti invece di {libero:.0f} (+{ritardo:.0f})."})
        return trovati

    # ---------------------------------------------------------------- SPEDIZIONI (Gmail, sola lettura)
    def _controlla_consegne(self):
        trovati = []
        dal = (date.today() - timedelta(days=2)).strftime("%d-%b-%Y")
        for utente in servizi.utenti_con("gmail"):
            m = _imap(utente)
            try:
                ids = set()
                for mitt in SPEDIZIONI:
                    _, d = m.search(None, f'(SINCE {dal} FROM "{mitt}")')
                    ids.update(d[0].split())
                for uid, mittente, oggetto, eta, _non_letta, _nl in _intestazioni(m, sorted(ids, key=int)[-30:], 48):
                    if S_RITARDO.search(oggetto):
                        grav, cosa = "attenzione", "problema o ritardo nella consegna"
                    elif S_FATTA.search(oggetto):
                        grav, cosa = "info", "consegnato"
                    elif S_OGGI.search(oggetto):
                        grav, cosa = "attenzione", "in consegna oggi"
                    elif S_SPEDITO.search(oggetto):
                        grav, cosa = "info", "spedito"
                    else:
                        continue
                    trovati.append({"gravita": grav, "utente": utente, "chiave": f"{utente}-{uid}", "ripeti_h": 72,
                                    "testo": f"Spedizione da {_origine(mittente)}: {cosa} — «{_mask(oggetto, 70)}»"})
            finally:
                try:
                    m.logout()
                except Exception:  # noqa: BLE001
                    pass
        return trovati

    # ---------------------------------------------------------------- MAIL IMPORTANTI (Gmail, sola lettura)
    def _controlla_mail(self):
        trovati = []
        vip = [x.strip().lower() for x in str(self.c("mail.mittenti", "") or "").split(",") if x.strip()]   # restano solo sul computer
        for utente in servizi.utenti_con("gmail"):
            m = _imap(utente)
            try:
                _, d = m.search(None, f'(UNSEEN SINCE {(date.today() - timedelta(days=1)).strftime("%d-%b-%Y")})')
                for uid, mittente, oggetto, eta, non_letta, newsletter in _intestazioni(m, d[0].split()[-40:], 3):
                    e_vip = any(v in mittente.lower() for v in vip)
                    if not non_letta or (newsletter and not e_vip) or not (e_vip or IMPORTANTE.search(oggetto)):
                        continue
                    chi = "un contatto importante" if e_vip else _origine(mittente)
                    trovati.append({"gravita": "attenzione", "utente": utente, "chiave": f"{utente}-{uid}", "ripeti_h": 72,
                                    "testo": f"Mail importante da {chi}: «{_mask(oggetto, 80)}»"})
            finally:
                try:
                    m.logout()
                except Exception:  # noqa: BLE001
                    pass
        return trovati

    # ---------------------------------------------------------------- CALENDARI (iCal, sola lettura)
    def _controlla_calendari(self):
        import icalendar
        import recurring_ical_events
        anticipo = float(self.c("calendari.anticipo_min", 60))
        trovati, adesso = [], datetime.now()
        for utente in servizi.utenti_con("calendario"):
            url = servizi.get("calendario", utente).get("ical")
            if not url:
                continue
            cal = icalendar.Calendar.from_ical(requests.get(url, timeout=20).content)
            for e in recurring_ical_events.of(cal).between(adesso, adesso + timedelta(hours=26)):
                inizio = e.get("DTSTART").dt
                if not isinstance(inizio, datetime):
                    continue   # eventi di tutto il giorno: non servono come avviso
                if inizio.tzinfo:
                    inizio = inizio.astimezone().replace(tzinfo=None)
                minuti = (inizio - adesso).total_seconds() / 60
                if 0 <= minuti <= anticipo:   # il luogo non viene mai citato
                    trovati.append({"gravita": "attenzione", "utente": utente, "ripeti_h": 24,
                                    "chiave": f"{utente}-{e.get('UID')}-{inizio:%Y%m%d%H%M}",
                                    "testo": f"Tra {minuti:.0f} minuti ({inizio:%H:%M}): {_mask(str(e.get('SUMMARY') or 'appuntamento'), 70)}"})
        return trovati

    # ---------------------------------------------------------------- per l'app (pagina Flussi)
    def quadro(self) -> dict:
        with self.lock:
            fonti = []
            for f in list(FONTI) + ["monitor", "n8n"]:
                s = self.stato["fonti"].get(f, {})
                auto = f in FONTI
                att = self.attiva(f) if auto else bool(self.c("attive", True) and self.c(f"{f}.attiva", True))
                fonti.append({"id": f, "nome": NOMI[f], "icona": ICONE[f], "attiva": att, "automatica": auto,
                              "ogni_min": self.ogni_min(f) if auto else 0, "ultimo": s.get("ultimo", 0), "esito": s.get("esito", "mai eseguita" if auto else "in attesa"),
                              "avvisi": s.get("avvisi", 0)})
            return {"attive": bool(self.c("attive", True)), "silenzio": f"{self.c('silenzio_da', '22:30')}–{self.c('silenzio_a', '07:30')}",
                    "in_silenzio": self.in_silenzio(), "riepilogo_ora": str(self.c("riepilogo_ora", "08:00")), "in_coda": len(self.stato["coda"]),
                    "fonti": fonti, "avvisi": self.stato["log"][-30:][::-1]}
