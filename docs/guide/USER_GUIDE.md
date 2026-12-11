# Guida utente · RoboChess AI

## Scacchiera 2D e 3D, animazioni · 0.4.9.dev2

- **Attivare la vista 3D:** apri **Partita locale** e premi **3D** nell'intestazione, a destra del titolo «Partita locale»
  (prima del menu della vista e di «Nuova partita»), oppure scegli **3D — Prospettica** in **Impostazioni → Grafica e
  animazioni → Visualizzazione**.
  **2D** torna alla vista classica. La scelta vale per tutte le scacchiere e resta salvata; la partita, gli orologi
  e il livello non cambiano.
- **Muovere:** clic sul pezzo e clic sulla destinazione, oppure trascina il pezzo. Da tastiera: clic o Tab sulla
  scacchiera, frecce per il cursore, Invio per scegliere, Backspace per annullare. Esc resta l'arresto software.
- **Animazioni:** in **Impostazioni → Grafica e animazioni** scegli la velocità (Disattivate, Rapide 100 ms,
  Normali 200 ms, Fluide 350 ms, Personalizzate), la dissolvenza delle catture e il movimento ridotto; nella stessa
  pagina mosse legali, scacco, frecce, ombre e qualità 3D (Bassa, Media, Alta).
- Se il PC non riesce a disegnare la 3D, RoboChess torna alla 2D e lo segnala. [Grafica](../grafica/CHESSBOARD_GRAPHICS.md)
  · [Impostazioni](../grafica/GRAPHICS_SETTINGS.md)

## Nuova partita, modalità e livelli · 0.4.9.dev1

