"""Scelta automatica del modello: le regole dei livelli, la riga della memoria e l'adattamento alla RAM. Niente rete, niente server."""
from alisai import livelli as L

TUTTO = dict(ha_veloce=True, veloce_residente=True, ha_forte=True)


def test_spenta_non_fa_niente():
    assert L.decidi("calcola 12 per 37 e poi dimmi il 15% del risultato", "spenta", **TUTTO) == (0, "")


def test_livello_1_conti_logica_passaggi():
    assert L.decidi("quanto fa 12 per 37?", "pensa")[0] == 1
    assert L.decidi("se ho tre mele e ne mangio una, quante ne restano?", "pensa")[0] == 1
    assert L.decidi("prima controlla la lista, poi ordinala e infine dimmi cosa manca", "pensa")[0] == 1
    assert L.decidi("ciao, come va?", "pensa") == (0, "")


def test_a_voce_non_si_ragiona_e_non_si_cambia_modello():
    for s in L.SCELTE:
        liv, _ = L.decidi("scrivimi uno script python che rinomina i file e spiegami come funziona " * 4, s, vocale=True, **TUTTO)
        assert liv in (0, 2) and liv != 3
        assert L.decidi("quanto fa 12 per 37?", s, vocale=True, **TUTTO)[0] == 0


def test_a_voce_il_veloce_solo_se_e_gia_in_memoria():
    assert L.decidi("ciao, come va?", "veloce", vocale=True, ha_veloce=True, veloce_residente=True)[0] == 2
    assert L.decidi("ciao, come va?", "veloce", vocale=True, ha_veloce=True, veloce_residente=False)[0] == 0


def test_la_casa_resta_sul_principale():
    assert L.decidi("accendi la luce", "forte", casa=True, **TUTTO)[0] == 0
    assert L.decidi("accendi la luce", "veloce", **TUTTO)[0] == 0      # anche senza l'aiuto di chi chiama: è un'azione
    assert L.decidi("ricordami il dentista", "veloce", **TUTTO)[0] == 0


def test_livello_2_solo_chiacchiera_breve():
    assert L.decidi("raccontami una barzelletta", "veloce", **TUTTO) == (2, "chiacchiera breve")
    assert L.decidi("raccontami una barzelletta", "pensa", **TUTTO)[0] == 0
    assert L.decidi("raccontami una barzelletta", "veloce", ha_veloce=False)[0] == 0
    assert L.decidi("guarda questa foto", "veloce", foto=True, **TUTTO)[0] == 0


def test_livello_3_solo_scritto_e_solo_se_scelto():
    codice = "scrivimi uno script python che rinomina tutti i file di una cartella"
    assert L.decidi(codice, "forte", **TUTTO) == (3, "codice")
    assert L.decidi(codice, "veloce", **TUTTO)[0] == 1
    assert L.decidi(codice, "forte", ha_forte=False)[0] == 1
    lunga = "analizza " + "questa situazione complicata di lavoro " * 10
    assert L.decidi(lunga, "forte", **TUTTO)[0] == 3
    assert L.decidi("usa il modello forte: che ne pensi?", "forte", **TUTTO) == (3, "richiesta esplicita")


def test_livello_3_cede_se_occupata_o_con_foto():
    codice = "scrivimi uno script python che rinomina tutti i file di una cartella"
    liv, motivo = L.decidi(codice, "forte", occupato=True, **TUTTO)
    assert liv == 1 and "occupata" in motivo
    liv, motivo = L.decidi(codice, "forte", foto=True, **TUTTO)
    assert liv == 1 and "non vede" in motivo
    assert L.decidi(codice, "forte", foto=True, forte_vede=True, **TUTTO)[0] == 3


def test_riga_del_registro():
    r = L.registra(0, 3, "codice", "modello-di-prova", 13.0)
    assert "0 (normale) → 3 (forte)" in r and "motivo: codice" in r and "modello-di-prova" in r and "13.0 s" in r


