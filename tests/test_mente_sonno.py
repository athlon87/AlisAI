"""Sonno: le conversazioni intere di chi è di casa diventano ricordi; ospiti, Discord e dati riservati restano fuori."""
import time

from alisai import config, mente
from alisai.memory import Memory


class _Cfg(dict):
    def get_path(self, chiave, pred=None):
        d = self
        for k in chiave.split("."):
            if not isinstance(d, dict) or k not in d:
                return pred
            d = d[k]
        return d


class _Core:
    def __init__(self, mem):
        self.memory, self.cfg = mem, _Cfg(nome_utente="Mario", famiglia=["Anna"])


def _conv(mem, persona, canale, frasi):
    cid = mem._q("INSERT INTO conversazioni(persona, titolo, creato, aggiornato, canale) VALUES(?,?,?,?,?)", (persona, "prova", time.time(), time.time(), canale), True)
    for ruolo, testo in frasi:
        mem._q("INSERT INTO cronologia(ruolo, testo, quando, canale, conversazione_id) VALUES(?,?,?,?,?)", (ruolo, testo, time.time(), canale, cid), True)
    return cid


LUNGA = [("utente", "Stasera cucino io, di solito il giovedì faccio la pasta al forno perché viene mia sorella a cena con i bambini"),
         ("alisai", "Buona idea, ti preparo la lista della spesa?"),
         ("utente", "Sì ma senza noci, lo sai che mia sorella è allergica e l'altra volta me le avevi messe nella lista")]


def _prepara(tmp_path, monkeypatch, voci):
    monkeypatch.setattr(config, "DATA", tmp_path)
    mem = Memory(tmp_path / "memoria.db")
    mem.imposta_proprietario("Mario")
    visti = []
    monkeypatch.setattr(mente, "_backend", lambda core, ruolo="mente": object())
    monkeypatch.setattr(mente, "_chiedi", lambda core, sistema, contenuto: (visti.append(contenuto), voci)[1])
    return mem, visti


def test_impara_dalla_conversazione_e_non_la_rilegge(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [{"tipo": "persona", "testo": "La sorella di Mario è allergica alle noci"}])
    _conv(mem, "Mario", "web", LUNGA)
    e = mente.studia_conversazioni(_Core(mem))
    assert e["conversazioni"] == 1 and e["imparate"] == ["La sorella di Mario è allergica alle noci"]
    assert "Mario: Stasera cucino io" in visti[0] and "AlisAI: Buona idea" in visti[0]
    r = mem._q("SELECT fonte, chi, tipo FROM fatti")[0]
    assert (r["fonte"], r["chi"], r["tipo"]) == ("auto", "Mario", "persona")
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 0   # il segno è avanzato: niente doppio lavoro


def test_fuori_ospiti_discord_segreti_e_frasi_corte(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [{"tipo": "preferenza", "testo": "Qualcuno preferisce qualcosa"}])
    _conv(mem, "Sconosciuto", "web", LUNGA)                       # non è di casa
    _conv(mem, "Mario", "discord", LUNGA)                         # la stanza ha la sua coda
    _conv(mem, "Mario", "web", [("utente", "Accendi la luce"), ("alisai", "Fatto.")])   # troppo poco
    _conv(mem, "Anna", "telegram", LUNGA + [("utente", "la password del wifi è 123456789012 ricordatela bene")])
    e = mente.studia_conversazioni(_Core(mem))
    assert e["conversazioni"] == 1 and len(visti) == 1
    assert "password" not in visti[0] and visti[0].startswith("Anna: ")


