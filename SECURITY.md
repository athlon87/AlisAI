# Come segnalare una vulnerabilità

Grazie per aiutare a rendere AlisAI più sicura.

## Come segnalare
- **Non aprire una issue pubblica** per una vulnerabilità.
- Usa la funzione *Report a vulnerability* di GitHub (scheda *Security* del repository).
- Indica: versione di AlisAI, sistema operativo, passi per riprodurre il problema, effetto (che cosa si ottiene) e, se puoi, una proposta di correzione.
- Non allegare dati personali tuoi o di altri, e non inserire chiavi o token reali: mascherali.

## Cosa aspettarti
- Una prima risposta entro 7 giorni (è un progetto di una persona sola, può capitare un po' di ritardo).
- Una correzione, se il problema è confermato, nel rilascio successivo; per i problemi gravi in un rilascio dedicato.
- Se vuoi, il tuo nome nelle note di rilascio (dillo nella segnalazione). Chiedo di aspettare la correzione prima di divulgare i dettagli (di norma 90 giorni al massimo).

## Cosa rientra
Autenticazione e accesso all'interfaccia web e ai WebSocket, lettura/scrittura di file fuori dalle cartelle consentite, esecuzione di comandi non confermati, richieste verso indirizzi interni (SSRF), iniezione di comandi tramite testi letti dal web o dai documenti, esposizione di chiavi o dati personali, cross-site scripting nell'interfaccia.

## Cosa non rientra
Problemi che richiedono già l'accesso al computer dell'utente con i suoi privilegi, risposte sbagliate del modello di linguaggio senza effetti sulla sicurezza, vulnerabilità nei programmi di terzi (segnalale ai loro autori), attacchi di forza bruta contro una chiave scelta debole dall'utente.

## Consigli per chi la installa
- Lasciala in ascolto solo sul computer (impostazione di base) o dietro una VPN. Non aprire la porta sul router.
- Non condividere la chiave di accesso; se pensi che sia trapelata, cancella `dati/token.txt` e riavvia (se ne crea una nuova).
- Tieni le funzioni di controllo del PC e dei comandi spente se non ti servono; AlisAI chiede comunque conferma prima di eseguirli.
