# Skill di esempio: mostra come si scrive una capacità per AlisAI.
# Ogni file .py in questa cartella viene caricato all'avvio (o con /ricarica).
import random

from alisai.tools import tool


@tool("Lancia uno o più dadi e restituisce i risultati.", facce="Numero di facce del dado", quanti="Quanti dadi")
def lancia_dado(facce: int = 6, quanti: int = 1) -> str:
    risultati = [random.randint(1, max(2, facce)) for _ in range(max(1, min(quanti, 20)))]
    return f"Risultati: {risultati} (totale {sum(risultati)})"
