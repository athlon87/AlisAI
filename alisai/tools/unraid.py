"""Controllo del server Unraid (eseguito dal container sul server, con accesso all'host via nsenter)."""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys

from alisai.tools import REGISTRY, tool

NAME_RE = re.compile(r"^[\w.\- ]{1,80}$")


def host(cmd: str, timeout: int = 60) -> str:
    """Esegue un comando sull'host Unraid. Nel container serve --pid=host e --privileged."""
    if sys.platform != "linux":
        raise RuntimeError("Gli strumenti Unraid funzionano solo quando AlisAI gira sul server.")
    if os.path.exists("/.dockerenv"):
        argv = ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--", "sh", "-c", cmd]
    else:
        argv = ["sh", "-c", cmd]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, errors="replace")
    return (r.stdout + (("\n" + r.stderr) if r.stderr.strip() else "")).strip()


def _ini(text: str) -> dict[str, dict[str, str]]:
    """Legge i file .ini di emhttp: [sezione] e chiave="valore"."""
    out, cur = {}, None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            cur = out.setdefault(line[1:-1].strip('"'), {})
        elif "=" in line and cur is not None:
            k, v = line.split("=", 1)
            cur[k.strip()] = v.strip().strip('"')
    return out


def _var() -> dict[str, str]:
    raw = host("cat /var/local/emhttp/var.ini")
    return _ini("[var]\n" + raw).get("var", {})


def _gb(kb: str) -> str:
    try:
        return f"{int(kb) / 1024 / 1024:.0f} GB"
    except ValueError:
        return "?"


def _ore_str(ore: int) -> str:
    if ore <= 0:
        return "0 h"
    gg = ore // 24
    anni, resto_gg = divmod(gg, 365)
    mesi = resto_gg // 30
    h = f"{ore:,}".replace(",", ".")
    if anni > 0:
        return f"{h} ore (circa {anni} anni e {mesi} mesi, {gg} giorni)"
    if gg > 0:
        return f"{h} ore ({gg} giorni)"
    return f"{ore} ore"


