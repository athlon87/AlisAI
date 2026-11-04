"""Toolkit IT per Alisa: può leggere e usare gli stessi strumenti del pannello (diagnostica, scansione della tua rete, utilità), il blocco note,
i collegamenti SSH e, sul PC, il terminale. Scansioni, SSH e comandi chiedono conferma; le scansioni restano nell'ambito dichiarato."""
from __future__ import annotations

import re
import subprocess
import sys

from alisai import toolkit as tk
from alisai import toolkit_extra as ex
from alisai.tools import REGISTRY, tool

SCANSIONI = {"scanrete", "scanporte", "nmap"}


@tool("Elenca gli strumenti del Toolkit IT (diagnostica di rete, scansione della tua rete, utilità come hash, JSON, regex, sottoreti…) con i parametri che accettano.")
def toolkit_elenco() -> str:
    righe = []
    for s in tk.catalogo():
        ps = ", ".join(f"{p['id']}" + (f" ({'|'.join(p['scelte'])})" if p.get("scelte") else "") for p in s["params"]) or "nessun parametro"
        righe.append(f"{s['id']}: {s['nome']} [{s['gruppo']}] — {s['desc']} Parametri: {ps}." + ("" if s["disponibile"] else " (non disponibile: manca nmap)"))
    return "\n".join(righe)


@tool("Esegue uno strumento del Toolkit IT e riporta il risultato (ping, traceroute, dns, porta, http, scanrete, scanporte, nmap, sottorete, hash, json, regex, jwt…). "
      "Usa toolkit_elenco per i nomi e i parametri. Le scansioni (scanrete, scanporte, nmap) chiedono conferma e funzionano solo sulle reti dell'utente.",
      strumento="Identificativo dello strumento (vedi toolkit_elenco)", parametri="Parametri come coppie nome=valore separate da ';', es. host=192.168.1.1;porte=22,80")
def toolkit_esegui(strumento: str, parametri: str = "") -> str:
    sid = (strumento or "").strip().lower()
    if sid not in {s["id"] for s in tk.catalogo()}:
        return "Strumento sconosciuto: chiedimi prima l'elenco degli strumenti del Toolkit."
    params = {}
    for voce in (parametri or "").split(";"):
        k, sep, v = voce.partition("=")
        if sep and k.strip():
            params[k.strip()] = v.strip()
    if sid in SCANSIONI and not REGISTRY.confirm(f"Vuoi che esegua «{sid}» ({', '.join(f'{k}={v}' for k, v in params.items()) or 'sulla tua rete'})? È una scansione della tua rete."):
        return "Scansione annullata."
    try:
        ok, testo = tk.esegui_sync(sid, params)
    except (ValueError, PermissionError) as e:
        return f"Non posso: {e}"
    return testo if ok else "Lo strumento ha dato un errore:\n" + testo


@tool("Mostra il risultato dell'ultimo strumento del Toolkit IT usato (anche se l'utente l'ha lanciato dal pannello): serve per commentare o spiegare cosa è uscito.")
def toolkit_ultimo_risultato() -> str:
    s, testo, fine = tk.ultimo_job()
    return f"Ultimo strumento: {s}{'' if fine else ' (ancora in corso)'}\n{testo}" if s else "Nessuno strumento del Toolkit è stato ancora usato."


@tool("Mostra il registro delle ultime azioni del Toolkit IT (quando, cosa, su cosa).")
def toolkit_registro() -> str:
    import time as _t
    r = tk.registro(25)
    return "\n".join(f"{_t.strftime('%d/%m %H:%M', _t.localtime(x['t']))} · {x['strumento']} · {x['bersaglio']} · {x['esito']}" for x in r) or "Il registro è vuoto."


@tool("Elenca le note del blocco note del Toolkit IT (titoli e dimensione).")
def note_elenco() -> str:
    n = ex.note_leggi()
    return "\n".join(f"- {x['titolo']} ({len(x['testo'])} caratteri)" for x in n) or "Il blocco note è vuoto."


@tool("Legge una nota del blocco note del Toolkit IT per titolo (o parte del titolo).", titolo="Titolo o parte del titolo")
def note_leggi(titolo: str) -> str:
    t = (titolo or "").lower().strip()
    for x in ex.note_leggi():
        if t and t in x["titolo"].lower():
            return f"{x['titolo']}:\n{x['testo'][:8000]}"
    return "Non trovo nessuna nota con quel titolo."


@tool("Scrive nel blocco note del Toolkit IT: crea una nota nuova oppure AGGIUNGE in fondo a una esistente (non cancella né sostituisce niente). Per 'appuntati questo comando', 'salva l'esito della scansione'.",
      titolo="Titolo della nota (se esiste, si aggiunge in fondo)", testo="Testo da scrivere")
def note_scrivi(titolo: str, testo: str) -> str:
    n = ex.note_leggi()
    t = (titolo or "Nota").strip()[:60]
    esistente = next((x for x in n if x["titolo"].lower() == t.lower()), None)
    if esistente:
        esistente["testo"] = (esistente["testo"].rstrip() + "\n" + testo).strip()
    else:
        n.append({"titolo": t, "testo": testo})
    try:
        ex.note_salva(n)
    except ValueError as e:
        return str(e)
    return f"Nota «{t}» {'aggiornata' if esistente else 'creata'}."


@tool("Elenca gli host SSH salvati nel Toolkit IT.")
def ssh_host_elenco() -> str:
    return "\n".join(f"- {h['nome']}: {h['utente'] + '@' if h['utente'] else ''}{h['host']}:{h['porta']}" for h in tk.host_ssh()) or "Nessun host SSH salvato (si aggiungono in Impostazioni → Toolkit IT)."


@tool("Esegue UN comando su un host SSH salvato nel Toolkit IT (accesso con chiave, senza password) e riporta l'output. Chiede sempre conferma.", dangerous=True,
      host="Nome o indirizzo di un host SSH salvato", comando="Comando da eseguire sull'host")
def ssh_esegui(host: str, comando: str) -> str:
    h = next((x for x in tk.host_ssh() if host in (x["nome"], x["host"])), None)
    if not h:
        return "Non è un host SSH salvato: aggiungilo prima in Impostazioni → Toolkit IT."
    args = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new", "-p", str(h["porta"]),
            (h["utente"] + "@" if h["utente"] else "") + h["host"], comando]
    tk.registra("ssh", f"{h['nome']}: {comando[:80]}", "eseguito da Alisa")
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=60, errors="replace", creationflags=0x08000000 if sys.platform == "win32" else 0)
    except FileNotFoundError:
        return "Il comando ssh non è installato su questo computer."
    except subprocess.TimeoutExpired:
        return "Il comando SSH non ha risposto entro 60 secondi."
    return (r.stdout + r.stderr).strip()[:6000] or "(nessun output)"


if sys.platform == "win32":
    @tool("Esegue UN comando PowerShell sul PC dove gira AlisAI (versione per un solo PC) e riporta l'output: per diagnosi e controlli. Chiede sempre conferma.", dangerous=True,
          comando="Comando PowerShell")
    def terminale_pc_esegui(comando: str) -> str:
        if not REGISTRY.context["cfg"].get_path("server.standalone", False):
            return "Questo comando è solo per la versione su un solo PC."
        tk.registra("terminale", re.sub(r"\s+", " ", comando)[:100], "eseguito da Alisa")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace",
                           creationflags=0x08000000)
        return (r.stdout + r.stderr).strip()[:6000] or "(nessun output)"
