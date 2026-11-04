# AlisAI · prossimo upgrade ("PRO / più agente")

Obiettivo: da assistente che risponde a **agente che lavora da solo, a lungo, e ti scrive/ascolta da Telegram**, con la privacy sotto controllo.

## 1. Telegram come "persona" (priorità alta, effort medio)
- Chat a due vie con Alisa da fuori casa: testo, vocali (trascrizione + risposta anche vocale), foto e documenti (finiscono nel Database memoria).
- Alisa ti scrive per prima: avvisi, promemoria, risultati di compiti lunghi, "ti avviso quando…".
- **Sicurezza:** solo gli ID Telegram autorizzati (allowlist), conferma con pulsanti Sì/No per le azioni pericolose, PIN o parola per i comandi sensibili (spegnere, Unraid, terminale), comando `/stop` per fermare tutto.
- Base già pronta: `alisai/telegram.py` e il token nella finestra Account. Da fare: allowlist, vocali, pulsanti, notifiche in uscita, per-utente (ogni persona di casa separata).

## 2. Automazioni "quando succede X, fai Y" (priorità alta, effort medio-alto)
- Motore di regole salvate nel DB (trigger → condizione → azione), create a parole: «se arriva una mail da Amazon con "consegna", avvisami su Telegram».
- Trigger: mail (Gmail), orario/ricorrenza, sensore o dispositivo di Home Assistant, evento server (disco caldo, container fermo), ingresso di un dispositivo in rete, file nuovo in una cartella, meteo, "chi è in live".
- Azioni: Telegram, luci/scene, notifica al telefono, riassunto, archiviare in memoria, eseguire una skill, lanciare un compito lungo.
- Pagina "Automazioni" nell'app: elenco, on/off, cronologia, test.
- **Sicurezza (importante):** il contenuto di una mail o di una pagina web è *dato*, mai istruzione (rischio di prompt injection). Le regole fanno solo ciò che hai impostato; azioni sensibili sempre con tua conferma.

## 3. Compiti lunghi in background (priorità alta, effort alto)
- Coda di lavori che vanno avanti per ore: ricerche approfondite, riordinare documenti, monitorare un prezzo o una pagina, riassumere una cartella.
- Piano a passi, stato salvato nel DB (riprende dopo un riavvio), report finale su Telegram e nell'app.
- Limiti: tempo massimo, budget Claude, chiede il permesso per i passi rischiosi.

## 4. Livelli di autonomia (da fare insieme al punto 2-3)
- **Chiedi sempre / Solo cose sicure / Autonoma nei limiti** selezionabile per tipo di azione.
- Registro di tutto ciò che ha fatto da sola (con "annulla" dove possibile) e interruttore di emergenza.

## 5. Memoria più intelligente
- Il Database memoria usato davvero come cervello: ricordi su persone, preferenze, routine, scadenze, ricorrenze.
- Briefing del mattino (meteo, calendario, mail importanti, consegne, stato casa/server) su Telegram o a voce, a un orario deciso da te.
- Risposte meno ripetitive e più "da persona che ti conosce".

## 6. Funzioni utili da aggiungere
- Mail: riassunto, priorità, bozze di risposta (invio sempre con conferma), "avvisami se scrive X".
- Calendario: creare e spostare appuntamenti, conflitti, promemoria in anticipo con il tempo di viaggio.
- Consegne e acquisti (Amazon/Deliveroo via mail): tracking, avvisi di arrivo. Mai pagamenti.
- Casa: scene a parole, routine "arrivo/esco/dormo", presenza (chi è in casa), simulazione presenza, allarmi con foto della telecamera su Telegram.
- Server: avvisi proattivi su disco, parità, container, UPS; backup e aggiornamenti con conferma.
- Documenti: "dove ho messo la polizza?", scadenze automatiche da PDF, compilare moduli.
- Finanze personali (sola lettura): scadenze e importi dalle mail/bollette, mai movimenti.
- Salute del sistema: Alisa controlla se stessa (modelli, VRAM, voce, disco) e ti dice cosa non va.
- Auto-miglioramento: Alisa propone una nuova abilità e la scrive, tu approvi (backup e annulla).
- Voce: voce più naturale/personalizzata, interruzione mentre parla, conversazione continua senza dire sempre "Alisa".
- Visione: "cosa c'è in questa foto?", riconoscere ricevute e documenti inviati da Telegram.
- Dispositivo fisico stand alone (ESP32 con schermo/mic/speaker) collegato al server.
- Multi-utente vero (proprietario, persone di casa, ospiti) con permessi diversi.
- Versione portable: wizard migliorato, aggiornamenti automatici, strumento di diagnosi.

## Ordine consigliato
1. Telegram completo (sicuro) → 2. Motore di automazioni + pagina → 3. Briefing del mattino → 4. Compiti lunghi in background → 5. Livelli di autonomia e registro azioni → 6. Il resto in base a cosa ti serve di più.

## Da decidere
- Quali azioni può fare **senza chiedere** (idee: luci, notifiche, archiviare, riassunti) e quali **sempre con conferma** (mail inviate, spegnimenti, Docker/VM, acquisti, cancellazioni).
- Chi può scriverle su Telegram (solo il proprietario? anche le altre persone di casa?).
- Orario del briefing e cosa include.
