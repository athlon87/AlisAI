"""Prove della Suite, senza server né Docker: python -m pytest tests/test_suite.py"""
import json
import re
import shlex

import pytest

from alisai import suite


@pytest.fixture
def finto(monkeypatch):
    """Un server finto: registra i comandi e risponde con i contenitori dati."""
    stato = {"contenitori": [], "comandi": [], "segreto": ""}

    def host(cmd, timeout=60):
        stato["comandi"].append(cmd)
        if "docker inspect --format" in cmd:
            return "\n".join(json.dumps(k) for k in stato["contenitori"])
        if cmd.startswith("ss "):
            return "0.0.0.0:8481 \n[::]:22 "
        if cmd.startswith("cat "):
            return stato["segreto"]
        if "MemAvailable" in cmd:
            return "6000\n300000"
        return "__ESITO_0" if "__ESITO_" in cmd else ""
    monkeypatch.setattr(suite, "host", host)
    monkeypatch.setattr(suite, "disponibile", lambda: True)
    monkeypatch.setattr(suite, "_prova", lambda ip, porta, via="/": {"finestra": porta == 8482, "accesso": False, "errore": ""})
    suite.STATO.clear()
    yield stato
    suite.STATO.clear()


def _k(nome, img="x", et=None, stato="running", porte=None, rete="bridge"):
    return {"nome": "/" + nome, "img": img, "et": et, "stato": stato, "porte": porte or {}, "rete": rete}


def test_catalogo_fissato_e_senza_doppioni():
    assert len({c["id"] for c in suite.CATALOGO}) == len({c["porta"] for c in suite.CATALOGO}) == len(suite.CATALOGO)
    for c in suite.CATALOGO:
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]) and re.fullmatch(r"[a-z]+", c["id"])


def test_contenitori_senza_privilegi():
    for c in suite.CATALOGO:
        a = shlex.split(suite.comando(c, 9000))
        assert f"{c['immagine']}@sha256:{c['sha256']}" in a
        assert "no-new-privileges" in a and "--memory" in a and "--pids-limit" in a
        assert not {"--privileged", "--pid", "--network", "--gpus", "--cap-add"} & set(a) and "docker.sock" not in " ".join(a)
        for i, x in enumerate(a):
            if x == "-v":
                assert a[i + 1].startswith(f"{suite.CARTELLA}/{c['id']}/")


def test_si_toccano_solo_i_contenitori_della_suite(finto):
    finto["contenitori"] = [_k("alisai-suite-pdf"), _k("immich_server", "immich-server:v3")]   # stesso nome, ma senza etichetta
    assert suite.esegui("pdf", "togli")["ok"] is False
    assert suite.esegui("immich_server", "togli")["ok"] is False
    assert suite.esegui("pdf; reboot", "installa")["ok"] is False
    assert suite.esegui("pdf", "cancella")["ok"] is False
    assert not any("docker rm" in c for c in finto["comandi"])


def test_togliere_non_cancella_i_dati(finto):
    suite._togli(suite._c("attivita"))
    assert any("docker rm -f alisai-suite-attivita" in c for c in finto["comandi"])
    assert not any(re.search(r"\brm -r|\brm -f /|-v\b.*docker rm|docker rm.*-v", c) for c in finto["comandi"])


def test_porta_occupata_si_prende_la_successiva(finto):
    finto["contenitori"] = [_k("altro", stato="exited", porte={"80/tcp": [{"HostIp": "", "HostPort": "8491"}]})]
    assert suite._porta_libera(8481) == 8501   # 8481 in ascolto, 8491 di un contenitore spento
    assert suite._porta_libera(8482) == 8482


def test_elenco_stato_e_programmi_presenti(finto):
    finto["contenitori"] = [
        _k("alisai-suite-lavagna", et="lavagna", porte={"80/tcp": [{"HostIp": "", "HostPort": "8482"}]}),
        _k("n8n", "docker.n8n.io/n8nio/n8n:2", porte={"5678/tcp": [{"HostIp": "0.0.0.0", "HostPort": "5679"}]}),
        _k("foto", "ghcr.io/immich-app/immich-server:v3", porte={"2283/tcp": [{"HostIp": "127.0.0.1", "HostPort": "2283"}]}),
        _k("cam", "x/frigate:stable", rete="host")]
    d = suite.elenco()
    lav = next(x for x in d["pacchetti"] if x["id"] == "lavagna")
    assert lav["finestra"] and not d["presenti"][0]["finestra"] and lav["installato"] and lav["acceso"] and lav["porta"] == 8482
    assert [(x["nome"], x["porta"]) for x in d["presenti"]] == [("n8n", 5679), ("Frigate", 5000)]   # quello aperto solo al server stesso non si mostra
    assert "sha256" not in json.dumps(d) and "segreto" not in json.dumps(d)


