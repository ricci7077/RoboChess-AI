# Guida utente · RoboChess AI 0.4.1

Per giocare con pezzi veri, apri **Visione AI** e attiva la webcam. In **Calibrazione webcam** conferma gli angoli, acquisisci la tavola vuota e apprendi i 32 pezzi. In **Live Chess Vision** avvia la partita fisica e scegli il colore. Usa le caselle evidenziate e le istruzioni per replicare le risposte di Stockfish. [Configurazione e collaudo](LIVE_CAMERA_SETUP.md) · [Regole della modalità fisica](PHYSICAL_CHESS_MODE.md)

**Avvio.** Da Windows eseguire `Avvia RoboChess.cmd`. La GUI iniziale si apre in Partita. In Impostazioni si possono modificare motore, tempo di calcolo, abilità, tema, cartella e scheda di avvio. **Salva preferenze** memorizza le scelte localmente. Connessione robotica fisica disabilitata.

**Partita.** Per cambiare colore o attivare computer contro computer scegliere la modalità in Impostazioni e avviare una nuova partita. L’orologio è opzionale. Selezionare una casella evidenziata o digitare una mossa SAN/UCI. Stockfish risponde automaticamente quando abilitato. La scacchiera mostra ultima mossa, scacco e catture. **Apri** e **Salva** usano JSON. Per scambiare la partita usare **Esporta PGN**. L’orologio si ferma durante la riproduzione robotica. In computer contro computer può essere utile disattivare la risposta automatica e far calcolare una mossa alla volta.

**Simulatore 3D.** Trascinare col tasto sinistro per orbitare, col destro o centrale per spostare la vista. La rotella regola lo zoom. I pulsanti richiamano prospettiva, vista dall’alto, laterale o posizione iniziale. Abilitare assi, spazio di lavoro, piano e traccia. Le coordinate live provengono dalla cinematica. Impostare gli angoli e premere **Esegui movimento articolare** per validarli. Aprire o chiudere la pinza con i pulsanti dedicati. **Home** torna sopra a1 con pinza aperta. **Pausa** ferma il tempo della simulazione. **Un passo** avanza una fase. **Arresta** o Esc blocca il ciclo e conserva l’ultimo stato osservato. Per riallineare usare **Ripristina scena confermata**.

**Calibrazione.** Aprire **Calibra tre centri** e inserire XYZ di a1, h1 e a8. Il calcolo verifica scale e orientamento e mostra i 64 centri. Salvare il profilo hardware per ripetere la prova. L’altezza di gioco, lo spessore, i diametri e le quote di presa si impostano nella scheda Hardware.

**Compatibilità.** Scegliere un profilo A, B o una misura di riferimento. Modificare i parametri e premere **Analizza 64 caselle** oppure **Ottimizza postazione**. Selezionare una cella per aprire pose, quota, sensibilità, collisioni e traiettoria. Verde indica sequenza completa con margini secondo il modello. Giallo indica margine ridotto. Rosso indica esito negativo. Grigio indica verifica assente o parziale. **Mostra nel simulatore** apre una scena dedicata al profilo analizzato. **Esporta risultato** conserva l’evidenza JSON. **Applica alla partita** cambia il banco soltanto dopo la validazione del profilo.

**Visione.** Caricare una foto della tavola vuota, calibrare gli angoli in ordine a8, h8, h1, a1 e apprendere dalla disposizione iniziale. Salvare il profilo ottico. Caricare foto o video e osservare griglia, caselle occupate e caselle ambigue. Per un flusso continuo abilitare l’acquisizione automatica del giocatore. Confermare manualmente le promozioni. L’anteprima da webcam fisica richiede scelta esplicita dell’indice e consenso. [Guida a OpenCV](docs/VISION.md)

**Diagnostica e banco reale.** La scheda Diagnostica raggruppa eventi, avvisi ed errori, con filtro ed esportazione. L’uso fisico richiede la procedura supervisionata. [Collaudo futuro](HARDWARE_SETUP.md) · [Rapporto di acquisto](HARDWARE_COMPATIBILITY.md)

**Inventario.** I due vassoi partono vuoti e ricevono le catture e i pedoni ritirati. L'elenco mostra identità, colore, tipo, stato, posizione e dimensioni di tutti i 32 pezzi. La scheda Partita elenca i pezzi recuperabili per promozione. Una promozione fisica richiede un originale catturato dello stesso colore e tipo e un percorso valido. La finestra di scelta indica eventuali tipi assenti. Se un'operazione si blocca, **Continua solo in digitale** conserva le mosse confermate. Durante il gioco digitale la scacchiera segue le regole ordinarie, anche quando servono più pezzi dello stesso tipo. Il salvataggio conserva la modalità e, per la simulazione fisica confermata, la posizione di ogni originale.

