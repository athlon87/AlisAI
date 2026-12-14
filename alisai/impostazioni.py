"""Impostazioni avanzate di AlisAI: elenco di tutto ciò che si può regolare (con spiegazioni), lettura e salvataggio.

I valori scelti stanno in dati/config_utente.yaml (hanno la precedenza su config.yaml); le chiavi segrete nel file .env.
Ogni voce dice se si applica subito o richiede il riavvio del servizio."""
from __future__ import annotations

import logging
from pathlib import Path

import yaml

from alisai.config import DATA, ROOT

log = logging.getLogger("impostazioni")

ON_OFF = [["true", "Sì"], ["false", "No"]]
PR = [["profilo", "Come il profilo scelto"]]   # Impostazioni → Chiamata: «come il profilo» o una scelta propria
SN = PR + [["true", "Sì"], ["false", "No"]]
DURATE = [["1m", "1 minuto"], ["3m", "3 minuti"], ["5m", "5 minuti"], ["15m", "15 minuti"], ["60m", "1 ora"], ["-1", "Mai (sempre in memoria)"]]
ACCEL = [["auto", "AUTO (sceglie da solo il meglio)"], ["gpu", "Scheda video (GPU)"], ["cpu", "Processore (CPU)"], ["misto", "Misto GPU + CPU (poca VRAM)"]]


def _servizi_esterni() -> list[list[str]]:
    """Elenco dei servizi scelgibili (da alisai.cloud): Claude, servizi con chiave API, programmi con abbonamento."""
    from alisai import cloud
    voci = [[k, v["nome"]] for k, v in cloud.PROVIDERS.items() if not v.get("dedicato")]   # Hermes ha la sua sezione: non sostituisce Claude
    return voci + [[k, v["nome"]] for k, v in cloud.CLI_PRESET.items()]


SERVIZI_ESTERNI = _servizi_esterni()

