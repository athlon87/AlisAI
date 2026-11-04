"""Prova dei comandi sul server Discord, senza connessione: python tests/prova_discord_admin.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alisai import discord_admin as d  # noqa: E402

CASI = [
    ("Alisa, sposta Marco nella stanza Giochi", "sposta", {"chi": "Marco", "dove": "Giochi"}),
    ("sposta Mario_99 in generale", "sposta", {"chi": "Mario_99", "dove": "generale"}),
    ("Alisa silenzia Marco per 5 minuti", "silenzia", {"chi": "Marco", "n": "5"}),
    ("silenzia Marco", "silenzia", {"chi": "Marco"}),
    ("riattiva l'audio a Marco", "riattiva", {"chi": "Marco"}),
    ("scrivi in generale: stasera film alle nove", "scrivi", {"dove": "generale", "msg": "stasera film alle nove"}),
    ("Alisa scrivi nel canale annunci che la serata è annullata", "scrivi", {"dove": "annunci", "msg": "la serata è annullata"}),
    ("fissa l'ultimo messaggio in annunci", "fissa", {"dove": "annunci"}),
    ("cancella gli ultimi 10 messaggi", "pulisci", {"n": "10"}),
    ("elimina gli ultimi 5 messaggi nel canale generale", "pulisci", {"n": "5", "dove": "generale"}),
    ("crea una stanza vocale chiamata Musica", "crea", {"spec": "vocale", "nome": "Musica"}),
    ("crea un canale testuale foto", "crea", {"spec": "testuale", "nome": "foto"}),
    ("rinomina il canale generale in chiacchiere", "rinomina", {"vecchio": "generale", "nuovo": "chiacchiere"}),
    ("da quanto è stato creato il canale generale", "creato", {"dove": "generale"}),
    ("da quanto tempo Marco è dentro la stanza", "durata", {"chi": "Marco"}),
    ("da quanto Mario_99 è nel server", "nel_server", {"chi": "Mario_99"}),
    ("Alisa raggiungi Giada", "raggiungi", {"chi": "Giada"}),
    ("vai da Mario_99", "raggiungi", {"chi": "Mario_99"}),
    ("Alisa vieni da me", "raggiungi", {"chi": "me"}),
    ("vai nella stanza Giochi", "vai", {"dove": "Giochi"}),
    ("Alisa, puoi raggiungere Mario_99?", "raggiungi", {"chi": "Mario_99"}),
    ("per favore vai a raggiungere Mario_99", "raggiungi", {"chi": "Mario_99"}),
    ("Alisa vorrei che raggiungessi Mario_99 nel canale Giochi", "raggiungi", {"chi": "Mario_99 nel canale Giochi"}),
    ("potresti andare da Giada", "raggiungi", {"chi": "Giada"}),
    ("Alisa, per favore sposta Marco in Giochi", "sposta", {"chi": "Marco", "dove": "Giochi"}),
    ("chi c'è sul server", "server", {}),
    ("elenca i canali", "server", {}),
]
NON_COMANDI = ["che ore sono", "mi racconti una barzelletta", "accendi la luce del salotto",
               "Alisa, che tempo fa a Roma", "crea un promemoria per domani", "scrivi una mail a Marco"]


def main():
    for frase, azione, attesi in CASI:
        r = d.parse(frase)
        assert r is not None and r[0] == azione, (frase, r)
        for k, v in attesi.items():
            assert (r[1].get(k) or "").lower() == v.lower(), (frase, k, r[1])
    for frase in NON_COMANDI:
        assert d.parse(frase) is None, ("non doveva essere un comando", frase, d.parse(frase))
    # confronto dei nomi: nick decorati, accenti, quasi uguali
    ok, err = d.Gestione._migliore("marco", [(["Marco 🎮", "marco_92"], "A"), (["Luca"], "B")])
    assert ok == "A", (ok, err)
    ok, err = d.Gestione._migliore("marco", [(["Marco R"], "A"), (["Marco B"], "B")])
    assert ok is None and err == "ambiguo", (ok, err)
    ok, err = d.Gestione._migliore("zzz", [(["Marco"], "A")])
    assert ok is None and err == "nessuno"
    assert d.umano(30) == "30 secondi" and d.umano(600) == "10 minuti" and "ore" in d.umano(7200) and "giorni" in d.umano(5 * 86400)
    print("OK: comandi sul server riconosciuti, nessun falso positivo")


main()
