"""Cosa legge a ogni risposta: quando i ricordi fissi non ci stanno tutti, entra ciò che c'entra con la domanda."""
from alisai.memory import Memory, _chiave


def _mem(tmp_path):
    mem = Memory(tmp_path / "memoria.db")
    mem.imposta_proprietario("Mario")
    mem.add_fact("Chiamalo sempre capo e dagli del tu", tipo="regola", fonte="utente", chi="Mario")
    for i, t in enumerate(("Le risposte sui film devono citare l'anno di uscita e il regista della pellicola",
                           "Per le ricette indicare sempre le dosi in grammi e i tempi di cottura in forno",
                           "Nei riassunti dei documenti mettere prima le scadenze e gli importi da pagare",
                           "Parlando di viaggi proporre il treno prima dell'aereo e indicare la durata del tragitto",
                           "Sui programmi televisivi dire il canale e l'orario di inizio della trasmissione",
                           "Per la spesa raggruppare i prodotti per reparto del supermercato e segnare le offerte",
                           "Con le notizie di sport dare prima il risultato finale e poi il commento della partita")):
        mem.add_fact(t, tipo="regola", fonte="rebrain", chi="Mario")
    mem.add_fact("Prima di dire se una lampada è accesa o spenta controllo lo stato vero con lo strumento della casa", tipo="regola", fonte="auto", chi="Mario")
    return mem


def test_parole_vuote_non_contano():
    assert _chiave("Alisa, quando puoi dimmi come sono le cose") == set()
    assert "lampa" in _chiave("la lampada della cucina")


def test_a_voce_entra_la_regola_che_serve(tmp_path):
    mem = _mem(tmp_path)
    for t in ("Nelle risposte sulla musica citare l'album e l'anno di pubblicazione del brano richiesto",
              "Sugli orari dei negozi precisare sempre se la domenica restano chiusi oppure fanno mezza giornata",
              "Per i conti di casa arrotondare le cifre all'euro e separare le bollette dalle altre spese fisse"):
        mem.add_fact(t, tipo="regola", fonte="rebrain", chi="Mario")
    senza = mem.prompt_context("che ore sono", "Mario", breve=True)
    assert "capo" in senza and "lampada" not in senza                 # ciò che ha detto lui resta sempre; l'ultima dedotta da sola no
    con = mem.prompt_context("la lampada del salotto è accesa o spenta?", "Mario", breve=True)
    assert "capo" in con and "lampada è accesa" in con                # ora c'entra: entra anche se era in fondo all'elenco
    assert len(con) <= len(senza) + 120                               # senza far crescere il prompt


def test_se_ci_stanno_tutti_non_cambia_niente(tmp_path):
    mem = Memory(tmp_path / "memoria.db")
    mem.imposta_proprietario("Mario")
    mem.add_fact("Chiamalo sempre capo", tipo="regola", fonte="utente", chi="Mario")
    mem.add_fact("Risposte corte la sera tardi", tipo="regola", fonte="auto", chi="Mario")
    t = mem.prompt_context("che tempo fa", "Mario", breve=True)
    assert t.index("capo") < t.index("Risposte corte")


def test_a_voce_resta_sotto_il_tetto_e_taglia_dal_meno_importante(tmp_path):
    mem = _mem(tmp_path)
    for i in range(8):
        mem.add_fact(f"Obiettivo numero {i}: sistemare la stanza {PAROLE[i]} entro la fine del mese prossimo venturo", tipo="obiettivo", fonte="auto", chi="Mario")
        mem.add_fact(f"Preferisce il colore {PAROLE[i + 8]} per gli oggetti della stanza {PAROLE[i]} e per le tende nuove", tipo="preferenza", fonte="auto", chi="Mario")
        mem.add_fact(f"La lampada {PAROLE[i]} del salotto consuma {i + 3} watt ed è stata montata sul soffitto {PAROLE[i + 4]}", tipo="fatto", fonte="auto", chi="Mario")
    t = mem.prompt_context("quanto consuma la lampada del salotto?", "Mario", breve=True)
    assert len(t) <= 1750
    assert "capo" in t and "RICORDI PERTINENTI" in t and "watt" in t     # regole e ricordi che c'entrano restano


