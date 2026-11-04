# Claude con il tuo abbonamento (senza chiave API)

AlisAI può usare l'app ufficiale **Claude Code** (`claude -p`) con il tuo abbonamento Pro/Max invece della chiave API.

## Cosa dicono le regole di Anthropic (letto il 2026-11-01)
- Fonte: code.claude.com/docs/en/legal-and-compliance e support.claude.com (articolo «Use the Claude Agent SDK with your Claude plan»).
- Il login con l'abbonamento (OAuth) è pensato per **uso ordinario e individuale** di Claude Code. Un solo utente (tu), programma ufficiale **non modificato**, login fatto **da te**: è un uso consentito.
- **Non** è consentito: offrire il login Claude ad altre persone, rivendere/condividere l'accesso, raccogliere o copiare le credenziali di altri. Quindi: questa funzione è solo per te; se un familiare o un amico vogliono Claude, ognuno col proprio abbonamento o la propria chiave.
- Le regole sull'uso programmatico (`claude -p`) sono cambiate più volte nel 2026 (credito mensile separato annunciato, poi messo in pausa il 15 giugno; aggiornamento del 7 ottobre sui crediti API per i piani Max/Team). Oggi `claude -p` consuma i limiti del tuo piano. **Può cambiare**: se un giorno smette di funzionare, torna a «Chiave API» nelle Impostazioni.
- Il piano Pro ha limiti d'uso a finestre di qualche ora: finiti quelli, Claude risponde con un messaggio chiaro e AlisAI avvisa; si riazzerano da soli.

## Limiti di questa modalità (voluti)
- **Solo risposte di testo**: il programma gira con `--tools ""`, senza file, MCP né comandi. Niente strumenti di AlisAI (meteo, ricerche, casa…), niente foto. Per quelli: modello locale o chiave API.
- Lo **scudo privacy** (`alisai/privacy.py`) agisce come sempre: esce solo la domanda attuale con i dati personali oscurati, conferma per documenti/dati sensibili, registro in Mente → «Registro delle uscite».
- AlisAI toglie `ANTHROPIC_API_KEY` dall'ambiente del programma, così non addebita mai l'API per sbaglio.

## Installazione sul server (una volta)
Il login lo fai **tu**: AlisAI non vede né salva password. Le credenziali restano in `/app/dati/claude_home` (sopravvivono agli aggiornamenti).

1. Entra nel contenitore:
   ```bash
   ssh -i %USERPROFILE%\.ssh\alisai_server root@192.168.1.10
   docker exec -it alisai bash
   ```
2. Installa Claude Code con l'installer ufficiale (verificato su code.claude.com/docs/en/setup il 2026-11-03), mettendolo nella cartella dei dati così non si perde quando il contenitore viene ricreato:
   ```bash
   export HOME=/app/dati/claude_cli && mkdir -p "$HOME"
   command -v curl >/dev/null || (apt-get update -qq && apt-get install -y -qq curl)
   curl -fsSL https://claude.ai/install.sh | bash
   "$HOME/.local/bin/claude" --version
   ```
   (AlisAI lo trova da solo in `/app/dati/claude_cli/.local/bin/claude`; in alternativa `CLAUDE_CLI=/percorso/claude` in `/app/.env`.)
3. Login con il TUO account (si apre un indirizzo da aprire nel browser del tuo PC, poi incolli il codice):
   ```bash
   export HOME=/app/dati/claude_cli CLAUDE_CONFIG_DIR=/app/dati/claude_home
   "$HOME/.local/bin/claude" auth login
   "$HOME/.local/bin/claude" auth status
   ```
   Alternativa: `claude setup-token` sul PC genera un token di un anno da mettere in `/app/.env` come `CLAUDE_CODE_OAUTH_TOKEN=...` (resta solo sul server, mai nel codice).
4. In AlisAI → Impostazioni → Servizio esterno: «Claude: come collegarsi» = **Il mio abbonamento Claude**, «Modello con l'abbonamento» = `sonnet` (consuma meno del più grande). Riavvia: `docker restart alisai`. «Quando usarlo» come preferisci (consiglio «Chiedimi ogni volta»).
5. Prova: scrivi «chiedi a Claude, spiegami la relatività in due frasi».

## Se qualcosa non va
- «Claude Code non è installato»: manca il programma o il percorso (`CLAUDE_CLI`).
- «Il login è scaduto o manca»: rifai il punto 3.
- «Hai finito i messaggi del tuo abbonamento»: attendi la riapertura della finestra d'uso (o passa a «Chiave API» per un po').
