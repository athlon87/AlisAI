"""Prove della pagina Riservatezza, senza rete né server: python -m pytest tests/test_riservatezza.py"""
import json
import time
from types import SimpleNamespace

import pytest

from alisai import riservatezza as rs


class _Cfg(dict):
    def get_path(self, chiave, default=None):
        v = self
        for p in chiave.split("."):
            if not isinstance(v, dict) or p not in v:
                return default
            v = v[p]
        return v


def _core(cfg=None, **brain):
    b = dict(tutto_locale=False, claude_available=False, claude_policy="chiedi", free_disponibile=False,
             hermes_disponibile=False, cloud_nome="Claude")
    b.update(brain)
    return SimpleNamespace(cfg=_Cfg(cfg or {}), brain=SimpleNamespace(**b))


@pytest.fixture(autouse=True)
def _isolato(monkeypatch, tmp_path):
    """Niente account veri, niente registro vero, niente chiavi vere."""
    from alisai import accesso, polly, privacy, servizi, telegram
    monkeypatch.setattr(servizi, "FILE", tmp_path / "account.json")
    monkeypatch.setattr(privacy, "FILE", tmp_path / "uscite.jsonl")
    monkeypatch.setattr(telegram, "_token", lambda: "")
    monkeypatch.setattr(polly, "pronta", lambda: True)
    monkeypatch.setattr(accesso, "STATO", {"sistema": "nessuno", "attivo": False})
    monkeypatch.delenv("HA_TOKEN", raising=False)


def _via(d, vid):
    return next(v for v in d["vie"] if v["id"] == vid)


def test_forma_e_niente_segreti():
    d = rs.elenco(_core())
    assert {v["id"] for v in d["vie"]} == {v[0] for v in rs.VIE}
    assert all(v["stato"] in (rs.ESCE, rs.CHIEDE, rs.SPENTO) for v in d["vie"])
    assert all(v["a_chi"] and v["cosa"] for v in d["vie"])
    assert d["aperte"] == sum(1 for v in d["vie"] if v["stato"] == rs.ESCE)
    assert d["in_casa"] and d["gruppi"]


def test_ia_esterna_segue_l_uso():
    assert _via(rs.elenco(_core()), "esterno")["stato"] == rs.SPENTO                       # non configurata
    assert _via(rs.elenco(_core(claude_available=True)), "esterno")["stato"] == rs.CHIEDE   # chiede ogni volta
    assert _via(rs.elenco(_core(claude_available=True, claude_policy="auto")), "esterno")["stato"] == rs.ESCE
    assert _via(rs.elenco(_core(claude_available=True, claude_policy="off")), "esterno")["stato"] == rs.CHIEDE


def test_ia_esterna_dice_cosa_esce():
    c = _core({"cervello": {"claude_privacy": False}}, claude_available=True, claude_policy="auto")
    assert "ricordi" in _via(rs.elenco(c), "esterno")["cosa"]
    assert "nascosti" in _via(rs.elenco(_core(claude_available=True)), "esterno")["cosa"]


def test_tutto_locale_chiude_le_ia_ma_non_la_voce_online():
    c = _core({"voce": {"tts": "polly"}, "palestra": {"maestro_esterno": True}}, tutto_locale=True)
    d = rs.elenco(c)
    for vid in ("esterno", "free", "hermes", "maestro"):
        assert _via(d, vid)["stato"] == rs.SPENTO, vid
    voce = _via(d, "voce")
    assert voce["stato"] == rs.ESCE and "Tutto locale" in voce["nota"]
    assert _via(d, "ricerche")["stato"] == rs.ESCE


def test_voce():
    assert _via(rs.elenco(_core({"voce": {"tts": "kokoro"}})), "voce")["stato"] == rs.SPENTO
    edge = _via(rs.elenco(_core({"voce": {"tts": "edge"}})), "voce")
    assert edge["stato"] == rs.ESCE and "Microsoft" in edge["a_chi"]
    assert "Amazon" in _via(rs.elenco(_core({"voce": {"tts": "polly"}})), "voce")["a_chi"]