def _parse_smart(raw: str) -> dict:
    """Estrae attributi S.M.A.R.T. (SATA/SAS e NVMe) dai file /var/local/emhttp/smart/* o dall'output di smartctl."""
    info: dict = {"attributi": {}, "salute": "OK", "avvisi": []}
    if not raw or not raw.strip():
        return info
    if re.search(r"SMART overall-health.*:\s*(FAILED|BAD)", raw, re.I):
        info["salute"] = "CRITICO"
        info["avvisi"].append("Test salute SMART FALLITO")
    for line in raw.splitlines():
        s = line.strip()
        # Tabella attributi ATA/SATA: ID# ATTRIBUTE_NAME FLAG VALUE WORST THRESH TYPE UPDATED WHEN_FAILED RAW_VALUE
        m = re.match(
            r"^(\d{1,3})\s+([\w\-]+)\s+0x[0-9a-fA-F]+\s+(\d{3})\s+(\d{3})\s+(\d{3})\s+([\w\-]+)\s+\S+\s+(\S+)\s+(.+)$",
            s,
        )
        if m:
            aid = int(m.group(1))
            aname = m.group(2)
            val, worst, thresh = int(m.group(3)), int(m.group(4)), int(m.group(5))
            when_failed = m.group(7)
            raw_val = m.group(8).strip()
            num_m = re.match(r"^(\d+)", raw_val)
            raw_int = int(num_m.group(1)) if num_m else None
            info["attributi"][aid] = {
                "nome": aname,
                "val": val,
                "worst": worst,
                "thresh": thresh,
                "raw": raw_val,
                "raw_int": raw_int,
            }
            if when_failed not in ("-", ""):
                info["salute"] = "CRITICO" if "NOW" in when_failed.upper() else "ATTENZIONE"
                info["avvisi"].append(f"{aname} fuori soglia ({when_failed})")
            continue
        # Campi NVMe / SAS testuali
        nv = re.match(r"^(Power On Hours|Power Cycles|Temperature|Percentage Used|Data Units Written|Media and Data Integrity Errors|Unsafe Shutdowns):\s*(.+)$", s, re.I)
        if nv:
            k, v = nv.group(1).lower(), nv.group(2).strip()
            num_v = re.sub(r"[^\d]", "", v.split()[0]) if v else ""
            n_int = int(num_v) if num_v.isdigit() else None
            if "power on hours" in k and n_int is not None:
                info["ore"] = n_int
            elif "power cycles" in k and n_int is not None:
                info["cicli"] = n_int
            elif "temperature" in k and n_int is not None:
                info["temp_smart"] = n_int
            elif "percentage used" in k and n_int is not None:
                info["vita_residua_pct"] = max(0, 100 - n_int)
            elif "media and data integrity" in k and n_int:
                info["errori_media"] = n_int
                if n_int > 0:
                    info["salute"] = "ATTENZIONE"
                    info["avvisi"].append(f"Errori integrità media NVMe: {n_int}")
    att = info["attributi"]
    if 9 in att and att[9]["raw_int"] is not None:
        info["ore"] = att[9]["raw_int"]
    if 12 in att and att[12]["raw_int"] is not None:
        info["cicli"] = att[12]["raw_int"]
    if 4 in att and att[4]["raw_int"] is not None:
        info["start_stop"] = att[4]["raw_int"]
    if 193 in att and att[193]["raw_int"] is not None:
        info["load_cycles"] = att[193]["raw_int"]
    for tid in (194, 190):
        if tid in att and att[tid]["raw_int"] is not None:
            info["temp_smart"] = att[tid]["raw_int"]
            info["temp_dettaglio"] = att[tid]["raw"]
            break
    # Settori riallocati / pendenti / non correggibili
    rialloc = (att.get(5, {}).get("raw_int") or 0) + (att.get(196, {}).get("raw_int") or 0)
    pendenti = att.get(197, {}).get("raw_int") or 0
    uncorr = (att.get(198, {}).get("raw_int") or 0) + (att.get(187, {}).get("raw_int") or 0)
    crc = att.get(199, {}).get("raw_int") or 0
    info["settori_riallocati"] = rialloc
    info["settori_pendenti"] = pendenti
    info["errori_non_correggibili"] = uncorr
    info["errori_crc_cavo"] = crc
    if rialloc > 0:
        info["salute"] = "ATTENZIONE"
        info["avvisi"].append(f"Settori riallocati: {rialloc}")
    if pendenti > 0:
        info["salute"] = "CRITICO" if pendenti >= 5 else "ATTENZIONE"
        info["avvisi"].append(f"Settori pendenti instabili: {pendenti}")
    if uncorr > 0:
        info["salute"] = "CRITICO" if uncorr >= 5 else "ATTENZIONE"
        info["avvisi"].append(f"Settori non correggibili: {uncorr}")
    if crc > 0:
        info["avvisi"].append(f"Errori CRC cavo/bus SATA (ID 199): {crc}")
    # Vita residua SSD (ID 202 Percent_Lifetime_Remain o ID 231/233 SSD_Life_Left)
    for lid in (202, 231, 233, 177):
        if lid in att:
            v = att[lid]["val"]
            if 1 <= v <= 100:
                info["vita_residua_pct"] = v
                break
    # TB scritti da Total_LBAs_Written (ID 241 o 246, blocchi da 512 byte)
    for wid in (241, 246):
        if wid in att and att[wid]["raw_int"]:
            tb = (att[wid]["raw_int"] * 512) / (1024 ** 4)
            if tb >= 0.05:
                info["tb_scritti"] = round(tb, 2)
            break
    return info


