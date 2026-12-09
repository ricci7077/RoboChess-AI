# Primo confronto dei modelli ONNX

> Per la nuova interfaccia il riferimento è ChessQ Lite V6 con il profilo Default. La riproduzione su filmati pubblici e la relazione fra precisione per fotogramma e riconoscimento di una sequenza sono in [Misure](PERFORMANCE_BENCHMARK.md). Questa pagina conserva i confronti precedenti fra reti.

Windows con Python 3.12.16, ONNX Runtime CPU 1.32.0 e due thread per sessione. Le stesse immagini e gli stessi vertici sono stati passati ai candidati. Le colonne contano le caselle esatte, inclusi i vuoti, e le posizioni esatte. Il tempo mediano include pre-elaborazione, inferenza e associazione alle caselle. I risultati sono preliminari.

| Dati | Modello | Caselle esatte | Posizioni esatte | Mediana |
|---|---|---:|---:|---:|
| Due foto pubbliche Sam Ryan | ChessCam LeYOLO | 110/128 | 0/2 | 33,4 ms |
| Due foto pubbliche Sam Ryan | YOLO11n mobile | 92/128 | 0/2 | 33,7 ms |
| Due foto pubbliche Sam Ryan | CrispChess | 128/128 | 2/2 | 87,3 ms |
| Due foto pubbliche Sam Ryan | ChessSight RT-DETR | 99/128 | 0/2 | 905,6 ms |
| Tre fotogrammi della webcam locale | ChessCam LeYOLO | 177/192 | 0/3 | 21,5 ms |
| Tre fotogrammi della webcam locale | YOLO11n mobile | 99/192 | 0/3 | 26,1 ms |
| Tre fotogrammi della webcam locale | CrispChess | 135/192 | 0/3 | 92,9 ms |
| Tre fotogrammi della webcam locale | ChessSight RT-DETR | 139/192 | 0/3 | 892,0 ms |
| Due fotogrammi della webcam locale con calibrazione funzionante | Classico 0.4.1 | 124/128 | 1/2 | 7,6 ms |
| Quattro fotogrammi sintetici 2D | ChessCam LeYOLO | 207/256 | 0/4 | 24,0 ms |
| Quattro fotogrammi sintetici 2D | YOLO11n mobile | 132/256 | 0/4 | 29,9 ms |
| Quattro fotogrammi sintetici 2D | CrispChess | 181/256 | 0/4 | 87,4 ms |
| Quattro fotogrammi sintetici 2D | ChessSight RT-DETR | 167/256 | 0/4 | 902,2 ms |
| Quattro fotogrammi sintetici 2D | Classico 0.4.1 | 220/256 | 0/4 | 4,7 ms |

La sorgente Sam Ryan è citata nell'addestramento di CrispChess. Le due foto pubbliche servono a verificare il funzionamento dell'adattatore. L'indipendenza delle immagini dall'addestramento di quel modello va verificata. Il sistema classico non disponeva di una posizione iniziale dello stesso set per quelle due foto. Il terzo fotogramma locale, scattato dopo uno spostamento della camera, non ha superato la preparazione del modello classico del confronto isolato. Il riallineamento temporale della 0.4.1 rimane presente nell'applicazione.

La matrice per classe, i mancati rilevamenti, i falsi positivi, i tempi CPU e i tempi di caricamento sono nel rapporto JSON prodotto da `python -m scripts.compare_neural_vision`. I risultati precedono la verifica della soglia e del punto di appoggio per ChessSight. La scelta del detector richiede immagini pubbliche indipendenti, sequenze di mosse e ulteriore lavoro sull'associazione alle caselle. Il detector più veloce sul set locale è LeYOLO. Nessun detector ha ricostruito tutte le tre posizioni locali.

Una seconda prova, con `--board-crop` e il punto di appoggio pubblicato da ChessSight, ha portato ChessSight a 166/192 caselle corrette e 70/96 pezzi esatti sui tre fotogrammi locali, con una mediana di 838,4 ms. Con lo stesso ritaglio LeYOLO ha ottenuto 176/192 caselle e 80/96 pezzi, con 21,9 ms di mediana. Su queste tre immagini entrambi hanno prodotto 0/3 posizioni esatte. La prova cambia insieme il ritaglio e il punto di appoggio di ChessSight.

## Sequenze sintetiche 3D

`python -m scripts.verify_hybrid_vision` riproduce le 20 mosse iniziali, due arrocchi, una presa en passant, una cattura, due promozioni e dodici mosse a partire da posizioni successive. Ogni sequenza contiene fotogrammi iniziali, fotogrammi con una copertura simulata e fotogrammi finali con rumore indipendente.

