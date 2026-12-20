"""Risposta immediata: testo mentre viene scritto, prima frase già pronta, orecchio preparato in anticipo."""
import json
import threading
import types

from alisai import brain, core


class _Risposta:
    status_code = 200

    def __init__(self, pezzi):
        self.pezzi = pezzi

    def iter_lines(self):
        for p in self.pezzi:
            yield json.dumps({"message": p}).encode()
        yield json.dumps({"message": {}, "done": True}).encode()


def _chat(monkeypatch, pezzi):
    visti, ora = [], [1000.0]
    monkeypatch.setattr(brain.requests, "post", lambda *a, **k: _Risposta(pezzi))

    def avanti():
        ora[0] += 0.1
        return ora[0]
    monkeypatch.setattr(brain, "time", types.SimpleNamespace(time=avanti))
    o = brain.OllamaHTTP.__new__(brain.OllamaHTTP)
    o.url, o.model, o.label = "http://x", "m", "prova"
    r = o.chat({"model": "altro", "messages": []}, on_think=lambda t: None, on_testo=visti.append)
    return visti, r


def test_testo_in_diretta(monkeypatch):
    visti, r = _chat(monkeypatch, [{"content": "Ciao"}, {"content": " a te."}])
    assert visti == ["Ciao", "Ciao a te."] and r["message"]["content"] == "Ciao a te."


def test_niente_pensiero_ne_strumenti_nella_bozza(monkeypatch):
    visti, _ = _chat(monkeypatch, [{"content": "<think>segreto"}, {"content": "</think>Ecco."}])
    assert visti == ["Ecco."]
    visti, _ = _chat(monkeypatch, [{"tool_calls": [{"function": {"name": "x"}}]}, {"content": "Fatto."}])
    assert visti == []


def _nucleo(sintesi):
    n = core.AlisAICore.__new__(core.AlisAICore) if hasattr(core, "AlisAICore") else None
    if n is None:
        cls = next(v for v in vars(core).values() if isinstance(v, type) and hasattr(v, "_stream_tts"))
        n = cls.__new__(cls)
    n.brain = types.SimpleNamespace(_tl=threading.local())
    n.cfg = types.SimpleNamespace(get_path=lambda k, d=None: d)
    n.tts_b64 = lambda t, tono=None: sintesi.append((t, tono)) or "AUDIO:" + t
    return n


def _client(kind="web", ai=""):
    inviati = []
    return types.SimpleNamespace(kind=kind, ai=ai, send=inviati.append), inviati


def test_prima_frase_riusata():
    sintesi = []
    n = _nucleo(sintesi)
    c, inviati = _client()
    ant = n._anticipi(c, "r1", True)
    n.brain._tl.su_testo_app("Cia")
    n.brain._tl.su_frase_app("Ciao, oggi è una bella giornata.")
    assert ant["fine"].wait(2)
    n._stream_tts(c, "r1", "Ciao, oggi è una bella giornata. Usciamo? Dai, che c'è il sole e non fa freddo.", ant)
    assert inviati[0] == {"type": "bozza", "rid": "r1", "text": "Cia"}
    voce = [m for m in inviati if m["type"] == "audio_chunk"]
    assert [m["text"] for m in voce][0] == "Ciao, oggi è una bella giornata."
    assert voce[-1]["last"] and [t for t, _ in sintesi].count("Ciao, oggi è una bella giornata.") == 1


def test_prima_frase_scartata_se_la_risposta_cambia():
    sintesi = []
    n = _nucleo(sintesi)
    c, inviati = _client()
    ant = n._anticipi(c, "r1", True)
    n.brain._tl.su_frase_app("Ho spento tutto quanto in casa.")
    ant["fine"].wait(2)
    n._stream_tts(c, "r1", "Da qui non posso spegnere niente.", ant)
    assert [m["text"] for m in inviati] == ["Da qui non posso spegnere niente."]


def test_niente_anticipi_fuori_dall_app_o_con_un_altra_ia():
    for kind, ai in (("discord", ""), ("web", "altra_ia")):
        n = _nucleo([])
        assert n._anticipi(_client(kind, ai)[0], "r", True) is None and n.brain._tl.su_testo_app is None


def test_orecchio_solo_se_serve():
    n = _nucleo([])
    caricati = []
    fatto = threading.Event()
    v = types.SimpleNamespace(whisper=None, _big=lambda: (caricati.append(1), fatto.set()))
    n._voice = lambda: v
    n.pc_client = lambda: types.SimpleNamespace(stt=True)
    n.scalda_orecchio("prova")
    assert not fatto.wait(0.2)
    n.pc_client = lambda: None
    n.scalda_orecchio("prova")
    assert fatto.wait(2) and caricati == [1]


def _cervello(acceso=True, fisso="PERSONA\n\nREGOLE"):
    b = brain.Brain.__new__(brain.Brain)
    b.cfg = types.SimpleNamespace(get_path=lambda k, d=None: acceso if k == "cervello.contesto_in_coda" else d)
    b._tl = threading.local()
    b._tl.sys_fisso = fisso
    return b


def test_contesto_vicino_alla_domanda():
    msgs = [{"role": "system", "content": "PERSONA\n\nREGOLE\n\nADESSO: sabato"}, {"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "che ora è?"}]
    _cervello()._contesto_in_coda(msgs)
    assert msgs[0]["content"] == "PERSONA\n\nREGOLE"
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "system", "user"]
    assert "ADESSO: sabato" in msgs[3]["content"] and msgs[4]["content"] == "che ora è?"


def test_contesto_resta_in_testa_se_spento_o_se_le_istruzioni_sono_altre():
    for b, testo in ((_cervello(False), "PERSONA\n\nREGOLE\n\nx"), (_cervello(), "ALTRE ISTRUZIONI"), (_cervello(fisso=""), "PERSONA")):
        msgs = [{"role": "system", "content": testo}, {"role": "user", "content": "a"}]
        prima = [dict(m) for m in msgs]
        b._contesto_in_coda(msgs)
        assert msgs == prima
