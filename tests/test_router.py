"""Prove del Router con un finto Ollama locale: python -m pytest tests/test_router.py"""
import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from alisai import router


class Cfg(dict):
    def get_path(self, p, d=None):
        return self.get(p, d)


@pytest.fixture
def banco(tmp_path, monkeypatch):
    viste, stato = [], {"lento": False, "errore": None, "righe": None, "chiusa": threading.Event()}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            viste.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            if stato["errore"]:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(stato["errore"].encode())
                return
            self.send_response(200)
            self.end_headers()
            righe = stato["righe"] or [{"message": {"content": "Ciao"}}, {"message": {"content": " a te"}},
                                       {"message": {"content": ""}, "done": True, "done_reason": "stop", "prompt_eval_count": 12, "eval_count": 3}]
            try:
                for r in righe:
                    self.wfile.write((json.dumps(r) + "\n").encode())
                    self.wfile.flush()
                    if stato["lento"]:
                        for _ in range(100):
                            time.sleep(0.05)
                            self.wfile.write((json.dumps({"message": {"content": "x"}}) + "\n").encode())
                            self.wfile.flush()
            except OSError:
                stato["chiusa"].set()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    b = SimpleNamespace(url=f"http://127.0.0.1:{srv.server_port}", model="gemma:prova", num_ctx=12288,
                        opzioni_fisse=lambda: {"num_batch": 1024}, tieni_fisso=lambda: "24h")
    monkeypatch.setattr(router, "FILE", tmp_path / "router.json")
    for k, v in (("_dati", None), ("_turno", None), ("_in_corso", None), ("_riservato_fino", 0.0), ("_in_fila", 0)):
        monkeypatch.setattr(router, k, v)
    yield SimpleNamespace(core=SimpleNamespace(server_ollama=b, cfg=Cfg()), viste=viste, stato=stato, tmp=tmp_path)
    srv.shutdown()


D = {"model": "alisa", "messages": [{"role": "user", "content": "ciao"}]}


def test_chiavi_solo_impronta_su_disco(banco):
    r = router.crea_chiave("OpenCode")
    testo = router.FILE.read_text(encoding="utf-8")
    assert r["chiave"] not in testo and "impronta" not in json.dumps(router.elenco(banco.core))
    assert router.valida(r["chiave"])["nome"] == "OpenCode"
    assert router.valida("") is None and router.valida(r["chiave"] + "x") is None
    assert router.crea_chiave("  ")["ok"] is False
    assert router.togli_chiave(r["id"])["ok"] and router.valida(r["chiave"]) is None


def test_chiave_di_un_programma_sospesa_e_ripresa(banco):
    k = router.crea_chiave("Chat", "chat")["chiave"]
    router.di_programma("chat", False)
    assert router.valida(k) is None
    router.di_programma("chat", True)
    assert router.valida(k)


def test_impostazioni_sempre_quelle_di_alisa(banco):
    c = router.richiesta(banco.core, {**D, "options": {"num_ctx": 999}, "num_ctx": 999, "keep_alive": 0, "max_tokens": 10**9, "temperature": 0.2})
    assert c["options"]["num_ctx"] == 12288 and c["options"]["num_batch"] == 1024 and c["keep_alive"] == "24h"
    assert c["options"]["num_predict"] == 4096 and c["options"]["temperature"] == 0.2
    with pytest.raises(router.Errore) as e:
        router.richiesta(banco.core, {**D, "model": "altro:70b"})
    assert e.value.stato == 404


def test_messaggi_strumenti_e_immagini():
    m = router.messaggi([{"role": "developer", "content": "regole"}, {"role": "user", "content": [{"type": "text", "text": "guarda"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]},
                         {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "function": {"name": "leggi", "arguments": "{\"f\": 1}"}}]}, {"role": "tool", "tool_call_id": "c1", "content": "ok"}])
    assert m[0]["role"] == "system" and m[1]["images"] == ["AAAA"] and m[2]["tool_calls"][0]["function"]["arguments"] == {"f": 1} and m[3]["tool_name"] == "leggi"
    for cattivo in ("http://192.168.1.1/x.png", "file:///etc/passwd"):
        with pytest.raises(router.Errore):
            router.messaggi([{"role": "user", "content": [{"type": "image_url", "image_url": {"url": cattivo}}]}])


def test_risposta_intera_e_consumi(banco):
    v = router.valida(router.crea_chiave("a")["chiave"])
    r = asyncio.run(router.completa(banco.core, v, D))
    assert r["choices"][0]["message"]["content"] == "Ciao a te" and r["usage"]["total_tokens"] == 15 and r["choices"][0]["finish_reason"] == "stop"
    assert v["richieste"] == 1 and v["letti"] == 12 and router._in_corso is None


