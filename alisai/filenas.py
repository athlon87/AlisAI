"""File a parole: «mandami il curriculum 2026», «salva questo nella cartella Documenti».

Le gestisce il sistema e non il modello: i modelli piccoli sbagliano i percorsi e dicono «fatto» senza fare niente.
Trovare e mandare un file non cambia mai niente sul NAS. Salvare un file nuovo scrive SOLO file nuovi dentro la cartella del NAS
(mai sovrascrivere: se il nome esiste aggiunge «(2)»; mai cancellare) e ogni salvataggio finisce nel registro.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from alisai import privacy
from alisai.nas import norm, parole
from alisai.tools import REGISTRY

log = logging.getLogger("filenas")

# ------------------------------------------------------------------ riconoscere le richieste
VERBI = re.compile(r"\b(mand(?:a|ami|ala|alo|ali|ale|are|armi|aci|ate|eresti|ereste)|invi(?:a|ami|ala|alo|ali|ale|are|armi|aci|ate|eresti|ereste)|"
                   r"dammi|dai|dar(?:e|mi|ti|ci|le|lo|la|li|esti|este|ebbe)|trov(?:a|ami|ala|alo|ali|ale|are|armi|aci|ate|i|eresti|ereste)|"
                   r"cerc(?:a|ami|ala|alo|ali|ale|are|armi|aci|ate|hi|heresti|hereste)|recuper(?:a|ami|ala|alo|ali|are|armi|eresti)|"
                   r"port(?:a|ami|ala|alo|ali|ale|are|armi|aci)|pass(?:ami|ala|alo|ali|ale|armi|aci)|condivid(?:i|imi|ilo|ila|ere)|"
                   r"scarica(?:mi|lo|la|li|le|re)?|fammi\s+avere|vorrei|voglio|mi\s+serv(?:e|ono|irebbe|irebbero)|ho\s+bisogno|mi\s+occorr(?:e|ono))\b", re.I)
NOMI = re.compile(r"\b(foto\w*|immagin\w*|document\w*|file|pdf|curricul\w*|cv|contratt\w*|bollett\w*|fattur\w*|ricevut\w*|libretto|video|"
                  r"filmat\w*|audio|music\w*|canzon\w*|bran\w*|mp3|registrazion\w*|podcast|vocal\w*|manual\w*|certificat\w*|polizz\w*|scansion\w*|passaport\w*|patente|screenshot|presentazion\w*|ricett\w*|spartit\w*)\b", re.I)
ESCLUDI = re.compile(r"internet|\bweb\b|google|youtube|online|wikipedia|meteo|notizie|\b(cosa|che\s+cosa)\s+dice|quanto|quando|scadenz|riassum|"
                     r"\bleggi\b|analizz|spiega|\bcontien|\bcant(?:a|ami|aci|are|armi|ate|i)\b|\binvent(?:a|ami|aci|are|ati)\b|\bcompon(?:i|imi|ici|ete)\b|\bcomporre\b|\bimprovvis\w*", re.I)   # «prova a cantare una canzone» non è una richiesta di file
GENERICI = re.compile(r"\b(foto\w*|fotograf\w*|immagin\w*|document\w*|file|pdf|video|filmat\w*|audio|music\w*|canzon\w*|bran\w*|mp3|registrazion\w*|screenshot)\b", re.I)
RIEMPITIVI = re.compile(r"\b(mi|ti|ci|lo|la|le|li|il|i|gli|un|uno|una|mio|mia|miei|mie|tuo|tua|di|del|della|dello|dei|delle|degli|da|dal|dalla|"
                        r"dalle|su|sul|sulla|sui|sulle|in|nel|nella|nei|nelle|per|favore|piacere|puoi|potresti|potrebbe|mandare|chat|telegram|nas|"
                        r"unraid|server|casa|qui|subito|ora|adesso|che|ho|hai|abbiamo|e|o|a|al|alla|ai|alle|se|riesci|sapresti|ancora|anche|"
                        r"quello|quella|quel|questo|questa|ultimo|ultima|recente|nuovo|nuova|solo|proprio)\b", re.I)
SALVA = re.compile(r"\b(salv\w*|mett\w*|archivi\w*|conserv\w*|copi\w*|sposta\w*|carica\w*|memorizz\w*|ripon\w*)\b", re.I)
DEST = re.compile(r"\b(?:in|su|sul|sulla|nella|nel|nello|dentro|alla|allo|presso|sotto)\s+(?:la\s+|il\s+|lo\s+)?(?:cartella\s+|directory\s+|folder\s+)?(.+?)\s*[.!?]*$", re.I)
ORDINALI = {"prim": 1, "second": 2, "terz": 3, "quart": 4, "quint": 5, "sest": 6}
RECENTI: dict[str, list] = {}   # persona -> [(nome, percorso sul server, ora)]: ultimi file ricevuti
PEND: dict[str, dict] = {}      # persona -> scelta o domanda in sospeso


def _tipo(t: str) -> str:
    if re.search(r"foto|immagin|screenshot", t, re.I):
        return "foto"
    if re.search(r"video|filmat", t, re.I):
        return "video"
    if re.search(r"audio|music|canzon|bran|mp3|registrazion|podcast|vocal", t, re.I):
        return "audio"
    if re.search(r"\bdocument|\bpdf\b", t, re.I):
        return "documento"
    return ""


def richiesta_file(testo: str):
    """(tipo, parole da cercare) se è la richiesta di un file; altrimenti None (la gestisce il modello)."""
    t = (testo or "").strip()
    if not t or t.startswith("/") or len(t) > 200 or ESCLUDI.search(t) or not VERBI.search(t) or not NOMI.search(t):
        return None
    q = RIEMPITIVI.sub(" ", GENERICI.sub(" ", VERBI.sub(" ", t)))
    q = re.sub(r"[^\w\s]", " ", q)
    return (_tipo(t), q.strip()) if parole(q) else None


def intento_salva(testo: str):
    """None se non è una richiesta di salvataggio; altrimenti la destinazione detta dall'utente (anche vuota)."""
    t = (testo or "").strip()
    if not t or t.startswith("/") or not SALVA.search(t):
        return None
    m = DEST.search(t)
    return re.sub(r"\s+per\s+favore$", "", m.group(1), flags=re.I).strip(" '\"“”") if m else ""


