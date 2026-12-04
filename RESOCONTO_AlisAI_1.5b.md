# AlisAI 1.5b — resoconto tecnico per analisi esterna

Documento autosufficiente, pensato per essere dato a un'altra IA (o a una persona) che deve **valutare, criticare e proporre miglioramenti**.
Dati personali, indirizzi di rete, chiavi e token sono stati **omessi di proposito**. Data del resoconto: 2 novembre 2026. Lingua del prodotto: italiano.

---

## 1. Cos'è AlisAI

Assistente personale domestica (nome in codice «Alisa») scritta in **Python 3.12** con interfaccia **web** (HTML/JS in un'unica pagina grande + moduli JS), voce, memoria, domotica e strumenti.
Esiste in **due forme con lo stesso codice**:

| Forma | Dove gira | Per chi |
|---|---|---|
| **Server di casa** | Contenitore Docker su un NAS Unraid (CPU Xeon + GPU piccola), più un client sul PC del proprietario con GPU grande che offre Whisper/Ollama | Il proprietario e la sua famiglia |
| **Portable «1.5b»** (b = beta) | Un solo PC Windows, tutto dentro **una cartella** (`AlisAI\`) creata accanto a un file `Installa AlisAI 1.5b.exe` | Amici del proprietario (beta tester) |

Il cervello è **ibrido**: modelli **locali** via Ollama (Qwen3 4B/8B/14B, gemma3 per le foto) e, a scelta, **IA esterna** (Claude, ChatGPT, Gemini, Groq, OpenRouter) con uno **scudo privacy** che oscura i dati personali prima dell'uscita e chiede conferma.

Numeri del progetto: **71 file Python (~19.500 righe)**, `index.html` ≈ 448 KB (monolite), ~12 moduli JS, ~83 strumenti registrati per il modello.

## 2. Architettura

- `alisai/core.py` — nucleo: client collegati (app web, PC, Telegram, Discord), coda, schede GPU disponibili, conferme.
- `alisai/brain.py` — ciclo LLM con strumenti; motori `OllamaHTTP` ordinati dal **Governor** (`governor.py`: QoS, caldo, VRAM, gioco in corso) e da un sistema di "lease" per bilanciare i carichi.
- `alisai/tools/` — registro strumenti (`@tool(...)`, `dangerous=True` ⇒ conferma). Moduli: casa, domotica, rete, tecnico, toolkit, web, memoria, archivio, servizi, unraid, n8n, pc, apprendimento.
- `alisai/server.py` — FastAPI/uvicorn: web, WebSocket, API (`/api/...`), wizard, terminale, MCP.
- `alisai/memory.py`, `mente.py`, `rebrain.py`, `grafo.py` — memoria (SQLite), fatti/regole/persone, riepiloghi notturni, grafo del "cervello".
- `alisai/voice.py` — ascolto (faster-whisper; opzionale OpenVINO su NPU Intel) e sintesi (Kokoro, Piper, Edge, Windows).
- Standalone: `avvia.py` (supervisore), `ollama_locale.py` (Ollama portabile con Job Object), `componenti.py` (download verificati SHA-256), `accesso.py` (Tailscale/VPN/tunnel Cloudflare), `config.py`.
- Web: `web/index.html` + `wizard.html` + `accesso.js`, `componenti.js`, `risorse.js`, `toolkit.js`, `pannelli.js`, `sezioni.js`, `mcp.js`, `modelli.js`, `modi.js`, `diario.js`, `vendor/xterm*` (terminale locale).
- Costruzione/deploy: `server/costruisci_beta.ps1` (copia + sostituzioni di testi neutri), `server/costruisci_avvio.ps1` (zip → `.cmd` e `.exe` con icona, compilato con `csc.exe` di Windows), `server/pubblica.ps1` (deploy sul NAS via ssh/tar + `docker restart`).

## 3. Portable: come si costruisce e si installa

1. `costruisci_avvio.ps1` produce **`Installa AlisAI 1.5b.exe`** (≈5,4 MB: stub C# + zip come risorsa) e un `.cmd` equivalente (base64 + PowerShell).
2. Al doppio clic: estrae in `AlisAI\` accanto al file (rifiuta cartelle temporanee/zip); se la cartella esiste già **aggiorna solo il codice**.
3. `INSTALLA.ps1`: Python **embeddable 3.12.10** (SHA-256 fissato), pip da wheel, dipendenze **con versioni fissate**, controllo import, Ollama portabile (digest GitHub), **nessun collegamento sul Desktop, nessuna modifica a registro/PATH**; disinstallare = cancellare la cartella.
4. Wizard di primo avvio (11 passi): benvenuto, nome, cervello (modello consigliato dal hardware), componenti facoltativi con pro/contro, voce, avatar, stile, accesso da fuori, **collegamenti** (Telegram, Discord, Gmail, Calendar, WhatsApp, Twitch, Alexa, Amazon, MQTT, IFTTT, openHAB, Hue, Shelly/Tasmota/WLED, Pi-hole, ntfy, UPnP) con mini-guida per ognuno, privacy/IA esterna, riepilogo e download.

## 4. Lavoro svolto nell'ultimo ciclo (cronologico, sintetico)

**Installer e portabilità** — risolti blocchi reali emersi in Windows Sandbox: Python che non partiva, VC++ runtime (DLL `msvcp140*` incluse), `Expand-Archive` assente (estrazione .NET), pip che rifiuta `python whl/pip` (bootstrap via `-c`), Ollama installer bloccato (passato a Ollama portabile), console che sembrava ferma (**QuickEdit disattivato**).
**Grafica** — modalità *mini* per tutti gli avatar, layout Sinapsi (grafo + chat senza sovrapposizioni), sottotitoli solo in mini, regole anti-sovrapposizione, tasto VOCE/muto.
**Voce** — ritenta Edge poi ripiega su Kokoro, avvisi se manca l'audio; saluto d'avvio con battute (stili brillante/dolce/sobria).
**Accesso da fuori** — Tailscale, VPN, tunnel Cloudflare (provato dal vivo), QR code, pagine di configurazione solo da locale.
**Componenti facoltativi** — Kokoro, Piper, visione (gemma3:4b), archivio (fastembed), Discord, **Accelerazione Intel (NPU/Arc via OpenVINO)**, Terminale PC; ognuno con download verificati e avvisi onesti.
**Risorse di casa** — altri PC con Ollama come motori aggiuntivi (solo IP privati), bilanciamento con il meccanismo esistente.
**Domotica oltre Home Assistant** — MQTT (client 3.1.1 scritto in casa), IFTTT, UPnP/DLNA, openHAB, Hue (API v2), Shelly/Tasmota/WLED, Pi-hole (v5/v6), notifiche ntfy.
**Toolkit IT** — pannello a destra con tasti personalizzabili: diagnostica, scansione della *propria* rete (strumenti interni), utilità offline (JSON, JWT, regex, hash, sottoreti…), **blocco note**, terminale PowerShell vero (ConPTY) e SSH; ambito delle scansioni limitato a reti locali o dichiarate; registro delle azioni. Alisa può usare tutto (con conferme).
**Personalizzazione UI** — `pannelli.js`: lucchetto (chiuso = bloccato, aperto = disposizione), pannelli spostabili/ridimensionabili/nascondibili per **ogni stile × layout**, **modalità magnetica** (bordi, centro, altri pannelli, guide, niente sovrapposizioni), annulla, copie con nome, esporta/importa; `sezioni.js`: gruppi delle Impostazioni richiudibili, riordinabili, a larghezza piena/metà. Il **mini ignora tutto**.
**MCP in entrambi i sensi** — *server* (`POST /mcp`, JSON-RPC, spento di base, chiave Bearer, gruppi sicuri di base) e *client* (stdio/HTTP, strumenti esterni con conferma per default, ambiente ripulito), ponte `mcp_stdio` per Claude Desktop.
**Identità** — logo/icone (.ico multi-misura, favicon, manifest PNG), collegamento «AlisAI» con icona dentro la cartella, installer `.exe` con icona.

## 5. Sicurezza e privacy — postura attuale

Buone pratiche già presenti:
- Download di modelli/voci/pacchetti con **SHA-256** e versioni fissate; modelli OpenVINO da repository ufficiale a revisione bloccata.
- Pagine di configurazione e wizard **solo da locale** (rifiuto di Host non locali e di intestazioni di inoltro: niente da tunnel/VPN).
- Terminale del PC: solo localhost + chiave; server MCP **spento di base**; strumenti pericolosi non esposti salvo scelta.
- Strumenti che escono da casa (IFTTT, ntfy, IA esterna) passano dallo **scudo privacy** e chiedono conferma.
- Scansioni di rete solo su reti dell'utente (o aggiunte con dichiarazione esplicita), con registro.
- Client MCP: ambiente del processo ripulito dalle chiavi, tetto di strumenti, risultati marcati come dati non fidati.
- Il pacchetto portable **non contiene dati, token o chiavi**; testi che nominavano hardware/persone di casa sono stati neutralizzati dal costruttore.

## 6. Cosa è stato verificato e cosa NO

Verificato (con evidenza):
- Server e progetto: **116/116 file identici** (hash). Pacchetto vs progetto: differiscono solo 8 file di testo neutrali e mancano 4 file del client PC (per scelta).
- Il pacchetto estratto **si avvia** in cartella isolata; pagine, wizard, `/mcp.js`, `/brand/*` rispondono 200; nessun errore nei log; tutti i `.py` compilano.
- Browser reale (istanza isolata): pannello Toolkit, blocco note (persistenza server-side), terminale vero via xterm, **trascinamenti e ridimensionamenti reali**, lucchetto, agganci/urti, mini intatto, riordino/larghezze delle Impostazioni.
- MCP con **SDK ufficiale 2.3**: il mio client ↔ un loro server stdio; il loro client ↔ il mio `/mcp` (handshake, 51 strumenti, chiamata vera, strumento pericoloso rifiutato).
- MQTT contro un **broker reale** (amqtt); UPnP: ricerca reale (ha trovato il router); OpenVINO: download+SHA, pipeline Whisper su CPU.

**NON verificato** (da considerare rischio aperto):
1. **Installazione completa su Windows pulito (Sandbox) con l'ultimo file** — l'ultima prova riuscita è precedente a molte modifiche (collegamenti, icona, lucchetto, MCP, QuickEdit).
2. **NPU/Arc Intel reali** (nessun portatile Intel a disposizione): solo codice, rilevamento e riserva su CPU.
3. TV UPnP, Hue, openHAB, Shelly/Tasmota/WLED, Pi-hole, ntfy su dispositivi **veri** (solo server finti).
4. Client MCP **HTTP/SSE** contro un server reale; Claude Desktop/Code reali contro `/mcp`.
5. Comportamento delle posizioni libere dei pannelli in **finestre ridimensionate** a lungo e su schermi a scala diversa (solo clamp verificato).
6. SmartScreen/antivirus con l'exe **non firmato** su PC diversi.

## 7. Rischi e debiti tecnici noti

- `index.html` è un **monolite da ~450 KB**: difficile da testare e rifattorizzare; molte funzioni dipendono da globali.
- La personalizzazione dei pannelli agisce con CSS `!important` e coordinate fisse: fragile rispetto a futuri cambi di layout; alla prima modifica "congela" tutti i pannelli visibili (scelta di semplicità).
- Test automatici **quasi assenti**: in 	ests/ ci sono solo due script di prova per Discord; ora esistono server/controlla.ps1 (sintassi) e server/prova_isolata.ps1 (istanza di prova), ma non c'è una suite automatica dell'interfaccia.
- Segnalazioni anonime dei beta tester: **il server ricevente non esiste** (l'invio è predisposto ma disattivato); aggiornamenti automatici **non** implementati.
- L'exe è un wrapper C# non firmato.
- Modelli 4B tendono a dichiarare azioni non eseguite (c'è un controllo `CLAIMS` che lo segnala).
- Discord vocale a volte instabile; la voce Edge dipende da internet.

## 8. Decisioni di prodotto da conoscere

- **Una sola cartella, niente sparpagliamento** nel sistema; nessun collegamento sul Desktop.
- **Tutto facoltativo e scelto dall'utente nel wizard**, con pro/contro (componenti, collegamenti, accesso da fuori, IA esterna).
- **Prudenza su modelli/pacchetti di origine incerta** (preferenza esplicita del proprietario): fonti ufficiali, hash, uscite limitate.
- **Mini non deve mai rompersi** per personalizzazioni.
- Stile «Minimal (for work)» = chat pulita senza effetti, pensato per l'ufficio.

## 9. Come riprodurre/ricostruire

```text
costruisci il file:   powershell -File server\costruisci_avvio.ps1      (produce Installa AlisAI 1.5b.exe e .cmd sul Desktop)
deploy sul server:    powershell -File server\pubblica.ps1  + riavvio del contenitore
prova isolata:        copiare alisai\ + config standalone in una cartella vuota, ALISAI_TOKEN=<test>, python -m alisai.server
```

Parametri utili del costruttore: `-Versione`, `-SegnalaUrl`/`-SegnalaChiave` (per abilitare le segnalazioni quando esisterà un ricevitore).

## 10. Domande che un revisore esterno potrebbe affrontare

1. Il modello di minaccia del **server MCP** e del **client MCP** è adeguato? (token unico Bearer, conferme, gruppi sicuri di base, prompt-injection dai risultati esterni).
2. La **mitigazione dei falsi "ho fatto"** dei modelli piccoli è sufficiente, o serve una verifica post-esecuzione per ogni strumento?
3. Come **testare automaticamente** il portable (Sandbox/VM headless con script) e la UI (Playwright) senza il monolite?
4. Strategia di **aggiornamento firmato** e di **segnalazioni** senza esporre un endpoint pubblico (GitHub Releases + tunnel con nome stabile?).
5. Conviene **spezzare `index.html`** in moduli (ES modules) e introdurre un layout engine unico al posto di CSS per-layout?
6. Per l'accelerazione **NPU/Arc**: valutare Whisper OpenVINO vs faster-whisper su GPU integrata; e un backend LLM OpenVINO per la chat (oggi solo Ollama).
7. Rischi di **supply chain** nei componenti scaricati a runtime (pip pinned senza hash, Ollama da GitHub con digest, modelli HF a revisione fissa): servono `--require-hashes`?

---
*Fine del resoconto. Nessun segreto è incluso; indirizzi e nomi privati sono stati omessi.*