def test_frigate_dalla_porta_protetta(finto):
    su = lambda p: [{"HostIp": "0.0.0.0", "HostPort": str(p)}]  # noqa: E731
    finto["contenitori"] = [_k("cam", "x/frigate:stable", porte={"5000/tcp": su(5000), "8971/tcp": su(8971)})]
    x = suite.elenco()["presenti"][0]
    assert x["porta"] == 8971 and x["https"] and not x["finestra"]
    finto["contenitori"] = [_k("cam", "x/frigate:stable", porte={"5000/tcp": su(5000)})]
    x = suite.elenco()["presenti"][0]
    assert x["porta"] == 5000 and not x["https"]


PANNELLO = """
- Servizi:
    - Film (Jellyfin):
        href: http://100.80.1.2:8096
        description: Film e serie
        widget: {type: jellyfin, key: chiave-segretissima}
    - Motore:
        href: http://100.80.1.2:11434
    - Alisa:
        href: http://100.80.1.2:8765
    - Gruppo:
        - Immich di casa:
            href: http://100.80.1.2:2283
        - Con percorso:
            href: http://100.80.1.2:8085/remoto/
    - Sito pubblico:
        href: https://esempio.com/
    - Trucco:
        href: javascript:alert(1)
    - Con password:
        href: http://io:segreto@100.80.1.2:9000/
"""


def test_servizi_trovati_da_soli(finto, monkeypatch):
    su = lambda p: [{"HostIp": "", "HostPort": str(p)}]  # noqa: E731
    finto["contenitori"] = [
        _k("pannello", "ghcr.io/gethomepage/homepage:latest", porte={"3000/tcp": su(3010)}), _k("foto", "immich-server:v3", porte={"2283/tcp": su(2283)}),
        {**_k("jelly", "x/jellyfin", porte={"8096/tcp": su(8096)}), "web": "http://[IP]:[PORT:8096]/web"},
        {**_k("AdGuardHome", "x/adguard", rete="br0"), "web": "http://[IP]:[PORT:80]/", "ip": "192.168.9.9 "},
        {**_k("cattivo", "x/y", porte={"80/tcp": su(99)}), "web": "javascript:alert(1)"}]
    vecchio = suite.host
    monkeypatch.setattr(suite, "host", lambda cmd, t=60: PANNELLO if "services.yaml" in cmd else vecchio(cmd, t))
    t = suite._trovati(suite._contenitori())
    assert [(x["nome"], x["porta"]) for x in t] == [("Immich", 2283), ("Pannello di casa", 3010), ("Film (Jellyfin)", 8096), ("Con percorso", 8085), ("AdGuardHome", 80)]
    assert t[3]["url"].endswith("/remoto/") and t[4]["indirizzo"] == "192.168.9.9"
    assert "segret" not in json.dumps(t)


def test_poca_memoria_non_si_parte(finto, monkeypatch):
    monkeypatch.setattr(suite, "_libero", lambda: {"ram_mb": 1500, "disco_gb": 100})
    with pytest.raises(RuntimeError, match="poca memoria"):
        suite._controlla_ram(suite._c("pdf"))
    suite._controlla_ram(suite._c("utilita"))


def test_errore_dei_comandi_non_passa_per_riuscito(monkeypatch):
    monkeypatch.setattr(suite, "host", lambda cmd, t=60: "qualcosa è andato storto\n__ESITO_1")
    with pytest.raises(RuntimeError, match="storto"):
        suite._ok("docker start x")


def test_password_solo_a_chi_ne_ha_una(finto):
    finto["segreto"] = "PASSWORD=abcdefghijklmnopqrstuvwx\n"
    assert suite.password("codice") == {"ok": True, "password": "abcdefghijklmnopqrstuvwx"}
    assert suite.password("attivita")["ok"] is False and suite.password("pdf")["ok"] is False


def test_un_lavoro_alla_volta(finto):
    suite.STATO["pdf"] = {"fase": "scarico", "pct": 10}
    assert "in corso" in suite.esegui("lavagna", "installa")["errore"]


