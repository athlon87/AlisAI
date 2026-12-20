"""Voce: parola di attivazione, riconoscimento vocale (Whisper) e sintesi (Piper)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import logging
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

from alisai.config import resolve

log = logging.getLogger("voice")
PRONUNCE: list = []   # (regex, come si dice): nomi che la voce legge male, da voce.pronunce
RATE = 16000
FRAME = 1280  # 80 ms, dimensione richiesta da openWakeWord
# come Whisper può scrivere «Alisa» («Hey Alisa», «Ciao Alisa», «Alissa», «A Lisa», «AlisAI»);
# «Elisa» conta solo se preceduta da un saluto, per non attivarsi parlando di un'Elisa qualsiasi
WAKE_RE = re.compile(r"\b(?:(?:hey|ehi|ei|ciao|ok|okay)[\s,]+)?(?:a\s?l+is+a(?:\s?ai)?|alyssa)\b|"
                     r"\b(?:hey|ehi|ei|ciao|ok)[\s,]+elisa\b", re.I)


def _add_cuda_dlls():
    """Rende visibili le DLL CUDA installate via pip (nvidia-cublas / nvidia-cudnn).
    Su Linux ci pensa LD_LIBRARY_PATH impostato dallo script di avvio del server."""
    if os.name != "nt":
        return
    for base in map(Path, sys.path):
        nv = base / "nvidia"
        if nv.is_dir():
            for bin_dir in nv.glob("*/bin"):
                os.add_dll_directory(str(bin_dir))
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]


# ------------------------------------------------------------------ il tono della voce Edge secondo la risposta
TONI = {"calma": (0, 0), "vivace": (5, 4), "calda": (-4, 0)}   # (velocità in più, per cento; altezza, Hz). L'altezza non scende mai: abbassata, la voce suona maschile
_CALDA = re.compile(r"\b(?:mi dispiace|mi spiace|stai tranquill[oa]|coraggio|tesoro|riposa(?:ti)?|buonanotte|ti capisco|ti voglio bene|mi manch(?:i|erai|ate)|grazie|scusami|vedrai che|non ti preoccupare|auguri|in bocca al lupo|fatti forza|mi fai arrossire)\b", re.I)
_VIVACE = re.compile(r"\b(?:dai|forza|evviva|ahah\w*|bravissim[oa]|figurati|mamma mia|ma guarda|ma che|guarda che|altro che|ti sei|ma ti)\b", re.I)


def pezzi_voce(testo: str, primo: int = 28, massimo: int = 240) -> list[str]:
    """La risposta divisa per la voce dell'app: la prima frase da sola (così parte subito), poi il resto a gruppi di frasi intere.
    Si taglia solo a fine frase (. ! ? …) o a capo, mai su «:» e «;»: una voce che legge mezza frase alla volta chiude il tono a ogni pezzo e suona finta."""
    frasi = [f.strip() for f in re.split(r"(?<=[.!?…])\s+|\n+", testo or "") if f.strip()]
    pezzi, buf = [], ""
    for f in frasi:
        if not pezzi:   # il primo pezzo: almeno `primo` caratteri («Ok.» si unisce alla frase dopo)
            buf = (buf + " " + f).strip()
            if len(buf) >= primo:
                pezzi.append(buf); buf = ""
        elif buf and len(buf) + 1 + len(f) > massimo:
            pezzi.append(buf); buf = f
        else:
            buf = (buf + " " + f).strip()
    if buf:
        pezzi.append(buf)
    return pezzi


def tono_di(testo: str, vivaci_di_casa: str = "") -> str:
    """Come va detta una risposta: «calda» se consola o ringrazia senza scherzare, «vivace» se scherza o punzecchia, «calma» se informa.
    `vivaci_di_casa`: gli intercalari scelti nelle Impostazioni (separati da virgola), che contano come parlata vivace."""
    basso = testo.lower()
    casa = any(re.search(r"(?<!\w)" + re.escape(x) + r"(?!\w)", basso) for x in (v.strip().lower() for v in str(vivaci_di_casa or "").split(",")) if x)
    vivace = casa or "!" in testo or bool(_VIVACE.search(testo))
    if _CALDA.search(testo) and not vivace:
        return "calda"
    return "vivace" if vivace else "calma"


class Voice:
    def __init__(self, cfg, on_level=lambda lvl: None):
        self.cfg = cfg.get("voce", {})
        self._tono_tl = threading.local()   # la risposta intera da cui prendere il tono mentre se ne sintetizza un pezzo (synth_wav)
        PRONUNCE[:] = [(re.compile(r"\b" + re.escape(a.strip()) + r"\b", re.I), b.strip()) for a, _, b in
                       (x.partition("=") for x in str(self.cfg.get("pronunce", "") or "").split(";")) if a.strip() and b.strip()]
        self.on_level = on_level
        self.q: queue.Queue[np.ndarray] = queue.Queue(maxsize=400)
        self.stream = None
        self.whisper = None
        self.wake_asr = None
        self._wlock = threading.RLock()
        self._w_usato = 0.0
        self.wake = None
        self.wake_name = self.cfg.get("wake_word", "alisa")
        self.tts = None
        self._fb = None  # voce di riserva se quella clonata non risponde
        self.remote_tts = None  # funzione(testo) -> WAV: sul PC la voce arriva dal server
        self.speaking = threading.Event()
        self._stop_speech = threading.Event()

    # ------------------------------------------------------------- avvio
    def load(self, on_status=lambda s: None):
        # risorse elastiche: all'avvio solo un Whisper piccolo sulla CPU per sentire «Alisa»;
        # quello grande va sulla GPU solo quando c'è da trascrivere una richiesta, poi si scarica
        on_status("carico l'ascolto della parola di attivazione")
        self._load_wake_asr()
        on_status("carico la sintesi vocale")
        self._load_tts()
        self._open_mic()
        threading.Thread(target=self._scarica_se_inattivo, daemon=True, name="whisper-gc").start()

    def _load_wake_asr(self):
        from faster_whisper import WhisperModel
        self.wake_asr = WhisperModel(self.cfg.get("wake_modello", "small"), device="cpu", compute_type="int8",
                                     cpu_threads=4)
        log.info("ascolto di «%s» pronto (Whisper %s su CPU)", self.cfg.get("wake_nome", "Alisa"),
                 self.cfg.get("wake_modello", "small"))

    def _big(self):
        """Whisper grande, caricato su richiesta."""
        with self._wlock:
            if self.whisper is None:
                self._load_whisper()
            self._w_usato = time.time()
            return self.whisper

    def _scarica_se_inattivo(self):
        while True:
            time.sleep(20)
            with self._wlock:
                if self.whisper is not None and time.time() - self._w_usato > float(self.cfg.get("whisper_tieni_s", 90)):
                    self.whisper = None  # libera la VRAM della GPU
                    import gc
                    gc.collect()
                    log.info("Whisper scaricato dalla GPU (inattivo)")

    def _load_whisper(self):
        _add_cuda_dlls()
        from faster_whisper import WhisperModel
        model = self.cfg.get("whisper_modello", "large-v3-turbo")
        device = self.cfg.get("whisper_device", "auto")
        compute = self.cfg.get("whisper_compute", "float16")  # le GPU Pascal (1050 Ti) vogliono "int8"
        attempts = [("cuda", compute, model)] if device in ("auto", "cuda") else []
        if device in ("auto", "intel"):   # dopo la scheda NVIDIA: NPU / grafica Intel (componente facoltativo)
            attempts.append(("intel", "", "small"))
        attempts.append(("cpu", "int8", model if device == "cpu" else "small"))
        for dev, ctype, m in attempts:
            try:
                if dev == "intel":
                    from alisai import intel
                    w = intel.carica()
                    if w is None:
                        continue
                    self.whisper = w
                    return
                w = (WhisperModel(m, device=dev, compute_type=ctype, device_index=int(self.cfg.get("whisper_gpu", 0) or 0)) if dev == "cuda"
                     else WhisperModel(m, device=dev, compute_type=ctype))   # whisper_gpu: quale scheda (sul server 1 = 1050 Ti: la V100 resta tutta al modello)
                list(w.transcribe(np.zeros(RATE, dtype=np.float32), language="it")[0])  # verifica DLL
                self.whisper = w
                log.info("Whisper %s su %s", m, dev)
                return
            except Exception as e:  # noqa: BLE001
                log.warning("Whisper %s/%s non disponibile: %s", dev, m, e)
        raise RuntimeError("Impossibile caricare Whisper")

    def _load_wake(self):
        try:
            import openwakeword
            from openwakeword.model import Model
            openwakeword.utils.download_models(model_names=[self.wake_name])
            self.wake = Model(wakeword_models=[self.wake_name], inference_framework="onnx")
            log.info("Wake word '%s' pronta", self.wake_name)
        except Exception as e:  # noqa: BLE001
            log.warning("openWakeWord non disponibile (%s): userò il riconoscimento di 'AlisAI' con Whisper", e)
            self.wake = None

    def _load_tts(self, forza: str | None = None):
        modo = forza or self.cfg.get("tts", "piper")
        if modo == "clone":   # la tua voce clonata (motore XTTS in un processo a parte); se manca qualcosa si ripiega su Kokoro
            if clone_pronto():
                self.tts = ("clone", None)
                log.info("voce clonata pronta")
                return
            log.warning("voce clonata non disponibile (motore o campione mancanti): uso Kokoro")
            return self._load_tts("kokoro")
        if modo == "polly":   # Amazon Polly: servizio ufficiale a pagamento (chiavi AWS nel .env); senza chiavi si usa Edge
            from alisai import polly
            if polly.pronta():
                self.tts = ("polly", None)
                log.info("voce Polly pronta (%s, %s)", self.cfg.get("polly_voce", "Bianca"), self.cfg.get("polly_motore", "neural"))
                return
            log.warning("Polly: mancano le chiavi AWS nel .env, uso Edge")
            modo = "edge"
        if modo == "edge":   # voci neurali di Microsoft Edge: gratuite, richiedono internet
            try:
                import edge_tts  # noqa: F401
                self.tts = ("edge", None)
                log.info("voce Edge pronta (%s)", self.cfg.get("edge_voce", "it-IT-ElsaNeural"))
                return
            except Exception as e:  # noqa: BLE001
                log.warning("Edge TTS non disponibile (%s), uso Kokoro", e)
        if modo == "sapi":   # voce di Windows
            try:
                self._tts_sapi()
                return
            except Exception as e:  # noqa: BLE001
                log.warning("voce di Windows non disponibile (%s), uso Kokoro", e)
        if modo in ("kokoro", "edge", "sapi"):  # voce neurale Kokoro (sul server, Xeon): più naturale di Piper
            try:
                from kokoro_onnx import Kokoro
                d = resolve(self.cfg.get("kokoro_dir", "dati/kokoro"))
                self.tts = ("kokoro", Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin")))
                log.info("voce Kokoro pronta (%s)", self.cfg.get("kokoro_voce", "if_sara"))
                return
            except Exception as e:  # noqa: BLE001
                log.warning("Kokoro non disponibile (%s), uso Piper", e)
        if modo in ("piper", "kokoro"):
            path = resolve(self.cfg.get("piper_voce", "voci/it_IT-paola-medium.onnx"))
            try:
                from piper import PiperVoice
                self.tts = ("piper", PiperVoice.load(str(path)))
                return
            except Exception as e:  # noqa: BLE001
                log.warning("Piper non disponibile (%s), uso la voce di Windows", e)
        import pyttsx3
        eng = pyttsx3.init()
        for v in eng.getProperty("voices"):
            if "ital" in (v.name + str(v.languages)).lower() or "it-it" in v.id.lower():
                eng.setProperty("voice", v.id)
                break
        self.tts = ("sapi", eng)

    def _open_mic(self):
        import sounddevice as sd
        dev = self.cfg.get("microfono")
        dev = int(dev) if str(dev).strip().isdigit() else (dev or None)

        def cb(indata, frames, t, status):
            if self.speaking.is_set():
                return  # non ascoltare mentre parla (evita di sentirsi da solo)
            try:
                self.q.put_nowait(indata[:, 0].copy())
            except queue.Full:
                pass

        self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=FRAME,
                                     device=dev, callback=cb)
        self.stream.start()

    def close(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()

    def _drain(self):
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

    # ------------------------------------------------------------- ascolto
    def wait_for_wake(self, stop: threading.Event) -> str | None:
        """Blocca finché non sente la parola di attivazione.
        Ritorna "" se attivato con la wake word, oppure il comando già pronunciato
        («Alisa, accendi la luce»), None se interrotto."""
        if self.wake is None:
            return self._wait_wake_whisper(stop)
        self.wake.reset()
        self._drain()
        thr = float(self.cfg.get("soglia_wake", 0.5))
        # sotto la soglia ma sopra questa: "forse" -> controllo con Whisper gli ultimi 2 secondi
        cand = float(self.cfg.get("soglia_candidato", 0.03))
        ring = np.zeros(int(RATE * 2.2), dtype=np.int16)
        levels = np.full(20, 300.0)  # ~1,6 s di livelli recenti per il guadagno automatico
        cooldown_until = 0.0
        best, best_t = 0.0, time.time()
        while not stop.is_set():
            try:
                frame = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            ring = np.concatenate([ring[len(frame):], frame])
            rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
            levels = np.roll(levels, -1)
            levels[-1] = rms
            self.on_level(rms / 3000)
            # guadagno automatico: microfoni/mixer con livello basso (o molto alto) confondono openWakeWord,
            # che è addestrato su parlato a volume "normale"
            gain = float(np.clip(2500.0 / max(levels.max(), 1.0), 0.5, 12.0))
            x = np.clip(frame.astype(np.float32) * gain, -32768, 32767).astype(np.int16)
            score = max(self.wake.predict(x).values(), default=0.0)
            if score > best:
                best = score
            if time.time() - best_t > 60:
                if best > 0.05:
                    log.debug("wake: punteggio massimo nell'ultimo minuto %.2f (guadagno %.1f)", best, gain)
                best, best_t = 0.0, time.time()
            if score >= thr:
                self.wake.reset()
                log.info("wake word (%.2f)", score)
                return ""
            if score >= cand and time.time() > cooldown_until and self.whisper is not None:
                cooldown_until = time.time() + 1.5
                heard = self._quick_text(ring)
                if WAKE_RE.search(heard):
                    log.info("wake word confermata da Whisper (%.2f): %r", score, heard)
                    self.wake.reset()
                    return ""
                log.debug("wake scartata (%.2f): %r", score, heard)
        return None

    def _quick_text(self, audio: np.ndarray) -> str:
        """Trascrizione veloce sulla CPU (Whisper piccolo) solo per riconoscere la parola di attivazione."""
        try:
            a = audio.astype(np.float32)
            if a.size and np.abs(a).max() > 2:  # int16 -> float
                a = a / 32768.0
            segs, _ = self.wake_asr.transcribe(a, language="it", beam_size=1, vad_filter=False,
                                               without_timestamps=True, initial_prompt="Ciao Alisa.")
            return " ".join(s.text for s in segs).strip()
        except Exception:  # noqa: BLE001
            return ""

    def _wait_wake_whisper(self, stop):
        """Ascolto di «Alisa»: ogni frase breve viene trascritta dal Whisper piccolo sulla CPU (niente GPU)."""
        while not stop.is_set():
            audio = self.record(max_seconds=7, start_timeout=None, stop=stop)
            if audio is None or len(audio) < RATE * 0.3:
                continue
            heard = self._quick_text(audio)
            m = WAKE_RE.search(heard)
            if not m:
                continue
            log.info("parola di attivazione: %r", heard)
            if len(heard[m.end():].split()) < 2:
                return ""  # solo «Alisa»: il comando arriva dopo il bip
            # «Alisa, accendi la luce»: il comando lo trascrive bene il Whisper grande (GPU, solo per questo)
            full = self.transcribe(audio)
            m2 = WAKE_RE.search(full)
            return (full[m2.end():] if m2 else heard[m.end():]).strip(" ,.!?")
        return None

    def record(self, max_seconds=15.0, start_timeout: float | None = 6.0, stop=None) -> np.ndarray | None:
        """Registra una frase: aspetta che inizi a parlare e si ferma dopo un silenzio."""
        silence_end = float(self.cfg.get("silenzio_fine_frase", 0.9))
        self._drain()
        # stima del rumore di fondo
        noise = []
        for _ in range(4):
            try:
                noise.append(np.abs(self.q.get(timeout=1)).mean())
            except queue.Empty:
                break
        floor = float(np.median(noise)) if noise else 200.0
        thr = max(floor * 2.5, 350.0)
        chunks, started, silent_for, t0 = [], False, 0.0, time.time()
        while True:
            if stop is not None and stop.is_set():
                return None
            try:
                frame = self.q.get(timeout=1)
            except queue.Empty:
                continue
            lvl = float(np.abs(frame).mean())
            self.on_level(lvl / 3000)
            if not started:
                chunks = (chunks + [frame])[-4:]  # tiene un po' di audio prima dell'inizio
                if lvl > thr:
                    started = True
                elif start_timeout is not None and time.time() - t0 > start_timeout:
                    return None
                continue
            chunks.append(frame)
            silent_for = silent_for + FRAME / RATE if lvl < thr else 0.0
            if silent_for >= silence_end or len(chunks) * FRAME / RATE >= max_seconds:
                break
        self.on_level(0)
        return np.concatenate(chunks).astype(np.float32) / 32768.0

    def _prompt_trascrizione(self) -> str:
        """Suggerimento a Whisper: le parole di casa (stanze, luci) altrimenti le scambia (un nome di stanza insolito diventa un'altra parola).
        L'elenco è in `voce.vocabolario` (lista o testo separato da virgole)."""
        voci = self.cfg.get("vocabolario") or ["striscia led", "cucina", "soggiorno", "camera da letto", "giardino", "termostato", "tapparella"]
        if isinstance(voci, str):
            voci = [v.strip() for v in voci.split(",") if v.strip()]
        acc = str(self.cfg.get("accento", "") or "").strip()[:30]
        return "Alisa, assistente personale. Si parla italiano" + (f", spesso con accento {acc}" if acc else "") + ". Comandi in italiano per la casa: accendi la luce della cucina, spegni la striscia led. " + ", ".join(str(v) for v in voci[:30]) + "."

    def transcribe(self, audio: np.ndarray) -> str:
        segments, _ = self._big().transcribe(
            audio, language=self.cfg.get("lingua", "it"), beam_size=5, vad_filter=True,
            initial_prompt=self._prompt_trascrizione())
        segs = list(segments)
        ns_max = max((getattr(s, "no_speech_prob", 0) for s in segs), default=0)
        ha_ns = any(hasattr(s, "no_speech_prob") for s in segs)   # il motore Intel/OpenVINO non la espone
        # pezzi che Whisper ha quasi certamente «sentito» nel rumore: tanta probabilità di silenzio e poca sicurezza sul testo
        segs = [s for s in segs if not (getattr(s, "no_speech_prob", 0) > 0.6 and getattr(s, "avg_logprob", 0) < -0.9)]
        text = " ".join(s.text for s in segs).strip()
        # Whisper a volte "allucina" questi testi sul silenzio
        if re.fullmatch(r"(?i)[\s.]*(sottotitoli.*|grazie( a tutti)? per la visione[.!]*|amara\.org.*|.*mesmerism\.info.*|.*nostro corso gratuito.*)?", text):
            return ""
        if re.fullmatch(r"(?i)[\s.]*grazie( a tutti)?[.!]*", text) and (not ha_ns or ns_max > 0.3):   # «grazie» inventato sul silenzio (un grazie vero ha poca probabilità di silenzio)
            return ""
        # ...o ricopia pari pari un pezzo del suggerimento («assistente personale», «Comandi in italiano per la casa»): non l'ha detto nessuno
        norm = lambda t: re.sub(r"[^\w ]", "", t.lower()).strip()  # noqa: E731
        intest = norm(self._prompt_trascrizione().split(":", 1)[0])   # l'intestazione del suggerimento, com'è davvero in questa installazione
        n_t = norm(text)
        p_t, p_i = n_t.split(), intest.split()
        dentro = lambda p: bool(p) and any(p_i[i:i + len(p)] == p for i in range(len(p_i) - len(p) + 1))  # noqa: E731
        copiata = 4 <= len(p_t) <= len(p_i) and dentro(p_t)   # 4+ parole intere di fila dal suggerimento
        corta = p_t[1:] if p_t[:1] == p_i[:1] else p_t   # «Alisa, assistente personale.»
        if copiata or (2 <= len(corta) <= 3 and dentro(corta) and (not ha_ns or ns_max > 0.3)):   # la frase È un pezzo del suggerimento (non: lo contiene)
            return ""
        return text

    def listen(self) -> str:
        audio = self.record()
        return self.transcribe(audio) if audio is not None else ""

    # ------------------------------------------------------------- parlato
    def stop_speaking(self):
        self._stop_speech.set()
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:  # noqa: BLE001
            pass

    def say(self, text: str):
        text = _speakable(text)
        if not text or not self.tts:
            return
        self._stop_speech.clear()
        self.speaking.set()
        try:
            kind, engine = self.tts
            if kind == "sapi":
                engine.say(text)
                engine.runAndWait()
                return
            import sounddevice as sd
            frasi = pezzi_voce(text)   # prima frase da sola, poi gruppi di frasi intere: a mezze frasi la voce chiudeva il tono a ogni pezzo
            with ThreadPoolExecutor(max_workers=1) as prima:   # mentre una frase suona si prepara la successiva: niente silenzio in mezzo
                prossima = None
                for n, frase in enumerate(frasi):
                    if self._stop_speech.is_set():
                        break
                    audio, sr = prossima.result() if prossima else self._synth_tono(frase, text)
                    if self._stop_speech.is_set():
                        break
                    usc = self.cfg.get("uscita")
                    sd.play(audio, sr, device=(int(usc) if str(usc).strip().isdigit() else (usc or None)))
                    prossima = prima.submit(self._synth_tono, frasi[n + 1], text) if n + 1 < len(frasi) else None
                    sd.wait()
        finally:
            time.sleep(0.15)
            self._drain()
            self.speaking.clear()

    def _synth_tono(self, pezzo: str, intera: str | None = None):
        """Sintetizza un pezzo con il tono e la velocità della risposta intera (se data): tutti i pezzi suonano come una frase sola."""
        tl = getattr(self, "_tono_tl", None)
        if tl is not None:
            tl.da = intera if intera and intera != pezzo else None
        try:
            return self._synth(pezzo)
        finally:
            if tl is not None:
                tl.da = None

    def synth_wav(self, text: str, tono_da: str | None = None) -> bytes:
        """Sintetizza il testo in un file WAV (per i client remoti, es. il telefono).
        `tono_da`: la risposta intera di cui questo testo è un pezzo, così tutti i pezzi hanno lo stesso tono e la stessa velocità."""
        import wave
        audio, sr = self._synth_tono(_speakable(text), tono_da)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(audio.astype(np.int16).tobytes())
        return buf.getvalue()

    def _tts_sapi(self):
        import pyttsx3
        eng = pyttsx3.init()
        scelta = self.cfg.get("sapi_voce", "")
        for v in eng.getProperty("voices"):
            if (scelta and scelta.lower() in v.name.lower()) or (not scelta and ("ital" in (v.name + str(v.languages)).lower() or "it-it" in v.id.lower())):
                eng.setProperty("voice", v.id)
                break
        self.tts = ("sapi", eng)

    def _prosodia(self, text: str) -> dict:
        """Velocità e altezza per Edge: quelle scelte nelle Impostazioni, più il tono della risposta se «tono secondo la risposta» è acceso."""
        piu, hz = 0, 0
        fisso = getattr(getattr(self, "_tono_tl", None), "tono", None)
        if fisso in TONI:   # un tono fisso (il citofono: sempre lo stesso, frase dopo frase)
            piu, hz = TONI[fisso]
        elif self.cfg.get("tono_auto") in (True, "true", "True", 1):
            tono = tono_di(getattr(getattr(self, "_tono_tl", None), "da", None) or text, self.cfg.get("intercalari", ""))
            piu, hz = TONI[tono]
            log.info("voce: tono %s", tono)
        piu += int(getattr(getattr(self, "_tono_tl", None), "piu", 0) or 0)   # per esempio il citofono: un po' più svelta
        return {"rate": f"{int(round((float(self.cfg.get('velocita', 1.0)) - 1) * 100)) + piu:+d}%", "pitch": f"{hz:+d}Hz"}

    def _edge(self, text: str):
        """Sintesi con le voci neurali di Edge (mp3 -> PCM 24 kHz)."""
        import asyncio
        import io

        import av
        import edge_tts
        voce = self.cfg.get("edge_voce", "it-IT-ElsaNeural")
        prosodia = self._prosodia(text)

        async def go():
            buf = bytearray()
            async for ch in edge_tts.Communicate(text, voce, **prosodia).stream():
                if ch["type"] == "audio":
                    buf.extend(ch["data"])
            return bytes(buf)
        mp3 = asyncio.run(go())
        if not mp3:
            raise RuntimeError("Edge TTS non ha risposto (serve internet)")
        res = av.AudioResampler(format="s16", layout="mono", rate=24000)
        parti = []
        with av.open(io.BytesIO(mp3)) as c:
            for fr in c.decode(audio=0):
                for o in res.resample(fr):
                    parti.append(o.to_ndarray().reshape(-1))
            for o in res.resample(None):
                parti.append(o.to_ndarray().reshape(-1))
        return np.concatenate(parti).astype(np.int16), 24000

    def _polly_args(self, text: str) -> dict:
        rate = self._prosodia(text)["rate"]   # «+5%»: il tono (pitch) Polly neurale non lo cambia, la velocità sì
        f = self._polly_alza()   # voce più chiara: Polly parla più lenta di f, poi l'audio suona f volte più veloce (stesso ritmo, tono più alto)
        voce = self.cfg.get("polly_voce", "Bianca")
        motore = "generative" if voce in ("Beatrice", "Lorenzo") else self.cfg.get("polly_motore", "neural")   # esistono solo nel motore generativo
        return {"voce": voce, "motore": motore,
                "velocita": round((100 + int(rate.rstrip("%"))) / f - 100), "regione": self.cfg.get("polly_regione", "eu-central-1")}

    def _polly_volume(self) -> float:
        try:   # Polly esce ~3,5 dB più bassa di Edge: 1.6 la porta allo stesso livello
            return min(3.0, max(0.5, float(self.cfg.get("polly_volume", 1.6) or 1.6)))
        except (TypeError, ValueError):
            return 1.6

    @staticmethod
    def _guadagno(a, g: float):
        return a if g == 1.0 else np.clip(a.astype(np.float32) * g, -32767, 32767).astype(np.int16)

    def _polly_alza(self) -> float:
        try:
            return min(1.25, max(1.0, float(self.cfg.get("polly_alza", 1.0) or 1.0)))   # mai più basso dell'originale
        except (TypeError, ValueError):
            return 1.0

    def _polly(self, text: str):
        """Polly intero: mp3 -> PCM 24 kHz mono."""
        import av

        from alisai import polly
        mp3 = b"".join(polly.flusso_mp3(_speakable(text), **self._polly_args(text)))
        if not mp3:
            raise RuntimeError("Polly non ha mandato audio")
        res = av.AudioResampler(format="s16", layout="mono", rate=24000)
        alza = self._polly_alza()
        parti = []
        with av.open(io.BytesIO(mp3)) as c:
            for fr in c.decode(audio=0):
                if alza != 1.0:
                    fr.sample_rate = round(fr.sample_rate * alza)
                for o in res.resample(fr):
                    parti.append(o.to_ndarray().reshape(-1))
            for o in res.resample(None):
                parti.append(o.to_ndarray().reshape(-1))
        return self._guadagno(np.concatenate(parti).astype(np.int16), self._polly_volume()), 24000

    def a_pezzi(self) -> bool:
        return bool(self.tts) and self.tts[0] in ("edge", "polly")

    def flusso(self, text: str, tono_da: str | None = None):
        """PCM 48 kHz stereo man mano che arriva, dal motore in uso (Polly, se non risponde subito Edge)."""
        if self.tts and self.tts[0] == "polly":
            try:
                gen = self.polly_flusso(text, tono_da)
                primo = next(gen)
            except Exception as e:  # noqa: BLE001
                log.warning("voce Polly non riuscita (%s): uso Edge", str(e)[:150])
            else:
                yield primo
                yield from gen
                return
        yield from self.edge_flusso(text, tono_da)

    def polly_flusso(self, text: str, tono_da: str | None = None):
        import av

        from alisai import polly
        dec = av.CodecContext.create("mp3", "r")
        res = av.AudioResampler(format="s16", layout="stereo", rate=48000)

        alza, vol = self._polly_alza(), self._polly_volume()

        def pcm(frames):
            for fr in frames:
                if alza != 1.0:
                    fr.sample_rate = round(fr.sample_rate * alza)
                for o in res.resample(fr):
                    yield self._guadagno(o.to_ndarray(), vol).tobytes()

        def decodifica(pk):
            try:
                return dec.decode(pk)
            except av.error.InvalidDataError:   # il tag ID3 in testa all'mp3 di Polly non è audio: si salta
                return []
        for ch in polly.flusso_mp3(_speakable(text), **self._polly_args(tono_da or text)):
            for pk in dec.parse(ch):
                yield from pcm(decodifica(pk))
        for pk in dec.parse(None):
            yield from pcm(decodifica(pk))
        yield from pcm(dec.decode(None))
        for o in res.resample(None):
            yield self._guadagno(o.to_ndarray(), vol).tobytes()

    def edge_flusso(self, text: str, tono_da: str | None = None):
        """Edge a pezzi: PCM 48 kHz stereo 16 bit (il formato di Discord) man mano che l'mp3 arriva.
        La voce può partire dopo ~0,3 s invece di aspettare tutto il file (~1,3 s fissi per risposta)."""
        import asyncio
        import queue as _q
        import threading

        import av
        import edge_tts
        voce = self.cfg.get("edge_voce", "it-IT-ElsaNeural")
        prosodia = self._prosodia(tono_da or text)   # a pezzi: il tono lo decide la risposta intera
        testo = _speakable(text)
        out: _q.Queue = _q.Queue()

        def _pcm(frames, res):
            for fr in frames:
                for o in res.resample(fr):
                    out.put(o.to_ndarray().tobytes())

        def run():
            async def go():
                dec = av.CodecContext.create("mp3", "r")
                res = av.AudioResampler(format="s16", layout="stereo", rate=48000)
                async for ch in edge_tts.Communicate(testo, voce, **prosodia).stream():
                    if ch["type"] == "audio" and ch["data"]:
                        for pk in dec.parse(ch["data"]):
                            _pcm(dec.decode(pk), res)
                for pk in dec.parse(None):
                    _pcm(dec.decode(pk), res)
                _pcm(dec.decode(None), res)
                for o in res.resample(None):
                    out.put(o.to_ndarray().tobytes())
            try:
                asyncio.run(go())
                out.put(None)
            except Exception as e:  # noqa: BLE001
                out.put(e)
        threading.Thread(target=run, daemon=True, name="edge-flusso").start()
        while True:
            x = out.get(timeout=20)
            if x is None:
                return
            if isinstance(x, Exception):
                raise x
            yield x

    def _sapi_wav(self, text: str):
        """Voce di Windows: un motore nuovo per ogni frase (COM vuole lo stesso thread che lo ha creato)."""
        import os
        import tempfile
        import wave
        try:
            import comtypes
            comtypes.CoInitialize()
        except Exception:  # noqa: BLE001
            pass
        import pyttsx3
        eng = pyttsx3.init()
        scelta = self.cfg.get("sapi_voce", "")
        for v in eng.getProperty("voices"):
            if (scelta and scelta.lower() in v.name.lower()) or (not scelta and ("ital" in (v.name + str(v.languages)).lower() or "it-it" in v.id.lower())):
                eng.setProperty("voice", v.id)
                break
        eng.setProperty("rate", int(200 * float(self.cfg.get("velocita", 1.0))))
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            eng.save_to_file(text, tmp)
            eng.runAndWait()
            with wave.open(tmp) as w:
                return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()
        finally:
            os.unlink(tmp)
    def _synth(self, text: str):
        """Audio int16 + frequenza: dalla voce remota del server se impostata (stessa voce ovunque),
        altrimenti Kokoro o Piper locali."""
        if self.remote_tts:
            try:
                import wave
                tono = getattr(getattr(self, "_tono_tl", None), "da", None)
                with wave.open(io.BytesIO(self.remote_tts(text, tono) if tono else self.remote_tts(text))) as w:
                    return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()
            except Exception as e:  # noqa: BLE001
                log.debug("voce del server non disponibile: %s", e)
        kind, engine = self.tts
        if kind == "clone":
            try:
                return self._clone(text)
            except Exception as e:  # noqa: BLE001
                log.warning("voce clonata non riuscita (%s): ripiego su Kokoro", e)
                if self._fb is None:
                    f = Voice({"voce": {**self.cfg, "tts": "kokoro"}})
                    f._load_tts()
                    self._fb = f
                return self._fb._synth(text)
        if kind == "polly":   # Polly non risponde: si ripiega su Edge (e da lì su Kokoro), mai in silenzio
            try:
                return self._polly(text)
            except Exception as e:  # noqa: BLE001
                log.warning("voce Polly non riuscita (%s): uso Edge", str(e)[:150])
                kind = "edge"
        if kind == "edge":   # Edge è un servizio internet: se non risponde si riprova una volta, poi si ripiega su Kokoro (locale), mai in silenzio
            for tentativo in range(2):
                try:
                    return self._edge(text)
                except Exception as e:  # noqa: BLE001
                    log.warning("voce Edge non riuscita (%s)%s", str(e)[:100], ": riprovo" if tentativo == 0 else ": uso Kokoro")
            try:
                if self._fb is None:
                    f = Voice({"voce": {**self.cfg, "tts": "kokoro"}})
                    f._load_tts()
                    self._fb = f
                return self._fb._synth(text)
            except Exception as e:  # noqa: BLE001
                log.warning("anche la voce di riserva non è disponibile: %s", e)
                raise
        if kind == "sapi":
            return self._sapi_wav(text)
        if kind == "kokoro":
            s, sr = engine.create(text, voice=self.cfg.get("kokoro_voce", "if_sara"),
                                  speed=float(self.cfg.get("velocita", 1.0)), lang="it")
            s = np.clip(s, -1, 1).astype(np.float32); f = min(len(s) // 2, int(sr * .012))
            if f > 0:
                s[:f] *= np.linspace(0, 1, f); s[-f:] *= np.linspace(1, 0, f)
            return (s * 32767).astype(np.int16), sr
        return self._piper(engine, text)

    def _clone(self, text: str):
        """Voce clonata: il motore XTTS gira in un processo a parte (si accende alla prima frase e si spegne da solo)."""
        import wave
        wav = _clone_worker().sintetizza(text, float(self.cfg.get("velocita", 1.0)))
        with wave.open(io.BytesIO(wav)) as w:
            return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()

    def _piper(self, voice, text):
        scale = float(self.cfg.get("velocita", 1.0))
        try:  # piper-tts >= 1.3
            from piper import SynthesisConfig
            chunks = list(voice.synthesize(text, syn_config=SynthesisConfig(length_scale=scale)))
            return np.concatenate([c.audio_int16_array for c in chunks]), chunks[0].sample_rate
        except ImportError:  # piper-tts 1.2
            raw = b"".join(voice.synthesize_stream_raw(text, length_scale=scale))
            return np.frombuffer(raw, dtype=np.int16), voice.config.sample_rate


_UN = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici",
       "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove"]
_DEC = ["", "", "venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta"]


def _num_it(n: int) -> str:
    """Numero intero in lettere (italiano): così la voce non legge le cifre a caso."""
    if n < 20:
        return _UN[n]
    if n < 100:
        d, u = divmod(n, 10)
        w = _DEC[d]
        if u in (1, 8):
            w = w[:-1]
        return w + ("tré" if u == 3 else (_UN[u] if u else ""))
    if n < 1000:
        c, r = divmod(n, 100)
        w = "cento" if c == 1 else _UN[c] + "cento"
        if 80 <= r < 90:
            w = w[:-1]
        return w + (_num_it(r) if r else "")
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        w = "mille" if m == 1 else _num_it(m) + "mila"
        return w + (" " + _num_it(r) if r else "")
    if n < 1_000_000_000:
        m, r = divmod(n, 1_000_000)
        w = "un milione" if m == 1 else _num_it(m) + " milioni"
        return w + (" " + _num_it(r) if r else "")
    return " ".join(_UN[int(c)] for c in str(n))


_MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre")
_ABBR = ((r"\bad es\.", "ad esempio"), (r"\becc\.(?=\s+(?-i:[A-ZÀ-Ù])|\s*$)", "eccetera."), (r"\becc\.", "eccetera"), (r"\bdott\.ssa\b", "dottoressa"),
         (r"\bdott\.", "dottor"), (r"\bsig\.ra\b", "signora"), (r"\bsig\.", "signor"), (r"\bn°\s*(?=\d)", "numero "), (r"\bca\.(?=\s*\d)", "circa"))
_UNITA = (("kWh", "chilowattora", "chilowattora"), ("km(?!/)", "chilometro", "chilometri"), ("kg", "chilo", "chili"), ("cm", "centimetro", "centimetri"),
          ("mm", "millimetro", "millimetri"), ("min", "minuto", "minuti"), ("ms", "millisecondo", "millisecondi"))


def _da_scritto_a_detto(t: str) -> str:
    """Le forme che si scrivono ma non si dicono: date, euro davanti alla cifra, primo del mese, abbreviazioni, unità, elenchi puntati, numeri sotto zero."""
    def data(m):
        g, me, a = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= g <= 31 and 1 <= me <= 12):
            return m.group(0)
        anno = str(int(a) + 2000 if len(a) == 2 else int(a))
        return ("primo" if g == 1 else str(g)) + " " + _MESI[me - 1] + " " + anno
    t = re.sub(r"(?<![\d./])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/])", data, t)
    t = re.sub(r"\b([Ii])l (?=(?:8|11) (?:" + "|".join(_MESI) + r")\b)", lambda m: ("L" if m.group(1) == "I" else "l") + "'", t)   # «l'otto», «l'undici»
    t = re.sub(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b", r"\1 punto \2 punto \3 punto \4", t)   # indirizzi: non sono migliaia né decimali
    t = re.sub(r"(?<!\d)1°(?=\s+(?:" + "|".join(_MESI) + r")\b)", "primo", t, flags=re.I)
    t = re.sub(r"€\s*(\d+(?:\.\d{3})*(?:,\d{1,2})?)", r"\1 euro", t)
    for rx, come in _ABBR:
        t = re.sub(rx, come, t, flags=re.I)
    for sigla, uno, tanti in _UNITA:
        t = re.sub(r"(?<![\w.,])1\s*(?:" + sigla + r")(?!\w)", "un " + uno, t)
        t = re.sub(r"(?<=\d)\s*(?:" + sigla + r")(?!\w)", " " + tanti, t)
    t = re.sub(r"(?m)^[ \t]*(?:[-*•]|\d{1,2}[.)])[ \t]+", "", t)                    # il segno dell'elenco non si legge
    t = re.sub(r"([:;,])[ \t]*\n\s*", r"\1 ", t)                                    # «Ecco:» a capo: niente doppia pausa
    t = re.sub(r"(?<![\w.,)])-(?=\d)", "meno ", t)                                  # -3 gradi
    t = re.sub(r"\b(\d{1,3})-(\d{1,3})(?=\s+(?:euro|minuti|gradi|giorni|ore|metri|chilometri|persone|volte)\b)", r"\1 o \2", t)   # «10-15 euro»
    return t


def _speakable(text: str) -> str:
    """Prepara il testo per la voce: toglie simboli, emoji e link; legge numeri, orari, unità e sigle in italiano."""
    t = re.sub(r"\[([^\]\n]{1,80})\]\(https?://[^)\s]+\)", r"\1", text)             # link con un nome: si dice il nome
    t = re.sub(r"https?://[^\s)]*[^\s).,;:!?]", "il link", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]", "", t)          # emoji e simboli
    t = re.sub(r"(?<!\*)\*(?!\*)[^*\n]{2,60}\*(?!\*)", "", t)        # didascalie *sorriso ironico*
    t = re.sub(r"[`*_#>~|]+", "", t)
    t = t.replace("AlisAI", "Alisa").replace("Alisai", "Alisa")
    t = _da_scritto_a_detto(t)
    for rx, come in PRONUNCE:   # nomi che la voce legge male (Impostazioni → Voce → Come pronunciare certi nomi)
        t = rx.sub(come, t)
    t = re.sub(r"(?<=\d)\s*kW\b", " chilowatt", t)
    t = re.sub(r"(?<=\d)\s*W\b", " watt", t)   # solo dopo un numero: una W in un nome non è un watt
    for a, b in (("°C", " gradi"), ("°", " gradi"), ("%", " per cento"), ("km/h", " chilometri orari"), ("m/s", " metri al secondo"),
                 ("&", " e "), ("•", ". "), ("–", ", "), ("—", ", "), ("…", "."), ("€", " euro"),
                 (" GB", " giga"), (" MB", " mega"), (" TB", " tera"), (" kW", " chilowatt"), ("TV", "tivù"), ("HA ", "Home Assistant "),
                 ("Ti ", "ti "), ("VRAM", "vi ram"), ("GPU", "gi pi u"), ("CPU", "ci pi u"), ("RAM", "ram"), ("PC", "pi ci")):
        t = t.replace(a, b)
    def ora(m):
        pre, h, mi = m.group(1), int(m.group(2)), int(m.group(3))
        if h > 24 or mi > 59:
            return m.group(0)
        nome = "una" if h == 1 else _num_it(h)
        s = (pre or "le ") + nome if h != 1 or pre else "l'una"
        return s + (" e " + _num_it(mi) if mi else "")
    t = re.sub(r"\b((?:alle|dalle|verso le|per le|le)\s+)?(\d{1,2}):(\d{2})\b", ora, t, flags=re.I)
    t = re.sub(r"\b(RTX|GTX)\s*(\d{2})(\d{2})\b", lambda m: f"{m.group(1)} {_num_it(int(m.group(2)))} {_num_it(int(m.group(3)))}", t)
    t = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b", lambda m: m.group(0).replace(".", ""), t)
    t = re.sub(r"(\d+)[.,](\d{1,2})\b", lambda m: _num_it(int(m.group(1))) + " virgola " + (
        ("zero " if m.group(2).startswith("0") and len(m.group(2)) > 1 else "") + _num_it(int(m.group(2)))), t)
    t = re.sub(r"\b\d{1,9}\b", lambda m: _num_it(int(m.group(0))), t)
    t = re.sub(r"\b\d{10,}\b", lambda m: " ".join(_UN[int(c)] for c in m.group(0)), t)
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\(([^)]{1,80})\)", r", \1,", t)                                             # le parentesi diventano una pausa
    t = re.sub(r"\s+([,.;:!?])", r"\1", t); t = re.sub(r",\s*([.!?])", r"\1", t)
    t = re.sub(r"([.!?])(\s*[.!?])+", r"\1", t)
    return re.sub(r"\s+", " ", t).strip(" ,")