def _numero(testo: str):
    t = norm(testo).strip(" .!?")
    m = re.fullmatch(r"(?:la |il |quella |quello |numero |n\. ?)?(\d{1,2})", t)
    if m:
        return int(m.group(1))
    for k, v in ORDINALI.items():
        if re.fullmatch(rf"(?:la |il |quella |quello )?{k}[aoie]", t):
            return v
    return None


# ------------------------------------------------------------------ cercare
def cerca_flessibile(nas, q: str, tipo: str, k: int = 30) -> list[dict]:
    r = nas.cerca(q, tipo=tipo, k=k)
    if r:
        return r
    toks = parole(q)
    senza_anno = [w for w in toks if not w.isdigit()]
    if senza_anno and len(senza_anno) != len(toks):
        r = nas.cerca(" ".join(senza_anno), tipo=tipo, k=k)
        if r:
            return r
    visti: dict[str, dict] = {}   # almeno una parola: si ordina per quante ne trova
    for w in senza_anno:
        for h in nas.cerca(w, tipo=tipo, k=25):
            e = visti.setdefault(h["percorso"], dict(h, punti=0))
            e["punti"] += 1
    return sorted(visti.values(), key=lambda h: -h["punti"])[:k]


def distinti(risultati: list[dict]) -> list[dict]:
    """Stesso nome in più cartelle = un solo risultato (il più recente), col numero di copie."""
    out: dict[str, dict] = {}
    for h in risultati:
        k = norm(h["nome"])
        if k in out:
            out[k]["copie"] += 1
        else:
            out[k] = dict(h, copie=1)
    return list(out.values())


def _info(h: dict) -> dict:
    return {"nome": h["nome"], "rel": h["relativo"], "tipo": h["tipo"], "kb": h["kb"], "data": h["data"], "copie": h.get("copie", 1)}


