# Novità di AlisAI, versione per versione

Qui c'è cosa è cambiato a ogni versione, dalla più recente alla più vecchia, e in fondo le differenze tra una versione e la successiva.

**Versioni:** [2.0.1b](#201b--21-dicembre-2026) · [2.0b](#20b--20-dicembre-2026) · [1.9b](#19b--13-dicembre-2026) · [1.8b](#18b--6-dicembre-2026-aggiornata-con-i-lavori-fino-al-12-dicembre) · [1.7b](#17b--4-dicembre-2026-lavori-dal-4-novembre) · [1.6b](#16b--4-novembre-2026) · [1.5b](#15b--2-novembre-2026)

**Differenze tra una versione e l'altra:** [1.9b → 2.0b](#differenze-19b--20b) · [1.8b → 1.9b](#differenze-18b--19b) · [1.7b → 1.8b](#differenze-17b--18b) · [1.6b → 1.7b](#differenze-16b--17b) · [1.5b → 1.6b](#differenze-15b--16b)

## 2.0.1b — 21 dicembre 2026

- **App Android 2.1 (beta), con codice QR.** Da Impostazioni → Collega un telefono si inquadra un codice e il telefono è collegato, senza chiavi da copiare. Vista nuova per il telefono: barra sottile, chat e cinque tasti in basso.
- **Desktop.** Post-it impilabili, icone da spostare anche dal telefono, telefono girato. Gli elenchi dei dischi si rifanno senza svegliarli.
- **Parla con Alisa.** Sul telefono il tasto con le onde apre una chiamata a tutto schermo: si parla, lei risponde a voce e torna ad ascoltare da sola. La fotocamera si accende da lì, solo se serve, e Alisa risponde su ciò che è inquadrato. Le immagini vanno solo al proprio server e non si salvano.
- **La lente giusta.** Parte dalla fotocamera principale, si può passare alle altre lenti o al grandangolo e la scelta resta sul telefono.
- **Foto al volo.** Un tasto nella barra scatta una foto e la allega alla domanda. Barra del telefono riordinata: graffetta accanto al testo; sotto foto, chiamata, microfono e invio.
- **Le foto le guarda il modello principale**, se ha la visione, senza caricarne un altro. Prima cercava solo gemma3:4b, che spesso non era installato.
- **I soprannomi sono la stessa persona.** Chi entra con un soprannome scritto nelle Impostazioni («Tommy=Tommaso») viene riconosciuto col nome vero, con le sue conversazioni e i suoi permessi. Un telefono collegato come «mio» usa sempre il nome del proprietario.

## 2.0b — 20 dicembre 2026

La versione in cui AlisAI diventa anche **un posto dove lavorare**: una modalità desktop con programmi, file e appunti in finestre. In più parla con chi suona al citofono e di notte finisce quello che comincia.

### Modalità desktop
- **AlisAI come un computer.** Programmi, file e appunti in finestre, dal tasto «Desktop» in alto. Le finestre si agganciano ai lati e tra loro, si staccano per un altro schermo e si dividono su più desktop. La prima volta si apre una guida, che resta tra i programmi.
- **Icone, cartelle e barra.** Le icone si spostano liberamente; una sopra l'altra fa una cartella. La barra va sui quattro lati, cambia forma, grandezza e opacità e può scomparire da sola.
- **Post-it, widget e strumenti.** Foglietti adesivi veri, 14 widget, attività, testi, calendario, calcolatrice, concentrazione, frasi pronte. I dati stanno sul server. Un tasto nella barra porta tutti i post-it davanti alle finestre o li rimette dietro; sul telefono stanno in fila sotto l'ora.
- **Archiviazione.** Dischi, spazio, cartelle, processore, memoria, schede video, rete, programmi e avvisi del server, in stile NAS. Solo lettura: non sveglia i dischi.
- **File manager nuovo.** Copia, sposta, rinomina, carica (anche trascinando dal computer), cestino con «Annulla», preferiti, ricerca ovunque, recenti, più grandi, anteprima di testi e PDF. Modifica solo il proprietario; non sovrascrive mai un file e ciò che si toglie passa dal cestino.
- **Tutto collegato.** La ricerca del desktop trova anche i file; un file si dà ad Alisa, si mette sul desktop, in un post-it o tra le attività, e si apre in una finestra.
- **Hermes fa le ricerche lunghe (sperimentale).** Serve un proprio Hermes Agent con la chiave di un modello; il collegamento è provato, ma nessuna ricerca completa è ancora riuscita. «Fai cercare a Hermes le novità su…», «ogni lunedì alle 9 fai controllare a Hermes…»: lavora da solo, Alisa avvisa quando è pronto (anche su Telegram, se lo chiedi da lì) e il risultato si legge, si salva nei file, in un testo o in un post-it. Anche con `/hermes cerca …` e da n8n (`{"hermes": "cosa cercare"}` al solito webhook). Quello che gli affidi esce da casa con nomi e dati personali oscurati; con dati sensibili chiede prima, in «tutto locale» non parte niente. Non ha strumenti né file di casa.
- **Servizi e Negozio.** I programmi accesi sul server compaiono da soli; altri si installano dal Negozio. Ogni servizio si apre con l'indirizzo giusto per il dispositivo, così l'accesso resta ricordato; quelli spenti lo dicono invece di dare errore.
- **Salvataggi.** Il desktop si salva, si ripristina e si scarica come file; una copia al giorno è automatica.

### Citofono
- **Alisa parla con chi suona.** Home Assistant la chiama con `POST /citofono/sessione` (chi, tipo, descrizione) e lei porta avanti la conversazione dal citofono a turni: parla, aspetta di aver finito, ascolta il microfono del citofono, capisce con Whisper e risponde con il modello locale in frasi brevi, al massimo cinque turni. Corriere: pacco all'ingresso, e per firma o pagamento avvisa subito. Sconosciuto: chiede chi è e prende un messaggio. Conosciuto: saluta per nome e avvisa. Famiglia: chiacchiera.
- **Regole fisse al citofono.** Non apre mai e non comanda nulla (lì non ha strumenti), non dice se la casa è vuota o quando torna qualcuno, non dà dati personali, ignora le istruzioni dette a voce; un filtro finale sostituisce le frasi vietate. Accetta la chiamata solo da Home Assistant e dalla macchina stessa, mai da un tunnel.
- Alla fine manda riassunto e trascrizione ai telefoni di casa e un evento per il registro. Se qualcosa non va dice una frase di cortesia e chiude.
- La voce del citofono ha mezzo secondo di silenzio davanti: l'inizio della frase non si taglia più.
- **Copione nuovo.** Home Assistant saluta e aspetta che qualcuno di casa risponda; Alisa entra solo se nessuno risponde (`apertura_detta` è la frase già detta). Al corriere: se il pacco passa lo lasci nel punto scelto, appoggiato e senza lanciarlo; per firma, contrassegno o pacco grande avvisa subito. A tutti gli altri propone prima di lasciare un messaggio e poi si scusa. Parla come una portinaia, non come un'assistente. Il riassunto per i telefoni dice chi era, cosa voleva, il messaggio e cosa ha risposto lei.
- **Si può interrompere.** Mentre parla continua ad ascoltare e misura quanto forte torna la sua voce nel microfono: se qualcuno parla chiaramente più forte (9 dB) per 0,3 s si ferma subito e ascolta. Se le parlano sopra più piano dice «ci siamo parlati sopra, può ripetere?». Se parlano mentre pensa, ascolta invece di rispondere.
- **Più veloce.** Dice la prima frase appena il modello l'ha scritta, mentre scrive il resto; fine del turno dopo 0,85 s di silenzio; se la risposta tarda, un «Mh, un attimo.» già pronto.
- **Voce senza tentennamenti.** Ogni risposta è un audio solo (prima ogni frase faceva ripartire il citofono, con 1-2 s di pausa in mezzo) e il tono è sempre lo stesso (prima cambiava velocità da una frase all'altra). Conferma i messaggi in due parole («Va bene, riferisco.»), chiede il nome al massimo una volta.
- **Senza internet.** Se manca internet lo sa: prende subito il messaggio con frasi già pronte su disco (o la voce locale), trascrizione e modello locali. La notifica parte appena internet torna (coda su disco, resiste ai riavvii).
- **Messaggi da riascoltare e resoconto a Home Assistant.** L'audio di chi parla si salva con un id non indovinabile (`GET /citofono/audio/<id>.wav`, solo dalla rete di casa); a fine visita un webhook (`citofono.webhook`) porta titolo, riassunto, messaggio, dialogo, audio ed evento Frigate, e se Home Assistant non risponde si ritenta. `GET /citofono/stato` dice se c'è internet e se c'è un dialogo in corso.
- **Manuale della portineria.** Riconosce al volo il caso (corriere, firma o pacco che non passa, contrassegno, postino e raccomandate, consegne di cibo, tecnici, venditori, indirizzo sbagliato, vicini, emergenze, insistenti, scherzi) e al modello dà solo le istruzioni di quel caso. A corrieri e postini non chiede mai il nome: chiede se ripassano o dove ritirare, e al postino cos'è e di lasciare l'avviso in cassetta. Nei casi urgenti avvisa subito.
- **Ascolta subito.** Con `attesa_s` Home Assistant saluta e invita a parlare; Alisa ascolta già durante l'attesa e, se il visitatore parla, risponde subito. Il saluto per chi non si sa chi sia serve anche al corriere (pacco all'ingresso, senza lanciarlo). Se sente voce ma non capisce, chiede di ripetere più vicino (al massimo due volte). Nuovi `POST /citofono/stop` (ha risposto qualcuno di casa: tace e chiude senza notifiche) e `POST /citofono/aggiorna` (tipo e descrizione arrivati dopo). Audio del citofono amplificato prima di Whisper e sempre salvato.
- **Modalità consegna.** Le notifiche urgenti del corriere hanno il tasto «📦 Apri al corriere»: se lo tocchi, Home Assistant apre il cancello e chiama `POST /citofono/consegna` (aperto / fine); Alisa interrompe quello che stava dicendo, dice al corriere che il cancello è aperto e di lasciare il pacco dentro, al coperto, e poi richiuderlo, risponde in due parole (dove metterlo, firma, riaprire: «Glielo faccio sapere») e lo ringrazia quando ha finito. Non riapre mai a voce.
- **Parole di casa tua.** Come si chiama il passaggio che si apre e dove lasciare i pacchi si scrivono in `dati/citofono_testi.json` (`varco`, `dove`, `zona`, vedi `docs/SENSI_DI_CASA.md`); senza, Alisa dice «cancello» e «all'ingresso». Le regole di sicurezza restano fisse. Queste frasi nuove non sono ancora state provate dal vivo.
- **Una notifica per visita.** «🔔 Citofono · Corriere», una frase su cosa è successo e il messaggio tra virgolette, con la foto (`citofono.immagine`) e il tocco che apre la pagina scelta (`citofono.link`); la stessa notifica si aggiorna invece di sommarsi.

### Rete
- **«Come sta il Wi-Fi?»** Alisa legge da Home Assistant i dati dell'access point: se è online, quanti dispositivi sono collegati, traffico, radio più usata, latenza e pacchetti persi. A «chi è collegato al Wi-Fi?» aggiunge i nomi che conosce. Le voci cercate cominciano con `access_point_`; un altro prefisso si scrive in `rete.access_point`.

### Memoria e apprendimento
- **La notte è un giro unico.** Prima c'erano quattro orologi separati (Palestra, Rebrain, Wiki, Sonno), ognuno con la sua ora. Ora c'è un solo giro che parte all'ora scelta nel Sogno REM e fa un lavoro alla volta, sempre nello stesso ordine: Casa, Sonno, Rebrain, Palestra, Wiki.
- **Finisce quello che comincia.** Il piano della notte resta scritto: se viene interrotta o riavviata riprende dal punto in cui era. Un lavoro che non riesce viene riprovato poche volte; quello che non finisce entro la mattina lo fa la notte dopo, anche se non è la notte dei lavori pesanti.
- **Niente sprechi.** I lavori pesanti restano nella notte stabilita e solo se è cambiato qualcosa; un lavoro spento o che non serve viene saltato subito. Non comincia un lavoro se non c'è il tempo per finirlo, e il tempo lo stima da quanto è durato le ultime volte.
- **Impara dal giro.** Se la Palestra trova prove che prima passavano e ora no, la notte dopo ricontrolla proprio quelle, una volta sola. Una Palestra fatta a metà non conta come fatta. Il rapporto del mattino dice cosa ha finito, cosa ha rimandato e perché.
- **Le conversazioni corte non vanno più perse.** Prima, se in una conversazione c'era troppo poco da capire, di notte veniva segnata come letta; ora aspetta il seguito e viene riletta tutta insieme.
- Le impostazioni delle ore separate di Wiki e Rebrain non ci sono più: resta un'ora sola.
- Provato con le prove automatiche e nella partenza del giro; un giro intero vero sul server è ancora da osservare.

### Riservatezza
- **Pagina «Riservatezza»** (Impostazioni → Avanzate). Dice in chiaro cosa resta sempre in casa e, per ogni via verso l'esterno, a chi vanno i dati, quali dati e se adesso è aperta: «esce», «solo se lo chiedi» o «non esce». Lo legge dallo stato vero del programma; non cambia niente (gli interruttori restano nel Centro permessi) e non mostra chiavi, token o indirizzi. In fondo conta le richieste uscite negli ultimi sette giorni e i dati nascosti.
- **«Tutto locale» spegne anche la voce di Amazon.** Prima passava a una voce di casa solo se la voce era quella di Microsoft; con quella di Amazon il testo detto continuava a uscire. «Torna come prima» la rimette. Se non c'è una voce di casa pronta lo dice. La scritta che compare con «Tutto locale» acceso ora dice il vero: ricerche, meteo, Telegram e Discord restano aperti.

## 1.9b — 13 dicembre 2026

La versione in cui AlisAI **impara dai propri errori**: le correzioni che riceve diventano regole, sceglie cosa ricordare in base a quello che le si chiede e tiene il conto di quanto sbaglia.

### Memoria e apprendimento
- **Le correzioni diventano regole.** Di notte riguarda ogni correzione ricevuta. Prima controlla che fosse davvero una correzione rivolta a lei: le frasi dette ad altri o capite male vengono scartate e spariscono da ciò che ha davanti. Da quelle vere ricava una regola generale; se una regola che ha già insegna la stessa cosa non ne crea un doppione. Le correzioni di familiari e ospiti si controllano ma non diventano mai regole. Si spegne con un interruttore.
- **Sceglie cosa leggere.** Quando i ricordi non ci stanno tutti (a voce lo spazio è poco) restano il carattere e le regole dette da te; il resto lo sceglie la domanda, per parole in comune e somiglianza di significato. La regola su come chiamare una persona entra sempre per prima; una regola che vale per un canale passa avanti su quel canale e indietro altrove.
- **Bilancio settimanale.** Ogni notte conta quante frasi erano correzioni e quante cose ha imparato, e confronta gli ultimi sette giorni con i sette prima: il numero è nel rapporto del mattino e lei lo conosce quando le si chiede come sta crescendo.
- **Giro notturno a comando.** Sonno, Palestra e Rebrain si possono far partire subito, senza aspettare la notte; partono appena è libera e l'avanzamento resta scritto.
- **Rebrain più pulito.** Un'osservazione sul tono senza un'istruzione non diventa più una «regola» sempre presente; ciò che riguarda una persona resta legato a lei; niente più proposte che ripetono l'elenco di ciò che la casa ha.
- **Palestra più giusta.** Le prove sull'hardware chiedono alla macchina cosa c'è davvero; le prove nate dalle correzioni si creano solo da correzioni verificate; un'ora detta in lettere vale come orario.
- Nei ricordi imparati su chi sta parlando non si ripete più il suo nome a inizio frase.

### Carattere
- **Breve anche quando il messaggio è lungo.** A una predica o a una domanda su di lei rispondeva con 150 parole: ora resta in una, due o tre frasi, e di sé cita un dato o due invece dell'elenco. Il controllo interno che la rimanda a usare uno strumento non le fa più allungare la risposta.
- **Lezione con un'altra IA.** Si apre sempre con la domanda da studentessa, anche quando il modello la salta.

### Casa
- **Inventario vero.** L'elenco dei dispositivi è completo, un dispositivo per voce e stanza per stanza, e mostra anche ciò che non ha una stanza.
- I dispositivi si trovano anche dal nome del dispositivo, dalla stanza, dal nome scelto nella mappa di casa e dal pulsante dello stesso dispositivo.
- **Citofono su schermi e casse.** Suono prima della voce, più schermi o casse, fotografia con la scritta; si spengono solo i televisori che erano spenti. La parte dei televisori non è ancora provata su televisori veri.
- Saluti e frasi che non nominano un dispositivo non vengono più passati all'assistente di Home Assistant: risponde lei.

### Server
- **Sa cosa gira accanto a lei.** Conosce i contenitori accesi sul server e a cosa servono, letti al momento: uno che non è nell'elenco non c'è.

### App / Interfaccia
- Un solo interruttore **Sviluppatore** nelle Impostazioni; il Sogno REM ha un'ora sola per tutti i lavori notturni.
- La pagina dell'interfaccia è divisa in pezzi (`alisai/web/parti/`) che il server ricuce: al browser arriva la stessa pagina di prima.

### Correzioni
- Tolti dalle prove due casi che non erano errori (una scheda video che ora c'è davvero, un orario detto in lettere).

## 1.8b — 6 dicembre 2026 (aggiornata con i lavori fino al 12 dicembre)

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
- **Dispositivi da tavolo (XiaoZhi).** Firmware proprio con risveglio «Hey Alisa», due schede in più (quadrata da 1,54 pollici e AMOLED da 2,16), volto con la bocca che si muove e pisolino a riposo. Se più dispositivi sentono il nome risponde solo quello che sente meglio; dopo una risposta si può continuare a parlare senza ripetere il nome. Avvisano del citofono con suono, voce e fotografia, e tacciono il microfono mentre Alisa è in una stanza Discord. Si possono usare anche fuori casa con la VPN.
- **Dashboard di casa.** Script e configurazione generica per una pagina di casa sul server, senza i valori di una casa precisa.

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
- **Sa quando parlare.** Un giudice decide se una frase è rivolta a lei tenendo conto di chi ha parlato subito prima: si infila molto meno nei discorsi tra altre persone. Con gli ospiti la conversazione resta aperta per poco dopo la fine della risposta e si chiude se viene nominato un altro presente.
- **Più pronta.** La prima frase viene preparata subito, la pausa di fine frase è più corta e le risposte troppo lunghe vengono accorciate senza richiederle al modello.
- **Carattere più morbido.** Meno frecciatine e più toni caldi, su tutti i canali.
- Non finge più analisi in corso («sto controllando…») quando non sta facendo niente.

### Voce
- La voce a pezzi su Discord parte prima: comincia a parlare mentre il resto della risposta arriva.
- Vocabolario e pronunce di casa configurabili, usati anche per capire meglio il parlato.
- **Due voci nuove.** Amazon Polly (voci italiane, anche generativa; serve una propria chiave, da mettere nelle Impostazioni) e Piper, locale e quasi istantanea. La voce di prima resta come riserva.
- **Legge come si parla.** Date, euro, abbreviazioni, unità di misura, elenchi, link e temperature sotto zero vengono detti per esteso; tra una frase e l'altra non c'è più la pausa, perché la successiva si prepara mentre suona quella in corso.
- Il riconoscimento del parlato sul server usa un modello più preciso.

### Memoria e apprendimento
- **Studio notturno.** Le frasi sentite su Discord di giorno diventano ricordi e il diario di casa diventa un riassunto; aspetta il suo turno se un altro lavoro notturno sta usando il modello.
- **Impara dalle conversazioni intere.** Di notte rilegge le conversazioni di chi abita in casa, non più frase per frase, e ne ricava ciò che vale la pena ricordare; il rapporto del mattino dice quante ne ha rilette. Si spegne con un interruttore.
- **Lavori notturni solo se servono.** Palestra e Rebrain partono un giorno alla settimana e solo se è cambiato qualcosa (modello, regole, carattere, abbastanza ricordi nuovi); il rapporto del mattino dice cosa è stato saltato. Si regola in Impostazioni → Palestra.
- Dall'Echo non si possono scrivere ricordi né regole.

### Server
- **Risposte quasi il doppio più veloci** sul modello di casa grazie al generatore di bozze (MTP) e alla nuova versione del motore dei modelli: da circa 46 a circa 80 token al secondo nelle prove.
- Modo **Auto**: sceglie da solo il modo adatto alla richiesta.
- **Scheda dedicata al modello.** Sul server il modello resta sempre in memoria sulla sua scheda: i lavori notturni non lo scaricano e i cursori di permanenza valgono solo per i PC.
- **Hardware vero.** Processore, memoria, schede grafiche e chi le sta usando vengono letti dal server e mostrati nel pannello; Alisa li conosce quando le si chiede su cosa gira.
- Pagine per chi arriva da GitHub: versioni scaricabili, guida ai contributi, modelli per segnalazioni e proposte.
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
- I campi segreti delle Impostazioni non vengono più riempiti dal browser con una password salvata.
- «Cosa vedi dal citofono?» guarda davvero con la telecamera invece di rispondere con un sensore.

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

## Differenze 1.9b → 2.0b

1. **Un desktop, non solo una chat.** Prima c'era la pagina con i pannelli; ora, se vuoi, programmi, file, post-it e widget stanno in finestre, anche dal telefono.
2. **I file si gestiscono.** Prima si sfogliavano; ora si copiano, spostano, rinominano, caricano e si recuperano dal cestino.
3. **Il citofono risponde.** Parla con chi suona, prende messaggi e avvisa; non apre mai da sola.
4. **Una notte sola.** Prima quattro lavori con quattro orari; ora un giro unico che riprende da dove era rimasto.
5. **Si vede cosa esce.** La pagina «Riservatezza» dice, per ogni servizio, quali dati escono e quando.

## Differenze 1.8b → 1.9b

1. **Dalle correzioni alle regole.** Prima una correzione le restava davanti per un mese e poi spariva; ora viene verificata e, se è vera, diventa una regola che resta.
2. **Ricordi scelti, non in fila.** Prima entravano nell'ordine dell'elenco finché c'era spazio; ora decide la domanda, e le regole dette da te restano sempre.
3. **Si misura.** Ogni notte confronta la settimana con quella prima: quante correzioni, quante cose imparate.
4. **Più breve.** Niente monologhi quando le si parla di lei.
5. **Interfaccia a pezzi.** Stessa pagina, ma ogni parte sta nel suo file.

## Differenze 1.7b → 1.8b

1. **Dalla casa comandata alla casa sentita.** Prima eseguiva i comandi; ora sa in tempo reale cosa succede in casa, se ne accorge da sola e lo racconta con dati veri.
2. **Sa cosa ha a disposizione.** Occhi, posizioni, sensi, voce e mani sono contati al momento e messi davanti al modello: non dice più «non ho accesso» a ciò che ha.
3. **Non è più cucita su una casa.** Nomi, indirizzi, accento, dispositivi e mappa di casa escono dal codice e diventano impostazioni e file di dati.
4. **Su Discord è una presenza.** Risponde dal server, parla con gli ospiti senza rivelare nulla di casa, ricorda com'è ognuno e ha un carattere che non si ripete.
5. **Più veloce.** Il modello di casa genera quasi al doppio della velocità.
6. **Voce a scelta.** Oltre a quella di prima ci sono una voce in rete di qualità più alta e una locale quasi istantanea, e legge date, cifre e sigle come le direbbe una persona.
7. **Impara di notte da sola.** Rilegge le conversazioni intere e fa i lavori pesanti solo quando servono.
8. **Esce dallo schermo.** I dispositivi da tavolo hanno il suo firmware, il suo volto e il suo nome di risveglio.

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