**Analisi dei depositi.** I posti C0–C29 sono condivisi tra i colori. Cliccare sui posti dopo l'analisi per leggere esito di rilascio e recupero per ciascun livello di occupazione. Il confronto grafico riassume le prove sentinella del montaggio iniziale e di quello proposto. Avviare l'analisi integrale sul profilo selezionato per ottenere le mappe definitive del modello.

## Foto, video e simulazione nella scheda Visione AI

- In Visione AI scegli riconoscimento automatico, conferma delle mosse incerte o conferma di ogni mossa. Avvia il ciclo virtuale. Attendi posizione iniziale e 32 identità verificate. Gioca da Partita. La scena mostrata in Visione AI comprende immagine originale, rettifica, fonti di incertezza e ultima mossa. Clicca su una casella per leggerne stato, colore, tipo disponibile e indice.
- Per un nuovo profilo da foto, carica la tavola vuota, verifica a8 o ruota il risultato, seleziona manualmente gli angoli se necessario. Acquisisci la posizione iniziale con lo stesso ritaglio e la stessa luce. Salva il profilo e provalo con foto o sequenze. In Impostazioni sorgente si possono regolare area, rotazione, esposizione se supportata e durata di stabilizzazione. La webcam richiede conferma ogni volta che viene aperta.
- Se una mossa è ambigua o promuove, controlla tipo e colore del pezzo e usa **Conferma proposta**. Se il tipo originale è indisponibile, leggi l'errore e scegli esplicitamente se continuare in digitale. L'inventario virtuale mostra solo i 32 originali.
- Per arrestare premi **Arresta** o Esc. In presenza di incoerenza, leggi caselle e posti segnalati. Ripristina dal Simulatore 3D confermando il ritorno all'ultimo stato valido. La Diagnostica esporta anche gli eventi del ciclo. [Architettura](VISION_ARCHITECTURE.md) · [Limiti](KNOWN_LIMITATIONS.md)
## Anteprima della visione neurale 0.4.2

Se usi lo ZIP Windows, estrai tutti i file e apri **Avvia RoboChess.cmd**. La preparazione avviene al primo avvio. Quando si apre la finestra, vai in **Visione AI** e scegli **Apri webcam…**. La conferma ibrida è già attiva per le nuove installazioni portatili. [Dettagli dell'installazione](README.md)

In **Visione AI → Live Chess Vision**, scegli un modello nel selettore del riconoscimento libero. Apri la webcam con il consenso o carica una sorgente di prova. Conferma l'orientamento della griglia quando richiesto. Puoi osservare pezzi disposti liberamente sulla tavola. Il riquadro sull'immagine originale, quando il detector lo fornisce, mostra casella, tipo, colore e punteggio.

Scegli **ChessCam MobileNetV4 v2** per una lettura più rapida da una webcam già calibrata. Scegli **ChessQ Lite V6** per la lettura più accurata nelle prove su foto diverse. L'anteprima locale contiene già i pesi verificati. Le preferenze di visione e l'indice della videocamera vengono salvati alla chiusura normale dell'app.

Scegli **ChessCam LeYOLO** e attiva **Riquadri e punteggi neurali** per vedere i pezzi rilevati con nome, colore, casella e punteggio nell'immagine originale. In modalità **Segui scacchiera**, il programma usa LeYOLO come seconda lettura quando i pesi sono disponibili e **Conferma ibrida delle mosse** è attiva.

Per la partita fisica, torna a **Visione classica**, attiva **Conferma ibrida delle mosse** e inquadra la posizione iniziale. La modalità assistita usa Stockfish localmente e verifica le repliche eseguite a mano. La rete aiuta a esaminare le caselle incerte. Continua ad aspettare la conferma visibile prima di muovere di nuovo. Guarda [le limitazioni dell'anteprima](KNOWN_LIMITATIONS.md).

Con l'opzione ibrida attiva, l'anteprima può partire dai 32 pezzi già schierati anche quando la calibrazione cromatica fallisce. Attendi **Posizione stabile** prima della prima mossa. Durante la partita, se la lettura si ferma con **Campo coperto**, libera la scacchiera e aspetta la conferma.

Per seguire entrambi i colori, lascia i 32 pezzi schierati, apri la webcam in una partita nuova e attendi **Posizione stabile** con **32 pezzi · 0 incerte**. L'anteprima verifica lo schieramento all'apertura. Se la webcam è già attiva, usa **Usa la posizione iniziale** in **Calibrazione webcam**. Dopo ogni mossa attendi la conferma prima di spostare il pezzo successivo.

Con **Conferma ibrida delle mosse** e modalità **Automatico**, **Segui scacchiera** può recuperare due mosse ravvicinate verso caselle libere. Il registro segnala il recupero e la scacchiera digitale avanza di due semimosse quando entrambi gli spostamenti risultano chiari.

