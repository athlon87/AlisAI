# Ricevitore delle segnalazioni anonime (server Unraid)

Riceve i riepiloghi (già oscurati) mandati da chi usa AlisAI beta con il consenso acceso. Serve solo per migliorare il programma.

## Cosa fa e cosa NON fa
- Un solo indirizzo: `POST /api/segnalazioni` con la chiave nell'intestazione `X-AlisAI-Chiave`. Niente pagine, niente accesso all'app.
- Salva file JSON in `dati/segnalazioni/<giorno>/` (al massimo 5000, i più vecchi si cancellano). Non salva indirizzi IP.
- Dimensione massima 200 KB, schema fisso, secondo oscuramento di ogni testo, limiti di frequenza (per codice e per indirizzo).
- Li leggi nell'app: Impostazioni -> Avanzate -> Segnalazioni -> «Segnalazioni ricevute», oppure aprendo i file.

## Avvio (stessa immagine di AlisAI, contenitore a parte)
Su Unraid, terminale:

    docker run -d --name alisai-ricevitore --restart unless-stopped \
      -p 8780:8780 -v /mnt/cache/alisai_ssd/app:/app -v /mnt/cache/alisai_ssd/dati:/app/dati \
      -e ALISAI_RICEVITORE_PORT=8780 --entrypoint /app/.venv/bin/python -w /app \
      $(docker inspect alisai --format '{{.Config.Image}}') -m alisai.ricevitore

Alla prima partenza crea la chiave in `dati/chiave_ricevitore.txt` (stessa cartella dati dell'app: si legge dall'app). Per scegliere
tu la chiave: variabile `ALISAI_RICEVITORE_CHIAVE`.

## Come raggiungerlo da fuori casa (scelta tua, con rischi diversi)
1. **Cloudflare Tunnel** (consigliato): nessuna porta aperta sul router; il tunnel punta a `http://192.168.1.10:8780` e dà un indirizzo https.
2. **Tailscale Funnel** sulla porta 8780: https pubblico senza aprire il router.
3. Porta aperta sul router: sconsigliato.
Poi costruisci la beta con l'indirizzo e la chiave:

    powershell -File server\costruisci_beta.ps1 -SegnalaUrl https://tuo-indirizzo -SegnalaChiave LA_CHIAVE

Il consenso nella beta resta SPENTO finché chi la usa non lo accende (Impostazioni -> Segnalazioni).
La chiave sta nella beta: chiunque la apra può mandare segnalazioni (sono limitate e ripulite), ma non può leggere nulla. Se viene abusata cambia la chiave
e ricostruisci la beta.