# (chiave, sezione, etichetta, tipo, opzioni/min-max, spiegazione, riavvio)
VOCI = [
    ("interfaccia.lab", "Modalità Lab", "🛠 Modalità sviluppatore", "bool", None, "Spenta, Alisa è semplice: le scelte importanti sono già fatte per te. Accesa vedi tutto: ogni impostazione, tutti i modi, Palestra, Rebrain e Wiki uno per uno, gli strumenti tecnici e i moduli sperimentali, a tuo rischio. Cambia ciò che vedi, non ciò che Alisa fa: le scelte già fatte restano valide anche se la spegni. Si accende anche dal tasto «Sviluppatore» in fondo al menu delle impostazioni.", False),
    ("interfaccia.minimal", "Modalità Lab", "Solo l'essenziale", "bool", None, "Ancora meno impostazioni, compatte: solo quelle per cominciare. Le scelte nascoste restano valide. Con la modalità sviluppatore accesa non ha effetto.", False),
    # ---- Generali
    ("nome_utente", "Generali", "Il tuo nome", "testo", None, "Come ti chiama Alisa.", False),
    ("citta", "Generali", "Città (meteo)", "testo", None, "Usata per meteo e previsioni.", False),
    ("mente.impara_auto", "Generali", "Impara da sola dai tuoi discorsi", "bool", None,
     "Quando dici qualcosa di durevole (chi sei, preferenze, come vuoi essere trattato) lo ricorda, solo in locale. Lo vedi e lo cancelli in Mente.", False),
    ("modi.auto", "Generali", "Sceglie da sola la modalità", "bool", None,
     "A ogni frase decide lei come rispondere: casa per i comandi di casa, programmatore per il codice, segretaria per agenda e promemoria, voce o umana quando parli, "
     "studio per le domande da approfondire, tono serio senza battute quando l'argomento pesa. Decide anche se ragionare (mai a voce). "
     "Resta sempre lo stesso modello già caricato, quindi nessuna attesa. Su Discord tiene il suo carattere. Spento: usa solo la modalità che scegli tu.", False),
    ("cervello.post_filtro", "Generali", "Risposte più naturali (filtro)", "bool", None,
     "Toglie dalle risposte le formule da assistente (aperture come «Certamente!», chiusure come «se hai bisogno dimmelo», markdown, azioni tra asterischi). Non cambia mai il contenuto.", False),
    ("personalita", "Generali", "Carattere", "scelta", [["tagliente", "Tagliente e pungente"], ["brillante", "Brillante e sarcastica"], ["spiritosa", "Spiritosa e affettuosa"], ["dolce", "Dolce e rassicurante"], ["gentile", "Calma e gentile"], ["sobria", "Sobria e diretta"], ["professionale", "Professionale e concisa"]],
     "Come ti parla: cambia tono e battute.", False),
    ("coscienza", "Generali", "Consapevolezza di sé", "scelta", [["robotica", "Robotica (sobria)"], ["consapevole", "Consapevole (realistica)"], ["fantascienza", "Fantascienza (computer di bordo)"]],
     "Quanto Alisa parla di sé: sa di essere un'IA che impara, a quali servizi e dispositivi è collegata e cosa ha imparato. «Robotica» la spegne; «Fantascienza» aggiunge un tocco da computer di bordo. Non cambia mai privacy e conferme.", False),
    # ---- Cervello
    ("cervello.ollama_server_ragionamento", "Cervello", "Ragionamento (thinking)", "bool", None,
     "Il modello «pensa» prima di rispondere: usa meglio gli strumenti ma è più lento. Disattivalo per risposte rapide.", False),
    ("cervello.scelta_modello", "Cervello", "Scelta automatica del modello", "scelta",
     [["spenta", "Spenta"], ["pensa", "Solo quando serve pensare"], ["veloce", "Veloce per le chiacchiere"], ["forte", "Anche il modello forte (solo per iscritto)"]],
     "Alisa decide frase per frase quanto impegno serve. «Solo quando serve pensare»: stesso modello, ragiona solo per conti, logica e richieste in più passaggi. "
     "«Veloce per le chiacchiere»: in più, le battute brevi le prende un modello piccolo che resta in memoria accanto al principale. "
     "«Anche il modello forte»: in più, per codice e richieste scritte lunghe e difficili carica il modello forte al posto del principale (qualche secondo di attesa), poi rimette il principale. "
     "A voce il modello non cambia mai, e tutto ciò che riguarda la casa resta sempre al modello principale. Ogni cambio finisce nel registro con il suo motivo.", False),
    ("cervello.modello_veloce", "Cervello", "Modello veloce (chiacchiere)", "testo", None,
     "Il nome del modello piccolo, come compare nella pagina Modelli. Vuoto: quel livello resta spento. Serve che il server possa tenere due modelli in memoria.", False),
    ("cervello.modello_forte", "Cervello", "Modello forte (richieste scritte difficili)", "testo", None,
     "Il nome del modello forte, come compare nella pagina Modelli. Vuoto: quel livello resta spento.", False),
    ("cervello.modello_forte_vede", "Cervello", "Il modello forte vede le immagini", "bool", None,
     "Spento: se alla richiesta è allegata una foto risponde il modello principale.", False),
    ("cervello.modelli_caricabili", "Cervello", "Modelli che il server tiene in memoria insieme", "numero", [1, 4, 1],
     "Deve corrispondere a quanto è impostato sul server dei modelli. Con 1 il modello veloce resta spento: usarlo vorrebbe dire scaricare ogni volta il principale.", False),
    ("cervello.ollama_server_contesto", "Cervello", "Memoria della conversazione (token)", "numero", [2048, 32768, 1024],
     "Quanto testo il modello tiene a mente. Più alto = ricorda di più ma usa più VRAM e RAM.", False),
    ("cervello.max_turni_memoria", "Cervello", "Scambi ricordati", "numero", [2, 40, 1], "Quanti messaggi recenti rimandare al modello.", False),
    ("cervello.tieni_in_memoria", "Cervello", "Libera la VRAM dopo", "scelta", DURATE, "Dopo quanto tempo senza domande il modello esce dalla scheda video.", False),
    ("cervello.tieni_in_memoria_server", "Cervello", "Libera la VRAM del server dopo", "scelta", [["auto", "Automatico (scheda dedicata: resta sempre in memoria)"]] + DURATE,
     "Per la scheda del server. Una scheda grande dedicata (V100, 16 GB) conviene tenerla calda: così non ricarica il modello a ogni pausa.", False),
    ("cervello.etichetta_locale", "Cervello", "Nome della scheda del server", "testo", None, "Come la chiamano pannelli e Governor, es. «server (V100)». Dal nome capisco quanto è veloce.", True),
    ("cervello.tier_locale", "Cervello", "Classe della scheda del server", "scelta", [["auto", "Automatica (dalla VRAM)"], ["grande", "Grande (ragiona e ricorda come i PC)"], ["piccolo", "Piccola (risposte brevi e veloci)"]],
     "Con «Piccola» il contesto si accorcia e i compiti difficili passano ad altre schede. Con 8 GB o più conviene «Grande» o «Automatica».", True),
    ("modelli.vram_server_gb", "Cervello", "VRAM della scheda del server (GB, 0 = automatica)", "numero", [0, 96, 1], "Serve a stimare quali modelli ci stanno interi. 0: la deduco dal nome (V100 = 16 GB).", True),
    ("cervello.modalita", "Cervello", "Modalità", "scelta", [["ibrido", "Ibrida: locale + servizio esterno"], ["locale", "Solo locale"], ["claude", "Solo servizio esterno"]],
     "Da dove vengono le risposte.", False),
    # ---- Servizio esterno
    ("cervello.claude_uso", "Servizio esterno", "Quando usarlo", "scelta", [["off", "Mai"], ["chiedi", "Chiedimi ogni volta"], ["auto", "Automatico"],
                                                                             ["free", "FREE: solo un servizio gratuito"]],
     "Per le domande difficili: Claude, ChatGPT, Gemini, Groq… FREE = in automatico, ma solo con un servizio gratuito già configurato "
     "(scelto dal menu FREE ▾ in alto), con privacy sempre al massimo: esce solo la domanda, mai ricordi o dati di casa. Claude solo se lo chiedi.", False),
    # ---- Budget e costi (alisai/costi.py): tutte le cifre sono stime
    ("costi.attivo", "Budget e costi", "Controllo dei costi", "bool", None,
     "Stima quanto spendi con i servizi esterni (token veri quando il servizio li dice), tiene lo storico in dati/costi.json (solo date, modello, token e costo) e rispetta i tetti.", False),
    ("costi.tetto_giorno", "Budget e costi", "Tetto giornaliero totale (euro, 0 = nessuno)", "numero", [0, 1000, 0.5],
     "A 80 % ti avviso, al 100 % passo al cervello locale per i servizi a consumo fino a domani.", False),
    ("costi.tetto_mese", "Budget e costi", "Tetto mensile totale (euro, 0 = nessuno)", "numero", [0, 10000, 1],
     "Come sopra, per il mese: si riapre il primo del mese.", False),
    ("costi.tetto_richiesta", "Budget e costi", "Chiedimi prima se una richiesta costa più di (euro, 0 = mai)", "numero", [0, 100, 0.05],
     "Stima prima di mandare: se supera la soglia chiedo conferma.", False),
    ("costi.limiti", "Budget e costi", "Tetti per servizio", "testo", None,
     "Formato: servizio=euro al giorno/euro al mese[/richieste al giorno], separati da punto e virgola. Esempi: claude=2/30; openrouter=0/5; groq=-/-/200 (200 richieste al giorno, per i servizi gratuiti con limiti). 0 o - = nessun limite.", False),
    ("costi.cambio", "Budget e costi", "Cambio: euro per un dollaro", "numero", [0.5, 2, 0.01],
     "I listini sono in dollari per milione di token: qui li converto in euro.", False),
    ("costi.prezzi", "Budget e costi", "Tabella prezzi (dollari per milione di token)", "testo", None,
     "Formato: modello=ingresso/uscita, separati da punto e virgola (basta un pezzo del nome). Es.: gpt-4o-mini=0.15/0.60; claude-opus=5/25. Ha la precedenza sul listino indicativo di Alisa; per OpenRouter i prezzi si leggono dal sito. Claude con abbonamento e Hermes non si stimano in euro.", False),
    ("cervello.free_modello", "Servizio esterno", "FREE: modello (avanzato)", "testo", None,
     "Lascia vuoto: uso quello consigliato del servizio gratuito scelto. Con Hermes non serve (decide Hermes).", True),
    ("cervello.claude_privacy", "Servizio esterno", "Privacy: manda solo la domanda", "bool", None,
     "Al servizio esterno esce solo la domanda attuale, senza ricordi, nome o dati di casa.", False),
    ("cervello.claude_via", "Servizio esterno", "Claude: come collegarsi", "scelta",
     [["api", "Chiave API (a consumo)"], ["abbonamento", "Il mio abbonamento Claude (solo testo, senza chiave)"]],
     "Con l'abbonamento serve il login una tantum (server/CLAUDE_ABBONAMENTO.md): niente strumenti né foto, limiti d'uso del tuo piano. Solo per Claude e uso personale.", True),
    ("cervello.claude_modello_abbonamento", "Servizio esterno", "Modello con l'abbonamento", "testo", None,
     "sonnet (consigliato, consuma meno), opus o haiku.", True),
    ("cervello.cloud.provider", "Servizio esterno", "Servizio", "scelta", SERVIZI_ESTERNI,
     "Quale servizio usare. Con «abbonamento» si usa il login del programma ufficiale (solo testo, niente strumenti); con una chiave API a consumo o gratuita si usa il servizio direttamente.", True),
    ("cervello.cloud.comando", "Servizio esterno", "Comando personalizzato (programmi con abbonamento)", "testo", None,
     "Solo per i servizi «abbonamento»: es. gemini -p {prompt}  ·  codex exec {prompt}  ·  agy -p {prompt}. Verifica i flag con «programma --help». Vuoto = comando predefinito.", True),
    ("cervello.cloud.modello", "Servizio esterno", "Modello", "testo", None, "Nome del modello (lascia vuoto per quello consigliato dalla procedura guidata).", True),
    ("cervello.cloud.url", "Servizio esterno", "Indirizzo (solo «Altro»)", "testo", None, "Es. https://api.miodominio.it/v1", True),
    ("@CLOUD_API_KEY", "Servizio esterno", "Chiave API generica (vale per il servizio scelto)", "segreto", None, "Resta solo su questo computer (file .env). Se il servizio ha una chiave sua (sotto), usa quella.", True),
    ("@OPENAI_API_KEY", "Servizio esterno", "Chiave API ChatGPT (OpenAI)", "segreto", None, "Facoltativa: così puoi cambiare servizio senza riscrivere le chiavi.", True),
    ("@GEMINI_API_KEY", "Servizio esterno", "Chiave API Gemini (Google)", "segreto", None, "Facoltativa.", True),
    ("@GROQ_API_KEY", "Servizio esterno", "Chiave API Groq", "segreto", None, "Facoltativa.", True),
    ("@OPENROUTER_API_KEY", "Servizio esterno", "Chiave API OpenRouter", "segreto", None, "Facoltativa.", True),
    ("@MISTRAL_API_KEY", "Servizio esterno", "Chiave API Mistral", "segreto", None, "Facoltativa.", True),
    ("@DEEPSEEK_API_KEY", "Servizio esterno", "Chiave API DeepSeek", "segreto", None, "Facoltativa.", True),
    ("@XAI_API_KEY", "Servizio esterno", "Chiave API Grok (xAI)", "segreto", None, "Facoltativa.", True),
    ("@TOGETHER_API_KEY", "Servizio esterno", "Chiave API Together AI", "segreto", None, "Facoltativa.", True),
    ("@CEREBRAS_API_KEY", "Servizio esterno", "Chiave API Cerebras", "segreto", None, "Facoltativa.", True),
    ("@FIREWORKS_API_KEY", "Servizio esterno", "Chiave API Fireworks", "segreto", None, "Facoltativa.", True),
    ("@NVIDIA_API_KEY", "Servizio esterno", "Chiave API NVIDIA NIM", "segreto", None, "Facoltativa.", True),
    ("@SAMBANOVA_API_KEY", "Servizio esterno", "Chiave API SambaNova", "segreto", None, "Facoltativa.", True),
    ("@ANTHROPIC_API_KEY", "Servizio esterno", "Chiave API di Claude", "segreto", None, "Resta solo su questo computer (file .env).", True),
    # ---- Hermes: servizio esterno dedicato e separato da Claude (coesiste, non lo sostituisce). Si attiva da sé appena c'è la chiave;
    # si usa dicendo «chiedi a Hermes» o col comando /hermes, non dal menu «Servizio esterno» qui sopra.
    ("@HERMES_API_KEY", "Hermes", "Chiave API (server di casa)", "segreto", None,
     "AI esterna FREE (gratuita, con dei limiti che dipendono dal modello scelto dentro Hermes stesso; puoi cambiarlo per uno a pagamento). "
     "La stessa impostata come API_SERVER_KEY nel .env di Hermes sul server. Presente = Hermes disponibile; vuota = spento. Resta solo su questo computer (file .env).", True),
    ("cervello.hermes_privacy", "Hermes", "Privacy: manda solo la domanda", "bool", None,
     "Acceso (consigliato): a Hermes esce solo la domanda attuale, senza ricordi, nome o dati di casa, e mai gli strumenti (niente casa/PC/file in ogni caso). "
     "Spento: esce anche la cronologia della conversazione — comunque mai gli strumenti.", True),
    ("cervello.hermes_url", "Hermes", "Indirizzo di Hermes (rete di casa)", "testo", None,
     "Dove risponde Hermes sul tuo server, per esempio http://192.168.1.10:8642/v1 (cambia l'indirizzo col tuo server). Lascia vuoto per l'indirizzo predefinito. "
     "Solo rete di casa: mai un indirizzo su Internet.", True),
    ("cervello.hermes_modello", "Hermes", "Modello (avanzato)", "testo", None,
     "Lascia vuoto: usa il modello che hai scelto dentro Hermes stesso. Da cambiare solo se in Hermes hai attivato più profili/modelli con nomi diversi.", True),
    # ---- Accelerazione
    ("accelerazione.llm", "Accelerazione", "Cervello (modello di linguaggio)", "scelta", ACCEL,
     "AUTO lascia decidere a Ollama. «CPU» libera la scheda video per i giochi (più lento); «GPU» forza tutto sulla scheda.", False),
    ("voce.whisper_device", "Accelerazione", "Riconoscimento vocale (Whisper)", "scelta", [["auto", "AUTO (prova la GPU, poi la NPU/grafica Intel, poi la CPU)"], ["cuda", "Scheda video NVIDIA"], ["intel", "NPU / grafica Intel (serve il componente «Accelerazione Intel»)"], ["cpu", "Processore"]],
     "Dove gira il riconoscimento della tua voce. «Intel» è in beta: se non parte torna al processore.", True),
    ("voce.whisper_compute", "Accelerazione", "Precisione di Whisper", "scelta", [["int8", "int8 (leggero, consigliato)"], ["int8_float16", "int8 + float16 (GPU)"], ["float16", "float16 (GPU recente)"]],
     "Più leggero = più veloce e meno VRAM.", True),
    ("voce.whisper_modello", "Accelerazione", "Modello di riconoscimento", "scelta", [["tiny", "tiny (velocissimo, impreciso)"], ["base", "base"], ["small", "small (equilibrato)"],
     ["medium", "medium"], ["large-v3-turbo", "large-v3-turbo (il migliore, pesante)"]], "Più grande capisce meglio ma pesa di più.", True),
    # ---- Voce
    ("voce.tts", "Voce", "Motore della voce", "scelta", [["kokoro", "Kokoro (neurale, locale)"], ["piper", "Piper (leggero, locale)"], ["edge", "Edge (neurale, online gratuito)"], ["polly", "Amazon Polly (online, a pagamento)"],
     ["sapi", "Voce di Windows"], ["clone", "La mia voce (clonata)"]], "Qualità, peso e se serve internet.", True),
    ("voce.kokoro_voce", "Voce", "Voce Kokoro", "scelta", [["if_sara", "Sara (femminile)"], ["im_nicola", "Nicola (maschile)"]], "", True),
    ("voce.piper_voce", "Voce", "Voce Piper", "scelta", [["voci/it_IT-paola-medium.onnx", "Paola"], ["voci/it_IT-riccardo-x_low.onnx", "Riccardo (maschile, leggerissima)"]], "", True),
    ("voce.edge_voce", "Voce", "Voce Edge", "scelta", [["it-IT-ElsaNeural", "Elsa"], ["it-IT-IsabellaNeural", "Isabella"], ["it-IT-DiegoNeural", "Diego (maschile)"]],
     "Voci neurali di Microsoft: molto naturali, richiedono internet.", True),
    ("voce.polly_voce", "Voce", "Voce Polly", "scelta", [["Beatrice", "Beatrice (solo motore generativo)"], ["Bianca", "Bianca"], ["Adriano", "Adriano (maschile)"]],
     "Amazon Polly: servono AWS_ACCESS_KEY_ID e AWS_SECRET_ACCESS_KEY nel .env. Se non risponde si usa Edge.", True),
    ("voce.polly_motore", "Voce", "Motore Polly", "scelta", [["neural", "Neurale"], ["generative", "Generativo (più naturale, costa di più)"]], "", True),
    ("voce.polly_alza", "Voce", "Polly: voce più chiara", "numero", [1.0, 1.25, 0.01], "Alza il tono senza cambiare il ritmo. 1 = originale, 1.13 = più chiara.", True),
    ("voce.polly_volume", "Voce", "Polly: volume", "numero", [0.5, 3.0, 0.1], "Polly esce più bassa di Edge: 1.6 la porta allo stesso livello.", True),
    ("@AWS_ACCESS_KEY_ID", "Voce", "Polly: ID chiave di accesso AWS", "segreto", None, "Dell'utente IAM con il solo permesso di Polly. Resta nel file .env del server.", True),
    ("@AWS_SECRET_ACCESS_KEY", "Voce", "Polly: chiave segreta AWS", "segreto", None, "Si vede una sola volta quando la crei su AWS. Resta nel file .env del server.", True),
    ("voce.velocita", "Voce", "Velocità", "numero", [0.7, 1.5, 0.05], "1 = normale.", False),
    ("voce.tono_auto", "Voce", "Tono secondo la risposta", "bool", None, "Con la voce Edge: più vivace se scherza o punzecchia, un po' più lenta se consola o ringrazia, calma se informa. Il tono si sceglie sul server, dal testo della risposta.", False),
    ("voce.accento", "Voce", "Accento o dialetto di casa", "testo", None, "Facoltativo, una parola: per esempio romano, veneto, napoletano. Aiuta Alisa a capire la voce trascritta e, su Discord, a rispondere con un leggero accento. Vuoto = italiano neutro.", False),
    ("voce.modi_di_dire", "Voce", "Modi di dire di casa", "testo", None, "Facoltativo: parole di casa e cosa vogliono dire, nel formato parola = significato, separate da virgola. Alisa le capisce quando le sente.", False),
    ("voce.intercalari", "Voce", "Intercalari che Alisa può usare", "testo", None, "Facoltativo: qualche parola tipica, separata da virgola, che Alisa usa ogni tanto su Discord quando hai scelto un accento.", False),
    ("voce.pronunce", "Voce", "Come pronunciare certi nomi", "testo", None, "Facoltativo: nel formato Scritto=Pronunciato, separati da punto e virgola. Serve quando la voce legge male un nome.", True),
    # ---- Chiamata (alisai/chiamata.py): conversazione a voce continua e chiamata Discord
    ("chiamata.tasto", "Chiamata", "Tasto 📞 AI: con chi parlo", "scelta", [["altra_ia", "Un'altra IA"], ["ospiti", "Persone ospiti"], ["io", "Io (il proprietario)"]],
     "COME FUNZIONA: 1) scegli qui con chi parli (di solito «Un'altra IA»); 2) premi il tasto 📞 AI in alto nella barra; 3) metti l'altra IA (telefono o altro dispositivo) vicino al microfono, o usa il cavo audio virtuale; 4) Alisa risponde da sola, a voce; per finire premi di nuovo il tasto. Il profilo vale SOLO per la durata della chiamata avviata con il tasto, poi si torna a «Io». Regola in breve: se premi solo l'auto-microfono e parli tu, Alisa sa che sei tu e non applica restrizioni.", False),
    ("chiamata.con", "Chiamata", "Conversazione continua normale (senza tasto AI)", "scelta", [["io", "Io (il proprietario): i miei strumenti, il mio nome"], ["altra_ia", "Un'altra IA (sempre, anche se parlo io)"], ["ospiti", "Persone ospiti (sempre)"]],
     "Il profilo usato quando parli a voce con l'auto-microfono o in una chiamata Discord SENZA aver premuto il tasto AI. Di partenza «Io»: compatto, senza ragionamento lento e con anti-ripetizione, ma con i tuoi strumenti e il tuo nome. Cambialo solo se vuoi che sia sempre così.", False),
    ("chiamata.attiva", "Chiamata", "Profilo compatto anche nella conversazione normale", "bool", None, "Acceso: quando parli a voce (senza tasto AI) valgono le protezioni compatte del profilo «con chi parlo» qui sopra (risposte brevi, niente ragionamento lento, niente ripetizioni). Spento: la conversazione continua resta com'era. NON avvia nessuna chiamata e non riguarda il tasto 📞 AI, che applica sempre il suo profilo.", False),
    ("chiamata.ragiona", "Chiamata", "Ragionamento in chiamata", "scelta", PR + [["true", "Acceso (più lento)"], ["false", "Spento (consigliato)"]], "A voce il ragionamento allunga i tempi (13-34 s) e con il modello piccolo peggiora i loop.", False),
    ("chiamata.risposte", "Chiamata", "Lunghezza delle risposte", "scelta", PR + [["breve", "Brevi: 1-3 frasi"], ["normale", "Normali"]], "In chiamata le risposte sono lette ad alta voce.", False),
    ("chiamata.compatto", "Chiamata", "Contesto compatto", "scelta", SN, "Persona breve, pochi strumenti, ultimi 4 scambi: il prompt resta sotto il 60 % del contesto del modello.", False),
    ("chiamata.anti_ripetizione", "Chiamata", "Anti-ripetizione", "scelta", SN, "Se una risposta è quasi uguale alle ultime tre la riformula una volta; se resta uguale risponde con una frase brevissima.", False),
    ("chiamata.strumenti", "Chiamata", "Strumenti in chiamata", "scelta", PR + [["tutti", "Come sempre"], ["lettura", "Solo lettura (informazioni, nessuna azione)"], ["nessuno", "Nessuno"]],
     "Con un'altra IA o ospiti, di partenza nessuno: niente accesso a casa, PC, server o ai tuoi ricordi (con «Solo lettura» solo informazioni pubbliche o di stato).", False),
    ("chiamata.apprendimento", "Chiamata", "Apprendimento in chiamata", "scelta", PR + [["auto", "Automatico con prova"], ["proposte", "Solo proposte da approvare"], ["si", "Come sempre (solo il proprietario)"], ["no", "Spento"]],
     "Con un'altra IA o ospiti: ciò che consigliano diventa una regola candidata. «Automatico con prova»: si applica da sola SOLO se riguarda tono, stile o modo di conversare, è breve, non ha niente di sospetto e la Palestra dice che non peggiora nessuna prova (massimo 3 per chiamata e 6 al giorno), con «Annulla» sempre disponibile. «Solo proposte»: aspetta il tuo ok in «Cosa aspetta te». Mai direttamente nei ricordi.", False),
    ("chiamata.obiettivo", "Chiamata", "Obiettivo della chiamata", "scelta", [["rispondere_meglio", "Rispondere meglio"], ["tono", "Rivedere il mio tono e il carattere"], ["ripetizioni", "Evitare ripetizioni e risposte vuote"],
                                                                                   ["ragionamento", "Capire meglio come ragiono e come uso la memoria"], ["libero", "Libero (scrivo io qui sotto)"]],
     "Alisa guida la chiamata: apre con una domanda legata all'obiettivo, ne fa una per volta e dopo circa 8 scambi propone di concludere con un riepilogo.", False),
    ("chiamata.obiettivo_libero", "Chiamata", "Obiettivo libero (facoltativo)", "testo", None, "Una frase: su cosa vuoi che Alisa faccia domande all'altra IA. Con «Libero» sostituisce l'obiettivo, con gli altri si aggiunge.", False),
    ("chiamata.componenti_privati", "Chiamata", "Parole da non dire in chiamata", "testo", None, "Nomi di componenti, servizi o macchine di casa (separati da virgola) che Alisa non pronuncia mai a un'altra IA: vengono sostituiti con «un servizio di casa». Sono già inclusi Hermes, Ollama, Unraid, Immich, n8n, Home Assistant, Docker… e sempre nomi di persone, percorsi, indirizzi IP e dischi.", False),
    ("chiamata.argomenti_privati", "Chiamata", "Argomenti di casa da non trattare in chiamata", "testo", None, "Parole (separate da virgola) che, nella domanda di un'altra IA, fanno declinare ad Alisa senza interrogare il modello (in più di casa, famiglia, dispositivi, rete, Wi-Fi, telefoni, server, sensori, telecamere, posizione, dati personali…).", False),
    ("chiamata.automodifica", "Chiamata", "Modificare se stessa", "scelta", PR + [["no", "Mai"], ["proponi", "Può solo proporre a parole"], ["conferma", "Solo il proprietario, con conferma"]],
     "Impostazioni, regole e carattere non cambiano da sole in chiamata. Le voci che non sono del proprietario non hanno mai questi strumenti.", False),
    # ---- Casa
    ("home_assistant.url", "Casa", "Home Assistant: indirizzo", "testo", None, "Es. http://192.168.1.50:8123", True),
    ("@HA_TOKEN", "Casa", "Home Assistant: token", "segreto", None, "Token di accesso a lungo termine (Profilo → Sicurezza).", True),
    ("sensi.attivo", "Casa", "Sensi di casa (consapevolezza)", "bool", None, "Alisa ascolta Home Assistant in tempo reale: chi entra ed esce, l'auto, citofono e telecamere, frigo, TV, robot aspirapolvere, luci, consumi. Tiene un diario di 14 giorni, impara le abitudini e lo usa quando le parli (solo tu e la famiglia, mai gli ospiti).", False),
    ("sensi.vista", "Casa", "Guarda con i suoi occhi le telecamere", "bool", None, "Quando citofono o giardino vedono una persona o un veicolo, o suonano, guarda l'immagine con il modello già caricato sul server (niente servizi esterni) e annota cosa vede.", False),
    ("sensi.iniziativa", "Casa", "Parla da sola quando serve", "bool", None, "Avvisa da sola: suonano al citofono, frigo aperto da più di 3 minuti, auto aperta di notte, cancello aperto con la casa vuota, robot aspirapolvere in errore. Nella stanza Discord se c'è, nell'app e su Telegram se sei fuori casa.", False),
    ("sensi.casse", "Casa", "Avvisi anche dalle casse di casa", "bool", None, "Gli avvisi importanti (citofono, frigo aperto…) li dice anche dalla cassa scelta, solo di giorno (8-23) e solo se in casa c'è qualcuno.", False),
    ("sensi.cassa", "Casa", "Cassa per gli avvisi", "testo", None, "Da quale cassa parla quando avvisa da sola: il nome della cassa o della stanza come in Home Assistant, oppure «tutte». Vuoto = la prima cassa trovata (o quella indicata in dati/casa_sensi.json).", False),
    ("sensi.citofono_tv", "Casa", "Schermi per il citofono", "testo", None, "Su quali televisori o casse annuncia il citofono: uno o più nomi separati da virgola, come in Home Assistant (per esempio i televisori di due stanze). Vuoto = la cassa degli avvisi.", False),
    ("sensi.citofono_suono", "Casa", "Suono di campanello prima dell'annuncio", "bool", None, "Quando suonano al citofono, prima della voce si sente un din-don.", False),
    ("sensi.citofono_foto", "Casa", "Fotografia del citofono sugli schermi", "bool", None, "Insieme alla voce manda ai televisori la fotografia della telecamera del citofono e la scritta di ciò che dice. La mostrano i televisori che lo sanno fare (per esempio quelli con Chromecast).", False),
    ("sensi.citofono_spegni", "Casa", "Dopo l'annuncio spegne i televisori che ha acceso", "bool", None, "Finito l'annuncio spegne solo i televisori che erano spenti prima che suonassero. Uno già acceso, o su cui nel frattempo hai messo altro, resta com'è.", False),
    ("sensi.citofono_torna", "Casa", "Dopo l'annuncio rimette il televisore dov'era", "bool", None, "Se stavi guardando il televisore quando suonano, finito l'annuncio lo rimette sull'ingresso di prima (per esempio HDMI o un'app), quando Home Assistant lo sa dire. Non lo spegne.", False),
    ("sensi.luogo", "Casa", "Nome del posto quando siete fuori casa", "bool", None, "Quando chiedi «dove sono?» o «dov'è la macchina?» Alisa legge il GPS da Home Assistant e chiede a OpenStreetMap il nome del posto. Esce solo la posizione arrotondata a circa 1 km, mai quella esatta. Spento: dice solo distanza e direzione da casa.", False),
    ("sensi.echo", "Casa", "Ascolta e risponde dagli Echo", "bool", None, "Con «Alexa Media Player» in Home Assistant: dici «Alexa, chiedi ad Alisa…» oppure «Alexa, Alisa…», lei legge la frase capita da Alexa e risponde dallo stesso Echo. Chi parla all'Echo è trattato come uno di casa qualunque: le azioni delicate chiedono conferma.", False),
    ("home_assistant.assist_veloce", "Casa", "Comandi rapidi di casa", "bool", None, "I comandi brevi li esegue direttamente Home Assistant (meno di un secondo).", False),
    # ---- Documenti
    ("archivio.attivo", "Documenti", "Database memoria (documenti)", "bool", None, "Indicizza le cartelle indicate per cercare nei tuoi documenti.", True),
    ("archivio.aggiorna_ogni_ore", "Documenti", "Aggiorna l'indice ogni (ore)", "numero", [1, 48, 1], "", True),
    # ---- Avvio
    ("avvio.browser", "Avvio", "Apri AlisAI con", "scelta", [["predefinito", "Il browser predefinito di Windows"], ["msedge", "Microsoft Edge"], ["chrome", "Google Chrome"],
     ["firefox", "Firefox"], ["brave", "Brave"]], "Solo versione per un solo PC.", False),
    ("avvio.finestra_app", "Avvio", "Come finestra a sé", "bool", None, "Senza barra degli indirizzi, come un programma.", False),
    # ---- Sistema
    ("monitor.attivo", "Sistema", "Avvisi proattivi (server)", "bool", None, "Controlli periodici su dischi, container e rete.", True),
    # ---- Sentinelle
    ("sentinelle.attive", "Sentinelle", "Sentinelle attive", "bool", None,
     "Interruttore generale. Controllano in background e ti avvisano da sole: solo gli avvisi GRAVI possono svegliarti, gli altri arrivano in silenzio o nel riepilogo.", False),
    ("sentinelle.silenzio_da", "Sentinelle", "Orario silenzioso: da", "testo", None, "Formato 22:30. Di notte solo gli avvisi gravi arrivano subito.", False),
    ("sentinelle.silenzio_a", "Sentinelle", "Orario silenzioso: fino a", "testo", None, "Formato 07:30.", False),
    ("sentinelle.riepilogo_ora", "Sentinelle", "Riepilogo giornaliero alle", "testo", None, "Un solo messaggio senza suono con le novità poco urgenti. Formato 08:00.", False),
    ("sentinelle.meteo.attiva", "Sentinelle", "Meteo: allerte per la zona di casa", "bool", None, "Vento forte, temporali, grandine, neve, caldo e freddo estremi. Esce solo il nome della città (coordinate arrotondate).", False),
    ("sentinelle.meteo.ogni_min", "Sentinelle", "Meteo: controlla ogni (minuti)", "numero", [10, 360, 5], "", False),
    ("sentinelle.zona_provincia", "Sentinelle", "Zona di casa: provincia", "testo", None, "La città è quella delle impostazioni Generali; qui aggiungi la provincia (es. Torino) così non si confonde con paesi omonimi. Escono solo città e provincia, mai l'indirizzo.", False),
    ("sentinelle.zona_lat", "Sentinelle", "Zona di casa: latitudine (avanzata, facoltativa)", "testo", None, "Di solito non serve: vuoto = si usano città e provincia. Se la compili, vince su di loro (punto approssimativo, es. 41.90).", False),
    ("sentinelle.zona_lon", "Sentinelle", "Zona di casa: longitudine (avanzata, facoltativa)", "testo", None, "Es. 12.49.", False),
    ("sentinelle.traffico.attiva", "Sentinelle", "Traffico: tempi di percorso", "bool", None, "Avvisa se un tuo percorso abituale è molto più lento del normale, solo nelle fasce d'ora di punta. Serve una chiave TomTom (gratuita).", False),
    ("sentinelle.traffico.ogni_min", "Sentinelle", "Traffico: controlla ogni (minuti)", "numero", [5, 120, 5], "", False),
    ("sentinelle.traffico.percorsi", "Sentinelle", "Traffico: percorsi", "testo", None,
     "Coordinate approssimate, MAI indirizzi: Lavoro=41.90,12.49>41.85,12.50;Palestra=… (arrotondate a circa 1 km prima di uscire).", False),
    ("sentinelle.traffico.fasce", "Sentinelle", "Traffico: fasce d'ora di punta", "testo", None, "Es. 06:30-09:30,16:30-19:30. Fuori dalle fasce non si interroga nessun servizio.", False),
    ("@TOMTOM_API_KEY", "Sentinelle", "Traffico: chiave TomTom", "segreto", None, "developer.tomtom.com (piano gratuito). Resta solo su questo computer.", True),
    ("sentinelle.consegne.attiva", "Sentinelle", "Spedizioni (Amazon e corrieri, da Gmail)", "bool", None, "Legge solo gli oggetti delle mail di conferma (sola lettura). Non apre né inoltra il testo.", False),
    ("sentinelle.consegne.ogni_min", "Sentinelle", "Spedizioni: controlla ogni (minuti)", "numero", [10, 360, 5], "", False),
    ("sentinelle.mail.attiva", "Sentinelle", "Mail importanti (Gmail)", "bool", None, "Sola lettura: guarda mittente e oggetto delle mail non lette (scadenze, solleciti, fatture…) e ti dice solo che ci sono, mascherate.", False),
    ("sentinelle.mail.ogni_min", "Sentinelle", "Mail: controlla ogni (minuti)", "numero", [5, 240, 5], "", False),
    ("sentinelle.mail.mittenti", "Sentinelle", "Mail: mittenti sempre importanti", "testo", None, "Parti dell'indirizzo separate da virgola (es. mamma@, @scuola.it). Restano solo sul computer.", False),
    ("sentinelle.calendari.attiva", "Sentinelle", "Calendari: appuntamenti imminenti", "bool", None, "Ti avvisa poco prima di un appuntamento (sola lettura, il luogo non viene mai citato).", False),
    ("sentinelle.calendari.anticipo_min", "Sentinelle", "Calendari: avvisa con anticipo (minuti)", "numero", [10, 240, 5], "", False),
    ("sentinelle.monitor.attiva", "Sentinelle", "Problemi del server nel quadro", "bool", None, "Dischi, container e rete segnalati dal monitor compaiono anche nella pagina Flussi.", False),
    # ---- Rebrain
    ("rebrain.attivo", "Rebrain (opzioni)", "Rebrain attivo", "bool", None, "Permette le sessioni di auto-miglioramento (tasto REBRAIN). Lavora solo con il modello locale del server; le proposte non si applicano mai da sole.", False),
    ("rebrain.auto", "Rebrain (opzioni)", "Parte da solo", "bool", None, "Lancia una sessione in automatico, ma solo con l'app aperta (mai a app chiusa).", False),
    ("rebrain.autonomia", "Rebrain (opzioni)", "Quanto decide da solo", "scelta", [["0", "0 · Manuale: decido tutto io"], ["1", "1 · Prudente: applica da sola solo le 🟢 tranquille"],
     ["2", "2 · Equilibrato: applica 🟢 e 🟡, chiede per le 🔴"], ["3", "3 · Autonomo: applica tutto, con avviso in chat (si può annullare)"]],
     "Vale di giorno e di notte. Ogni proposta ha un colore: 🟢 tranquilla (un ricordo di contorno o una preferenza), 🟡 da guardare (cambia come ti conosce o come risponde), 🔴 delicata (tocca ricordi esistenti o regole di casa). Quello che applica da solo resta annullabile.", False),
    ("rebrain.modello", "Rebrain (opzioni)", "Modello per Rebrain (facoltativo)", "testo", None, "Vuoto = lo stesso del server (piccolo). Con una scheda più grossa (es. V100) scrivi qui un modello più capace già installato su Ollama: le proposte miglioreranno.", False),
    ("rebrain.ricco", "Rebrain (opzioni)", "Modalità ricca (modello grande)", "bool", None, "Da accendere quando il modello è più capace (es. con la V100): più proposte per blocco e anche archivio, log, NAS e dispositivi diventano fonti di proposte (sempre con citazione).", False),
    ("wiki.attiva", "Second brain (wiki)", "Ordina gli appunti di notte", "bool", None, "Ogni notte Alisa ordina gli appunti arrivati in dati/wiki/raw in pagine per argomento, con indici e un diario. Gli appunti si aggiungono dicendole «annota…», dalla pagina Wiki o mettendo file .md/.txt nella cartella indicata qui sotto.", False),
    ("wiki.inbox", "Second brain (wiki)", "Cartella condivisa da cui prendere appunti (facoltativa)", "testo", None, "Per esempio una cartella del NAS vista dal container (/archivio/appunti). I file .md e .txt che ci metti vengono letti e ordinati, ma restano dove sono.", False),
    ("wiki.riepilogo", "Second brain (wiki)", "Riepilogo settimanale su Telegram", "bool", None, "La domenica mattina: cosa è entrato nella wiki, appunti in attesa e risultato del controllo di coerenza.", False),
    ("palestra.attiva", "Palestra", "Allenamento notturno", "bool", None, "Ogni notte Alisa fa una trentina di prove (stile, onestà, strumenti), prova regole per correggere gli errori e tiene come proposta solo quelle che migliorano senza peggiorare nulla. Niente si applica da solo.", False),
    ("notte.telegram", "Palestra", "Rapporto della mattina su Telegram", "bool", None, "UN solo messaggio con Palestra, Rebrain e Wiki della notte, e i pulsanti solo dove serve il tuo parere. Se non tocchi niente restano applicate solo le cose sicure o già provate.", False),
    ("notte.rapporto_ora", "Palestra", "A che ora arriva il rapporto", "testo", None, "Formato 07:30.", False),
    ("notte.solo_server", "Palestra", "Di notte lavora solo il server", "bool", None, "Le prove della Palestra (e la notte di lavoro) usano le schede del server e non la scheda del tuo PC, anche se è acceso: niente peso sulla 4070 Ti e punteggi confrontabili da una notte all'altra. Spegnilo per provare anche il modello del PC.", False),
    ("notte.solo_se_serve", "Palestra", "Lavori notturni solo se servono", "bool", None, "Palestra e Rebrain partono una notte a settimana (il mercoledì) e solo se c'è qualcosa di nuovo: regole o modello cambiati, ricordi da riordinare. Se si accumula molto partono la notte stessa. Lo studio delle conversazioni resta di ogni notte, ma solo quando c'è materiale. Nel rapporto del mattino leggi cosa è stato saltato e perché. Spento: tutto ogni notte, come prima.", False),
    ("notte.giri", "Palestra", "Notte di lavoro: quanti giri", "numero", [1, 8, 1], "Un giro = Palestra, poi Rebrain, poi Wiki. Alla fine c'è una misura finale per vedere se il punteggio è migliorato. Il tasto «Lascia lavorare Alisa» sta in Impostazioni → Palestra.", False),
    ("notte.ore_max", "Palestra", "Notte di lavoro: durata massima (ore)", "numero", [1, 12, 1], "Si ferma da sola anche se i giri non sono finiti.", False),
    ("rebrain.notte", "Palestra", "Rebrain lavora anche di notte", "bool", None, "Di notte (dall'ora scelta qui sotto, se nessuno usa Alisa) Rebrain mette in ordine i ricordi da solo: unisce i doppioni, corregge i ricordi smentiti dai fatti e prova le regole di tono con la Palestra. Applica da sola solo fin dove permette «Quanto decide da solo»; il resto lo chiede nel rapporto. Tutto annullabile.", False),
    ("palestra.ora", "Palestra", "A che ora comincia la notte", "testo", None, "Formato 02:30. È l'unica ora della notte: da lì, se nessuno usa Alisa da mezz'ora, fa tutto in fila (ripassa la giornata, riordina i ricordi, si mette alla prova, ordina gli appunti). Se viene interrotta riprende da dove era; quello che non fa in tempo a finire lo fa la notte dopo.", False),
    ("palestra.max_min", "Palestra", "Tempo massimo (minuti)", "numero", [10, 240, 5], "Dopo questo tempo la sessione si ferma da sola e il punteggio è parziale.", False),
    ("palestra.telegram", "Palestra", "Rapporto su Telegram", "bool", None, "La mattina ricevi il punteggio e, per ogni regola proposta, i pulsanti Approva / Rifiuta.", False),
    ("palestra.maestro_esterno", "Palestra", "Chiedi le regole a un'IA esterna", "bool", None, "Spento: le regole le scrive il modello locale (tutto resta in casa). Acceso: se hai Claude o un altro servizio collegato, gli vengono mostrate solo le prove fallite (domande di prova e risposte, mai tuoi dati).", False),
    ("palestra.raccogli", "Palestra", "Raccogli esempi per un futuro addestramento", "bool", None, "Con il consenso: tiene una copia (con IBAN, carte, password e simili oscurati) delle tue conversazioni in dati/addestramento.jsonl, sul tuo server. Serve per addestrare il modello quando arriverà una scheda più grande. Puoi spegnerlo e cancellare il file quando vuoi.", False),
    ("rebrain.ogni_ore", "Rebrain (opzioni)", "Ogni quante ore", "numero", [1, 168, 1], "Intervallo tra due sessioni automatiche (24 = una al giorno, 168 = una a settimana).", False),
    ("rebrain.max_min", "Rebrain (opzioni)", "Tempo massimo per sessione (minuti)", "numero", [2, 90, 1], "Dopo questo tempo si ferma da sola.", False),
    ("rebrain.alias", "Rebrain (opzioni)", "Soprannomi", "testo", None, "Come ti chiamano nei discorsi, nel formato Soprannome=Nome, separati da punto e virgola (per esempio Tommy=Tommaso;Tom=Tommaso). Rebrain scrive sempre il nome vero.", False),
    ("rebrain.cronologia_n", "Rebrain (opzioni)", "Messaggi recenti da rileggere", "numero", [50, 1000, 50], "", False),
    ("rebrain.cronologia", "Rebrain (opzioni)", "Fonte: conversazioni e ricordi", "bool", None, "", False),
    ("rebrain.archivio", "Rebrain (opzioni)", "Fonte: ricerche nell'archivio documenti", "bool", None, "Solo le domande fatte, mai il contenuto dei documenti.", False),
    ("rebrain.log", "Rebrain (opzioni)", "Fonte: log e problemi ricorrenti", "bool", None, "", False),
    ("rebrain.nas", "Rebrain (opzioni)", "Fonte: indice del NAS", "bool", None, "Solo nomi di cartelle, tipi e date: non guarda dentro i file.", False),
    ("rebrain.dispositivi", "Rebrain (opzioni)", "Fonte: dispositivi di rete e Home Assistant", "bool", None, "", False),
    ("rebrain.telegram", "Rebrain (opzioni)", "Fonte: messaggi di Telegram", "bool", None, "Spento di default. Se acceso rilegge i messaggi Telegram già salvati nella cronologia (quelli precedenti a questa funzione non sono distinguibili e restano inclusi nella cronologia).", False),
    ("voce.microfono", "Voce", "Microfono del programma sul PC (numero o nome)", "testo", None, "Quello della parola «Hey Alisa». Vuoto = predefinito. L'elenco con i numeri è in Voce → Audio. Si applica al riavvio.", True),
    ("voce.uscita", "Voce", "Uscita audio del programma sul PC (numero o nome)", "testo", None, "Dove il programma sul PC fa uscire la voce di Alisa. Vuoto = predefinita. Si applica al riavvio.", True),
    ("voce.hey_alisa", "Voce", "Rispondi automaticamente a «Hey Alisa»", "bool", None,
     "Acceso: il programma sul PC ascolta la parola di attivazione e risponde da solo. Spento: non risponde alla parola (il microfono dell'app e i comandi scritti funzionano come sempre). "
     "Si cambia anche col tasto HEY ALISA in alto.", False),
    ("voce.ascolto_sempre", "Voce", "Ascolta «Hey Alisa» anche con la finestra chiusa", "bool", None,
     "Spento di base: chiudendo la finestra Alisa smette di ascoltare e libera scheda video e microfono. Acceso: il programma sul PC resta attivo con la sola parola di attivazione "
     "(un piccolo riconoscimento sul processore, scheda video libera) e risponde a voce anche quando non è a video. Si applica entro un minuto.", False),
    ("governor.solo_principale", "Cervello", "Risposte normali: solo la scheda più potente", "bool", None,
     "Consigliato. Schede piccole o il processore, usati insieme alla principale, rispondono più piano e con modelli meno capaci. Con questa opzione lavorano solo in ULTRA ISTINTO (tasto in alto): "
     "lì tutto l'hardware disponibile risponde in parallelo e le risposte si uniscono, quindi più potenza ma meno reattività e più consumo.", False),
    ("governor.scheda_pc_sempre", "Cervello", "Usa sempre la scheda video del PC (anche mentre giochi o condividi lo schermo)", "bool", None, "La scheda video del PC lavora per AlisAI anche se il PC risulta «in gioco» o ha lo schermo condiviso: risposte molto più veloci, ma il gioco può rallentare un attimo. Spento = la lascia libera al gioco e usa le altre unità (server e processore).", False),
    # ---- Discord
    ("discord.attivo", "Discord", "Bot Discord acceso", "bool", None, "Spento di default: il bot si connette solo se è acceso (e ci sono token e ID utente) e si disconnette appena lo spegni. Passaggi in server/DISCORD.md.", False),
    ("@DISCORD_BOT_TOKEN", "Discord", "Token del bot", "segreto", None, "Da discord.com/developers → la tua applicazione → Bot → Reset Token. Resta solo su questo computer (file .env), mai in chat.", False),
    ("discord.utente_id", "Discord", "Il tuo ID utente Discord", "testo", None, "Numero lungo (Discord → Impostazioni → Avanzate → Modalità sviluppatore, poi tasto destro su di te → Copia ID utente). Il bot risponde SOLO a questo utente; vuoto = bot spento.", False),
    ("discord.voce", "Discord", "Stanze vocali", "bool", None, "Quando entri in una stanza vocale AlisAI ti segue, ascolta solo la tua voce (trascrizione sul server) e risponde a voce: la sentono tutti i presenti. Comandi in chat: /entra e /esci.", False),
    ("discord.segui_auto", "Discord", "Ti segue da sola nelle stanze vocali", "bool", None, "Spento di default: AlisAI entra in una stanza vocale solo se glielo chiedi («Alisa, entra», /entra, «raggiungi…»). Se lo accendi, entra da sola ogni volta che entri tu in una stanza.", False),
    ("discord.impara_voce", "Discord", "Impara dalla tua voce", "bool", None, "Dalle tue frasi a voce impara ricordi (stesso filtro sui dati sensibili) e il tuo stile: ritmo, volume e tono medio. Dell'audio restano solo le medie, mai la registrazione.", False),
    ("discord.solo_se_chiamata", "Discord", "Risponde solo se la chiami", "bool", None, "Risponde solo se nella frase dici «Alisa»; le altre le ascolta per imparare, senza rispondere.", False),
    ("discord.persone", "Discord", "Quaderno delle persone", "bool", None, "Per ogni persona che parla nella stanza tiene sul disco di casa (dati/persone.json) le ultime frasi, un breve profilo e le cose che ha detto di sé; in dati/serate.json un diario di cosa si è fatto in ogni stanza. Serve a ricordarsi degli amici tra una sera e l'altra. Chi non vuole dice «Alisa, dimenticami». Spento: degli altri resta solo ciò che è in memoria RAM per 15 minuti.", False),
    ("discord.ascolta_altri", "Discord", "Ascolta anche gli altri nella stanza", "bool", None, "Trascrive in locale anche chi parla con te e tiene il testo solo in memoria RAM (15 minuti, mai nel database; le frasi degli ospiti non vanno ai servizi di IA esterni, solo ai modelli di casa). Gli altri non comandano mai AlisAI. Avvisa chi è nella stanza. Chiedi «Alisa, riassumi cosa si è detto». Se nella stanza ci sono altre persone risponde a te solo se nella frase dici «Alisa»; se sei solo risponde sempre.", False),
    ("discord.ospiti", "Discord", "Risponde anche agli altri (modalità ospite blindata)", "bool", None, "Se un altro dice «Alisa» risponde a voce, ma solo a domande generali: con un modello locale senza strumenti, senza memoria di casa, senza file né dati. Casa, file, dati personali e azioni sono rifiutati con una frase fissa. Di ogni ospite ricorda solo le cose generali che dice (dati/ospiti.json, senza dati riservati).", False),
    ("discord.usa_scheda_pc", "Discord", "Su Discord usa la scheda del PC anche mentre giochi", "bool", None, "Le richieste da Discord (voce) vanno alla scheda video del tuo PC anche se il PC è «in gioco»: risposte molto più veloci, ma il gioco può rallentare un attimo. La trascrizione della voce gira sulla stessa scheda.", False),
    ("discord.preferisci_server", "Discord", "Su Discord usa la scheda video del server (V100)", "bool", None, "Risposte, filtro della stanza e trascrizione della voce su Discord vanno alla scheda grande del server: la scheda del PC resta libera per il gioco e si usa solo se il server non risponde. Vale solo se il server ha una scheda grande (8 GB o più).", True),
    ("discord.utente2_id", "Discord", "ID Discord della seconda persona di casa", "testo", None, "Vuoto = nessuno. Può dare gli stessi comandi tuoi (anche casa e file). Il modo più semplice: scrivi al bot «/collega username» (lo username esatto del profilo, non il nick) e l'ID si compila da solo.", False),
    ("discord.utente2_nome", "Discord", "Come si chiama la seconda persona", "testo", None, "Il nome con cui AlisAI la conosce: ha i suoi ricordi e la sua scheda video.", False),
    ("discord.admin", "Discord · Diritti e permessi", "Azioni sul server (interruttore generale)", "bool", None, "Solo su richiesta tua e della seconda persona autorizzata, a voce o scritta. Attiva o disattiva in un colpo solo tutte le azioni di AlisAI sul server Discord; sotto puoi scegliere singolarmente quali permessi darle e quali negarle. Mai espellere, bannare o cancellare canali (vedi server/DISCORD.md).", False),
    ("discord.perm_info", "Discord · Diritti e permessi", "Vedere informazioni sul server (chi c'è, stanze, tempi)", "bool", None, "Permette di chiedere chi è online, in quali stanze vocali si trova e da quanto tempo.", False),
    ("discord.perm_raggiungi", "Discord · Diritti e permessi", "Entrare e cambiare stanza vocale a comando («raggiungi…», «vai in…»)", "bool", None, "Permette ad AlisAI di raggiungere una persona o spostarsi in un'altra stanza vocale quando glielo chiedi.", False),
    ("discord.perm_sposta", "Discord · Diritti e permessi", "Spostare le persone tra le stanze vocali", "bool", None, "Permette di spostare un membro da una stanza vocale a un'altra («Alisa, sposta Marco in Giochi»).", False),
    ("discord.perm_silenzia", "Discord · Diritti e permessi", "Silenziare e riattivare il microfono dei membri", "bool", None, "Permette di silenziare (chiede conferma) o riattivare l'audio di un membro nella stanza vocale.", False),
    ("discord.perm_scrivi", "Discord · Diritti e permessi", "Scrivere e fissare messaggi nei canali di testo", "bool", None, "Permette di mandare un messaggio o fissare l'ultimo messaggio in un canale di testo del server.", False),
    ("discord.perm_pulisci", "Discord · Diritti e permessi", "Cancellare messaggi nei canali di testo", "bool", None, "Permette di ripulire gli ultimi messaggi non fissati in un canale di testo (chiede sempre conferma).", False),
    ("discord.perm_canali", "Discord · Diritti e permessi", "Creare e rinominare canali o stanze vocali", "bool", None, "Permette di creare nuove stanze vocali/canali di testo o rinominarli (chiede sempre conferma; mai cancellare canali).", False),
    ("discord.dm_attivo", "Discord · Diritti e permessi", "Scrivere messaggi privati ai membri del server", "bool", None, "Spento di base. Acceso: su tua richiesta (e dopo una conferma ogni volta) Alisa può scrivere in privato a una persona presente nel tuo server Discord, anche con link. Solo tu e la seconda persona autorizzata potete chiederlo; il destinatario legge che il messaggio arriva da te tramite Alisa.", False),
    ("discord.dm_link", "Discord · Diritti e permessi", "Consenti link nei messaggi privati", "bool", None, "Se spento, i messaggi privati con indirizzi web (http…) vengono rifiutati.", False),
    ("discord.dm_limite_ora", "Discord · Diritti e permessi", "Messaggi privati al massimo ogni ora", "numero", [1, 30, 1], "Freno di sicurezza contro invii in serie. Ogni invio finisce nel registro dati/discord_dm.jsonl (senza il testo).", False),
    ("discord.perm_file", "Discord · Diritti e permessi", "Inviare e ricevere file, foto e documenti su Discord", "bool", None, "Permette di ricevere file dal NAS su Discord e di mandare allegati in chat perché AlisAI li legga.", False),
    ("discord.perm_casa", "Discord · Diritti e permessi", "Comandare la domotica e la casa da Discord", "bool", None, "Se spento, da Discord (voce o testo) non si possono accendere luci, aprire porte o controllare dispositivi di casa.", False),
    ("discord.perm_pc", "Discord · Diritti e permessi", "Comandare il PC e il server da Discord", "bool", None, "Se spento, da Discord non si possono eseguire azioni sul PC, sul server o riavviare AlisAI.", False),
    ("discord.conferma_sempre", "Discord · Diritti e permessi", "Chiedi sempre conferma per ogni azione sul server", "bool", None, "Se acceso, chiede «Confermi? Sì o no» anche prima di spostare persone, scrivere da testo o fissare messaggi.", False),
    ("discord.umana", "Discord", "Conversazione libera (più umana e intraprendente)", "scelta",
     [["0", "0 · Spenta: risponde solo se la chiami"], ["1", "1 · Ascolta: sente tutto (solo in RAM), non interviene"],
      ["2", "2 · Reagisce: interviene raramente"], ["3", "3 · Risponde: conversa libera, anche senza «Alisa»"]],
     "Su Discord ascolta e può rispondere anche senza dire «Alisa»: un piccolo giudice decide se ti sta parlando, se vale la pena intervenire o se tacere. Livello 2: al massimo un intervento ogni 75 secondi e cinque ogni 10 minuti. Non usa mai ricordi o dati di casa. Impara solo lo stile e le abitudini del proprietario; sugli altri nascono solo proposte Rebrain dalla sessione /ascolta. Comando: /umana on|off|0-3.", False),
    ("discord.interrompi", "Discord", "Cosa la ferma mentre parla", "scelta",
     [["nome", "Il suo nome o «basta», «stop», «aspetta»"], ["voce", "Chiunque parli per un secondo e mezzo"], ["mai", "Niente: finisce sempre la frase"]],
     "Su Discord in stanza vocale. Con «il suo nome» risate e chiacchiere non la tagliano: per capirlo trascrive in memoria quei pochi secondi e poi li butta.", False),
    ("discord.canale_id", "Discord", "ID del canale (facoltativo)", "testo", None, "Se vuoi parlargli anche in un canale del server: tasto destro sul canale → Copia ID canale. Vuoto = solo messaggi privati.", False),
    # ---- Telegram
    ("telegram.attivo", "Telegram", "Bot Telegram attivo", "bool", None, "Se spento, AlisAI non riceve né invia messaggi su Telegram anche se il token è collegato.", False),
    ("telegram.voce", "Telegram", "Rispondi anche con nota vocale ai messaggi vocali", "bool", None, "Quando mandi un vocale su Telegram, oltre alla risposta scritta ti manda anche la nota vocale con la sua voce.", False),
    ("telegram.avvisi", "Telegram", "Ricevi avvisi proattivi e promemoria su Telegram", "bool", None, "Invia su Telegram i promemoria scaduti e gli avvisi importanti del monitor.", False),
    ("telegram.perm_file", "Telegram · Diritti e permessi", "Cercare, inviare e ricevere foto e documenti (/foto, /doc, /file)", "bool", None, "Permette di cercare e ricevere file dall'archivio/NAS su Telegram e di mandare foto o documenti da analizzare.", False),
    ("telegram.perm_casa", "Telegram · Diritti e permessi", "Comandare la domotica e la casa da Telegram", "bool", None, "Se spento, da Telegram non si possono accendere luci, aprire porte o controllare dispositivi di casa.", False),
    ("telegram.perm_pc", "Telegram · Diritti e permessi", "Comandare il PC e il server da Telegram", "bool", None, "Se spento, da Telegram non si possono eseguire azioni sul PC, sul server o riavviare AlisAI (/restart).", False),
    # ---- n8n
    ("n8n.url", "n8n", "n8n: indirizzo (solo rete di casa)", "testo", None, "Es. http://192.168.1.10:5678. Sono ammessi solo indirizzi della rete locale: mai internet.", False),
    ("n8n.flussi", "n8n", "n8n: flussi che AlisAI può lanciare", "testo", None,
     "nome=percorso del webhook, separati da punto e virgola. Es. luci_sera=/webhook/luci-sera;backup=/webhook/backup. Ogni lancio chiede conferma.", False),
]

