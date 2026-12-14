"""Lavori notturni «solo se servono»: Palestra e Rebrain partono il mercoledì e solo con qualcosa di nuovo; il motivo del salto va nel rapporto."""
import time
from datetime import datetime

from alisai import notte, palestra, rebrain
from alisai.memory import Memory

PAROLE = "gatto tavolo montagna chitarra finestra biscotto treno lampada giardino orologio valigia pioggia zaino fiume cuscino bottiglia sentiero candela ponte quaderno mela stivale tamburo nuvola forchetta lucchetto ombrello pietra sciarpa telefono martello".split()

MER, GIO = datetime(2026, 12, 9, 3, 0), datetime(2026, 12, 10, 3, 0)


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
        self.memory, self.cfg = mem, _Cfg()
        self.server_ollama = type("B", (), {"model": "modello-a"})()


def _prepara(tmp_path, monkeypatch, sessioni=()):
    monkeypatch.setattr(notte, "FILE_SERVE", tmp_path / "notte_serve.json")
    monkeypatch.setattr(notte, "FILE_PIANO", tmp_path / "notte_piano.json")
    monkeypatch.setattr(notte, "DATA", tmp_path)
    monkeypatch.setattr(palestra, "carica", lambda forza=False: {"regole": [], "corse": [], "proposte": []})
    monkeypatch.setattr(palestra, "tutti_i_casi", lambda: [1, 2, 3])
    monkeypatch.setattr(rebrain, "get", lambda core: type("R", (), {"d": {"sessioni": list(sessioni)}})())
    return _Core(Memory(tmp_path / "memoria.db"))


def test_palestra_solo_se_cambia_e_di_mercoledi(tmp_path, monkeypatch):
    core = _prepara(tmp_path, monkeypatch)
    assert notte.serve(core, "palestra", GIO)[0] is False            # mai misurata: aspetta mercoledì
    assert notte.serve(core, "palestra", MER)[0] is True
    notte.fatto(core, "palestra")
    si, motivo = notte.serve(core, "palestra", MER)                  # stessa situazione: inutile rifarla
    assert si is False and "niente è cambiato" in motivo
    core.memory.add_fact("Rispondi sempre in breve", tipo="regola")
    assert notte.serve(core, "palestra", GIO) == (False, "qualcosa è cambiato, aspetto la notte di mercoledì")
    assert notte.serve(core, "palestra", MER)[0] is True
    core.server_ollama.model = "modello-b"                           # modello nuovo: subito, qualunque notte
    assert notte.serve(core, "palestra", GIO)[0] is True


def test_rebrain_poco_di_nuovo_mercoledi_e_valvola(tmp_path, monkeypatch):
    core = _prepara(tmp_path, monkeypatch, [{"inizio": time.time() - 3600}])
    si, motivo = notte.serve(core, "rebrain", MER)
    assert si is False and "poco di nuovo" in motivo
    for i in range(6):
        core.memory.add_fact(f"{PAROLE[i]} {PAROLE[i + 1]} {PAROLE[i + 2]}".upper(), tipo="fatto")
    assert notte.serve(core, "rebrain", GIO)[0] is False             # abbastanza, ma non è mercoledì
    assert notte.serve(core, "rebrain", MER)[0] is True
    for i in range(25):
        core.memory.add_fact(f"{PAROLE[i + 6]} {i * 104729}", tipo="fatto")
    assert notte.serve(core, "rebrain", GIO)[0] is True              # si è accumulato molto: stanotte


def test_rapporto_dice_cosa_ha_saltato_e_interruttore(tmp_path, monkeypatch):
    core = _prepara(tmp_path, monkeypatch, [{"inizio": time.time() - 3600}])
    notte.serve(core, "rebrain", datetime.now())
    assert notte.saltati() and notte.saltati()[0].startswith("Rebrain: poco di nuovo")
    core.cfg["notte"] = {"solo_se_serve": False}                     # spento: tutto ogni notte, come prima
    assert notte.serve(core, "rebrain", GIO) == (True, "") and notte.serve(core, "palestra", GIO) == (True, "")
    core.cfg["notte"] = {"giorno_pesante": -1}                       # ogni notte, ma sempre solo se serve
    assert notte.serve(core, "palestra", GIO)[0] is True and notte.serve(core, "rebrain", GIO)[0] is False


def test_giro_a_comando_parte_solo_se_libera_e_scrive_l_esito(tmp_path, monkeypatch):
    import json
    core = _prepara(tmp_path, monkeypatch)
    for nome in ("FILE", "FILE_ADESSO", "FILE_GIRO"):
        monkeypatch.setattr(notte, nome, tmp_path / (nome.lower() + ".json"))
    monkeypatch.setattr(notte, "_G", None)
    n = object.__new__(notte.Notte)
    n.core, studiato = core, []
    monkeypatch.setattr(n, "_studia", lambda adesso: studiato.append(adesso))
    from alisai import mente
    monkeypatch.setattr(mente, "_backend", lambda core, ruolo="mente": object())
    n._a_comando()                                                    # nessuna richiesta: non fa niente
    assert not notte.FILE_GIRO.exists()
    notte.FILE_ADESSO.write_text('{"lavori": ["sonno", "altro"]}', encoding="utf-8")
    monkeypatch.setattr(notte, "occupata", lambda core: "palestra")
    n._a_comando()                                                    # un lavoro sta girando: aspetta, la richiesta resta
    assert json.loads(notte.FILE_GIRO.read_text(encoding="utf-8"))["stato"] == "in attesa" and notte.FILE_ADESSO.exists()
    monkeypatch.setattr(notte, "occupata", lambda core: "")
    n._a_comando()
    notte._G.join(10)
    st = json.loads(notte.FILE_GIRO.read_text(encoding="utf-8"))
    assert st["stato"] == "finito" and st["lavori"] == ["sonno"] and len(studiato) == 1 and not notte.FILE_ADESSO.exists()
