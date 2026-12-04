# n8n + AlisAI (solo rete di casa)

n8n è il «cervello delle automazioni»: flussi del tipo *quando succede X, fai Y*. AlisAI ci parla in due sensi, sempre dentro casa.

## 1. Avviare n8n su Unraid
```bash
scp -i %USERPROFILE%\.ssh\alisai_server server\n8n_avvia.sh root@192.168.1.10:/tmp/
ssh -i %USERPROFILE%\.ssh\alisai_server root@192.168.1.10 "bash /tmp/n8n_avvia.sh"
```
- Si apre su `http://192.168.1.10:5678` (alla prima apertura n8n chiede di creare l'account proprietario).
- La porta è legata all'indirizzo LAN: **non aprire nessuna porta sul router**. Telemetria, aggiornamenti e modelli online di n8n sono spenti.
- Dati su SSD in `/mnt/cache/appdata/n8n` (l'array non viene svegliato).
- Per rifare il contenitore (es. nuova versione): `bash n8n_avvia.sh --ricrea` (i flussi restano nel volume).

## 2. n8n → AlisAI (evento in ingresso)
In n8n aggiungi un nodo **HTTP Request**:
- Metodo `POST`, URL `http://192.168.1.10:8765/api/n8n/evento`
- Header `X-AlisAI-Token` = il token n8n (si legge in AlisAI → pagina **Flussi**, solo come proprietario; è anche in `dati/token_n8n.txt`). È diverso dal token dell'app.
- Corpo JSON:
```json
{"titolo": "Backup", "testo": "Backup notturno completato", "gravita": "info"}
```
`gravita`: `info` (nel riepilogo del mattino), `attenzione` (Telegram senza suono, di notte aspetta il riepilogo), `grave` (subito, con suono). Facoltativi: `chiave` (per non ripetere lo stesso avviso), `ripeti_h`.

Cosa fa AlisAI: accetta solo da indirizzi di casa, max 30 eventi al minuto, passa il testo dallo **scudo privacy** (email, telefoni, IBAN, indirizzi… diventano segnaposto) e lo inoltra come avviso. Se contiene IBAN, carte, codice fiscale, chiavi, nomi e cognomi o riferimenti a documenti riservati **non esce verso Telegram**: resta solo nell'app (nessuno può confermarlo da un flusso automatico).

## 3. AlisAI → n8n (lancio di un flusso)
1. In n8n crea un flusso con nodo **Webhook** (metodo POST) e attivalo: copia il *percorso di produzione* (es. `/webhook/luci-sera`).
2. In AlisAI → Impostazioni → **n8n**: indirizzo `http://192.168.1.10:5678` e flussi `luci_sera=/webhook/luci-sera;backup=/webhook/backup`.
3. Basta dire «lancia il flusso luci_sera»: AlisAI **chiede sempre conferma**, manda a n8n solo i dati necessari (oscurati dallo scudo; con conferma se c'è qualcosa di sensibile) e riporta la risposta.

Sono ammessi solo indirizzi della rete locale (IP privati o nomi che puntano a IP privati): niente internet, niente redirect.
Il corpo che riceve n8n: `{"fonte": "alisai", "flusso": "<nome>", "dati": "<testo>"}`.

## 4. Flussi di sorveglianza
`server/n8n_flussi_sicurezza.js` crea due flussi, senza credenziali nuove:
- **Guardia porte** (ogni ora): avvisa se su router o server risponde una porta che deve restare chiusa. Nessun dato esce di casa.
- **Bollettini di sicurezza** (ogni mattina alle 8:30): legge i bollettini pubblici di n8n, Vaultwarden, Immich, Home Assistant e AdGuard Home su GitHub e l'ultima RouterOS stabile da MikroTik. Fa solo letture e avvisa una volta per ogni novità alta o critica.

Si lanciano anche a mano con `POST /webhook/alisai-guardia-porte` e `POST /webhook/alisai-bollettini`. Per reinstallarli: esporta i flussi, esegui lo script dentro il contenitore, importa il risultato, usa `n8n publish:workflow --id=...` e riavvia n8n. L'esportazione contiene il token: va cancellata subito.

## Prove rapide
```bash
curl -X POST http://192.168.1.10:8765/api/n8n/evento -H "X-AlisAI-Token: <token>" -H "Content-Type: application/json" -d "{\"testo\":\"Prova da n8n\",\"gravita\":\"info\"}"
```
Attenzione: un nodo n8n che contiene credenziali (Gmail, banca…) le salva dentro n8n: tienile fuori dai flussi che passano da AlisAI.