# valori usati quando nessuno ha ancora scelto (devono coincidere con quelli di alisai/sentinelle.py)
PREDEFINITI = {"cervello.scelta_modello": "spenta", "cervello.modelli_caricabili": 1, "cervello.modello_forte_vede": False, "notte.solo_se_serve": True, "modi.auto": True, "sensi.attivo": True, "sensi.vista": True, "sensi.iniziativa": True, "sensi.casse": True, "sensi.cassa": "", "sensi.citofono_tv": "", "sensi.citofono_suono": True, "sensi.citofono_foto": True, "sensi.citofono_spegni": True, "sensi.citofono_torna": True, "sensi.echo": True, "sensi.luogo": True, "chiamata.attiva": True, "chiamata.con": "io", "chiamata.tasto": "altra_ia", "chiamata.obiettivo": "rispondere_meglio", "costi.attivo": True, "costi.cambio": 0.92, "sentinelle.attive": True, "sentinelle.silenzio_da": "22:30", "sentinelle.silenzio_a": "07:30", "sentinelle.riepilogo_ora": "08:00",
               "sentinelle.meteo.attiva": True, "sentinelle.meteo.ogni_min": 60, "sentinelle.traffico.attiva": False, "sentinelle.traffico.ogni_min": 15,
               "sentinelle.traffico.fasce": "06:30-09:30,16:30-19:30", "sentinelle.consegne.attiva": True, "sentinelle.consegne.ogni_min": 30,
               "sentinelle.mail.attiva": True, "sentinelle.mail.ogni_min": 10, "sentinelle.calendari.attiva": True, "sentinelle.calendari.anticipo_min": 60,
               "sentinelle.monitor.attiva": True,
               "cervello.post_filtro": True, "rebrain.ricco": False, "rebrain.attivo": True, "rebrain.autonomia": "1", "rebrain.auto": True, "rebrain.ogni_ore": 24, "rebrain.max_min": 20, "rebrain.alias": "", "rebrain.cronologia_n": 300, "rebrain.cronologia": True,
               "rebrain.archivio": True, "rebrain.log": True, "rebrain.nas": True, "rebrain.dispositivi": True, "rebrain.telegram": False,
               "discord.attivo": False, "discord.utente_id": "", "discord.canale_id": "", "discord.voce": True, "discord.segui_auto": False,
               "discord.impara_voce": True, "discord.solo_se_chiamata": False, "discord.ascolta_altri": True, "discord.persone": True, "discord.ospiti": True, "discord.usa_scheda_pc": True, "discord.preferisci_server": True,
               "discord.utente2_id": "", "discord.utente2_nome": "", "voce.accento": "", "voce.modi_di_dire": "", "voce.intercalari": "", "voce.pronunce": "", "voce.tono_auto": False, "discord.admin": True,
               "discord.perm_info": True, "discord.perm_raggiungi": True, "discord.perm_sposta": True, "discord.perm_silenzia": True,
               "discord.perm_scrivi": True, "discord.perm_pulisci": True, "discord.perm_canali": True, "discord.perm_file": True, "discord.dm_attivo": False, "discord.dm_link": True, "discord.dm_limite_ora": 6,
               "discord.perm_casa": True, "discord.perm_pc": True, "discord.conferma_sempre": False, "discord.interrompi": "nome",
               "telegram.attivo": True, "telegram.voce": True, "telegram.avvisi": True,
               "telegram.perm_file": True, "telegram.perm_casa": True, "telegram.perm_pc": True,
               "governor.scheda_pc_sempre": True, "voce.hey_alisa": True, "discord.umana": "0", "wiki.attiva": True, "wiki.inbox": "", "wiki.riepilogo": True, "notte.telegram": True, "notte.rapporto_ora": "07:30", "notte.solo_server": True, "notte.giri": 3, "notte.ore_max": 7, "rebrain.notte": True, "palestra.attiva": True, "palestra.ora": "02:30", "palestra.max_min": 90, "palestra.telegram": True, "palestra.maestro_esterno": False, "palestra.raccogli": False, "interfaccia.lab": False, "interfaccia.minimal": False}