| Lettura | Mosse automatiche corrette | Promozioni proposte e lasciate da confermare | Mancate conferme | False conferme |
|---|---:|---:|---:|---:|
| Classica 0.4.1 | 36 | 2 | 0 | 0 |
| CrispChess da solo | 0 | 0 | 38 | 0 |
| Ibrida con CrispChess | 36 | 2 | 0 | 0 |
| ChessCam MobileNetV4 v2 | 20 | 0 | 18 | 0 |
| ChessCam MobileNetV4 v2 con confronto dei pixel | 20 | 0 | 18 | 0 |

Il tempo mediano per fotogramma nella prova era 6,8 ms per la classica, 262,2 ms per CrispChess e 7,7 ms per l'ibrida. Il tempo ibrido include molte letture senza invocazione della rete, perché la lettura classica risultava già completa. La conferma mediana avveniva a 390 ms nel tempo simulato. Questi risultati misurano il flusso sintetico e non dimostrano un miglioramento generale sul gioco reale.

Il comando `python -m scripts.verify_hybrid_vision --mobile-only` ripete le stesse sequenze con MobileNetV4. Entrambe le varianti hanno riconosciuto tutte le 20 mosse legali dalla posizione iniziale. Nelle altre 18 sequenze la lettura finale di occupazione e colore ha avuto da una a cinque caselle incerte o errate. La lettura della rete ha impiegato circa 63 ms mediani per fotogramma. Il profilo classico rimane la prima scelta quando disponibile.

Nella riproduzione Qt dei due fotogrammi dell'utilizzatore, la versione ibrida ha risolto e2 con il sostegno del classificatore e dei pixel del legno. Lo stato ufficiale è rimasto fermo durante una copertura sintetica ed è avanzato a e2e4 dopo più fotogrammi. Il caso è una prova di regressione per questo set e non è stato inserito nei dati di addestramento.

## Classificatore RoboChess v1

Il modello locale a 13 classi prodotto da `scripts.train_square_vision` ha riconosciuto esattamente 283/832 ritagli del set fotografico indipendente del dataset Zenodo e 398/512 ritagli sintetici di validazione. Limitando il confronto a vuoto, bianco o nero, ha ottenuto 817/832 sul set fotografico. Le confusioni sul tipo si concentrano soprattutto sulla torre.

| Fotogrammi del confronto iniziale | Tipo, colore e casella esatti | Vuoto o colore corretti | Tempo mediano |
|---|---:|---:|---:|
| Due fotografie pubbliche Sam Ryan | 66/128 | 84/128 | 24,1 ms |
| Tre fotogrammi locali | 121/192 | 174/192 | 18,9 ms |
| Quattro fotogrammi sintetici 2D | 192/256 | 256/256 | 18,7 ms |

Il modello v1 resta un candidato di confronto. L'accuratezza del tipo non basta per sceglierlo come riconoscitore predefinito. La matrice di confusione del set fotografico è nel rapporto JSON generato accanto all'ONNX.

## Confronto fotografico ChessReD2K

Le 21 foto provengono dalle tre partite del test ufficiale con angoli annotati. Il confronto ha usato gli angoli forniti agli adattatori che ne hanno bisogno. Per i detector l'immagine include un margine intorno alla tavola, mentre ChessQ Lite riceve la foto intera. Il modello classico ha rifiutato la calibrazione iniziale delle tre partite, quindi il suo risultato per questo gruppo è 0/21 posizioni utilizzabili. Il precedente confronto sulla webcam dell'utilizzatore riporta le letture classiche dove il profilo è stato accettato.

| Modello | Posizioni esatte | Caselle esatte | Pezzi esatti | Pezzi mancanti | Pezzi aggiunti | Mediana |
|---|---:|---:|---:|---:|---:|---:|
| ChessQ Lite V6 | 21/21 | 1.344/1.344 | 517/517 | 0 | 0 | 1.561 ms |
| ChessCam LeYOLO | 19/21 | 1.342/1.344 | 515/517 | 2 | 0 | 34 ms |
| ChessSight RT-DETR | 5/21 | 1.286/1.344 | 459/517 | 40 | 0 | 1.507 ms |
| CrispChess | 1/21 | 1.157/1.344 | 335/517 | 0 | 5 | 124 ms |
| YOLO11n mobile | 0/21 | 840/1.344 | 16/517 | 419 | 3 | 36 ms |
| RoboChess CNN v1 | 0/21 | 543/1.344 | 101/517 | 0 | 385 | 9 ms |