# ------------------------------------------------------------------ clonazione della voce (XTTS-v2, ambiente a parte)
def _dati():
    from alisai.config import DATA
    return DATA


def clone_python() -> Path | None:
    for rel in ("bin/python", "Scripts/python.exe"):
        p = _dati() / "clone_venv" / rel
        if p.exists():
            return p
    return None


def clone_riferimento() -> Path:
    return _dati() / "voce_clone" / "riferimento.wav"


def clone_motore_installato() -> bool:
    return clone_python() is not None and (_dati() / "clone_modelli" / "xtts_v2" / "model.pth").exists()


def clone_pronto() -> bool:
    return clone_motore_installato() and clone_riferimento().exists()


def prepara_riferimento(raw: bytes, dst: Path) -> float:
    """Qualsiasi audio (mp3, wav, m4a, ogg, webm, anche un video) -> WAV mono 24 kHz di 6-25 secondi, senza silenzi ai bordi.
    Ritorna la durata in secondi."""
    import wave

    import av
    res = av.AudioResampler(format="s16", layout="mono", rate=24000)
    parti = []
    try:
        with av.open(io.BytesIO(raw)) as c:
            if not c.streams.audio:
                raise ValueError("Questo file non contiene audio")
            for fr in c.decode(audio=0):
                parti += [o.to_ndarray().reshape(-1) for o in res.resample(fr)]
            parti += [o.to_ndarray().reshape(-1) for o in res.resample(None)]
    except av.error.FFmpegError as e:
        raise ValueError("Non riesco a leggere questo file audio") from e
    if not parti:
        raise ValueError("Non riesco a leggere questo file audio")
    a = np.concatenate(parti).astype(np.int16)
    amp = np.abs(a.astype(np.float32))
    attivi = np.where(amp > max(300.0, float(amp.max()) * 0.02))[0]
    if attivi.size:
        a = a[max(0, attivi[0] - 2400): attivi[-1] + 2400]
    a = a[: 24000 * 25]
    if len(a) < 24000 * 6:
        raise ValueError("Troppo breve: servono almeno 6 secondi di voce (meglio 15-25)")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(a.tobytes())
    return len(a) / 24000


