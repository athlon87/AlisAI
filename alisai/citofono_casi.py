"""Il manuale della portineria: i casi che capitano al citofono, come riconoscerli e cosa fare in ognuno.

Il caso si sceglie senza modello (parole chiave, un attimo): all'inizio dal tipo che manda Home Assistant, poi da ciò che dice
chi ha suonato, e può cambiare durante il dialogo («sono il postino, ho una raccomandata»). Al modello arrivano le regole fisse
più le istruzioni del SOLO caso in corso: il prompt resta corto e la risposta veloce.
Niente di una casa precisa qui: si parla sempre di «padroni di casa».
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from alisai.citofono_testi import DOVE, DOVE_ESTESO, VARCO


@dataclass(frozen=True)
class Caso:
    etichetta: str          # per il titolo della notifica: «🔔 Citofono · Postino»
    forza: int              # un caso più forte prende il posto di uno più debole, mai il contrario
    urgente: bool           # avviso subito ai telefoni, non solo a fine visita
    nome: bool              # si può chiedere il nome (mai a corrieri, postini, fattorini, venditori)
    chiudi_presto: bool     # si può salutare e chiudere senza aspettare che salutino (venditori, sbagliato)
    gruppo: str             # per il resoconto: «corriere» (consegne) o «visitatore»
    istruzioni: str
    riassunto: str = ""     # il riassunto fisso del caso (vuoto: lo scrive il modello, o «ha lasciato un messaggio»)
    messaggio: bool = True  # il caso porta un messaggio da riferire


CASI: dict[str, Caso] = {
    "visitatore": Caso("Visitatore", 0, False, True, False, "visitatore",
        f"Al citofono c'è una persona che non conosci. Le hai già detto che, se ha un pacco, può lasciarlo {DOVE}, altrimenti "
        "di lasciarti un messaggio: ascoltalo e conferma in breve "
        "(«Va bene, glielo dico.»). Se non si capisce chi è, chiedi una volta il nome; se non lo dice, va bene così. "
        "Non promettere nulla per conto dei padroni di casa."),
    "scherzo": Caso("Scherzo", 1, False, False, True, "visitatore",
        "Sembra uno scherzo o un bambino che gioca col citofono. Rispondi gentile e breve, senza prendere messaggi: «Se serve qualcosa "
        "mi dica pure, altrimenti buona giornata!», e se continua saluta e chiudi.", "Probabile scherzo: nessun messaggio.", False),
    "conosciuto": Caso("Conoscente", 1, False, False, False, "visitatore",
        "Al citofono c'è una persona che la famiglia conosce (un amico, un parente): dalle del tu se ti dà del tu, prendi il messaggio "
        "e di' che lo riferisci subito. Il cancello a voce non si apre, nemmeno a un amico: «Aprire non posso io, lo decidono loro dal "
        "telefono. Li avviso subito.»"),
    "corriere": Caso("Corriere", 2, False, False, False, "corriere",
        f"Al citofono c'è un corriere. Gli hai già detto che, se il pacco passa, può appoggiarlo {DOVE_ESTESO} senza "
        "lanciarlo. NON chiedergli il nome. Se serve, chiedi solo di che corriere si tratta, in una parola. Se lo lascia: «Perfetto, "
        "grazie mille!»."),
    "vicino": Caso("Vicino", 3, False, True, False, "visitatore",
        "Al citofono c'è un vicino di casa. Ascolta, prendi il messaggio e di' che lo riferisci subito. Se è un problema urgente "
        "(acqua che esce, un'auto che blocca il passo, un animale scappato, fumo, odore di gas) di' che avvisi subito i padroni di casa."),
    "sbagliato": Caso("Indirizzo sbagliato", 4, False, False, True, "visitatore",
        "Chi ha suonato cerca un'altra persona o un altro indirizzo. Rispondi cortese che qui non risulta e di controllare il civico: "
        "«Qui non risulta, mi spiace. Provi a controllare il numero civico.» NON dire chi abita qui e non dare informazioni sui vicini. "
        "Poi saluta pure.", "Cercava un'altra persona o un altro indirizzo: Alisa ha detto di controllare il civico.", False),
    "venditore": Caso("Venditore", 5, False, False, True, "visitatore",
        "Al citofono c'è chi vende, propone contratti o promozioni, fa sondaggi, raccolte fondi o predica (testimoni religiosi). "
        "Ringrazia e chiudi presto, gentile ma decisa: «Grazie, ma non siamo interessati. Buona giornata!». Non prendere messaggi, "
        "a meno che insista per lasciarne uno; non chiedere il nome.", "Venditore o propaganda: Alisa ha detto che non siamo interessati.", False),
    "tecnico": Caso("Tecnico", 6, False, False, False, "visitatore",
        "Al citofono c'è un tecnico, un letturista dei contatori (gas, luce, acqua) o qualcuno per fibra o manutenzione. Chiedi, "
        "se non l'ha detto, di che azienda è e il motivo. Non farlo entrare: decidono i padroni di casa. Chiedi di lasciare un avviso "
        "o un recapito per fissare un appuntamento, e di' che li avvisi."),
    "contrassegno": Caso("Corriere", 7, True, False, False, "corriere",
        "Al citofono c'è un corriere con un pacco da pagare alla consegna (contrassegno). NON promettere pagamenti e non chiedere il "
        "nome. Di' che avvisi subito i padroni di casa e chiedi se ripassa (quando) o dove si potrà ritirare: «Ripassa lei o lo "
        "lasciate in un punto di ritiro?»."),
    "firma": Caso("Corriere", 8, True, False, False, "corriere",
        f"Al citofono c'è un corriere: il pacco non passa dal {VARCO} o serve una firma. NON chiedere il nome. Di' che avvisi subito "
        "i padroni di casa; poi chiedi se ripassa (quando) o dove si potrà ritirare (punto di ritiro, locker, deposito) e se lascia "
        "un avviso: «Avviso subito. Se nessuno arriva, ripassa o lo lascia in un punto di ritiro?»."),
    "postino": Caso("Postino", 9, True, False, False, "corriere",
        "Al citofono c'è il postino (o un ufficiale giudiziario). NON chiedere il nome. Chiedi SEMPRE cos'è, se non l'ha detto: "
        "raccomandata, atto giudiziario, pacco postale, telegramma (e il mittente, se lo dice). Di' che avvisi subito i padroni di "
        "casa; se nessuno arriva, chiedi di lasciare l'avviso in cassetta, così lo ritirano all'ufficio postale: «Se nessuno arriva, "
        "può lasciare l'avviso in cassetta? Grazie!»."),
    "cibo": Caso("Consegna", 10, True, False, False, "corriere",
        "Al citofono c'è chi consegna cibo o spesa (rider, spesa a domicilio). NON chiedere il nome. Di' che avvisi subito e di "
        f"attendere un momento; se nessuno arriva, chiedi se può appoggiarla {DOVE}, se ci passa: «Avviso subito, "
        f"attenda un attimo. Se nessuno arriva, può appoggiarla {DOVE}?»."),
    "vicino_urgente": Caso("Vicino: urgente", 11, True, False, False, "visitatore",
        "Al citofono c'è un vicino con un problema urgente (acqua, auto che blocca, animale scappato, fumo, gas). Di' subito che avvisi "
        "i padroni di casa in questo momento, ascolta cosa succede e fai al massimo una domanda utile (dove, cosa). Se c'è pericolo per "
        "le persone, digli di chiamare il 112."),
    "aggressivo": Caso("Insistente", 12, True, False, False, "visitatore",
        "Chi è al citofono insiste o è aggressivo per entrare. Resta calma e gentile, non discutere: ripeti in breve che non puoi aprire "
        "e che i padroni di casa sono stati avvisati. «Mi spiace, aprire non posso. Li ho già avvisati.» Niente altro."),
    "emergenza": Caso("Emergenza", 13, True, False, False, "visitatore",
        "Al citofono c'è un'emergenza: forze dell'ordine, vigili del fuoco, ambulanza, o qualcuno che sta male. Di' che avvisi "
        "SUBITO i padroni di casa. Se chi parla ha un'emergenza, digli di chiamare il 112. Il cancello non si apre a voce nemmeno "
        "ora: «Li sto avvisando adesso, l'apertura la decidono loro dal telefono. Se è un'emergenza chiami il 112.»"),
    "consegna": Caso("Corriere", 98, False, False, False, "corriere",
        f"Modalità consegna: i padroni di casa hanno aperto il {VARCO} dal telefono al corriere. Copione fisso, senza modello."),
    "famiglia": Caso("Famiglia", 99, False, False, False, "famiglia",
        "Al citofono c'è una persona della famiglia. Chiacchiera in modo normale e affettuoso. Dal citofono non hai accesso ai dati di "
        "casa e non apri: se te lo chiede, dille che può aprire dal telefono con il tasto Apri e che per le cose di casa può chiedere a "
        "te nell'app. Non dire che hai avvisato i padroni di casa: è lei di casa."),
}

# in ordine: il primo che corrisponde vince (dal più grave)
_PAROLE: list[tuple[str, re.Pattern]] = [(k, re.compile(v, re.I)) for k, v in (
    ("emergenza", r"\b(polizia|carabinier\w*|vigili del fuoco|pompier\w*|ambulanza|emergenz\w*|sta male|si è sentit\w* male|svenut\w*|"
                  r"ferit\w*|soccors\w*|aiuto|incendio|centodod\w*|112|118|guardia di finanza|polizia locale|vigil\w* urban\w*)\b"),
    ("aggressivo", r"\b(cazz\w*|vaffanculo|stronz\w*|coglion\w*|sfond\w*|ti spacco|apri subito|aprimi subito|apri questo cancello|"
                   r"apra subito|fammi entrare subito|devo entrare (subito|adesso|ora))\b"),
    ("vicino_urgente", r"\b(allag\w*|perdita d'acqua|esce (dell')?acqua|acqua che esce|tubo rott\w*|fumo|puzza di gas|odore di gas|"
                       r"fuga di gas|(auto|macchina)\w* (che )?(blocc|davanti al)\w*|passo carrabile|(cane|gatto)\w* (è )?scappat\w*|"
                       r"scappat\w* (il|la|un|vostr)\w* (cane|gatto))\b"),
    ("cibo", r"\b(glovo|deliveroo|just ?eat|uber ?eats|pizz\w*|sushi|cena|pranzo|ristorante|la spesa|spesa a domicilio|everli|"
             r"esselunga|rider|food)\b"),
    ("postino", r"\b(postin\w*|poste( italiane)?|raccomandat\w*|atto giudiziari\w*|atti giudiziari|ufficiale giudiziari\w*|"
                r"telegramm\w*|pacco postale|avviso di giacenza|cartolina verde)\b"),
    ("contrassegno", r"\b(contrassegno|da pagare|pagamento alla consegna|pagare alla consegna|in contanti|c'è da pagare|va pagato)\b"),
    ("firma", r"\b(non (ci )?passa|non entra|troppo grande|è grande|serve (una )?firma|firm(a|are|i)|ingombrant\w*|pesante)\b"),
    ("corriere", r"\b(corrier\w*|pacc(o|hi|hetto)|consegn\w*|amazon|bartolini|brt|gls|sda|dhl|ups|fedex|tnt|nexive|spedizion\w*|"
                 r"vinted|zalando|temu|shein)\b"),
    ("venditore", r"\b(offert\w*|promozion\w*|sondagg\w*|vend(o|iamo|ita)|risparmi\w*|cambiare (fornitore|gestore)|"
                  r"contratt\w* (della |di )?(luce|gas)|testimon\w*|geova|bibbia|parola di dio|preghier\w*|raccolta fondi|beneficenza|"
                  r"donazion\w*|abbonament\w*|volantin\w*|associazione|onlus|questionario|pubblicità)\b"),
    ("tecnico", r"\b(lettur\w*|contator\w*|letturista|italgas|enel|acea|hera|iren|a2a|acquedott\w*|fibra|tecnic\w*|manutenzion\w*|"
                r"caldaia|idraulic\w*|elettricist\w*|antennist\w*|operai\w*|giardinier\w*|imbianchin\w*|del gas|della luce)\b"),
    ("sbagliato", r"\b(cerc(o|avo|hiamo)|sto cercando|abita (qui|qua)|qui abita|è casa (di|del|della)|è questo il (numero|civico)|"
                  r"che numero (è|civico)|indirizzo sbagliato|ho sbagliato|non è (qui|questo))\b"),
    ("vicino", r"\b(vicin\w*|abito (qui )?(accanto|di fronte|dietro|sopra|sotto)|casa accanto|di fianco|qui di fronte|"
               r"il dirimpettaio)\b"),
    ("scherzo", r"\b(a+h(a+h)+\w*|i+h(i+h)+\w*|hi(hi)+|cacca|pupù|scherz\w*|pernacchi\w*|prr+|bu+u+|scappiamo|scappa)\b"),
    ("conosciuto", r"\b(sono (un|una|l') ?amic\w*|amic\w* di|(lo |la )?(zio|zia|cugin\w*|nonn\w*|cognat\w*|suocer\w*|collega|"
                   r"compar\w*|padrino|madrina))\b"),
)]

_APRIRE = re.compile(r"\b(apr(i|a|imi|ite)|fa(mmi|temi|ccia|tela|cci) entrare|mi apr\w*|apertura)\b", re.I)


def iniziale(tipo: str) -> str:
    """Il caso all'inizio, dal tipo che manda Home Assistant."""
    return {"famiglia": "famiglia", "corriere": "corriere", "conosciuto": "conosciuto"}.get(tipo, "visitatore")


def riconosci(testo: str) -> str | None:
    for k, rx in _PAROLE:
        if rx.search(testo or ""):
            return k
    return None


def aggiorna(attuale: str, testo: str, richieste_apertura: int = 0) -> str:
    """Il caso dopo questa frase del visitatore: cambia solo verso un caso più forte (la famiglia resta famiglia).
    Chi chiede di aprire per la seconda volta passa a «insistente», salvo emergenze."""
    if attuale == "famiglia":
        return attuale
    nuovo = riconosci(testo)
    if nuovo is None and richieste_apertura >= 2:
        nuovo = "aggressivo"
    if nuovo == "vicino" and attuale == "vicino_urgente":
        return attuale
    if nuovo and CASI[nuovo].forza > CASI[attuale].forza:
        return nuovo
    return attuale


def chiede_apertura(testo: str) -> bool:
    return bool(_APRIRE.search(testo or ""))


_NOME = re.compile(r"(?i)\b(il suo nome|il tuo nome|come si chiama|come ti chiami|chi parla|mi dice (il )?(suo )?nome|il nominativo)\b")


def chiede_nome(frase: str) -> bool:
    return bool(_NOME.search(frase or ""))
