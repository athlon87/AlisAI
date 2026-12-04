"""Orchestratore: collega cervello, voce, interfaccia, promemoria e skill."""
from __future__ import annotations

import logging
import queue
import re
import shutil
import threading
import time
from datetime import datetime

import numpy as np

from alisai.brain import Brain
from alisai.config import DATA, PENDING, SKILLS
from alisai.memory import Memory
from alisai.tools import REGISTRY, load_core_tools, load_skills

log = logging.getLogger("app")
YES = re.compile(r"\b(s[iì]|certo|conferm|procedi|vai|ok|okay|esatto|fallo|affermativo)\b", re.I)


class VoiceMixin:
    """Parte comune a modalità autonoma e client: eventi verso l'interfaccia e ciclo vocale.
    Richiede gli attributi cfg, emit_cb, voice, voice_enabled, stop e il metodo submit()."""

    greeting = "Sistemi online."

    # ------------------------------------------------------------- eventi UI
    def emit(self, type_, **data):
        try:
            self.emit_cb({"type": type_, **data})
        except Exception:  # noqa: BLE001
            log.debug("emit fallito", exc_info=True)

    def state(self, s, detail=""):
        self.emit("state", state=s, detail=detail)

    def _voice_boot(self):
        from alisai.voice import Voice
        try:
            self.state("boot", "avvio dei sistemi vocali")
            v = Voice(self.cfg, on_level=lambda lvl: self.emit("level", value=min(1.0, lvl)))
            v.load(on_status=lambda s: self.state("boot", s))
            if hasattr(self, "_remote_tts"):  # client collegato al server: parla con la voce del server
                v.remote_tts = self._remote_tts
            self.voice = v
            self.voice_enabled.set()
            self.state("idle", "in ascolto della parola di attivazione")
            threading.Thread(target=self._saluto_avvio, daemon=True, name="saluto").start()   # in un thread: l'ascolto parte subito
            self._voice_loop()
        except Exception as e:  # noqa: BLE001
            log.exception("voce non disponibile")
            self.state("idle", f"voce non disponibile: {e}")
            self.emit("message", role="system", text=f"Voce disattivata: {e}. Puoi comunque scrivermi.")

    def _saluto_avvio(self):
        """Un solo saluto con una sola voce: «Buongiorno Tommaso.» e una battuta. Sul PC collegato al server si aspetta il collegamento,
        così parla con la voce del server (e non prima con quella locale, poi con un'altra)."""
        from alisai import saluti
        try:
            ev = getattr(self, "connected", None)
            if ev is not None:
                ev.wait(15)
            self.say(saluti.saluto(str(self.cfg.get("nome_utente", "")), str(self.cfg.get("personalita", "brillante")), dati=self._dati_saluto()))
        except Exception:  # noqa: BLE001
            log.debug("saluto non pronunciato", exc_info=True)

    def _dati_saluto(self):
        """I numeri veri per il saluto (solo conteggi). Col server collegato li compone il server (`_frase_dati`); da solo, qui dai database."""
        try:
            if hasattr(self, "_frase_dati"):
                return {"frase": self._frase_dati()}
            from alisai import saluti
            return saluti.dati_veri(getattr(self, "memory", None), REGISTRY.context.get("archivio"))
        except Exception:  # noqa: BLE001
            log.debug("dati del saluto non letti", exc_info=True)
            return None

    def toggle_voice(self) -> bool:
        if not self.voice:
            return False
        if self.voice_enabled.is_set():
            self.voice_enabled.clear()
            self.state("idle", "microfono disattivato")
        else:
            self.voice_enabled.set()
            self.state("idle", "in ascolto della parola di attivazione")
        return self.voice_enabled.is_set()

    # ------------------------------------------------------------- voce
    def _voice_loop(self):
        v = self.voice
        while not self.stop.is_set():
            if not self.voice_enabled.wait(timeout=0.5):
                continue
            self.state("idle", "in ascolto della parola di attivazione")
            stop = self._wake_stop()
            pre = v.wait_for_wake(stop)
            stop.set()
            if pre is None:
                continue
            text = pre
            if not text:
                _chime()
                self.state("listening", "ti ascolto")
                text = v.listen()
            # modalità conversazione: dopo la risposta ascolta ancora qualche secondo
            while text and not self.stop.is_set():
                done = self.submit(text, "voce")
                done.wait(300)
                self.state("listening", "puoi continuare")
                audio = v.record(start_timeout=4.0)
                text = v.transcribe(audio) if audio is not None else ""

    def _wake_stop(self):
        """Evento che interrompe l'attesa della wake word se il microfono viene spento."""
        ev = threading.Event()

        def watch():
            while not ev.is_set():
                if self.stop.is_set() or not self.voice_enabled.is_set():
                    ev.set()
                time.sleep(0.3)

        threading.Thread(target=watch, daemon=True).start()
        return ev

    def say(self, text):
        if self.voice and text:
            self.state("speaking", "")
            self.voice.say(text)


