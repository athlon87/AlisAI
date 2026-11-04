---
description: Prova l'interfaccia web in un'istanza isolata (senza toccare dati, server o istanza vera)
---

1. Esegui `powershell -NoProfile -ExecutionPolicy Bypass -File server\prova_isolata.ps1`: copia il codice in una cartella di prova e stampa un indirizzo (porta 8791, chiave di sola prova).
2. Apri quell'indirizzo nel browser e prova la modifica (finestra larga almeno 1500 px: sotto i 1000 px la disposizione personalizzata è disattivata per scelta).
3. Dopo ogni modifica ai file in `alisai\`, copia i file cambiati in `%USERPROFILE%\_prova_alisai\alisai\` (o rilancia lo script) e ricarica la pagina.
4. Controlla anche la modalità **mini** (deve restare intatta) e lo stile **Minimal (for work)**.
5. Alla fine esegui `powershell -File server\prova_isolata.ps1 -Azione Ferma`: ferma l'istanza e cancella la cartella di prova.