class _CloneWorker:
    PORTA = 8799

    def __init__(self):
        self._lock = threading.Lock()
        self._proc = None

    def _vivo(self) -> bool:
        import requests
        try:
            return requests.get(f"http://127.0.0.1:{self.PORTA}/ping", timeout=2).status_code == 200
        except Exception:  # noqa: BLE001
            return False

    def _avvia(self):
        import subprocess
        if self._vivo():
            return
        py = clone_python()
        if py is None:
            raise RuntimeError("motore di clonazione non installato")
        script = Path(__file__).with_name("clone_worker.py")
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        log.info("avvio il motore di clonazione (la prima frase richiede circa un minuto)")
        self._proc = subprocess.Popen([str(py), str(script), str(_dati() / "clone_modelli" / "xtts_v2"), str(self.PORTA)],
                                      stdout=subprocess.DEVNULL, stderr=open(_dati() / "clone_worker.log", "ab"), creationflags=creation)
        for _ in range(240):   # fino a 4 minuti per caricare il modello su CPU
            if self._proc.poll() is not None:
                raise RuntimeError("il motore di clonazione si è fermato: vedi dati/clone_worker.log")
            if self._vivo():
                return
            time.sleep(1)
        raise RuntimeError("il motore di clonazione non risponde")

    def sintetizza(self, testo: str, velocita: float) -> bytes:
        import requests
        with self._lock:   # un solo avvio alla volta
            self._avvia()
        r = requests.post(f"http://127.0.0.1:{self.PORTA}/tts", json={"testo": testo, "velocita": velocita,
                          "riferimento": str(clone_riferimento())}, timeout=300)
        r.raise_for_status()
        return r.content


