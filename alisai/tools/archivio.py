"""Strumenti del Database memoria: cercare e leggere nei documenti di casa, memorizzare testi."""
from __future__ import annotations

import os
import time
from pathlib import Path

from alisai.tools import REGISTRY, tool


def _arch():
    a = REGISTRY.context.get("archivio")
    if a is None:
        raise RuntimeError("L'archivio dei documenti non è attivo su questo dispositivo.")
    return a


def _bello(percorso: str) -> str:
    if percorso.startswith("alisai:"):
        return f"[appunto di AlisAI] {percorso[7:]}"
    return percorso.replace("/archivio/", "")


@tool("Cerca nei documenti di casa (PDF, Word, testi, ebook, fogli: cartelle TOMMY e documenti di Giada sul "
      "server) e negli appunti memorizzati. Trova per SIGNIFICATO, non solo per parole: usalo per domande su "
      "contratti, bollette, fatture, garanzie, manuali, ricette, corsi, documenti personali, 'dove avevo scritto…'. "
      "Cita sempre il file da cui prendi le informazioni.",
      domanda="Cosa cercare, in linguaggio naturale", cartella="Filtra per parte del percorso, es. 'GIADA' (vuoto = tutto)")
def cerca_documenti(domanda: str, cartella: str = "") -> str:
    hits = _arch().cerca(domanda, k=6, filtro=cartella)
    if not hits:
        return "Nessun documento pertinente trovato."
    return "\n\n".join(f"### {_bello(h['file'])}" + (f" (pag. {h['pagina']})" if h["pagina"] else "")
                       + f" — {h['data']}\n{h['testo']}" for h in hits)


@tool("Legge il testo di un documento dell'archivio (per approfondire un risultato di cerca_documenti).",
      percorso="Percorso del file come restituito da cerca_documenti", pagina="Pagina da cui iniziare (PDF), 0 = inizio")
def leggi_documento(percorso: str, pagina: int = 0) -> str:
    from alisai.archivio import estrai
    a = _arch()
    p = Path(percorso if percorso.startswith("/") else f"/archivio/{percorso}")
    if not any(str(p).startswith(c) for c in a.cartelle) or ".." in p.parts:
        return "Posso leggere solo i documenti delle cartelle dell'archivio."
    pagine = [(pg, t) for pg, t in estrai(p) if pg >= pagina]
    testo = "\n".join((f"[pag. {pg}] " if pg else "") + t for pg, t in pagine)
    return testo[:10000] + ("\n[...continua: chiedi una pagina successiva]" if len(testo) > 10000 else "")


@tool("Memorizza in modo permanente un'informazione o un testo nel Database memoria, così potrai ritrovarlo "
      "con cerca_documenti (es. 'salva la ricetta della nonna', 'ricordati questi dati della caldaia').",
      titolo="Titolo breve", testo="Il contenuto completo da memorizzare")
def archivia_testo(titolo: str, testo: str) -> str:
    _arch().aggiungi_testo(titolo, testo)
    return f"Memorizzato nell'archivio come «{titolo}»."


def _nas():
    n = REGISTRY.context.get("nas")
    if n is None:
        raise RuntimeError("L'elenco dei file del NAS non è attivo su questo dispositivo.")
    return n


@tool("Cerca sul NAS di casa una FOTO, un DOCUMENTO o un VIDEO preciso per nome, cartella o anno (non guarda dentro le "
      "immagini: cerca nei nomi dei file e delle cartelle). Per 'trova la foto di…', 'il pdf della caldaia', 'i video "
      "delle vacanze 2022'. NON serve per foto di un soggetto ('un cane', 'il mare', 'un gatto'): quelle stanno su Immich, usa "
      "immich_cerca/immich_manda_ultime. Poi usa invia_file con il percorso scelto.",
      nome="Parole da cercare nel nome o nel percorso (es. 'passaporto', 'vacanze grecia')",
      tipo="foto, documento o video (vuoto = tutti)", anno="Anno, es. 2023 (0 = qualsiasi)",
      ultimi_giorni="Solo file degli ultimi N giorni (0 = qualsiasi)")
def cerca_file(nome: str, tipo: str = "", anno: int = 0, ultimi_giorni: int = 0) -> str:
    nas = _nas()
    hits = nas.cerca(nome, tipo=tipo.strip().lower(), anno=int(anno or 0), giorni=int(ultimi_giorni or 0), k=8)
    if not hits:
        return "Nessun file trovato" + ("" if nas.stato["file"] else " (l'elenco dei file del NAS si sta ancora preparando, riprova tra poco)") + "."
    return "\n".join(f"{i + 1}. [{h['tipo']}] {h['relativo']} — {h['data']}, {h['kb']} KB\n   percorso: {h['percorso']}" for i, h in enumerate(hits))


