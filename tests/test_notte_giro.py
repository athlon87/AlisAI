"""Il giro unico della notte: un solo orologio, passi in fila sempre nello stesso ordine, ripresa dopo un'interruzione, niente che salta in silenzio."""
import json
import time
from datetime import datetime, timedelta

import pytest

from alisai import notte
from tests.test_notte_serve import _prepara


def _notte(tmp_path, monkeypatch, minuti_fa=10, durata_ore=5):
    """Una Notte finta con la finestra dei lavori aperta da `minuti_fa` minuti. Ritorna (notte, elenco dei passi eseguiti)."""
    core = _prepara(tmp_path, monkeypatch)
    for nome in ("FILE", "FILE_PIANO", "FILE_ADESSO", "FILE_GIRO"):
        monkeypatch.setattr(notte, nome, tmp_path / (nome.lower() + ".json"))
    monkeypatch.setattr(notte, "_R", None)
    monkeypatch.setattr(notte, "_G", None)
    monkeypatch.setattr(notte, "occupata", lambda core: "")
    monkeypatch.setattr(notte, "serve", lambda core, lavoro, adesso=None, ogni_notte=False: (True, ""))
    inizio = datetime.now() - timedelta(minutes=minuti_fa)
    core.cfg["palestra"] = {"ora": f"{inizio:%H:%M}"}
    core.cfg["notte"] = {"durata_ore": durata_ore, "rapporto_ora": f"{inizio - timedelta(minutes=40):%H:%M}"}
    n = object.__new__(notte.Notte)
    n.core, fatti = core, []
    monkeypatch.setattr(n, "_esegui", lambda nome, fine=0: (fatti.append(nome), ("fatto", {}))[1])
    return n, fatti


def _gira(n, volte=12, adesso=None):
    for _ in range(volte):
        n._notturno(adesso)
        if notte._R is not None:
            notte._R.join(10)


def _piano():
    return json.loads(notte.FILE_PIANO.read_text(encoding="utf-8"))


def test_finestra_un_ora_sola_e_chiude_al_rapporto():
    cfg = type("C", (), {"get_path": lambda self, k, p=None: {"palestra.ora": "02:30", "notte.rapporto_ora": "07:30"}.get(k, p)})()
    assert notte.finestra(cfg, datetime(2026, 12, 9, 2, 29)) is None
    nome, fine = notte.finestra(cfg, datetime(2026, 12, 9, 2, 30))
    assert nome == "2026-12-09" and datetime.fromtimestamp(fine) == datetime(2026, 12, 9, 7, 30)
    assert notte.finestra(cfg, datetime(2026, 12, 9, 7, 30)) is None
    presto = type("C", (), {"get_path": lambda self, k, p=None: {"palestra.ora": "02:30", "notte.rapporto_ora": "06:00"}.get(k, p)})()
    assert datetime.fromtimestamp(notte.finestra(presto, datetime(2026, 12, 9, 3, 0))[1]) == datetime(2026, 12, 9, 6, 0)   # il racconto del mattino dev'essere completo
    sera = type("C", (), {"get_path": lambda self, k, p=None: {"palestra.ora": "23:30", "notte.rapporto_ora": "07:30"}.get(k, p)})()
    assert notte.finestra(sera, datetime(2026, 12, 10, 1, 0))[0] == "2026-12-09"                                           # cominciata ieri sera: è la stessa notte