def livello_umana(cfg) -> int:
    """Livello di /umana 0-3. Compatibile col vecchio booleano: True -> 3, False/vuoto -> 0."""
    v = _get(cfg, "discord.umana")
    if isinstance(v, str):
        v = v.strip().lower()
        if v in ("true", "on", "si", "sì"):
            return 3
        if v in ("false", "off", ""):
            return 0
        try:
            return max(0, min(3, int(float(v))))
        except ValueError:
            return 0
    if isinstance(v, bool):
        return 3 if v else 0
    if isinstance(v, (int, float)):
        return max(0, min(3, int(v)))
    return 0


# ---- come le voci sono presentate (le CHIAVI di configurazione non cambiano mai: qui solo gruppo, ordine ed etichette) ----
# (gruppo, [vecchie schede che ci finiscono, in ordine])
GRUPPI = [
    ("Generale", ["Modalità Lab", "Generali", "Stile delle risposte", "Avvio"]),
    ("Cervello e modelli", ["Cervello", "Scheda del server", "Scheda video", "Accelerazione"]),
    ("Claude e servizi esterni", ["Servizio esterno", "Budget e costi", "Hermes", "Privacy: cosa esce"]),
    ("Voce", ["Voce", "Riconoscimento vocale (ascolto)", "Chiamata"]),
    ("Memoria e Mente", ["Apprendimento", "Documenti", "Rebrain (opzioni)", "Palestra", "Second brain (wiki)"]),
    ("Casa", ["Casa"]),
    ("Canali", ["Discord", "Discord · Diritti e permessi", "Discord · Prestazioni", "Telegram", "Telegram · Diritti e permessi"]),
    ("Automazioni e avvisi", ["Sentinelle", "n8n", "Sistema"]),
]
# voci che cambiano gruppo/sotto-titolo rispetto alla loro vecchia scheda
SPOSTA = {
    "mente.impara_auto": ("Memoria e Mente", "Apprendimento"),
    "modi.auto": ("Generale", "Stile delle risposte"),
    "cervello.post_filtro": ("Generale", "Stile delle risposte"),
    "personalita": ("Generale", "Stile delle risposte"),
    "coscienza": ("Generale", "Stile delle risposte"),
    "voce.whisper_device": ("Voce", "Riconoscimento vocale (ascolto)"),
    "voce.whisper_compute": ("Voce", "Riconoscimento vocale (ascolto)"),
    "voce.whisper_modello": ("Voce", "Riconoscimento vocale (ascolto)"),
    "cervello.claude_privacy": ("Claude e servizi esterni", "Privacy: cosa esce"),
    "cervello.hermes_privacy": ("Claude e servizi esterni", "Privacy: cosa esce"),
    "governor.scheda_pc_sempre": ("Cervello e modelli", "Scheda video"),
    "cervello.scelta_modello": ("Cervello e modelli", "Scelta automatica del modello"),
    "cervello.modello_veloce": ("Cervello e modelli", "Scelta automatica del modello"),
    "cervello.modello_forte": ("Cervello e modelli", "Scelta automatica del modello"),
    "cervello.modello_forte_vede": ("Cervello e modelli", "Scelta automatica del modello"),
    "cervello.modelli_caricabili": ("Cervello e modelli", "Scelta automatica del modello"),
    "governor.solo_principale": ("Cervello e modelli", "Scheda video"),
    "voce.ascolto_sempre": ("Voce", "Riconoscimento vocale (ascolto)"),
    "voce.hey_alisa": ("Voce", "Riconoscimento vocale (ascolto)"),
    "voce.microfono": ("Voce", "Riconoscimento vocale (ascolto)"),
    "voce.uscita": ("Voce", "Riconoscimento vocale (ascolto)"),
    "cervello.tieni_in_memoria_server": ("Cervello e modelli", "Scheda del server"),
    "cervello.etichetta_locale": ("Cervello e modelli", "Scheda del server"),
    "cervello.tier_locale": ("Cervello e modelli", "Scheda del server"),
    "modelli.vram_server_gb": ("Cervello e modelli", "Scheda del server"),
    "discord.usa_scheda_pc": ("Canali", "Discord · Prestazioni"),
    "discord.preferisci_server": ("Canali", "Discord · Prestazioni"),
    "home_assistant.assist_veloce": ("Casa", "Home Assistant"),
}
SOTTO = {
    "Generali": "Profilo", "Avvio": "Avvio del programma", "Cervello": "Modello e memoria della conversazione",
    "Accelerazione": "Accelerazione hardware", "Modalità Lab": "Semplice o sviluppatore", "Servizio esterno": "Servizio esterno (Claude, ChatGPT, Gemini)", "Budget e costi": "Budget e costi (tetti, prezzi, cambio)", "Chiamata": "Chiamata (conversazione a voce, altra IA, ospiti)", "Voce": "Voce di AlisAI",
    "Documenti": "Documenti e archivio", "Rebrain (opzioni)": "Rebrain (auto-miglioramento)", "Palestra": "Palestra (allenamento notturno)", "Second brain (wiki)": "Second brain (wiki di appunti)", "Casa": "Home Assistant",
    "Discord": "Discord — Connessione e stanze vocali", "Discord · Diritti e permessi": "Discord — Diritti e permessi sul server",
    "Telegram": "Telegram — Bot e messaggi", "Telegram · Diritti e permessi": "Telegram — Diritti e permessi",
    "Sentinelle": "Sentinelle (avvisi)", "n8n": "n8n (flussi)", "Sistema": "Controlli del server",
}
# dati della scheda del server: li imposta da solo «Auto-configura» (scelta semplice per taglia); non si mostrano come caselle da compilare
NASCOSTE = {"cervello.etichetta_locale", "cervello.tier_locale", "modelli.vram_server_gb",
            "palestra.telegram"}   # senza effetto: il rapporto è unico (notte.telegram)

