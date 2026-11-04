# AlisAI per Android: installazione

Il file è `C:\AlisAI\android\AlisAI.apk`. L'app è un guscio: mostra l'AlisAI di casa (sul server Server) attraverso Tailscale. Nessuna porta aperta sul router, nessun servizio esterno, nessun tracker.

## Prima cosa da fare, una volta sola, sul server (serve il tuo ok)
Il microfono sul telefono funziona solo con un indirizzo `https://`. Tailscale lo fornisce gratis.

1. Console Tailscale (login.tailscale.com) → **DNS**: controlla che **MagicDNS** sia acceso e premi **Enable HTTPS** (certificati).
2. Su Unraid, terminale (o `ssh -i %USERPROFILE%\.ssh\alisai_server root@192.168.1.10`):
   ```
   tailscale serve --bg --https=8443 http://127.0.0.1:8765
   tailscale serve status
   ```
   `status` mostra l'indirizzo, del tipo `https://server.tua-tailnet.ts.net:8443`. Quello è l'indirizzo da dare all'app.
   Per togliere tutto: `tailscale serve --https=8443 off`.
3. L'indirizzo è raggiungibile solo dai dispositivi della tua rete Tailscale (non è "funnel", non è pubblico).

## Installare sul telefono
1. Collega il telefono al PC con il cavo e copia `AlisAI.apk` nella cartella Download del telefono (oppure mandalo a te stesso con un metodo privato, per esempio Taildrop di Tailscale).
2. Sul telefono apri **File** → Download → tocca `AlisAI.apk`.
3. Android chiede di consentire l'installazione da questa fonte: consenti (solo per l'app File), poi **Installa**. Il messaggio "app non verificata" è normale: l'app l'ho firmata io con una chiave mia, non è nel Play Store.
4. Controlla che **Tailscale** sia acceso sul telefono.

## Prima apertura
1. Apri **AlisAI**. Compila:
   - **Indirizzo**: quello di `tailscale serve status` (es. `https://server.tua-tailnet.ts.net:8443`)
   - **Utente**: il tuo nome (es. `tommaso`)
   - **Token**: lo stesso che usi sul PC (nel file `Desktop\AlisAI.cmd` (la parte dopo `token=` fino al `&`), oppure in `/app/dati/token.txt` nel container `alisai`)
2. Premi **COLLEGA**. L'app prova a raggiungere il server, ti chiede il **permesso del microfono** (consenti) e apre AlisAI.
3. Le volte dopo si collega da sola. Per cambiare indirizzo/utente/token: all'apertura premi **Cambia impostazioni** nei primi secondi.
   Se l'app è già dentro AlisAI e vuoi cambiare tutto: Impostazioni Android → App → AlisAI → Archiviazione → **Cancella dati**.

## Se qualcosa non va
- «Casa non raggiungibile»: Tailscale è spento sul telefono, o Server è spento.
- Il microfono non parte: indirizzo `http://` invece di `https://` (vedi sopra), oppure permesso negato: Impostazioni → App → AlisAI → Autorizzazioni → Microfono.
- Schermata con errore di certificato: HTTPS non abilitato nella console Tailscale (punto 1).

## Privacy
- Indirizzo, utente e token restano sul telefono (backup Android disattivato per l'app). Il token viaggia nella parte `#…` dell'indirizzo, che non viene mai inviata in rete né scritta nei log del server.
- L'app accetta solo indirizzi della rete Tailscale (`*.ts.net` o `100.x`).
- Tutto il traffico passa nel tunnel cifrato di Tailscale.

## Per chi ricostruisce l'app (io o Claude)
- Strumenti: `C:\AndroidTools` (JDK 21, Android SDK 35). Chiave di firma: `C:\AndroidTools\keystore\` (**copiala in un posto sicuro**: se la perdi, per aggiornare l'app dovrai disinstallarla e rifare la configurazione). Mai nel progetto.
- Ricostruire: `powershell -ExecutionPolicy Bypass -File C:\AlisAI\android\costruisci_apk.ps1`
- Progetto: `android\app` (Capacitor 7; pagina di configurazione in `www\index.html`; l'interfaccia vera è `alisai/web/index.html`, caricata dal server, quindi gli aggiornamenti dell'interfaccia NON richiedono un nuovo APK).