ChessQ Lite V6 ha letto esattamente anche le tre foto della webcam locale, comprese tutte le 96 presenze di pezzi annotate, e le quattro posizioni sintetiche 2D. Le 20 foto del gruppo `other` di ChessQ Test danno 15 posizioni esatte su 20 e 1.273 caselle esatte su 1.280. L'indipendenza esatta di ogni foto ChessReD dai dati aggiuntivi di ChessQ Lite non è verificabile dalla scheda pubblica. [ChessReD2K](https://arxiv.org/abs/2310.04086) · [ChessQ Test](https://huggingface.co/datasets/joelseytre/chessq-test/tree/fdb06373df85b5f18625a70504c461af98979629)

Su Windows Python 3.12.16 e ONNX Runtime 1.32.0, ChessQ Lite V6 ha impiegato 2.915 ms di tempo mediano e 5.734 ms di tempo CPU mediano sul gruppo `other` con due thread di inferenza. Il processo di benchmark occupava circa 64 MiB di working set prima del caricamento e ha raggiunto circa 639 MiB di picco. Le prove hanno usato il provider CPU. ChessQ Lite è il modello con maggiore accuratezza misurata per il riconoscimento libero dell'anteprima. Ai fini della conferma di una mossa, il tempo di inferenza resta troppo lungo per inserirlo nel percorso sincrono di ciascun fotogramma.

## ChessCam MobileNetV4 v2

Sul PC Windows con Python 3.13 e LiteRT 2.4.1, due thread CPU, la lettura della foto intera ha riconosciuto le tre posizioni della webcam senza errori a 43,5 ms di mediana. Il ritaglio ricavato dagli angoli annotati ha impiegato 34,2 ms di mediana. Il percorso Qt completo con filtro delle caselle incerte ha riconosciuto 32 pezzi su ciascuna delle tre immagini, con zero caselle incerte e tempi tra 102 e 116 ms durante la regressione in parallelo.

In un avvio separato sul PC Windows, LiteRT ha inizializzato il modello in 90,9 ms contando l'importazione del runtime. La prima inferenza ha impiegato 47,6 ms. Trenta letture consecutive dello stesso fotogramma ritagliato hanno dato 35,3 ms di mediana, 27,7 inferenze/s e un consumo CPU pari in media a 1,96 core. Il working set del processo è passato da 53 a 137 MiB. Sono misure del modello su CPU. Nel replay completo, geometria, verifica dei pixel e conferma hanno portato il tempo mediano di elaborazione a circa 135 ms per fotogramma.

