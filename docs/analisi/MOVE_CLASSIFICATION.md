# Classificazione delle mosse · RC-MOVE-2

Versione `CLASSIFICATION_VERSION = "RC-MOVE-2"` in `robochess/analysis_metrics.py`. Riusa le soglie
dell'Allenatore (`coach.classify_move`, documentate in
[SMART_CHESS_ASSISTANT.md](../common/SMART_CHESS_ASSISTANT.md)) e aggiunge mosse forzate, valutazioni mancanti e
situazioni speciali. Nessuna etichetta «brillante».

## Dati usati

Per la semimossa *n*: la valutazione della posizione *n−1* (prima della mossa, con la migliore linea) e quella
della posizione *n* (dopo la mossa). Il valore della mossa giocata è la valutazione dopo la mossa, cambiata di
segno: **prospettiva di chi muove**, per il Bianco come per il Nero. La profondità del confronto è la minore delle
due; le posizioni terminali (matto, stallo, patta per regola) non richiedono ricerca.

## Etichette

| Etichetta | Simbolo | Colore | Regola |
|---|---|---|---|
| Migliore mossa | ★ | verde | prima scelta di Stockfish nei limiti usati |
| Ottima mossa | ✓ | verde chiaro | perdita 0–15 cp |
| Buona mossa | ○ | blu | 16–45 cp |
| Imprecisione | ?! | giallo | 46–90 cp |
| Errore | ? | arancione | 91–180 cp |
| Grave errore | ?? | rosso | oltre 180 cp |
| Mossa forzata | □ | neutro | unica mossa legale; esclusa dalla precisione |
| Analisi preliminare | ~ | neutro | profondità inferiore a 10; esclusa dalla precisione |
| Non analizzata | · | neutro scuro | valutazione mancante; esclusa |

Il colore non è l'unico segnale: simbolo, testo e descrizione accessibile accompagnano ogni etichetta, in tutti i
temi compreso Alto contrasto.

## Matti

I matti non sono convertiti in centipawn. Le regole dell'Allenatore valgono anche qui (per esempio, trovare un
matto favorevole più lento resta «Buona mossa»; passare da un matto favorevole a una valutazione normale è
«Errore»; consentire un matto è «Grave errore»). La **situazione** è registrata a parte:

| Situazione | Significato |
|---|---|
| `mate_found` | matto favorevole trovato con la mossa migliore |
| `mate_kept` | matto favorevole conservato con un'altra mossa |
| `mate_missed` | matto favorevole perso |
| `mate_allowed` | matto dell'avversario consentito |
| `mate_unavoidable` | matto avversario già inevitabile prima della mossa |
| `compromised` | posizione già compromessa (−500 cp o peggio prima della mossa) |
| `decided` | vantaggio decisivo (+500 cp) mantenuto |
| `forced`, `preliminary`, `missing` | come nelle etichette |

Nelle posizioni compromesse o decise l'etichetta non cambia: la situazione è mostrata nella spiegazione, così la
classificazione resta confrontabile con l'Allenatore.

## Perdita in centipawn

Solo per confronti cp contro cp: `max(0, migliore − giocata)`, limitata a 1000 cp; 0 se la mossa è la prima
scelta del motore (le differenze fra la ricerca prima e dopo la mossa sono rumore d'orizzonte). La perdita media
(ACPL) di un colore è la media su queste mosse ed è dichiarata insieme al numero di mosse considerate.

## Fasi della partita

Criterio documentato e deterministico sulla posizione prima della mossa: **Finale** se il materiale non di pedoni
di entrambi i colori (cavallo e alfiere 3, torre 5, donna 9) è al massimo 20; altrimenti **Apertura** fino alla
mossa 10 compresa; altrimenti **Mediogioco**. La precisione per fase compare solo con almeno 3 mosse incluse.

## Momenti decisivi

Una semimossa diventa momento decisivo se: grave errore o errore con perdita di punteggio atteso ≥ 0,05; matto
favorevole perso o matto avversario consentito; perdita ≥ 0,15 (forte cambio); il punteggio atteso del Bianco
passa da ≥ 0,65 a ≤ 0,35 o viceversa (il vantaggio cambia campo); mossa migliore trovata quando la seconda scelta
era peggiore di almeno 150 cp, in una posizione non già decisa (unica mossa). Eventi a distanza di una o due
semimosse sono raggruppati; si tengono gli 8 più rilevanti, in ordine di partita.