def _smart_all() -> dict[str, dict]:
    """Legge in un colpo solo tutti i file /var/local/emhttp/smart/* di Unraid senza svegliare i dischi in standby."""
    raw = host("for f in /var/local/emhttp/smart/*; do [ -f \"$f\" ] && echo \"===SMART:$(basename \"$f\")===\" && cat \"$f\"; done")
    out: dict[str, dict] = {}
    cur_name: str | None = None
    buf: list[str] = []
    for line in raw.splitlines():
        if line.startswith("===SMART:") and line.endswith("==="):
            if cur_name is not None:
                out[cur_name] = _parse_smart("\n".join(buf))
            cur_name = line[9:-3].strip()
            buf = []
        else:
            buf.append(line)
    if cur_name is not None:
        out[cur_name] = _parse_smart("\n".join(buf))
    return out


def disks_info(con_smart: bool = False) -> list[dict]:
    disks = _ini(host("cat /var/local/emhttp/disks.ini"))
    smart_map = _smart_all() if con_smart else {}
    out = []
    for name, d in disks.items():
        if not d.get("device") and d.get("status", "").endswith("_NP"):
            continue  # slot vuoto
        if d.get("status") == "DISK_NP":
            continue
        row = {"nome": name, "device": d.get("device", ""), "tipo": d.get("type", ""), "stato": d.get("status", ""),
               "temp": d.get("temp", "*"), "spundown": d.get("spundown", "0") == "1",
               "dimensione": _gb(d.get("fsSize", "0") if d.get("fsSize", "0") not in ("0", "") else d.get("sizeSb", d.get("size", "0"))),
               "libero": _gb(d.get("fsFree", "0")) if d.get("fsFree", "0") not in ("0", "") else "-",
               "letture": d.get("numReads", "0"), "scritture": d.get("numWrites", "0"),
               "errori": d.get("numErrors", "0"), "id": d.get("id", "")}
        if con_smart:
            row["smart"] = smart_map.get(name, {})
        out.append(row)
    return out


def _dischi_problemi(testo: str | None = None) -> str:
    """Conta solo i dischi montati che non stanno bene. Unraid segna come «disabilitato» e
    «non valido» anche un posto vuoto (per esempio la seconda parità non montata): non è un guasto."""
    try:
        disks = _ini(testo if testo is not None else host("cat /var/local/emhttp/disks.ini"))
    except Exception:
        return "stato dei singoli dischi non leggibile"
    montati = {n: d for n, d in disks.items() if d.get("device")}
    male = [f"{n} ({d.get('status', '?')})" for n, d in montati.items() if d.get("status", "") != "DISK_OK"]
    vuoti = [n for n, d in disks.items() if not d.get("device") and d.get("status", "") not in ("DISK_NP", "")]
    if male:
        testo_out = f"ATTENZIONE, dischi con problemi: {', '.join(male)}"
    else:
        testo_out = f"tutti i {len(montati)} dischi montati sono a posto"
    if vuoti:
        testo_out += (f" (posti vuoti, non sono guasti: {', '.join(vuoti)}; "
                      "è normale che Unraid li conti come disabilitati o non validi)")
    return testo_out


@tool("Stato generale del server Unraid: array, parità, CPU, RAM, uptime, GPU, UPS.")
def server_stato() -> str:
    v = _var()
    lines = [f"Server: {v.get('NAME', '?')} – Unraid {v.get('version', '?')}",
             f"Array: {v.get('mdState', '?')} – {_dischi_problemi()}"]
    if v.get("mdResyncPos", "0") not in ("0", ""):
        try:
            pct = int(v["mdResyncPos"]) / max(1, int(v.get("mdResyncSize", "1"))) * 100
        except ValueError:
            pct = 0
        lines.append(f"Controllo parità in corso: {pct:.1f}%")
    else:
        lines.append(f"Ultimo controllo parità: errori {v.get('sbSyncErrs', '?')}, esito {v.get('sbSyncExit', '?')}")
    lines.append(host("uptime"))
    lines.append(host("free -m | awk '/Mem:/{printf \"RAM: %d/%d MB usati\", $3, $2}'"))
    gpu = host("command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,temperature.gpu,utilization.gpu,"
               "memory.used,memory.total --format=csv,noheader || true")
    if gpu:
        lines.append("GPU: " + gpu)
    ups = host("command -v apcaccess >/dev/null && apcaccess status 2>/dev/null | "
               "grep -E '^(STATUS|BCHARGE|TIMELEFT|LOADPCT)' || true")
    if ups:
        lines.append("UPS: " + " · ".join(l.split(":", 1)[1].strip() for l in ups.splitlines()))
    return "\n".join(lines)