def test_combinazione_memoria():
    c = L.combinazione("pensa", 9.7, 4.5, 12.9, 16, voce_gb=1)
    assert c["totale_gb"] == 10.7 and c["esito"] == "ci_sta"
    c = L.combinazione("veloce", 9.7, 4.5, 12.9, 16, voce_gb=1, caricabili=2)
    assert c["totale_gb"] == 15.2 and c["esito"] == "stretto" and c["veloce_attivo"]
    c = L.combinazione("veloce", 9.7, 4.5, 12.9, 16, voce_gb=1, caricabili=1)
    assert not c["veloce_attivo"] and "un modello solo" in c["testo"]
    c = L.combinazione("veloce", 14.3, 4.5, 0, 16, voce_gb=1, caricabili=2)
    assert c["esito"] == "no" and not c["veloce_attivo"] and "non ci sta" in c["testo"]
    c = L.combinazione("forte", 9.7, 0, 12.9, 16, voce_gb=1)
    assert c["forte_attivo"] and c["totale_gb"] == 13.9 and "forte" in c["testo"]
    c = L.combinazione("forte", 9.7, 0, 0, 16)
    assert not c["forte_attivo"] and "nessun modello forte" in c["testo"].lower()


def test_ram_si_adatta():
    assert L.ram_gb() > 0
    poca, tanta = L.aiuti_ram(15, 20), L.aiuti_ram(32, 20)
    assert not poca["aiutante_cpu"] and not poca["modelli_in_ram"]
    assert tanta["aiutante_cpu"] and tanta["modelli_in_ram"]
    assert not L.aiuti_ram(32, 40)["modelli_in_ram"]
    assert not L.aiuti_ram(0)["abbondante"]


class _Cfg(dict):
    def get_path(self, chiave, pred=None):
        d = self
        for k in chiave.split("."):
            if not isinstance(d, dict) or k not in d:
                return pred
            d = d[k]
        return d


def test_configurazione_senza_nomi_fissi():
    assert L.scelta(_Cfg()) == "spenta" and L.modello(_Cfg(), "forte") == ""
    c = _Cfg(cervello={"scelta_modello": "Forte", "modello_forte": " x:1b "})
    assert L.scelta(c) == "forte" and L.modello(c, "forte") == "x:1b"
    assert L.scelta(_Cfg(cervello={"scelta_modello": "boh"})) == "spenta"


# ---------------------------------------------------------------- dentro il cervello, con tutto finto (nessuna rete)
import logging  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest import mock  # noqa: E402

import pytest  # noqa: E402

from alisai import impostazioni  # noqa: E402
from alisai.brain import Brain, OllamaHTTP  # noqa: E402
from alisai.tools import REGISTRY  # noqa: E402

STRUMENTI = [{"type": "function", "function": {"name": "strumento_finto"}}]
CODICE_LUNGO = "scrivimi uno script python che rinomina tutti i file di una cartella"


@pytest.fixture
def cervello():
    cfg = _Cfg(nome_utente="Utente", cervello={"scelta_modello": "forte", "modello_veloce": "piccolo:1b", "modello_forte": "grande:9b", "forte_torna_dopo_s": 0})
    srv = OllamaHTTP("server", "http://finto.invalid", "principale:1b", think=False)
    b = Brain(cfg, mock.MagicMock(), REGISTRY, backends=[srv])
    b._tl.palestra, b._tl.lavoro, b._tl.chi = False, "", ""
    L._urgente.update(t=0.0, motivo="", ritorno=None)   # altre prove (citofono, videocamera) possono aver lasciato il segnale acceso
    st = {**L.VUOTO, "scelta": "forte", "veloce": "piccolo:1b", "forte": "grande:9b", "veloce_attivo": True, "forte_attivo": True}
    with mock.patch.dict(REGISTRY.context, {"app": SimpleNamespace(server_ollama=srv, cfg=cfg)}), \
            mock.patch.object(L, "stato", lambda core, **k: st), mock.patch("alisai.modi.parola_di_casa", lambda t: False), \
            mock.patch("alisai.modelli.supporta_think", lambda m: m != "piccolo:1b"):
        yield b, srv, cfg, st