1. Apri **Partita locale** e premi **Nuova partita**.
2. In **Modalità di gioco** scegli **SENZA ROBOT** (scacchiera digitale: solo scacchi e Stockfish, nessun braccio)
   oppure **CON ROBOT** (simulazione 3D, con la configurazione del banco nell'elenco accanto).
3. In **Avversario** scegli il livello: ogni voce mostra il nome e l'Elo, per esempio «Intermedio — 1600 Elo».
   I tre livelli più facili (~800, ~1000, ~1200) sono indicativi e sperimentali; «Stockfish al massimo» non ha
   limiti; «Personalizzato» accetta un Elo da 800 a 3190 con il cursore o il campo numerico.
4. Scegli il colore (Bianco, Nero o Casuale), il tempo di gioco e, se vuoi, l'Allenatore AI.
5. Premi **Inizia partita**. Se giochi con il Nero, Stockfish muove per primo.

Durante la partita il pannello mostra motore e livello; **Livello…** cambia la difficoltà (la partita viene
registrata come «a difficoltà variabile»). Con il robot, **Continua senza robot** prosegue la stessa partita in
digitale. Le scelte vengono ricordate; una nuova installazione parte senza robot. Nelle **Statistiche** la tabella
«Contro Stockfish per livello» riporta vittorie, patte e sconfitte per livello e per colore: l'Elo indicato è
quello dell'avversario, non il tuo rating. [Modalità](../gioco/GAME_MODE_SELECTION.md) ·
[Difficoltà](../gioco/ENGINE_DIFFICULTY.md) · [Limiti dell'Elo](../gioco/ELO_LIMITATIONS.md)

## UI & UX Edition · 0.4.7.post1

La **Dashboard** è la pagina iniziale delle nuove installazioni. Cerca **Partita locale** o **Gioca online** nel menu laterale. Apri **Impostazioni → Aspetto** per il tema dell’app e **Impostazioni → Scacchiera** per colori e coordinate. Premi **F11** durante una partita per attivare Concentrazione. [Menu, comandi e schermate](../ui/INTERFACCIA.md)

## Teach & Playback, calibrazione guidata e diagnostica robot

Questi tre pannelli lavorano solo sul banco virtuale e sul RoArm emulato. Le pose e i profili non sono misure del robot fisico. Dal menu **Robotica** scegli Desktop, Full 3D Printed o Hybrid in **Hardware**. Qt e **Vista web locale** condividono la stessa sessione.

- **Teach & Playback.** Apri **Apprendimento manuale del robot**, scegli una casella, un deposito, **Home** o **Parcheggio** e la fase (**Avvicinamento**, **Presa**, **Sollevamento**, **Rilascio**). Muovi il braccio con gli incrementi cartesiani o articolari e premi **Registra**. **Anteprima** verifica il percorso a braccio fermo, **Riproduci** lo esegue nel simulatore e **Arresta** lo interrompe. **Salva**, **Carica**, **Esporta** e **Importa** gestiscono il profilo JSON in `.local/teach/`. [Guida](../common/TEACH_PLAYBACK.md)
- **Calibrazione guidata.** Da **Hardware → Calibrazione guidata intelligente** premi **Inizia calibrazione**, porta la punta sui riferimenti a1, h1, a8, h8, d4 ed e5 e premi **Registra** per ciascuno. **Stima piano e griglia** calcola i centri delle 64 caselle e rifiuta residui oltre 2 mm. **Verifica percorso** e **Correggi** controllano o rettificano una casella. **Salva progresso**, **Riprendi da disco**, **Salva profilo** ed **Esporta JSON** conservano il lavoro in `.local/calibration/`. [Guida](../common/GUIDED_CALIBRATION.md)
- **Connessione e diagnostica robot.** Seleziona **Emulatore locale**, premi **Collega** e **Leggi feedback**. **Scenario emulato** simula ritardo, timeout, risposta incompleta o perdita del collegamento. **Rileva porte COM** elenca le porte senza aprirle: il collegamento USB reale resta disabilitato e richiede un'autorizzazione esplicita e un collaudo supervisionato. [Guida](../common/ROBOT_DIAGNOSTICS.md)

## Assistente vocale italiano · 0.4.5

Apri **Assistente vocale**, attiva l’assistente e premi **Prova voce**. **Allenatore AI** apre il pannello dei suggerimenti e delle spiegazioni. Con Vosk puoi chiedere un indizio, ripetere una mossa e ottenere una valutazione con **Premi per parlare**. [Configurazione e comandi](../common/ITALIAN_VOICE_ASSISTANT.md)

## Smart Chess Assistant · 0.4.4

Premi **Allenatore** e spunta **Attiva allenatore**. Parti da un indizio generale o scegli la mossa completa con le relative varianti. **Analisi libera** accetta una FEN e **Revisione partita** usa la cronologia della partita corrente o aperta con **Apri…**. [Guida all’allenatore](../common/SMART_CHESS_ASSISTANT.md)

## Anteprima robotica 0.4.3

Nel Simulatore 3D una linea puntinata indica la rotta originale quando la variante cambia i waypoint. La rotta scelta conserva il tratto tratteggiato. Dopo un arresto, **Riprova la mossa interrotta…** richiede conferma, ricostruisce la scena simulata confermata e ripete il preflight. **Salva** conserva la partita confermata e registra separatamente lo stato parziale. Da **Diagnostica** si può esportare lo stesso rilievo per il replay offline.

1. Disponi i 32 pezzi nella posizione iniziale e apri **Visione AI**.
2. Premi **Attiva webcam** dopo aver scelto il dispositivo dal menu **Webcam**. Lascia visibili i quattro angoli. Le nuove installazioni partono con **ChessQ Lite V6 · Default**.
3. Attendi **Scacchiera riconosciuta · Pronto per giocare**. Premi **Gioca**, scegli colore, difficoltà di Stockfish, tempo e conferma delle mosse.
4. Muovi un pezzo e togli la mano. Aspetta che la mossa venga confermata prima di eseguire a mano la risposta di Stockfish. Il programma verifica anche quella. [Partita fisica](../robotica/PHYSICAL_CHESS_MODE.md) · [Webcam e calibrazione](../visione/LIVE_CAMERA_SETUP.md)

**Avvio.** Da Windows eseguire `Avvia RoboChess.cmd`. La pagina iniziale segue **Impostazioni → Generale → Scheda all’avvio**. In Impostazioni si possono modificare motore, tempo di calcolo, abilità, tema e cartella. **Salva preferenze** memorizza le scelte localmente. Connessione robotica fisica disabilitata.

**Partita.** Per cambiare colore o attivare computer contro computer scegliere la modalità in Impostazioni e avviare una nuova partita. L’orologio è opzionale. Selezionare una casella evidenziata o digitare una mossa SAN/UCI. Stockfish risponde automaticamente quando abilitato. La scacchiera mostra ultima mossa, scacco e catture. **Apri** e **Salva** usano JSON. Per scambiare la partita usare **Esporta PGN**. L’orologio si ferma durante la riproduzione robotica. In computer contro computer può essere utile disattivare la risposta automatica e far calcolare una mossa alla volta.

**Simulatore 3D.** Trascinare col tasto sinistro per orbitare, col destro o centrale per spostare la vista. La rotella regola lo zoom. I pulsanti richiamano prospettiva, vista dall’alto, laterale o posizione iniziale. Abilitare assi, spazio di lavoro, piano e traccia. Le coordinate live provengono dalla cinematica. Impostare gli angoli e premere **Esegui movimento articolare** per validarli. Aprire o chiudere la pinza con i pulsanti dedicati. **Home** torna sopra a1 con pinza aperta. **Pausa** ferma il tempo della simulazione. **Un passo** avanza una fase. **Arresta** o Esc blocca il ciclo e conserva l’ultimo stato osservato. Per riallineare usare **Ripristina scena confermata**.

**Calibrazione.** Aprire **Calibra tre centri** e inserire XYZ di a1, h1 e a8. Il calcolo verifica scale e orientamento e mostra i 64 centri. Salvare il profilo hardware per ripetere la prova. L’altezza di gioco, lo spessore, i diametri e le quote di presa si impostano nella scheda Hardware.

**Compatibilità.** Scegliere un profilo A, B o una misura di riferimento. Modificare i parametri e premere **Analizza 64 caselle** oppure **Ottimizza postazione**. Selezionare una cella per aprire pose, quota, sensibilità, collisioni e traiettoria. Verde indica sequenza completa con margini secondo il modello. Giallo indica margine ridotto. Rosso indica esito negativo. Grigio indica verifica assente o parziale. **Mostra nel simulatore** apre una scena dedicata al profilo analizzato. **Esporta risultato** conserva l’evidenza JSON. **Applica alla partita** cambia il banco soltanto dopo la validazione del profilo.

**Visione.** Caricare una foto della tavola vuota, calibrare gli angoli in ordine a8, h8, h1, a1 e apprendere dalla disposizione iniziale. Salvare il profilo ottico. Caricare foto o video e osservare griglia, caselle occupate e caselle ambigue. Per un flusso continuo abilitare l’acquisizione automatica del giocatore. Confermare manualmente le promozioni. L’anteprima da webcam fisica richiede scelta esplicita dell’indice e consenso. [Guida a OpenCV](../VISION.md)

**Diagnostica e banco reale.** La scheda Diagnostica raggruppa eventi, avvisi ed errori, con filtro ed esportazione. L’uso fisico richiede la procedura supervisionata. [Collaudo futuro](../robotica/HARDWARE_SETUP.md) · [Rapporto di acquisto](../robotica/HARDWARE_COMPATIBILITY.md)

**Inventario.** I due vassoi partono vuoti e ricevono le catture e i pedoni ritirati. L'elenco mostra identità, colore, tipo, stato, posizione e dimensioni di tutti i 32 pezzi. La scheda Partita elenca i pezzi recuperabili per promozione. Una promozione fisica richiede un originale catturato dello stesso colore e tipo e un percorso valido. La finestra di scelta indica eventuali tipi assenti. Se un'operazione si blocca, **Continua solo in digitale** conserva le mosse confermate. Durante il gioco digitale la scacchiera segue le regole ordinarie, anche quando servono più pezzi dello stesso tipo. Il salvataggio conserva la modalità e, per la simulazione fisica confermata, la posizione di ogni originale.

**Analisi dei depositi.** I posti C0–C29 sono condivisi tra i colori. Cliccare sui posti dopo l'analisi per leggere esito di rilascio e recupero per ciascun livello di occupazione. L’ottimizzazione usa le sentinelle per scegliere il candidato. Il confronto grafico riassume poi le prove integrali del montaggio iniziale e della variante.

## Visione AI, calibrazione e diagnostica

- **Impostazioni** conserva il dispositivo e i parametri della webcam. **Ripristina impostazioni predefinite** riporta il modello a ChessQ Lite V6 e la conferma su Automatico.
- **Calibrazione** ospita rettifica, orientamento, geometria e strumenti per Visione classica. Usala se la ricerca automatica resta incerta. [Guida webcam](../visione/LIVE_CAMERA_SETUP.md)
- **Diagnostica** ospita riconoscimento libero, foto, video e sequenze, acquisizione, FEN, frequenze, dettagli d’inferenza e rapporti.
- **Simulatore 3D** ospita impostazioni della camera virtuale e ciclo ottico. Il simulatore e la partita digitale sono disponibili anche a webcam spenta.
- Per la distribuzione Windows, estrai lo ZIP e apri **Avvia RoboChess.cmd**. L’installazione iniziale scarica i componenti verificati. La webcam si apre quando premi il relativo pulsante. [Installazione](../../README.md)

In **Visione AI**, il menu **Qualità di analisi** offre **Default**, **Rapida** e **Prudente**. Rapida riduce l’attesa minima, Prudente richiede più osservazioni stabili. L’attesa effettiva dipende dalla webcam e dalla durata dell’inferenza. [Profili](../visione/PERFORMANCE_PROFILES.md) · [Misure](../visione/PERFORMANCE_BENCHMARK.md)
