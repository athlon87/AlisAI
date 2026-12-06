# Istruzioni Agente — AlisAI 1.8b

@[Resoconto Architettura](RESOCONTO_AlisAI_1.5b.md)
@[Novità tra le versioni](NOVITA.md)

## Regole Tassative
- **Monolite HTML:** VIETATO leggere `alisai/web/index.html` (448 KB) per intero. Usa solo `grep` o letture parziali per range di righe.
- **Domotica e Dati:** Non inviare MAI comandi reali a Home Assistant e non cancellare i database in `dati/` senza esplicito consenso.
- **Risorse:** A interfaccia chiusa, zero consumo VRAM (`keep_alive=0`) e zero ascolto microfono.
- **Layout Mini:** Non alterare o rompere mai la modalità `mini` quando modifichi `pannelli.js`, `sezioni.js` o i CSS.
- **Deploy:** Il deploy sul server si fa SOLO tramite `server/pubblica.ps1` (poi riavvio del container). Mai copiare file a mano con scp/ssh sul codice di produzione.
- **PowerShell:** Nei file `.ps1` in `server/` attenzione a BOM, quoting e non usare mai `R` come nome di funzione (è un alias di `Invoke-History`). Con una sola coppia in `Sostituisci` serve `@(, @(a, b))`.
- **Segreti:** Non leggere né stampare `.env`, `dati/token*.txt`, `dati/account.json` e simili. Nei resoconti e nei log niente chiavi, indirizzi privati o nomi di persone.

## Note di struttura
- **Codice vergine:** nel repository non entra niente di una casa o di una persona precisa (nomi, soprannomi, indirizzi, entità di Home Assistant, accenti). Quei valori stanno in `dati/` (per esempio `dati/casa_sensi.json`, `dati/config_utente.yaml`, `dati/carattere.txt`) e in `server/locale.ps1`, tutti fuori dal repository.
- La cartella `skills/` contiene le **skill di runtime di Alisa** (script Python caricati dal programma): non sono istruzioni per gli agenti di sviluppo.
- La cartella `.claude/` contiene solo i permessi locali di Claude Code: non va copiata in altri strumenti.
- Il file `index.html` vero è `alisai/web/index.html`; nella radice non deve esistere un `index.html`.

## Comandi (PowerShell, dalla radice del progetto)
- Controllo dopo ogni modifica: `powershell -File server\controlla.ps1`
- Istanza di prova isolata: `powershell -File server\prova_isolata.ps1` (e `-Azione Ferma` per chiuderla)
- Indice del monolite HTML: `powershell -File server\indice_html.ps1` → `docs\INDICE_index_html.md`
- Python di sviluppo: `.venv\Scripts\python.exe` (3.12). Node.js serve solo per `node --check`.
- **Solo su richiesta esplicita dell'utente:** `server\pubblica.ps1` (pubblica sul server di casa), `server\costruisci_avvio.ps1` (ricostruisce `Installa AlisAI 1.8b.exe`).

## Dove stanno le cose
- Regole sempre valide anche per Antigravity: `.agents/rules/alisai.md` · procedure ripetibili: `.agents/workflows/`.
- Architettura e stato: `RESOCONTO_AlisAI_1.5b.md` · differenze tra le versioni: `NOVITA.md` · cronologia di lavoro: `HANDOFF.md` (solo sul PC di sviluppo, non nel repository) · indice del monolite: `docs/INDICE_index_html.md`.
- Codice: `alisai/` (Python), `alisai/web/` (interfaccia), `alisai/tools/` (strumenti di Alisa), `server/` (script di costruzione e deploy), `tests/` (due script di prova Discord).
- Cartelle enormi da **non indicizzare**: `.venv/`, `strumenti/` (7 GB), `dati/`, `voci/`, `android/app/build/`.