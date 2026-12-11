# Cronologia

## Advanced Graphics & Animations · 0.4.9.dev2 (TASK-010)

- Due visualizzazioni della stessa partita: **2D — Classica** (predefinita) e **3D — Prospettica**, con il
  selettore **2D / 3D** nell'intestazione della partita locale e in **Impostazioni → Grafica e animazioni**. La
  scelta vale per tutte le scacchiere (partita, online, Allenatore, archivio, analisi, banco fisico) e non modifica
  partita, orologi, livello, motore o stato online. [Grafica](docs/grafica/CHESSBOARD_GRAPHICS.md)
- **Vista 3D** con inquadratura fissa a 52°, frontale e simmetrica, adattata alla finestra; scacchiera con spessore,
  cornice e coordinate, venatura procedurale, luce morbida e ombre; pezzi Staunton procedurali originali (nessun
  modello di terzi); qualità Bassa/Media/Alta; selezione affidabile delle 64 caselle; ripiego automatico sul 2D.
  Nessun elemento o calcolo robotico. [Vista 3D](docs/grafica/CHESSBOARD_3D.md)
- **2D migliorata**: pezzi vettoriali originali nitidi a ogni DPI, pezzo trascinato che segue il puntatore,
  evidenziazioni con forme (punti, triangoli di cattura, angolo dell'ultima mossa, alone dello scacco), frecce con
  bordo, cursore da tastiera. Palette, dimensioni e coordinate invariate.
- **Animazioni** a tempo (QVariantAnimation) per mossa, cattura, arrocco, en passant, promozione e cavallo, anche
  all'indietro nell'analisi; velocità Disattivate/Rapide/Normali/Fluide/Personalizzate, movimento ridotto; solo
  mosse confermate, nessuna coda; durata ridotta nelle partite online veloci.
  [Animazioni](docs/grafica/PIECE_ANIMATIONS.md) · [Impostazioni](docs/grafica/GRAPHICS_SETTINGS.md)
- Tastiera sulla scacchiera: frecce, Invio/Spazio, Backspace (Esc resta l'arresto software). Fair Play applicato
  anche alle frecce di entrambe le visualizzazioni.
- Nuovi script `scripts/graphics_benchmark.py` (prima/dopo) e `scripts/capture_graphics.py` (impaginazione e
  schermate). [Architettura](docs/grafica/RENDERING_ARCHITECTURE.md) · [Benchmark](docs/grafica/GRAPHICS_BENCHMARK.md)
  · [Prove](docs/grafica/GRAPHICS_TEST_REPORT.md)

## Game Modes & Elo Difficulty · 0.4.9.dev1 (TASK-009)

- Nuova finestra **Nuova partita**: modalità **SENZA ROBOT** (scacchiera digitale o fisica assistita) e **CON
  ROBOT** (simulazione nelle configurazioni Desktop originale, Desktop Laterale 50 cm, Overhead Full 3D Printed,
  Overhead Hybrid), avversario, colore Bianco/Nero/Casuale, tempo (senza limite, 3, 5, 10, 15, 15+10, 30, 60,
  personalizzato con incremento Fischer), Allenatore facoltativo, riepilogo, «Inizia partita» e «Annulla».
  [Modalità](docs/gioco/GAME_MODE_SELECTION.md)
- **Livelli con Elo**: Primi passi ~800, Principiante ~1000, Principiante avanzato ~1200 (sperimentali e
  indicativi), Giocatore occasionale 1400, Intermedio 1600 (predefinito), Intermedio avanzato 1800, Esperto 2000,
  Avanzato 2200, Molto avanzato 2400, Maestro 2600, Grande maestro 2800, Super esperto 3190 (`UCI_LimitStrength` e
  `UCI_Elo`), Stockfish al massimo, Personalizzato con cursore e campo validati. Intervallo letto dal motore.
  [Difficoltà](docs/gioco/ENGINE_DIFFICULTY.md) · [Limiti dell'Elo](docs/gioco/ELO_LIMITATIONS.md)
- La partita digitale non costruisce simulatore, cinematica, pianificatore né collisioni; tutte le promozioni
  legali. Nuove installazioni senza robot; ultima scelta ricordata; modalità sempre visibile nell'intestazione.
- **Continua senza robot** dalla simulazione conservando posizione, cronologia e orologi; **Livello…** durante la
  partita con conferma (difficoltà variabile registrata).
- Archivio **schema 4** (livello, Elo obiettivo, tipo di forza, configurazione del banco; parametri di ricerca,
  seme e cambi in `extra.engine`) e statistiche «Contro Stockfish per livello» con Bianco e Nero.
- Allenatore e analisi impostano esplicitamente la forza piena; preferenze precedenti (`skill`, `digital`) lette
  senza inventare Elo. Nuovo script `scripts/capture_game_modes.py`; motore UCI simulato `tests/uci_double.py`.

## Advanced Game Analysis · 0.4.9.dev0 (TASK-008)

- Nuova pagina **Analisi partita** (Impara → Analisi partita): analisi completa delle partite archiviate con
  Stockfish 19, in locale. Profili Rapida (profondità 12, 0,25 s), Standard (16, 1 s), Approfondita (20, 3 s) e
  Personalizzata (profondità, tempo, nodi, MultiPV, thread, Hash); per ogni posizione sono registrati profondità,
  nodi, tempo e limite che ha fermato la ricerca. [Analisi completa](docs/analisi/ADVANCED_GAME_ANALYSIS.md)
- Classificazione RC-MOVE-2 con le soglie dell'Allenatore, mosse forzate e situazioni dei matti separate;
  **Precisione RoboChess** RCA-1 per colore e per l'utilizzatore, perdita media, copertura, fasi; momenti decisivi
  raggruppati e navigabili. [Classificazione](docs/analisi/MOVE_CLASSIFICATION.md) · [Precisione](docs/analisi/ACCURACY_METRIC.md)
- Spiegazioni in italiano con temi tattici solo se verificati (forchetta, inchiodatura, infilata, scacco di
  scoperta, pezzo indifeso, matto sulla traversa, promozione, perdita di materiale, minacce).
  [Spiegazioni](docs/analisi/TACTICAL_EXPLANATIONS.md)
- Barra e grafico della valutazione dal punto di vista del Bianco, frecce con legenda, tre migliori
  continuazioni con esploratore di varianti, navigazione per errori e momenti, riproduzione automatica.
- **Riprova la mossa** in una sessione separata con soluzione nascosta e tentativi facoltativamente salvati.
- Coda unica con pausa, ripresa, riordino e annullamento; un solo processo Stockfish dedicato che cede il motore
  alla partita locale; salvataggio progressivo, riuso della cache e ripresa dopo una chiusura imprevista.
- Archivio: colonna e filtro dello stato dell'analisi, «Analizza partita completa», «Apri analisi», «Analizza
  partite selezionate», «Elimina analisi…»; statistiche di precisione separate per profilo e formula; analisi
  automatica facoltativa delle partite concluse (disattivata per impostazione predefinita).
- Migrazione dell'archivio allo **schema 3** con backup automatico preventivo. [Database](docs/analisi/ANALYSIS_DATABASE.md)
- Esportazioni PGN annotato, HTML offline, CSV, JSON e PDF; voce «analysis»; vista web `/analisi` in sola lettura.
- Fair Play: durante le partite online contro persone pagina svuotata, coda sospesa, ricerca annullata, risultati
  tardivi scartati, voce, esportazioni e web bloccati.
- Nuovi script `scripts/analysis_benchmark.py` e `scripts/capture_analysis.py`. [Prove](docs/analisi/ANALYSIS_TEST_REPORT.md) · [Benchmark](docs/analisi/ANALYSIS_BENCHMARK.md)

## Game Archive & Player Statistics · 0.4.8.dev0 (TASK-007)

- Nuovo **archivio partite** SQLite locale in `.local/archive/` (schema versionato con migrazioni, WAL, indici,
  query parametrizzate): partite locali digitali, in simulazione e con scacchiera fisica, partite Lichess giocate in
  RoboChess, importazioni da Lichess, Chess.com, PGN e vecchi salvataggi JSON. [Archivio](docs/archivio/GAME_ARCHIVE.md) · [Schema](docs/archivio/DATABASE_SCHEMA.md)
- Salvataggio automatico delle partite locali (in corso, concluse, interrotte, recuperabili dopo una chiusura
  imprevista); partite online archiviate solo dopo la conclusione confermata dal server.
- Gruppo **Archivio** nella barra laterale: **Le mie partite** (elenco paginato, filtri combinabili, anteprima,
  riproduzione con autoplay, esportazione PGN, note, ripresa delle partite interrotte, eliminazione confermata),
  **Statistiche** (grafici Qt, aperture, rating per piattaforma e cadenza, Stockfish per livello),
  **Profili giocatori**, **Importa partite** con backup del database. Riepilogo dell'archivio nella Dashboard.
- Importazione Lichess pubblica (storico, periodo, ultime partite, aggiornamento incrementale riprendibile) e
  Chess.com PubAPI (archivi mensili in serie), annullabili, senza token e senza richieste parallele. [Importazione](docs/archivio/GAME_IMPORT.md)
- Riconoscimento dei duplicati per identificativo ufficiale, uid, posizione nel file e impronta; le reimportazioni
  non duplicano e non cancellano note, profilo o analisi.
- Aperture ECO dal dataset CC0 `lichess-org/chess-openings` (3 865 posizioni, versione fissata e verificata),
  classificazione per posizione con trasposizioni. [Statistiche](docs/archivio/PLAYER_STATISTICS.md)
- Analisi dell'Allenatore su partite archiviate conservate con posizione, motore e parametri; lettura vocale dei
  riepiloghi; vista web locale `/archivio` in sola lettura.
- Fair Play: durante le partite online contro persone archivio, statistiche, riproduzioni, esportazioni, voce
  «archivio» e pagina web sono bloccati; resta solo il salvataggio passivo.
- Backup manuali, automatici con conservazione, esportazione, verifica d'integrità e ripristino con copia di
  sicurezza. L'archivio personale è classificato come riservato dalla portabilità. [Backup](docs/archivio/DATABASE_BACKUP.md)
- Prestazioni con 10 000 partite: prima pagina sotto 1 ms, rapporto statistico circa 0,2 s (indice di copertura,
  migrazione 2), reimportazione di un file già archiviato in 0,1 s. [Prove](docs/archivio/ARCHIVE_TEST_REPORT.md)
- Design system: tabelle `QTableView` e campi data seguono il tema (nel tema scuro erano illeggibili).
- Nuovi script: `scripts/archive_synthetic.py` (dati sintetici), `scripts/archive_benchmark.py`,
  `scripts/capture_archive.py`, `scripts/eco_dataset.py`. Nuova sequenza delle versioni nella [roadmap](docs/progetto/ROADMAP.md).

## Code Quality & Performance Edition · 0.4.7.post2 (TASK-006)

- Nessuna nuova funzione. Audit completo del codice, delle prestazioni e della sicurezza sulla base `0.4.7.post1`. [Avanzamento e rapporti](docs/optimization/WORK_PROGRESS.md)
- Ricerca delle traiettorie più rapida (−31 / −40 % per Overhead e Hybrid, −4 / −13 % per Desktop e Laterale) con risultati identici bit per bit: prefiltro delle collisioni con i supporti senza NumPy per pochi elementi e prodotto vettoriale della cinematica senza `np.cross`. Le impronte delle traiettorie coincidono in tutti i casi sentinella delle quattro configurazioni (`scripts/plan_fingerprint.py`). [Modifiche](docs/optimization/REFACTORING_REPORT.md)
- Banco 3D disegnato più velocemente con pixel identici (−41 % per fotogramma, mosse simulate −26 / −28 %): le facce passano a `drawConvexPolygon` senza un `QPolygonF` ciascuna. [Confronto](docs/optimization/PERFORMANCE_COMPARISON.md)
- I salvataggi JSON non falliscono più quando Windows tiene aperto per un istante il file appena scritto (BUG-016).
- Rimosse le importazioni inutilizzate. Nuovi strumenti offline: `scripts/code_audit.py`, `scripts/perf_baseline.py`, `scripts/perf_report.py`, `scripts/plan_fingerprint.py`.
- Nuovi documenti: [CLAUDE.md](CLAUDE.md), [DEVELOPMENT_HANDOVER](docs/progetto/DEVELOPMENT_HANDOVER.md), [guida per lo sviluppo](docs/guide/DEVELOPER_GUIDE.md), [diagrammi dell'architettura](docs/architecture/README.md) con [decisioni](docs/architecture/decisions/README.md), rapporti in `docs/optimization/`.
- Segnalato BUG-017: il rapporto strutturale Overhead dipende dal numero di thread BLAS; la scelta resta all'utilizzatore.

## Anteprima 3D del banco nella partita (TASK-005)

- La **Partita locale** simulata mostra di nuovo il banco 3D accanto alla scacchiera, attivo per impostazione predefinita. Il selettore **Vista** offre **Classica**, **Digitale + Robot 3D** e **Robot 3D esteso**; la casella **Mostra anteprima del banco** passa tra Classica e anteprima. Vista e dimensioni dei pannelli sono salvate in `.local/settings.json`. [Guida](docs/ui/INTERFACCIA.md#anteprima-3d-del-banco)
- L’anteprima usa la stessa sessione e lo stesso simulatore del **Simulatore 3D**, senza un secondo pianificatore. Mostra braccio, pinza, pezzi, depositi, struttura, traiettoria, fase e posizione dell’utensile, con prese, catture e ritorno. Gli errori di pianificazione restano in evidenza e la mossa non viene registrata.
- Comandi del pannello: prospettiva, vista dall’alto, rotazione, zoom, ripristino della vista, pausa, arresto, **Ripeti ultimo** in replay virtuale, che non cambia la partita, espansione e apertura del Simulatore 3D. Il selettore delle quattro configurazioni è sincronizzato con Simulatore, Hardware e web locale ed è bloccato durante un movimento.
- In **Impostazioni → Generale** la nuova opzione **Mostra l’anteprima 3D a ogni nuova partita simulata**. Nelle partite solo digitali l’anteprima non compare e non calcola nulla.
- Partita Lichess: nuova scheda **Banco 3D**, in sola lettura, con le sole mosse confermate dal server, il braccio fermo, nessuna analisi e il robot reale disabilitato. Il blocco Fair Play è invariato.
- **Nuova partita** e **Apri…** non restano più bloccati dopo un rifiuto del pianificatore o durante una ricerca lunga della traiettoria: chiedono conferma, interrompono il lavoro del banco virtuale e ripartono dalla posizione iniziale (BUG-015). La partita fisica assistita conserva il controllo precedente.
- Nuovi `robochess/robot_preview.py`, `tests/test_robot_preview.py` (22 test) e `scripts/capture_robot_preview.py` per schermate e controllo dell’impaginazione in Qt nativo.

## Allenatore e voce naturale (TASK-003)

- L’allenatore spiega l’analisi a parole: giudizio in pedoni («leggero vantaggio del Bianco, circa mezzo pedone»), minacce dell’avversario (matto, pezzi attaccati e non difesi), posizioni critiche con una sola mossa buona ed esito materiale della variante. Dopo un errore indica la mossa migliore, il motivo e la risposta più forte dell’avversario. [Consigli per l’allenamento](docs/common/SMART_CHESS_ASSISTANT.md#consigli-per-lallenamento)
- Le frasi pronunciate sono più colloquiali («Ti consiglio di spostare…») e non usano più i centipawn.
- Nuova voce neurale offline **Piper** (Paola, italiano) come scelta automatica, con ritorno alla voce di Windows in caso di errore. Script `scripts/piper_voice.py` con verifica SHA-256. [Voce neurale Piper](docs/common/ITALIAN_VOICE_ASSISTANT.md#voce-neurale-piper)

## Riordino della documentazione

- La radice conserva README, AGENTS, CHANGELOG, configurazione e lanciatori. I 33 documenti di progetto, visione, robotica, guide e prove sono in `docs/progetto`, `docs/visione`, `docs/robotica`, `docs/guide`, `docs/prove` e `docs/storico`. Link, pacchetto, finestre dei rapporti e ZIP Windows puntano ai nuovi percorsi; nello ZIP manuale e fonti dei modelli restano nella radice.
- Accorpati i documenti duplicati: la ripresa dello sviluppo è in [PROJECT_HANDOVER](docs/progetto/PROJECT_HANDOVER.md#ripresa-dello-sviluppo), la politica hardware in [HARDWARE](docs/robotica/HARDWARE.md#politica-hardware) e il riferimento ChessQ in [AI_MODEL_COMPARISON](docs/visione/AI_MODEL_COMPARISON.md). Rimosso il lanciatore `Avvia anteprima 0.4.2.cmd`.
- Nuovo test `tests/test_documentation_links.py`: i link relativi Markdown devono puntare a file esistenti e la radice deve contenere solo i documenti d'ingresso.

## Registro di progetto

- Nuovo [registro operativo](docs/registro/README.md) con lavori da fare, problemi aperti (BUG-001, BUG-002, BUG-003) e voci chiuse. Collegato da README, TASKS, PROGRESS e dai documenti di consegna. Documentati nell'[architettura](docs/progetto/ARCHITECTURE.md) la mappa dei moduli e i comandi in `scripts/`; nel README variabili d'ambiente e `development_portability`.

## Portabilità dello sviluppo · 0.4.7.post1

- Manifesti di risorse e dipendenze Windows. Strumenti di ripristino, verifica e backup locale con integrità SHA256.
- Indice delle campagne, lettura dei 194 checkpoint e documentazione per riprendere il lavoro. [Guida al ripristino](docs/guide/RESTORE_GUIDE.md)

## 0.4.7.post1 · UI & UX Edition

- Menu laterale con accessi diretti, nuova Dashboard, barra con accesso alle impostazioni e arresto del robot in evidenza.
- Partita locale e Lichess con scacchiera, giocatori e orologi in primo piano. Lobby distinta dalla partita, pannelli ridimensionabili e Concentrazione con F11.
- Quattro temi dell’app e cinque palette della scacchiera. Salvataggio automatico delle preferenze grafiche.
- Visione con posizione fisica confermata, anteprima richiudibile e modello accessibile. Controlli del simulatore, pannelli tecnici e web locale uniformati. [Guida e schermate](docs/ui/INTERFACCIA.md)

## 0.4.7 · Physical Online Chess

- Scacchiera fisica e webcam in **Online → Lichess.org**, con proposta ottica, conferma esplicita e replica manuale verificata.
- Calibrazione riutilizzabile, anteprima locale, stato della lettura e annunci vocali tecnici.
- Ripristino dopo disconnessione o errore ottico. **Continua in digitale** conserva la partita e la posizione confermata da Lichess.

## 0.4.6.dev2 · Anteprima 3

- Vista partita Online separata dalla lobby, con scacchiera più grande, turno in evidenza e orologio attivo riconoscibile.
- Cronologia a colonne Bianco e Nero, ultima mossa evidenziata e tastiera accanto alla scacchiera. Patta ricevuta con risposta diretta e azioni secondarie raccolte nel menu.
- Risultato in primo piano e pulsante **Nuova partita** per tornare all’abbinamento. L’ultimo risultato resta consultabile dalla lobby.

## 0.4.6.dev1 · Anteprima 2

- La scacchiera riceve due clic o il trascinamento. Nella scheda **Mosse** si può inviare la mossa scelta con coordinate UCI.
- **Copia verifica della mossa** riporta turno, clic, invio HTTP e conferma con dati tecnici temporanei.
- Prova Qt massimizzata dal flusso di abbinamento a 1.c4, tre mosse inviate e conclusione, su un server di prova in loopback.

## 0.4.6.dev0 · Correzione del primo turno online

- La scacchiera di una partita sincronizzata accetta il turno anche durante il recupero delle notifiche dell’account. Gli invii si sospendono se perde il flusso della partita.
- Indicazioni per i due clic, conto alla rovescia della prima mossa e stato dell’ultimo invio visibili sotto la scacchiera.

## 0.4.6.dev0 · Online Multiplayer

- Scheda **Online** con account personale Lichess, controlli Rapid e Classical, Blitz per le sfide dirette compatibili, ricerca annullabile, sfide ricevute e ripresa delle partite.
- Scacchiera digitale riutilizzata con colore, orologi, mosse e risultato confermati dal server. Recupero dello stream e invii incerti verificati prima di accettare ulteriori mosse.
- Fair Play condiviso da Stockfish, Allenatore, voce e web locale. Annunci tecnici delle partite online e conservazione locale del recupero delle partite aperte.
- Chess.com PubAPI per profilo, rating, statistiche, storico e revisione o esportazione PGN. [Guida Lichess](docs/common/ONLINE_MULTIPLAYER.md) · [Guida Chess.com](docs/common/CHESS_COM_ONLINE.md)

## 0.4.5.dev0 · Assistente vocale italiano

- Scheda **Voce** con voci italiane Windows locali, annunci dopo la conferma, spiegazioni dell’allenatore, regolazioni e preferenze salvate.
- Comandi italiani offline con Vosk e pulsante **Premi per parlare**. Coda limitata, annullamento, filtro delle frasi e blocco dell’ascolto durante la sintesi.
- Scheda **Allenatore** e pulsante superiore collegati allo stesso pannello. [Guida](docs/common/ITALIAN_VOICE_ASSISTANT.md)

## 0.4.4.dev0 · Smart Chess Assistant

- Dock Qt con quattro modalità, tre livelli di aiuto, scacchiera di analisi e freccia su richiesta. Partita fisica live legata alla posizione confermata.
- Analisi locale Stockfish fino a tre varianti, punteggi in centipawn e di matto, stime WDL e giudizi indicativi sulle mosse. Spiegazioni italiane basate su elementi verificabili con python-chess.
- Revisione per singola mossa, cache in memoria, tempo e profondità configurabili, annullamento e cinque livelli dell’avversario. Esito consultabile nel web locale. [Guida](docs/common/SMART_CHESS_ASSISTANT.md)

## 0.4.3.dev0 · Anteprima robotica

- Corretto il caso simulato e8c8 ricostruito dalla partita segnalata. La ricerca tenta l'orientamento neutro quando il roll precedente può ostacolare una discesa.
- Preflight dei due ordini di trasferimento negli arrocchi standard. Diagnostica per fase e pezzo, comparazione della rotta originale nel viewport e archivi delle interruzioni.
- Candidati di montaggio sui quattro lati con verifica delle impronte. Campagna riproducibile di partite, controlli di presa e rilascio e misure di raggiungibilità.

## 0.4.2.dev3 · Anteprima 3

- Selezione della webcam e ricerca dei dispositivi ripristinate nella schermata Visione AI. La ricerca conserva l’indice selezionato.

## 0.4.2.dev2 · Anteprima 2

- Selettore della qualità con i profili Default, Rapida e Prudente.
- Pulsanti della webcam e della partita con icone, stati distinti e maggiore contrasto.

## 0.4.2.dev1 · Visione semplificata

- ChessQ Lite V6 con Default per le nuove configurazioni, avvio webcam esplicito e verifica automatica della posizione iniziale.
- Gioca apre la configurazione della partita fisica assistita con Stockfish. I recuperi ottici sono in Calibrazione. Diagnostica ospita i file locali e il benchmark. La telecamera virtuale si gestisce dal Simulatore 3D.
- Rimossi i sottopannelli della precedente scheda Visione e i comandi ridondanti di ingrandimento e rotazione ciclica.

## 0.4.2 in sviluppo

- Preservate le correzioni 0.4.1 per avvio dalla posizione iniziale, riflessi, mossa e2e4 e riallineamento.
- Aggiunti riconoscimento libero ONNX, profilo geometrico, riquadri dei detector e confronto con la visione classica.
- Aggiunta in anteprima la conferma ibrida a più fotogrammi. La campagna 3D sintetica ha accettato 36 mosse e lasciato due promozioni da confermare.
- Aggiunta la lettura di riserva ChessCam MobileNetV4 v2 per scacchiere già schierate. Il confronto con l'ultimo fotogramma confermato riduce gli errori isolati del modello e sospende la conferma quando la mano copre la scacchiera.
- In modalità Segui scacchiera, la seconda lettura della griglia rettificata consente il recupero automatico di due mosse verso caselle libere quando entrambe sono visibili in più fotogrammi.
- ChessCam LeYOLO è disponibile nel riconoscimento libero con riquadri. Nel gioco seguito dalla webcam conferma il tipo dei pezzi quando la stima del colore e i pixel concordano.
- Preparazione portatile per Windows x64 con Python, Stockfish e cinque modelli verificati. Gli avvii successivi lavorano offline e la conferma ibrida è attiva al primo avvio.
- Esportato un classificatore sperimentale a 13 classi. La scelta del modello di rilascio resta in verifica.

## Sviluppo in corso

- Documentata la ripresa dello sviluppo su più PC e in Codex Cloud, con `main` come base comune e i tag esistenti come riferimenti di rilascio.
- Estese le esclusioni Git per credenziali, database, configurazioni locali, cache e file generati.

## 0.4.1

- Webcam attivata dall'utente con selezione del dispositivo e dei backend Windows. Acquisizione continua, anteprima e analisi asincrona dell'ultimo fotogramma.
- Calibrazione live automatica e manuale, verifica dell'allineamento, campioni per tipo e riapertura dell'ultimo profilo.
- Scacchiera osservata e riconoscimento libero con esportazione FEN. Vista dei tipi riconosciuti e dedotti, caselle incerte e prestazioni misurate.
- Partita fisica contro Stockfish con replica manuale verificata, 32 originali, salvataggio della risposta pendente e risincronizzazione.

## 0.4.0

- Camera virtuale 3D, regolazione ottica e sorgenti locali, calibrazione orientata e correzione della distorsione.
- Riconoscimento di occupazione, colore e tipo disponibile. Verifica temporale, occlusioni, vassoi, valutazione sintetica e indice per fotografie reali.
- Ciclo autonomo in simulazione con Stockfish, verifica ottica prima e dopo lo spostamento, conferma e recupero espliciti.
- Visione AI con doppia anteprima e diagnostica. Rapporti aggiornati per telecamera e postazione.

## 0.3.0

- Inventario persistente dei 32 originali, due vassoi condivisi, promozioni tramite pezzi catturati e modalità di partita digitale.
- Ricerca di passaggi alternativi, collisioni di base, dita e pezzo trasportato, verifica del movimento prima dell'esecuzione.
- Configuratore numerico, classifica dei montaggi, mappe delle caselle e dei depositi, confronto bidirezionale a tre occupazioni.
- Viewport 3D comune in Partita e Simulatore 3D, diagnostica con filtri e verifica automatica UCI all'avvio.

## 0.2.0

- Viewport 3D interattivo di banco, braccio, pinza, Staunton, catture e riserva.
- Profilo meccanico configurabile, posa della base, piano di lavoro e preflight dei giunti. Controlli di pausa, singola fase, Home, XYZ, giunti e pinza.
- Campagna di raggiungibilità delle 64 caselle e 56 siti di deposito, mappe, confronto dei montaggi e rapporto d’acquisto.
- Dashboard, diagnostica, calibrazione, preferenze, colori e partite fra motori, abilità Stockfish, orologio e PGN.
- Sovrapposizioni OpenCV, verifica delle caselle incerte e compensazione limitata della luminanza.
- Stockfish, preflight della partita e analisi hardware gestiti in background. Arresto con annullamento dei calcoli e rifiuto di esiti obsoleti.

## 0.1.0

Primo rilascio locale con gioco, archivi, Stockfish, visione sintetica, simulazione cinematica e protocollo RoArm su trasporti simulati. Riferimento Git `v0.1.0`.
