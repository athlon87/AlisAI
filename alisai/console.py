"""La finestra nera di AlisAI: righe leggibili, una chiave di lettura minima e un riepilogo di cosa sta usando.

Il file completo (dati\\alisai.log) resta nel formato tecnico di sempre; qui si mostra la versione leggibile.
"""
from __future__ import annotations

import logging
import os
import re
import sys
import time

AREE = {
    "server": "SERVER", "core": "NUCLEO", "brain": "CERVELLO", "voice": "VOCE", "memory": "MEMORIA", "mente": "MEMORIA",
    "rebrain": "AUTO-MIGLIORAMENTO", "sentinelle": "SENTINELLE", "telegram": "TELEGRAM", "discordbot": "DISCORD", "discord_admin": "DISCORD",
    "diario": "DIARIO", "salute": "CONTROLLO", "modelli": "MODELLI", "ollama_locale": "OLLAMA", "componenti": "COMPONENTI",
    "segnala": "SEGNALAZIONI", "casa": "CASA", "web": "WEB", "n8n": "N8N", "privacy": "PRIVACY", "archivio": "DOCUMENTI",
    "tecnico": "RETE", "governor": "RISORSE", "teardown": "CHIUSURA", "avvia": "AVVIO",
}

# (modello del messaggio, spiegazione per chi non è del mestiere)
SPIEGAZIONI = [
    (r"No module named '([\w\.]+)'", "Manca un componente facoltativo ({0}). AlisAI funziona lo stesso, senza quella funzione."),
    (r"Kokoro non disponibile", "La voce Kokoro non è installata: uso una voce di riserva."),
    (r"Piper non disponibile", "La voce Piper non è installata: uso la voce di Windows."),
    (r"Edge TTS non disponibile", "Le voci Edge non partono (servono internet): uso un'altra voce."),
    (r"chiave API mancante", "Claude (servizio esterno) non è configurato: è facoltativo."),
    (r"Home Assistant non risponde|home assistant.*(?:refused|timed out)", "Home Assistant non è raggiungibile: se non lo usi, ignora."),
    (r"(?:refused|timed out|Max retries|Connection)", "Un servizio non risponde (spento, lento o senza internet)."),
    (r"non risponde", "Un servizio non risponde: di solito basta riavviare AlisAI."),
    (r"Whisper", None),
]

_VERDE, _GIALLO, _ROSSO, _GRIGIO, _FINE = "\x1b[32m", "\x1b[33m", "\x1b[31m", "\x1b[90m", "\x1b[0m"


def colori_attivi() -> bool:
    if os.environ.get("NO_COLOR") or not getattr(sys.stderr, "isatty", lambda: False)():
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-12)   # stderr
            m = ctypes.c_uint32()
            if not k.GetConsoleMode(h, ctypes.byref(m)) or not k.SetConsoleMode(h, m.value | 0x0004):
                return False
        except Exception:  # noqa: BLE001
            return False
    return True


def spiega(msg: str) -> str:
    for modello, testo in SPIEGAZIONI:
        m = re.search(modello, msg, re.I)
        if m and testo:
            return testo.format(*m.groups())
    return ""


class Leggibile(logging.Formatter):
    """«12:34:56 ✓ VOCE  testo» (verde = tutto bene, giallo = da sapere, rosso = problema)."""

    def __init__(self, colori: bool):
        super().__init__()
        self.colori = colori

    def format(self, r: logging.LogRecord) -> str:
        msg = r.getMessage().replace("\n", " ").strip()
        if r.levelno >= logging.ERROR:
            segno, col = "✗", _ROSSO
        elif r.levelno >= logging.WARNING:
            segno, col = "!", _GIALLO
        else:
            segno, col = "✓", _VERDE
        area = AREE.get(r.name.split(".")[-1], r.name.split(".")[-1].upper())
        ora = time.strftime("%H:%M:%S", time.localtime(r.created))
        riga = f"{ora} {segno} {area:<14} {msg}"
        extra = spiega(msg) if r.levelno >= logging.WARNING else ""
        if r.exc_info and r.exc_info[1]:
            riga += f"  [{type(r.exc_info[1]).__name__}: {str(r.exc_info[1])[:120]}]"
            extra = extra or "Dettagli tecnici completi in dati\\alisai.log"
        if self.colori:
            riga = f"{_GRIGIO}{ora}{_FINE} {col}{segno}{_FINE} {area:<14} {msg}" + (f"  {_GRIGIO}[{type(r.exc_info[1]).__name__}: {str(r.exc_info[1])[:120]}]{_FINE}" if r.exc_info and r.exc_info[1] else "")
            if extra:
                riga += f"\n{' ' * 9}{_GRIGIO}↳ {extra}{_FINE}"
        elif extra:
            riga += f"\n{' ' * 9}-> {extra}"
        return riga