@tool("Elenco dei dischi del server Unraid con modello, stato, temperatura, spazio libero, ore di uso (Power_On_Hours) e salute S.M.A.R.T.")
def server_dischi() -> str:
    rows = disks_info(con_smart=True)
    if not rows:
        return "Nessun disco."
    lines = []
    for d in rows:
        sm = d.get("smart") or {}
        if d["temp"] not in ("*", ""):
            temp_s = f"{d['temp']}°C"
        elif sm.get("temp_smart") is not None:
            temp_s = f"in standby (ultima temp SMART {sm['temp_smart']}°C)"
        else:
            temp_s = "in standby"
        ore_s = f", ore di uso: {_ore_str(sm['ore'])}" if sm.get("ore") is not None else ""
        salute_s = f", SMART: {sm.get('salute', 'OK')}" + (f" ({'; '.join(sm['avvisi'])})" if sm.get("avvisi") else "")
        spazio_s = f"libero {d['libero']} su {d['dimensione']}" if d["libero"] != "-" else f"capacità {d['dimensione']}"
        lines.append(
            f"• {d['nome']} ({d['tipo']} · /dev/{d['device']} · {d['id']}): {d['stato']}, {temp_s}, "
            f"{spazio_s}, errori I/O {d['errori']}{ore_s}{salute_s}"
        )
    return "\n".join(lines)


@tool("Dati S.M.A.R.T. completi dei dischi del server Unraid: salute del disco, ore di accensione/lavoro (Power_On_Hours), "
      "cicli di accensione, temperatura min/max, settori riallocati/pendenti/danneggiati, errori CRC del cavo SATA, "
      "vita residua SSD/NVMe e TB scritti. Non sveglia i dischi in standby (legge la cache SMART di Unraid o smartctl -n standby).",
      disco="Opzionale: nome del disco (es. parity, disk1, disk2, disk3, disk4, cache) o vuoto per tutti i dischi")