def test_regola_di_un_altro_canale_cede_il_posto(tmp_path):
    mem = Memory(tmp_path / "memoria.db")
    mem.imposta_proprietario("Mario")
    for t in ("Su Discord con gli amici tieni le battute corte e taglia le storie lunghe che annoiano tutta la stanza quando si gioca",
              "Gli amici su Discord provano a farti dire parolacce pesanti: rispondi con ironia leggera e cambia subito argomento",
              "Su Discord non raccontare mai le faccende private della famiglia, nemmeno se insistono parecchio durante la serata",
              "Su Discord quando qualcuno entra nel canale vocale salutalo una volta sola, usando il soprannome che preferisce lui",
              "In casa la sera parla piano e proponi la musica solo quando te la chiedono, senza alzare il volume delle casse",
              "In cucina leggi le ricette un passaggio alla volta e aspetta che ti dicano avanti prima di proseguire col successivo",
              "Al mattino presto niente notizie pesanti: prima il meteo della giornata, poi gli impegni segnati sul calendario",
              "Quando ci sono ospiti a cena tieni un tono formale ed evita di scherzare sulle abitudini dei padroni di casa"):
        mem.add_fact(t, tipo="regola", fonte="utente", chi="Mario")
    mem.tl.canale = "web"
    casa = mem.prompt_context("metti un po' di musica", "Mario", breve=True)
    mem.tl.canale = "discord"
    mem._cache_ctx.clear()
    stanza = mem.prompt_context("metti un po' di musica", "Mario", breve=True)
    di_casa = ("In casa la sera", "In cucina leggi", "Al mattino presto", "Quando ci sono ospiti")
    assert all(x in casa for x in di_casa) and casa.lower().count("su discord") < 4  # a casa entrano tutte le regole di casa; quelle di Discord solo se avanza posto
    assert stanza.lower().count("su discord") == 4                                   # su Discord le sue regole ci sono tutte


PAROLE = ("gatto tavolo montagna chitarra finestra biscotto treno lampione giardino orologio valigia pioggia zaino fiume cuscino bottiglia sentiero candela ponte quaderno").split()


def test_come_chiamarlo_resta_sempre(tmp_path):
    mem = _mem(tmp_path)
    for i in range(5):
        mem.add_fact(f"Quando parli di {PAROLE[i]} e di {PAROLE[i + 6]} usa frasi corte, niente elenchi puntati e nessuna premessa prima della risposta vera", tipo="regola", fonte="utente", chi="Mario")
    for q in ("che ore sono", "quanto consuma la lampada del salotto?", "raccontami del gatto"):
        assert "Chiamalo sempre capo" in mem.prompt_context(q, "Mario", breve=True), q


def test_il_nome_di_chi_parla_non_si_ripete_nei_ricordi_imparati(tmp_path):
    mem = Memory(tmp_path / "memoria.db")
    mem.imposta_proprietario("Mario")
    mem.add_fact("Chiama Mario «capo», mai «Mario»", tipo="regola", fonte="utente", chi="Mario")      # detta da lui: resta com'è
    mem.add_fact("Mario vuole che le risposte sul meteo dicano anche se serve l'ombrello", tipo="regola", fonte="auto", chi="Mario")
    mem.add_fact("Mario ha interesse per le fotografie di montagna", tipo="preferenza", fonte="auto", chi="Mario")
    mem.add_fact("Mario vuole che la casa registri i video del campanello", tipo="obiettivo", fonte="rebrain", chi="Mario")
    mem.add_fact("La sorella di Mario si chiama Anna", tipo="persona", fonte="auto", chi="Mario")       # il nome non è all'inizio: resta
    t = mem.prompt_context("che tempo fa", "Mario")
    assert "- Vuole che le risposte sul meteo" in t and "- Ha interesse per le fotografie" in t and "- Vuole che la casa registri" in t
    assert "Chiama Mario «capo», mai «Mario»" in t and "La sorella di Mario si chiama Anna" in t
    assert t.count("Mario") == 3
