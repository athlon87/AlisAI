import datetime
import json

from alisai import polly
from alisai.discordbot import _prima_frase


def test_corpo_testo_semplice():
    d = json.loads(polly.corpo("Ciao a tutti"))
    assert d["TextType"] == "text" and d["VoiceId"] == "Bianca" and d["Engine"] == "neural" and d["SampleRate"] == "24000"


def test_corpo_velocita_in_ssml_con_escape():
    d = json.loads(polly.corpo("io & te <3", velocita=10))
    assert d["TextType"] == "ssml" and 'rate="110%"' in d["Text"] and "&amp;" in d["Text"] and "&lt;3" in d["Text"]


def test_firma_ha_la_forma_giusta(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIDPROVA")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "segretoprova")
    monkeypatch.delenv("AWS_SESSION_TOKEN", raising=False)
    ora = datetime.datetime(2026, 12, 8, 12, 0, 0, tzinfo=datetime.timezone.utc)
    url, h = polly._richiesta("eu-central-1", b"{}", ora)
    assert url == "https://polly.eu-central-1.amazonaws.com/v1/speech"
    assert h["x-amz-date"] == "20261208T120000Z"
    assert h["authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIDPROVA/20261208/eu-central-1/polly/aws4_request, "
                                         "SignedHeaders=content-type;host;x-amz-date, Signature=")
    # stessa richiesta, stessa firma; corpo diverso, firma diversa
    assert polly._richiesta("eu-central-1", b"{}", ora)[1]["authorization"] == h["authorization"]
    assert polly._richiesta("eu-central-1", b"{1}", ora)[1]["authorization"] != h["authorization"]


def test_senza_chiavi_non_pronta(monkeypatch):
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    assert not polly.pronta()


def test_prima_frase():
    t, c = _prima_frase("Sì, certo che ci sono. Stavo pensando a quello che hai detto prima sulla serata di ieri.")
    assert t == "Sì, certo che ci sono." and c.startswith("Stavo")
    assert _prima_frase("Ok.") == ("Ok.", "")
    assert _prima_frase("Va bene. Fatto.")[1] == ""
