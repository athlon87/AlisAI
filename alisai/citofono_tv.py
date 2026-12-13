"""Citofono sui televisori e sulle casse di casa.

Quando suonano, i sensi di casa chiamano `annuncia()` due volte: «Hanno suonato al citofono» e, dopo lo sguardo alla telecamera,
«Al citofono: …». Qui si decide dove dirlo (Impostazioni → Casa: «Schermi per il citofono», altrimenti la cassa degli avvisi),
si mette il suono del campanello davanti alla prima frase, si manda la fotografia con la scritta (i televisori che la sanno
mostrare la mostrano) e alla fine si spengono SOLO i televisori che erano spenti prima. Uno che era acceso non si spegne:
se si sa su quale ingresso era (per esempio HDMI o un'app) lo si rimette lì. Uno su cui nel frattempo qualcuno ha messo
altro non si tocca.
Niente di una casa precisa: gli schermi si scelgono per nome dalle Impostazioni.
Un televisore che in Home Assistant ha due voci (una che suona, una che lo accende, lo spegne e sa l'ingresso) si descrive in
dati/casa_sensi.json, «schermi»: {"voce che suona": "voce che comanda"}. Solo questi si provano ad accendere da spenti.
"""
from __future__ import annotations

import io
import logging
import threading
import time
import wave

import numpy as np
import requests

log = logging.getLogger("alisai.sensi")

SPENTO = ("off", "standby")
IGNOTO = ("unavailable", "unknown", "")
SVEGLIA_S = 20.0        # quanto si aspetta un televisore acceso da noi prima di parlare senza di lui
ATTESA_CHI_S = 14.0     # dopo la prima frase si aspetta lo sguardo alla telecamera prima di spegnere
DOPO_S = 6.0            # dopo l'ultima frase
PAUSA_S = 0.25          # tra il campanello e la voce
SEGNO = "/api/voce_casse/"
RICEVITORE = ("", "default media receiver")


