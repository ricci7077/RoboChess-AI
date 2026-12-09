# Webcam e calibrazione di Visione AI

1. In **Visione AI** scegli il dispositivo dal menu **Webcam** e premi **Attiva webcam**. Usa **Cerca videocamere…** per aggiornare l’elenco. Inquadra tutta l’area di gioco con i 32 pezzi schierati e lascia visibile un margine intorno ai quattro angoli.
2. Attendi **Scacchiera riconosciuta · Pronto per giocare**. Premi **Gioca** per avviare la partita assistita.
3. Per cambiare webcam o regolare risoluzione, frequenza, esposizione, luminosità o fuoco, apri **Impostazioni**. Dopo il cambio riattiva la webcam. La ricerca dispositivi richiede conferma e prova gli indici 0–5. In Windows sono disponibili DirectShow e Media Foundation.

## Recupero della calibrazione

Tieni ferma la ripresa e riduci riflessi e ombre nette. In **Calibrazione** puoi riavviare la ricerca della griglia oppure selezionare sulla foto i quattro vertici dell’area 8×8, nell’ordine **a8, h8, h1, a1**. La traversa 1 è dal lato dei bianchi e h1 deve essere chiara. Usa **Orienta la scacchiera…** per correggere la rotazione. Il profilo geometrico conserva angoli, orientamento, risoluzione e sorgente.

Gli strumenti di apprendimento per **Visione classica** compaiono quando selezioni quel modello. Consentono di acquisire la tavola vuota, apprendere campioni e salvare o ricaricare il profilo ottico. La partita con ChessQ non richiede quell’apprendimento.

Se la webcam si sposta durante una partita, verifica la calibrazione e usa **Risincronizza** mentre la posizione confermata è sulla tavola.

## Collaudo da eseguire sul proprio set

- A webcam autorizzata, verifica anteprima continua per un minuto, risoluzione effettiva e frequenze. Ripeti la prova cambiando backend se l'immagine si blocca o la risoluzione è diversa.
- Prova la scacchiera vuota, i 32 pezzi iniziali, una mossa, una cattura e una mano davanti alla scacchiera. La conferma rimane sospesa con tavola coperta. Togli la mano e attendi l'indicazione di stabilità.
- Esegui intenzionalmente una risposta di Stockfish diversa e controlla che la scheda Partita conservi la posizione confermata. Ripristina o esegui la risposta indicata. Arresta e riapri la sorgente con una partita in corso, quindi risincronizza.
- Registra modello, backend, risoluzione, frequenze e caselle problematiche. Ripeti con luce diversa prima di attivare la conferma automatica. Salva eventuali immagini di prova in una cartella locale, fuori dal controllo versione.

I fotogrammi sono elaborati sul PC. Foto di prova, esportazioni e profili vengono salvati mediante azioni esplicite. [Prima partita](../robotica/PHYSICAL_CHESS_MODE.md) · [Risultati offline](VISION_TEST_REPORT.md)
