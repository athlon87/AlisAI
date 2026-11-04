"""Strumenti del second brain (la wiki di file di testo di Alisa): annotare, cercare, leggere, ordinare, controllare, archiviare. Vedi alisai/wiki.py."""
from __future__ import annotations

from alisai import wiki
from alisai.tools import REGISTRY, tool


@tool("Salva un appunto, un'idea o un testo nel second brain (la wiki di Alisa). Verrà ordinato in articoli alla prossima elaborazione (stanotte, o subito con wiki_elabora). "
      "Usalo per «annota…», «prendi nota che…», «metti nella wiki…», «salva questo appunto».",
      testo="Il testo da salvare, così com'è", titolo="Titolo breve (facoltativo)")
def wiki_cattura(testo: str, titolo: str = "") -> str:
    try:
        nome = wiki.cattura(testo, titolo)
    except ValueError:
        return "Non c'è niente da salvare."
    return f"Appunto salvato nel second brain ({nome}). Lo ordino nella wiki alla prossima elaborazione."


@tool("Cerca nel second brain (la wiki di Alisa, articoli già ordinati per argomento): parte dagli indici e dice quali articoli c'entrano, con un estratto. "
      "Rispondi citando gli articoli come [[nome-articolo]]. Usalo per «cosa ho scritto su…», «cerca nei miei appunti…», «cosa c'è nella wiki su…».",
      domanda="Cosa cercare, a parole")
def wiki_cerca(domanda: str) -> str:
    ris = wiki.consulta(domanda)
    if not ris:
        return ("Nella wiki non c'è niente su questo. Per colmare il vuoto l'utente può aggiungere un appunto (wiki_cattura) o un documento; "
                "potrebbe anche essere già in un documento: prova cerca_documenti.")
    return "\n".join(f"• [[{r['stem']}]] {r['titolo']} (pagina {r['rel']}): {r['estratto']}" for r in ris) + "\nPer leggere un articolo intero usa wiki_leggi con la sua pagina. Cita gli articoli usati."


@tool("Legge un articolo intero del second brain, dato il suo percorso (es. «casa/impianto-luci.md»).", pagina="Percorso dell'articolo dentro la wiki")
def wiki_leggi(pagina: str) -> str:
    try:
        return wiki.leggi(pagina)[:6000]
    except (ValueError, FileNotFoundError):
        return "Non trovo questa pagina: usa wiki_cerca per vedere i percorsi."


@tool("Ordina adesso gli appunti in attesa nel second brain (compila la wiki: articoli con punti chiave, collegamenti, indici e registro). Può durare un minuto.")
def wiki_elabora() -> str:
    e = wiki.compila(REGISTRY.context.get("app"))
    if not e["elaborati"] and not e["saltati"]:
        return "Non c'è niente in attesa: la wiki è già in ordine."
    return f"Ordinati {e['elaborati']} appunti" + (f" ({', '.join(e['pagine'][:4])})" if e["pagine"] else "") + (f"; {e['saltati']} saltati perché contengono dati riservati" if e["saltati"] else "") + "."


@tool("Controlla la coerenza del second brain: doppioni, collegamenti rotti, articoli orfani, argomenti isolati, lacune, indici disallineati, appunti dimenticati. "
      "Propone le correzioni ma non cambia niente senza il sì dell'utente; scrive un rapporto in output.")
def wiki_controlla() -> str:
    c = wiki.controlla(REGISTRY.context.get("app"))
    if not c["problemi"]:
        return f"Controllo fatto su {c['pagine']} articoli: tutto in ordine."
    return (f"Controllo fatto su {c['pagine']} articoli: {len(c['problemi'])} segnalazioni (" + ", ".join(f"{n} {k.lower()}" for k, n in c["categorie"].items()) + "). Per esempio: "
            + "; ".join(c["problemi"][:3]) + ". Non ho cambiato niente: dimmi cosa vuoi che sistemi.")


@tool("Salva un'analisi, una sintesi o un confronto: in output (risultato puntuale, cancellabile) oppure come futuro articolo della wiki (se vale nel tempo). "
      "Proponilo all'utente quando una risposta ha prodotto qualcosa di originale; salva solo se è d'accordo.",
      titolo="Titolo", testo="Il contenuto da salvare", dove="«output» (di base) oppure «wiki» per farlo diventare un articolo")
def wiki_archivia(titolo: str, testo: str, dove: str = "output") -> str:
    try:
        return "Salvato in " + wiki.archivia(titolo, testo, "wiki" if str(dove).lower().startswith("wiki") else "output")
    except ValueError as e:
        return f"Non l'ho salvato: {e}."