def durata(wav: bytes) -> float:
    try:
        with wave.open(io.BytesIO(wav), "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except (wave.Error, EOFError):
        return 4.0


def con_din_don(wav: bytes) -> bytes:
    """Lo stesso audio con il campanello davanti. Se il formato non è quello solito (16 bit) resta com'è."""
    from alisai.campanello import RATE, din_don
    try:
        with wave.open(io.BytesIO(wav), "rb") as w:
            canali, largo, sr, dati = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return wav
    if largo != 2 or canali not in (1, 2) or not sr:
        return wav
    suono = din_don().astype(np.float32)
    if sr != RATE:
        n = int(len(suono) * sr / RATE)
        suono = np.interp(np.linspace(0, len(suono) - 1, n), np.arange(len(suono)), suono)
    suono = np.concatenate([suono, np.zeros(int(sr * PAUSA_S))]).astype(np.int16)
    if canali == 2:
        suono = np.repeat(suono, 2)
    uscita = io.BytesIO()
    with wave.open(uscita, "wb") as w:
        w.setnchannels(canali)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(suono.tobytes() + dati)
    return uscita.getvalue()


class CitofonoTV:
    def __init__(self, sensi):
        self.s = sensi
        self._chiave = threading.Lock()
        self._spente: set[str] = set()   # televisori che erano spenti quando hanno suonato
        self._accese: dict[str, str] = {}   # televisori che erano accesi: l'ingresso su cui stavano, per rimetterlo
        self._spegni_a = 0.0
        self._fine = 0.0                 # quando finisce la frase che sta suonando
        self._filo: threading.Thread | None = None
        self._foto = ""                  # indirizzo dell'ultima fotografia di questa scampanellata
        self.dormi = time.sleep

    def _si(self, k: str) -> bool:
        return self.s.cfg.get_path(f"sensi.{k}", True) in (True, "true", "True", 1, "1")

    def schermi(self) -> list[str]:
        cfg = self.s.cfg
        dove = str(cfg.get_path("sensi.citofono_tv", "") or "").strip() or str(cfg.get_path("sensi.cassa", "") or "")
        return self.s._casse_di(dove)

    def _stato(self, eid: str) -> tuple[str, dict]:
        st = self.s.stati.get(eid) or {}
        return str(st.get("state") or ""), (st.get("attributes") or {})

    def _comando(self, eid: str) -> str:
        """La voce che accende, spegne e sa l'ingresso di questo schermo (la stessa, se non è scritto altro nella mappa di casa)."""
        return str((self.s.m.get("schermi") or {}).get(eid) or eid)

    def _doppio(self, eid: str) -> bool:
        return self._comando(eid) != eid

    def _e_tv(self, eid: str) -> bool:
        return self._doppio(eid) or self._stato(eid)[1].get("device_class") == "tv"

    def _spento(self, eid: str) -> bool:
        stato = self._stato(self._comando(eid))[0]
        return stato in SPENTO or (self._doppio(eid) and stato == "unavailable")   # molti televisori da spenti spariscono dalla rete

    def _sveglia(self, casse: list[str]) -> list[str]:
        """Accende i televisori a due voci che erano spenti e aspetta che rispondano. Rende gli schermi su cui si può parlare."""
        da = [e for e in casse if e in self._spente and self._doppio(e) and self._stato(e)[0] in IGNOTO + SPENTO]
        if not da or not self._si("citofono_spegni"):   # senza poterlo rispegnere non lo si accende
            return [e for e in casse if e not in da] or casse
        url, token = self.s._ha()
        requests.post(f"{url}/api/services/media_player/turn_on", headers={"Authorization": f"Bearer {token}"}, timeout=15,
                      json={"entity_id": sorted({self._comando(e) for e in da})})
        fine = time.time() + SVEGLIA_S
        while time.time() < fine and any(self._stato(e)[0] in IGNOTO for e in da):
            self.dormi(0.5)
        svegli = [e for e in casse if self._stato(e)[0] not in IGNOTO or e not in da]
        log.info("citofono: accesi %d televisori su %d", len([e for e in da if e in svegli]), len(da))
        return svegli or casse

    def _in_corso(self) -> bool:
        return self._filo is not None and self._filo.is_alive()

    def annuncia(self, testo: str, primo: bool = True, foto_da=None) -> str:
        s = self.s
        casse = self.schermi()
        if not casse:
            return "Nessuno schermo o cassa per il citofono."
        base = s._base_casse()
        if not base:
            return "Non posso parlare dalle casse."
        with self._chiave:
            if not self._in_corso():   # scampanellata nuova: si guarda adesso chi era spento
                self._spente = {e for e in casse if self._e_tv(e) and self._spento(e)}
                self._accese = {e: str(self._stato(self._comando(e))[1].get("source") or "") for e in casse
                                if self._e_tv(e) and self._stato(self._comando(e))[0] not in SPENTO + IGNOTO}
                self._foto = ""
                nuova = True
            else:
                nuova = False
        if nuova:
            casse = self._sveglia(casse)
        else:
            casse = [e for e in casse if not (self._doppio(e) and self._stato(e)[0] in IGNOTO)] or casse
        if not primo:   # la seconda frase non deve tagliare la prima
            self.dormi(max(0.0, min(8.0, self._fine - time.time())))
        wav = s.core._voice().synth_wav(testo)
        if primo and self._si("citofono_suono"):
            wav = con_din_don(wav)
        if self._si("citofono_foto") and foto_da is not None:
            try:
                jpeg = foto_da()
                if jpeg:
                    self._foto = base + s._clip(jpeg, "jpg")
            except Exception:  # noqa: BLE001 - telecamera lenta o spenta: resta la scritta
                log.debug("citofono: fotografia per gli schermi", exc_info=True)
        extra = {"title": testo.rstrip(".")}
        if self._foto:
            extra["thumb"] = self._foto
        indirizzo = base + s._clip(wav, "wav")
        r = s._play(casse, indirizzo, extra)
        if not r.ok:   # uno schermo che non capisce titolo e immagine: solo la voce
            r = s._play(casse, indirizzo)
        if not r.ok:
            return f"Gli schermi non hanno risposto (Home Assistant {r.status_code})."
        lungo = durata(wav)
        with self._chiave:
            self._fine = time.time() + lungo
            self._spegni_a = self._fine + (ATTESA_CHI_S if primo and s._c("vista") else DOPO_S)
            da_fare = (self._spente and self._si("citofono_spegni")) or (any(self._accese.values()) and self._si("citofono_torna"))
            if da_fare and not self._in_corso():
                self._filo = threading.Thread(target=self._poi_spegni, daemon=True, name="citofono-tv")
                self._filo.start()
        log.info("citofono: «%s» su %s%s", testo[:60], ", ".join(casse), " (con fotografia)" if self._foto else "")
        return "Detto su: " + ", ".join(s._nome(c) for c in casse) + "."

    def _nostro(self, eid: str) -> bool:
        """Sullo schermo c'è ancora il nostro avviso (o niente)? Se qualcuno ha messo altro non si spegne."""
        stato, a = self._stato(eid)
        if self._doppio(eid):
            if self._stato(self._comando(eid))[0] in SPENTO + IGNOTO:
                return False
            return SEGNO in str(a.get("media_content_id") or "") or stato in ("idle", "paused") + SPENTO + IGNOTO
        if stato in SPENTO or stato in IGNOTO:
            return False   # già spento, o non si sa: non si tocca
        if SEGNO in str(a.get("media_content_id") or ""):
            return True
        return stato == "idle" and str(a.get("app_name") or "").lower() in RICEVITORE

    def _poi_spegni(self):
        while True:
            manca = self._spegni_a - time.time()
            if manca <= 0:
                break
            self.dormi(min(manca, 1.0))
        try:
            self.spegni_ora()
        except Exception:  # noqa: BLE001
            log.debug("citofono: spegnimento degli schermi", exc_info=True)

    def spegni_ora(self) -> list[str]:
        with self._chiave:
            da_spegnere = sorted(e for e in self._spente if self._nostro(e)) if self._si("citofono_spegni") else []
            lasciati = sorted(self._spente - set(da_spegnere))
            tornano = {e: i for e, i in self._accese.items() if i and self._nostro(e)} if self._si("citofono_torna") else {}
            self._spente, self._accese = set(), {}
        for e, ingresso in sorted(tornano.items()):   # era acceso: torna dov'era
            self._torna(e, ingresso)
        if lasciati:
            log.info("citofono: lascio come sono %s", ", ".join(lasciati))
        if not da_spegnere:
            return []
        url, token = self.s._ha()
        r = requests.post(f"{url}/api/services/media_player/turn_off", headers={"Authorization": f"Bearer {token}"}, timeout=15,
                          json={"entity_id": sorted({self._comando(e) for e in da_spegnere})})
        log.info("citofono: spenti gli schermi che avevo acceso io: %s%s", ", ".join(da_spegnere), "" if r.ok else f" (Home Assistant {r.status_code})")
        return da_spegnere

    def _torna(self, eid: str, ingresso: str):
        url, token = self.s._ha()
        r = requests.post(f"{url}/api/services/media_player/select_source", headers={"Authorization": f"Bearer {token}"}, timeout=15,
                          json={"entity_id": self._comando(eid), "source": ingresso})
        log.info("citofono: %s rimesso dov'era%s", eid, "" if r.ok else f" (Home Assistant {r.status_code})")