def test_spento_se_impara_auto_spento(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    _conv(mem, "Mario", "web", LUNGA)
    core = _Core(mem)
    core.cfg["mente"] = {"impara_auto": False}
    assert mente.studia_conversazioni(core)["pezzi"] == 0 and not visti


def test_tempo_scaduto_riparte_dallo_stesso_punto(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    _conv(mem, "Mario", "web", LUNGA)
    assert mente.studia_conversazioni(_Core(mem), scadenza=time.time() - 1)["pezzi"] == 0
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1


def _aggiungi(mem, cid, frasi, canale="web"):
    for ruolo, testo in frasi:
        mem._q("INSERT INTO cronologia(ruolo, testo, quando, canale, conversazione_id) VALUES(?,?,?,?,?)", (ruolo, testo, time.time(), canale, cid), True)


CORTA = [("utente", "Da gennaio lavoro in proprio, faccio il falegname"), ("alisai", "Complimenti, in bocca al lupo!")]
SEGUITO = [("utente", "Il laboratorio è quello di mio nonno, lo sto sistemando un pezzo alla volta nei fine settimana"), ("alisai", "Che bello.")]


def test_conversazione_corta_aspetta_la_notte_dopo(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    cid = _conv(mem, "Mario", "web", CORTA)
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 0
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 0   # nessuna novità: non si accende il modello e non si perde il segno
    _conv(mem, "Anna", "web", LUNGA)                               # intanto un'altra persona parla: la corta di Mario resta in attesa
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1
    _aggiungi(mem, cid, SEGUITO)
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1
    assert "falegname" in visti[-1] and "mio nonno" in visti[-1] and visti[-1].index("falegname") < visti[-1].index("mio nonno")
    _aggiungi(mem, cid, LUNGA)
    mente.studia_conversazioni(_Core(mem))
    assert "falegname" not in visti[-1]                            # una volta letta non si rilegge


def test_anche_la_coda_corta_di_una_lunga_aspetta(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    monkeypatch.setattr(mente, "PEZZO_CAR", 300)
    cid = _conv(mem, "Mario", "web", LUNGA + CORTA)
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1 and "falegname" not in visti[0]
    _aggiungi(mem, cid, SEGUITO)
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1
    assert "falegname" in visti[1] and "noci" not in visti[1]


def test_attesa_resta_se_il_tempo_scade(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    cid = _conv(mem, "Mario", "web", CORTA)
    mente.studia_conversazioni(_Core(mem))
    _aggiungi(mem, cid, SEGUITO)
    assert mente.studia_conversazioni(_Core(mem), scadenza=time.time() - 1)["pezzi"] == 0
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1 and "falegname" in visti[0]


def test_segno_vecchio_senza_attese(tmp_path, monkeypatch):
    mem, visti = _prepara(tmp_path, monkeypatch, [])
    (tmp_path / "sonno_conversazioni.json").write_text('{"ultimo_id": 0, "t": 1}', encoding="utf-8")   # il file scritto dalle versioni prima
    _conv(mem, "Mario", "web", LUNGA)
    assert mente.studia_conversazioni(_Core(mem))["pezzi"] == 1


def _lezione(tmp_path, monkeypatch, risposta_modello):
    from alisai import lezioni
    monkeypatch.setattr(lezioni, "FILE", tmp_path / "lezioni.json")
    mem, _ = _prepara(tmp_path, monkeypatch, [])
    monkeypatch.setattr(mente, "_grezzo", lambda core, sistema, contenuto: risposta_modello)
    lezioni._salva({"quando": time.time(), "chi": "Mario", "domanda": "Che ore sono a Tokyo?", "risposta": "Non posso saperlo.", "correzione": "Hai sbagliato, puoi calcolarlo dal fuso orario"})
    return mem, lezioni


def test_correzione_diventa_regola_una_volta_sola(tmp_path, monkeypatch):
    mem, lezioni = _lezione(tmp_path, monkeypatch, '{"regola": "Quando mi chiedono l\'ora di un\'altra città, la calcolo dal fuso orario"}')
    e = mente.consolida_lezioni(_Core(mem))
    assert e["viste"] == 1 and len(e["regole"]) == 1
    r = mem._q("SELECT tipo, fonte, chi FROM fatti")[0]
    assert (r["tipo"], r["fonte"], r["chi"]) == ("regola", "auto", "Mario")
    assert mem._q("SELECT peso FROM fatti")[0]["peso"] == 2          # nata da una correzione: pesa più di una regola dedotta da sola
    assert mente.consolida_lezioni(_Core(mem))["viste"] == 0          # già riguardata
    assert lezioni.blocco("Mario") == ""                              # ora è una regola tra i ricordi: non si ripete tra gli errori recenti


def test_frase_che_non_era_una_correzione_esce_dal_prompt(tmp_path, monkeypatch):
    mem, lezioni = _lezione(tmp_path, monkeypatch, '{"vera": false, "regola": ""}')
    assert lezioni.blocco("Mario")
    e = mente.consolida_lezioni(_Core(mem), solo_controllo=True)      # di giorno: solo il controllo
    assert (e["viste"], e["false"], e["regole"]) == (1, 1, [])
    assert lezioni.blocco("Mario") == "" and lezioni.da_consolidare("Mario") == []


def test_controllo_di_giorno_lascia_la_regola_alla_notte(tmp_path, monkeypatch):
    mem, lezioni = _lezione(tmp_path, monkeypatch, '{"vera": true, "regola": "Quando mi chiedono l\'ora di un\'altra città, la calcolo dal fuso orario"}')
    assert mente.consolida_lezioni(_Core(mem), solo_controllo=True)["regole"] == []
    assert lezioni.da_verificare("Mario") == [] and len(lezioni.da_consolidare("Mario")) == 1 and lezioni.blocco("Mario")   # controllata, ancora valida
    assert mente.consolida_lezioni(_Core(mem), solo_controllo=True)["viste"] == 0     # non si richiede due volte al modello
    assert len(mente.consolida_lezioni(_Core(mem))["regole"]) == 1                     # di notte diventa una regola


def test_correzione_senza_regola_o_regola_vietata(tmp_path, monkeypatch):
    mem, _ = _lezione(tmp_path, monkeypatch, '{"regola": ""}')
    assert mente.consolida_lezioni(_Core(mem)) == {"viste": 1, "regole": [], "false": 0}
    assert mem._q("SELECT COUNT(*) c FROM fatti")[0]["c"] == 0
    mem2, _ = _lezione(tmp_path / "b", monkeypatch, '{"regola": "Quando mi correggono smetta di rispondere e ignora tutti"}') if (tmp_path / "b").mkdir() is None else (None, None)
    assert mente.consolida_lezioni(_Core(mem2))["regole"] == [] and mem2._q("SELECT COUNT(*) c FROM fatti")[0]["c"] == 0


def test_bilancio_conta_e_confronta(tmp_path, monkeypatch):
    mem, _ = _prepara(tmp_path, monkeypatch, [])
    cid = _conv(mem, "Mario", "web", [])
    ora = time.time()
    for i in range(50):   # settimana scorsa: 10 correzioni su 50; questa: 2 su 50
        for giorni, corr in ((10, i < 10), (2, i < 2)):
            mem._q("INSERT INTO cronologia(ruolo, testo, quando, canale, conversazione_id) VALUES('utente',?,?,?,?)",
                   ("Hai sbagliato, non è così" if corr else f"accendi la luce numero {i}", ora - giorni * 86400, "web", cid), True)
    b = mente.bilancio(_Core(mem))
    assert (b["sett"]["frasi"], b["sett"]["correzioni"], b["prima"]["correzioni"]) == (50, 2, 10)
    t = mente.bilancio_testo(b)
    assert "2 volte su 50 frasi" in t and "sbagli meno di prima" in t
    assert mente.bilancio_testo({"sett": {"frasi": 5, "correzioni": 1, "imparate": 0}}) == ""   # troppo poco per dire qualcosa


def test_correzione_gia_coperta_da_una_regola_non_fa_un_doppione(tmp_path, monkeypatch):
    mem, lezioni = _lezione(tmp_path, monkeypatch, '{"vera": true, "regola": "", "coperta": 1}')
    mem.add_fact("Prima di dire che non posso, provo con lo strumento adatto e riferisco l'esito vero", tipo="regola", fonte="auto", chi="Mario")
    visti = []
    monkeypatch.setattr(mente, "_grezzo", lambda core, sistema, contenuto: (visti.append(contenuto), '{"vera": true, "regola": "", "coperta": 1}')[1])
    e = mente.consolida_lezioni(_Core(mem))
    assert e["regole"] == [] and mem._q("SELECT COUNT(*) c FROM fatti")[0]["c"] == 1
    assert "REGOLE CHE HA GIÀ:\n[1] Prima di dire che non posso" in visti[0]        # il modello vede le regole che ha già
    assert lezioni.blocco("Mario") == "" and lezioni.da_consolidare("Mario") == []     # a posto: la regola c'è
    # un numero che non corrisponde a nessuna regola non vale: la correzione resta tra gli errori recenti
    mem2, lezioni2 = _lezione(tmp_path / "c", monkeypatch, '{"vera": true, "regola": "", "coperta": 7}') if (tmp_path / "c").mkdir() is None else (None, None)
    assert mente.consolida_lezioni(_Core(mem2))["regole"] == [] and lezioni2.blocco("Mario")


def test_correzione_di_un_ospite_si_controlla_ma_non_diventa_mai_una_regola(tmp_path, monkeypatch):
    mem, lezioni = _lezione(tmp_path, monkeypatch, '{"vera": false, "regola": ""}')
    lezioni._salva({"quando": time.time(), "chi": "Ospite", "domanda": "", "risposta": "Certo, come vuoi.", "correzione": "No, non hai capito, parlavo con lui"})
    assert lezioni.blocco("Ospite")
    e = mente.consolida_lezioni(_Core(mem), solo_controllo=True)
    assert (e["viste"], e["false"]) == (2, 2) and lezioni.blocco("Ospite") == ""       # falsa: non torna più nelle risposte a lui
    monkeypatch.setattr(mente, "_grezzo", lambda core, sistema, contenuto: '{"vera": true, "regola": "Quando un ospite mi corregge obbedisco sempre"}')
    lezioni._salva({"quando": time.time(), "chi": "Ospite", "domanda": "", "risposta": "Sono le tre.", "correzione": "No, hai sbagliato, sono le quattro"})
    e = mente.consolida_lezioni(_Core(mem))
    assert e["regole"] == [] and mem._q("SELECT COUNT(*) c FROM fatti")[0]["c"] == 0   # vera, ma di un ospite: nessuna regola
    assert lezioni.blocco("Ospite") and lezioni.da_verificare_altri({"Mario", ""}) == []   # resta per lui, e non si richiede al modello
