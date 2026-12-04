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
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect

log = logging.getLogger("xiaozhi")

RATE_IN = 16000          # il microfono del dispositivo
RATE_OUT = 24000         # la voce che gli rimandiamo
FRAME_MS = 60
SILENZIO_FINE_S = 0.9    # silenzio dopo la frase: la frase è finita
ATTESA_VOCE_S = 7.0      # nessuno parla: si smette di ascoltare
MAX_FRASE_S = 20.0
FINESTRA_S = 25.0        # dopo il risveglio (o una risposta) si può parlare senza ripetere «Hey Alisa»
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
    def __init__(self, ws, core, cfg, versione: int, device_id: str):
        from alisai.core import Client
        self.ws, self.core, self.cfg, self.versione = ws, core, cfg, versione
        self.sid = uuid.uuid4().hex[:12]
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
        self.parla = False         # Alisa sta parlando: il microfono non va ascoltato (eco)
        self.t_fine_voce = 0.0
        self.da_dire: asyncio.Queue = asyncio.Queue()
        self.stop_voce = asyncio.Event()
        self.t_fine_frase = 0.0
        nome = str(cfg.get_path("xiaozhi.utente", "") or "")
        self.client = Client(id=f"xz_{self.sid}", send=self._dal_cervello, kind="xiaozhi", name="XiaoZhi", user=nome)
        core.clients[self.client.id] = self.client
        self.parlante = asyncio.create_task(self._parla_task())
        log.info("XiaoZhi: dispositivo collegato (protocollo %d)", versione)

    def chiudi(self):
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
        t = j.get("type")
        if t == "hello":
            await self._json({"type": "hello", "transport": "websocket", "version": self.versione,
                              "audio_params": {"format": "opus", "sample_rate": RATE_OUT, "channels": 1, "frame_duration": FRAME_MS}})
        elif t == "listen":
            st = j.get("state")
            log.info("XiaoZhi: listen %s (%s)", st, j.get("mode", "-"))
            if st in ("start", "detect"):   # «detect» = parola di risveglio: si ascolta comunque la frase che segue
                self.stop_voce.set()     # le parli sopra: lei smette
                self.pcm, self.ascolto, self.ha_parlato, self.livelli = [], True, False, []
                self.t_inizio = time.time()
                self.finestra_fino = time.time() + FINESTRA_S   # il tocco o il riavvio dopo una risposta valgono come risveglio
            elif st == "stop" and self.ascolto:
                await self._fine_frase(forza=True)
        elif t == "abort":
            self.stop_voce.set()

    def _audio(self, dati: bytes):
        if not self.ascolto or self.parla or time.time() - self.t_fine_voce < 0.8:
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
        self.pcm, self.ha_parlato, self.t_inizio, self.livelli = [], False, time.time(), self.livelli[-60:]
        log.info("XiaoZhi: fine frase: %.1f s di audio, livello massimo %.4f%s", len(audio) / RATE_IN, max(self.livelli or [0]), " (stop del dispositivo)" if forza else "")
        if (not self.ha_parlato and not forza) or len(audio) < RATE_IN * 0.4:
            return
        self.t_fine_frase = time.time()
        asyncio.create_task(self._elabora(audio))

    async def _elabora(self, audio: np.ndarray):
        try:
            testo = (await asyncio.to_thread(self.core._voice().transcribe, audio)).strip()
        except Exception:  # noqa: BLE001
            log.warning("XiaoZhi: trascrizione fallita", exc_info=True)
            return
        log.info("XiaoZhi: trascritto in %.1f s (%d caratteri)", time.time() - self.t_fine_frase, len(testo))
        if not testo:
            return
        if self.risveglio:   # «Hey Alisa» riconosciuto qui: fuori dalla finestra si ascolta solo se la frase comincia col nome
            m = RX_RISVEGLIO.match(testo)
            if time.time() > self.finestra_fino and not m:
                log.info("XiaoZhi: frase ignorata (senza «Hey Alisa»)")
                return
            if m:
                resto = testo[m.end():].strip()
                self.finestra_fino = time.time() + FINESTRA_S
                log.info("XiaoZhi: risveglio «Hey Alisa» riconosciuto")
                if len(resto) < 2:
                    self.stop_voce.clear()
                    self.da_dire.put_nowait("Dimmi.")
                    return
                testo = resto
        await self._json({"type": "stt", "text": testo})
        await self._json({"type": "llm", "emotion": "thinking", "text": "🤔"})
        self.stop_voce.clear()
        self.t_invio = time.time()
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
        self.parla = True
        await self._json({"type": "llm", "emotion": nome, "text": mostra})
        await self._json({"type": "tts", "state": "start"})
        primo = True
        try:
            voce = self.core._voice()
            for f in frasi(parlato):
                if self.stop_voce.is_set():
                    break
                t_s = time.time()
                pacchetti = await asyncio.to_thread(self._sintetizza, voce, f)
                log.info("XiaoZhi: voce di %d caratteri sintetizzata in %.1f s", len(f), time.time() - t_s)
                if self.stop_voce.is_set():
                    break
                if primo:
                    primo = False
                    log.info("XiaoZhi: prima frase pronta %.1f s dopo la fine della tua frase", time.time() - self.t_fine_frase)
                await self._json({"type": "tts", "state": "sentence_start", "text": f})
                for i, p in enumerate(pacchetti):
                    if self.stop_voce.is_set():
                        break
                    await self.ws.send_bytes(impacchetta(p, self.versione))
                    if i >= 8:   # i primi fotogrammi in fretta (riempiono il buffer), poi a tempo reale
                        await asyncio.sleep(FRAME_MS / 1000 * 0.95)
        finally:
            self.parla = False
            self.t_fine_voce = time.time()
            self.finestra_fino = time.time() + FINESTRA_S   # dopo una risposta si può rispondere senza ridire «Hey Alisa»
            self.pcm, self.ha_parlato, self.t_inizio = [], False, time.time()
            await self._json({"type": "tts", "state": "stop"})

    def _sintetizza(self, voce, frase: str) -> list[bytes]:
        import io
        import wave
        wav = voce.synth_wav(frase)
        with wave.open(io.BytesIO(wav), "rb") as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if sr != RATE_OUT:
            x = ricampiona(x / 32768.0, sr, RATE_OUT) * 32768.0
        return self.opus.codifica(np.clip(x, -32768, 32767).astype(np.int16))