def server_smart(disco: str = "") -> str:
    rows = disks_info(con_smart=True)
    filtro = (disco or "").strip().lower()
    if filtro:
        rows = [d for d in rows if filtro in d["nome"].lower() or filtro in d["device"].lower() or filtro in d["id"].lower()]
        if not rows:
            return f"Nessun disco trovato per «{disco}». Dischi presenti: {', '.join(d['nome'] for d in disks_info())}."
    blocchi = []
    for d in rows:
        sm = d.get("smart") or {}
        # Se la cache SMART non aveva attributi e il disco è attivo, proviamo smartctl diretto senza svegliare standby
        if not sm.get("attributi") and sm.get("ore") is None and d.get("device"):
            raw_ctl = host(f"smartctl -n standby -A -H /dev/{shlex.quote(d['device'])} 2>/dev/null || true", timeout=15)
            if raw_ctl:
                sm = _parse_smart(raw_ctl)
        tit = f"■ {d['nome'].upper()} ({d['tipo']}) — /dev/{d['device']} · {d['id']}"
        stato_spin = "in standby (spundown)" if d.get("spundown") or d["temp"] in ("*", "") else f"attivo ({d['temp']}°C)"
        righe = [
            tit,
            f"  Stato Unraid: {d['stato']} · {stato_spin} · Capacità: {d['dimensione']}" + (f" (libero: {d['libero']})" if d["libero"] != "-" else ""),
            f"  Salute SMART: {sm.get('salute', 'OK')}" + (f" — Avvisi: {', '.join(sm['avvisi'])}" if sm.get("avvisi") else " (nessuna anomalia critica)"),
        ]
        if sm.get("ore") is not None:
            righe.append(f"  Ore di accensione (Power_On_Hours): {_ore_str(sm['ore'])}")
        if sm.get("cicli") is not None:
            extra_c = []
            if sm.get("start_stop") is not None:
                extra_c.append(f"Start/Stop: {sm['start_stop']}")
            if sm.get("load_cycles") is not None:
                extra_c.append(f"Load cycles testine: {sm['load_cycles']}")
            righe.append(f"  Cicli di accensione (Power_Cycle_Count): {sm['cicli']}" + (f" ({', '.join(extra_c)})" if extra_c else ""))
        if sm.get("temp_smart") is not None:
            righe.append(f"  Temperatura SMART: {sm['temp_smart']}°C")
        righe.append(
            f"  Integrità superficie: settori riallocati={sm.get('settori_riallocati', 0)}, "
            f"pendenti={sm.get('settori_pendenti', 0)}, non correggibili={sm.get('errori_non_correggibili', 0)}, "
            f"errori CRC cavo SATA={sm.get('errori_crc_cavo', 0)}"
        )
        if sm.get("vita_residua_pct") is not None or sm.get("tb_scritti") is not None:
            ssd_p = []
            if sm.get("vita_residua_pct") is not None:
                ssd_p.append(f"vita residua SSD: {sm['vita_residua_pct']}%")
            if sm.get("tb_scritti") is not None:
                ssd_p.append(f"totale scritto: {sm['tb_scritti']} TB")
            righe.append(("  Vita e dati scritti: " if sm.get("vita_residua_pct") is not None else "  Dati scritti nella vita del disco: ") + " · ".join(ssd_p))
        blocchi.append("\n".join(righe))
    return "\n\n".join(blocchi) or "Nessun dato S.M.A.R.T. disponibile."


@tool("Elenca i container Docker del server con il loro stato.")
def docker_lista() -> str:
    return host("docker ps -a --format '{{.Names}} | {{.State}} | {{.Status}}' | sort")


@tool("Uso di CPU e RAM dei container Docker in esecuzione.")
def docker_risorse() -> str:
    return host("docker stats --no-stream --format '{{.Name}}: CPU {{.CPUPerc}}, RAM {{.MemUsage}}' | sort", 90)


@tool("Avvia, ferma, riavvia o mette in pausa un container Docker del server.", dangerous=True,
      nome="Nome del container (vedi docker_lista)", azione="start | stop | restart | pause | unpause")
def docker_azione(nome: str, azione: str) -> str:
    if azione not in ("start", "stop", "restart", "pause", "unpause") or not NAME_RE.match(nome):
        return "Parametri non validi."
    return host(f"docker {azione} {shlex.quote(nome)}", 120) or "Fatto."


@tool("Ultime righe di log di un container Docker.", nome="Nome del container", righe="Quante righe (max 200)")
def docker_log(nome: str, righe: int = 40) -> str:
    if not NAME_RE.match(nome):
        return "Nome non valido."
    return host(f"docker logs --tail {max(1, min(200, righe))} {shlex.quote(nome)} 2>&1")[-6000:]


@tool("Stato REALE delle schede video e dei motori IA di casa (4070 Ti, 3080, 1050 Ti, Xeon, Claude): quale lavora, "
      "uso GPU e VRAM, temperatura, modello caricato e perché una scheda non è disponibile. Usalo SEMPRE per domande su quali "
      "schede o motori vengono usati: non inventare mai le schede.")