_CW: _CloneWorker | None = None


def _clone_worker() -> _CloneWorker:
    global _CW
    if _CW is None:
        _CW = _CloneWorker()
    return _CW


VOCI = {   # scelte della procedura guidata: id -> (motore, voce)
    "clone": ("clone", ""),
    "sara": ("kokoro", "if_sara"),
    "nicola": ("kokoro", "im_nicola"),
    "paola": ("piper", "voci/it_IT-paola-medium.onnx"),
    "riccardo": ("piper", "voci/it_IT-riccardo-x_low.onnx"),
    "elsa": ("edge", "it-IT-ElsaNeural"),
    "isabella": ("edge", "it-IT-IsabellaNeural"),
    "diego": ("edge", "it-IT-DiegoNeural"),
    "beatrice": ("polly", "Beatrice"),
    "bianca": ("polly", "Bianca"),
    "adriano": ("polly", "Adriano"),
    "windows": ("sapi", ""),
}
_ANTEPRIME: dict = {}


def anteprima(cfg, scelta: str, testo: str) -> bytes:
    """WAV di prova per una delle voci della procedura guidata (le voci già caricate restano in memoria)."""
    motore, voce = VOCI[scelta]
    if scelta not in _ANTEPRIME:
        c = type(cfg)(cfg)
        c["voce"] = {**cfg.get("voce", {}), "tts": motore, "kokoro_voce": voce, "piper_voce": voce, "edge_voce": voce, "polly_voce": voce, "sapi_voce": voce}
        v = Voice(c)
        v._load_tts()
        if v.tts[0] != motore:   # il motore chiesto non c'è (es. la voce di Windows su Linux): niente ripiego silenzioso
            raise RuntimeError({"sapi": "La voce di Windows c'è solo su Windows",
                                "clone": "La voce clonata non è pronta: servono il motore e un campione",
                                "polly": "Polly non è pronta: servono AWS_ACCESS_KEY_ID e AWS_SECRET_ACCESS_KEY nel .env"}.get(motore, f"Motore {motore} non disponibile"))
        _ANTEPRIME[scelta] = v
    v = _ANTEPRIME[scelta]
    v.cfg["velocita"] = float(cfg.get("voce", {}).get("velocita", 1.0))   # la velocità cambia a ogni prova
    return v.synth_wav(testo)