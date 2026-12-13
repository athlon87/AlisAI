"""Servizi IA esterni (facoltativi) oltre a Claude: ChatGPT, Gemini, Groq, OpenRouter e qualsiasi servizio compatibile OpenAI.

Tutti usano lo stesso formato ("chat completions" con strumenti). La chiave sta nel file .env come CLOUD_API_KEY."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile

import requests

log = logging.getLogger("cloud")

PROVIDERS: dict[str, dict] = {
    "claude": {"nome": "Claude (Anthropic)", "base": "", "gratis": False,
               "nota": "Il più bravo con gli strumenti; a pagamento (crediti API)."},
    "openai": {"nome": "ChatGPT (OpenAI)", "base": "https://api.openai.com/v1", "gratis": False, "env": "OPENAI_API_KEY",
               "preferiti": ["gpt-4o-mini", "gpt-4.1-mini", "gpt-5-mini", "mini"], "solo": ["gpt", "o1", "o3", "o4"],
               "nota": "A pagamento (crediti API)."},
    "gemini": {"nome": "Gemini (Google)", "base": "https://generativelanguage.googleapis.com/v1beta/openai", "gratis": True, "env": "GEMINI_API_KEY",
               "preferiti": ["flash-lite", "flash"], "solo": ["gemini"], "togli": "models/",
               "nota": "Ha un livello gratuito con limiti, ma dal 2026 le regole per UE, Svizzera e Regno Unito lo restringono: "
                       "controlla le condizioni sul sito di Google. Nel livello gratuito Google può usare i testi per migliorare i suoi prodotti."},
    "groq": {"nome": "Groq (gratuito con limiti)", "base": "https://api.groq.com/openai/v1", "gratis": True, "env": "GROQ_API_KEY",
             "preferiti": ["llama-3.3-70b", "llama-3.1-70b", "llama", "gpt-oss"],
             "nota": "Piano gratuito senza carta, con limiti di richieste al minuto e al giorno (che possono cambiare)."},
    "openrouter": {"nome": "OpenRouter (modelli gratuiti)", "base": "https://openrouter.ai/api/v1", "gratis": True, "env": "OPENROUTER_API_KEY",
                   "preferiti": ["llama-3.3-70b", "llama", "gemini", "qwen"], "solo_gratis": True,
                   "nota": "Elenco di modelli con la sigla :free, con limiti giornalieri bassi finché non ricarichi credito."},
    "hermes": {"nome": "Hermes Agent (server di casa)", "base": "http://127.0.0.1:8642/v1", "gratis": True, "env": "HERMES_API_KEY",
               "no_tools": True, "dedicato": True,   # servizio a parte (/hermes, «chiedi a Hermes»): non compare nel menu «Servizio esterno»
               "nota": "Un secondo agente, isolato, che gira sul tuo server Unraid e risponde solo dentro la rete di casa: mai su Internet. "
                       "Non ha accesso a casa, PC o ai dati di Alisa, quindi qui gli arriva solo la domanda, senza strumenti né azioni. "
                       "Il costo dipende dal modello scelto dentro Hermes stesso (configurabile lì): di norma un modello gratuito. "
                       "Chiave da copiare da API_SERVER_KEY nel .env di Hermes (va abilitato API_SERVER_ENABLED=true sul server)."},
    "mistral": {"nome": "Mistral (Francia)", "base": "https://api.mistral.ai/v1", "gratis": False, "env": "MISTRAL_API_KEY",
                "preferiti": ["mistral-small", "mistral-medium", "mistral-large"],
                "nota": "Azienda europea. A pagamento (crediti API), con un livello gratuito sperimentale."},
    "deepseek": {"nome": "DeepSeek (Cina)", "base": "https://api.deepseek.com/v1", "gratis": False, "env": "DEEPSEEK_API_KEY",
                 "preferiti": ["deepseek-chat"], "nota": "Molto economico, ma i server sono in Cina: usalo solo per domande non personali."},
    "xai": {"nome": "Grok (xAI)", "base": "https://api.x.ai/v1", "gratis": False, "env": "XAI_API_KEY",
            "preferiti": ["grok-4-fast", "grok-3-mini", "grok"], "nota": "A pagamento (crediti API)."},
    "together": {"nome": "Together AI", "base": "https://api.together.xyz/v1", "gratis": False, "env": "TOGETHER_API_KEY",
                 "preferiti": ["Llama-3.3-70B", "Qwen"], "nota": "Molti modelli aperti, a consumo."},
    "cerebras": {"nome": "Cerebras (gratuito con limiti)", "base": "https://api.cerebras.ai/v1", "gratis": True, "env": "CEREBRAS_API_KEY",
                 "preferiti": ["llama-3.3-70b", "gpt-oss", "llama"], "nota": "Velocissimo; piano gratuito con limiti che possono cambiare."},
    "fireworks": {"nome": "Fireworks AI", "base": "https://api.fireworks.ai/inference/v1", "gratis": False, "env": "FIREWORKS_API_KEY",
                  "preferiti": ["llama-v3p3-70b", "qwen"], "nota": "Modelli aperti a consumo."},
    "nvidia": {"nome": "NVIDIA NIM (crediti gratuiti)", "base": "https://integrate.api.nvidia.com/v1", "gratis": True, "env": "NVIDIA_API_KEY",
               "preferiti": ["llama-3.3-70b", "llama"], "nota": "Crediti iniziali gratuiti dal catalogo build.nvidia.com."},
    "sambanova": {"nome": "SambaNova (gratuito con limiti)", "base": "https://api.sambanova.ai/v1", "gratis": True, "env": "SAMBANOVA_API_KEY",
                  "preferiti": ["Llama-3.3-70B", "Meta-Llama"], "nota": "Piano gratuito con limiti."},
    "altro": {"nome": "Altro servizio compatibile OpenAI", "base": "", "gratis": False,
              "nota": "Per qualsiasi servizio con API compatibile OpenAI: indirizzo, chiave e modello."},
}


def chiave_propria(provider: str) -> str:
    """Solo la chiave del servizio stesso (es. GROQ_API_KEY), senza ripiegare su CLOUD_API_KEY (che è del servizio principale)."""
    env = PROVIDERS.get(provider, {}).get("env", "")
    return os.environ.get(env, "") if env else ""


def servizi_free() -> list[dict]:
    """Modalità FREE: i servizi gratuiti con la loro chiave già configurata (le uniche scelte possibili nel menu)."""
    return [{"id": k, "nome": v["nome"]} for k, v in PROVIDERS.items() if v.get("gratis") and chiave_propria(k)]


def chiave_per(provider: str) -> str:
    """Chiave API del servizio: quella propria (es. GROQ_API_KEY) se c'è, altrimenti CLOUD_API_KEY.
    Così si possono tenere più chiavi nel .env e cambiare servizio dalle Impostazioni senza riscriverle."""
    env = PROVIDERS.get(provider, {}).get("env", "")
    return (os.environ.get(env, "") if env else "") or os.environ.get("CLOUD_API_KEY", "")


# Programmi da riga di comando con login a abbonamento (come Claude Code): solo testo, senza strumenti.
# "{prompt}" viene sostituito dal testo; se manca, il testo va nello standard input. I comandi si possono cambiare
# in Impostazioni (cervello.cloud.comando). Verifica sempre i flag con «<programma> --help» e le condizioni d'uso del tuo piano.
CLI_PRESET: dict[str, dict] = {
    "gemini_cli": {"nome": "Gemini (abbonamento Google, programma «gemini»)", "exe": "gemini", "comando": "gemini -p {prompt}",
                   "nota": "Serve il login una tantum con il programma ufficiale Gemini CLI."},
    "codex_cli": {"nome": "ChatGPT (abbonamento, programma «codex»)", "exe": "codex", "comando": "codex exec {prompt}",
                  "nota": "Serve il login una tantum con il programma ufficiale Codex CLI (abbonamento ChatGPT)."},
    "antigravity_cli": {"nome": "Antigravity (programma «agy»)", "exe": "agy", "comando": "agy -p {prompt}",
                        "nota": "Flag da verificare con «agy --help»: se il tuo agy usa un'opzione diversa per la modalità non interattiva, "
                                "scrivila in «Comando personalizzato». Controlla che le condizioni d'uso consentano l'uso da script."},
    "cli_altro": {"nome": "Altro programma da riga di comando", "exe": "", "comando": "",
                  "nota": "Scrivi il comando completo in «Comando personalizzato», con {prompt} dove va il testo."},
}
CHIAVI_ESTRANEE = ("CLOUD_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                   "GROQ_API_KEY", "OPENROUTER_API_KEY", "MISTRAL_API_KEY", "DEEPSEEK_API_KEY", "XAI_API_KEY", "TOGETHER_API_KEY",
                   "CEREBRAS_API_KEY", "FIREWORKS_API_KEY", "NVIDIA_API_KEY", "SAMBANOVA_API_KEY",
                   "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN")


def base_url(provider: str, url: str = "") -> str:
    return (url or PROVIDERS.get(provider, {}).get("base", "")).rstrip("/")


def lista_modelli(provider: str, chiave: str, url: str = "") -> list[str]:
    """Modelli disponibili con quella chiave (serve anche a verificare che la chiave funzioni)."""
    if provider == "claude":
        r = requests.get("https://api.anthropic.com/v1/models", timeout=12,
                         headers={"x-api-key": chiave, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        return [m["id"] for m in r.json().get("data", [])]
    r = requests.get(base_url(provider, url) + "/models", headers={"Authorization": f"Bearer {chiave}"}, timeout=12)
    r.raise_for_status()
    p = PROVIDERS.get(provider, {})
    ids = []
    for m in r.json().get("data", []):
        i = m.get("id", "").replace(p.get("togli", ""), "", 1) if p.get("togli") else m.get("id", "")
        if p.get("solo_gratis") and not i.endswith(":free"):
            continue
        if p.get("solo") and not any(i.startswith(s) or s in i for s in p["solo"]):
            continue
        if any(x in i for x in ("embedding", "whisper", "tts", "audio", "image", "moderation", "guard", "vision-preview")):
            continue
        ids.append(i)
    return sorted(set(ids))


def consigliato(provider: str, modelli: list[str]) -> str:
    for pref in PROVIDERS.get(provider, {}).get("preferiti", []):
        for m in modelli:
            if pref in m:
                return m
    return modelli[0] if modelli else ""


class ExternoHTTP:
    """Un servizio IA esterno con API compatibile OpenAI."""

    def __init__(self, provider: str, modello: str, chiave: str, url: str = ""):
        self.provider, self.model, self.key = provider, modello, chiave
        self.base = base_url(provider, url)
        self.nome = PROVIDERS.get(provider, {}).get("nome", provider).split(" (")[0]

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """Una chiamata: ritorna il messaggio dell'assistente (content e tool_calls) o solleva ErroreCloud."""
        payload = {"model": self.model, "messages": messages, "temperature": 0.4}
        # servizi isolati (es. Hermes): niente strumenti di casa/PC/Alisa, solo la domanda
        if tools and not PROVIDERS.get(self.provider, {}).get("no_tools"):
            payload["tools"] = tools
        try:
            r = requests.post(self.base + "/chat/completions", json=payload, timeout=90,
                              headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        except requests.RequestException as e:
            raise ErroreCloud("Non riesco a collegarmi al servizio esterno: controlla la connessione.") from e
        if r.status_code in (401, 403):
            raise ErroreCloud("La chiave API del servizio esterno non è valida o non ha il permesso.")
        if r.status_code == 429:
            raise ErroreCloud("Il servizio esterno ha raggiunto il limite di richieste (piano gratuito?): riprova tra poco.")
        if r.status_code >= 400:
            log.error("cloud %s %s: %s", self.provider, r.status_code, r.text[:300])
            raise ErroreCloud(f"Errore dal servizio esterno ({r.status_code}).")
        d = r.json()
        self.ultimo_uso = d.get("usage") or {}
        return d["choices"][0]["message"]


class ErroreCloud(Exception):
    pass


class ClaudeAbbonamento:
    """Claude tramite il tuo abbonamento (Pro/Max) usando l'app ufficiale Claude Code, `claude -p`, SENZA chiave API.

    Regole (docs Anthropic, code.claude.com/docs/en/legal-and-compliance): solo uso personale di un utente, programma
    ufficiale non modificato, login fatto da te con `claude auth login` (qui non si leggono né salvano credenziali).
    Solo risposte di testo: nessuno strumento (`--tools ""`), nessun file, nessun MCP; foto non supportate."""

    def __init__(self, modello: str = "sonnet", cartella_dati: str = "", timeout: int = 180):
        self.model, self.timeout = modello or "sonnet", timeout
        self.nome = "Claude (abbonamento)"
        from alisai.config import DATA
        self.dati = str(cartella_dati or os.environ.get("ALISAI_DATA", "") or DATA)
        self.ultimo_uso: dict = {}

    def _exe(self) -> str | None:
        for p in (os.environ.get("CLAUDE_CLI", ""), shutil.which("claude") or "",
                  os.path.join(self.dati, "claude_cli", "bin", "claude"), os.path.join(self.dati, "claude_cli", "claude"),
                  os.path.join(self.dati, "claude_cli", ".local", "bin", "claude")):
            if p and os.path.isfile(p):
                return p
        return None

    def _env(self) -> dict:
        env = dict(os.environ)
        casa = os.path.join(self.dati, "claude_cli")
        if os.path.isdir(os.path.join(casa, ".local")):
            env["HOME"] = casa   # installazione ufficiale fatta con HOME nella cartella dei dati (sopravvive agli aggiornamenti del contenitore)
        # niente chiavi API: altrimenti il programma userebbe (e farebbe pagare) l'API invece dell'abbonamento
        for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY"):
            env.pop(k, None)
        if self.dati and not env.get("CLAUDE_CONFIG_DIR"):
            env["CLAUDE_CONFIG_DIR"] = os.path.join(self.dati, "claude_home")   # il login resta nei dati, sopravvive agli aggiornamenti
        return env

    @property
    def disponibile(self) -> bool:
        return self._exe() is not None

    def stato(self) -> str:
        """Frase di diagnosi per le Impostazioni: '' se tutto a posto."""
        exe = self._exe()
        if not exe:
            return "Claude Code non è installato (vedi server/CLAUDE_ABBONAMENTO.md)."
        try:
            r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, timeout=20, env=self._env(), cwd=tempfile.gettempdir())
        except (OSError, subprocess.TimeoutExpired):
            return "Claude Code non risponde."
        if r.returncode != 0:   # `claude auth status` esce con errore se non c'è un login
            return "Non hai ancora fatto il login: esegui «claude auth login» come spiegato in server/CLAUDE_ABBONAMENTO.md."
        return ""

    def chiedi(self, system: str, domanda: str) -> str:
        """Una risposta di testo o ErroreCloud con un messaggio chiaro."""
        exe = self._exe()
        if not exe:
            raise ErroreCloud("Claude con abbonamento non è installato su questo computer (vedi server/CLAUDE_ABBONAMENTO.md).")
        cmd = [exe, "-p", "--output-format", "json", "--model", self.model, "--tools", "", "--system-prompt", system,
               "--no-session-persistence", "--max-turns", "1", "--strict-mcp-config", "--disable-slash-commands"]
        try:
            with tempfile.TemporaryDirectory(prefix="alisai_cli_") as vuota:   # cartella vuota: niente CLAUDE.md né file del progetto
                r = subprocess.run(cmd, input=domanda, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=self.timeout, env=self._env(), cwd=vuota)
        except subprocess.TimeoutExpired as e:
            raise ErroreCloud("Claude (abbonamento) ci mette troppo a rispondere: riprova tra poco.") from e
        except OSError as e:
            raise ErroreCloud("Non riesco ad avviare Claude Code sul server.") from e
        bruto = (r.stdout or "").strip()
        try:
            d = json.loads(bruto.splitlines()[-1]) if bruto else {}
        except ValueError:
            d = {}
        testo = str(d.get("result") or "").strip()
        err = (testo + " " + (r.stderr or "")).lower()
        if d.get("is_error") or r.returncode != 0:
            log.error("claude -p rc=%s: %s | %s", r.returncode, testo[:200], (r.stderr or "")[:200])
            if any(x in err for x in ("limit", "quota", "rate_limit", "usage cap", "too many")):
                raise ErroreCloud("Hai finito i messaggi del tuo abbonamento Claude per ora (limite d'uso): si riazzerano da soli "
                                  "dopo qualche ora. Nel frattempo rispondo con il modello locale.")
            if any(x in err for x in ("login", "log in", "authenticat", "oauth", "not logged", "expired", "401")):
                raise ErroreCloud("Il login all'abbonamento Claude è scaduto o manca: va rifatto con «claude auth login» "
                                  "(istruzioni in server/CLAUDE_ABBONAMENTO.md).")
            raise ErroreCloud("Claude (abbonamento) ha dato un errore: riprova tra poco.")
        if not testo:
            raise ErroreCloud("Claude (abbonamento) non ha dato nessuna risposta.")
        u = d.get("usage") or {}
        self.ultimo_uso = {"prompt_tokens": u.get("input_tokens", 0), "completion_tokens": u.get("output_tokens", 0)}
        return testo


