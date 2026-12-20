"""Citofono sui piccoli schermi (dispositivi XiaoZhi con il firmware di Alisa).

Quando suonano, i sensi di casa chiamano `suona()`. I dispositivi a riposo chiedono ogni paio di secondi se c'è qualcosa;
finché l'avviso è vivo ricevono: il suono (uno solo parla), la scritta e le fotografie della telecamera, una dopo l'altra.
Le fotografie si possono chiedere solo durante l'avviso, dalla rete di casa e con la chiave del dispositivo.
Nessun pacchetto nuovo: immagini e audio con PyAV (già presente).
"""
from __future__ import annotations

import io
import logging
import struct
import threading
import time
import wave

import numpy as np

log = logging.getLogger("xiaozhi")

DURATA_S = 25.0        # quanto resta vivo l'avviso
RISUONA_S = 8.0        # una seconda scampanellata dopo questo tempo ricomincia da capo
FOTO_RIUSO_S = 0.6     # tre dispositivi insieme non chiedono tre fotografie alla telecamera
RATE = 24000
TESTO = "Hanno suonato al citofono."


def din_don(volte: int = 2) -> np.ndarray:
    """Il suono del campanello (int16 mono 24 kHz): due note che sfumano."""
    def nota(hz: float, secondi: float) -> np.ndarray:
        t = np.arange(int(RATE * secondi)) / RATE
        y = np.sin(2 * np.pi * hz * t) + 0.35 * np.sin(2 * np.pi * hz * 2 * t)
        return y * np.exp(-3.5 * t) * np.minimum(1.0, t / 0.005)
    giro = np.concatenate([nota(659.3, 0.42), nota(523.3, 0.7), np.zeros(int(RATE * 0.15))])
    return (np.tile(giro, volte) * 0.45 * 32767).astype(np.int16)


def in_ogg(pcm: np.ndarray) -> bytes:
    """OGG/Opus a pacchetti da 60 ms, il formato che il firmware sa suonare."""
    import av
    uscita = io.BytesIO()
    passo = RATE * 60 // 1000
    pcm = np.concatenate([pcm, np.zeros((-len(pcm)) % passo, np.int16)])
    with av.open(uscita, "w", format="ogg") as contenitore:
        flusso = contenitore.add_stream("libopus", rate=RATE)
        flusso.layout = "mono"
        flusso.bit_rate = 32000
        flusso.options = {"frame_duration": "60", "application": "audio"}
        for i in range(0, len(pcm), passo):
            quadro = av.AudioFrame.from_ndarray(pcm[i:i + passo].reshape(1, -1), format="s16", layout="mono")
            quadro.sample_rate = RATE
            quadro.pts = i
            contenitore.mux(flusso.encode(quadro))
        contenitore.mux(flusso.encode(None))
    return uscita.getvalue()


def in_rgb565(jpeg: bytes, lato: int) -> bytes:
    """Fotografia pronta per lo schermo: 2 byte di larghezza, 2 di altezza, poi i punti RGB565 (nessuna decodifica sul dispositivo)."""
    import av
    decodifica = av.CodecContext.create("mjpeg", "r")
    quadri = list(decodifica.decode(av.Packet(jpeg))) + list(decodifica.decode(None))
    quadro = quadri[0]
    scala = lato / max(quadro.width, quadro.height)
    larga, alta = max(2, int(quadro.width * scala) & ~1), max(2, int(quadro.height * scala) & ~1)
    piccolo = quadro.reformat(width=larga, height=alta, format="rgb565le")
    piano = piccolo.planes[0]
    righe = np.frombuffer(bytes(piano), dtype=np.uint8).reshape(alta, piano.line_size)[:, :larga * 2]
    return struct.pack("<HH", larga, alta) + righe.tobytes()


class Campanello:
    def __init__(self, core, cfg, voce_wav=None):
        self.core, self.cfg = core, cfg
        self._voce_wav = voce_wav or (lambda testo: core._voice().synth_wav(testo))
        self.n, self.nato = 0, 0.0
        self.foto_da = None            # funzione che scatta: la dà chi ha sentito suonare
        self.chi_testo = ""
        self.oratore = ""              # il dispositivo che parla (gli altri suonano soltanto)
        self.visti: set[str] = set()
        self._foto: tuple[float, bytes | None] = (0.0, None)
        self._suoni: dict[str, bytes] = {}
        self._chiave = threading.Lock()

    def acceso(self) -> bool:
        return self.cfg.get_path("xiaozhi.citofono", True) not in (False, "false", "False", 0)

    def attivo(self) -> bool:
        return bool(self.n) and time.time() - self.nato < DURATA_S

    def suona(self, foto_da=None):
        if not self.acceso() or (self.attivo() and time.time() - self.nato < RISUONA_S):
            return
        self.n = max(int(time.time()), self.n + 1)
        try:
            from alisai import livelli
            livelli.serve_il_principale("campanello")
        except Exception:  # noqa: BLE001
            pass
        self.nato, self.foto_da, self.chi_testo, self.oratore = time.time(), foto_da, "", ""
        self.visti, self._foto, self._suoni = set(), (0.0, None), {}
        log.info("citofono: avviso ai dispositivi")

    def chi(self, descrizione: str):
        """Alisa ha guardato la fotografia: lo dice il dispositivo che sta parlando."""
        if self.attivo() and descrizione:
            self.chi_testo = f"Al citofono: {descrizione[0].lower()}{descrizione[1:]}."

    def stato(self, dispositivo: str) -> dict:
        if not self.attivo():
            return {}
        if not self.oratore:
            self.oratore = dispositivo
        if dispositivo not in self.visti:
            self.visti.add(dispositivo)
            log.info("citofono: avvisato un dispositivo (%s)", "parla" if dispositivo == self.oratore else "suona")
        parla = dispositivo == self.oratore
        return {"n": self.n, "k": 2 if parla and self.chi_testo else 1,
                "testo": self.chi_testo or TESTO, "foto": self.foto_da is not None}

    def suono(self, dispositivo: str, k: int) -> bytes | None:
        if not self.attivo():
            return None
        parla = dispositivo == self.oratore
        testo = (self.chi_testo if k == 2 else TESTO) if parla else ""
        chiave = f"{k}:{testo}"
        with self._chiave:
            if chiave not in self._suoni:
                pezzi = [din_don()] if k == 1 else []
                if testo:
                    try:
                        pezzi.append(self._parlato(testo))
                    except Exception:  # noqa: BLE001 - senza voce resta il campanello
                        log.warning("citofono: voce non riuscita", exc_info=True)
                if not pezzi:
                    return None
                self._suoni[chiave] = in_ogg(np.concatenate(pezzi))
            return self._suoni[chiave]

    def _parlato(self, testo: str) -> np.ndarray:
        from alisai.xiaozhi import esalta, ricampiona
        with wave.open(io.BytesIO(self._voce_wav(testo)), "rb") as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        x = esalta(ricampiona(x, sr, RATE), RATE)
        return (np.clip(x, -1.0, 1.0) * 32767).astype(np.int16)

    def foto(self, lato: int) -> bytes | None:
        if not self.attivo() or self.foto_da is None:
            return None
        with self._chiave:
            quando, jpeg = self._foto
            if time.time() - quando > FOTO_RIUSO_S:
                try:
                    jpeg = self.foto_da() or jpeg
                except Exception:  # noqa: BLE001 - telecamera lenta o spenta: resta l'ultima
                    log.debug("citofono: fotografia", exc_info=True)
                self._foto = (time.time(), jpeg)
        if not jpeg:
            return None
        return in_rgb565(jpeg, max(120, min(320, lato)))
