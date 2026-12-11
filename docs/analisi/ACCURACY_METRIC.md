# Precisione RoboChess · RCA-1

`ACCURACY_VERSION = "RCA-1"`. È una metrica **propria** di RoboChess AI, documentata e versionata: non equivale
alla precisione di Chess.com o di Lichess e non va confrontata con esse.

## Formula

1. Punteggio atteso di una valutazione, dalla prospettiva di chi muove:
   E = 1 / (1 + 10^(−cp/400)). Matto favorevole: E = 1. Matto avverso: E = 0.
2. Perdita di una mossa: L = max(0, E(migliore) − E(giocata)); L = 0 se la mossa è la prima scelta del motore.
3. Precisione della mossa: 100 · e^(−3,5 · L).
4. Precisione di un colore: media delle precisioni delle mosse **incluse**.

Esempi: L = 0 → 100; L = 0,05 → 84,0; L = 0,10 → 70,5; L = 0,30 → 35,0.

Il punteggio atteso tratta i matti senza convertirli in centipawn e attenua le differenze in posizioni già
decise (perdere 200 cp a +900 pesa poco, a 0 pesa molto).

## Mosse escluse

Mosse forzate, mosse senza valutazione e mosse con profondità inferiore a 10. Il rapporto indica per ciascun
colore mosse incluse, escluse e copertura (mosse analizzate / mosse del colore).

## Quando non viene mostrata

- Copertura inferiore al 90 %: precisione non calcolata («—»), con la nota esplicativa.
- Analisi parziale: valore marcato come provvisorio («provv.») e analisi indicata come parziale.
- Nessuna mossa del colore.

## Statistiche

Le statistiche dell'archivio mostrano la precisione media **dell'utilizzatore** sulle partite con analisi
completata, separata per profilo di analisi e versione della formula: valori ottenuti con profili o formule
diversi non vengono mescolati. Nessuna stima di Elo.

## Cambiare la formula

Una modifica a soglie, coefficienti o esclusioni richiede una nuova versione (RCA-2) e l'aggiornamento di questo
documento; i dati grezzi restano nel database e le metriche si ricalcolano senza nuove ricerche.