Sulle 20 foto ChessQ Test di set diversi, MobileNetV4 v2 ha letto 5 posizioni esatte e 1.223 caselle esatte su 1.280 a 166,7 ms di mediana. Il ritaglio automatico ha trovato una geometria per 16 foto. In quel sottogruppo ha ottenuto 6 posizioni e 983 caselle su 1.024, a 312,5 ms includendo il secondo passaggio. Questi risultati giustificano MobileNetV4 v2 come opzione più rapida sul set locale e ChessQ Lite V6 come opzione di maggiore accuratezza fotografica. [Scheda ChessCam MobileNetV4 v2](https://huggingface.co/PBatch23888/chessq-chesscam) · [ChessQ Test](https://huggingface.co/datasets/joelseytre/chessq-test/tree/fdb06373df85b5f18625a70504c461af98979629)

## Rilevamento rapido con riquadri

ChessCam LeYOLO è disponibile in Riconoscimento libero. Il percorso dell'app misura dal ritaglio fino ai riquadri e all'assegnazione alle caselle, con due thread CPU su Python 3.13. Il caricamento ONNX ha richiesto 115,7 ms in questa esecuzione.

| Campione | Posizioni esatte | Caselle esatte | Pezzi identificati esattamente | Mediana per fotogramma | P95 |
|---|---:|---:|---:|---:|---:|
| ChessReD2K | 19/21 | 1.342/1.344 | 515/517 | 25,9 ms | 34,7 ms |
| Webcam locale, legno | 0/3 | 176/192 | 80/96 | 26,4 ms | 28,7 ms |
| Video Morais, pose annotate | 0/6 | 369/384 | 176/191 | 29,3 ms | 32,9 ms |

Le sei pose del filmato Morais hanno tutte i pezzi rilevati nelle caselle attese. Gli errori riguardano il tipo. Sul legno il confronto conta quattro pezzi mancanti e altri errori di classificazione. La matrice dei tipi, le assenze e i tempi CPU sono nel rapporto locale `.local/vision-le-yolo-app.json`. I tempi sono quelli del lettore, inclusa la rettifica. La frequenza effettiva della webcam dipende anche dalla sorgente e dal resto della finestra.

## Replay di un video e di foto cronologiche

Il video dimostrativo pubblicato da Sam Gardner dura 28,07 secondi e contiene otto semimosse, comprese tre catture. Il test riproduce 225 fotogrammi a 8 Hz, con lo stesso ritaglio e gli stessi vertici annotati per tutti i lettori. Il ritaglio esclude il log delle mosse. I riquadri del rilevatore d'origine sono impressi nel video. Le finestre temporali sono annotate manualmente. I risultati qui sotto usano una stabilizzazione di 250 ms per la breve inquadratura iniziale editata. [Fonte del video](https://github.com/samegardner/chess-vision/blob/9517ce421f3896ef3e922ee2bc10f306ba32a761/README.md#demo)

| Lettura | Mosse corrette | False conferme | Mosse mancanti |
|---|---:|---:|---:|
| Classica 0.4.1 | 0/8 | 0 | 8, calibrazione iniziale rifiutata |
| Ibrida con CrispChess | 0/8 | 0 | 8, calibrazione iniziale rifiutata |
| ChessCam MobileNetV4 v2 | 7/8 | 0 | 1 |
| ChessCam con verifica dei pixel | 8/8 | 0 | 0 |

La verifica per casella ha eliminato il pedone intermittente in d3 usando il riferimento immutato e ha lasciato transitare la mossa reale d7d6. La latenza mediana dopo la posa annotata era circa 0,57 s. Il test Qt con geometria stimata automaticamente ha riletto la sequenza intera. Con i 750 ms predefiniti dell'app il montaggio fornisce troppo poco tempo prima della prima mossa e la verifica iniziale rimane in attesa.

La seconda ripresa, pubblicata da Rondinelli Morais, mostra una tavola verde e bianca dall'alto. Sono stati analizzati i primi 20,5 secondi, a 8 Hz, con sei mosse legali consecutive. I lettori precedenti avevano tutti agganciato la posizione iniziale e ottenuto 0/6 mosse, senza false conferme, sia con 750 sia con 250 ms. Controllando a 30 Hz l'intervallo della prima mossa, MobileNetV4 mostrava la posizione dopo f2f4 in due fotogrammi non consecutivi. Il filtro delle occlusioni ne conservava uno. [Sorgente della seconda ripresa](https://github.com/rondinellimorais/chess_recognition/blob/c47fd6c22dced3adc85d5875eb33642669dbffb2/README.md#5-board-mapping)

Con il recupero attivo, MobileNetV4 e il percorso ibrido hanno confermato **2/6 mosse** nella seconda ripresa, con zero false conferme e 750 ms di stabilizzazione ordinaria. Al secondo 7,0, f2f4 è stata recuperata insieme a f7f5. La lettura del fotogramma originale classificava il pedone bianco in f4 come alfiere. La lettura della griglia rettificata ha riconosciuto il pedone con almeno 0,99 in cinque fotogrammi campionati. La finestra Qt ha ripetuto le due conferme con il profilo cromatico attivo. Sulla prima ripresa, con l'impostazione di prova a 250 ms, il percorso MobileNetV4 ha conservato **8/8** e zero errori.

Con LeYOLO e il confronto dei pixel, MobileNetV4 ha confermato **6/6** sulla seconda ripresa e **8/8** sulla prima, con zero false conferme. LeYOLO ha fornito il tipo del cavallo bianco in h3 mentre la lettura MobileNetV4 aveva confidenza insufficiente o stimava un pedone. Dopo il recupero dei primi due spostamenti la finestra Qt mantiene il lettore neurale che li ha verificati. In precedenza l'alternanza tra i lettori poteva interrompere la stabilizzazione con alcuni profili cromatici iniziali. La finestra Qt e il confronto isolato hanno confermato tutte e sei le mosse della seconda ripresa a 750 ms, inclusa la cattura f5e4. Il passaggio ha mantenuto disponibile la lettura classica.

Il corpus fotografico di Oliver Butler comprende 410 foto e 405 semimosse nelle partite 1, 4, 8, 13 e 20. Il test di un passaggio parte dalla posizione precedente annotata e dalla foto precedente. Questo protocollo misura un singolo passaggio su foto ferme senza stimare la latenza di una mossa dal vivo. MobileNetV4 v2 e il suo percorso con verifica dei pixel danno ciascuno 408 posizioni esatte e 403 passaggi esatti, con zero passaggi errati. In entrambi i casi resta una proposta pertinente. La classica e l'ibrida CrispChess hanno avviato una partita su cinque, in cui ciascuna riconosce 26 passaggi su 52 e propone altri tre. Le foto Butler figurano tra le fonti di addestramento dichiarate di MobileNetV4 v2. [Dataset CC0](https://www.kaggle.com/datasets/oliverbutlersu/chess-pieces-and-board-recognition) · [Fonti di addestramento ChessCam](https://huggingface.co/PBatch23888/chessq-chesscam#datasets)
