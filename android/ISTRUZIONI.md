# AlisAI per Android

L'app è un **guscio**: apre sul telefono l'AlisAI che gira già sul tuo PC o sul tuo server. Da sola non fa niente: senza un AlisAI acceso da qualche parte non c'è nulla da mostrare. Non contiene modelli, dati o indirizzi già impostati.

## Cosa serve
- **AlisAI già installato e funzionante** su un PC o su un server (vedi la guida nella pagina principale del progetto).
- **Tailscale**, gratuito per uso personale, sul computer dove gira AlisAI **e** sul telefono, con lo stesso account. Oggi è l'unico modo in cui l'app si collega: accetta solo indirizzi Tailscale (`*.ts.net`). Con altre VPN, con l'indirizzo della rete di casa o con un link Cloudflare l'app non funziona: usa il browser del telefono.
- **Android 6 o più recente**, con «Android System WebView» aggiornato dal Play Store.

## 1. Preparare l'indirizzo (una volta sola)
Serve un indirizzo `https://`: senza, il microfono non funziona e l'app non riesce a collegarsi. Tailscale lo fornisce gratis.

1. Apri la console di Tailscale (login.tailscale.com) → **DNS**. Controlla che **MagicDNS** sia acceso e premi **Enable HTTPS**. Attenzione: il nome del computer e quello della tua rete finiscono in un registro pubblico dei certificati. Da soli non fanno entrare nessuno, ma scegli un nome che non dica chi sei.
2. Accendi il collegamento:
   - **AlisAI su un PC Windows:** Impostazioni → Avanzate → **Accesso da fuori** → Tailscale. L'indirizzo compare lì.
   - **AlisAI su un server:** nel terminale del server, dove è installato Tailscale:

     ```
     tailscale serve --bg --https=8443 http://127.0.0.1:8765
     ```

     ```
     tailscale serve status
     ```

     Il secondo comando mostra l'indirizzo. Per togliere tutto: `tailscale serve --https=8443 off`.
3. L'indirizzo ha questa forma: `https://server.tua-rete.ts.net:8443`. Lo raggiungono solo i dispositivi della tua rete Tailscale: non è pubblico e non devi aprire porte sul router.

Usa il nome che finisce con `.ts.net`, non il numero `100.x`: il certificato `https://` vale solo per il nome.

## 2. Installare l'app
L'app **non è nel Play Store**: si installa dal file `AlisAI.apk`. Scaricalo solo dalla pagina dei rilasci del progetto.

1. Scarica `AlisAI.apk` con il telefono e aprilo (File → Download).
2. Android chiede di consentire l'installazione da questa fonte: consenti solo per l'app che stai usando, poi **Installa**. A installazione finita puoi togliere il consenso.
3. Android, o Play Protect, può avvisare che non conosce lo sviluppatore: succede con le app fuori dal Play Store. Se vuoi essere sicuro che il file sia quello giusto, confronta il suo codice SHA-256 con quello scritto nella pagina del rilascio. Su Windows:

   ```powershell
   Get-FileHash .\AlisAI.apk
   ```

Non ci sono aggiornamenti automatici: una versione nuova si installa sopra la vecchia, senza perdere le impostazioni. Le novità dell'interfaccia arrivano invece dal tuo AlisAI, senza cambiare l'app.

## 3. Prima apertura: si inquadra un codice
1. Accendi **Tailscale** sul telefono.
2. Sul PC apri AlisAI → **Impostazioni** → **Collega un telefono** e scegli di chi è il telefono. «È il mio telefono» dà accesso completo, compresi servizi e impostazioni.
3. Apri l'app **AlisAI**, premi **Inquadra il codice** e punta il telefono verso lo schermo. Consenti fotocamera e microfono.

Non c'è niente da copiare. Il codice vale una volta sola e 5 minuti, e non contiene le chiavi. Dalla volta dopo l'app si apre da sola. Se la fotocamera non va, premi **Non posso inquadrarlo** e scrivi l'indirizzo e il codice che vedi sotto il QR.

La prima volta il PC può chiederti l'indirizzo del punto 1: poi lo ricorda.

Serve un AlisAI più recente della 2.0b (il ramo `main`): se in Impostazioni non vedi **Collega un telefono**, aggiorna prima quello.

## Se qualcosa non va
- **«AlisAI non risponde» o «Casa non risponde».** Tailscale è spento sul telefono, AlisAI o il suo computer sono spenti, oppure l'indirizzo è sbagliato. Prova lo stesso indirizzo nel browser del telefono.
- **«Questo non è il codice di AlisAI».** Inquadra quello di Impostazioni → Collega un telefono.
- **«Codice sbagliato, scaduto o già usato».** Creane uno nuovo sul PC.
- **AlisAI chiede un token.** Premi «Usa il codice QR» o «Entra con il codice».
- **Errore di certificato nel browser.** Manca **Enable HTTPS** nella console di Tailscale.
- **Il microfono non parte.** Controlla che l'indirizzo cominci con `https://` e il permesso: Impostazioni di Android → App → AlisAI → Autorizzazioni → Microfono.
- **«App non installata».** C'è già un AlisAI firmato con un'altra chiave, per esempio costruito da te: disinstallalo e riprova (dovrai rifare la configurazione).

## Privacy
- Indirizzo, utente e chiavi restano nella memoria dell'app, esclusi dal backup di Android, e vanno solo al tuo AlisAI.
- Il codice QR viene letto sul telefono: le immagini della fotocamera non escono. Il lettore è jsQR (licenza Apache 2.0).
- L'app non ha pubblicità né tracciamento e non manda niente a chi la sviluppa.
- Il traffico passa nel collegamento cifrato di Tailscale.
- Permessi richiesti: internet, microfono e fotocamera (solo per il QR).

## Costruirla da soli (per chi programma)
È un progetto Capacitor 7 nella cartella `app`: la pagina iniziale è `www/index.html`, il resto arriva da AlisAI. Servono Node.js, JDK 21 e Android SDK 35, con `JAVA_HOME` e `ANDROID_HOME` impostati. Da `android/app`:

```powershell
npm ci
```

```powershell
npx cap sync android
```

```powershell
cd android
```

```powershell
.\gradlew.bat assembleDebug
```

Il file è in `app/build/outputs/apk/debug/`, firmato con una chiave di prova del tuo computer: non si installa sopra l'app ufficiale. `costruisci_apk.ps1` prepara invece la versione firmata per la pubblicazione e vuole una chiave propria: i percorsi da adattare sono in cima allo script e in `app/android/app/build.gradle`. La chiave di firma non va mai messa nel progetto.
