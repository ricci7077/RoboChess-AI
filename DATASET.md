# Dati ottici

`python -m scripts.vision_campaign --count 10 --images --out .local/dataset-040` genera PNG ed evidenze JSON senza fotocamere. Con `--images` vengono prodotti i tre gruppi di posizioni. Senza l'opzione si esegue la valutazione del gruppo di test.

Ogni record include FEN prima e dopo, mossa, pezzi per sito, vertici, impostazioni ottiche, area coperta e misure. I gruppi usano i semi 29, 73 e 127 e sono disgiunti per disposizione. Le scene comprendono tonalità del legno, ombre, riflessi, rumore, luce, sfocatura, angolo diverso, pezzi Staunton più piccoli, mano simulata e braccio. Il classificatore conserva come riferimenti i soli esempi di calibrazione della posizione iniziale. Le partizioni generate non partecipano alla sua taratura. Per un futuro addestramento, acquisire gruppi disgiunti anche per scacchiera, geometria e sessione di ripresa.

## Fotografie dell'utilizzatore

Conservare immagini e indice JSON localmente. Ogni voce contiene `image` (nome relativo), `fen` (posizione nota) e `scene` (sessione di ripresa). Eseguire `python -m scripts.vision_campaign --photos .local/foto/indice.json --out .local/dataset-040`. Lo script valida il formato e scrive `foto-locali.json`. Confrontare le annotazioni con la scena reale prima di usarle per valutare un modello.

ChessReD è un possibile riferimento di fotografie annotate. Il repository ufficiale dichiara MIT per il codice. Verificare le condizioni dei file fotografici prima di importarli o ridistribuirli. La campagna 0.4.0 usa fotogrammi sintetici generati localmente. [Implementazione e dati degli autori](https://github.com/tmasouris/end-to-end-chess-recognition)
