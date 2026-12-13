# Dispositivo XiaoZhi (faccino ESP32) collegato ad Alisa

Codice: `alisai/xiaozhi.py` (registrato in `alisai/server.py`). Spento di serie: si accende con
`xiaozhi: attivo: true` in `dati/config_utente.yaml` (opzionale `xiaozhi: utente: <nome>` per i ricordi di quella persona).
Solo rete di casa (richieste da tunnel o indirizzi pubblici vengono rifiutate). Nessun pacchetto nuovo (Opus via PyAV).

## Come funziona
1. Il dispositivo chiede `http://<server>:<porta>/xiaozhi/ota/`; Alisa risponde con `ws://<server>:<porta>/xiaozhi/v1/` e un codice derivato (non la chiave vera).
2. Audio Opus 16 kHz dal microfono -> trascrizione di Alisa -> cervello -> voce di Alisa -> Opus 24 kHz, frase per frase.
3. Il faccino prende l'espressione dall'emoji nella risposta o dal tono del testo (nomi usati: neutral, happy, laughing, sad, angry, surprised, thinking, winking, cool, embarrassed, sleepy, confused, loving, funny: la lista del firmware va verificata sul dispositivo).
Prova senza dispositivo: istanza isolata + `tests\prova_xiaozhi_dispositivo.py frase.wav`.

## Voce, volume e batteria
Opzioni sotto `xiaozhi:` (valori di serie): `volume: 85`, `equalizzatore: true`, `luminosita: 70`, `luminosita_minima: 5`, `attenua_dopo_s: 30`.
L'attenuazione vale finché il dispositivo è collegato; in Standby ci pensa il firmware (solo a batteria).
`risveglio_vocale: true` = «Hey Alisa»/«OK Alisa» riconosciuti dal server, solo mentre il dispositivo è già in ascolto.
Copia di sicurezza della memoria originale: fuori dal progetto (contiene la password del Wi-Fi); si rimette con
`esptool --port <porta> write-flash 0 <file.bin>`.

## Collegare il dispositivo (SOLO dopo ok dell'utente)
Il firmware ufficiale ha un campo «Custom OTA URL» nella pagina di configurazione Wi-Fi (rete aperta `Xiaozhi-XXXX`, indirizzo 192.168.4.1, sezione avanzata). Si scrive lì `http://<ip-server>:<porta>/xiaozhi/ota/`. Non serve riflashare, ma la doc non dice come far rientrare nella configurazione un dispositivo già collegato al Wi-Fi: da verificare (tasti del modello o cancellazione Wi-Fi).

## Ripristinare il firmware/servizio originale
- Svuotare il campo «Custom OTA URL» nella stessa pagina (il dispositivo torna al server di serie del firmware); se il campo non c'è più: ripristino completo riflashando il firmware ufficiale xiaozhi-esp32 dalla pagina Releases del progetto (github.com/78/xiaozhi-esp32), con la procedura del produttore del dispositivo.
- Dal lato Alisa basta rimettere `xiaozhi: attivo: false`: le rotte rispondono 404.
