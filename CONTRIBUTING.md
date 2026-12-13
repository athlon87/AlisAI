# Contribuire ad AlisAI

Grazie! Ogni aiuto conta: segnalazioni, correzioni, traduzioni, documentazione, idee.

## Che fine fa la tua proposta
- Le idee si discutono nelle issue: chiunque può dire la sua.
- Quelle accolte entrano in [ROADMAP.md](ROADMAP.md); quelle realizzate in [NOVITA.md](NOVITA.md), con il tuo nome se lo desideri.
- Ogni versione ha un'etichetta (`1.9b`, `1.8b`…): indica sempre su quale hai provato.

## Prima di cominciare
- Cerca fra le issue: potrebbe esserci già.
- Per cose grandi apri prima una issue e racconta cosa vuoi fare, così non lavori a vuoto.
- Leggi il [Codice di condotta](CODE_OF_CONDUCT.md).

## Come proporre una modifica
1. Fai un fork e crea un ramo (`correzione-xyz`).
2. Fai modifiche piccole e mirate: una cosa per volta.
3. Esegui i controlli (qui sotto) e allega l'esito alla pull request.
4. Apri la pull request usando il modello e spiega **perché**, non solo cosa.

## Controlli da eseguire
Da PowerShell, nella cartella del progetto:

```powershell
powershell -ExecutionPolicy Bypass -File server\controlla.ps1
.venv\Scripts\python.exe -m pytest tests -q
```

Entrambi devono finire senza errori. Se aggiungi una funzione, aggiungi una prova in `tests/`.

## Regole del codice
- Python 3.12. Il programma e i testi dell'interfaccia sono in italiano.
- Non rompere la modalità **mini** dell'interfaccia (`pannelli.js`, `sezioni.js`, CSS).
- `alisai/web/index.html` è un file molto grande: non incollarlo per intero in strumenti o strumenti IA; usa ricerche mirate. Ogni testo che arriva da fuori (chat, nomi di file, pagine web) va inserito con `textContent` o passato da `esc()`, mai in `innerHTML` grezzo.
- Niente comandi a una shell costruiti con testo non fidato (usa liste di argomenti, mai `shell=True`). Gli strumenti che cambiano qualcosa sul computer sono `dangerous=True` e chiedono conferma.
- Ogni richiesta verso un indirizzo scelto da fuori passa dai controlli SSRF (`alisai/tools/web.py`).

## Regole di privacy (importanti)
- **Codice vergine:** nel repository non entra niente di una casa o di una persona precisa (nomi, stanze, dispositivi, indirizzi). Quei valori stanno in `dati/`, in `config.yaml` e in `.env`, che non si pubblicano. Una funzione deve scoprire da sola ciò che le serve o leggerlo dalla configurazione.
- **Mai** nel codice, nei test, nei log, negli screenshot o nelle issue: chiavi, token, indirizzi privati, nomi e dati di persone reali, percorsi personali. Usa valori inventati (`Mario`, `192.0.2.10`, `esempio.it`).
- I test non devono toccare i database in `dati/`, né inviare comandi reali a Home Assistant o altri servizi.
- Se la tua modifica manda dati fuori dal computer, deve essere **spenta di base** e dichiarata nel README (sezione Privacy).
- Prima di inviare, cerca nel tuo diff chiavi e dati personali.

## Licenza dei contributi
Inviando una pull request dichiari di essere l'autore del codice (o di avere il diritto di inviarlo) e che può essere distribuito con la licenza del progetto (vedi `LICENSE`). Se l'autore adotta una licenza che lo richiede, ti verrà chiesto di confermarlo con `Signed-off-by` (DCO) o con un breve accordo (CLA).

## Segnalare un problema di sicurezza
Non qui: segui [SECURITY.md](SECURITY.md).
