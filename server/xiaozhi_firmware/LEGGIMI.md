# Firmware XiaoZhi con «Hey Alisa» (scheda Spotpear ESP32-S3 1.28" rotonda)

Base: `github.com/78/xiaozhi-esp32`, etichetta `v2.4.2` (commit e8d8a401). Compilatore: ESP-IDF v6.0.2.
Le nostre modifiche stanno in `alisa.patch`:
- parola di risveglio personalizzata «hey alisa» (modello inglese MultiNet7), anche da Standby;
- scorrimento su/giù = volume, destra/sinistra = luminosità, tocco breve = ascolta;
- volume massimo 90 (oltre distorce);
- si appisola anche con il cavo attaccato;
- a riposo da 30 s: luce bassa e disegno «sleepy» (pisolino animato); il server chiude la conversazione dopo 20 s di silenzio;
- lo schermo si abbassa dopo 30 s, ma il dispositivo non va in sonno profondo (altrimenti non sente il nome): la batteria dura meno;
- `scripts/build.py`: su Windows avvia `idf.py` tramite Python.

Se le direzioni dello scorrimento risultano invertite, cambiare segno a `SWIPE_UP_SIGN` / `SWIPE_RIGHT_SIGN` nel file della scheda.

## Seconda scheda: Spotpear ESP32-S3 1,54" quadrata («MuMa»)
Stessa patch, compilazione con `spotpear/sp-esp32-s3-1.54-muma`. Il tocco si accende solo se il sensore risponde; senza tocco
il tasto BOOT fa tutto (un tocco: ascolta; doppio: volume; lungo: luce). Prima volta: cancellare la zona 0x9000-0xcfff
(`erase-region 0x9000 0x4000`), poi scrivere i cinque pezzi e configurare Wi-Fi e indirizzo OTA di Alisa dalla pagina del dispositivo.

## Terza scheda: Waveshare ESP32-S3-Touch-AMOLED-2.16 (480x480, tocco, batteria)
Stessa patch, compilazione con `waveshare/esp32-s3-touch-amoled-2.16`. Scorrimento verso il basso = volume più alto, verso sinistra = più luce (invertiti su richiesta),
tocco breve = ascolta; nessuno spegnimento automatico (PWR tenuto 4 s lo spegne). Avatar più grande:
aggiungere `360` in coda al comando del pacchetto immagini. L'indirizzo OTA di Alisa va messo in `CONFIG_OTA_URL` del solo
`sdkconfig` locale (mai nel progetto), così il dispositivo non contatta il cloud ufficiale; il Wi-Fi si configura da capo.

## Citofono (tutte le schede)
`main/campanello.cc`: a riposo il dispositivo chiede ogni 2 s a `/xiaozhi/campanello` (stesso server dell'indirizzo OTA, con la
chiave del dispositivo). Se hanno suonato si sveglia, suona (uno solo parla), mostra scritta e fotografie per 25 s; un tocco o
BOOT chiude. Lato server: `alisai/campanello.py`, agganciato ai sensi di casa; si spegne con `xiaozhi.citofono: false`.

## Compilare
Nella copia del firmware: `git apply <percorso>/alisa.patch`, poi con l'ambiente ESP-IDF attivo (cartelle dal percorso corto):

    python scripts/build.py spotpear/sp-esp32-s3-1.28-box --name sp-esp32-s3-1.28-box --language it-IT

Pacchetto immagini + voce (avatar e parole di risveglio):

    .venv\Scripts\python.exe server\prepara_avatar_xiaozhi.py <uscita> <firmware>\build\generated_assets.bin

## Scrivere sul dispositivo
Solo questi cinque pezzi. Mai il file unico `merged-binary.bin` e mai la zona 0x9000 (Wi-Fi e indirizzo di Alisa).

    esptool --chip esp32s3 --port <porta> --baud 921600 write-flash --flash-mode dio --flash-size 16MB --flash-freq 80m ^
      0x0 bootloader.bin 0x8000 partition-table.bin 0xd000 ota_data_initial.bin 0x20000 xiaozhi.bin 0x800000 assets.bin

Poi sul server, in `dati/config_utente.yaml`: `xiaozhi: firmware_alisa: true` (il server non cambia più volume e luce,
e mentre parla chiede il disegno con la bocca che si muove) e riavviare.

## Tornare indietro
Ripristinare la copia completa fatta prima: `esptool --port <porta> write-flash 0 <copia.bin>`, e togliere `firmware_alisa`.

## Microfono muto

- Mentre Alisa è in una stanza vocale Discord i microfoni sono muti (impostazione `xiaozhi.muto_su_discord`, accesa di base); in alto compare «Muto Discord».
- Dal tasto: BOOT tenuto premuto (sull’AMOLED anche il terzo tasto) spegne e riaccende il microfono; la scelta resta dopo lo spegnimento. In alto compare «Muto».
- Sul quadrato la luminosità passa a tre colpi di BOOT.
- Il citofono avvisa anche da muto.

## VPN fuori casa (solo AMOLED)

- Componenti dal registro Espressif: `esphome/wireguard` 0.4.8 e `esphome/libsodium` 1.10021.12 (versioni fisse in `main/idf_component.yml`).
- In casa il dispositivo parla col server direttamente; se non lo raggiunge apre la VPN verso il router (`main/vpn.cc`). Fuori casa chiede l’ora a `pool.ntp.org` (se non risponde usa l’ultima conosciuta). Il componente va compilato con `CONFIG_WIREGUARD_MAX_SRC_IPS=2`, altrimenti la VPN fallisce subito.
- Valori locali, mai nel repository, da mettere in `sdkconfig` prima di compilare: `CONFIG_ALISA_VPN_ENDPOINT`, `CONFIG_ALISA_VPN_PEER_KEY`, `CONFIG_ALISA_VPN_ADDRESS`, `CONFIG_ALISA_VPN_PORT`. Vuoti = niente VPN.
- La chiave privata nasce nel dispositivo; quella pubblica compare nel registro seriale («Chiave pubblica della VPN»).
- Sul router: un peer per dispositivo e regole che gli lasciano raggiungere solo la porta di AlisAI.