def _chiudi(core, c, rid, domanda: str, risposta: str, **extra):
    try:
        core.memory.log("utente", domanda)
        core.memory.log("alisai", risposta)
    except Exception:  # noqa: BLE001
        pass
    c.send({"type": "message", "role": "alisai", "text": risposta, "rid": rid, "final": True, **extra})
    for o in list(core.clients.values()):
        if o is not c and core._same_user(c, o):
            o.send({"type": "message", "role": "alisai", "text": risposta, "rid": rid, "final": False})


def consegna(core, c, testo: str, rid, tipo: str, q: str) -> bool:
    nas = REGISTRY.context.get("nas")
    if nas is None:
        return False
    ris = distinti(cerca_flessibile(nas, q, tipo))
    if not ris:
        _chiudi(core, c, rid, testo, f"Non trovo nessun file per «{q}». Prova con altre parole o col nome della cartella"
                + ("" if nas.stato["file"] else " (l'elenco dei file del NAS si sta ancora preparando: riprova tra qualche minuto)") + ".")
        return True
    sicuro = len(ris) == 1 or (ris[0]["punti"] > ris[1]["punti"] and ris[0]["punti"] >= 1)
    if sicuro:
        h = ris[0]
        cartella = h["relativo"].rsplit("/", 1)[0] if "/" in h["relativo"] else ""
        txt = f"Ecco «{h['nome']}» ({h['data']}" + (f", cartella {cartella}" if cartella else "") + ")."
        if h["copie"] > 1:
            txt += f" Ce ne sono altre {h['copie'] - 1} copie con lo stesso nome in cartelle diverse: ti ho mandato la più recente."
        if c.kind in ("telegram", "discord") and privacy.file_riservato(h["relativo"]):   # paletto: passa da server esterni, per i documenti riservati si chiede
            PEND[c.user or c.id] = {"invio": [_info(h)], "testo": txt}
            _chiudi(core, c, rid, testo, f"«{h['nome']}» sembra un documento riservato (contratto, lavoro, identità, banca…). {c.kind.capitalize()} non è cifrato "
                    f"end-to-end: il file passerebbe dai suoi server. Lo mando lo stesso? Rispondi sì o no.", conferma=True)
            return True
        _chiudi(core, c, rid, testo, txt, files=[_info(h)], scelta=False)
    else:
        top = ris[:6]
        _chiudi(core, c, rid, testo, f"Ho trovato {len(top)} file che potrebbero andare. Quale vuoi?", files=[_info(h) for h in top], scelta=True)
    return True


# ------------------------------------------------------------------ salvare
def ricorda_allegati(utente: str, files: list):
    """files = [(nome, percorso sul server)]"""
    RECENTI[utente] = [(n, p, time.time()) for n, p in files]


def allegati_recenti(utente: str) -> list:
    return [(n, p) for n, p, t in RECENTI.get(utente, []) if time.time() - t < 3600 and Path(p).exists()]


def _nome_sicuro(n: str) -> str:
    n = re.sub(r'[<>:"|?*\x00-\x1f\\/]', "_", n).strip(" .")
    return n[:150] or "file"


