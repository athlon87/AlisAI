# AlisAI su Discord (solo per il proprietario)

Il bot risponde **solo** all'utente Discord il cui ID è scritto nelle Impostazioni; chiunque altro viene ignorato senza risposta. È spento di default e si connette solo se l'interruttore è acceso.

## Cosa devi fare tu
1. Vai su https://discord.com/developers/applications → **New Application** → nome «AlisAI».
2. Menu **Bot** → attiva **Message Content Intent** (sotto «Privileged Gateway Intents») e salva. Lascia spento **Public Bot**.
3. Sempre in **Bot**: **Reset Token** → copia il token (non incollarlo in chat con nessuno, solo nell'app al passo 6).
4. Menu **OAuth2 → URL Generator**: spunta `bot`; permessi: *View Channels*, *Send Messages*, *Attach Files*, *Read Message History*. Apri l'URL generato e aggiungi il bot al tuo server. Per i messaggi privati basta che il bot condivida un server con te.
5. In Discord: **Impostazioni utente → Avanzate → Modalità sviluppatore** (acceso). Tasto destro sul tuo nome → **Copia ID utente**. (Facoltativo: tasto destro sul canale in cui vuoi parlargli → **Copia ID canale**.)
6. In AlisAI: **Impostazioni → Discord**: incolla il **Token del bot** (campo segreto, finisce nel file `.env` sul server), il tuo **ID utente**, l'eventuale **ID canale**, poi **Bot Discord acceso = Sì** e salva. Entro ~10 secondi il bot si connette (log: «Discord connesso come …»).
7. Scrivigli un messaggio privato, o nel canale scelto: risponde solo a te.

Per spegnerlo: **Bot Discord acceso = No** (si disconnette entro ~10 secondi). Se il token trapela: **Reset Token** nel portale e incolla il nuovo.

## Cosa fa
- Testo e allegati (file/foto fino a 20 MB) in ingresso; i file del NAS chiesti a parole («mandami il curriculum 2026») arrivano come allegato (max 8 MB).
- Conferme di sicurezza: rispondi **sì** o **no**.
- Scudo privacy come su Telegram: IBAN, carte, codice fiscale e password escono mascherati; i documenti riservati chiedono conferma prima dell'invio.
- Nella cronologia i messaggi hanno `canale = discord` (Rebrain li rilegge solo se è acceso l'interruttore dei messaggi di chat, come Telegram).

## Stanze vocali
- Con «Stanze vocali» acceso (Impostazioni → Discord) il bot ti segue: quando entri in una stanza vocale entra anche lui, quando esci esce. In chat: `/entra` e `/esci`.
- Ascolta **solo la tua voce** (quella degli altri viene scartata, mai trascritta); dopo 1 secondo di pausa trascrive la frase con Whisper sul server e risponde **a voce** nella stanza (la sentono tutti i presenti). Le risposte passano dallo scudo privacy (dati riservati mascherati) e i file non partono a voce: ti dice di chiederli in chat.
- **Impara dalla tua voce** (acceso): dalle tue frasi nascono ricordi (stesso filtro sui dati sensibili di Mente) e il tuo stile di voce (ritmo, volume, tono medio, in `dati/voce_profilo.json`, solo medie: l'audio non si salva mai).
- **Risponde solo se la chiami** (spento): risponde solo se dici «Alisa»; le altre frasi le ascolta per imparare.
- **Ascolta anche gli altri** (spento): trascrive in locale anche gli altri, ma il testo resta solo in RAM per 15 minuti (mai nel database; le frasi degli ospiti non vanno ai servizi di IA esterni, svanisce quando esce dalla stanza). Gli altri non danno mai comandi. Avvisa chi è nella stanza. «Alisa, riassumi cosa si è detto» lo riassume con il modello locale. Con questo acceso risponde solo se dici «Alisa».
- **Modalità ospite blindata** (`discord.ospiti`, accesa): un altro che dice «Alisa» riceve una risposta a voce, ma le sue frasi NON passano mai da `core.submit`, dagli strumenti, dalla casa, dai file o dalla memoria: rispondono un modello locale senza strumenti né dati e un filtro che rifiuta con frase fissa casa, file, dati personali e azioni. Le risposte passano dallo scudo privacy. Di ogni ospite si ricordano solo frasi generali, senza dati riservati (`dati/ospiti.json`), per rispondergli meglio. Solo tu (ID utente) puoi dare comandi.
- **Informazioni e azioni sul server** (`alisai/discord_admin.py`, solo il proprietario e le persone autorizzate, per ID; a voce con «Alisa, …» o scritte): chi c'è sul server e in quali stanze (nick leggibili), da quanto esiste un canale, da quanto una persona è in una stanza o nel server; spostare e silenziare membri (anche «per 5 minuti»; riattivare l'audio), scrivere / fissare l'ultimo messaggio / cancellare gli ultimi N messaggi (max 50, i fissati restano), creare e rinominare canali. Mai espellere, bannare, cambiare ruoli o cancellare canali. Chiedono conferma («sì»/«no», 45 s): silenziare, pulire messaggi, creare canali, rinominare e ogni scrittura fatta a voce. Interruttore `discord.admin`.
- **Una seconda persona autorizzata**: scrivi al bot `/collega usernameDiscord` (lo USERNAME esatto, unico su Discord, non il nick) e l'ID si salva; da lì ha gli stessi comandi tuoi (casa, file, azioni sul server) con i suoi ricordi. Impostazioni: `discord.utente2_id`, `discord.utente2_nome`.
- Permessi aggiuntivi del bot per le azioni: **Sposta utenti, Silenzia membri, Gestisci messaggi, Gestisci i canali**. Invito aggiornato (riapri e autorizza): `https://discord.com/oauth2/authorize?client_id=<ID-DELLA-TUA-APPLICAZIONE>&permissions=57781264&integration_type=0&scope=bot`. Serve anche «Server Members Intent» acceso nel portale (Bot → Privileged Gateway Intents).
- Permessi del bot nel server: oltre a quelli di prima servono **Connect**, **Speak** e **Use Voice Activity**. Se il bot non entra: portale → OAuth2 → URL Generator → aggiungi i tre permessi e riapri l'invito, oppure dai i permessi al ruolo del bot nelle impostazioni del server.
- Librerie (container): `PyNaCl davey discord-ext-voice-recv` (in `requirements-server.txt`). La ricezione audio è una libreria sperimentale: se Discord cambia il protocollo può smettere di ascoltare.

## Installazione sul server
La libreria `discord.py` è in `server/requirements-server.txt`: dopo `pubblica.ps1` serve installarla nel venv del container (`/app/.venv/bin/pip install -r requirements-server.txt`) e `docker restart alisai`.
