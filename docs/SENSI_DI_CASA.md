# I sensi di casa

Con Home Assistant collegato (Impostazioni → Casa) Alisa ascolta la casa in tempo reale: chi entra ed esce, l'auto, il citofono e le telecamere, il frigo, TV e casse, il robot aspirapolvere, le luci, i consumi, la rete, i PC accesi. Tiene un diario di 14 giorni, impara le abitudini e usa tutto questo quando le parli.

## Non serve configurare niente

All'avvio Alisa **scopre da sola** cosa c'è in casa leggendo Home Assistant:

| Cosa | Come la riconosce |
|---|---|
| Persone | entità `person.*` |
| Auto | una `person.*` o un `device_tracker.*` con l'icona di un'auto |
| Telecamere | entità `camera.*` e i loro sensori (persona, veicolo, animale, visitatore) |
| Casse e TV | `media_player.*` con classe `speaker` o `tv` |
| Robot aspirapolvere | entità `vacuum.*` |
| Frigo | sensore di apertura con «frigo» nel nome |
| Consumo di casa | il sensore di potenza (`device_class: power`) con casa, home, contatore o grid nel nome, solo se è uno solo; altrimenti si indica in `casa_sensi.json` |
| Temperature | sensori di temperatura (quello con «esterno/outdoor/giardino» nel nome è il «fuori») |
| Internet | sensori binari con «internet» o «wan» nel nome |
| PC accesi | sensori binari `binary_sensor.pc_*` |

Nel registro di avvio trovi una riga del tipo: `sensi: mappa di casa: 2 telecamere, 3 casse, 4 TV/casse seguite, auto sì, robot sì, frigo sì`.

## Rifinire la mappa (facoltativo)

Se la scoperta automatica sbaglia qualcosa, o vuoi dare nomi tuoi, crea il file `dati/casa_sensi.json`. Scrivi **solo** le voci che vuoi correggere: il resto continua a essere scoperto. Il file resta nella cartella dei dati e non viene mai pubblicato.

```json
{
  "auto": {
    "nome": "Panda",
    "persona": "person.auto",
    "serratura": "lock.auto_porte",
    "carburante": "sensor.auto_livello_carburante"
  },
  "telecamere": {
    "citofono": {"camera": "camera.ingresso", "prefisso": "ingresso", "nome": "il citofono", "campanello": true},
    "giardino": {"camera": "camera.giardino", "prefisso": "giardino", "nome": "la telecamera del giardino", "campanello": false}
  },
  "casse": {
    "cucina": ["media_player.cucina"],
    "salotto": ["media_player.salotto"]
  },
  "media": {
    "media_player.tv_salotto": "la TV del salotto"
  },
  "robot": {"nome": "Robot", "entita": "vacuum.robot", "batteria": "sensor.robot_batteria"},
  "frigo": "binary_sensor.frigorifero_porta",
  "cancello": {"entita": "switch.cancello", "nome": "il cancello"},
  "potenza": "sensor.contatore_potenza",
  "temp_esterna": "sensor.esterno_temperatura",
  "temp_interne": ["sensor.salotto_temperatura", "sensor.camera_temperatura"],
  "internet": ["binary_sensor.internet"],
  "pc": {"binary_sensor.pc_studio": "Anna"},
  "femminili": ["anna"],
  "cassa_avvisi": "cucina",
  "parole": ["panda", "robot"]
}
```

Note:

- `telecamere`: `prefisso` è l'inizio dei sensori della telecamera (per esempio `binary_sensor.ingresso_persona`); `campanello: true` per quella del citofono.
- `casse`: il nome a sinistra è quello che dirai («dillo in cucina»); a destra una o più casse.
- `temp_interne` può essere anche una regola (espressione regolare) al posto dell'elenco.
- `femminili`: nomi di persone per cui usare il femminile nelle frasi («è uscita», «è rientrata»).
- `cassa_avvisi`: da quale cassa parla quando avvisa da sola.
- `parole`: parole di casa tua che devono far capire ad Alisa che stai parlando della casa.

## Cosa sa fare con i sensi

- **«Cosa succede in casa?»**, **«quanto stiamo consumando?»**: risponde con i dati veri (i watt del contatore, le temperature, chi c'è).
- **«Dove sono?»**, **«dov'è la macchina?»**: usa il GPS del telefono e dell'auto in Home Assistant. Per avere il nome del posto chiede a OpenStreetMap con la posizione arrotondata a circa 1 km; si spegne in Impostazioni → Casa → «Nome del posto».
- **«Chi ha suonato?»**: guarda la telecamera con il modello locale, senza servizi esterni.
- **«Dillo in cucina che è pronto»**: parla dalle casse di casa.

Tutto questo vale solo per chi abita in casa: a un ospite (su Discord, a voce) non racconta niente di ciò che succede in casa né dove sono le persone.

## Interruttori

In Impostazioni → Casa: sensi accesi o spenti, vista dalle telecamere, parlare da sola quando serve, casse, Echo, nome del posto.

## Le parole del citofono

In `dati/citofono_testi.json` (facoltativo, si legge all'avvio) si scrive come parlare dell'ingresso:

```json
{"varco": "portone", "dove": "dietro il portone", "zona": "nell'androne"}
```

- `varco`: il passaggio che si apre, un nome maschile che va dopo «il». Senza: «cancello».
- `dove`: dove lasciare un pacco. Senza: «all'ingresso».
- `zona`: in che parte della casa, detta prima di `dove`. Senza: niente.

Solo parole, senza numeri né simboli. Le regole di sicurezza del citofono non si cambiano da qui.