def risolvi_cartella(nas, dest: str):
    """('ok', cartella nel container) | ('scelta', [cartelle]) | ('manca', None)"""
    dest = (dest or "").strip(" '\"")
    if not dest:
        return "manca", None
    if "/" in dest or "\\" in dest:   # un percorso: si scende nelle cartelle che esistono, le altre (max 3) si creano
        parti = [p for p in re.split(r"[\\/]+", dest) if p and p != "."]
        base = norm(os.path.basename(nas.radici[0])) if nas.radici else ""   # il nome della cartella principale dell'archivio
        while parti and norm(parti[0]) in ("archivio", base, "nas", "unraid", "mnt", "user"):
            if base and norm(parti[0]) == base:
                parti.pop(0)
                break
            parti.pop(0)
        if not parti or ".." in parti:
            return "manca", None
        cur, nuove = nas.radici[0], []
        for i, p in enumerate(parti):
            try:
                trovata = next((d for d in os.listdir(cur) if norm(d) == norm(p) and os.path.isdir(os.path.join(cur, d))), None)
            except OSError:
                trovata = None
            if trovata and not nuove:
                cur = os.path.join(cur, trovata)
            else:
                nuove = parti[i:]
                break
        if len(nuove) > 3:
            return "manca", None
        return "ok", os.path.join(cur, *[_nome_sicuro(p) for p in nuove]) if nuove else cur
    cand = nas.cartelle(dest, k=8)
    if not cand:
        return "manca", None
    esatte = [x for x in cand if norm(x["nome"]) == norm(dest)]
    if len(esatte) == 1:
        return "ok", esatte[0]["percorso"]
    if len(cand) == 1:
        return "ok", cand[0]["percorso"]
    return "scelta", cand[:6]


_SCRIPT = r'''
root="$1"; dir="$2"; name="$3"
case "$(realpath -m "$dir")" in "$root"|"$root"/*) ;; *) echo "fuori dal NAS" >&2; exit 3;; esac
cur="$root"; rel="${dir#"$root"}"
IFS=/
for part in $rel; do
  [ -z "$part" ] && continue
  cur="$cur/$part"
  if [ ! -d "$cur" ]; then mkdir "$cur" && chown nobody:users "$cur" && chmod 777 "$cur"; fi
done
unset IFS
f="$dir/$name"; base="${name%.*}"; ext=""
case "$name" in *.*) ext=".${name##*.}";; esac
[ "$base" = "" ] && base="$name"
i=2
while [ -e "$f" ]; do f="$dir/$base ($i)$ext"; i=$((i+1)); done
cat > "$f" && chown nobody:users "$f" && chmod 666 "$f"
echo "$f"
'''


