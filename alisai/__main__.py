"""Avvio sul PC: python -m alisai [--testo] [--senza-voce] [--autonomo]

Di default il PC si collega al server di casa (config server.url). Se il server non è
raggiungibile, AlisAI parte in modalità autonoma, tutto sul PC.
Sul server si usa invece: python -m alisai.server
"""
import argparse
import logging

from alisai.config import load_config


def main():
    p = argparse.ArgumentParser(description="AlisAI - assistente personale")
    p.add_argument("--testo", action="store_true", help="modalità console, senza finestra")
    p.add_argument("--senza-voce", action="store_true", help="disattiva microfono e sintesi vocale")
    p.add_argument("--autonomo", action="store_true", help="non usare il server: tutto sul PC")
    p.add_argument("--sfondo", action="store_true",
                   help="senza finestre: presta la GPU al server e ascolta «Hey AlisAI»")
    p.add_argument("--legato", metavar="UTENTE",
                   help="con --sfondo: si chiude da solo quando si chiude la finestra di AlisAI di UTENTE")
    a = p.parse_args()
    cfg = load_config()

    if a.sfondo:
        return sfondo(cfg, use_voice=not a.senza_voce, legato=a.legato)

    from alisai.client import ClientApp, server_reachable
    if not a.autonomo and cfg.get_path("server.attivo", True) and server_reachable(cfg):
        app_class = ClientApp
    else:
        if not a.autonomo:
            logging.getLogger("main").warning("Server non raggiungibile: avvio in modalità autonoma")
        from alisai.app import AlisAIApp
        app_class = AlisAIApp

    use_voice = not a.senza_voce
    if a.testo or not cfg.get_path("interfaccia.finestra", True):
        from alisai.ui import run_console
        run_console(cfg, use_voice, app_class)
    else:
        from alisai.ui import run_window
        run_window(cfg, use_voice, app_class)


def sfondo(cfg, use_voice=True, legato=None):
    """Client del PC senza interfaccia: resta collegato al server (si ricollega da solo) e gli presta la 4070 Ti,
    i comandi del PC e la voce. Le risposte si vedono nell'app; le conferme si danno a voce o dall'app."""
    import socket
    import time
    guard = socket.socket()
    try:
        guard.bind(("127.0.0.1", 48765))  # una sola copia per volta
    except OSError:
        return
    from alisai.client import ClientApp
    app = ClientApp(cfg, use_voice=use_voice, emit=lambda evt: None)
    if legato:  # chiudendo la finestra dell'app (lo sa il server) si chiude anche questo, e la 4070 Ti torna libera
        import threading
        app.esci_senza_app = True

        def nessuna_finestra():  # se la finestra non si collega entro 2 minuti, non resta acceso per niente
            time.sleep(120)
            if not app.vista_app:
                app.chiudi_tutto()
        threading.Thread(target=nessuna_finestra, daemon=True).start()
    app.start()
    icona_vassoio(cfg, app, legato)
    while True:
        time.sleep(3600)


def icona_vassoio(cfg, app, utente):
    """Icona vicino all'orologio di Windows: Apri AlisAI, «Hey Alisa» sì/no, Esci (chiude tutto: niente resta in ascolto)."""
    import os
    if os.name != "nt":
        return
    try:
        from urllib.parse import quote, urlparse

        from alisai import browser_locale
        from alisai.client import server_url
        from alisai.vassoio import Vassoio

        def apri():
            u = urlparse(server_url(cfg))
            base = f"{'https' if u.scheme == 'wss' else 'http'}://{u.netloc}/app"
            tok = os.environ.get("ALISAI_TOKEN", "")
            browser_locale.apri(f"{base}#utente={quote(utente or 'Tommaso')}" + (f"&token={quote(tok)}" if tok else ""), "predefinito", True)

        def hey():
            app._send({"type": "hey", "on": not getattr(app, "_hey", True)})
            app._hey = not getattr(app, "_hey", True)

        v = Vassoio(0, None, None, None)
        v.voci = lambda: [("Apri AlisAI", False, apri), None,
                          ("Risponde a «Hey Alisa»", bool(getattr(app, "_hey", True)), hey), None,
                          ("Esci (chiude tutto)", False, app.chiudi_tutto)]
        v.click = apri
        v.tip = "AlisAI: clic = apri, tasto destro = opzioni"
        v.avvia()
    except Exception:  # noqa: BLE001
        logging.getLogger("main").warning("icona vicino all'orologio non avviata", exc_info=True)


if __name__ == "__main__":
    main()
