# Overhead stampato in 3D

Il candidato a quattro montanti usa tubi scatolati 76 × 76 mm, pareti da 7 mm, manicotti interni, nodi a tre vie e chiavette stampate. I moduli sono scalabili e le traverse terminano alle facce dei nodi. La tavola da 500 mm e i depositi mantengono i riferimenti Overhead. La faccia di montaggio virtuale è a 575 mm dal gioco. L'ingombro CAD è 768 × 728 × 674 mm, con spessore messo a modello di 18 mm e piedi da 5 mm. Altezza, ingombri, sezioni, lunghezza dei moduli, giochi, offset, camera, vassoi e volume di stampa sono parametrici.

| Architettura | Segmenti principali | Manicotti | Nodi | Esito |
|---|---:|---:|---:|---|
| Portale a due montanti | 9 | 6 | 2 | Confronto geometrico. Stabilità fuori piano e rinforzi da progettare |
| Quattro montanti | 29 | 18 | 6 | Candidato CAD per distribuire gli appoggi e chiudere il perimetro superiore |
| Reticolo tridimensionale | 29 prima delle diagonali | 18 prima delle diagonali | 6 prima delle diagonali | Richiede progetto dei controventi e dei nodi dedicati |

Il confronto è topologico. La scelta a quattro montanti è il punto di partenza per la verifica degli ingombri. Nodi, chiavette e moduli hanno gli stessi riferimenti delle parti CAD. La vista e il pianificatore condividono gli inviluppi conservativi, con le cavità trattate come occupate nel preflight.

Il menu Hardware di Overhead e la pagina web locale usano lo stesso profilo parametrico. Con CadQuery attivo, gli esportatori generano STEP, STL, 3MF e distinta. Il browser avvia gli export in una cartella locale e riporta il percorso. L'apertura nativa della cartella è un'azione Qt.

I disegni, l'assieme e i campioni sono sperimentali. Le dime del RoArm servono al confronto sul banco. Staffa portante, ritenuta realmente indipendente, connettori e passaggio cavi devono essere convalidati prima di una proposta sospesa. [Sicurezza](OVERHEAD_SAFETY_REPORT.md) · [Struttura](OVERHEAD_STRUCTURAL_ANALYSIS.md)