def _scegli(b, srv, testo, vocale=False, foto=False, modello=None):
    return b._scelta_automatica(srv, {"id": "assistente"}, modello or srv.model, False, list(STRUMENTI), testo, vocale, False, foto)


def test_cervello_livello_1_accende_il_ragionamento(cervello):
    b, srv, cfg, _ = cervello
    assert _scegli(b, srv, "quanto fa 12 per 37?") == ("principale:1b", True, STRUMENTI)
    assert b._tl.livello == 1
    assert _scegli(b, srv, "quanto fa 12 per 37?", vocale=True)[:2] == ("principale:1b", False)   # a voce no


def test_cervello_livello_3_solo_scritto(cervello, caplog):
    b, srv, cfg, _ = cervello
    with caplog.at_level(logging.INFO, logger="alisai.livelli"):
        m, pensa, _ = _scegli(b, srv, CODICE_LUNGO)
    assert (m, pensa, b._tl.livello) == ("grande:9b", True, 3)
    assert any("→ 3 (forte)" in r.message and "motivo: codice" in r.message and "grande:9b" in r.message for r in caplog.records)
    assert _scegli(b, srv, CODICE_LUNGO, vocale=True)[0] == "principale:1b"   # regola ferma: a voce il modello non cambia
    assert _scegli(b, srv, CODICE_LUNGO, foto=True)[0] == "principale:1b"     # il forte non vede: resta il principale, che ragiona


def test_cervello_livello_2_senza_strumenti(cervello):
    b, srv, cfg, st = cervello
    assert _scegli(b, srv, "raccontami una barzelletta") == ("piccolo:1b", False, [])
    assert _scegli(b, srv, "accendi la luce in cucina")[0] == "principale:1b"   # la casa resta al principale
    st["veloce_attivo"] = False                                                  # il server tiene un modello solo: spento
    assert _scegli(b, srv, "raccontami una barzelletta") == ("principale:1b", False, STRUMENTI)


def test_cervello_spenta_e_casi_da_non_toccare(cervello):
    b, srv, cfg, _ = cervello
    assert _scegli(b, srv, CODICE_LUNGO, modello="scelto-dal-modo:1b")[0] == "scelto-dal-modo:1b"   # un modo ha già scelto il suo modello
    b._tl.palestra = True
    assert _scegli(b, srv, CODICE_LUNGO)[0] == "principale:1b"                                      # lavori notturni: mai
    b._tl.palestra = False
    cfg["cervello"]["scelta_modello"] = "spenta"
    assert _scegli(b, srv, CODICE_LUNGO) == ("principale:1b", False, STRUMENTI)
    cfg["cervello"]["scelta_modello"] = "pensa"
    assert _scegli(b, srv, CODICE_LUNGO)[:2] == ("principale:1b", True)


def test_cervello_dopo_il_forte_torna_il_principale(cervello):
    b, srv, cfg, _ = cervello
    chiamate = []
    srv.chat = lambda payload, **k: chiamate.append(payload) or {"message": {"content": ""}}
    _scegli(b, srv, "ciao come va")
    b._dopo_livello(srv)
    assert not chiamate                      # nessun cambio: niente da rimettere
    _scegli(b, srv, CODICE_LUNGO)
    b._dopo_livello(srv)
    b._torna_timer.join(2)
    assert [c["model"] for c in chiamate] == ["principale:1b"] and chiamate[0]["messages"] == []


def test_impostazione_visibile_e_spiegata():
    d = impostazioni.leggi(_Cfg())
    voci = {v["k"]: (s["nome"], v) for s in d["sezioni"] for v in s["voci"]}
    gruppo, v = voci["cervello.scelta_modello"]
    assert gruppo == "Cervello e modelli" and [o[0] for o in v["opz"]] == list(L.SCELTE)
    assert "A voce il modello non cambia mai" in v["nota"] and d["valori"]["cervello.scelta_modello"] == "spenta"
    assert {"cervello.modello_veloce", "cervello.modello_forte", "cervello.modelli_caricabili"} <= set(voci)