def test_voce_polly_senza_chiavi_passa_da_microsoft(monkeypatch):
    from alisai import polly
    monkeypatch.setattr(polly, "pronta", lambda: False)
    v = _via(rs.elenco(_core({"voce": {"tts": "polly"}})), "voce")
    assert v["stato"] == rs.ESCE and "Microsoft" in v["a_chi"]


def test_canali(monkeypatch):
    from alisai import telegram
    d = rs.elenco(_core())
    assert _via(d, "telegram")["stato"] == rs.SPENTO and _via(d, "discord")["stato"] == rs.SPENTO
    monkeypatch.setattr(telegram, "_token", lambda: "x")
    assert _via(rs.elenco(_core({"discord": {"attivo": True}})), "discord")["stato"] == rs.ESCE
    assert _via(rs.elenco(_core()), "telegram")["stato"] == rs.ESCE
    assert _via(rs.elenco(_core({"telegram": {"attivo": False}})), "telegram")["stato"] == rs.SPENTO


def test_posta_e_avvisi_solo_se_collegati(tmp_path):
    from alisai import servizi
    d = rs.elenco(_core())
    assert _via(d, "posta")["stato"] == rs.SPENTO and _via(d, "avvisi")["stato"] == rs.SPENTO
    servizi.FILE.write_text(json.dumps({"gmail:tizio": {"email": "x"}, "ntfy": {"argomento": "y"}}), encoding="utf-8")
    d = rs.elenco(_core())
    assert _via(d, "posta")["stato"] == rs.ESCE            # le sentinelle della posta sono accese di base
    assert _via(d, "avvisi")["stato"] == rs.CHIEDE and _via(d, "avvisi")["a_chi"] == "ntfy"
    spente = rs.elenco(_core({"sentinelle": {"attive": False}}))
    assert _via(spente, "posta")["stato"] == rs.CHIEDE and _via(spente, "meteo")["stato"] == rs.SPENTO


def test_segnalazioni_e_accesso(monkeypatch):
    from alisai import accesso
    d = rs.elenco(_core())
    assert _via(d, "segnalazioni")["stato"] == rs.SPENTO and _via(d, "aggiornamenti")["stato"] == rs.SPENTO
    assert _via(d, "accesso")["stato"] == rs.SPENTO
    c = _core({"segnala": {"url": "https://esempio.invalid", "consenso": "manuale"}})
    assert _via(rs.elenco(c), "segnalazioni")["stato"] == rs.CHIEDE and _via(rs.elenco(c), "aggiornamenti")["stato"] == rs.ESCE
    c = _core({"segnala": {"url": "https://esempio.invalid", "consenso": "auto"}})
    assert _via(rs.elenco(c), "segnalazioni")["stato"] == rs.ESCE
    monkeypatch.setattr(accesso, "STATO", {"sistema": "cloudflare", "attivo": True})
    assert _via(rs.elenco(_core()), "accesso")["a_chi"] == "Cloudflare"


def test_registro_conta_senza_testi(tmp_path):
    from alisai import privacy
    ora = time.time()
    righe = [{"t": ora, "dest": "Claude", "car": 10, "anteprima": "testo segreto", "oscurati": {"email": 2}, "nota": ""},
             {"t": ora, "dest": "Claude", "car": 5, "anteprima": "[bloccata]", "oscurati": {}, "nota": "non è uscito niente"},
             {"t": ora - 30 * 86400, "dest": "vecchia", "car": 1, "anteprima": "", "oscurati": {}, "nota": ""}]
    privacy.FILE.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in righe) + "\n", encoding="utf-8")
    reg = rs.elenco(_core())["registro"]
    assert reg["uscite"] == 1 and reg["verso"] == [{"a_chi": "Claude", "uscite": 1, "bloccate": 1, "nascosti": 2}]
    assert "testo segreto" not in json.dumps(reg, ensure_ascii=False)


def test_una_via_rotta_non_ferma_la_pagina(monkeypatch):
    def rotta(core):
        raise RuntimeError("x")
    monkeypatch.setattr(rs, "VIE", [("rotta", "Cervello", "?", "Rotta", rotta)] + rs.VIE[1:])
    d = rs.elenco(_core())
    assert _via(d, "rotta")["nota"].startswith("Non sono riuscita")