def schede_video() -> str:
    app = REGISTRY.context["app"]
    righe = []
    for n in app._ia_nodes():
        d = [f"{n['nome']}: {n['stato']}"]
        if n.get("gpu"):
            d.append(n["gpu"])
        if n.get("uso") is not None:
            d.append(f"GPU {n['uso']}%")
        if n.get("vram_tot"):
            d.append(f"VRAM {round((n.get('vram_usata') or 0) / 1024, 1)}/{round(n['vram_tot'] / 1024)} GB")
        if n.get("temp") is not None:
            d.append(f"{n['temp']}°C")
        if n.get("modello"):
            d.append(f"modello {n['modello']}")
        if n.get("per"):
            d.append("sta rispondendo a " + ", ".join(x for x in n["per"] if x))
        if n.get("nota"):
            d.append("nota: " + n["nota"])
        righe.append(" · ".join(d))
    return "\n".join(righe)


@tool("Aggiorna un container Docker all'ultima versione dell'immagine (scarica e ricrea il container, "
      "mantenendo la configurazione del template Unraid).", dangerous=True, nome="Nome del container")
def docker_aggiorna(nome: str) -> str:
    if not NAME_RE.match(nome):
        return "Nome non valido."
    out = host("/usr/local/emhttp/plugins/dynamix.docker.manager/scripts/update_container "
               f"{shlex.quote(nome)} 2>&1", 600)
    return out[-3000:] or "Aggiornamento eseguito."


@tool("Elenca le macchine virtuali del server e il loro stato.")
def vm_lista() -> str:
    return host("virsh list --all") or "Nessuna VM (o servizio VM disattivato)."


@tool("Avvia, spegne, riavvia, sospende o forza lo spegnimento di una macchina virtuale.", dangerous=True,
      nome="Nome della VM", azione="start | shutdown | reboot | suspend | resume | destroy (spegnimento forzato)")
def vm_azione(nome: str, azione: str) -> str:
    if azione not in ("start", "shutdown", "reboot", "suspend", "resume", "destroy") or not NAME_RE.match(nome):
        return "Parametri non validi."
    return host(f"virsh {azione} {shlex.quote(nome)}", 120)


@tool("Legge le notifiche non lette di Unraid (avvisi su dischi, parità, aggiornamenti...).")
def server_notifiche() -> str:
    raw = host("for f in /tmp/notifications/unread/*.notify; do [ -f \"$f\" ] && "
               "grep -hE '^(timestamp|event|subject|description|importance)=' \"$f\" && echo ---; done")
    return raw or "Nessuna notifica non letta."


@tool("Invia una notifica di Unraid (appare nell'interfaccia web e negli agenti di notifica configurati).",
      oggetto="Titolo", messaggio="Testo", importanza="normal | warning | alert")
def server_notifica(oggetto: str, messaggio: str, importanza: str = "normal") -> str:
    imp = importanza if importanza in ("normal", "warning", "alert") else "normal"
    host(f"/usr/local/emhttp/webGui/scripts/notify -e AlisAI -s {shlex.quote(oggetto)} "
         f"-d {shlex.quote(messaggio)} -i {imp}")
    return "Notifica inviata."


@tool("Avvia o ferma il controllo di parità dell'array.", dangerous=True,
      azione="avvia (solo controllo, senza correggere) | avvia_correggi | ferma")
def server_parita(azione: str) -> str:
    cmd = {"avvia": "mdcmd check NOCORRECT", "avvia_correggi": "mdcmd check CORRECT", "ferma": "mdcmd nocheck"}.get(azione)
    if not cmd:
        return "Azione non valida."
    host(f"/usr/local/sbin/{cmd}")
    return f"Fatto: {azione}."


@tool("Esegue un comando shell sull'host Unraid (bash, come root). Potente: da usare solo quando "
      "nessun altro strumento basta.", dangerous=True, comando="Comando da eseguire")
def server_comando(comando: str) -> str:
    return host(comando, 300)[-8000:] or "(nessun output)"