# MODALITÀ LAB: cosa si vede solo con l'interruttore acceso. Nascondere non cambia il valore: la scelta continua a valere.
LAB_SCHEDE = {"Rebrain (opzioni)", "Palestra", "Second brain (wiki)", "Accelerazione", "Discord · Diritti e permessi", "Hermes", "Sistema"}
LAB_VOCI = {"chiamata.ragiona", "chiamata.risposte", "chiamata.compatto", "chiamata.anti_ripetizione", "chiamata.strumenti", "chiamata.automodifica", "chiamata.obiettivo_libero", "chiamata.componenti_privati", "chiamata.argomenti_privati", "coscienza", "n8n.flussi", "governor.solo_principale", "governor.scheda_pc_sempre", "discord.usa_scheda_pc", "cervello.post_filtro", "archivio.aggiorna_ogni_ore", "cervello.ollama_server_ragionamento", "cervello.ollama_server_contesto",
            "cervello.max_turni_memoria", "cervello.tieni_in_memoria", "cervello.tieni_in_memoria_server", "cervello.free_modello", "cervello.claude_modello_abbonamento",
            "cervello.cloud.comando", "costi.limiti", "costi.cambio", "costi.prezzi", "voce.whisper_device", "voce.whisper_compute", "voce.whisper_modello",
            "sentinelle.meteo.ogni_min", "sentinelle.zona_lat", "sentinelle.zona_lon", "sentinelle.traffico.ogni_min", "sentinelle.traffico.fasce",
            "sentinelle.consegne.ogni_min", "sentinelle.mail.ogni_min", "sentinelle.mail.mittenti", "sentinelle.calendari.anticipo_min", "sentinelle.monitor.attiva",
            "discord.segui_auto", "discord.impara_voce", "discord.ascolta_altri", "discord.ospiti", "discord.utente2_id", "discord.utente2_nome", "discord.umana", "discord.canale_id"}
