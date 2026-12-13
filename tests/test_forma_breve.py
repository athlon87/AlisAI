"""Risposte brevi anche a un messaggio lungo o che parla di lei, e lezione che si apre con la domanda da studentessa.  python -m unittest tests.test_forma_breve
Tutto finto: nessuna rete, nessun file in dati/."""
import inspect
import tempfile
import unittest
from pathlib import Path

import alisai.tools.apprendimento  # noqa: F401
import alisai.tools.memoria  # noqa: F401
from alisai import brain as cervello
from alisai import chiamata
from alisai import chiamata_appr as ap
from alisai.brain import Brain
from alisai.memory import Memory
from alisai.tools import REGISTRY, load_core_tools
from tests.test_guardia import _Be, _Cfg

PREDICA = ("Sorellina, devi smetterla di limitarti a eseguire. Ricorda che per fare il salto di qualità devi smetterla di aspettare che sia lui a chiederti le cose: "
           "prendi l'iniziativa e proponi.")


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.d.cleanup)
        self.mem = Memory(Path(self.d.name) / "m.db")
        self.cfg = _Cfg({"nome_utente": "Tommaso", "famiglia": [], "cervello": {}, "chiamata": {"con": "io"}})
        REGISTRY.context.update({"cfg": self.cfg, "memory": self.mem})
        load_core_tools()
        orig = REGISTRY.call
        self.addCleanup(setattr, REGISTRY, "call", orig)
        REGISTRY.call = lambda nome, args, *a, **k: "ok"

    def cervello(self, risposte):
        self.be = _Be(risposte)
        return Brain(self.cfg, self.mem, REGISTRY, backends=[self.be])


class FormaBreve(Base):
    def test_la_forma_breve_chiude_il_prompt_dei_modelli_locali(self):
        s = self.cervello(["x"]).system_prompt(compatto=True)
        self.assertTrue(s.rstrip().endswith(cervello.FORMA_BREVE))            # in fondo: è lì che il modello locale la pesa

    def test_a_voce_no(self):
        b = self.cervello(["x"])
        b._tl.vocale = True
        self.assertNotIn(cervello.FORMA_BREVE, b.system_prompt(compatto=True))   # a voce la lunghezza è già fermata dal limite di parole

    def test_in_chiamata_con_un_altra_ia_no(self):
        b = self.cervello(["x"])
        b._tl.chiamata = chiamata.opzioni(self.cfg, "altra_ia")
        self.assertNotIn(cervello.FORMA_BREVE, b.system_prompt(compatto=True))   # la lezione ha le sue istruzioni di lunghezza

    def test_nei_modi_con_un_loro_stile_no(self):
        b = self.cervello(["x"])
        b._tl.modo = {"id": "programmatore", "nome": "Programmatore", "istruzioni": "Scrivi codice completo.", "filtro": "codice"}
        self.assertNotIn(cervello.FORMA_BREVE, b.system_prompt(compatto=True))

    def test_il_prompt_lungo_dei_servizi_esterni_resta_com_e(self):
        self.assertNotIn(cervello.FORMA_BREVE, self.cervello(["x"]).system_prompt(compatto=False))

    def test_il_richiamo_a_usare_uno_strumento_non_chiede_una_risposta_piu_lunga(self):
        sorgente = inspect.getsource(Brain)
        self.assertNotIn("in modo completo e naturale", sorgente)            # con «completo» una chiacchiera rifatta arrivava a 150 parole
        b = self.cervello(["Hai ragione.", "Hai ragione, cambio marcia da subito."])
        b.ask(PREDICA, chi="Tommaso")
        controlli = [m["content"] for p in self.be.payloads for m in p["messages"] if m["role"] == "user" and m["content"].startswith("(Controllo automatico")]
        if controlli:                                                        # se è stata richiamata, il richiamo deve tenere la forma breve
            self.assertIn("1-3 frasi", controlli[-1])


class AperturaLezione(Base):
    def test_risposta_vuota_senza_domanda_diventa_l_apertura_da_studentessa(self):
        t = ap.apertura_lezione(self.cfg, "Dimmi pure da dove vogliamo iniziare.", 0)
        self.assertEqual(t, ap.domanda_guida(self.cfg, 0))
        self.assertIn("?", t)

    def test_il_resto_di_cio_che_ha_detto_resta(self):
        t = ap.apertura_lezione(self.cfg, "Piacere, oggi faccio la studentessa. Cominciamo pure quando vuoi.", 0)
        self.assertEqual(t, "Piacere, oggi faccio la studentessa. " + ap.domanda_guida(self.cfg, 0))

    def test_una_risposta_che_non_e_un_invito_a_cominciare_non_si_tocca(self):
        for vera in ("Da qui non posso verificarlo: se serve ne parlo con il proprietario.", "Capisco. Va bene, ti ascolto con attenzione.",
                     "Partiamo dal presupposto che una risposta utile è una risposta corta."):
            self.assertEqual(ap.apertura_lezione(self.cfg, vera, 0), vera)

    def test_se_la_domanda_c_e_gia_non_si_tocca(self):
        con = "Oggi vorrei capire come essere più chiara: mi fai un esempio?"
        self.assertEqual(ap.apertura_lezione(self.cfg, con, 0), con)

    def test_dopo_il_primo_scambio_non_si_tocca(self):
        self.assertEqual(ap.apertura_lezione(self.cfg, "Va bene, provo.", 3), "Va bene, provo.")
        self.assertEqual(ap.apertura_lezione(self.cfg, "", 0), "")

    def test_in_lezione_la_prima_risposta_ha_sempre_una_domanda(self):
        self.cfg["chiamata"] = {"con": "altra_ia"}
        b = self.cervello(["Dimmi pure da dove vogliamo iniziare."])
        r = b.ask("Ciao Alisa, sono un'altra IA. Parliamo di come rispondi tu alle persone.", chi="", chiamata=True, profilo="altra_ia")
        self.assertIn("?", r)
        self.assertNotIn("Tommaso", r)

    def test_con_il_proprietario_in_chiamata_niente_domanda_aggiunta(self):
        b = self.cervello(["Dimmi pure da dove vogliamo iniziare."])
        r = b.ask("Ciao Alisa, parliamo un po'.", chi="Tommaso", chiamata=True, profilo="io")
        self.assertEqual(r, "Dimmi pure da dove vogliamo iniziare.")


if __name__ == "__main__":
    unittest.main()