def scrivi_su_nas(nas, cartella: str, nome: str, dati: bytes) -> str:
    """Crea un file NUOVO nella cartella indicata (e le cartelle mancanti). Ritorna il percorso finale nel container."""
    if sys.platform != "linux":
        raise RuntimeError("Salvare sul NAS funziona solo quando AlisAI gira sul server.")
    host_dir = nas.a_host(cartella).rstrip("/")
    argv = ["sh", "-c", _SCRIPT, "sh", nas.radice_host.rstrip("/"), host_dir, _nome_sicuro(nome)]
    if os.path.exists("/.dockerenv"):
        argv = ["nsenter", "-t", "1", "-m", "-u", "-i", "-n", "-p", "--"] + argv
    r = subprocess.run(argv, input=dati, capture_output=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[:200] or f"scrittura fallita ({r.returncode})")
    finale = nas.da_host(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    nas.aggiungi(finale)
    log.warning("salvato sul NAS: %s", finale)   # registro di ogni scrittura
    return finale


def _esegui(core, c, rid, domanda: str, files: list, cartella: str) -> bool:
    nas = REGISTRY.context["nas"]
    fatti, errori = [], []
    for nome, perc in files:
        try:
            fatti.append(os.path.basename(scrivi_su_nas(nas, cartella, nome, Path(perc).read_bytes())))
        except Exception as e:  # noqa: BLE001
            log.warning("salvataggio di %s fallito", nome, exc_info=True)
            errori.append(f"{nome}: {str(e)[:100]}")
    dove = nas.relativo(cartella) or "(radice del NAS)"
    if fatti:
        txt = f"Salvato in «{dove}»: " + ", ".join(fatti) + "."
        if any(f != _nome_sicuro(n) for f, (n, _) in zip(fatti, files)):
            txt += " (Dove c'era già un file con lo stesso nome ho aggiunto un numero: non ho sovrascritto niente.)"
    else:
        txt = "Non sono riuscita a salvare: " + "; ".join(errori)
    if fatti and errori:
        txt += " Non riuscito: " + "; ".join(errori)
    _chiudi(core, c, rid, domanda, txt)
    return True


def salva_in(core, c, rid, domanda: str, files: list, dest: str) -> bool:
    """Risolve la destinazione e salva; se non è chiara chiede."""
    nas = REGISTRY.context.get("nas")
    if nas is None:
        return False
    utente = c.user or c.id
    esito, cart = risolvi_cartella(nas, dest)
    if esito == "ok":
        PEND.pop(utente, None)
        return _esegui(core, c, rid, domanda, files, cart)
    if esito == "scelta":
        PEND[utente] = {"files": files, "cands": cart}
        elenco = "\n".join(f"{i + 1}. {x['relativo']}" for i, x in enumerate(cart))
        _chiudi(core, c, rid, domanda, f"Ho trovato più cartelle che si chiamano così. Dimmi il numero:\n{elenco}",
                scelte=[{"i": i, "etichetta": x["relativo"]} for i, x in enumerate(cart)])
        return True
    PEND[utente] = {"files": files, "attesa_dest": True}
    _chiudi(core, c, rid, domanda, "Non trovo quella cartella. Scrivimi il percorso (es. «Documenti/Lavoro»: se manca la creo) "
            "oppure dimmi un altro nome.")
    return True


def gestisci(core, c, testo: str, rid) -> bool:
    """Prima del modello: True se la richiesta è stata gestita qui (scelte in sospeso, salvataggi, richieste di file)."""
    utente = c.user or c.id
    pend = PEND.get(utente)
    if pend and pend.get("invio"):   # conferma per un documento riservato da mandare su Telegram
        PEND.pop(utente, None)
        if re.fullmatch(r"\s*(s[iì]|ok|certo|manda(?:lo)?|va bene|procedi|yes)\W*", testo, re.I):
            _chiudi(core, c, rid, testo, pend["testo"], files=pend["invio"], scelta=False)
            privacy.registra("Telegram (file riservato)", pend["invio"][0]["nome"], {}, "mandato dopo tua conferma")
        else:
            _chiudi(core, c, rid, testo, "Va bene, non l'ho mandato. Se ti serve lo apri dall'app.")
        return True
    if pend:
        if re.search(r"\b(annulla|lascia\s+stare|non\s+importa)\b", testo, re.I):
            PEND.pop(utente, None)
            _chiudi(core, c, rid, testo, "Va bene, non salvo niente.")
            return True
        if pend.get("cands"):
            n = _numero(testo)
            if n and 1 <= n <= len(pend["cands"]):
                PEND.pop(utente, None)
                return _esegui(core, c, rid, testo, pend["files"], pend["cands"][n - 1]["percorso"])
        elif pend.get("attesa_dest") and len(testo) < 160 and not richiesta_file(testo):
            m = DEST.search(testo)
            dest = m.group(1) if m else testo
            return salva_in(core, c, rid, testo, pend["files"], dest.strip(" .!?"))
    dest = intento_salva(testo)
    if dest is not None:
        files = allegati_recenti(utente)
        if files:
            if not dest:
                PEND[utente] = {"files": files, "attesa_dest": True}
                _chiudi(core, c, rid, testo, "Dove lo salvo? Dimmi la cartella (es. «nella cartella Documenti» o un percorso come Documenti/Lavoro).")
                return True
            return salva_in(core, c, rid, testo, files, dest)
    r = richiesta_file(testo)
    if r:
        return consegna(core, c, testo, rid, *r)
    return False


def salva_allegati_ricevuti(core, c, testo: str, rid, files: list) -> bool:
    """Chiamata quando arrivano file: se il messaggio che li accompagna chiede di salvarli, li salva subito senza passare dal modello."""
    utente = c.user or c.id
    ricorda_allegati(utente, files)
    dest = intento_salva(testo)
    if dest is None:
        return False
    if not dest:
        PEND[utente] = {"files": allegati_recenti(utente), "attesa_dest": True}
        _chiudi(core, c, rid, testo, "Dove lo salvo? Dimmi la cartella (es. «nella cartella Documenti» o un percorso come Documenti/Lavoro).")
        return True
    return salva_in(core, c, rid, testo, allegati_recenti(utente), dest)