def test_stato_legge_dal_server_e_dice_se_ci_sta():
    cfg = _Cfg(cervello={"scelta_modello": "forte", "modello_veloce": "piccolo:4b", "modello_forte": "grande:20b", "modelli_caricabili": 2}, modelli={"vram_server_gb": 16})
    core = SimpleNamespace(cfg=cfg, server_ollama=SimpleNamespace(url="http://finto.invalid", model="principale:12b", num_ctx=8192))
    elenco = {"modelli": [{"nome": "principale:12b", "gb": 8.0, "param": "12B"}, {"nome": "piccolo:4b", "gb": 3.0, "param": "4B"}]}
    with mock.patch("alisai.modelli.chiama", lambda *a, **k: elenco):
        st = L.stato(core, forza=True)
    assert st["veloce_attivo"] and not st["forte_attivo"] and "Non installato sul server: grande:20b" in st["testo"]
    assert L.riga() == st["testo"] and "GB su 16,0 GB" in st["testo"]
    with mock.patch("alisai.modelli.chiama", mock.Mock(side_effect=RuntimeError("spento"))):
        st = L.stato(core, forza=True)
    assert not st["veloce_attivo"] and not st["forte_attivo"] and "nessun cambio di modello" in st["testo"]
    L._stato.update(t=0.0, dati=None)


# ---------------------------------------------------------------- citofono, campanello e videocamera vengono prima del modello forte
@pytest.fixture
def senza_urgenze():
    L._urgente.update(t=0.0, motivo="", ritorno=None)
    yield
    L._urgente.update(t=0.0, motivo="", ritorno=None)


def test_dopo_il_citofono_il_forte_non_scatta(cervello, senza_urgenze, caplog):
    b, srv, cfg, _ = cervello
    L.serve_il_principale("citofono")
    with caplog.at_level(logging.INFO, logger="alisai.livelli"):
        m, pensa, _ = _scegli(b, srv, CODICE_LUNGO)
    assert (m, pensa, b._tl.livello) == ("principale:1b", True, 1)
    assert any("citofono in corso" in r.message for r in caplog.records)
    L._urgente["t"] -= L.URGENTE_S + 1                     # passati tre minuti: il forte torna disponibile
    assert _scegli(b, srv, CODICE_LUNGO)[0] == "grande:9b"


def test_il_citofono_rimette_subito_il_principale(cervello, senza_urgenze):
    b, srv, cfg, _ = cervello
    cfg["cervello"]["forte_torna_dopo_s"] = 600            # di solito aspetterebbe dieci minuti
    chiamate = []
    srv.chat = lambda payload, **k: chiamate.append(payload["model"]) or {"message": {"content": ""}}
    _scegli(b, srv, CODICE_LUNGO)
    b._dopo_livello(srv)
    assert not chiamate and L._urgente["ritorno"] is not None
    L.serve_il_principale("videocamera")
    for _ in range(50):
        if chiamate:
            break
        import time
        time.sleep(0.02)
    assert chiamate == ["principale:1b"] and L._urgente["ritorno"] is None
    assert not b._torna_timer.is_alive() or b._torna_timer.finished.is_set()
    L.serve_il_principale("citofono")                      # niente in memoria da rimettere: nessuna chiamata in più
    assert chiamate == ["principale:1b"]


def test_ganci_di_citofono_campanello_e_videocamera():
    import inspect
    from alisai import campanello, citofono_dialogo, core
    assert 'serve_il_principale("citofono")' in inspect.getsource(citofono_dialogo.Dialogo.__init__)
    assert 'serve_il_principale("campanello")' in inspect.getsource(campanello)
    assert 'serve_il_principale("videocamera")' in inspect.getsource(core)