@tool("Manda su Telegram, a chi sta chiedendo, un file del NAS trovato con cerca_file (foto, documento, video fino a 50 MB). "
      "Usalo solo quando è chiaro quale file vuole; dopo l'invio conferma in modo breve.",
      percorso="Percorso esatto del file, come restituito da cerca_file",
      originale="true = come documento, senza compressione (foto in qualità piena)")
def invia_file(percorso: str, originale: bool = False) -> str:
    from alisai import telegram
    nas = _nas()
    p = nas.ammesso(percorso)
    if p is None:
        return "Quel file non c'è o non sta nelle cartelle del NAS che posso aprire."
    app = REGISTRY.context.get("app")
    c = getattr(getattr(app, "tl", None), "client", None)
    from alisai import privacy
    if (c is None or c.kind == "telegram") and privacy.file_riservato(nas.relativo(str(p))):   # paletto: Telegram passa da server esterni
        if not (app and app.confirm(f"«{p.name}» sembra un documento riservato. Telegram non è cifrato end-to-end: il file passerebbe dai suoi server. Lo mando lo stesso?")):
            return "L'utente ha scelto di non mandare il file su Telegram: non è stato mandato."
        privacy.registra("Telegram (file riservato)", p.name, {}, "mandato dopo conferma")
    if c is not None:   # il file arriva nella chat di chi lo chiede: nell'app come scheda scaricabile, su Telegram come file vero
        from alisai.nas import TIPI
        h = {"nome": p.name, "relativo": nas.relativo(str(p)), "tipo": next((t for t, es in TIPI.items() if p.suffix.lower() in es), "documento"),
             "kb": p.stat().st_size // 1024, "data": time.strftime("%d/%m/%Y", time.localtime(p.stat().st_mtime))}
        from alisai.filenas import _info
        c.send({"type": "message", "role": "alisai", "text": "", "final": False, "files": [_info(h)], "scelta": False})
        return f"File «{p.name}» consegnato nella chat."
    utente = REGISTRY.context["cfg"].get("nome_utente", "")
    dest = [int(cid) for cid, u in telegram.chats().items() if u == utente]
    if not dest:
        return "Non c'è una chat Telegram collegata per questa persona: collegala dalla finestra Account dell'app."
    return " ".join(telegram.invia_file(cid, p, originale=originale) for cid in dest)


@tool("Salva nel NAS i file che l'utente ti ha appena mandato (foto o documenti nella chat), nella cartella che indica. "
      "Non sovrascrive mai niente e non cancella. Usalo se l'utente dice dove metterli e il sistema non l'ha già fatto da solo.",
      cartella="Cartella di destinazione: un nome (es. 'Documenti Giada') o un percorso (es. 'TOMMY/Documenti/Lavoro')")
def salva_allegato(cartella: str) -> str:
    from alisai import filenas
    nas = _nas()
    app = REGISTRY.context.get("app")
    c = getattr(getattr(app, "tl", None), "client", None)
    utente = (c.user or c.id) if c else REGISTRY.context["cfg"].get("nome_utente", "")
    files = filenas.allegati_recenti(utente)
    if not files:
        return "Non ci sono file ricevuti di recente da salvare: l'utente deve prima mandarmeli."
    esito, cart = filenas.risolvi_cartella(nas, cartella)
    if esito == "scelta":
        return "Ci sono più cartelle possibili, chiedi quale:\n" + "\n".join(f"- {x['relativo']}" for x in cart)
    if esito == "manca":
        return "Non trovo quella cartella: chiedi all'utente il percorso esatto (se manca la creo)."
    salvati = [os.path.basename(filenas.scrivi_su_nas(nas, cart, n, Path(p).read_bytes())) for n, p in files]
    return f"Salvato in «{nas.relativo(cart)}»: " + ", ".join(salvati) + "."


@tool("Stato del Database memoria: quanti documenti conosce e se sta ancora leggendo.")
def archivio_stato() -> str:
    a = _arch()
    c, s = a.conta(), a.stato
    txt = f"Documenti letti: {c['con_testo']} (su {c['file']} file esaminati), {c['pezzi']} brani indicizzati."
    if s["fase"] == "indicizzazione":
        txt += f" Sto leggendo: {s['fatti']} di {s['da_fare']} file nuovi ({s['ultimo']})."
    return txt
