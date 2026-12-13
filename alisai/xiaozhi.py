"""Collegamento col piccolo assistente vocale XiaoZhi (ESP32 con schermo rotondo): occhi e bocca di Alisa.

Il dispositivo, all'avvio, chiede a un indirizzo «OTA» dove trovare il server; qui gli rispondiamo con il WebSocket di Alisa
(solo rete di casa). Poi parla il protocollo ufficiale xiaozhi-esp32 (docs/websocket.md): hello, listen, audio Opus, stt/llm/tts.
Audio in: Opus 16 kHz -> trascrizione di Alisa -> cervello di Alisa -> voce di Alisa -> Opus 24 kHz, con l'espressione del faccino.
Spento di serie: si accende con  xiaozhi.attivo: true  in config. Nessun pacchetto nuovo: l'Opus lo fa PyAV (già presente).
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import re
import struct
import time
import uuid

import numpy as np
from fastapi import HTTPException, Request, Response, WebSocket, WebSocketDisconnect

log = logging.getLogger("xiaozhi")

RATE_IN = 16000          # il microfono del dispositivo
RATE_OUT = 24000         # la voce che gli rimandiamo
FRAME_MS = 60
SILENZIO_FINE_S = 0.9    # silenzio dopo la frase: la frase è finita
ATTESA_VOCE_S = 7.0      # nessuno parla: si smette di ascoltare
MAX_FRASE_S = 20.0
INSIEME_S = 4.0          # due dispositivi che si collegano così vicini hanno sentito lo stesso richiamo
ATTESA_GARA_S = 0.5      # quanto si aspetta l'altro dispositivo prima di decidere chi ti sente meglio
FINESTRA_S = 10.0        # dopo il tocco, o dopo una domanda di Alisa, si può parlare senza dire «Hey Alisa»
RX_RISVEGLIO = re.compile(r"^\W*(?:hey|ehi|ei|ehy|ciao|ok|okay|salve)?\W*(?:alisa|alissa|alisia|alise|elisa|lisa)\b[\s,.:;!?-]*", re.I)
SOGLIA_VOCE = 0.004      # livello minimo (0..1) per considerare voce: poi si adatta al rumore del microfono

EMOJI = [  # (emoji, espressione del faccino)
    ("😂🤣", "laughing"), ("😀😃😄😁🙂😊", "happy"), ("😍🥰😘❤💕", "loving"), ("😢😭🥲", "sad"), ("😠😡", "angry"),
    ("😮😲😱", "surprised"), ("🤔🧐", "thinking"), ("😉", "winking"), ("😎", "cool"), ("😳🙈", "embarrassed"),
    ("😴", "sleepy"), ("😕😟", "confused"), ("😅", "funny"),
]
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿❤️]+")


def token_dispositivo(token_base: str) -> str:
    """Il dispositivo conserva questo, non la chiave vera di Alisa (che resta sul server)."""
    return hmac.new(token_base.encode(), b"xiaozhi-dispositivo", hashlib.sha256).hexdigest()[:40]


def da_rete_di_casa(host: str | None, headers) -> bool:
    """Solo rete locale: niente tunnel né indirizzi pubblici."""
    if any(k in headers for k in ("x-forwarded-for", "cf-connecting-ip", "forwarded", "tailscale-user-login", "x-forwarded-host")):
        return False
    try:
        ip = ipaddress.ip_address((host or "").split("%")[0])
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback


def emozione(testo: str) -> tuple[str, str]:
    """Espressione scelta da Alisa: dall'emoji nella risposta, altrimenti dal tono del testo. Ritorna (nome, emoji da mostrare)."""
    mostra = {"laughing": "😆", "happy": "😀", "loving": "😍", "sad": "😔", "angry": "😠", "surprised": "😮", "thinking": "🤔",
              "winking": "😉", "cool": "😎", "embarrassed": "😳", "sleepy": "😴", "confused": "😕", "funny": "😅", "neutral": "😶"}
    for emo, nome in EMOJI:
        if any(c in testo for c in emo):
            return nome, mostra[nome]
    t = testo.lower()
    if re.search(r"\b(mi dispiace|purtroppo|non riesco|non posso|scusa)\b", t):
        nome = "sad"
    elif re.search(r"\b(haha|ahah|divertente)\b", t):
        nome = "laughing"
    elif re.search(r"\b(grazie|perfetto|ottimo|fatto|certo|volentieri|bene|bravo)\b", t):
        nome = "happy"
    elif re.search(r"\b(non so|forse|dipende|vediamo)\b", t) or t.rstrip().endswith("?"):
        nome = "thinking"
    elif t.rstrip().endswith("!"):
        nome = "happy"
    else:
        nome = "neutral"
    return nome, mostra[nome]