# protezioni e interruttori generali: sempre a vista, anche se la loro scheda è da Lab
SEMPRE_VISIBILI = {"cervello.claude_privacy", "cervello.hermes_privacy", "discord.admin", "discord.conferma_sempre"}
# fanno uscire o raccolgono dati: se sono accese si vedono comunque, così nessuno le dimentica accese di nascosto
SE_ACCESA = {"palestra.raccogli", "palestra.maestro_esterno", "rebrain.telegram", "discord.impara_voce", "discord.ascolta_altri", "discord.ospiti", "discord.dm_attivo"}
# chiavi degli altri servizi: fuori dal Lab stanno raccolte finché non servono
CHIAVI_RACCOLTE = {"@OPENAI_API_KEY", "@GEMINI_API_KEY", "@GROQ_API_KEY", "@OPENROUTER_API_KEY", "@MISTRAL_API_KEY", "@DEEPSEEK_API_KEY", "@XAI_API_KEY", "@TOGETHER_API_KEY",
                   "@CEREBRAS_API_KEY", "@FIREWORKS_API_KEY", "@NVIDIA_API_KEY", "@SAMBANOVA_API_KEY"}


# Impostazioni "Essenziale": poche, quelle che servono per cominciare. Privacy e protezioni ci sono sempre.
BASE_VOCI = {"nome_utente", "citta", "personalita", "avvio.browser", "cervello.modalita", "cervello.claude_uso", "cervello.claude_privacy", "cervello.hermes_privacy",
             "costi.tetto_mese", "mente.impara_auto", "voce.tts", "voce.velocita", "voce.hey_alisa", "voce.ascolto_sempre", "home_assistant.url", "@HA_TOKEN",
             "telegram.attivo", "telegram.avvisi", "telegram.perm_casa", "telegram.perm_pc", "telegram.perm_file", "discord.attivo", "discord.admin", "discord.conferma_sempre",
             "sentinelle.attive", "sentinelle.zona_provincia", "palestra.attiva", "wiki.attiva", "interfaccia.lab", "interfaccia.minimal"}