def test_passi_in_fila_nell_ordine_giusto_e_una_volta_sola(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    _gira(n)
    assert fatti == ["casa", "sonno", "rebrain", "palestra", "wiki"]      # prima impara, poi riordina, poi misura, poi archivia
    p = _piano()
    assert p["chiusa"] and all(p["passi"][x]["stato"] == "fatto" for x in notte.PASSI) and p["domani"] == {} and len(p["storia"]) == 1
    _gira(n, 3)
    assert len(fatti) == 5 and len(_piano()["storia"]) == 1               # la notte è chiusa: non ricomincia


def test_un_passo_alla_volta(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    n._notturno()
    notte._R.join(10)
    assert fatti == ["casa"] and _piano()["passi"]["sonno"]["stato"] == "da fare"


def test_se_e_occupata_aspetta_e_cio_che_non_fa_resta_dovuto(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    monkeypatch.setattr(n, "_libera", lambda: "qualcuno la stava usando")
    _gira(n, 4)
    assert fatti == ["casa"] and _piano()["attesa"] == "qualcuno la stava usando"      # la rilettura di casa non usa il modello; il resto aspetta
    n._notturno(datetime.now() + timedelta(hours=6))                                    # la finestra si chiude senza che si sia liberata
    p = _piano()
    assert p["chiusa"] and p["passi"]["palestra"]["stato"] == "rimandato" and p["passi"]["palestra"]["motivo"] == "qualcuno la stava usando"
    assert set(p["domani"]) == {"rebrain", "palestra"}                                  # sonno e wiki si rifanno comunque ogni notte
    righe, da_sapere = notte.giro_righe()
    assert da_sapere and any("Palestra non finito" in r for r in righe)                 # non salta in silenzio: la mattina si legge
    chiamate = []
    monkeypatch.setattr(notte, "serve", lambda core, lavoro, adesso=None, ogni_notte=False: (chiamate.append((lavoro, ogni_notte)), (True, ""))[1])
    monkeypatch.setattr(n, "_libera", lambda: "")
    _gira(n, adesso=datetime.now() + timedelta(hours=24))                               # la notte dopo: i dovuti non aspettano il mercoledì
    assert ("rebrain", True) in chiamate and ("palestra", True) in chiamate and fatti[1:] == ["casa", "sonno", "rebrain", "palestra", "wiki"]


def test_dopo_un_riavvio_riprende_dal_passo_rimasto_a_meta(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    n._notturno()
    notte._R.join(10)
    n._notturno()
    notte._R.join(10)
    p = _piano()
    p["passi"]["rebrain"] = {"stato": "in corso", "t0": time.time(), "tentativi": 1}     # il contenitore è stato riavviato mentre Rebrain lavorava
    notte.FILE_PIANO.write_text(json.dumps(p), encoding="utf-8")
    monkeypatch.setattr(notte, "_R", None)
    _gira(n)
    assert fatti == ["casa", "sonno", "rebrain", "palestra", "wiki"] and _piano()["passi"]["rebrain"]["tentativi"] == 2


def test_passo_non_riuscito_riprova_dopo_un_po_e_poi_resta_dovuto(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    monkeypatch.setattr(n, "_esegui", lambda nome, fine=0: (fatti.append(nome), ("incompleto", {"motivo": "il modello non rispondeva"}) if nome == "palestra" else ("fatto", {}))[1])
    _gira(n, 8)
    assert fatti.count("palestra") == 1 and "wiki" not in fatti                          # non riprova subito, e non salta avanti
    assert _piano()["passi"]["palestra"]["stato"] == "incompleto" and "riprovo Palestra" in _piano()["attesa"]
    for _ in range(3):
        p = _piano()
        p["passi"]["palestra"]["riprova"] = 0                                             # sono passati i dieci minuti
        notte.FILE_PIANO.write_text(json.dumps(p), encoding="utf-8")
        _gira(n, 3)
    p = _piano()
    assert fatti.count("palestra") == 3 and p["passi"]["palestra"]["stato"] == "rimandato" and p["passi"]["wiki"]["stato"] == "fatto"
    assert p["chiusa"] and p["domani"]["palestra"]["motivo"] == "il modello non rispondeva"


def test_non_comincia_cio_che_non_farebbe_in_tempo_a_finire(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch, minuti_fa=52, durata_ore=1)                # restano 8 minuti
    _gira(n)
    p = _piano()
    assert fatti == ["casa", "wiki"] and "non c'era più tempo" in p["passi"]["palestra"]["motivo"]   # solo ciò che ci sta (stime: casa 1, wiki 5)
    assert p["passi"]["sonno"]["stato"] == "rimandato" and set(p["domani"]) == {"rebrain", "palestra"}


def test_la_stima_impara_dalle_notti_prima():
    storia = [{"passi": {"palestra": {"stato": "fatto", "minuti": m}}} for m in (3, 4, 30, 3, 5)] + [{"passi": {"palestra": {"stato": "rimandato"}}}]
    assert notte._stima({"storia": storia}, "palestra") == 4 and notte._stima({}, "palestra") == notte.STIMA["palestra"]


def test_spento_o_non_serve_si_decide_subito_senza_partire(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    n.core.cfg["wiki"] = {"attiva": False}
    monkeypatch.setattr(notte, "serve", lambda core, lavoro, adesso=None, ogni_notte=False: (lavoro != "palestra", "niente è cambiato"))
    notte._scrivi({"sonno_ultimo": f"{datetime.now():%Y-%m-%d}"})
    _gira(n)
    p = _piano()
    assert fatti == ["casa", "rebrain"] and p["chiusa"] and p["domani"] == {}
    assert [p["passi"][x]["stato"] for x in ("sonno", "palestra", "wiki")] == ["saltato"] * 3 and p["passi"]["palestra"]["motivo"] == "niente è cambiato"


def test_prove_peggiorate_si_ricontrollano_una_volta_la_notte_dopo(tmp_path, monkeypatch):
    n, fatti = _notte(tmp_path, monkeypatch)
    esito = {"passate": 51, "totale": 53, "falliti": ["a", "b"], "peggiorate": ["a", "b"], "tornate": []}
    monkeypatch.setattr(n, "_esegui", lambda nome, fine=0: (fatti.append(nome), ("fatto", dict(esito) if nome == "palestra" else {}))[1])
    _gira(n)
    p = _piano()
    assert p["domani"]["palestra"]["forza"] and p["domani"]["palestra"]["prove"] == ["a", "b"] and p["storia"][-1]["palestra"]["peggiorate"] == ["a", "b"]
    righe, da_sapere = notte.giro_righe(True)
    assert da_sapere and any("2 prove che passavano ora falliscono" in r and "ciò che ho imparato stanotte" in r for r in righe)
    monkeypatch.setattr(notte, "serve", lambda core, lavoro, adesso=None, ogni_notte=False: (False, "niente è cambiato"))   # la notte dopo non servirebbe…
    esito.update(passate=52, falliti=["a"], peggiorate=["a"], confermate=["a"])
    fatti.clear()
    _gira(n, adesso=datetime.now() + timedelta(hours=24))
    p = _piano()
    assert "palestra" in fatti and "rebrain" not in fatti                                  # …ma il ricontrollo si fa lo stesso
    assert "palestra" not in p["domani"]                                                   # una volta sola: niente catene di ricontrolli


def test_confronto_tra_due_misure():
    prima = {"totale": 4, "ok_ids": ["a", "b", "c"], "falliti": [{"id": "d"}]}
    ora = {"totale": 4, "passate": 3, "ok_ids": ["a", "c", "d"], "falliti": [{"id": "b"}]}
    e = notte._confronto(ora, prima)
    assert e["peggiorate"] == ["b"] and e["tornate"] == ["d"] and e["falliti"] == ["b"]
    assert notte._confronto(ora, None)["peggiorate"] == [] and notte._confronto(ora, {**prima, "totale": 9})["peggiorate"] == []   # prove diverse: non si confronta


class _Lavoro:
    """Una Palestra finta: `avvia` aggiunge subito una corsa all'archivio."""
    th = None

    def __init__(self, archivio, corsa, ok=True):
        self.archivio, self.corsa, self.ok = archivio, corsa, ok

    def avvia(self, a_mano=True):
        if self.ok:
            self.archivio["corse"].append({**self.corsa, "t": int(time.time())})
        return {"ok": self.ok, "errore": "" if self.ok else "Nessun modello locale disponibile adesso."}


@pytest.mark.parametrize("completa", [True, False])
def test_palestra_a_meta_non_vale_come_fatta(tmp_path, monkeypatch, completa):
    from alisai import palestra
    core = _prepara(tmp_path, monkeypatch)
    monkeypatch.setattr(notte, "FILE_PIANO", tmp_path / "piano.json")
    archivio = {"regole": [], "proposte": [], "corse": [{"t": 1, "completa": True, "totale": 2, "ok_ids": ["a", "b"], "falliti": []}]}
    monkeypatch.setattr(palestra, "carica", lambda forza=False: archivio)
    monkeypatch.setattr(palestra, "get", lambda core: _Lavoro(archivio, {"completa": completa, "totale": 2, "passate": 1, "ok_ids": ["a"], "falliti": [{"id": "b"}]}))
    segnate = []
    monkeypatch.setattr(notte, "fatto", lambda core, lavoro: segnate.append(lavoro))
    n = object.__new__(notte.Notte)
    n.core = core
    stato, esito = n._esegui("palestra")
    if completa:
        assert stato == "fatto" and segnate == ["palestra"] and esito["peggiorate"] == ["b"]
    else:
        assert stato == "incompleto" and segnate == [] and "a metà" in esito["motivo"]    # prima un'interruzione la faceva saltare per una settimana
    monkeypatch.setattr(palestra, "get", lambda core: _Lavoro(archivio, {}, ok=False))
    stato, esito = n._esegui("palestra")
    assert stato == "incompleto" and "modello" in esito["motivo"]


def test_sonno_senza_modello_non_segna_la_giornata_come_studiata(tmp_path, monkeypatch):
    from alisai import mente
    n, _ = _notte(tmp_path, monkeypatch)
    n2 = object.__new__(notte.Notte)
    n2.core, studiato = n.core, []
    monkeypatch.setattr(n2, "_studia", lambda adesso: studiato.append(adesso))
    monkeypatch.setattr(mente, "_backend", lambda core, ruolo="mente": None)
    assert n2._esegui("sonno")[0] == "incompleto" and studiato == []
    monkeypatch.setattr(mente, "_backend", lambda core, ruolo="mente": object())
    assert n2._esegui("sonno")[0] == "fatto" and len(studiato) == 1


def test_un_solo_orologio():
    """Palestra, Rebrain e Wiki non hanno più un orologio notturno loro: decide solo il giro."""
    from alisai import palestra, rebrain, wiki
    assert not hasattr(palestra.Palestra, "_pianifica") and not hasattr(wiki.Wiki, "_pianifica") and not hasattr(rebrain.Rebrain, "_notte_ora")
