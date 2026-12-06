# Novità di AlisAI, versione per versione

Qui c'è cosa è cambiato a ogni versione, dalla più recente alla più vecchia, e in fondo le differenze tra una versione e la successiva.

**Versioni:** [1.8b](#18b--6-dicembre-2026) · [1.7b](#17b--4-dicembre-2026-lavori-dal-4-novembre) · [1.6b](#16b--4-novembre-2026) · [1.5b](#15b--2-novembre-2026)

**Differenze tra una versione e l'altra:** [1.7b → 1.8b](#differenze-17b--18b) · [1.6b → 1.7b](#differenze-16b--17b) · [1.5b → 1.6b](#differenze-15b--16b)

## 1.8b — 6 dicembre 2026

La versione in cui AlisAI **sente la casa** e sa di cosa è fatta, e in cui il codice diventa **vergine**: niente di una casa o di una persona precisa è più scritto nel programma.

### Casa
- **Sensi di casa.** Ascolta Home Assistant in tempo reale e sa cosa succede mentre succede: chi entra ed esce, l'auto che parte o torna, il citofono, le persone e i veicoli visti dalle telecamere, cancello, frigo, TV e casse, robot, luci, consumi, rete e PC accesi. Tiene un diario di 14 giorni e ne ricava le abitudini di casa.
- **Sa di cosa è fatta.** A ogni risposta ha davanti un elenco vero, contato al momento, di occhi (telecamere), posizioni (GPS), sensi, voce (casse, telefono) e mani (luci, prese, clima), con lo strumento per usarli. Nomina solo ciò che in quella casa esiste e dice chiaramente ciò che non ha.
- **«Dove mi trovo?», «cercami», «dov'è la macchina?».** Legge il GPS di telefono e auto da Home Assistant e risponde con il posto, la distanza da casa e da quanto tempo.
- **Guarda con i suoi occhi.** Quando suonano o una telecamera vede qualcuno, guarda l'immagine con il modello di casa già caricato e dice cosa vede; lo fa anche a richiesta.
- **Parla da sola quando serve.** Citofono, frigo aperto da minuti, auto aperta di notte, cancello aperto a casa vuota, robot in errore: avvisa nella stanza Discord, nell'app, su Telegram e, se vuoi, dalle casse di casa con la sua voce.
- **Numeri veri, niente invenzioni.** Il consumo si dice in watt o chilowatt come lo dà il sensore; se un sensore non risponde dice «non so» invece di dare per buono l'ultimo stato; le temperature in Fahrenheit vengono convertite.
- **Trova da sola i sensori che c'entrano.** Se la domanda nomina qualcosa che in Home Assistant esiste (pacchi in arrivo, meteo, calendario, elettrodomestici), ha davanti il valore di adesso e non risponde più «non ce l'ho».
- **Robot in una stanza precisa.** «Pulisci la cucina», «manda il robot in bagno e in corridoio», «fallo tornare alla base»: le stanze le legge da Home Assistant, e se una stanza non esiste lo dice invece di far partire il robot.
- **La mappa della casa non sta nel codice.** Si scopre da sola da Home Assistant e si rifinisce in `dati/casa_sensi.json` (vedi `docs/SENSI_DI_CASA.md`). La scoperta è prudente: sceglie un sensore solo quando è chiaro quale sia.
- Si può parlarle anche da un Echo («Alexa, chiedi ad Alisa…»), con i soli strumenti innocui.

### Discord
- Nella stanza vocale risponde con la scheda grafica del server: più veloce e senza occupare il PC di chi gioca.
- **Ospiti.** Chi non è di casa può parlarle: risponde un modello a parte, senza strumenti e senza nessun dato di casa. Cambiando stanza, le frasi di prima non la seguono.
- **Quaderno delle persone.** Per ogni persona tiene poche frasi e un profilo (com'è, che rapporto hanno) e si regola di conseguenza; si spegne con un interruttore.
- **Meno prevedibile.** Come deve essere ogni risposta lo sceglie il codice, a caso: spesso solo la risposta secca, a volte una frecciatina, un dettaglio vero, un parere o una domanda. Evita gli attacchi di frase e i temi appena usati; sulle cose serie niente battute. Con «basta battute» resta seria finché non le dici di riprendere.
- **Impara davvero, e lo sa.** Sa che il suo compito è migliorare nel tempo. «Ricordalo come regola» detto da te salva subito la regola (prima restava in attesa di un «sì» e lei rispondeva «ho preso nota» lo stesso); se la correggi, lo scambio sbagliato e la correzione le restano davanti per un mese («errori recenti da non ripetere») e la volta dopo li applica; se la correzione vale per sempre la salva come regola; non può più dire «imparerò» o «ho preso nota» senza aver salvato qualcosa. «Cosa hai imparato?» risponde con ricordi e correzioni datati. Le proposte di Rebrain che nessuno decide scadono dopo 7 giorni.
- **Più obbediente.** Fa subito e per intero quello che le si chiede: il carattere sta nel come lo dice, mai nel se lo fa.
- **Carattere.** Un repertorio di battute e modi di fare in `dati/carattere.txt`, modificabile a mano, da cui pesca pochi esempi diversi a ogni risposta.
- Accento, modi di dire, intercalari e pronunce si scelgono nelle Impostazioni (Voce): non sono più scritti nel programma.
- «Stai zitta e ascolta» la zittisce davvero; una domanda che contiene quelle parole no.

### Voce
- La voce a pezzi su Discord parte prima: comincia a parlare mentre il resto della risposta arriva.
- Vocabolario e pronunce di casa configurabili, usati anche per capire meglio il parlato.

### Memoria e apprendimento
- **Studio notturno.** Le frasi sentite su Discord di giorno diventano ricordi e il diario di casa diventa un riassunto; aspetta il suo turno se un altro lavoro notturno sta usando il modello.
- Dall'Echo non si possono scrivere ricordi né regole.

### Server
- **Risposte quasi il doppio più veloci** sul modello di casa grazie al generatore di bozze (MTP) e alla nuova versione del motore dei modelli: da circa 46 a circa 80 token al secondo nelle prove.
- Modo **Auto**: sceglie da solo il modo adatto alla richiesta.
- Gli indirizzi del proprio server per gli script di pubblicazione stanno in `server/locale.ps1` (fuori dal repository; esempio in `server/locale.ps1.example`).

### Sicurezza e riservatezza
- **Codice vergine.** Tolti dal programma nomi, soprannomi, indirizzi, dispositivi e abitudini di una casa precisa: tutto ciò che è personale sta in `dati/` e nelle Impostazioni. Una copia nuova parte da zero e prende forma da come la si imposta.
- I sensi di casa arrivano solo a chi ci abita: mai agli ospiti, mai ai servizi esterni, e non sui canali dove il permesso «casa» è spento.
- Le frasi degli ospiti restano in memoria temporanea e non vanno ai servizi di IA esterni.
- Il nome del posto, quando si è fuori casa, si chiede a OpenStreetMap con la posizione arrotondata a circa un chilometro; si spegne con un interruttore.

### Correzioni
- «Dove mi trovo, cercami» non cade più nella ricerca di file.
- Una domanda sullo stato di casa («a quanti gradi è…?») non diventa più un comando.
- Consumo, citofono e rientri vengono riconosciuti come cose di casa anche senza dire «casa».
- Senza Home Assistant configurato non riempie più i registri di avvisi.
- Le casse non rispondono più «detto» quando non possono raggiungere l'audio.
- «Cantina», «inventario», «componenti» non vengono più scambiati per richieste di cantare o inventare.
- Il pacchetto beta non altera più le tabelle delle schede grafiche.

## 1.7b — 4 dicembre 2026 (lavori dal 4 novembre)

### Voce
- **Modalità chiamata**: tasto con la cornetta in barra e tre profili (io, un'altra IA, ospiti). Microfono e uscita audio si scelgono solo per la durata della chiamata e l'ascolto è più paziente con chi fa pause lunghe.
- La chiamata con un'altra IA è una lezione guidata: ha un obiettivo, rifiuta copioni e ruoli imposti, e alla fine riassume cosa ha imparato.
- A comando cambia cervello o voce (anche quella clonata), passa a «tutto locale» e torna come prima; lo fa solo se lo chiede il proprietario a parole sue.
- Si può collegare un piccolo dispositivo vocale da tavolo (XiaoZhi), spento di serie; lo stop dal dispositivo viene sempre rispettato.

### Discord
- «Raggiungimi su Discord» la fa entrare nella stanza vocale di chi lo chiede: saluta a voce, si mette da sola nel modo Discord e all'uscita rimette quello di prima.
- In stanza il proprietario parla senza ripetere ogni volta il nome e può interromperla parlando. La voce passa solo da Discord, senza doppio ascolto.
- Risposte a voce più rapide; «chi c'è nella stanza» e «impara dagli altri» funzionano subito.

### Casa
- I comandi di casa detti a voce vanno a segno più spesso: soprannomi delle luci, forme dette male e nomi di casa riconosciuti meglio.
- La mappa di Home Assistant viene aggiornata ogni notte (dispositivi nuovi, spariti, rinominati, non raggiungibili), in sola lettura.
- Su Telegram c'è il menu «Rete di casa» (router in sola lettura, solo per il proprietario); arrivano due flussi pronti: guardia delle porte aperte e bollettini di sicurezza.
- **Centro multimediale**: player con radio, preferiti e coda, gestore dei file con miniature e anteprima, collegamento a Immich e Jellyfin. L'assistente mette radio e musica a richiesta e manda foto e video anche su Telegram.

### Memoria e apprendimento
- Notte di lavoro a più giri con il tasto NOTTE. Il rapporto del mattino ha schede chiare (cosa cambia se approvi o rifiuti, con un consiglio), raggruppa le proposte simili e le fa scadere dopo 14 giorni.
- Non tira più a indovinare i dati personali: se non lo sa risponde «non me l'hai mai detto». In memoria non entrano più discorsi lunghi o regole senza conferma.
- «Cosa aspetta te»: una scheda, anche a voce, con le cose in sospeso; il saluto usa numeri veri.

### Server
- **Budget e costi**: stima in euro della spesa verso i servizi esterni, con tetti al giorno, al mese e per richiesta. Avvisa all'80% e al 100% passa da sola al cervello locale.
- Nuove scelte di IA esterna: un secondo assistente (Hermes) e il tasto FREE con i soli servizi gratuiti configurati.
- Velocità di ogni risposta registrata per confrontare i giorni; pagina Salute con memoria, spazio e schede grafiche.

### App / Interfaccia
- **Telefono**: interfaccia rifatta per lo schermo in verticale, con tasti grandi, tasti A+/A- e tastiera che non copre i campi. L'app Android si aggiorna da sola quando torna in primo piano.
- Impostazioni su tre livelli (Essenziale, Standard, Esperto); la Modalità Lab mostra tutto, STAND BY è sempre in barra.
- Indicatore «TUTTO LOCALE» e Centro permessi con interruttori Connesso / Non connesso; nuova vista «Dati» della rete della conoscenza.

### Sicurezza e riservatezza
- Difese rinforzate dopo un controllo completo: richieste da altri siti bloccate, freno ai tentativi ripetuti sul codice di accesso, apertura di programmi e file senza scorciatoie pericolose.
- I comandi nascosti nei testi letti (pagine, mail, documenti) non vengono eseguiti. In chiamata con un'altra IA o con ospiti non agisce su nulla, non scrive in memoria e non dice mai il nome dell'utente.
- Avvisi e segnalazioni non contengono più nomi né testi personali; tutti i servizi esterni passano dallo scudo della privacy; i rapporti arrivano solo al proprietario.

### Correzioni
- «Dico di farlo ma non lo faccio»: le richieste chiare (ricorda, stato del server, luci, promemoria) ora vengono eseguite davvero.
- Risolti l'errore all'ingresso nella stanza vocale di Discord, l'assistente che diventava «sorda» dopo un'interruzione e lo stato «in risposta» che restava bloccato.
- Tornano a funzionare i tasti del livello delle Impostazioni; la chiamata non cambia più il modo dell'utente; ora e data sono sempre quelle dell'orologio.

## 1.6b — 4 novembre 2026

### Memoria e apprendimento
- **Palestra**: ogni notte l'assistente si allena su 33 prove (stile, onestà, sicurezza, uso degli strumenti). Le regole nuove restano solo se migliorano i risultati senza peggiorare nulla.
- **Wiki**: un secondo cervello fatto di file di testo che si possono leggere e modificare, con pagine per argomento, collegamenti e fonti. Ha una pagina nelle Impostazioni con editor.
- Il controllo della Wiki trova doppioni, collegamenti rotti e pagine isolate; ogni modifica lascia una copia nello storico o nel cestino.
- **La notte dell'assistente**: Rebrain lavora anche di notte, unisce da solo i doppioni identici e fa provare le regole di tono alla Palestra prima di applicarle.
- Un solo rapporto al mattino su Telegram, con i tasti Approva e Rifiuta dove serve e Annulla per ciò che ha fatto da sola.
- Gli errori corretti a voce («no, sbagliato…») diventano nuove prove della Palestra.
- I lavori notturni partono in fila (Palestra 02:30, Rebrain 03:00, Wiki 04:30) e non si ostacolano.

### Server
- Un altro PC di casa può diventare «nodo» e prestare la sua potenza al server, con una procedura guidata.
- Ultra Istinto (tutte le schede insieme) è più veloce e mostra di nuovo velocità e statistiche sotto la risposta.

### App / Interfaccia
- Stile Minimal davvero essenziale, con tre viste: Pulita, Sfondo e Angolo. Mai avatar con volto in questo stile.
- Tasti in alto con icona, scritta e colore per famiglia; la pagina della conoscenza mostra Wiki, Palestra e notte.
- Icona vicino all'orologio di sistema, pagina «Il progetto» con un contatto, ciondolo dell'avatar ridisegnato e aura più discreta.
- Finestre strette e tablet sistemati: collaudo automatico su tutte le combinazioni di stile, layout e larghezza.

### Sicurezza e riservatezza
- Pacchetti firmati: licenza, codice unico per ogni copia e controllo che i file non siano stati alterati.
- I file di configurazione veri non fanno più parte del codice distribuito: restano solo esempi con valori finti.
- La Wiki non legge né salva dati riservati. Nei pacchetti per PC singolo e Docker la Palestra è spenta di serie.

### Correzioni
- Ultra Istinto a volte rispondeva a una domanda vecchia: ora risponde a quella attuale.
- L'assistente non nomina più schede grafiche che non esistono.
- Alcuni tasti coperti da altri elementi tornano cliccabili; il ciondolo non intercetta più i clic.
- La chat non resta più ingrandita con l'avatar schiacciato, e l'avatar torna a grandezza intera.

Voce, Discord e Casa: nessuna novità in questa versione.

## 1.5b — 2 novembre 2026

Prima versione registrata: è il punto di partenza, con tutto quello che il programma sapeva già fare.

### Voce
- Si attiva con la parola di attivazione, capisce il parlato sul computer di casa e, dopo la risposta, resta in ascolto qualche secondo per continuare senza ripeterla.
- Più voci tra cui scegliere; se quella via internet non risponde passa da sola a una voce locale. C'è un tasto per zittirla.
- All'avvio saluta con una battuta nello stile scelto.

### Discord
- Si può parlare con l'assistente da Discord, in privato o in un canale scelto: risponde solo al proprietario e ignora tutti gli altri.
- Alle persone autorizzate dice chi c'è nelle stanze e può spostare, silenziare, scrivere e gestire i canali. Non espelle e non banna mai; le azioni fastidiose chiedono conferma.

### Casa
- Comanda luci, termostato e scene tramite Home Assistant.
- Si collega anche ad altri sistemi di casa: MQTT, IFTTT, televisori e casse in rete, openHAB, Hue, Shelly/Tasmota/WLED, Pi-hole e notifiche ntfy.
- Le «sentinelle» avvisano da sole su meteo, traffico, spedizioni, posta e calendario, con tre livelli di gravità e senza raffiche di messaggi.

### Memoria e apprendimento
- Ricorda fatti, note, promemoria e sveglie; impara routine dette a parole («quando dico buonanotte…»).
- Ritrova i documenti di casa per significato e mostra ciò che sa come una rete di collegamenti.
- Rebrain, avviato a mano, rilegge ricordi e conversazioni e propone miglioramenti: niente si applica senza approvazione e niente viene cancellato.
- Le nuove abilità scritte su richiesta diventano attive solo dopo l'approvazione. I «modi» (Assistente, Casa, Studio, Notte…) cambiano il tono, non le regole di sicurezza.

### Server
- Due forme con lo stesso codice: server di casa sempre acceso, oppure un solo PC con tutto dentro una cartella.
- Cervello ibrido: modelli locali e, a scelta, un'IA esterna per le richieste difficili. Il programma decide quale scheda grafica usare e non disturba chi sta giocando.
- Telegram a due vie: testo, vocali, foto, documenti, avvisi e promemoria.
- Pagine «Salute» (un semaforo per ogni componente) e «Diario» (cosa è successo e come rimediare, in parole semplici).

### App / Interfaccia
- Installazione con un solo file e procedura guidata in 11 passi; disinstallare vuol dire cancellare la cartella.
- Pannelli spostabili e ridimensionabili con lucchetto e aggancio magnetico; diversi stili e layout, compresi il mini e il Minimal da ufficio.
- Accesso da fuori casa (rete privata o tunnel, con codice QR) e cassetta degli attrezzi con diagnostica, blocco note e terminale.

### Sicurezza e riservatezza
- Scudo della privacy: i dati personali vengono oscurati prima di uscire verso servizi esterni e ogni uscita finisce in un registro.
- Le azioni rischiose chiedono sempre conferma; le pagine di configurazione si aprono solo dal computer di casa.
- I componenti scaricati sono verificati, il pacchetto non contiene dati né chiavi, le segnalazioni anonime partono solo con il consenso.

### Correzioni
- Risolti i blocchi dell'installazione su Windows appena installato e la finestra che sembrava ferma durante l'installazione.

## Differenze 1.7b → 1.8b

1. **Dalla casa comandata alla casa sentita.** Prima eseguiva i comandi; ora sa in tempo reale cosa succede in casa, se ne accorge da sola e lo racconta con dati veri.
2. **Sa cosa ha a disposizione.** Occhi, posizioni, sensi, voce e mani sono contati al momento e messi davanti al modello: non dice più «non ho accesso» a ciò che ha.
3. **Non è più cucita su una casa.** Nomi, indirizzi, accento, dispositivi e mappa di casa escono dal codice e diventano impostazioni e file di dati.
4. **Su Discord è una presenza.** Risponde dal server, parla con gli ospiti senza rivelare nulla di casa, ricorda com'è ognuno e ha un carattere che non si ripete.
5. **Più veloce.** Il modello di casa genera quasi al doppio della velocità.

## Differenze 1.6b → 1.7b

1. **La voce diventa conversazione.** Arrivano la modalità chiamata (anche con un'altra IA o con ospiti), la stanza vocale di Discord senza ripetere il nome e il dispositivo vocale da tavolo.
2. **Fa quello che dice.** I comandi chiari vengono eseguiti davvero, e non inventa più azioni, salvataggi o dati personali.
3. **Privacy e spesa sotto controllo.** «Tutto locale», Centro permessi e Budget e costi con tetti in euro; le difese contro accessi e comandi nascosti sono più robuste.
4. **Casa e svago in un posto solo.** Player, radio, file, foto e video, mappa notturna di Home Assistant e rete di casa su Telegram.
5. **Si usa dal telefono ed è più semplice.** Interfaccia rifatta per lo schermo in verticale e Impostazioni su tre livelli.

## Differenze 1.5b → 1.6b

1. **Lavora anche di notte.** Prima migliorava solo quando lo si chiedeva; ora Palestra, Rebrain e Wiki girano in fila e al mattino arriva un solo rapporto.
2. **Si misura prima di cambiare.** Con le 33 prove della Palestra una regola nuova resta solo se i risultati migliorano.
3. **Nasce la Wiki.** La conoscenza diventa un insieme di file di testo leggibili e modificabili, accanto alla memoria che c'era già.
4. **Pacchetti firmati.** Ogni copia ha licenza, codice unico e controllo di integrità, e non contiene più configurazioni vere.
5. **Interfaccia più solida.** Minimal con tre viste, tasti sempre cliccabili, finestre strette e tablet sistemati; un secondo PC può aiutare il server.