class AlisAIApp(VoiceMixin):
    """Modalità autonoma: tutto sul PC (usata anche quando il server non è raggiungibile)."""

    def __init__(self, cfg, use_voice=True, emit=None):
        self.cfg = cfg
        self.emit_cb = emit or (lambda evt: None)
        self.memory = Memory(DATA / "memoria.db")
        REGISTRY.context.update(cfg=cfg, memory=self.memory, app=self)
        REGISTRY.confirm = self.confirm
        load_core_tools()
        self.skills = load_skills(SKILLS)
        self.brain = Brain(cfg, self.memory, REGISTRY)
        self.voice = None
        self.voice_wanted = use_voice and cfg.get_path("voce.attiva", True)
        self.voice_enabled = threading.Event()
        self.jobs: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.current_source = "testo"
        self._confirm_q: queue.Queue = queue.Queue()
        self.ui_confirm = emit is not None
        self.console_confirm = emit is None

    def start(self):
        threading.Thread(target=self._worker, daemon=True, name="worker").start()
        threading.Thread(target=self._reminder_loop, daemon=True, name="promemoria").start()
        self.emit("info", brain=self.brain.describe(), tools=len(REGISTRY.tools), skills=self.skills,
                  pending=[p.stem for p in PENDING.glob("*.py")])
        if self.voice_wanted:
            threading.Thread(target=self._voice_boot, daemon=True, name="voce").start()
        else:
            self.state("idle", "pronto (solo testo)")

    # ------------------------------------------------------------- richieste
    def submit(self, text: str, source="testo") -> threading.Event:
        done = threading.Event()
        self.jobs.put((text.strip(), source, done))
        return done

    def _worker(self):
        while not self.stop.is_set():
            text, source, done = self.jobs.get()
            try:
                if text:
                    self._handle(text, source)
            except Exception as e:  # noqa: BLE001
                log.exception("errore nella richiesta")
                self.emit("message", role="system", text=f"Errore: {e}")
            finally:
                if self.voice and self.voice_enabled.is_set():
                    self.state("idle", "in ascolto della parola di attivazione")
                else:
                    self.state("idle", "pronto")
                done.set()

    def _handle(self, text, source):
        self.current_source = source
        self.emit("message", role="user", text=text)
        if text.startswith("/"):
            reply = self.command(text)
            self.emit("message", role="system", text=reply)
            return
        self.state("thinking", "elaboro")
        answer = self.brain.ask(text, on_status=lambda s: self.state("thinking", s))
        self.emit("message", role="alisai", text=answer)
        if source == "voce" or (self.voice and self.cfg.get_path("voce.leggi_risposte_scritte", False)):
            self.say(answer)
        return answer

    # ------------------------------------------------------------- comandi
    def command(self, text: str) -> str:
        cmd, _, arg = text[1:].partition(" ")
        arg = arg.strip()
        if cmd == "approva":
            return self.approve_skill(arg)
        if cmd == "rifiuta":
            p = PENDING / f"{arg}.py"
            if p.exists():
                p.unlink()
                self.emit("pending", pending=[q.stem for q in PENDING.glob("*.py")])
                return f"Skill «{arg}» eliminata."
            return "Skill non trovata."
        if cmd in ("skill", "abilita"):
            return REGISTRY.tools["elenca_abilita"].func()
        if cmd == "ricarica":
            self.skills = load_skills(SKILLS)
            return f"Skill ricaricate: {', '.join(self.skills) or 'nessuna'}. Strumenti totali: {len(REGISTRY.tools)}."
        if cmd == "stato":
            return f"Cervello: {self.brain.describe()}. Strumenti: {len(REGISTRY.tools)}."
        if cmd == "strumenti":
            return ", ".join(sorted(REGISTRY.tools))
        if cmd == "modalita" and arg in ("ibrido", "locale", "claude"):
            self.brain.mode = arg
            return f"Modalità impostata su {arg}."
        return ("Comandi: /approva <nome>, /rifiuta <nome>, /skill, /ricarica, /stato, /strumenti, "
                "/modalita ibrido|locale|claude")

    def approve_skill(self, name: str) -> str:
        src = PENDING / f"{name}.py"
        if not src.exists():
            return f"Nessuna skill in attesa chiamata «{name}»."
        shutil.move(str(src), SKILLS / src.name)
        before = set(REGISTRY.tools)
        self.skills = load_skills(SKILLS)
        new = sorted(set(REGISTRY.tools) - before)
        self.emit("pending", pending=[p.stem for p in PENDING.glob("*.py")])
        if name not in self.skills:
            return f"Skill «{name}» spostata ma non caricata: controlla dati/alisai.log."
        return f"Skill «{name}» attivata. Nuovi strumenti: {', '.join(new) or 'nessuno'}."

    def notify_pending_skill(self, name, description):
        self.emit("pending", pending=[p.stem for p in PENDING.glob("*.py")], new=name, description=description)

    # ------------------------------------------------------------- conferme
    def confirm(self, prompt: str) -> bool:
        if self.current_source == "voce" and self.voice:
            self.state("speaking", "")
            self.voice.say(prompt + " Confermi?")
            self.state("listening", "sì o no?")
            ans = self.voice.listen()
            self.emit("message", role="user", text=ans or "(nessuna risposta)")
            return bool(YES.search(ans or ""))
        if self.ui_confirm:
            while not self._confirm_q.empty():
                self._confirm_q.get_nowait()
            self.emit("confirm", prompt=prompt)
            try:
                return bool(self._confirm_q.get(timeout=60))
            except queue.Empty:
                self.emit("confirm_close")
                return False
        if self.console_confirm:
            try:
                return input(f"\n⚠  {prompt} [s/N] ").strip().lower().startswith("s")
            except EOFError:
                return False
        return False

    def answer_confirm(self, ok: bool):
        self._confirm_q.put(ok)

    # ------------------------------------------------------------- promemoria
    def _reminder_loop(self):
        while not self.stop.is_set():
            try:
                for r in self.memory.due_reminders():
                    self.memory.done_reminder(r["id"])
                    msg = f"Promemoria: {r['testo']}"
                    self.emit("message", role="alisai", text="⏰ " + msg)
                    self.emit("notify", text=msg)
                    if self.voice:
                        _chime(2)
                        self.say(f"{self.cfg.get('nome_utente', '')}, le ricordo: {r['testo']}")
                        self.state("idle", "in ascolto della parola di attivazione")
            except Exception:  # noqa: BLE001
                log.exception("errore promemoria")
            self.stop.wait(15)

    def shutdown(self):
        self.stop.set()
        if self.voice:
            self.voice.close()


def _chime(times=1):
    try:
        import sounddevice as sd
        sr = 24000
        t = np.linspace(0, 0.12, int(sr * 0.12), endpoint=False)
        tone = np.concatenate([np.sin(2 * np.pi * 880 * t), np.sin(2 * np.pi * 1320 * t)])
        tone *= np.hanning(len(tone)) * 0.55
        sd.play(np.tile(tone, times).astype(np.float32), sr)
        sd.wait()
    except Exception:  # noqa: BLE001
        pass
