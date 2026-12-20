"""Lascia dormire i dischi del server: quando rifare gli elenchi dei file (indice del NAS e documenti).

Rileggere le cartelle sveglia tutti i dischi. Perciò un elenco si rifà solo quando è scaduto E i dischi dati sono già svegli per conto
loro (qualcuno sta usando i file); se dormono si aspetta, al massimo fino a MASSIMO_ORE. Un riavvio di AlisAI non fa ripartire il conto:
l'ora dell'ultimo giro completo è la data di un piccolo file accanto all'indice.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from alisai import nas_stato
from alisai.tools.unraid import _ini, host

log = logging.getLogger("nas")
MASSIMO_ORE = 24
GUARDA_S = 600   # ogni quanto si guarda se i dischi si sono svegliati (legge un file in memoria: non li sveglia)


def svegli() -> bool:
    """Vero se nessun disco dati dorme. Fuori da Unraid, o se non si riesce a saperlo, vero: si fa come se non ci fosse questa regola."""
    if not nas_stato.disponibile():
        return True
    try:
        dati = [d for d in _ini(host("cat /var/local/emhttp/disks.ini 2>/dev/null; true", timeout=15)).values()
                if d.get("type") == "Data" and d.get("device") and d.get("rotational") != "0"]
    except Exception:  # noqa: BLE001
        return True
    return not any(d.get("spundown") == "1" for d in dati)


def manca(segno: Path, ore: float, adesso: float | None = None) -> float:
    """Secondi da aspettare prima di riguardare; 0 = tocca adesso."""
    try:
        eta = (adesso or time.time()) - segno.stat().st_mtime
    except OSError:
        return 0   # mai fatto
    if eta < 0:   # orologio cambiato: il segno non vale
        return 0
    if eta < ore * 3600:
        return ore * 3600 - eta
    if eta >= max(ore, MASSIMO_ORE) * 3600 or svegli():
        return 0
    return GUARDA_S


def ciclo(fai, stop: threading.Event, segno: Path, ore, nome: str, partenza: float):
    """Ripete «fai(stop)» quando tocca, finché stop non è acceso. «ore» è un numero o una funzione (impostazione cambiata al volo)."""
    if stop.wait(partenza):
        return
    while not stop.is_set():
        resta = manca(segno, float(ore() if callable(ore) else ore))
        if resta:
            stop.wait(min(resta, GUARDA_S))
            continue
        try:
            fai(stop)
        except Exception:  # noqa: BLE001
            log.exception("%s: riprovo tra un'ora", nome)
            stop.wait(3600)
            continue
        if not stop.is_set():   # un giro interrotto a metà non conta
            try:
                segno.touch()
            except OSError:
                log.warning("%s: non riesco a segnare l'ora del giro", nome)
                stop.wait(3600)