def e_da_lab(k: str, scheda: str) -> bool:
    return k not in SEMPRE_VISIBILI and (scheda in LAB_SCHEDE or k in LAB_VOCI)

# opzioni consigliate: mostrate con la dicitura «consigliato» (valore, non cambia nulla se già scelto)
CONSIGLIATI = {"cervello.modalita": "ibrido", "cervello.claude_uso": "chiedi", "cervello.claude_privacy": True, "voce.whisper_compute": "int8",
               "accelerazione.llm": "auto", "voce.whisper_device": "auto", "cervello.post_filtro": True, "mente.impara_auto": True, "modi.auto": True, "rebrain.autonomia": "1"}


def _gruppo_di(k, scheda):
    if k in SPOSTA:
        return SPOSTA[k]
    for g, sch in GRUPPI:
        if scheda in sch:
            return g, SOTTO.get(scheda, scheda)
    return "Altro", scheda


def _get(cfg, chiave):
    n = cfg
    for k in chiave.split("."):
        if not isinstance(n, dict) or k not in n:
            return None
        n = n[k]
    return n


def _set(d, chiave, valore):
    n = d
    parti = chiave.split(".")
    for k in parti[:-1]:
        n = n.setdefault(k, {})
    n[parti[-1]] = valore


def _env() -> dict[str, str]:
    f = ROOT / ".env"
    out = {}
    if f.exists():
        for r in f.read_text(encoding="utf-8").splitlines():
            if "=" in r and not r.startswith("#"):
                k, v = r.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def leggi(cfg) -> dict:
    """Schema (per costruire la pagina) e valori correnti. I segreti non escono mai: si dice solo se sono impostati."""
    env = _env()
    sezioni: dict[str, list] = {g: [] for g, _ in GRUPPI}
    valori, segreti = {}, {}
    for k, sez, et, tipo, opz, spieg, riavvio in VOCI:
        if k in NASCOSTE:
            continue
        g, sotto = _gruppo_di(k, sez)
        if k == "cervello.scelta_modello":   # la riga con la memoria occupata dalla combinazione scelta (calcolata dal cervello o al salvataggio)
            from alisai import livelli
            spieg = spieg + (" Adesso: " + livelli.riga() if livelli.riga() else " La memoria occupata dalla combinazione compare qui dopo il primo salvataggio.")
        sezioni.setdefault(g, []).append({"k": k, "et": et, "tipo": tipo, "opz": opz, "nota": spieg, "riavvio": riavvio, "sotto": sotto,
                                           "cons": CONSIGLIATI.get(k), "lab": e_da_lab(k, sez), "se_accesa": k in SE_ACCESA, "raccolta": k in CHIAVI_RACCOLTE, "base": k in BASE_VOCI})
        if tipo == "segreto":
            segreti[k] = bool(env.get(k[1:]))
        else:
            v = _get(cfg, k)
            if k == "accelerazione.llm" and v is None:
                v = "auto"
            if v is None and k in PREDEFINITI:
                v = PREDEFINITI[k]
            if k == "discord.umana":
                v = str(livello_umana(cfg))
            valori[k] = v if tipo != "bool" else bool(v)
    for g, sch in GRUPPI:   # dentro ogni gruppo le voci dello stesso argomento stanno insieme (ordine stabile)
        pref = [SOTTO.get(s, s) for s in sch]
        sezioni[g].sort(key=lambda v: pref.index(v["sotto"]) if v["sotto"] in pref else len(pref))
    return {"sezioni": [{"nome": n, "voci": v} for n, v in sezioni.items() if v], "valori": valori, "segreti": segreti}


