# Dati ottici

`python -m scripts.vision_campaign --count 10 --images --out .local/dataset-040` genera PNG ed evidenze JSON senza fotocamere. Con `--images` vengono prodotti i tre gruppi di posizioni. Senza l'opzione si esegue la valutazione del gruppo di test.

Ogni record include FEN prima e dopo, mossa, pezzi per sito, vertici, impostazioni ottiche, area coperta e misure. I gruppi usano i semi 29, 73 e 127 e sono disgiunti per disposizione. Le scene comprendono tonalità del legno, ombre, riflessi, rumore, luce, sfocatura, angolo diverso, pezzi Staunton più piccoli, mano simulata e braccio. Il classificatore conserva come riferimenti i soli esempi di calibrazione della posizione iniziale. Le partizioni generate non partecipano alla sua taratura. Per un futuro addestramento, acquisire gruppi disgiunti anche per scacchiera, geometria e sessione di ripresa.

## Fotografie dell'utilizzatore

Conservare immagini e indice JSON localmente. Ogni voce contiene `image` (nome relativo), `fen` (posizione nota) e `scene` (sessione di ripresa). Eseguire `python -m scripts.vision_campaign --photos .local/foto/indice.json --out .local/dataset-040`. Lo script valida il formato e scrive `foto-locali.json`. Confrontare le annotazioni con la scena reale prima di usarle per valutare un modello.

## Dati per la visione neurale 0.4.2

Il dataset di Pablo Tomas Campos pubblicato su Zenodo contiene 3.200 ritagli fotografici, 2.368 nello split di addestramento e 832 nello split dell'autore tenuto fuori dall'addestramento. Le fotografie coprono quattro set fisici. L'API Zenodo dichiara la licenza CC BY 4.0 e l'archivio è stato verificato con il checksum pubblico `4583133a23383c05c982dd4ddd549068`. [Dataset e attribuzione](https://doi.org/10.5281/zenodo.6656212)

La ricetta `scripts/train_square_vision.py` aggiunge ritagli sintetici etichettati da pose e tabelloni generati localmente. Le pose di validazione e il relativo seme sono separati da quelli di addestramento. Le immagini della webcam dell'utilizzatore sono riservate alle verifiche locali.

La prova ChessReD2K usa 21 foto prese dalle tre partite 0, 33 e 76 del test ufficiale con annotazioni degli angoli. Per ogni partita sono stati scelti il primo, il secondo, il terzo, quello al primo quarto, quello a metà, il successivo e l'ultimo fotogramma. `python -m scripts.prepare_chessred_evaluation` controlla il checksum delle annotazioni, estrae soltanto gli intervalli ZIP necessari e salva foto ridotte a 1024 px e un manifesto con FEN, vertici e SHA-256 delle foto originali. L'archivio della prova è rimasto locale. Athanasios Masouris, CC BY-NC-SA 4.0. [Edizione e annotazioni dell'autore](https://github.com/tmasouris/end-to-end-chess-recognition/blob/main/cfg/chessred.yaml) · [Pubblicazione](https://doi.org/10.4121/99b5c721-280b-450b-b058-b2900b69a90f.v2)

Per ChessQ Test sono state usate le 20 immagini del gruppo `other` della revisione `fdb06373df85b5f18625a70504c461af98979629`, verificate con lo SHA-256 di ogni PNG. La distinzione dei set si basa sulle annotazioni di Joël Seytre. Il dataset ha licenza CC BY-NC 4.0 e le immagini sono rimaste locali. [Dataset e metadata dell'autore](https://huggingface.co/datasets/joelseytre/chessq-test/tree/fdb06373df85b5f18625a70504c461af98979629)

Il replay reale usa la dimostrazione di Sam Gardner dal commit `9517ce421f3896ef3e922ee2bc10f306ba32a761` del repository AGPL. La prova conserva il blob, il ritaglio e le finestre delle mosse in `.local/public-evaluation/recordings`. Il riproduttore è `python -m scripts.verify_recorded_vision`. Il filmato e le copie dei fotogrammi restano locali. [Video e progetto](https://github.com/samegardner/chess-vision/blob/9517ce421f3896ef3e922ee2bc10f306ba32a761/README.md#demo)

Per il collaudo dello ZIP Windows è stato riutilizzato il campione ChessReD2K `G000_IMG052.png` dopo l'installazione, con i cinque lettori realmente presenti nella nuova cartella. Il campione è rimasto nell'area locale di verifica.

La seconda ripresa è l'esempio pubblicato da Rondinelli Morais nel commit `c47fd6c22dced3adc85d5875eb33642669dbffb2` del repository MIT, blob Git `f4671d2fabdd61193976269d6bb79c790ef53623`. Il filmato intero dura 60,67 secondi. Il manifesto conserva i vertici e le prime sei mosse legali annotate a mano. La prova usa solo i primi 20,5 secondi perché più avanti il dimostratore sposta due pezzi neri consecutivamente. Il filmato, il manifesto e le misure restano locali. [Ripresa e procedura dell'autore](https://github.com/rondinellimorais/chess_recognition/blob/c47fd6c22dced3adc85d5875eb33642669dbffb2/README.md#5-board-mapping)

Il corpus cronologico Butler usa le foto e i file delle mosse del commit `9fdee85ffeab071b3e871f90a6b3f6aa3c4f74bb`. Per ciascuna delle cinque partite si verifica la sequenza legale e la corrispondenza tra il numero di foto e il numero di semimosse. Le coppie sono ordinate per timestamp del file e orientate secondo le indicazioni dell'autore. Sono stati verificati 415 blob Git. Il riproduttore è `python -m scripts.verify_photo_games`. [Sorgente dei file](https://github.com/OliverButlerSU/Realtime-Chess-Digitizer/tree/9fdee85ffeab071b3e871f90a6b3f6aa3c4f74bb) · [Scheda CC0](https://www.kaggle.com/datasets/oliverbutlersu/chess-pieces-and-board-recognition)

