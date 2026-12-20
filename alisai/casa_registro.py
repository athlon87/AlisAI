"""Il registro di Home Assistant: per ogni entità dice di quale apparecchio è, quale integrazione l'ha creata, se è un'impostazione
interna e se è stata nascosta. Sola lettura.

Serve a non indovinare dai nomi: un flusso video rinominato o una seconda copia della stessa telecamera cambiano nome, ma non apparecchio.
"""
from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger("alisai.casa")
RINNOVA = 300      # ogni quanti secondi si rilegge
RIPROVA = 60       # dopo un errore, o quando compare un'entità mai vista
_dati: dict = {}
_t_buono = 0.0
_t_prova = 0.0
_sconosciute: set = set()   # entità che il registro non conosce (create da file YAML): non fanno rileggere ogni volta
_lucchetto = threading.Lock()


def componi(entita: list, apparecchi: list) -> dict:
    """{entity_id: {...}} dalle due liste del registro. Ogni voce: apparecchio, nome_app, modello, marca, integrazione, categoria,
    nascosta, servizio (voce che non è un oggetto di casa), originale (nome dato dall'integrazione)."""
    app = {d["id"]: d for d in apparecchi or []}
    out = {}
    for e in entita or []:
        d = app.get(e.get("device_id")) or {}
        out[e["entity_id"]] = {
            "apparecchio": e.get("device_id") or "", "nome_app": str(d.get("name_by_user") or d.get("name") or ""),
            "modello": str(d.get("model") or ""), "marca": str(d.get("manufacturer") or ""), "integrazione": str(e.get("platform") or ""),
            "categoria": str(e.get("entity_category") or ""), "nascosta": bool(e.get("hidden_by") or e.get("disabled_by")),
            "servizio": d.get("entry_type") == "service", "originale": str(e.get("name") or e.get("original_name") or "")}
    return out


def _aggiorna():
    global _dati, _t_buono, _sconosciute
    if not _lucchetto.acquire(blocking=False):
        return
    try:
        from alisai.tools.casa import ha_ws
        ent, app = ha_ws({"type": "config/entity_registry/list"}, {"type": "config/device_registry/list"})
        nuovi = componi(ent, app)
        if nuovi:
            _dati, _t_buono, _sconosciute = nuovi, time.time(), set()
    except Exception as e:  # noqa: BLE001
        log.warning("registro di Home Assistant non letto (%s): %s", type(e).__name__, "uso l'ultimo buono" if _dati else "scelgo dai nomi")
    finally:
        _lucchetto.release()


def leggi(stati: list | None = None) -> dict:
    """Il registro; la prima volta aspetta la lettura, poi si rinnova in un filo a parte. Se compare un'entità mai vista si rilegge subito."""
    global _t_prova
    adesso = time.time()
    if not _dati:
        if adesso - _t_prova > RIPROVA:
            _t_prova = adesso
            _aggiorna()
    else:
        nuove = {s["entity_id"] for s in stati or [] if s["entity_id"] not in _dati} - _sconosciute
        if (nuove or adesso - _t_buono > RINNOVA) and adesso - _t_prova > RIPROVA:
            _t_prova = adesso
            if nuove:            # prima di mostrare una novità si guarda che cos'è
                _aggiorna()
                _sconosciute.update(nuove - set(_dati))
            else:
                threading.Thread(target=_aggiorna, daemon=True, name="casa-registro").start()
    return _dati
