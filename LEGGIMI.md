# Guida: installare e avviare AlisAI 2.0.1b

Questa guida vale per la versione **2.0.1b**. AlisAI è una beta: se un passo non funziona, guarda [Se qualcosa non va](#se-qualcosa-non-va).

Scegli la tua strada:

- [A. Un solo PC Windows](#a-un-solo-pc-windows): la più semplice, per provarla subito.
- [B. Server di casa con Docker](#b-server-di-casa-con-docker): per averla sempre accesa.

## A. Un solo PC Windows

### Cosa serve
- Windows 10 o 11.
- Circa 10 GB liberi e la connessione a internet durante l'installazione.
- Una scheda video NVIDIA con almeno 8 GB è consigliata. Funziona anche senza, con un modello più piccolo e più lento.
- Microfono e casse, se vuoi parlarle (facoltativi).
- Python 3.12, solo per preparare il pacchetto: si scarica da [python.org](https://www.python.org/downloads/).

### Passi
1. **Scarica il codice.** Dalla pagina del progetto scarica lo zip di questa versione e decomprimilo in una cartella, per esempio `C:\AlisAI-codice`.
2. **Prepara il pacchetto.** Apri PowerShell in quella cartella ed esegui questi due comandi, uno alla volta:

   ```powershell
   py -3.12 -m venv .venv
   ```

   ```powershell
   powershell -ExecutionPolicy Bypass -File server\costruisci_beta.ps1 -Dest "$env:USERPROFILE\Desktop\AlisAI" -Versione 2.0.1b
   ```

   Sul Desktop compare la cartella `AlisAI`. Attenzione: se sul Desktop c'è già una cartella con quel nome, lo script ne cancella il contenuto. Usa un nome nuovo.
3. **Installa.** Apri la cartella `AlisAI` e fai doppio clic su `INSTALLA.cmd`. Ci vogliono 10–20 minuti: scarica da internet Python, i componenti e Ollama (il motore dei modelli) e li mette **dentro la cartella**. In Windows non installa niente.
4. **Configura.** Alla fine AlisAI si apre da sola con la procedura guidata: scegli nome, modello, voce, volto, carattere e colori. Poi scarica il modello (qualche GB) e si riavvia.
5. **Usala.** Dalla volta dopo basta `AVVIA.cmd`. Lascia aperta la finestra nera: è il suo cuore. Premi il microfono e parla, oppure scrivi.

Dentro la cartella trovi anche `LEGGIMI.txt`, con le istruzioni d'uso di tutti i giorni.

### Toglierla
Cancella la cartella `AlisAI`: nel resto di Windows non resta niente. In alternativa usa `DISINSTALLA.cmd`, che mostra cosa occupa e cancella solo dopo il tuo sì.

## B. Server di casa con Docker

Adatta a Unraid, a un NAS o a un computer Linux con Docker.

1. **Scarica il codice** su un PC Windows, come al passo 1 della strada A.
2. **Prepara il pacchetto.** In PowerShell, nella cartella del codice:

   ```powershell
   py -3.12 -m venv .venv
   ```

   ```powershell
   powershell -ExecutionPolicy Bypass -File server\costruisci_docker.ps1 -Versione 2.0.1b -Zip "$env:USERPROFILE\Desktop\AlisAI-Docker.zip"
   ```

   Sul Desktop compare `AlisAI-Docker.zip`.
3. **Portalo sul server** e decomprimilo.
4. **Avvia.** Da terminale, dentro la cartella:

   ```
   docker compose up -d
   ```

5. **Apri il browser** su `http://127.0.0.1:8765` dallo stesso computer. La prima volta parte la procedura guidata. La chiave di accesso viene salvata in `dati/token.txt`.

Per sicurezza la porta è aperta solo sul computer che ospita il contenitore. Per usarla dal telefono o da fuori casa entra con una VPN tua (per esempio Tailscale). Non aprire mai la porta sul router. I dettagli sono nel file `LEGGIMI.txt` dentro il pacchetto.

Su **Unraid** c'è anche la strada manuale, campo per campo: [server/INSTALLA_SU_UNRAID.md](server/INSTALLA_SU_UNRAID.md).

## Collegare la casa (facoltativo)
Se hai Home Assistant, crea lì un *token di accesso a lunga durata* (Profilo → Sicurezza). Poi, nelle Impostazioni di AlisAI, sezione **Casa**, inserisci l'indirizzo di Home Assistant e il token. Senza Home Assistant funziona lo stesso: mancano solo i sensi e i comandi della casa.

## Dove stanno i tuoi dati
- Tutto quello che è tuo (memoria, impostazioni, chiavi) sta nella sottocartella `dati` e nei file `config.yaml` e `.env`, sul tuo computer.
- Nel codice non c'è e non deve entrare niente di una casa o di una persona precisa.
- Prima di dare a qualcuno la tua cartella, o una sua copia, togli `dati`, `config.yaml` e `.env`.

## Se qualcosa non va
- **Non risponde, o dice che non c'è un modello.** Il modello potrebbe essere ancora in download: AlisAI lo dice con la percentuale.
- **Vuoi rifare la configurazione.** Usa `RIFAI_CONFIGURAZIONE.cmd`, oppure dall'interfaccia la voce per rifare la procedura guidata.
- **Risposte lente.** Scegli un modello più piccolo nella procedura guidata.
- **Vuoi capire cosa è successo.** Il file `dati\alisai.log` lo racconta. Prima di allegarlo a una segnalazione controlla che non contenga dati tuoi.
- **Lo script di preparazione si ferma.** Controlla di aver eseguito prima il comando `py -3.12 -m venv .venv` e di essere nella cartella del codice.

## Cosa non è stato provato
Questa è una beta sperimentale. La strada A (un PC Windows) è quella più usata. La strada B e il pacchetto per Mac (`server\costruisci_mac.ps1`) sono meno collaudati: se li provi, una segnalazione su come è andata è un aiuto vero.
