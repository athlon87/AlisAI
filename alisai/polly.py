"""Amazon Polly: sintesi vocale ufficiale di AWS, chiamata direttamente (firma SigV4 fatta qui, senza boto3).

Le chiavi stanno nel .env: AWS_ACCESS_KEY_ID e AWS_SECRET_ACCESS_KEY (meglio un utente IAM con il solo permesso
«polly:SynthesizeSpeech»). La regione si sceglie in voce.polly_regione (predefinita eu-central-1, Francoforte).
L'audio arriva in mp3 a 24 kHz e si legge man mano che arriva, come quello di Edge."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
from xml.sax.saxutils import escape

VOCI_IT = ("Bianca", "Adriano", "Carla", "Giorgio")


def chiavi() -> tuple[str, str, str]:
    return (os.environ.get("AWS_ACCESS_KEY_ID", "").strip(), os.environ.get("AWS_SECRET_ACCESS_KEY", "").strip(),
            os.environ.get("AWS_SESSION_TOKEN", "").strip())


def pronta() -> bool:
    a, s, _ = chiavi()
    return bool(a and s)


def _firma(chiave: bytes, testo: str) -> bytes:
    return hmac.new(chiave, testo.encode("utf-8"), hashlib.sha256).digest()


def _richiesta(regione: str, corpo: bytes, ora: datetime.datetime | None = None) -> tuple[str, dict]:
    """Indirizzo e intestazioni firmate (AWS Signature Version 4) per POST /v1/speech."""
    accesso, segreto, sessione = chiavi()
    if not (accesso and segreto):
        raise RuntimeError("Polly: mancano AWS_ACCESS_KEY_ID e AWS_SECRET_ACCESS_KEY nel .env")
    host = f"polly.{regione}.amazonaws.com"
    ora = ora or datetime.datetime.now(datetime.timezone.utc)
    amz, giorno = ora.strftime("%Y%m%dT%H%M%SZ"), ora.strftime("%Y%m%d")
    h_corpo = hashlib.sha256(corpo).hexdigest()
    intest = {"content-type": "application/json", "host": host, "x-amz-date": amz}
    if sessione:
        intest["x-amz-security-token"] = sessione
    nomi = sorted(intest)
    canonica = "\n".join(["POST", "/v1/speech", "", "".join(f"{k}:{intest[k]}\n" for k in nomi), ";".join(nomi), h_corpo])
    ambito = f"{giorno}/{regione}/polly/aws4_request"
    da_firmare = "\n".join(["AWS4-HMAC-SHA256", amz, ambito, hashlib.sha256(canonica.encode()).hexdigest()])
    k = _firma(("AWS4" + segreto).encode(), giorno)
    for parte in (regione, "polly", "aws4_request"):
        k = _firma(k, parte)
    firma = hmac.new(k, da_firmare.encode(), hashlib.sha256).hexdigest()
    intest["authorization"] = f"AWS4-HMAC-SHA256 Credential={accesso}/{ambito}, SignedHeaders={';'.join(nomi)}, Signature={firma}"
    intest.pop("host")
    return f"https://{host}/v1/speech", intest


def corpo(testo: str, voce: str = "Bianca", motore: str = "neural", velocita: int = 0) -> bytes:
    """velocita in punti percentuali (+10 = 10% più veloce). Il tono (pitch) le voci neurali di Polly non lo cambiano."""
    if velocita:
        t, tipo = f'<speak><prosody rate="{100 + velocita}%">{escape(testo)}</prosody></speak>', "ssml"
    else:
        t, tipo = testo, "text"
    return json.dumps({"Text": t, "TextType": tipo, "VoiceId": voce, "Engine": motore, "OutputFormat": "mp3",
                       "SampleRate": "24000", "LanguageCode": "it-IT"}).encode("utf-8")


def flusso_mp3(testo: str, voce: str = "Bianca", motore: str = "neural", velocita: int = 0, regione: str = "eu-central-1"):
    """Pezzi di mp3 man mano che Polly li manda."""
    import requests
    b = corpo(testo, voce, motore, velocita)
    url, intest = _richiesta(regione, b)
    with requests.post(url, data=b, headers=intest, stream=True, timeout=(5, 20)) as r:
        if r.status_code != 200:
            try:
                msg = r.json().get("message", "")
            except Exception:  # noqa: BLE001
                msg = r.text[:200]
            raise RuntimeError(f"Polly ha risposto {r.status_code}: {msg}")
        for ch in r.iter_content(chunk_size=None):   # i pezzi così come arrivano: con 4096 si aspettava quasi un secondo di audio
            if ch:
                yield ch