def test_risposta_a_pezzi_con_strumenti(banco):
    banco.stato["righe"] = [{"message": {"tool_calls": [{"function": {"name": "f", "arguments": {"a": 1}}}]}}, {"message": {}, "done": True, "eval_count": 2}]
    v = router.valida(router.crea_chiave("a")["chiave"])

    async def vai():
        return [x async for x in router.a_pezzi(banco.core, v, {**D, "stream": True, "stream_options": {"include_usage": True}})]
    righe = asyncio.run(vai())
    j = [json.loads(x[6:]) for x in righe[:-1]]
    assert righe[-1] == "data: [DONE]\n\n" and j[1]["choices"][0]["delta"]["tool_calls"][0]["function"]["arguments"] == '{"a": 1}'
    assert j[2]["choices"][0]["finish_reason"] == "tool_calls" and j[3]["usage"]["completion_tokens"] == 2


def test_alisa_ha_la_precedenza(banco):
    banco.stato["lento"] = True
    v = router.valida(router.crea_chiave("a")["chiave"])

    async def vai():
        t = asyncio.ensure_future(router.completa(banco.core, v, D))
        while not banco.viste:
            await asyncio.sleep(0.02)
        await asyncio.to_thread(router.cedi, 0.2)
        t0 = time.time()
        with pytest.raises(router.Errore) as e:
            await t
        assert e.value.stato == 503 and time.time() - t0 < 1
        banco.stato["lento"] = False   # poi il modello torna disponibile a tutti
        assert (await router.completa(banco.core, v, D))["choices"][0]["message"]["content"] == "Ciao a te"
    asyncio.run(vai())
    assert banco.stato["chiusa"].wait(3)   # il modello viene fermato davvero


def test_un_lavoro_alla_volta(banco):
    v = router.valida(router.crea_chiave("a")["chiave"])

    async def vai():
        return await asyncio.gather(*(router.completa(banco.core, v, D) for _ in range(5)))
    assert len(asyncio.run(vai())) == 5 and v["richieste"] == 5
    banco_fila = router.MAX_IN_FILA

    async def troppi():
        router._turno = asyncio.Lock()
        await router._turno.acquire()
        att = [asyncio.ensure_future(router.completa(banco.core, v, D)) for _ in range(banco_fila)]
        await asyncio.sleep(0.05)
        with pytest.raises(router.Errore) as e:
            await router.completa(banco.core, v, D)
        assert e.value.stato == 429
        router._turno.release()
        await asyncio.gather(*att)
    asyncio.run(troppi())


def test_testo_troppo_lungo_detto_chiaro(banco):
    banco.stato["errore"] = '{"error":"the input length exceeds the context length"}'
    v = router.valida(router.crea_chiave("a")["chiave"])
    with pytest.raises(router.Errore) as e:
        asyncio.run(router.completa(banco.core, v, D))
    assert e.value.stato == 400 and "12288" in e.value.testo


def test_mentre_alisa_risponde_il_router_aspetta(banco):
    banco.stato["lento"] = True
    v = router.valida(router.crea_chiave("a")["chiave"])
    via, fatto = threading.Event(), []

    class Cervello:
        _tl = SimpleNamespace()

        @router.con_precedenza
        def ask(self, testo):
            via.wait(5)
            return testo.upper()

    async def vai():
        t = asyncio.ensure_future(router.completa(banco.core, v, D))
        while not banco.viste:
            await asyncio.sleep(0.02)
        risposta = asyncio.ensure_future(asyncio.to_thread(Cervello().ask, "ciao"))
        with pytest.raises(router.Errore):   # chi stava usando il modello si ferma
            await t
        banco.stato["lento"] = False
        dopo = asyncio.ensure_future(router.completa(banco.core, v, D))
        await asyncio.sleep(0.5)
        fatto.append(len(banco.viste))       # chi arriva dopo aspetta senza toccare il modello
        via.set()
        assert await risposta == "CIAO"
        assert (await dopo)["choices"][0]["message"]["content"] == "Ciao a te"
    asyncio.run(vai())
    assert fatto == [1] and router._domande == 0

    class Fondo(Cervello):   # un lavoro di fondo non toglie il posto a nessuno
        _tl = SimpleNamespace(lavoro="notte")
    asyncio.run(_insieme(banco, v, Fondo()))


async def _insieme(banco, v, fondo):
    r, _ = await asyncio.gather(router.completa(banco.core, v, D), asyncio.to_thread(fondo.ask, "x"))
    assert r["choices"][0]["finish_reason"] == "stop"


def test_post_it_solo_testo_senza_strumenti(banco):
    assert asyncio.run(router.testo(banco.core, "riassumi", "spegni tutte le luci")) == "Ciao a te"
    v = banco.viste[0]
    assert "tools" not in v and "non eseguire" in v["messages"][0]["content"] and "spegni" in v["messages"][1]["content"]
    for azione, t in (("altro", "x"), ("riassumi", "  "), ("riassumi", "a" * 20000)):
        with pytest.raises(router.Errore):
            asyncio.run(router.testo(banco.core, azione, t))
