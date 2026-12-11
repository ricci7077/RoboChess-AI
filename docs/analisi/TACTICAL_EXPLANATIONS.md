# Spiegazioni e temi tattici

`robochess/analysis_explain.py`. Le spiegazioni sono in italiano, dalla prospettiva di chi ha mosso, e citano
solo fatti verificabili nella posizione o nelle varianti calcolate da Stockfish. Nessun commento strategico
generico, nessuna valutazione psicologica.

## Contenuto di una spiegazione

1. Mossa, classificazione e motivo (soglia o regola del matto).
2. Situazione speciale (matto trovato/perso/consentito, posizione compromessa o decisa).
3. Valutazione prima e dopo la mossa, dal punto di vista di chi muove, e profondità del confronto.
4. Per le mosse buone: perché funziona (fatti dell'Allenatore: catture, scacchi, attacchi).
5. Per imprecisioni ed errori: mossa preferibile con casa di partenza e arrivo, motivo verificabile, esito e testo
   della variante migliore, matto disponibile se perso, pezzi lasciati indifesi, risposta più forte
   dell'avversario e il suo esito.
6. Temi tattici verificati; se nessuno è dimostrato, la nota «Nessun tema tattico è dimostrato…».

## Temi e regole di verifica

| Tema | Verifica |
|---|---|
| Forchetta | la mossa (di cavallo o pedone) attacca due pezzi di valore secondo `coach_explain` |
| Attacco doppio | come sopra, con un altro pezzo |
| Inchiodatura | `coach_explain` rileva un pezzo inchiodato dalla mossa |
| Infilata | `coach_explain` rileva un'infilata |
| Scacco di scoperta | dopo la mossa lo scacco è dato da un pezzo diverso da quello mosso |
| Pezzo indifeso | dopo la mossa errata, un pezzo proprio è attaccato e non difeso (prova con mossa nulla) |
| Matto sulla traversa di fondo | la variante termina con matto al re sulla prima/ottava traversa dato da torre o donna sulla stessa traversa |
| Promozione | la mossa promuove |
| Perdita di materiale | l'esito della risposta avversaria guadagna materiale |
| Minaccia di matto | l'esito della risposta avversaria è uno scacco matto |
| Minaccia diretta | la risposta più forte dell'avversario dà scacco |

Ogni tema è salvato con la sua origine (`played`, `best`, `reply`) in `analysis_plies.themes`, per l'allenatore
futuro.

## Voce

`spoken_move` e `spoken_summary` producono frasi brevi senza simboli, adatte alla sintesi vocale offline.
