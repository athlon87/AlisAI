# AlisAI

### La tua assistente privata

🇮🇹 **Italiano** · [English](README.md)

![Il cervello di Alisa in 3D: ricordi, carattere, strumenti e casa in un grafo in cui si può girare e volare](docs/immagini/pc-cervello-3d.png)

**AlisAI** («Alisa») è un'assistente personale per la casa che gira sul tuo computer o sul tuo server. Parla e ascolta in italiano, ricorda quello che le dici, legge i tuoi documenti, sente e comanda la casa, e usa modelli di linguaggio **locali**: di base niente esce dal tuo computer.

> **Stato: beta, sperimentale.** È ideata e diretta da una persona sola, scritta in gran parte con l'aiuto dell'intelligenza artificiale e provata da pochi amici. Funziona, ma aspettati spigoli. Segnalazioni e idee sono benvenute: vedi [Come dare una mano](#come-dare-una-mano).

**In questa pagina:** [Cosa sa fare](#cosa-sa-fare) · [Da dove nasce](#da-dove-nasce) · [Provarla](#provarla) · [Versioni](#versioni) · [Privacy](#privacy-in-poche-righe) · [Documentazione](#documentazione) · [Come dare una mano](#come-dare-una-mano) · [Licenza](#licenza)

## Cosa sa fare
- **Chat e voce in italiano.** Riconoscimento vocale locale (Whisper); voci locali (Kokoro, Piper) oppure la voce di Windows.
- **Memoria.** Ricordi, promemoria, documenti (ricerca anche per significato) e una wiki personale che riordina di notte.
- **Impara dai propri errori.** Le correzioni che riceve diventano regole; di notte si allena, si misura e tiene solo i cambiamenti che migliorano i risultati.
- **Casa.** Con Home Assistant sente cosa succede mentre succede (chi entra, citofono, telecamere, consumi, robot, pacchi in arrivo) e comanda luci, prese, clima e robot. La mappa della casa la scopre da sola: nel codice non c'è nessuna casa precisa.
- **Strumenti.** Meteo e notizie, ricerca web, controllo del PC, file del NAS, rete, server Unraid, foto (Immich) e video (Jellyfin) se li hai già.
- **Dove la usi.** Interfaccia web (anche dal telefono) con avatar, grafo della memoria e pannelli; Discord a voce; Telegram.
- **Un carattere suo.** Ironica, di casa, obbediente: fa subito quello che le chiedi e non chiude ogni frase con una battuta.
- **Anche su un PC modesto.** Scegli tu quanto è grande il modello: vedi [docs/HARDWARE_E_MODELLI.md](docs/HARDWARE_E_MODELLI.md).

## Immagini

Scattate su un'istanza di prova vuota: nessuna casa collegata, nessun dato personale.

### Novità della 2.0b: la Modalità desktop

Programmi, testi e appunti in finestre, con Alisa sempre a portata. (Attività, testi e post-it nelle immagini sono inventati.)

![La Modalità desktop: finestre Attività e Testi, post-it, orologio e calendario](docs/immagini/pc-desktop.png)

| Un tasto porta i post-it davanti alle finestre | Calendario e calcolatrice |
|---|---|
| ![I post-it in primo piano sopra le finestre](docs/immagini/pc-desktop-postit.png) | ![Il calendario con le scadenze delle attività e la calcolatrice](docs/immagini/pc-desktop-calendario.png) |

Sul telefono la stessa scrivania sta in una colonna, con i post-it subito sotto l'ora. (Scattata a misura di telefono, non su un telefono vero.)

<img src="docs/immagini/telefono-desktop.png" alt="La Modalità desktop a misura di telefono: ora, post-it e programmi" width="300">

### Le altre schermate

**Il cervello di Alisa.** Ricordi, carattere, strumenti e casa in un grafo che si può esplorare.

![Il layout «Cervello»: il grafo di ciò che Alisa sa e sa fare](docs/immagini/pc-cervello.png)

**La schermata principale.** Alisa al centro, i motori a sinistra, il pannello di casa a destra.

![Schermata principale di AlisAI](docs/immagini/pc-principale.png)

| Una conversazione | Gli avatar |
|---|---|
| ![Una breve conversazione con Alisa](docs/immagini/pc-conversazione.png) | ![Quattro degli avatar inclusi: orbe, anello, cubo e cervello](docs/immagini/pc-avatar.png) |

| «Mente»: quello che ha imparato | «Sogno REM»: il lavoro della notte |
|---|---|
| ![La pagina Mente: ricordi e regole, tutti modificabili](docs/immagini/pc-mente.png) | ![La pagina Sogno REM: cosa fa Alisa di notte e cosa può decidere da sola](docs/immagini/pc-sogno-rem.png) |

| «Modi» | «Riservatezza» |
|---|---|
| ![La pagina Modi: Assistente, Programmatore, Umana, Studio, Silenziosa](docs/immagini/pc-modi.png) | ![La pagina Riservatezza: cosa resta in casa e cosa esce](docs/immagini/pc-riservatezza.png) |

**Sul telefono.** L'app Android 2.1: il primo avvio con il codice QR, Alisa, una conversazione e il menu «Altro». I cinque tasti in basso portano ad Alisa, Casa, Desktop, Sistemi e Altro. (Scattate a misura di telefono su un'istanza di prova vuota, non su un telefono vero; la conversazione è inventata.)

![L'app AlisAI sul telefono: primo avvio con il QR, schermata di Alisa, conversazione, menu Altro](docs/immagini/telefono.png)

**Parla con Alisa.** La barra con foto, chiamata, microfono e invio, e la chiamata a voce. La fotocamera si accende dal tasto in mezzo.

<img src="docs/immagini/telefono-parla.png" alt="La schermata di Alisa con la barra nuova e la chiamata a voce a tutto schermo" width="600">

## Da dove nasce
L'idea di AlisAI nasce guardando gli assistenti «alla Jarvis» fatti da altri, in particolare **Jarvis Local** di Mattia Esposito e i video di **Zubair Trabzada** (canale AI Workshop). AlisAI è una specie di sorellastra: stessa scintilla, strada diversa.

| | I progetti a cui si ispira | AlisAI |
|---|---|---|
| **Pensata per** | soprattutto il lavoro al computer | la casa e chi ci vive |
| **Lingua** | italiano (Jarvis Local), inglese (AI Workshop) | italiano |
| **Dove gira** | sul PC (Jarvis Local) o soprattutto con servizi in rete (AI Workshop) | sul tuo PC o sul tuo server di casa; i servizi in rete sono facoltativi e spenti di base |
| **Casa** | non è il loro centro | sente e comanda la casa tramite Home Assistant |
| **Come si ottiene** | su invito o seguendo i loro corsi | il codice è qui, leggibile da tutti |

Non è una classifica: sono progetti con scopi diversi, e la tabella riassume solo quello che gli autori raccontano nelle loro pagine pubbliche (dicembre 2026).

**Indipendenza.** AlisAI è un progetto indipendente, scritto da zero: non contiene codice né materiali di quei progetti e non è collegato né approvato dai loro autori. Non è affiliato a Marvel né a Disney: «Jarvis» qui indica solo un genere di assistente, non è il nome di questo progetto.

**Chi la fa.** È ideata, diretta e collaudata da una persona sola, che qui si firma **DannyDanno**, che non è un programmatore di professione: il codice è scritto in gran parte dall'intelligenza artificiale, sotto la sua direzione. 🇮🇹 **Made in Italy**: fatta interamente in Italia, con l'aiuto di Claude.

## Provarla
Ci sono due strade. La guida passo passo è in **[LEGGIMI.md](LEGGIMI.md)**.

| Strada | Per chi | Cosa serve |
|---|---|---|
| **Un solo PC Windows** | vuoi provarla subito, senza server | Windows 10 o 11, circa 10 GB liberi, internet per l'installazione. Meglio con una scheda video NVIDIA da 8 GB in su; funziona anche senza, con un modello più piccolo. |
| **Server di casa con Docker** | la vuoi sempre accesa (Unraid, NAS, Linux) | un server con Docker; per i modelli grandi una scheda video |

In breve, per il PC Windows: scarichi una versione dalla tabella qui sotto, prepari il pacchetto con uno script, fai doppio clic su `INSTALLA.cmd` e segui la procedura guidata. Non installa niente in Windows: tutto resta in una cartella, e per toglierla basta cancellarla.

> I pacchetti pronti («scarica e avvia») non sono ancora allegati alle versioni: per ora si parte dal codice, con i due comandi spiegati nella guida.

## App Android (beta)
L'app apre sul telefono **il tuo** AlisAI: da sola non fa niente. In tre passi:

1. Metti [Tailscale](https://tailscale.com) (gratuito per uso personale) sul computer di AlisAI e sul telefono, e attiva l'indirizzo `https://`.
2. Scarica **[AlisAI.apk](../../releases/download/2.0.1b/AlisAI.apk)** sul telefono e installalo. Non viene dal Play Store, quindi Android può mostrare un avviso.
3. Sul PC apri AlisAI → **Impostazioni → Collega un telefono**, poi nell'app premi **Inquadra il codice**. Niente chiavi da copiare.

Serve AlisAI 2.0.1b o più recente: la 2.0b non ha «Collega un telefono». Guida completa: **[android/ISTRUZIONI.md](android/ISTRUZIONI.md)** · novità e codice SHA-256: [pagina della versione](../../releases/tag/2.0.1b).

## Versioni

| Versione | Data | In una riga | Scarica |
|---|---|---|---|
| **2.0.1b** (ultima) | 21 dicembre 2026 | Parla con Alisa dal telefono, con l'app Android | [zip](../../archive/refs/tags/2.0.1b.zip) · [codice](../../tree/2.0.1b) · [app](../../releases/download/2.0.1b/AlisAI.apk) |
| 2.0b | 20 dicembre 2026 | Un posto dove lavorare | [zip](../../archive/refs/tags/2.0b.zip) · [codice](../../tree/2.0b) |
| 1.9b | 13 dicembre 2026 | Impara dai propri errori | [zip](../../archive/refs/tags/1.9b.zip) · [codice](../../tree/1.9b) |
| 1.8b | 6 dicembre 2026 | Sente la casa in tempo reale | [zip](../../archive/refs/tags/1.8b.zip) · [codice](../../tree/1.8b) |
| 1.7b | 4 dicembre 2026 | La voce diventa conversazione | [zip](../../archive/refs/tags/1.7b.zip) · [codice](../../tree/1.7b) |
| 1.6b | 4 novembre 2026 | Lavora anche di notte | [zip](../../archive/refs/tags/1.6b.zip) · [codice](../../tree/1.6b) |

Il ramo `main` può contenere lavoro in corso dopo l'ultima versione: per un uso tranquillo scarica una versione dalla tabella. Ogni versione ha la sua pagina di presentazione e la sua guida.

### Cosa è cambiato, versione per versione
L'elenco completo è in **[NOVITA.md](NOVITA.md)**. Qui il riassunto.

**2.0.1b: parla con Alisa dal telefono**
- **App Android (beta).** Si collega inquadrando un codice QR, senza chiavi da copiare.
- **Parla con Alisa.** Una chiamata a tutto schermo: parli, lei risponde a voce e torna ad ascoltare. La fotocamera si accende solo se serve, per farle vedere qualcosa dal vivo.
- **Foto al volo.** Un tasto scatta e allega la foto alla domanda; la guarda il modello principale, se ha la visione.
- **Desktop.** Post-it impilabili e icone da spostare anche dal telefono.

**2.0b: un posto dove lavorare**
- **Modalità desktop.** Programmi, file e appunti in finestre, come in un computer, con archiviazione del server in sola lettura, servizi e Negozio. [Guarda le immagini](#novità-della-20b-la-modalità-desktop).
- **Parla con chi suona al citofono.** Se nessuno risponde, accoglie corrieri e visitatori, prende i messaggi e avvisa i telefoni di casa. Da sola non apre mai e non dice se la casa è vuota.
- **Vede dalla videocamera.** In conversazione può guardare il fotogramma del momento, tenuto solo in memoria.
- **Risponde subito.** Il testo compare mentre lo scrive e la prima frase della voce è pronta in anticipo.
- **Hermes fa le ricerche lunghe** (sperimentale: nessuna ricerca vera ancora provata; spento senza chiave).
- **Suite.** Programmi per lavorare (PDF, lavagna, attività, codice, utilità) da scaricare e usare sul proprio server.
- **Pannello di casa più ordinato.** Telecamere senza doppioni e comandi raggruppati per tipo.
- **«Come sta il Wi-Fi?»** Legge i dati dell'access point da Home Assistant.
- **La notte è un giro unico**, **scelta automatica del modello** (spenta di partenza) e **pagina «Riservatezza»**.

**1.9b: impara dai propri errori**
- Le correzioni che riceve vengono verificate e, se sono vere, diventano regole che restano.
- Sceglie quali ricordi usare in base alla domanda; le regole dette da te restano sempre.
- Ogni notte confronta la settimana con quella prima: quante correzioni, quante cose imparate.
- Risposte più brevi.
- L'interfaccia è divisa in pezzi: stessa pagina, ma ogni parte sta nel suo file.

**1.8b: sente la casa**
- Sa in tempo reale cosa succede in casa, se ne accorge da sola e lo racconta con dati veri.
- Sa cosa ha a disposizione (occhi, sensi, voce, mani) e non dice più «non ho accesso» a ciò che ha.
- Non è più cucita su una casa: nomi, indirizzi e dispositivi sono impostazioni e file di dati, fuori dal codice.
- Su Discord è una presenza: parla con gli ospiti senza rivelare nulla di casa.
- Più veloce, con più voci a scelta; di notte impara da sola rileggendo le conversazioni.

**1.7b: la voce diventa conversazione**
- Modalità chiamata, stanza vocale di Discord e dispositivo vocale da tavolo.
- Fa quello che dice: esegue davvero i comandi chiari e non inventa azioni o dati.
- Privacy e spesa sotto controllo: «Tutto locale», Centro permessi, tetti di spesa in euro.
- Musica, radio, file, foto e video in un posto solo.
- Interfaccia rifatta per il telefono e Impostazioni su tre livelli.

**1.6b: lavora anche di notte**
- Palestra, Rebrain e Wiki girano in fila di notte; al mattino arriva un solo rapporto.
- Una regola nuova resta solo se le 33 prove della Palestra migliorano.
- Nasce la Wiki: la conoscenza diventa un insieme di file di testo leggibili e modificabili.
- Pacchetti con controllo di integrità, senza configurazioni vere dentro.
- Interfaccia più solida su finestre strette e tablet.

## Privacy, in poche righe
- Di base **niente esce dal tuo computer**: modello, voce, memoria e documenti restano da te.
- Escono solo le funzioni che accendi tu: ricerca web e meteo (le richieste), le voci **Edge** (il testo letto va a un servizio non ufficiale di Microsoft), Radio Browser, il download di modelli e voci, e un servizio IA esterno se ne scegli uno.
- Le chiavi (token, API) stanno solo sul tuo computer, in file leggibili da te.
- Le segnalazioni di errore sono spente finché non le accendi, e prima di partire i dati personali vengono mascherati.
- I valori di casa tua (indirizzi, nomi, chiavi) non vanno mai nel codice: stanno in `config.yaml`, in `.env` e nella cartella `dati/`, che restano sul tuo computer.
- Cosa NON è garantito: un modello di linguaggio può sbagliare. AlisAI chiede conferma prima delle azioni delicate, ma sei tu a decidere cosa darle da fare.

## Documentazione
| Argomento | Dove |
|---|---|
| Installazione e primo avvio | [LEGGIMI.md](LEGGIMI.md) |
| Questa pagina in inglese | [README.md](README.md) |
| Novità e differenze tra versioni | [NOVITA.md](NOVITA.md) |
| Cosa è in programma | [ROADMAP.md](ROADMAP.md) |
| Server Unraid, passo passo | [server/INSTALLA_SU_UNRAID.md](server/INSTALLA_SU_UNRAID.md) |
| Sensi di casa e Home Assistant | [docs/SENSI_DI_CASA.md](docs/SENSI_DI_CASA.md) |
| Schede video e modelli | [docs/HARDWARE_E_MODELLI.md](docs/HARDWARE_E_MODELLI.md) |
| Discord | [server/DISCORD.md](server/DISCORD.md) |
| Regole per chi modifica il codice (anche con un'IA) | [AGENTS.md](AGENTS.md) |

## Come dare una mano
- **Hai trovato un problema?** [Apri una segnalazione](../../issues/new?template=segnalazione_problema.md): versione, cosa hai fatto, cosa ti aspettavi.
- **Hai un'idea?** [Proponila](../../issues/new?template=idea.md): che problema risolve e come la immagini.
- **Vuoi scrivere codice?** Leggi [CONTRIBUTING.md](CONTRIBUTING.md) e il [Codice di condotta](CODE_OF_CONDUCT.md). Per le cose grandi apri prima una proposta, così non lavori a vuoto.
- **Una vulnerabilità?** Non in pubblico: segui [SECURITY.md](SECURITY.md).

Le idee accolte finiscono in [ROADMAP.md](ROADMAP.md); quelle realizzate in [NOVITA.md](NOVITA.md), con il nome di chi le ha proposte se lo desidera.

## Sicurezza
AlisAI si apre di base solo sul computer dove gira. Per usarla da fuori casa usa una VPN tua (per esempio Tailscale), sempre con la chiave di accesso. Non esporla direttamente su internet.

## Licenza
AlisAI è software libero, distribuito con la licenza **GNU AGPL-3.0** (il testo è nel file [LICENSE](LICENSE)): puoi usarla, studiarla, modificarla e ridistribuirla. Se la distribuisci, o la offri ad altri come servizio in rete, devi rendere disponibile il codice delle tue modifiche con la stessa licenza. Gli avvisi sui componenti di terzi sono in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Il nome «AlisAI» e il logo restano del loro autore.

## Sostenere il progetto
AlisAI è e resta usabile **per intero e gratis**: nessuna funzione è a pagamento, e non lo diventerà.

Dietro c'è una persona sola, che ci lavora nel tempo libero: sere, notti e fine settimana passati a idearla, provarla in casa propria, correggerla e rifarla quando non andava. A questo si aggiungono costi veri: la corrente di un server sempre acceso, le schede video, i servizi di intelligenza artificiale usati per scriverla e collaudarla.

Se AlisAI ti è utile, o anche solo ti piace l'idea, una donazione volontaria aiuta a tenerla viva e a farla crescere. Non compra niente e non sblocca niente: è un grazie, e un modo per dire «vai avanti».

🚧 **Lavori in corso:** il modo per donare verrà indicato qui.

Contano anche gli aiuti che non costano nulla:
- **una stella** al progetto qui su GitHub, così lo trovano altre persone;
- **una segnalazione** quando qualcosa non va, o il racconto di come l'hai installata;
- **parlarne** a chi potrebbe usarla.
