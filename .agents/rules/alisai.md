# Regole del progetto AlisAI (valgono sempre)

Leggi prima `AGENTS.md`, `RESOCONTO_AlisAI_1.5b.md` e `HANDOFF.md` nella radice del progetto. Qui le regole che non si discutono:

1. **L'interfaccia è `alisai/web/index.html` (scheletro) più i pezzi in `alisai/web/parti/` (oltre 600 KB in tutto): non leggerli mai tutti di fila.** Il server inserisce ogni pezzo dove trova il segnaposto `/*#parte nome*/`. Apri `docs/INDICE_index_html.md` per trovare funzioni e sezioni, poi usa Grep o leggi solo il pezzo o l'intervallo di righe che serve.
2. **Non toccare la modalità `mini`** quando cambi `pannelli.js`, `sezioni.js`, `toolkit.js` o i CSS: le disposizioni personalizzate devono essere ignorate nel mini.
3. **Segreti e dati:** non leggere né stampare `.env`, `dati/token*.txt`, `dati/account.json`; non cancellare niente in `dati/`; non mandare comandi reali a Home Assistant, ai dispositivi di casa o al server.
4. **Mai pubblicare sul server** (`server/pubblica.ps1`), mai riavviarlo e mai ricostruire il file da distribuire (`server/costruisci_avvio.ps1`) senza che l'utente lo chieda esplicitamente.
5. **File `.ps1`:** salvali in UTF-8 **con BOM** (altrimenti Windows PowerShell 5.1 rovina accenti e virgolette); non chiamare mai una funzione `R` (è un alias di `Invoke-History`); con una sola coppia in `Sostituisci` serve `@(, @(a, b))`.
6. **Dopo ogni modifica** lancia `powershell -File server\controlla.ps1` (sintassi Python e JavaScript). Per provare l'interfaccia usa `server\prova_isolata.ps1`, mai l'istanza vera.
7. **Risorse:** a interfaccia chiusa niente VRAM (`keep_alive=0`) e niente ascolto del microfono.
8. I testi per l'utente sono **in italiano**; il codice e i commenti seguono lo stile già presente (commenti in italiano, nomi italiani).
