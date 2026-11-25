# Calibrazione della ripresa

Il simulatore genera immagini BGR di 512 × 512 pixel. L'osservatore classifica ciascuna casella come vuota, bianca o nera. Il tipo di pezzo deriva dalla storia legale della partita. Per esempio, dopo a7–a8 l'operatore deve scegliere la promozione. Due pezzi dello stesso colore scambiati tra loro mantengono la stessa osservazione: occorre controllare visivamente la disposizione iniziale e il pezzo originale recuperato.

## Creare un profilo

1. Fissare una camera sopra il piano. Mantenere costanti risoluzione, fuoco, esposizione e illuminazione. Acquisire una foto a scacchiera vuota, con tutti e quattro i bordi dell'area giocabile visibili.
2. Usare `Calibration.detect(foto_vuota)` con a8 in alto a sinistra, h8 in alto a destra e colonne circa verticali. L'algoritmo cerca la griglia 7 × 7 degli incroci interni e stima un'omografia con tutti i punti. Verificare sempre l'orientamento: la sola griglia è simmetrica. Per altre rotazioni, forti prospettive o rilevamento fallito usare `Calibration.from_corners(foto, vertici)`. Selezionare i vertici esterni dell'area giocabile adiacenti ad a8, h8, h1 e a1, in quell'ordine.
3. Posizionare i pezzi nella disposizione iniziale e scattare una seconda foto dalla stessa camera. `ColorModel.fit(vuota, iniziale, chess.Board().piece_map(), calibrazione)` apprende il fondo di ogni casella e due prototipi del colore dei pezzi nello spazio Lab. Entrambe le immagini devono essere classificate correttamente. È possibile usare una posizione campione nota diversa passando la mappa corrispondente.
4. Conservare il profilo con `save_profile(percorso, calibrazione, modello)`. `load_profile(percorso)` restituisce la coppia utilizzabile per `observe(fotogramma, calibrazione, modello)`. Ripetere dopo spostamenti o variazioni d'illuminazione. `calibrazione.rectify(fotogramma)` mostra l'orientamento canonico.
5. La misura usa il centro, la frazione di primo piano e gli angoli di ogni casella. Per le riprese di banco verificare tutte le altezze e i pezzi nei 64 punti. `background_tolerance` e `piece_tolerance` sono distanze euclidee sul Lab OpenCV a 8 bit. Le condizioni del banco e il contrasto cromatico determinano se il metodo è applicabile. Mani, ombre, pezzi decentrati e cambiamenti di esposizione possono generare errori.

## Acquisizione e deduzione

`SyntheticCamera` e `VideoCamera` espongono `read()` e `close()`. I file video locali si aprono con `VideoCamera.from_file(percorso)`; la webcam richiede `VideoCamera.from_device(indice, authorized=True)` dopo consenso esplicito. Chiudere la sorgente in un blocco `finally`. Una sorgente esaurita o scollegata genera un errore.

`read_stable(sorgente, calibrazione, modello)` richiede tre osservazioni consecutive identiche su un massimo predefinito di dodici fotogrammi. Una casella incerta interrompe la sequenza. Su un singolo fotogramma usare `observe`; per un ciclo GUI non bloccante passare le osservazioni a `StableObserver.update` e chiamare `reset` dopo ogni errore o cambio sorgente.

`infer_move(posizione_precedente, osservazione)` confronta tutte le 64 caselle con ogni successore legale. Rifiuta immagini immutate o incompatibili. Quando più promozioni sono possibili restituisce un errore `AmbiguousMove` con le candidate. Ripetere passando `promotion=chess.KNIGHT` o il tipo effettivamente scelto. Il chiamante registra la mossa solo dopo la verifica.

Le prove automatiche usano tavole sintetiche, rumore deterministico, proiezioni prospettiche e video MJPEG. La precisione sulla scacchiera Dal Negro, con la webcam e l'illuminazione definitive, richiede campioni e collaudi sul banco.

La 0.2.0 mostra griglia rettificata, caselle colorate per occupazione e zone incerte, ultima mossa acquisita e quota delle caselle riconosciute. La luminanza è compensata fino a un offset Lab di 18 se almeno 48 caselle presentano evidenza di fondo coerente. La soglia di stabilità e il controllo delle mosse legali restano attivi.

Per il gioco con posizione iniziale nota, colore e occupazione bastano per ricostruire le mosse univoche. Una promozione richiede conferma. Il riconoscimento del tipo avrebbe valore nel recupero da una posizione sconosciuta o per rilevare uno scambio fra pezzi dello stesso colore. La valutazione fisica di quel caso richiede dati etichettati della tavola e delle condizioni reali.

## Riconoscere automaticamente più turni

Nella scheda Visione caricare il profilo e selezionare **Acquisisci automaticamente le mosse del Bianco**. Aprire un video locale oppure premere **Apri webcam…** e confermare indice e autorizzazione. La casella è disattivata all'avvio. Per avviare anche Stockfish dopo ogni mossa usare il controllo di risposta automatica nella scheda Partita.

1. Prima della mossa del Bianco, lasciare visibile la posizione corrente. Dopo tre osservazioni concordi con la partita, il pannello mostra «Posizione di partenza verificata».
2. Eseguire la mossa e liberare il campo. Tre osservazioni identiche e altri 0,75 secondi di stabilità consentono di valutare la nuova posizione. Un fotogramma incerto o un intervallo di oltre mezzo secondo tra due letture azzera la misura di stabilità. Una posizione compatibile con una sola mossa legale viene acquisita una volta.
3. Per una promozione, attendere l'avviso, premere **Acquisisci la posizione** e scegliere il pezzo nello scambio di conferma. Per riprese manuali togliere la spunta e usare lo stesso pulsante su un'osservazione stabile.
4. Durante il turno del Nero la sorgente rimane aperta. Al successivo turno del Bianco mostrare nuovamente la disposizione dopo la risposta del Nero, prima di eseguire la mossa seguente. Un filmato di prova deve lasciare il tempo alla simulazione di completare la risposta. La webcam osserva il piano di ripresa; il robot dell'applicazione continua a operare nel simulatore.

Per le mosse composte completare tutti gli spostamenti senza soste sulla configurazione intermedia. Ad esempio, nell'arrocco una torre spostata per prima può produrre una posizione compatibile con una normale mossa di torre. La classificazione cromatica segnala molte occlusioni ma può confondere un oggetto dalle dimensioni e dal colore simili al pezzo. Togliere la spunta per la conferma manuale quando il banco non consente osservazioni affidabili. Arresto, errore di sessione e fine partita terminano l'acquisizione automatica.

La scelta del pezzo in una promozione ottica richiede conferma manuale. Per il banco virtuale si verifica che l'inventario contenga un originale catturato corrispondente. Un fotogramma discordante interrompe la transazione e marca incerte le identità coinvolte. L'archivio confermato conserva le ubicazioni per il recupero. La regressione 0.3.0 usa foto e video di prova, con webcam e gestione delle mani da verificare sul banco.
