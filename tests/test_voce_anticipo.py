"""La prima frase della risposta si prepara mentre il modello scrive, ma si usa solo se la risposta finita comincia uguale."""
import json
import threading
import time
import types

from alisai import brain, discordbot


class _Risposta:
    status_code = 200
    text = ""

    def __init__(self, pezzi):
        self.pezzi = pezzi

    def iter_lines(self):
        for i, p in enumerate(self.pezzi):
            yield json.dumps({"message": p, "done": i == len(self.pezzi) - 1}).encode()


def _chat(monkeypatch, pezzi):
    monkeypatch.setattr(brain.requests, "post", lambda *a, **k: _Risposta(pezzi))
    b = brain.OllamaHTTP.__new__(brain.OllamaHTTP)
    b.url, b.model, b._ok = "http://x", "m", (0, True)
    viste = []
    r = b.chat({"model": "altro", "messages": [{"role": "user", "content": "ciao"}]}, on_think=lambda t: None, on_frase=viste.append)
    return r, viste


def test_prima_frase_passata_una_volta(monkeypatch):
    r, viste = _chat(monkeypatch, [{"content": "Stasera la casa è tranquilla e io pure, "}, {"content": "si sta bene. E tu come"}, {"content": " stai? Racconta."}])
    assert viste == ["Stasera la casa è tranquilla e io pure, si sta bene."]
    assert r["message"]["content"].endswith("Racconta.")


def test_niente_frase_con_strumenti_o_risposta_corta(monkeypatch):
    _, viste = _chat(monkeypatch, [{"content": "Fatto."}])
    assert viste == []
    _, viste = _chat(monkeypatch, [{"tool_calls": [{"function": {"name": "x", "arguments": {}}}]},
                                   {"content": "Sto accendendo la luce del soggiorno adesso. Un attimo e ci siamo, promesso."}])
    assert viste == []


def _bot(anticipo):
    bot = discordbot.DiscordBot.__new__(discordbot.DiscordBot)
    bot._anticipo = anticipo
    return bot


def _voce(chiesti):
    def flusso(t, tono_da=None):
        chiesti.append(t)
        yield t.encode()
    return types.SimpleNamespace(flusso=flusso)


def _pronto(testo):
    fine = threading.Event()
    fine.set()
    return (testo, bytearray(b"PRONTA|"), fine, [], time.time())


def test_audio_pronto_usato_se_la_risposta_comincia_uguale():
    chiesti = []
    bot = _bot(_pronto("Stasera la casa è tranquilla."))
    buf, finito, errore = bot._scarica_voce(_voce(chiesti), "Stasera la casa è tranquilla. E tu come stai? Racconta un po'.")
    assert finito.wait(2) and not errore
    assert bytes(buf).startswith(b"PRONTA|") and chiesti == ["E tu come stai? Racconta un po'."]
    assert bot._anticipo is None


def test_audio_pronto_scartato_se_la_risposta_e_cambiata():
    chiesti = []
    bot = _bot(_pronto("Ho acceso la luce del soggiorno."))
    buf, finito, errore = bot._scarica_voce(_voce(chiesti), "Da qui non posso accendere la luce, mi dispiace davvero tanto.")
    assert finito.wait(2) and not errore
    assert b"PRONTA" not in bytes(buf) and chiesti == ["Da qui non posso accendere la luce, mi dispiace davvero tanto."]


def test_pezzi_per_la_voce_dell_app():
    from alisai.voice import pezzi_voce
    t = "Guarda: stasera la casa è tranquilla; io pure. E tu come stai? Racconta un po', che sono curiosa."
    p = pezzi_voce(t)
    assert p == ["Guarda: stasera la casa è tranquilla; io pure.", "E tu come stai? Racconta un po', che sono curiosa."]
    assert pezzi_voce("Ok. Fatto.") == ["Ok. Fatto."]
    lungo = " ".join(f"Questa è la frase numero {i} di una risposta lunga." for i in range(12))
    pz = pezzi_voce(lungo)
    assert " ".join(pz) == lungo and all(len(x) <= 240 for x in pz) and len(pz) < 12


def test_tono_unico_per_tutti_i_pezzi():
    from alisai import voice
    v = voice.Voice.__new__(voice.Voice)
    v.cfg = {"tono_auto": True, "velocita": 1.0}
    import threading
    v._tono_tl = threading.local()
    intera = "Mi dispiace tanto, tesoro. Domani andrà meglio."
    assert v._prosodia("Domani andrà meglio.") != v._prosodia(intera)
    v._tono_tl.da = intera
    assert v._prosodia("Domani andrà meglio.") == v._prosodia(intera)
