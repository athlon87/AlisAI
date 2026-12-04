"""Registro degli strumenti (tool) che il cervello di AlisAI può usare.

Per aggiungere uno strumento basta decorare una funzione:

    from alisai.tools import tool

    @tool("Descrizione per il modello", nome_param="descrizione del parametro")
    def mio_strumento(nome_param: str, opzionale: int = 3) -> str:
        return "risultato"

I parametri senza valore predefinito sono obbligatori. I tipi vengono dedotti
dalle annotazioni (str, int, float, bool). Con dangerous=True AlisAI chiede
conferma prima di eseguirlo.
"""
from __future__ import annotations

import importlib
import importlib.util
import inspect
import json
import logging
import sys
import traceback
from dataclasses import dataclass, field
from typing import Callable

log = logging.getLogger("tools")

_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


@dataclass
class Tool:
    name: str
    description: str
    func: Callable
    schema: dict
    dangerous: bool = False
    local: bool = True       # disponibile anche al modello locale
    source: str = "core"


@dataclass
class Registry:
    tools: dict = field(default_factory=dict)
    confirm: Callable[[str], bool] = lambda prompt: False   # impostato dall'app
    context: dict = field(default_factory=dict)             # oggetti condivisi (memoria, cfg, app)

    def register(self, t: Tool):
        self.tools[t.name] = t

    def unregister_source(self, source: str):
        for name in [n for n, t in self.tools.items() if t.source == source]:
            del self.tools[name]

    # --- schemi per i due fornitori ---------------------------------------
    def anthropic_schema(self):
        return [{"name": t.name, "description": t.description, "input_schema": t.schema}
                for t in sorted(self.tools.values(), key=lambda t: t.name)]

    def ollama_schema(self):
        return [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                  "parameters": t.schema}}
                for t in sorted(self.tools.values(), key=lambda t: t.name) if t.local]

    # --- esecuzione --------------------------------------------------------
    def call(self, name: str, args: dict | str | None, confirmed: bool = False) -> tuple[str, bool]:
        """Esegue uno strumento. Ritorna (testo_risultato, is_error).
        confirmed=True salta la richiesta di conferma (già data altrove, es. sul server)."""
        t = self.tools.get(name)
        if not t:
            return f"Strumento '{name}' inesistente.", True
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except json.JSONDecodeError:
                return "Argomenti non validi (JSON non leggibile).", True
        args = args or {}
        params = inspect.signature(t.func).parameters
        if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):  # strumenti remoti (proxy)
            missing = [r for r in t.schema.get("required", []) if r not in args]
        else:
            args = {k: v for k, v in args.items() if k in params}
            missing = [p for p, v in params.items() if v.default is inspect.Parameter.empty and p not in args]
        if missing:
            return f"Mancano i parametri: {', '.join(missing)}", True
        if t.dangerous and not confirmed:
            pretty = ", ".join(f"{k}={v!r}" for k, v in args.items())
            msg = getattr(t.func, "conferma", None)   # frase di conferma più chiara, se lo strumento ne ha una
            if not self.confirm(msg() if callable(msg) else f"Vuoi che esegua «{t.name}» ({pretty})?"):
                return "L'utente NON ha confermato: azione annullata.", False
        try:
            log.info("tool %s %s", name, args)
            out = t.func(**args)
            if not isinstance(out, str):
                out = json.dumps(out, ensure_ascii=False, default=str)
            return out[:12000], False
        except Exception as e:  # noqa: BLE001
            log.error("tool %s fallito: %s", name, traceback.format_exc())
            return f"Errore: {e}", True


REGISTRY = Registry()


def tool(description: str, dangerous: bool = False, local: bool = True, **param_docs):
    """Decoratore che registra una funzione come strumento."""

    def deco(func):
        sig = inspect.signature(func)
        props, required = {}, []
        for pname, p in sig.parameters.items():
            ann = p.annotation if p.annotation is not inspect.Parameter.empty else str
            if isinstance(ann, str):  # annotazioni differite
                ann = {"str": str, "int": int, "float": float, "bool": bool,
                       "list": list, "dict": dict}.get(ann.split("|")[0].strip(), str)
            prop = {"type": _TYPES.get(ann, "string")}
            if prop["type"] == "array":
                prop["items"] = {"type": "string"}
            if pname in param_docs:
                prop["description"] = param_docs[pname]
            props[pname] = prop
            if p.default is inspect.Parameter.empty:
                required.append(pname)
        schema = {"type": "object", "properties": props, "required": required}
        source = getattr(sys.modules.get(func.__module__), "__alisai_source__", "core")
        REGISTRY.register(Tool(func.__name__, description, func, schema, dangerous, local, source))
        return func

    return deco


PC_MODULES = ("pc",)
SERVER_MODULES = ("web", "memoria", "casa", "apprendimento", "unraid", "rete", "archivio", "immich", "servizi", "tecnico", "n8n", "domotica", "toolkit", "sorgente", "autocoscienza", "wiki", "cervello", "attese", "costi")


def load_core_tools(modules=PC_MODULES + ("web", "memoria", "casa", "apprendimento")):
    for mod in modules:
        importlib.import_module(f"alisai.tools.{mod}")


def load_skills(folder) -> list[str]:
    """Carica (o ricarica) le skill approvate dalla cartella skills/."""
    loaded = []
    for path in sorted(folder.glob("*.py")):
        if path.name.startswith("_"):
            continue
        source = f"skill:{path.stem}"
        REGISTRY.unregister_source(source)
        try:
            spec = importlib.util.spec_from_file_location(f"alisai_skill_{path.stem}", path)
            mod = importlib.util.module_from_spec(spec)
            mod.__alisai_source__ = source
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            loaded.append(path.stem)
        except Exception:  # noqa: BLE001
            log.error("skill %s non caricata:\n%s", path.name, traceback.format_exc())
    return loaded
