# Architettura

## Scacchiera 2D e 3D da 0.4.9.dev2

`BoardView` (`views.py`) legge un solo stato autorevole (partita della sessione, scena del banco simulato o posizione
di analisi), pianifica le animazioni (`board_animation.py`) e costruisce un `BoardFrame` che consegna a una delle due
visualizzazioni con la stessa interfaccia: `Renderer2D` (`board_render.py`) e `Renderer3D` (`board3d.py`, telecamera
fissa, omografia del piano, sprite dei pezzi da `piece_models.py`). Evidenziazioni e frecce si disegnano sul piano
con la stessa funzione in entrambe; la selezione passa da `renderer.square_at`. Nessuna regola duplicata e nessun
import robotico nella vista 3D; Fair Play anche sulle frecce. Preferenze nella chiave `graphics`
(`GraphicsSettings`, pannello `graphics_qt.py`). [Architettura del rendering](../grafica/RENDERING_ARCHITECTURE.md)

## Analisi completa da 0.4.9

Un thread `robochess-analysis` (`AnalysisWorker`) con un processo Stockfish dedicato esegue una ricerca per volta,
salva ogni posizione nell'archivio tramite `ArchiveService` e notifica la pagina con un segnale. La partita locale
ha la precedenza: il controller interrompe la ricerca quando la finestra calcola una mossa o una pianificazione.
Il Fair Play annulla la ricerca, sospende la coda e scarta i risultati tardivi. Metriche e spiegazioni sono funzioni
pure ricalcolabili dai dati grezzi. [Architettura dell'analisi](../analisi/ANALYSIS_ARCHITECTURE.md)

## Archivio partite da 0.4.8

L'archivio è un database SQLite locale gestito da un solo thread (`ArchiveService`, executor `robochess-archive`),
proprietario della connessione. Il thread Qt invia funzioni con `ArchiveClient.call` e riceve i risultati tramite
un segnale; le letture sono protette dal Fair Play anche alla consegna. `ArchiveController` collega la finestra
principale (tick, sostituzione della partita, tema, Fair Play, Allenatore, voce) alle pagine dell'archivio senza
spostare logica in `MainWindow`. Salvataggio automatico locale, partite online dopo la conclusione confermata dal
server, importazioni annullabili a lotti, duplicati riconosciuti per identificativo, uid, posizione nel file e
impronta. [Archivio](../archivio/GAME_ARCHIVE.md) · [Schema](../archivio/DATABASE_SCHEMA.md)

## Gioco online da 0.4.6

`OnlineController` coordina l’account, gli stream e gli invii Qt. `OnlineGame` ricostruisce la posizione legale da FEN e cronologia UCI del server. I provider condividono il trasporto asincrono, il modello dello storico e la revisione. Lichess fornisce il gioco, Chess.com legge dati pubblici e il provider mock esiste nella suite offline. La scacchiera Qt riusa `BoardView` con orientamento e posizione online separati dalla sessione locale. Il web su loopback legge uno snapshot senza credenziali.

Il blocco Fair Play viene applicato centralmente agli ingressi di analisi. Interrompe i calcoli attivi prima di mostrare la partita e rimane attivo durante il recupero. Il file di recupero locale contiene solo account e partite da verificare. [Guida Fair Play](../common/ONLINE_FAIR_PLAY.md)

Il montaggio robotico è selezionato dal profilo e dal modello cinematico della sessione. [Architettura Desktop, Overhead e CORE](../common/SHARED_ARCHITECTURE.md)

Nel preflight 0.4.3, `MoveRequest` può produrre due ordini per l'arrocco standard. `ArticulatedRun` restituisce la rotta verificata e conserva, se c'è una variante, i waypoint originari per la vista 3D. L'archivio di un arresto conserva l'ultima posizione confermata e un rilievo separato della scena parziale. Il ripristino simulato parte dall'inventario confermato. [Pianificazione e misure](../robotica/MOTION_PLANNING_REPORT.md)

La schermata Visione AI osserva la sorgente e abilita Gioca solo a posizione iniziale stabile. La conferma fisica usa `PhysicalGame`, inventario e regole esistenti. Calibrazione, Diagnostica, Impostazioni e Simulatore 3D possiedono i rispettivi controlli. [Visione AI](../visione/AI_VISION_ARCHITECTURE.md)

### Scacchiera fisica assistita da 0.4.1

PhysicalGame gestisce l'avanzamento indipendentemente dalla simulazione. Condivide Game, python-chess e i trasferimenti dell'inventario dei 32 originali. Un risultato UCI viene registrato come richiesta. La partita cambia dopo una lettura stabile compatibile con la richiesta. Le sorgenti ottiche e le verifiche della calibrazione risiedono in VisionPanel e live_vision. La GUI conserva separati tipo visivo, deduzione e posizione ufficiale. [Visione](../visione/VISION_ARCHITECTURE.md) · [Guida partita](../robotica/PHYSICAL_CHESS_MODE.md)

Pacchetto robochess. La GUI PySide6 invia intenti al coordinatore di sessione. python-chess mantiene la posizione e lo storico delle sole mosse completate. Il motore UCI locale riceve una copia della posizione. Il sottosistema visivo trasforma fotogrammi in osservazioni per casella. Il pianificatore converte una mossa legale in trasferimenti tra caselle e vassoi condivisi. La scena simulata mantiene un inventario distinto dalla posizione logica.

Confini: motion gestisce geometria, profilo configurabile, piano e robot virtuale; vision gestisce sorgenti, calibrazione e classificazione; protocol gestisce comandi e trasporti Waveshare; session coordina transazioni e verifica; gui presenta lo stato e scandisce il movimento attraverso il ciclo eventi. Il movimento reale richiede misura di giunti, ingombri, presa e arresto sul banco. Un errore sospende la transazione. La ripresa simulata ripristina la posizione confermata e le ubicazioni salvate dei pezzi originali.

Il pianificatore cartesiano verifica spazio, ingombri e quote. Il preflight articolare converte ogni tratto in una sequenza continua di giunti nel riferimento ROS, controlla ostacoli e autocollisioni approssimate e consegna le pose alla sessione e alla vista 3D. Il trasporto lavora nel riferimento del firmware. L'adattatore didattico offline verifica sequenze insegnate con trasporto simulato. [Modello articolato](../SIMULAZIONE.md)

La persistenza conserva posizione iniziale e sequenza di mosse per ripristinare anche ripetizioni, diritti di arrocco ed en passant. Il salvataggio usa sostituzione atomica. Configurazione del motore e profili di calibrazione sono distinti dalla partita.

Da 0.2.0 `ArmGeometry` è un parametro immutabile del profilo. `ArticulatedRun` usa pose e geometria per la sequenza cartesiana. `JointRun` controlla l’interpolazione angolare manuale. Il viewport legge posa e scena correnti. `reachability` riusa il pianificatore e produce evidenza per sito senza modificare la partita. Il configuratore avvia una campagna cancellabile su coda separata. Stockfish e preflight si eseguono fuori dal ciclo Qt. Solo il thread GUI applica il piano corrente validato. Il file di partita mantiene il replay della 0.1 e aggiunge preferenze e orologio.

### Inventario e ricerca da 0.3.0

`inventory` mantiene 32 identità, dalla casella iniziale. I piani di gioco portano lo stato iniziale e quello finale e identificano i pezzi ad ogni presa e rilascio. `Session` applica la mossa a python-chess dopo i riscontri di inventario e colore. Entrambi i viewport leggono la stessa scena. In caso di divergenza visiva si sospende la transazione e si marcano incerte le identità interessate. La modalità digitale aggiorna direttamente python-chess.

`move_candidates` ordina alternativamente gli slot liberi e le fonti di promozione. `plan_route` prova il percorso diretto e cerca combinazioni di assetti, rotazioni e passaggi a quota sicura. `reachability` usa lo stesso preflight senza modificare la partita. Gli archivi includono anche l'inventario confermato. Un vecchio archivio viene rigiocato per recuperare lo stato fisico quando le identità sono compatibili. In caso contrario la GUI permette l'apertura digitale.

### Visione e autonomia da 0.4.0

`virtual_camera` produce pixel dalle mesh, `vision` calibra e riconosce l'occupazione, `optics` misura qualità, tempo, tipo e vassoi. `AutonomousGame` coordina acquisizioni e proposte. `Session` registra il turno solo dopo validazione di inventario, percorso e riscontro ottico. Visione AI usa una coda a un fotogramma per le fonti continue. [Dettaglio e transizioni](../visione/VISION_ARCHITECTURE.md)

## Mappa dei moduli

Moduli di `robochess/` non descritti sopra. Le funzioni fisiche restano in simulazione finché non c'è un verbale di collaudo supervisionato.

| Modulo | Ruolo |
|---|---|
| `desktop_state` | Orologio di partita e preferenze locali della postazione. |
| `design`, `views`, `viewport` | Palette e navigazione condivise, vista della scacchiera, vista 3D del banco in millimetri. |
| `board_render`, `board3d`, `piece_models`, `board_animation`, `graphics_qt` | Scacchiera 2D e 3D prospettica, modelli dei pezzi, animazioni, controlli «Grafica e animazioni». [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) |
| `archive_db`, `archive_model`, `archive_store`, `archive_openings`, `archive_stats` | Database SQLite, migrazioni e backup; modello della partita archiviata; salvataggio, duplicati, filtri e profili; aperture ECO; statistiche. [Schema](../archivio/DATABASE_SCHEMA.md) |
| `archive_import`, `archive_sync`, `archive_recorder`, `archive_service` | Conversione PGN, JSON, Lichess e Chess.com; lavori di importazione; salvataggio automatico; thread dell'archivio. [Importazione](../archivio/GAME_IMPORT.md) |
| `archive_qt`, `archive_pages`, `archive_charts`, `archive_web` | Le mie partite, riproduzione, Statistiche, Profili, Importa e backup, grafici QPainter, pagina web `/archivio`. [Archivio](../archivio/GAME_ARCHIVE.md) |
| `analysis_model`, `analysis_engine`, `analysis_metrics`, `analysis_explain`, `analysis_store`, `analysis_service` | Analisi completa: profili e chiavi, processo UCI dedicato, classificazione e precisione, spiegazioni, persistenza (schema 3), coda e Fair Play. [Architettura](../analisi/ANALYSIS_ARCHITECTURE.md) |
| `analysis_qt`, `analysis_widgets`, `analysis_export`, `analysis_web` | Pagina Analisi partita, barra e grafico, esportazioni, pagina web `/analisi`. [Analisi](../analisi/ADVANCED_GAME_ANALYSIS.md) |
| `fair_play` | Blocco condiviso da tutti gli ingressi di assistenza. [Fair Play](../common/ONLINE_FAIR_PLAY.md) |
| `online`, `online_controller`, `online_providers`, `online_http`, `online_credentials`, `online_qt`, `online_web` | Stato, coordinamento Qt, client Lichess e Chess.com, trasporto HTTPS asincrono, credenziali nel Gestore credenziali di Windows, scheda Online e vista web su loopback. |
| `online_physical` | Conferma ottica per giocare su Lichess con scacchiera fisica e webcam. [Guida](../common/ONLINE_MULTIPLAYER.md) |
| `autonomy` | `AutonomousGame`: turno da immagini, preflight e verifica prima del commit. |
| `guided_calibration`, `guided_calibration_views` | Calibrazione guidata del banco virtuale, indipendente dalle pose insegnate. [Guida](../common/GUIDED_CALIBRATION.md) |
| `robot_diagnostics`, `robot_diagnostics_views` | Diagnostica del RoArm in sola lettura e simulazione locale di guasti. [Guida](../common/ROBOT_DIAGNOSTICS.md) |
| `teach`, `teach_qt`, `teach_web`, `bench` | Profili insegnati e riproduzione controllata sul banco virtuale. [Guida](../common/TEACH_PLAYBACK.md) |
| `coach`, `coach_explain`, `coach_insight`, `coach_qt` | Allenatore locale, descrizioni in italiano, giudizi a parole, minacce e consigli dopo un errore. [Guida](../common/SMART_CHESS_ASSISTANT.md) |
| `voice`, `voice_qt`, `voice_recognition`, `voice_piper`, `voice_windows` | Comandi ammessi, interfaccia, riconoscimento push-to-talk con Vosk, voce neurale Piper e voci Windows. [Guida](../common/ITALIAN_VOICE_ASSISTANT.md) |
| `neural_vision`, `vision_panel`, `hardware_panel`, `engine`, `kinematics` | Inferenza ONNX locale, pannelli Qt di visione e hardware, adattatore UCI e catena cinematica del RoArm-M3-S. |
| `robotics/` | Profili e percorsi Hybrid, laterale e Overhead, con la struttura stampata in 3D e il recupero di quota. [Architettura condivisa](../common/SHARED_ARCHITECTURE.md) |

## Comandi in scripts

Tutti i comandi lavorano offline, senza dispositivi. I risultati vanno in `.local/` o nei percorsi indicati dal singolo comando. Controllare le opzioni con `--help`.

| Gruppo | Script |
|---|---|
| Verifiche di gioco e visione | `verify_game`, `verify_autonomy`, `verify_live_chess`, `verify_photo_games`, `verify_recorded_vision`, `verify_recorded_gui`, `verify_hybrid_vision`, `vision_samples`, `vision_campaign`, `camera_analysis`, `benchmark_default_profile`, `compare_neural_vision`, `prepare_chessred_evaluation`, `train_square_vision` |
| Robotica e compatibilità | `verify_robotics`, `hardware_survey`, `robotics_full_survey`, `robotics_layout_probe`, `overhead_survey`, `overhead_layout_probe`, `check_hybrid_transfers`, `export_hybrid_scene`, `check_lateral_500`, `diagnose_lateral_500`, `draw_lateral_500` |
| Overhead stampato | `printed_overhead`, `package_printed`, `check_printed_*` (esportazioni, errori di montaggio, imbardata, inclinazione, rotte composte, piatti), `printed_cad_weight`, `printed_net_sections`, `printed_sleeve_elastic`, `printed_joint_coupon`, `printed_joint_measurements`, `printed_camera_coupon`, `printed_plate_layout`, `printed_plate_stl`, `printed_plate_3mf`, `printed_slicing_trace`, `compare_printed_frames` |
| Analisi completa | `analysis_benchmark` (Stockfish reale su partite sintetiche), `capture_analysis` (impaginazione e schermate) |
| Archivio partite | `archive_synthetic` (dati sintetici), `archive_benchmark` (100 / 1 000 / 10 000 partite), `capture_archive` (impaginazione e schermate), `eco_dataset` (dataset ECO) |
| Installazione e distribuzione | `stockfish.ps1`, `portable_windows.ps1` e `portable_windows.py`, `build_windows_portable`, `development_portability`, `development_python.ps1`, `portability_archive`, `capture_desktop_ui` |

Gli script `printed_*` e `check_printed_*` producono evidenze simulate o geometriche. Non provano la resistenza o la stampa reale del telaio. [Overhead stampato](../overhead/OVERHEAD_FULL_3D_PRINTED_DESIGN.md)