def forza_voce(audio: np.ndarray) -> float:
    """Quanto è forte la voce in una registrazione: i momenti più alti, senza farsi ingannare dalle pause né da un colpo secco."""
    n = RATE_IN // 50   # pezzi da 20 ms
    if len(audio) < n:
        return 0.0
    pezzi = audio[: len(audio) // n * n].reshape(-1, n)
    return float(np.percentile(np.sqrt(np.mean(pezzi * pezzi, axis=1)), 90))


def aspetta_risposta(parlato: str) -> bool:
    """Alisa ha appena chiesto qualcosa: la risposta può arrivare senza ripetere il nome."""
    t = parlato.strip().lower()
    return t == "dimmi." or t.endswith("?") or t.endswith("rispondi sì o no.")


def pulisci_per_voce(testo: str) -> str:
    return re.sub(r"\s+", " ", EMOJI_RE.sub("", testo)).strip()


def frasi(testo: str, max_len: int = 220) -> list[str]:
    """Spezza in frasi: la prima parte subito, mentre le altre si sintetizzano."""
    pezzi = [p.strip() for p in re.split(r"(?<=[.!?…])\s+|\n+", testo) if p.strip()]
    out: list[str] = []
    for p in pezzi:
        while len(p) > max_len:
            i = p.rfind(",", 0, max_len)
            i = i if i > 40 else max_len
            out.append(p[:i + 1].strip())
            p = p[i + 1:].strip()
        if p:
            out.append(p)
    return out


def ricampiona(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    """Cambia la frequenza di campionamento con PyAV (nel server non c'è scipy). Ingresso e uscita: float32 mono in [-1, 1]."""
    x = np.asarray(x, dtype=np.float32)
    if sr_in == sr_out or not len(x):
        return x
    import av
    pcm = (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).reshape(1, -1)
    fr = av.AudioFrame.from_ndarray(pcm, format="s16", layout="mono")
    fr.sample_rate = sr_in
    rs = av.AudioResampler(format="s16", layout="mono", rate=sr_out)
    out = [f.to_ndarray().reshape(-1) for f in (rs.resample(fr) + rs.resample(None))]
    return np.concatenate(out).astype(np.float32) / 32768.0 if out else np.zeros(0, np.float32)


def esalta(x: np.ndarray, sr: int) -> np.ndarray:
    """Rende la voce piena e forte su un altoparlante piccolissimo. Ingresso e uscita: float32 mono in [-1, 1].
    1) toglie i bassi che il cono non sa riprodurre (e che lo fanno distorcere); 2) meno «scatola», più presenza e chiarezza;
    3) compressione (le parti deboli salgono); 4) volume al massimo con un limitatore morbido, senza tagli netti."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) < sr // 20:
        return x
    n = 1 << int(np.ceil(np.log2(len(x) + 4096)))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    fs = np.maximum(f, 1.0)

    def campana(centro: float, db: float, ottave: float) -> np.ndarray:
        return db * np.exp(-0.5 * (np.log2(fs / centro) / ottave) ** 2)
    db = campana(550, -2.5, 0.6) + campana(2800, 3.0, 0.8) + campana(7000, 1.0, 0.7)
    g = 10 ** (db / 20) / np.sqrt(1 + (230.0 / fs) ** 8)   # passa-alto ripido a 230 Hz
    y = np.fft.irfft(np.fft.rfft(x, n) * g, n)[:len(x)]
    blocco = max(1, sr // 100)   # 10 ms
    nb = int(np.ceil(len(y) / blocco))
    q = np.pad(y, (0, nb * blocco - len(y))).reshape(nb, blocco)
    rms = np.sqrt(np.mean(q * q, axis=1))
    soglia = max(float(np.percentile(rms, 90)) * 0.45, 1e-4)
    guadagno = np.where(rms > soglia, (np.maximum(rms, 1e-9) / soglia) ** (1 / 3.0 - 1), 1.0)   # rapporto 3:1
    guadagno = np.convolve(np.pad(guadagno, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    y = y * np.interp(np.arange(len(y)), np.arange(nb) * blocco + blocco / 2, guadagno)
    picco = float(np.percentile(np.abs(y), 99.5))
    if picco > 1e-4:
        y = y * min(0.65 / picco, 8.0)
    sopra = np.abs(y) > 0.55   # limitatore morbido: oltre 0,55 la curva si piega e non supera mai 0,75 (margine per l'amplificatore)
    y[sopra] = np.sign(y[sopra]) * (0.55 + 0.2 * np.tanh((np.abs(y[sopra]) - 0.55) / 0.2))
    return y.astype(np.float32)


class Opus:
    """Codifica/decodifica Opus con PyAV (libopus)."""

    def __init__(self):
        import av
        self.av = av
        self.dec = av.CodecContext.create("libopus", "r")
        self.dec.sample_rate = RATE_IN
        self.dec.layout = "mono"
        self.dec.open()
        self.enc = None

    def decodifica(self, pacchetto: bytes) -> np.ndarray:
        out = []
        for fr in self.dec.decode(self.av.Packet(pacchetto)):
            a = fr.to_ndarray()
            if a.dtype == np.int16:
                a = a.astype(np.float32) / 32768.0
            a = a.reshape(-1).astype(np.float32)
            if fr.sample_rate and fr.sample_rate != RATE_IN:
                a = ricampiona(a, fr.sample_rate, RATE_IN)
            out.append(a)
        return np.concatenate(out) if out else np.zeros(0, np.float32)

    def codifica(self, pcm16: np.ndarray) -> list[bytes]:
        """pcm16: int16 mono a RATE_OUT, multiplo di 60 ms (si completa col silenzio)."""
        av = self.av
        n = RATE_OUT * FRAME_MS // 1000
        enc = av.CodecContext.create("libopus", "w")
        enc.sample_rate = RATE_OUT
        enc.layout = "mono"
        enc.format = "s16"
        enc.bit_rate = 32000
        enc.options = {"frame_duration": str(FRAME_MS), "application": "voip"}
        enc.open()
        pcm16 = np.asarray(pcm16, dtype=np.int16)
        resto = (-len(pcm16)) % n
        if resto:
            pcm16 = np.concatenate([pcm16, np.zeros(resto, np.int16)])
        pacchetti: list[bytes] = []
        for i in range(0, len(pcm16), n):
            fr = av.AudioFrame.from_ndarray(pcm16[i:i + n].reshape(1, -1), format="s16", layout="mono")
            fr.sample_rate = RATE_OUT
            fr.pts = i
            pacchetti += [bytes(p) for p in enc.encode(fr)]
        pacchetti += [bytes(p) for p in enc.encode(None)]
        return pacchetti


def estrai_opus(dati: bytes, versione: int) -> bytes:
    """Versione 1: Opus grezzo · 2: intestazione di 16 byte · 3: intestazione di 4 byte (tipo, riservato, lunghezza)."""
    if versione == 2 and len(dati) >= 16:
        return dati[16:16 + struct.unpack(">I", dati[12:16])[0]]
    if versione == 3 and len(dati) >= 4:
        return dati[4:4 + struct.unpack(">H", dati[2:4])[0]]
    return dati


def impacchetta(opus: bytes, versione: int) -> bytes:
    if versione == 2:
        return struct.pack(">HHII", 2, 0, 0, 0) + struct.pack(">I", len(opus)) + opus
    if versione == 3:
        return struct.pack(">BBH", 0, 0, len(opus)) + opus
    return opus


def muto_per_discord(core, cfg) -> bool:
    """Alisa è in una stanza vocale Discord: i microfoni dei dispositivi di casa restano muti."""
    if cfg.get_path("xiaozhi.muto_su_discord", True) in (False, "false", "False", 0):
        return False
    try:
        vc = getattr(getattr(core, "discord", None), "_vc", None)
        return vc is not None and bool(vc.is_connected())
    except Exception:  # noqa: BLE001
        return False


def registra(app, core, token_base: str, cfg) -> None:
    def _attivo() -> bool:
        return cfg.get_path("xiaozhi.attivo", False) in (True, "true", "True", 1)

    def _porta(request) -> None:
        if not _attivo() or not da_rete_di_casa(request.client.host if request.client else "", request.headers):
            raise HTTPException(404)

    @app.post("/xiaozhi/ota/")
    async def xz_ota(request: Request):
        _porta(request)
        try:
            corpo = await request.json()
        except Exception:  # noqa: BLE001
            corpo = {}
        versione_fw = str(((corpo or {}).get("application") or {}).get("version") or "0.0.0")
        host = request.headers.get("host", "")
        log.info("XiaoZhi: controllo OTA (firmware %s)", versione_fw)
        return {   # nessun aggiornamento firmware, nessun mqtt: il dispositivo usa solo il WebSocket
            "server_time": {"timestamp": int(time.time() * 1000), "timezone_offset": 60},
            "firmware": {"version": versione_fw, "url": ""},
            "websocket": {"url": f"ws://{host}/xiaozhi/v1/", "token": token_dispositivo(token_base), "version": 1},
        }

    @app.post("/xiaozhi/ota/activate")
    async def xz_activate(request: Request):
        _porta(request)
        return {}

    # citofono: i dispositivi a riposo chiedono qui se qualcuno ha suonato (vedi campanello.py)
    from alisai.campanello import Campanello
    core.campanello = campanello = Campanello(core, cfg)

    def _dispositivo(request) -> str:
        _porta(request)
        tok = request.headers.get("authorization", "").split(" ", 1)[-1].strip()
        if not hmac.compare_digest(tok, token_dispositivo(token_base)):
            raise HTTPException(404)
        return request.headers.get("device-id", "?")

    @app.get("/xiaozhi/campanello")
    async def xz_campanello(request: Request):
        stato = campanello.stato(_dispositivo(request))
        return {**stato, "muto": True} if muto_per_discord(core, cfg) else stato

    @app.get("/xiaozhi/campanello/suono")
    async def xz_campanello_suono(request: Request, k: int = 1):
        dati = await asyncio.to_thread(campanello.suono, _dispositivo(request), k)
        if not dati:
            raise HTTPException(404)
        return Response(dati, media_type="audio/ogg")

    @app.get("/xiaozhi/campanello/foto")
    async def xz_campanello_foto(request: Request, w: int = 240):
        _dispositivo(request)
        dati = await asyncio.to_thread(campanello.foto, w)
        if not dati:
            raise HTTPException(404)
        return Response(dati, media_type="application/octet-stream")

    @app.websocket("/xiaozhi/v1/")
    async def xz_ws(ws: WebSocket):
        auth = ws.headers.get("authorization", "")
        tok = auth.split(" ", 1)[-1].strip()
        if (not _attivo() or not da_rete_di_casa(ws.client.host if ws.client else "", ws.headers)
                or not hmac.compare_digest(tok, token_dispositivo(token_base))):
            await ws.close(code=4401)
            return
        try:
            versione = int(ws.headers.get("protocol-version", "1") or 1)
        except ValueError:
            versione = 1
        await ws.accept()
        sess = _Sessione(ws, core, cfg, versione, ws.headers.get("device-id", "?"))
        try:
            await sess.ciclo()
        except (WebSocketDisconnect, RuntimeError):
            pass
        except Exception:  # noqa: BLE001
            log.exception("XiaoZhi: sessione")
        finally:
            sess.chiudi()


class _Sessione:
    attive: list = []   # collegamenti aperti: parla un dispositivo alla volta

    def __init__(self, ws, core, cfg, versione: int, device_id: str):
        from alisai.core import Client
        self.ws, self.core, self.cfg, self.versione = ws, core, cfg, versione
        self.sid = uuid.uuid4().hex[:12]
        self.device_id, self.nato = device_id, 0.0
        self.loop = asyncio.get_running_loop()
        self.opus = Opus()
        self.ascolto = False
        self.pcm: list[np.ndarray] = []
        self.t_ultima_voce = 0.0
        self.t_inizio = 0.0
        self.ha_parlato = False
        self.livelli: list[float] = []
        self.in_lavorazione = False
        self.risveglio = bool(cfg.get_path("xiaozhi.risveglio_vocale", False))   # «Hey Alisa» riconosciuto dal server: il dispositivo resta in ascolto
        self.finestra_fino = 0.0   # fino a quando si può parlare senza dire «Hey Alisa»
        self.primo_ascolto = True  # il primo ascolto della connessione è il tocco di chi la usa
        self.parla = False         # Alisa sta parlando: il microfono non va ascoltato (eco)
        self.t_fine_voce = 0.0
        self.da_dire: asyncio.Queue = asyncio.Queue()
        self.stop_voce = asyncio.Event()
        self.t_fine_frase = 0.0
        nome = str(cfg.get_path("xiaozhi.utente", "") or "")
        self.client = Client(id=f"xz_{self.sid}", send=self._dal_cervello, kind="xiaozhi", name="XiaoZhi", user=nome)
        core.clients[self.client.id] = self.client
        self.parlante = asyncio.create_task(self._parla_task())
        self.t_attivita = time.time()
        self.attenuato = False
        self._mcp_id = 0
        self.risparmio = asyncio.create_task(self._risparmio_task())
        log.info("XiaoZhi: dispositivo collegato (protocollo %d)", versione)

    # --- volume e luminosità del dispositivo (strumenti MCP del firmware) --------------------
    def _numero(self, chiave: str, base: int) -> int:
        try:
            return max(0, min(100, int(self.cfg.get_path(f"xiaozhi.{chiave}", base))))
        except (TypeError, ValueError):
            return base

    def _si(self, chiave: str, base: bool = False) -> bool:
        return self.cfg.get_path(f"xiaozhi.{chiave}", base) in (True, "true", "True", 1)

    async def _comando(self, nome: str, argomenti: dict):
        if self._si("firmware_alisa"):   # volume e luce si regolano scorrendo sullo schermo: il server non li tocca
            return
        self._mcp_id += 1
        await self._json({"type": "mcp", "payload": {"jsonrpc": "2.0", "id": self._mcp_id, "method": "tools/call",
                                                    "params": {"name": nome, "arguments": argomenti}}})

    async def _luce(self, bassa: bool):
        self.attenuato = bassa
        valore = self._numero("luminosita_minima", 5) if bassa else self._numero("luminosita", 70)
        await self._comando("self.screen.set_brightness", {"brightness": valore})

    async def _attivo(self):
        """Qualcuno la sta usando: lo schermo torna normale."""
        self.t_attivita = time.time()
        if self.attenuato:
            await self._luce(False)

    def _da_chiudere(self, adesso: float) -> bool:
        """Col firmware di Alisa: finita la conversazione si chiude il collegamento, così il dispositivo smette di mandare
        l'audio, va in Standby (dove sente il nome da solo) e dopo un po' si appisola."""
        if self.parla:
            return False
        limite = max(8.0, float(self.cfg.get_path("xiaozhi.chiudi_dopo_s", 20) or 20))
        if getattr(self, "in_attesa", False):    # sta ancora pensando alla risposta
            limite = 120.0
        elif getattr(self, "ha_parlato", False):  # forse stai parlando proprio ora
            limite += 15.0
        return adesso - self.t_attivita > limite

    async def _risparmio_task(self):
        """Dopo un po' senza conversazione lo schermo va al minimo, per la batteria."""
        while True:
            await asyncio.sleep(3)
            if await self._chiudi_se_muto():
                return
            if self._si("firmware_alisa"):
                if self._da_chiudere(time.time()):
                    log.info("XiaoZhi: conversazione finita, il dispositivo torna a riposo")
                    try:
                        await self.ws.close()
                    except Exception:  # noqa: BLE001
                        pass
                    return
                continue
            attesa = max(10.0, float(self.cfg.get_path("xiaozhi.attenua_dopo_s", 30) or 30))
            if not self.attenuato and not self.parla and time.time() - self.t_attivita > attesa:
                try:
                    await self._luce(True)
                except Exception:  # noqa: BLE001
                    return

    async def _chiudi_se_muto(self) -> bool:
        """Alisa è su Discord: appena ha finito di rispondere il collegamento si chiude."""
        if not muto_per_discord(self.core, self.cfg) or self.parla or self.in_lavorazione or not self.da_dire.empty():
            return False
        log.info("XiaoZhi: microfono muto, Alisa è su Discord")
        self.ascolto, self.pcm = False, []
        try:
            await self.ws.close()
        except Exception:  # noqa: BLE001
            pass
        return True

    async def _prendi_il_turno(self) -> bool:
        """Un dispositivo alla volta. Se due sentono insieme il nome restano in gara: alla prima frase vince chi ti sente
        più forte. Se un altro sta pensando o parlando si aspetta che finisca; se è solo rimasto in ascolto, il turno
        passa a quello appena chiamato."""
        adesso = time.time()
        self.nato, self.gara, self.punteggio = adesso, [self], 0.0
        altre = [a for a in _Sessione.attive if a is not self and a.device_id != self.device_id]
        if any(a.parla or getattr(a, "in_attesa", False) for a in altre):
            log.info("XiaoZhi: risponde già un altro dispositivo, questo torna a riposo")
            return False
        insieme = [a for a in altre if adesso - a.nato < INSIEME_S]
        _Sessione.attive.append(self)
        if insieme:
            self.gara = insieme[0].gara
            self.gara.append(self)
            log.info("XiaoZhi: due dispositivi ti hanno sentito, decide la voce")
        for a in altre:
            if a not in self.gara:
                await a._lascia()
        return True

    async def _lascia(self):
        """Il turno va a un altro: questo dispositivo torna a riposo."""
        self.scartata = True
        if self in _Sessione.attive:
            _Sessione.attive.remove(self)
        gara = getattr(self, "gara", None)
        if gara and self in gara:
            gara.remove(self)
        try:
            await self.ws.close()
        except Exception:  # noqa: BLE001 - già scollegato
            pass

    async def _piu_vicino(self) -> bool:
        """Con più dispositivi in gara: True se tocca a questo. Chi arriva per primo aspetta un attimo e decide."""
        gara = getattr(self, "gara", None) or [self]
        if len(gara) > 1:
            await asyncio.sleep(ATTESA_GARA_S)
        if getattr(self, "scartata", False):
            return False
        if len(gara) < 2:
            return True

        def voto(a) -> float:   # la frase già chiusa, oppure quello che sta ancora registrando
            return a.punteggio or (forza_voce(np.concatenate(a.pcm)) if a.pcm else 0.0)
        vincitore = max(gara, key=voto)
        log.info("XiaoZhi: risponde il dispositivo che ti sente meglio (%s)", " / ".join(f"{voto(a):.3f}" for a in gara))
        for a in list(gara):
            if a is not vincitore:
                await a._lascia()
        return vincitore is self

    def chiudi(self):
        if self in _Sessione.attive:
            _Sessione.attive.remove(self)
        gara = getattr(self, "gara", None)
        if gara and self in gara:
            gara.remove(self)
        self.risparmio.cancel()
        self.parlante.cancel()
        self.core.clients.pop(self.client.id, None)
        log.info("XiaoZhi: dispositivo scollegato")

    async def _json(self, d: dict):
        d.setdefault("session_id", self.sid)
        await self.ws.send_text(json.dumps(d, ensure_ascii=False))

    # --- dal dispositivo ------------------------------------------------------------------
    async def ciclo(self):
        while True:
            m = await self.ws.receive()
            if m.get("type") == "websocket.disconnect":
                return
            if m.get("bytes") is not None:
                self._audio(m["bytes"])
                await self._controlla_fine()
            elif m.get("text"):
                try:
                    j = json.loads(m["text"])
                except ValueError:
                    continue
                await self._messaggio(j)

    async def _messaggio(self, j: dict):
        if getattr(self, "scartata", False):
            return
        t = j.get("type")
        if t == "hello":
            await self._json({"type": "hello", "transport": "websocket", "version": self.versione,
                              "audio_params": {"format": "opus", "sample_rate": RATE_OUT, "channels": 1, "frame_duration": FRAME_MS}})
            if not await self._prendi_il_turno():   # dopo il saluto, così il dispositivo non segna un errore
                self.scartata = True
                await self.ws.close()
                return
            if (j.get("features") or {}).get("mcp"):
                await self._comando("self.audio_speaker.set_volume", {"volume": self._numero("volume", 85)})
                await self._luce(False)
        elif t == "listen":
            st = j.get("state")
            log.info("XiaoZhi: listen %s (%s)", st, j.get("mode", "-"))
            if st in ("start", "detect") and muto_per_discord(self.core, self.cfg):
                self.ascolto, self.pcm = False, []
                await self._chiudi_se_muto()
            elif st in ("start", "detect"):   # «detect» = parola di risveglio: si ascolta comunque la frase che segue
                self.stop_voce.set()     # le parli sopra: lei smette
                self.pcm, self.ascolto, self.ha_parlato, self.livelli = [], True, False, []
                self.t_inizio = time.time()
                if st == "detect" or self.primo_ascolto:   # vale il tocco, NON il riascolto automatico dopo una risposta
                    self.finestra_fino = time.time() + FINESTRA_S
                if st == "detect" or self.primo_ascolto:
                    await self._attivo()
                self.primo_ascolto = False
            elif st == "stop" and self.ascolto:
                await self._fine_frase(forza=True)
        elif t == "mcp":
            r = j.get("payload") or {}
            if r.get("error") or (r.get("result") or {}).get("isError"):
                log.warning("XiaoZhi: il dispositivo ha rifiutato un comando: %s", str(r.get("error") or r.get("result"))[:200])
            else:
                log.info("XiaoZhi: comando %s accettato dal dispositivo", r.get("id"))
        elif t == "abort":
            self.stop_voce.set()

    def _audio(self, dati: bytes):
        if not self.ascolto or self.parla or time.time() - self.t_fine_voce < 0.8:
            return
        if muto_per_discord(self.core, self.cfg):   # quello che è già stato registrato si butta
            self.ascolto, self.pcm, self.ha_parlato = False, [], False
            return
        x = self.opus.decodifica(estrai_opus(dati, self.versione))
        if not len(x):
            return
        self.pcm.append(x)
        liv = float(np.sqrt(np.mean(x * x)))
        self.livelli.append(liv)
        fondo = float(np.percentile(self.livelli, 20)) if len(self.livelli) >= 5 else 0.0
        if liv > max(SOGLIA_VOCE, fondo * 2.5):   # soglia relativa al rumore di fondo del microfono
            self.t_ultima_voce, self.ha_parlato = time.time(), True

    async def _controlla_fine(self):
        if not self.ascolto:
            return
        ora = time.time()
        if self.ha_parlato and (ora - self.t_ultima_voce > SILENZIO_FINE_S or ora - self.t_inizio > MAX_FRASE_S):
            await self._fine_frase()
        elif not self.ha_parlato and ora - self.t_inizio > ATTESA_VOCE_S:
            if self.risveglio:   # resta in ascolto: si riparte da capo senza chiudere (il risveglio lo decide la frase)
                self.pcm, self.livelli, self.t_inizio = [], self.livelli[-60:], ora
                return
            log.info("XiaoZhi: nessuna voce sentita (livello massimo %.4f, %d fotogrammi)", max(self.livelli or [0]), len(self.livelli))
            self.ascolto, self.pcm = False, []

    async def _fine_frase(self, forza: bool = False):
        self.ascolto = bool(self.risveglio)   # con «Hey Alisa» lato server si continua ad ascoltare
        audio = np.concatenate(self.pcm) if self.pcm else np.zeros(0, np.float32)
        parlato = self.ha_parlato   # va letto PRIMA di azzerare, altrimenti ogni frase risulta muta
        self.pcm, self.ha_parlato, self.t_inizio, self.livelli = [], False, time.time(), self.livelli[-60:]
        log.info("XiaoZhi: fine frase: %.1f s di audio, livello massimo %.4f%s", len(audio) / RATE_IN, max(self.livelli or [0]), " (stop del dispositivo)" if forza else "")
        if (not parlato and not forza) or len(audio) < RATE_IN * 0.4:
            return
        self.t_fine_frase = time.time()
        if len(getattr(self, "gara", None) or []) > 1:
            self.punteggio = forza_voce(audio)
        asyncio.create_task(self._elabora(audio))

    async def _elabora(self, audio: np.ndarray):
        try:
            testo = (await asyncio.to_thread(self.core._voice().transcribe, audio)).strip()
        except Exception:  # noqa: BLE001
            log.warning("XiaoZhi: trascrizione fallita", exc_info=True)
            return
        log.info("XiaoZhi: trascritto in %.1f s (%d caratteri)", time.time() - self.t_fine_frase, len(testo))
        if not testo or not await self._piu_vicino():
            return
        if self.risveglio:   # «Hey Alisa» riconosciuto qui: fuori dalla finestra si ascolta solo se la frase comincia col nome
            m = RX_RISVEGLIO.match(testo)
            inizio = self.t_fine_frase - len(audio) / RATE_IN   # conta quando hai cominciato a parlare
            if inizio > self.finestra_fino and not m:
                log.info("XiaoZhi: frase ignorata (senza «Hey Alisa»)")
                return
            self.finestra_fino = 0.0   # una frase sola: poi serve di nuovo il nome
            if m:
                resto = testo[m.end():].strip()
                log.info("XiaoZhi: risveglio «Hey Alisa» riconosciuto")
                if len(resto) < 2:
                    self.stop_voce.clear()
                    self.da_dire.put_nowait("Dimmi.")
                    return
                testo = resto
        await self._attivo()
        self.n_testo = getattr(self, "n_testo", 0) + 1
        await self._json({"type": "stt", "text": testo})
        await self._json({"type": "llm", "emotion": "thinking", "text": "🤔"})
        self.stop_voce.clear()
        self.t_invio = time.time()
        self.in_attesa = True
        self.core.submit(testo, self.client)

    # --- dal cervello (thread qualsiasi) --------------------------------------------------
    def _dal_cervello(self, evt: dict):
        try:
            t, ruolo = evt.get("type"), evt.get("role")
            testo = None
            if t == "message" and ruolo == "alisai" and evt.get("files"):
                testo = "Ti ho trovato il file, ma a voce non posso mandarlo: aprilo dall'app."
            elif t == "message" and ruolo == "alisai" and (evt.get("final") or evt.get("conferma")):
                testo = evt.get("text")
            elif t == "reminder":
                testo = evt.get("text")
            elif t == "confirm":
                testo = (evt.get("prompt") or "") + " Rispondi sì o no."
            if testo:
                log.info("XiaoZhi: il cervello ha risposto in %.1f s", time.time() - getattr(self, "t_invio", time.time()))
                self.loop.call_soon_threadsafe(self.da_dire.put_nowait, testo)
        except Exception:  # noqa: BLE001
            log.debug("XiaoZhi: evento dal cervello", exc_info=True)

    # --- verso il dispositivo -------------------------------------------------------------
    async def _parla_task(self):
        while True:
            testo = await self.da_dire.get()
            try:
                await self._dici(testo)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.warning("XiaoZhi: risposta vocale", exc_info=True)

    async def _dici(self, testo: str):
        from alisai import privacy
        testo = privacy.maschera_riservati(testo)[0][:1500]
        nome, mostra = emozione(testo)
        parlato = pulisci_per_voce(testo)
        if not parlato:
            return
        self.stop_voce.clear()
        self.parla, self.in_attesa = True, False
        self.n_testo = getattr(self, "n_testo", 0) + 1
        await self._attivo()
        await self._json({"type": "llm", "emotion": nome, "text": mostra})
        await self._json({"type": "tts", "state": "start"})
        primo = True
        animata = self._si("bocca_animata", self._si("firmware_alisa"))
        prossima = None   # la frase successiva già in preparazione
        try:
            voce = self.core._voice()
            lista = frasi(parlato)
            prepara = lambda x: asyncio.create_task(asyncio.to_thread(self._sintetizza, voce, x))  # noqa: E731
            for n, f in enumerate(lista):
                if self.stop_voce.is_set():
                    break
                t_s = time.time()
                pacchetti = await (prossima or prepara(f))
                prossima = prepara(lista[n + 1]) if n + 1 < len(lista) else None   # si prepara mentre questa suona: niente silenzio tra le frasi
                log.info("XiaoZhi: voce di %d caratteri pronta dopo %.1f s di attesa", len(f), time.time() - t_s)
                if self.stop_voce.is_set():
                    break
                if primo:
                    primo = False
                    log.info("XiaoZhi: prima frase pronta %.1f s dopo la fine della tua frase", time.time() - self.t_fine_frase)
                await self._json({"type": "tts", "state": "sentence_start", "text": f})
                if animata:   # la bocca si muove finché parla («parla» è nel pacchetto di immagini dell'avatar)
                    await self._json({"type": "llm", "emotion": "parla", "text": mostra})
                for i, p in enumerate(pacchetti):
                    if self.stop_voce.is_set():
                        break
                    await self.ws.send_bytes(impacchetta(p, self.versione))
                    if i >= 8:   # i primi fotogrammi in fretta (riempiono il buffer), poi a tempo reale
                        await asyncio.sleep(FRAME_MS / 1000 * 0.95)
        finally:
            if prossima is not None:   # interrotta: la frase preparata non serve più
                prossima.cancel()
            self.parla = False
            self.t_fine_voce = self.t_attivita = time.time()
            # dopo ogni risposta si può continuare a parlare per qualche secondo senza ripetere «Hey Alisa»; con
            # xiaozhi.continua spento, solo se Alisa ha chiesto qualcosa («Dimmi.», una conferma, una domanda)
            segue = bool(parlato.strip()) and (self._si("continua", True) or aspetta_risposta(parlato))
            self.finestra_fino = time.time() + FINESTRA_S if segue else 0.0
            self.pcm, self.ha_parlato, self.t_inizio = [], False, time.time()
            if animata:
                await self._json({"type": "llm", "emotion": nome, "text": mostra})   # finito di parlare: bocca ferma
            await self._json({"type": "tts", "state": "stop"})
            self.pulizia = asyncio.create_task(self._togli_testo(self.n_testo))

    async def _togli_testo(self, numero: int):
        """La scritta della risposta sparisce poco dopo la voce (il firmware da solo la lascia scorrere finché non va in Standby)."""
        await asyncio.sleep(float(self.cfg.get_path("xiaozhi.testo_resta_s", 2.5)))
        if numero == self.n_testo:   # nel frattempo non è arrivata un'altra frase
            try:
                await self._json({"type": "tts", "state": "sentence_start", "text": ""})
            except Exception:  # noqa: BLE001 - dispositivo già scollegato
                pass

    def _sintetizza(self, voce, frase: str) -> list[bytes]:
        import io
        import wave
        wav = voce.synth_wav(frase)
        with wave.open(io.BytesIO(wav), "rb") as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if sr != RATE_OUT:
            x = ricampiona(x / 32768.0, sr, RATE_OUT) * 32768.0
        if self.cfg.get_path("xiaozhi.equalizzatore", True) not in (False, "false", "False", 0):
            x = esalta(x / 32768.0, RATE_OUT) * 32767.0
        return self.opus.codifica(np.clip(x, -32768, 32767).astype(np.int16))
