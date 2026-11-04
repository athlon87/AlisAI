"""Governor: decide quali schede possono lavorare adesso e con che priorità (QoS), e spiega perché le altre no.

Regole (config.yaml, sezione `governor`):
- una scheda di un PC lavora solo se il programma di quel PC è collegato (chiudendo l'app l'agente esce da solo:
  niente microfono, niente VRAM) e se non è occupata da altro (giochi, render), né troppo calda, né con la VRAM piena;
- priorità (QoS): conta la potenza vera delle schede (banda di memoria): le grandi prima, la più veloce in testa (quella di chi parla ha un piccolo vantaggio);
  le schede dei PC lavorano solo se libere (niente giochi, niente carico, niente caldo); le piccole fanno da riserva;
  a parità, la più fresca e meno carica;
- Ultra Istinto: tutte le schede idonee insieme, in parallelo; quelle che non partecipano vengono segnalate con il motivo.
"""
from __future__ import annotations

import time


class Governor:
    def __init__(self, cfg, core):
        g = cfg.get("governor", {}) or {}
        self.core = core
        self.temp_max = int(g.get("temp_max", 83))      # oltre: la scheda riposa
        self.temp_calda = int(g.get("temp_calda", 75))  # oltre: va in fondo alla coda
        self.vram_min = int(g.get("vram_min_mb", 2500))  # VRAM libera minima per un modello grande
        self.ultra_max = int(g.get("ultra_max_unita", 4))
        # "veloce" (predefinito): le richieste vanno subito alla scheda più potente libera; "risparmio": le semplici restano su 1050 Ti e Xeon
        self.veloce = str(g.get("priorita", "veloce")) == "veloce"
        self._note: dict[str, str] = {}
        self._detto: dict[str, str] = {}
        import threading
        threading.Thread(target=self._battito, daemon=True, name="governor-pc").start()

    def _sempre(self) -> bool:
        """Impostazioni → Cervello: la scheda video del PC lavora per AlisAI anche mentre giochi o condividi lo schermo."""
        return self.core.cfg.get_path("governor.scheda_pc_sempre", True) in (True, "true", "True", 1)

    def _battito(self):
        """Ogni minuto dice al programma sul PC «usa la scheda anche se sei occupato» (se l'utente lo ha scelto); se la scelta cambia o il server sparisce, torna alle regole normali."""
        import logging
        time.sleep(20)   # il Core finisce di costruirsi (clients, stop…) prima del primo battito
        while True:
            stop = getattr(self.core, "stop", None)
            if stop is not None and stop.is_set():
                break
            try:
                pc = self.core.pc_client()
                if pc is not None:
                    self.core.rpc(pc, "scheda_pc", {"attiva": self._sempre(), "ascolto_sempre": self.core.cfg.get_path("voce.ascolto_sempre", False) in (True, "true", "True", 1), "hey": self.core.hey_attivo()}, 10)
            except Exception as e:  # noqa: BLE001
                logging.getLogger("governor").debug("battito verso il PC: %s", e)
            time.sleep(60)

    # ------------------------------------------------------------ una scheda
    def valuta(self, b) -> tuple[bool, str]:
        """(idonea, motivo se no)."""
        if not b.available():
            nota = getattr(b, "nota", "") or "non pronta"
            return False, nota
        c = getattr(b, "client", None)
        if getattr(b, "cpu", False):
            # lo Xeon aiuta solo in Ultra Istinto, e solo se nessuno sta giocando; fuori da Ultra è una riserva in coda
            if self.core.brain.legion and any((x.ollama or {}).get("occupato") for x in self.core.clients.values()
                                              if x.kind in ("pc", "gpu")):
                return False, "qualcuno sta giocando"
            return True, ""
        if c is None:  # server (1050 Ti): sempre ammessa
            return True, ""
        if (c.user or "") in self.core.sonno:
            return False, "in sonno (tasto OFF)"
        o = c.ollama or {}
        # su Discord (voce) la scheda del PC resta ammessa anche in gioco, se l'utente lo ha scelto (caldo e VRAM restano controllati)
        discord = (getattr(self.core.memory.tl, "canale", "") == "discord" and self.core.cfg.get_path("discord.usa_scheda_pc", True)) or self._sempre()
        if o.get("occupato") and not discord:
            return False, "in gioco o carico alto (la lascio al PC)"
        t, tot, usata = o.get("temp"), o.get("vram_tot"), o.get("vram_usata")
        if t is not None and t >= self.temp_max:
            return False, f"troppo calda ({t}°C)"
        if tot and usata is not None and tot - usata < self.vram_min and not o.get("caricati"):
            return False, f"VRAM quasi piena ({round(usata / 1024, 1)} GB usati)"
        return True, ""

    def potenza(self, b) -> float:
        """Quanto è veloce una scheda (banda di memoria in GB/s: è ciò che decide i token al secondo). Dal nome della scheda, senza supposizioni su chi la possiede."""
        from alisai import modelli
        if getattr(b, "cpu", False):
            return float(self.core.cfg.get_path("modelli.banda_cpu", 40))
        c = getattr(b, "client", None)
        gpu = str(((c.ollama or {}).get("gpu") if c else "") or "")
        return modelli._banda(f"{gpu} {getattr(b, 'label', '')}")

    def punteggio(self, b, chi: str, semplice: bool = False) -> tuple:
        """Più basso = prima. Si guarda la POTENZA vera delle schede (non chi le possiede):
        - richiesta impegnativa (o priorità «veloce»): prima le schede grandi, la più potente in testa; quella di chi parla ha un piccolo vantaggio (+25%)
          ma non batte una scheda molto più veloce; le piccole (1050 Ti, Xeon) solo di riserva, perché darebbero risposte peggiori;
        - richiesta semplice con priorità «risparmio»: prima le piccole, per non disturbare le schede grandi.
        A parità: la più fresca, poi la meno carica."""
        c = getattr(b, "client", None)
        o = (c.ollama or {}) if c else {}
        t = o.get("temp") or 0
        grande = getattr(b, "tier", "grande") != "piccolo"
        p = self.potenza(b)
        mio = bool(chi and getattr(b, "owner", "") == chi)
        if semplice and not self.veloce:
            rango = (0 if not grande else 1, -p)
        else:
            rango = (0 if grande else 1, -p * (1.25 if mio else 1.0))
        return (*rango, t >= self.temp_calda, o.get("uso") or 0)

    # ------------------------------------------------------------ Ultra Istinto
    def assenti(self, usati: list[str]) -> list[tuple[str, str]]:
        """Schede che non partecipano: (nome, motivo). Comprende i PC spenti o con il programma chiuso."""
        out = []
        for b in self.core.brain.backends:
            if b.label in usati:
                continue
            ok, motivo = self.valuta(b)
            out.append((b.label, motivo or "occupata"))
        presenti = {b.label for b in self.core.brain.backends}
        for s in self.core.cfg.get_path("cervello.schede_note", []) or []:
            if s["nome"] not in presenti:
                out.append((s["nome"], "PC spento o programma chiuso"))
        return out

    def nota_vocale(self, usati: list[str]) -> str:
        """Frase da dire (una volta, e solo se cambia) su cosa non ha partecipato a Ultra Istinto."""
        ass = self.assenti(usati)
        chiave = "; ".join(f"{n}:{m}" for n, m in sorted(ass))
        if chiave == self._detto.get("ultra", ""):
            return ""
        self._detto["ultra"] = chiave
        if not ass:
            return ""
        elenco = ", ".join(f"{n.split('(')[-1].rstrip(')') if '(' in n else n} ({m})" for n, m in ass)
        return f"Nota: non hanno partecipato {elenco}."

    def nota_nodo(self, nome: str) -> str:
        return self._note.get(nome, "")

    def aggiorna_note(self):
        self._note = {b.label: self.valuta(b)[1] for b in self.core.brain.backends}
