"""Collegamento con n8n: AlisAI lancia i flussi che hai scelto (Impostazioni → n8n), solo nella rete di casa."""
from __future__ import annotations

from alisai import n8n as ponte
from alisai.tools import REGISTRY, tool


@tool("Lancia un flusso di automazione n8n collegato (per nome) e riporta la risposta. Per 'avvia il flusso X', 'lancia la routine Y di n8n'. Chiede sempre conferma.",
      dangerous=True, nome="Nome del flusso (vedi elenco_flussi_n8n)", dati="Informazioni da passare al flusso (facoltativo, breve)")
def lancia_flusso_n8n(nome: str, dati: str = "") -> str:
    return ponte.lancia(REGISTRY.context["cfg"], nome, dati)


@tool("Elenca i flussi n8n che AlisAI può lanciare.")
def elenco_flussi_n8n() -> str:
    f = ponte.flussi(REGISTRY.context["cfg"])
    return ("Flussi n8n collegati: " + ", ".join(f)) if f else "Nessun flusso n8n collegato (si aggiungono in Impostazioni → n8n)."
