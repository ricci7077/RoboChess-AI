# Prima calibrazione della webcam

## Avviare con i pezzi già schierati

1. Disponi tutti i 32 pezzi nella posizione iniziale standard. Inquadra l'intera area di gioco e lascia visibile il legno intorno ai pezzi.
2. In **Visione AI** premi **Apri webcam…** e conferma. Con una partita nuova l'app cerca la griglia e la posizione iniziale. Se la webcam è già aperta, premi **Usa la posizione iniziale** in **Calibrazione webcam**.
3. Attendi **Segui scacchiera · Muove il Bianco**. Muovi un pezzo alla volta, togli la mano e aspetta che la mossa compaia nella scheda **Partita**. Il programma segue entrambi i colori. Una mossa ambigua o una promozione richiede conferma.

Se la posizione resta da verificare, rendi visibili le caselle parzialmente coperte o usa la procedura guidata con la tavola vuota.

## Inquadrare la scacchiera

1. Fissa la webcam sopra il centro, con la lente quasi perpendicolare al piano. Lascia visibili i quattro angoli dell'area di gioco, tutti i bordi e un po' di sfondo. Per la calibrazione guidata, togli i pezzi. Usa una luce diffusa e cerca di evitare riflessi, ombre nette e movimenti del supporto.
2. Avvia RoboChess AI e seleziona **Visione AI → Calibrazione webcam**. Scegli l'indice, oppure premi **Cerca videocamere…** e autorizza la ricerca negli indici 0–5. La ricerca apre e richiude i dispositivi per sapere quali sono disponibili. L'opzione indice manuale permette di selezionarne un altro.
3. Premi **Apri webcam…** e conferma. In **Impostazioni webcam…** puoi provare 1280 × 720 oppure 1920 × 1080 a 30 FPS, rotazione, ritaglio, luminosità, esposizione e fuoco manuale. Dopo il cambio riapri la webcam. I numeri dell'anteprima provengono dai fotogrammi ricevuti. La frequenza di analisi è distinta.
4. Se l'apertura fallisce, chiudi i programmi che usano la webcam. In Windows apri **Impostazioni → Privacy e sicurezza → Fotocamera** e controlla l'accesso per le app desktop. Prova un indice diverso per la webcam USB o seleziona **DirectShow** oppure **Media Foundation** in Impostazioni webcam. [Guida Microsoft](https://support.microsoft.com/en-us/windows/privacy/manage-app-permissions-for-a-camera-in-windows)

## Calibrare e apprendere

1. Tieni la ripresa ferma e attendi i bordi evidenziati. **Calibra automaticamente** riavvia la ricerca. Se serve, usa **Calibra manualmente** e clicca sulla foto fermata i vertici esterni dell'area 8×8, in ordine **a8, h8, h1, a1**. Usa l'angolo dell'area giocabile ed escludi le cornici decorative.
2. Con **Orienta la scacchiera…** indica dov'è a8 nel quadrilatero mostrato. La traversa 1 è quella dei bianchi e h1 è chiara. Gli angoli manuali già in ordine possono stabilire direttamente l'orientamento. Controlla la rettifica e le coordinate.
3. Con la tavola completamente vuota premi **Acquisisci tavola vuota**. Disponi i 32 pezzi nelle caselle di partenza in base all'orientamento e premi **Apprendi i pezzi**. Controlla l'esito sulle 64 caselle. Se una casella risulta incerta, libera l'inquadratura, migliora luce o fuoco e ripeti la fase. Usa **Salva profilo…** per un file distinto per ogni combinazione scacchiera e videocamera.
4. All'avvio il programma ricarica l'ultimo profilo dal percorso locale. Per usare una configurazione diversa premi **Carica profilo…**. Se la camera o la tavola si sposta, riporta il quadrilatero nel riferimento oppure ricalibra. Durante una partita usa **Risincronizza** e mostra la posizione confermata.
5. Per affinare un tipo, in **Aggiungi foto pezzo…** usa il fotogramma corrente o una foto di prova locale con lo stesso dispositivo, inquadratura e orientamento. Inquadra il pezzo su una casella nota e specifica casella, colore e tipo. Verifica il campione con **Riconoscimento libero** in **Live Chess Vision** e risalva il profilo. Evita di riprendere persone o oggetti personali.

## Collaudo da eseguire sul proprio set

- A webcam autorizzata, verifica anteprima continua per un minuto, risoluzione effettiva e frequenze. Ripeti la prova cambiando backend se l'immagine si blocca o la risoluzione è diversa.
- Prova la scacchiera vuota, i 32 pezzi iniziali, una mossa, una cattura e una mano davanti alla scacchiera. La conferma rimane sospesa con tavola coperta. Togli la mano e attendi l'indicazione di stabilità.
- Esegui intenzionalmente una risposta di Stockfish diversa e controlla che la scheda Partita conservi la posizione confermata. Ripristina o esegui la risposta indicata. Arresta e riapri la sorgente con una partita in corso, quindi risincronizza.
- Registra modello, backend, risoluzione, frequenze e caselle problematiche. Ripeti con luce diversa prima di attivare la conferma automatica. Salva eventuali immagini di prova in una cartella locale, fuori dal controllo versione.

I fotogrammi sono elaborati sul PC. Foto di prova, esportazioni e profili vengono salvati mediante azioni esplicite. [Prima partita](PHYSICAL_CHESS_MODE.md) · [Risultati offline](VISION_TEST_REPORT.md)