def formattatore() -> logging.Formatter:
    return Leggibile(colori_attivi())


def _versione() -> str:
    """«2.0.1b» dal file VERSIONE.txt della versione per un solo PC (altrimenti «server»)."""
    try:
        from pathlib import Path
        m = re.search(r"(\d+(?:\.\d+)*\s*(?:beta|b)?)", (Path(__file__).resolve().parent.parent / "VERSIONE.txt").read_text(encoding="utf-8-sig"), re.I)
        return m.group(1).replace(" ", "") if m else "server"
    except OSError:
        return "server"


def intestazione() -> str:
    return (
        "\n  ═══════════════════════════════════════════════════════════════\n"
        f"   AlisAI {_versione()} · assistente personale con intelligenza artificiale\n"
        "   Questa finestra è il suo cuore.\n"
        "   Sviluppata da DannyDanno · © 2026\n"
        "   Se la chiudi, AlisAI si spegne. Puoi ridurla a icona.\n"
        "  ───────────────────────────────────────────────────────────────\n"
        "   Come leggerla (ogni riga: ora · segno · area · cosa succede)\n"
        "     ✓  tutto bene\n"
        "     !  da sapere: una cosa facoltativa non c'è, AlisAI funziona lo stesso\n"
        "     ✗  un problema da sistemare (di solito la riga sotto spiega cosa fare)\n"
        "   Il resoconto tecnico completo, da mandare a chi ti aiuta, è in dati\\alisai.log\n"
        "  ═══════════════════════════════════════════════════════════════\n"
    )


def riepilogo(core) -> str:
    """Cosa sta usando AlisAI adesso e cosa no (letto dalla configurazione e dai componenti installati)."""
    from alisai import componenti
    from alisai import ollama_locale as ol
    cfg = core.cfg
    righe = []

    def r(ok, area, testo):
        righe.append(f"   {'✓' if ok else '–'} {area:<26} {testo}")
    modello = cfg.get_path("cervello.ollama_server_modello", "?")
    r(ol.raggiungibile(), "Cervello", f"{modello} (su Ollama, in locale)" if ol.raggiungibile() else f"{modello}: Ollama non risponde")
    tts = cfg.get_path("voce.tts", "")
    motore = {"kokoro": "Kokoro", "piper": "Piper", "edge": "Edge (internet)", "sapi": "voce di Windows", "clone": "voce clonata"}.get(tts, tts)
    ko = next((c for c in componenti.CATALOGO if c["id"] == "voce_kokoro"), None)
    if tts == "kokoro" and ko and not componenti.installato(ko):
        motore = "Kokoro non installato → riserva: voce di Windows"
    r(True, "Voce", motore)
    r(True, "Ascolto (Whisper)", f"{cfg.get_path('voce.whisper_modello', 'small')} su {cfg.get_path('voce.whisper_device', 'cpu')}")
    uso = cfg.get_path("cervello.claude_uso", "off")
    r(uso != "off", "IA esterna", "attiva con la tua chiave" if uso != "off" else "spenta (tutto resta sul tuo PC)")
    r(bool(cfg.get_path("home_assistant.url", "")), "Casa (Home Assistant)", "collegata" if cfg.get_path("home_assistant.url", "") else "non collegata")
    righe.append("   ─ componenti facoltativi")
    for nome, stato, spiega_ in componenti.riepilogo():
        r(stato == "si", nome, "installato" if stato == "si" else "non installato · " + spiega_.split(".")[0])
    return "\n  ── Cosa sta usando AlisAI ───────────────────────────────────────\n" + "\n".join(righe) + "\n  ─────────────────────────────────────────────────────────────────\n"
