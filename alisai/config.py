"""Caricamento configurazione e percorsi."""
from pathlib import Path
import logging
import os

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("ALISAI_DATA", ROOT / "dati"))
SKILLS = ROOT / "skills"
PENDING = SKILLS / "in_attesa"

for d in (DATA, SKILLS, PENDING):
    d.mkdir(parents=True, exist_ok=True)

if load_dotenv:
    load_dotenv(ROOT / ".env")

if (ROOT / "python" / "python.exe").exists():   # versione portatile: nessuna cache fuori dalla cartella di AlisAI (modelli Whisper, embedding, temporanei)
    os.environ.setdefault("HF_HOME", str(DATA / "huggingface"))
    os.environ.setdefault("FASTEMBED_CACHE_PATH", str(DATA / "fastembed"))
    os.environ.setdefault("XDG_CACHE_HOME", str(DATA / "cache"))

import sys
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)   # avvisi per sviluppatori: non servono a chi usa AlisAI
try:
    sys.stderr.reconfigure(errors="replace")
except (AttributeError, ValueError):
    pass
_file = logging.FileHandler(DATA / "alisai.log", encoding="utf-8")
_file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))   # il file resta tecnico e completo
_schermo = logging.StreamHandler()
try:
    from alisai.console import formattatore
    _schermo.setFormatter(formattatore())   # la finestra nera è leggibile (vedi alisai/console.py)
except Exception:  # noqa: BLE001
    _schermo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[_file, _schermo])
for noisy in ("httpx", "httpx2", "httpcore", "huggingface_hub", "faster_whisper", "urllib3", "primp", "comtypes", "_comtypes_gen", "_CODE_CACHE"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


class Config(dict):
    """Dizionario con accesso a punti: cfg.get_path('voce.lingua')."""

    def get_path(self, path, default=None):
        node = self
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node


def _merge(a: dict, b: dict) -> dict:
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v
    return a


def load_config() -> Config:
    with open(os.environ.get("ALISAI_CONFIG", ROOT / "config.yaml"), encoding="utf-8") as f:
        cfg = Config(yaml.safe_load(f) or {})
    ov = DATA / "config_utente.yaml"   # scelte fatte con la procedura guidata (versione standalone)
    if ov.exists():
        _merge(cfg, yaml.safe_load(ov.read_text(encoding="utf-8")) or {})
    if str(cfg.get("personalita", "")).strip().lower() == "stark":   # vecchio nome del carattere di base: migrazione dolce
        cfg["personalita"] = "brillante"
    return cfg


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p