def test_chi_usa_il_modello_passa_dal_router():
    for c in suite.CATALOGO:
        a = " ".join(shlex.split(suite.comando(c, 9000)))
        assert "11434" not in a and ("/v1" in a) == bool(c.get("router"))
        assert "OPENAI_API_KEYS" not in a   # la chiave sta nel file, non nel comando


def test_finestra_solo_se_il_programma_lo_permette(monkeypatch):
    import contextlib
    from types import SimpleNamespace
    for intest, atteso in (({}, True), ({"X-Frame-Options": "SAMEORIGIN"}, False), ({"Content-Security-Policy": "default-src 'self'; frame-ancestors 'self'"}, False), ({"Content-Security-Policy": "default-src 'self'"}, True)):
        suite._finestre.clear()
        monkeypatch.setattr(suite.requests, "get", lambda *a, **k: contextlib.nullcontext(SimpleNamespace(headers=suite.requests.structures.CaseInsensitiveDict(intest), status_code=200)))
        assert suite._in_finestra("", 1) is atteso
    suite._finestre.clear()


def test_chat_documenti_dentro_il_contesto_e_csv_corretti():
    c = next(x for x in suite.CATALOGO if x["id"] == "chat")
    assert int(c["env"]["FULL_TEXT_THRESHOLD"]) <= 24000   # il modello regge 12288 token in tutto
    a = shlex.split(suite.comando(c, 9000))
    assert a[-3:-1] == ["bash", "-c"] and a[-1].endswith("exec bash start.sh") and "delimiter=" in a[-1]
    assert c["versione"] == "0.14.3"   # cambiando versione va rivista la correzione dei CSV (_CSV_GIUSTI)


def test_indirizzo_giusto_per_ogni_dispositivo(monkeypatch):
    monkeypatch.setattr(suite, "host", lambda cmd, t=60: "ip 192.168.9.2/24\nip 100.80.1.2/32\nip 172.17.0.1/16\nsu 192.168.9.2:5678\nsu 100.80.1.2%tailscale1:5678\nsu *:11080\nsu [::]:5000\nsu 127.0.0.1:9")
    a, b, c, d = {"indirizzo": "192.168.9.2", "porta": 5678}, {"indirizzo": "100.80.1.2", "porta": 11080}, {"indirizzo": "altro.ts.net", "porta": 1}, {"indirizzo": "", "porta": 8971, "libera": {"porta": 5000}}
    suite._situa([a, b, c, d])
    assert a["indirizzi"] == ["100.80.1.2", "192.168.9.2"] and b["indirizzi"] == ["*"] and "indirizzi" not in c
    assert d["libera"] == {"porta": 5000, "indirizzi": ["*"], "altri": ["100.80.1.2", "192.168.9.2"]}


def test_spento_chiave_e_accesso(monkeypatch):
    import contextlib
    from types import SimpleNamespace
    def risposta(codice, tipo="text/html", url="http://x/"):
        return lambda *a, **k: contextlib.nullcontext(SimpleNamespace(headers=suite.requests.structures.CaseInsensitiveDict({"Content-Type": tipo}), status_code=codice, url=url))
    def prova(get):
        suite._finestre.clear()
        monkeypatch.setattr(suite.requests, "get", get)
        return suite._prova("", 1)
    def cade(*a, **k):
        raise suite.requests.ConnectionError
    def lento(*a, **k):
        raise suite.requests.Timeout
    assert prova(cade)["errore"] == "spento" and prova(lento)["errore"] == ""
    assert prova(risposta(401, "application/json"))["errore"] == "chiave"
    d = prova(risposta(200, url="http://x/login.html"))
    assert d["accesso"] and d["finestra"] and not d["errore"]
    suite._finestre.clear()


def test_chi_rifiuta_i_nomi_si_apre_col_numero(monkeypatch):
    """Certi programmi rispondono solo all'indirizzo numerico e danno errore 400 se aperti col nome Tailscale."""
    class R:
        def __init__(s, codice): s.status_code, s.headers, s.url = codice, {}, ""
        def __enter__(s): return s
        def __exit__(s, *a): return False
    def get(url, headers=None, **k):
        return R(400 if headers and ":3010" in url else 200)
    monkeypatch.setattr(suite.requests, "get", get)
    suite._finestre.clear()
    assert suite._prova("100.64.0.1", 3010)["numero"] is True and suite._prova("100.64.0.1", 3010)["finestra"] is True
    assert not suite._prova("100.64.0.1", 3001).get("numero")
    suite._finestre.clear()