def salva(core, valori: dict, segreti: dict) -> dict:
    """Scrive le scelte e applica subito quelle che si possono applicare. Ritorna {ok, riavvio}."""
    chiavi = {v[0]: v for v in VOCI}
    f = DATA / "config_utente.yaml"
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None) or {}
    riavvio = False
    for k, val in (valori or {}).items():
        if k not in chiavi or chiavi[k][3] == "segreto":
            continue
        _, _, _, tipo, opz, _, rv = chiavi[k]
        if tipo == "bool":
            val = val in (True, "true", "True", 1)
        elif tipo == "numero":
            val = float(val)
            val = int(val) if float(val).is_integer() and not (opz and isinstance(opz[2], float)) else val
        elif tipo == "scelta":
            val = str(val)
            if k == "cervello.tieni_in_memoria" or k == "cervello.tieni_in_memoria_server":
                pass
        else:
            val = str(val)
        prima = _get(core.cfg, k)
        _set(d, k, val)
        _set(core.cfg, k, val)   # subito anche in memoria
        if rv and prima != val:
            riavvio = True
    f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    # segreti nel file .env
    if segreti:
        env = _env()
        for k, v in segreti.items():
            if k.startswith("@") and v:
                env[k[1:]] = str(v).strip()
                import os
                os.environ[k[1:]] = str(v).strip()
                riavvio = True
        (ROOT / ".env").write_text("\n".join(f"{a}={b}" for a, b in env.items()) + "\n", encoding="utf-8")
        try:
            import os as _os
            _os.chmod(ROOT / ".env", 0o600)   # solo il proprietario (Linux/Mac; su Windows vale l'ACL della cartella utente)
        except OSError:
            pass
    applica_subito(core, valori or {})
    return {"ok": True, "riavvio": riavvio}


def applica_subito(core, v: dict):
    b = core.brain
    try:
        if "cervello.tieni_in_memoria" in v:
            b.keep_alive = str(v["cervello.tieni_in_memoria"])
        if "cervello.tieni_in_memoria_server" in v:
            b.keep_alive_server = str(v["cervello.tieni_in_memoria_server"])
        if "cervello.claude_uso" in v:
            core.set_claude_policy(str(v["cervello.claude_uso"]))
        if any(k in v for k in ("cervello.scelta_modello", "cervello.modello_veloce", "cervello.modello_forte", "cervello.modelli_caricabili")):
            try:   # ricalcola subito «ci sta / non ci sta» per la combinazione appena scelta
                from alisai import livelli
                livelli.stato(core, forza=True)
            except Exception:  # noqa: BLE001
                log.debug("stato della scelta automatica", exc_info=True)
        if "cervello.ollama_server_ragionamento" in v:
            core.server_ollama.think = v["cervello.ollama_server_ragionamento"] in (True, "true", "True")
        if "cervello.ollama_server_contesto" in v:
            core.server_ollama.num_ctx = int(float(v["cervello.ollama_server_contesto"]))
        if "accelerazione.llm" in v:
            b.llm_opzioni = opzioni_accelerazione(str(v["accelerazione.llm"]))
        if "cervello.max_turni_memoria" in v:
            b.max_turns = int(float(v["cervello.max_turni_memoria"]))
        if core.voice is not None and any(k.startswith("voce.") and not k.startswith("voce.whisper") for k in v):
            core.voice._load_tts()   # nuova voce o motore: vale da subito, senza riavvio
    except Exception:  # noqa: BLE001
        log.warning("applicazione immediata", exc_info=True)


def opzioni_accelerazione(modo: str) -> dict:
    """Opzioni Ollama per l'accelerazione scelta (auto = nessuna: decide Ollama)."""
    return {"gpu": {"num_gpu": 999}, "cpu": {"num_gpu": 0}, "misto": {"num_gpu": 18}}.get(modo, {})


def _voce(cfg, chiave: str) -> str:
    """Una voce di «voce.*» come testo, sia dalla configurazione vera sia da un semplice dizionario (prove)."""
    v = cfg.get_path("voce." + chiave, "") if hasattr(cfg, "get_path") else ((cfg or {}).get("voce") or {}).get(chiave, "")
    return str(v or "").strip()


def parlata(cfg) -> str:
    """Una frase per il modello sull'accento e sui modi di dire di casa (Impostazioni → Voce); vuota se non sono indicati."""
    a = _voce(cfg, "accento")
    m = _voce(cfg, "modi_di_dire").rstrip(".")
    if a:
        return f"Si parla spesso {a}" + (f" ({m})" if m else "") + ": capiscilo. "
    return f"Modi di dire di casa: {m}. " if m else ""


def cadenza(cfg, prima: str = " con ") -> str:
    """«con un leggero accento …» per le risposte su Discord, solo se in Impostazioni → Voce è indicato un accento; altrimenti vuota."""
    a = _voce(cfg, "accento")
    if not a:
        return ""
    i = [x.strip() for x in _voce(cfg, "intercalari").split(",") if x.strip()][:5]
    # senza questi paletti il modello infila le parole tipiche in ogni frase, anche dove non hanno senso, e sbaglia l'italiano
    rare = (" Le parole tipiche (" + ", ".join(f"«{x}»" for x in i) + ") usale di rado: al massimo una, in una risposta su tre, "
            "solo con il suo significato, mai appiccicata in fondo alla frase." if i else "")
    return prima + (f"un leggero accento {a} (la grammatica viene prima dell'accento: frasi semplici e complete, nessuna parola inventata."
                    + rare + " Varia l'inizio delle risposte)")