class CLIEsterna:
    """Un programma da riga di comando (Gemini CLI, Codex, Antigravity «agy», o uno a scelta) usato col tuo abbonamento.

    Stessa interfaccia di ClaudeAbbonamento: solo risposte di testo, nessuna chiave API passata al programma,
    cartella di lavoro vuota (niente file del progetto)."""

    def __init__(self, provider: str, comando: str = "", modello: str = "", timeout: int = 180):
        import shlex
        preset = CLI_PRESET.get(provider, {})
        self.provider = provider
        self.nome = str(preset.get("nome", provider)).split(" (")[0]
        self.model = modello or "predefinito"
        self.timeout = timeout
        self.comando = (comando or preset.get("comando", "")).strip()
        self.argv = shlex.split(self.comando, posix=(os.name != "nt")) if self.comando else []
        self.ultimo_uso: dict = {}

    def _exe(self) -> str | None:
        return shutil.which(self.argv[0]) if self.argv else None

    @property
    def disponibile(self) -> bool:
        return self._exe() is not None

    def stato(self) -> str:
        if not self.argv:
            return "Nessun comando impostato: scrivilo in «Comando personalizzato»."
        if not self._exe():
            return f"Il programma «{self.argv[0]}» non è installato (o non è nel PATH) su questo computer."
        return ""

    def _env(self) -> dict:
        env = dict(os.environ)
        for k in CHIAVI_ESTRANEE:   # niente chiavi API: il programma deve usare il login dell'abbonamento
            env.pop(k, None)
        return env

    def chiedi(self, system: str, domanda: str) -> str:
        exe = self._exe()
        if not exe:
            raise ErroreCloud(self.stato() or "Programma non disponibile.")
        testo = (system.strip() + "\n\n" + domanda.strip()).strip()
        usa_arg = any("{prompt}" in a for a in self.argv)
        cmd = [exe] + [a.replace("{prompt}", testo) if usa_arg else a for a in self.argv[1:]]
        try:
            with tempfile.TemporaryDirectory(prefix="alisai_cli_") as vuota:
                r = subprocess.run(cmd, input=None if usa_arg else testo, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=self.timeout, env=self._env(), cwd=vuota)
        except subprocess.TimeoutExpired as e:
            raise ErroreCloud(f"{self.nome} ci mette troppo a rispondere: riprova tra poco.") from e
        except OSError as e:
            raise ErroreCloud(f"Non riesco ad avviare {self.nome} su questo computer.") from e
        out = (r.stdout or "").strip()
        err = ((r.stderr or "") + " " + out).lower()
        if r.returncode != 0 or not out:
            log.error("%s rc=%s: %s | %s", self.provider, r.returncode, out[:200], (r.stderr or "")[:200])
            if any(x in err for x in ("quota", "rate limit", "rate_limit", "usage limit", "limit reached", "too many", "429", "spend limit")):
                raise ErroreCloud(f"Hai finito i messaggi disponibili su {self.nome} per ora (limite d'uso del piano). "
                                  "Nel frattempo rispondo con il modello locale o con un altro servizio.")
            if any(x in err for x in ("login", "log in", "authenticat", "oauth", "not logged", "expired", "401", "unauthorized", "sign in")):
                raise ErroreCloud(f"Il login a {self.nome} manca o è scaduto: rifallo dal programma ufficiale.")
            raise ErroreCloud(f"{self.nome} non ha dato una risposta (errore del programma): controlla il comando in Impostazioni.")
        self.ultimo_uso = {"prompt_tokens": 0, "completion_tokens": 0}
        return out