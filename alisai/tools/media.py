"""Strumenti di Alisa per il player dell'interfaccia: radio online, musica/video del NAS (e di Jellyfin), pausa, volume.

Il suono parte nell'interfaccia di chi ha chiesto (browser/app), non sul server: il comando viaggia sulla connessione web.
Radio: solo ricerca su Radio Browser (confermata dall'utente). Il NAS e' in sola lettura. Nessuna azione sui servizi esterni oltre la riproduzione.
"""
from __future__ import annotations

import logging

from alisai.tools import REGISTRY, tool

log = logging.getLogger("tools.media")

# Il cervello offre gli strumenti per gruppo (nome del modulo): senza una voce qui «metti una radio» non li vedrebbe.
try:
    from alisai import brain as _brain
    _brain.TOOL_GROUPS.setdefault(
        "media", r"\bradio\b|music\w*|canzon\w*|brano|brani|\balbum\b|playlist|riproduc\w*|ascolt\w*|\bmetti\b|\bvolume\b|\bpausa\b|\bstop\b|prossim\w*|"
                 r"precedent\w*|\bplayer\b|\bfilm\b|\bvideo\b|\bcanta\b|\bsuona\b")
except Exception:  # noqa: BLE001
    log.debug("gruppo media non registrato", exc_info=True)


def _invia(evt: dict) -> int:
    """Manda il comando alle interfacce web di chi ha chiesto. Ritorna quante lo hanno ricevuto."""
    core = REGISTRY.context.get("app")
    c = getattr(getattr(core, "tl", None), "client", None)
    n = 0
    if c is not None and getattr(c, "kind", "") == "web":
        c.send(evt)
        return 1
    for o in list(getattr(core, "clients", {}).values()):
        if getattr(o, "kind", "") == "web" and (c is None or core._same_user(c, o)):
            try:
                o.send(evt)
                n += 1
            except Exception:  # noqa: BLE001
                pass
    return n


_NESSUNA = "Non c'e' nessuna interfaccia di Alisa aperta dove far partire l'audio: aprila (anche ridotta) e riprova."


@tool("Mette una radio online nel player dell'interfaccia (cerca per nome o genere su Radio Browser, prima tra le preferite). "
      "Usalo per «metti Radio X», «fammi sentire una radio jazz».", nome="Nome della radio o genere (es. 'Radio Capital', 'jazz')")
def metti_radio(nome: str) -> str:
    from alisai import media
    try:
        st = media.trova_radio(nome)
    except Exception as e:  # noqa: BLE001
        return f"Non riesco a cercare radio adesso: {e}"
    if not st:
        return f"Non trovo una radio «{nome}» con un flusso diretto (le radio solo HLS non si sentono nel player)."
    n = _invia({"type": "player", "azione": "radio", "stazione": st})
    return f"Metto «{st['nome']}»." if n else _NESSUNA


@tool("Mette nel player un brano o un video: cerca per nome nella musica/video del NAS (e in Jellyfin se collegato). "
      "Per «metti la canzone X», «fammi sentire l'album Y», «metti il video Z».",
      cerca="Parole del titolo, artista o cartella", tipo="audio (predefinito) o video")
def metti_musica(cerca: str, tipo: str = "audio") -> str:
    from alisai import filenas, media
    tipo = "video" if str(tipo).lower().startswith("vid") else "audio"
    trovati = []
    nas = REGISTRY.context.get("nas")
    if nas is not None:
        try:
            trovati = filenas.distinti(filenas.cerca_flessibile(nas, cerca, tipo, 20))
        except Exception:  # noqa: BLE001
            log.debug("ricerca NAS fallita", exc_info=True)
    if trovati:
        h = trovati[0]
        coda = [{"s": "nas", "id": x["relativo"], "nome": x["nome"].rsplit(".", 1)[0], "tipo": tipo} for x in trovati[:15]]
        n = _invia({"type": "player", "azione": "coda", "coda": coda, "indice": 0})
        altri = f" (ne ho trovati altri {len(trovati) - 1}: li metto in coda)" if len(trovati) > 1 else ""
        return (f"Metto «{h['nome']}» dal NAS{altri}." if n else _NESSUNA)
    if media.configurato("jellyfin"):
        try:
            voci = [v for v in media.ls_jellyfin("", cerca)["voci"] if v["tipo"] == tipo]
        except Exception as e:  # noqa: BLE001
            return f"Non trovo «{cerca}» nel NAS e Jellyfin non risponde: {getattr(e, 'detail', e)}"
        if voci:
            coda = [{"s": "jellyfin", "id": v["id"], "nome": v["nome"], "tipo": tipo, "sub": v.get("extra", "")} for v in voci[:15]]
            n = _invia({"type": "player", "azione": "coda", "coda": coda, "indice": 0})
            return f"Metto «{voci[0]['nome']}» da Jellyfin." if n else _NESSUNA
    return f"Non trovo «{cerca}» nella musica del NAS" + (" né in Jellyfin" if media.configurato("jellyfin") else "") + "."


@tool("Controlla il player dell'interfaccia: pausa, riprendi, stop, successivo, precedente, volume (0-100). Per «pausa», «ferma la musica», «alza il volume».",
      azione="pausa | riprendi | stop | successivo | precedente | volume", volume="Solo per azione=volume: da 0 a 100")
def controllo_player(azione: str, volume: int = -1) -> str:
    a = str(azione).lower().strip()
    ok = {"pausa", "riprendi", "stop", "successivo", "precedente", "volume"}
    if a not in ok:
        return "Azione non valida: " + ", ".join(sorted(ok)) + "."
    if a == "volume" and not 0 <= int(volume) <= 100:
        return "Il volume va da 0 a 100."
    n = _invia({"type": "player", "azione": a, "volume": int(volume)})
    return "Fatto." if n else _NESSUNA
