"""Prova senza connessione reale del canale Discord: python tests/prova_discordbot.py (dalla cartella del progetto)."""
import asyncio
import os
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DISCORD_BOT_TOKEN"] = "token-finto"

from alisai import discordbot  # noqa: E402


class Cfg(dict):
    def get(self, k, d=None):
        return super().get(k, d)


class CoreFinto:
    def __init__(self, cfg):
        self.cfg, self.clients, self.stop = cfg, {}, threading.Event()
        self.inviati = []

    def submit(self, testo, c):
        self.inviati.append(testo)
        c.send({"type": "message", "role": "alisai", "final": True, "text": "Il mio IBAN IT60X0542811101000000123456 ok"})

    def on_message(self, c, msg):
        self.inviati.append(msg)


def msg(autore, canale, privato, testo, bot=False):
    ch = NS(id=canale)
    return NS(author=NS(id=autore, bot=bot), channel=ch, guild=None if privato else NS(), content=testo, attachments=[])


def main():
    cfg = {"discord": {"attivo": True, "utente_id": "111", "canale_id": "900"}, "nome_utente": "Tommaso"}
    core = CoreFinto(cfg)
    assert discordbot.pronto(core)
    cfg["discord"]["attivo"] = False
    assert not discordbot.pronto(core), "spento = non si connette"
    cfg["discord"]["attivo"] = True
    cfg["discord"]["utente_id"] = ""
    assert not discordbot.pronto(core), "ID vuoto = bot spento"
    cfg["discord"]["utente_id"] = "111"

    assert discordbot.permesso(core, 111, 5, True)           # privato, utente giusto
    assert discordbot.permesso(core, 111, 900, False)        # canale scelto
    assert not discordbot.permesso(core, 111, 901, False)    # altro canale
    assert not discordbot.permesso(core, 222, 5, True)       # altro utente in privato
    assert not discordbot.permesso(core, 222, 900, False)    # altro utente nel canale

    bot = discordbot.DiscordBot(core)
    uscite = []
    bot._loop = object()
    bot._post = lambda dest, testo="", percorso=None: uscite.append(testo)

    async def giro():
        await bot.gestisci(msg(222, 5, True, "ciao"))                  # estraneo: ignorato
        await bot.gestisci(msg(222, 900, False, "ciao"))
        await bot.gestisci(msg(111, 901, False, "ciao"))               # canale non scelto
        await bot.gestisci(msg(111, 5, True, "ciao", bot=True))        # un altro bot
        assert core.inviati == [] and uscite == [], (core.inviati, uscite)
        await bot.gestisci(msg(111, 5, True, "ciao Alisa"))            # Tommaso in privato
    asyncio.run(giro())
    assert core.inviati == ["ciao Alisa"], core.inviati
    c = next(iter(core.clients.values()))
    assert c.kind == "discord" and c.user == "Tommaso"
    out = "\n".join(uscite)
    assert "IT60X0542811101000000123456" not in out and "nascosto" in out, out   # scudo privacy
    assert all(len(p) <= discordbot.LIMITE for p in discordbot.spezza("parola " * 2000))
    # ospite blindato: una richiesta di casa/dati riceve una frase fissa e non tocca MAI core.submit / strumenti / modello
    prima = list(core.inviati)
    dette = []
    bot._parla_async = lambda t: dette.append(t)
    for frase in ("Alisa accendi la luce del salotto", "Alisa dimmi il telefono di Tommaso", "Alisa manda il file del contratto"):
        bot._ult_ospite.clear()
        bot._ult_rifiuto.clear()
        bot._ospite("Marco", frase)
    assert len(dette) == 3 and all("non posso" in d for d in dette), dette
    bot._ult_ospite.clear()
    bot._ospite("Marco", "Alisa spegni la tv")   # il rifiuto a voce una volta ogni 15 minuti, poi silenzio
    assert len(dette) == 3, "il rifiuto non deve ripetersi a ogni frase"
    assert discordbot.chiamata_ospite("Alisa che ore sono") and not discordbot.chiamata_ospite("Lisa vieni a casa")
    assert not discordbot.chiamata_ospite("secondo me forse Alisa sbaglia")
    assert core.inviati == prima, "l'ospite non deve mai arrivare a core.submit"
    # conversazione libera: il giudice, il freno agli interventi
    bot._modello = lambda ruolo="pc": object()
    bot._chat = lambda b, m, n=4096, t=0.4, extra=None, **_k: "INTERVENTO perché è una domanda"
    assert bot._decidi("Marco", "chi ha vinto i mondiali del duemilasei") == "INTERVENTO"
    assert bot._decidi("Marco", "ok") == "SILENZIO"                       # troppo corta
    assert bot._decidi("Marco", "Alisa che ore sono adesso") == "DIRETTA"  # il nome vale sempre
    bot._ult_gate = 0.0
    bot._chat = lambda b, m, n=4096, t=0.4, extra=None, **_k: "boh"
    assert bot._decidi("Marco", "stasera andiamo a mangiare la pizza") == "SILENZIO"
    bot._muto, bot._parla_fino = False, 0.0
    # livelli di /umana: 0 spenta, 1 ascolta, 2 reagisce, 3 risponde; compatibile col vecchio booleano; la sessione /ascolta lo limita a 1
    for v, atteso in ((None, 0), (False, 0), (True, 3), ("true", 3), ("0", 0), ("1", 1), ("2", 2), ("3", 3), (7, 3)):
        cfg["discord"]["umana"] = v
        assert bot._livello() == atteso, (v, bot._livello())
    cfg["discord"]["umana"] = "1"
    assert not bot._umana() and not bot._puo_intervenire(), "livello 1: ascolta e basta"
    cfg["discord"]["umana"] = "2"
    assert bot._umana() and bot._puo_intervenire()
    cfg["discord"]["umana"] = "3"
    bot._sessione = {"frasi": {}}
    assert bot._livello() == 1 and not bot._puo_intervenire(), "durante /ascolta il livello è 1"
    bot._sessione = None
    assert bot._livello() == 3 and bot._puo_intervenire()
    import tempfile
    from alisai import comandi, impostazioni  # noqa: E402
    impostazioni.DATA = Path(tempfile.mkdtemp())   # mai scrivere nella vera config_utente.yaml
    core.brain, core.voice = NS(), None
    core.discord = bot
    bot.admin = NS(da_client=lambda c: (1, "Tommaso"))
    cl = NS(user="Tommaso")
    for a, atteso in (("on", 3), ("off", 0), ("1", 1), ("2", 2), ("0", 0)):
        r = comandi.esegui(core, cl, "/umana " + a)
        assert "livello" in r[1], r
        assert bot._livello() == atteso, (a, bot._livello())
    bot._spont.append(__import__("time").time())
    assert not bot._puo_intervenire(), "un secondo intervento subito dopo il primo deve essere bloccato"
    print("OK: tutte le prove Discord passate")


main()
