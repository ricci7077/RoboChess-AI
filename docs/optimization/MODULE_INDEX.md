# Indice dei moduli

Generato da `python -m scripts.code_audit --module-index`. Responsabilità dalla docstring del modulo;
«usato da» conta i moduli del pacchetto che lo importano (anche in modo pigro), i test e gli script.

## Pacchetto `robochess`

| Modulo | Righe | Responsabilità | Classi principali | Usato da (pacchetto · test · script) | Stato |
|---|---:|---|---|---|---|
| `robochess/__init__.py` | 2 | RoboChess AI, postazione di scacchi robotizzati. | — | 0 · 0 · 0 | attivo (avvio) |
| `robochess/__main__.py` | 5 | — | — | 0 · 0 · 0 | attivo (avvio) |
| `robochess/articulated.py` | 907 | Preflight e riproduzione della catena cinematica sul banco virtuale. | `TrajectoryError`, `_PlanningCancelled`, `PoseCheck`, `ArticulatedRun` … | 11 · 9 · 10 | attivo |
| `robochess/autonomy.py` | 314 | Turno autonomo da immagini, preflight e verifica prima del commit. | `Phase`, `RecognitionMode`, `EventRecord`, `Proposal` … | 3 · 3 · 6 | attivo |
| `robochess/bench.py` | 269 | Qualifica offline del raccordo tra un piano cartesiano e pose articolari insegnate. | `Segment`, `TeachingTable`, `BenchRun` | 0 · 1 · 0 | attivo (processo o comando separato) |
| `robochess/coach.py` | 238 | Analisi locale con limiti, cache in memoria e prospettiva esplicita. | `AnalysisLimits`, `Candidate`, `Analysis`, `Grade` … | 2 · 6 · 0 | attivo |
| `robochess/coach_explain.py` | 157 | Descrizioni italiane di fatti osservabili sulla scacchiera. | `MoveFacts` | 6 · 4 · 0 | attivo |
| `robochess/coach_insight.py` | 194 | Consigli didattici dell'allenatore: valutazioni a parole, minacce e varianti. | — | 2 · 1 · 0 | attivo |
| `robochess/coach_qt.py` | 520 | Pannello Qt dell'allenatore locale. | `CoachJob`, `CoachPanel` | 3 · 3 · 1 | attivo |
| `robochess/design.py` | 315 | Palette, componenti e navigazione condivisi del desktop Qt. | `Theme`, `Disclosure`, `Sidebar` | 9 · 3 · 1 | attivo |
| `robochess/desktop_state.py` | 48 | Orologio chess e preferenze locali della postazione desktop. | `ChessClock` | 1 · 1 · 0 | attivo |
| `robochess/engine.py` | 111 | Adattatore UCI al binario Stockfish installato localmente. | `EngineError`, `SearchCancellation` | 3 · 6 · 4 | attivo |
| `robochess/fair_play.py` | 53 | Blocco condiviso da tutti gli ingressi all'assistenza scacchistica. | `FairPlayError`, `FairPlay` | 10 · 2 · 0 | attivo |
| `robochess/game.py` | 174 | Posizione confermata, regole FIDE standard e persistenza con replay. | `GameError`, `Game` | 12 · 17 · 38 | attivo |
| `robochess/geometry.py` | 414 | Geometria del banco virtuale. Lunghezze in mm, tempi in s, angoli in gradi. | `MotionError`, `ArmGeometry`, `MotionProfile` | 20 · 19 · 29 | attivo |
| `robochess/gui.py` | 3112 | Postazione desktop italiana. All'avvio vengono creati solo dispositivi simulati. | `MainWindow` | 1 · 16 · 5 | attivo (avvio) |
| `robochess/guided_calibration.py` | 452 | Guided calibration of the virtual bench, independent of stored teaching poses. | `Measurement`, `BoardFit`, `Draft`, `GuidedCalibration` | 2 · 1 · 0 | attivo |
| `robochess/guided_calibration_views.py` | 439 | Shared presentation and Qt dialog for the guided virtual calibration. | `GuidedCalibrationDialog` | 2 · 0 · 0 | attivo |
| `robochess/hardware_panel.py` | 542 | Editor di banco, analisi in background e mappa interattiva. | `NumberField`, `HardwarePanel` | 2 · 0 · 0 | attivo |
| `robochess/inventory.py` | 239 | Identità e ubicazione dei soli pezzi originali, indipendenti dal motore. | `PieceState`, `InventoryError`, `PromotionUnavailable`, `PhysicalPiece` … | 7 · 4 · 3 | attivo |
| `robochess/kinematics.py` | 189 | Catena del RoArm-M3-S nel riferimento ROS, in millimetri e radianti. | `ArmPose`, `ArmModel` | 12 · 14 · 11 | attivo |
| `robochess/live_vision.py` | 281 | Geometria e profili per l'acquisizione dal vivo. | — | 2 · 2 · 4 | attivo |
| `robochess/motion.py` | 497 | Pianificazione cartesiana e simulazione del volume occupato da utensile e pezzo. | `Step`, `MotionPlan`, `Robot`, `MoveRequest` … | 10 · 9 · 8 | attivo |
| `robochess/neural_vision.py` | 817 | Inferenza ONNX locale e associazione dei rilevamenti alle caselle. | `Detection`, `DetectorSpec`, `OnnxPieceDetector`, `ChessQLiteClassifier` … | 1 · 4 · 6 | attivo |
| `robochess/online.py` | 235 | Stato autorevole della partita digitale e dati condivisi tra i provider. | `Provider`, `OnlineError`, `TimeControl`, `Player` … | 4 · 1 · 0 | attivo |
| `robochess/online_controller.py` | 768 | Coordinamento Qt del gioco online. La sessione locale non riceve le mosse online. | `PendingMove`, `OnlineController` | 1 · 1 · 0 | attivo |
| `robochess/online_credentials.py` | 78 | Memorizzazione facoltativa nel Gestore credenziali dell'utente Windows. | `_Credential`, `WindowsCredentials` | 1 · 0 · 0 | attivo |
| `robochess/online_http.py` | 237 | Trasporto HTTPS asincrono per Qt, con flussi NDJSON. | `Response`, `NDJSON`, `Request`, `OnlineHTTP` | 3 · 1 · 0 | attivo |
| `robochess/online_physical.py` | 237 | Conferma ottica per il gioco umano tramite Lichess Board API. | `PhysicalOnlinePhase`, `PhysicalOnline` | 1 · 1 · 0 | attivo |
| `robochess/online_providers.py` | 188 | Client delle API ufficiali per Lichess.org e Chess.com. | `LichessAPI`, `CachedData`, `ChessComAPI` | 2 · 2 · 2 | attivo |
| `robochess/online_qt.py` | 1287 | Scheda Online della postazione desktop. | `PlayerClock`, `MatchPage`, `HistoryPane`, `ChessComPane` … | 1 · 1 · 0 | attivo |
| `robochess/online_web.py` | 62 | Vista informativa del configuratore su loopback. | — | 1 · 0 · 0 | attivo |
| `robochess/optics.py` | 353 | Qualità, stabilità, riconoscimento dei tipi e verifica dei vassoi da pixel. | `TypeModel`, `OpticalReading`, `Optics`, `OpticalState` … | 10 · 6 · 7 | attivo |
| `robochess/physical_game.py` | 335 | Partita su scacchiera fisica, con movimenti eseguiti dall'utilizzatore. | `PhysicalPhase`, `OpticalProposal`, `PhysicalGame` | 2 · 5 · 5 | attivo |
| `robochess/protocol.py` | 341 | Interfaccia articolare RoArm-M3-S. Nessun accesso ai dispositivi all'import. | `ArmFault`, `JointLimits`, `Feedback`, `Transport` … | 5 · 4 · 0 | attivo |
| `robochess/reachability.py` | 527 | Campagna geometrica riproducibile per confrontare configurazioni di banco. | `CellResult`, `Survey`, `LayoutRank` | 1 · 5 · 12 | attivo |
| `robochess/robot_diagnostics.py` | 217 | RoArm-M3-S read-only diagnostics and local fault simulation. | `DiagnosticUsb`, `DiagnosticEmulator`, `DiagnosticState`, `RobotDiagnostics` | 2 · 3 · 0 | attivo |
| `robochess/robot_diagnostics_views.py` | 175 | Qt and local web presentation of the diagnostic state. | `DiagnosticsDialog` | 2 · 0 · 0 | attivo |
| `robochess/robot_preview.py` | 341 | Anteprima 3D del banco nelle schermate di gioco. | `RecordedFrame`, `Recording`, `MotionRecorder`, `ReplayScene` … | 2 · 1 · 0 | attivo |
| `robochess/robotics/__init__.py` | 2 | Configurazioni robotiche di RoboChess AI. | — | 0 · 0 · 0 | da verificare |
| `robochess/robotics/compound_route.py` | 586 | Plan checked joint-space connections for transfers and compound moves. | — | 2 · 0 · 0 | attivo |
| `robochess/robotics/hybrid.py` | 217 | Phase 1 P01 geometry, transforms and runtime envelopes for Hybrid simulation. | `HybridFrame`, `OrientedBox` | 14 · 8 · 6 | attivo |
| `robochess/robotics/hybrid_controls.py` | 197 | Shared P01 configurator fields and document links for the desktop and local web. | — | 2 · 1 · 0 | attivo |
| `robochess/robotics/lateral.py` | 87 | Experimental 500 mm board and right-side Desktop mounting. | — | 2 · 4 · 7 | attivo |
| `robochess/robotics/overhead.py` | 233 | Configurazione sperimentale del RoArm capovolto, soltanto per simulazione. | `OverheadArmModel` | 9 · 10 · 7 | attivo |
| `robochess/robotics/printed_beam.py` | 38 | Screening lineare di una trave. Le molle torsionali sono ipotesi, in N mm/rad. | — | 1 · 1 · 1 | attivo |
| `robochess/robotics/printed_braces.py` | 83 | Geometry shared by the modular external braces and collision bounds. | `Brace` | 3 · 1 · 0 | attivo |
| `robochess/robotics/printed_cad.py` | 618 | CAD sperimentale e rapporti di produzione. CadQuery è una dipendenza opzionale. | `Part` | 2 · 2 · 7 | attivo |
| `robochess/robotics/printed_controls.py` | 397 | Operazioni condivise dal pannello Qt e dalla vista locale. | `PrintedSettings`, `FrameField`, `StructuralDisplay` | 2 · 2 · 0 | attivo |
| `robochess/robotics/printed_frame.py` | 289 | Parametri e ingombri della struttura sperimentale, in millimetri. | `Printer`, `Frame`, `Run` | 7 · 4 · 6 | attivo |
| `robochess/robotics/printed_mount.py` | 36 | Rigid virtual correction of a printed Overhead robot mount. | `MountCorrection` | 3 · 3 · 2 | attivo |
| `robochess/robotics/printed_spaceframe.py` | 524 | Linear elastic 3D frame screening with fixed supports and optional splice springs. | `SpliceStiffness`, `SpliceAtMountError` | 1 · 1 · 4 | attivo |
| `robochess/robotics/raised_recovery.py` | 179 | Use a revalidated reverse witness for simulated recovery from raised deposits. | — | 1 · 1 · 0 | attivo |
| `robochess/robotics/web.py` | 496 | Vista locale della configurazione. Le richieste passano dal thread Qt. | `RobotWebView`, `Handler` | 1 · 8 · 0 | attivo |
| `robochess/session.py` | 572 | Coordinamento di una partita simulata con osservazione separata dal motore. | `SessionError`, `Session` | 4 · 17 · 10 | attivo |
| `robochess/teach.py` | 479 | Reusable teaching profiles and checked playback on an independent virtual bench. | `PoseKey`, `TaughtPose`, `TeachingProfile`, `VirtualTeachingScene` … | 6 · 4 · 2 | attivo |
| `robochess/teach_qt.py` | 250 | Qt controls for the shared virtual teaching session. | `TeachDialog` | 2 · 0 · 0 | attivo |
| `robochess/teach_web.py` | 128 | Server-rendered controls and trajectory preview for the local web app. | — | 1 · 0 · 0 | attivo |
| `robochess/viewport.py` | 778 | Vista 3D del banco virtuale in coordinate millimetriche. | `Camera`, `Projection`, `Mesh`, `MeshBuilder` … | 4 · 6 · 2 | attivo |
| `robochess/views.py` | 175 | Vista della scacchiera. | `BoardTheme`, `BoardView` | 3 · 3 · 1 | attivo |
| `robochess/virtual_camera.py` | 185 | Proiezione della geometria del banco in una telecamera virtuale indipendente. | `VirtualCameraSettings`, `VirtualCamera` | 3 · 4 · 4 | attivo |
| `robochess/vision.py` | 606 | Visione locale della scacchiera. I fotogrammi usano il formato BGR di OpenCV. | `VisionError`, `AmbiguousMove`, `Calibration`, `ColorModel` … | 9 · 12 · 11 | attivo |
| `robochess/vision_panel.py` | 2010 | Banco ottico per calibrare su immagini locali e leggere una sequenza. | `WebcamStream`, `Preview`, `ObservedBoard`, `VisionPanel` | 2 · 5 · 4 | attivo |
| `robochess/voice.py` | 231 | Comandi vocali ammessi e descrizioni scacchistiche in italiano parlato. | `VoiceSettings` | 3 · 1 · 0 | attivo |
| `robochess/voice_piper.py` | 137 | Voce neurale locale Piper, eseguita in un processo separato. | — | 1 · 1 · 0 | attivo |
| `robochess/voice_qt.py` | 557 | Interfaccia vocale Qt e gestione dei processi audio locali. | `VoicePanel` | 1 · 0 · 0 | attivo |
| `robochess/voice_recognition.py` | 122 | Processo locale push-to-talk. Conserva soltanto il PCM temporaneo in memoria. | — | 1 · 1 · 0 | attivo |
| `robochess/voice_windows.py` | 78 | Comando fisso per le voci locali Windows Speech (OneCore). | — | 1 · 1 · 0 | attivo |

## Comandi in `scripts`

| File | Righe | Scopo |
|---|---:|---|
| `scripts/benchmark_default_profile.py` | 192 | Benchmark locale di ChessQ Lite V6 su segmenti video annotati. |
| `scripts/build_windows_portable.py` | 54 | Assembla lo ZIP Windows da una wheel RoboChess già compilata. |
| `scripts/camera_analysis.py` | 80 | Copertura geometrica del banco, risoluzione per casella e occlusioni simulate. |
| `scripts/capture_desktop_ui.py` | 174 | Cattura della finestra Qt nativa con partite e acquisizioni sintetiche. |
| `scripts/capture_robot_preview.py` | 221 | Schermate dell'anteprima 3D integrata nella partita, da una finestra Qt nativa di Windows. |
| `scripts/check_hybrid_transfers.py` | 79 | Verify exactly eight synthetic Phase 2 transfers from the P01 parking pose. |
| `scripts/check_lateral_500.py` | 187 | Screen six lateral mountings and verify twelve isolated, bounded transfers. |
| `scripts/check_lateral_coverage.py` | 930 | Coverage campaign for the 500 mm lateral Desktop mounting (levels A–E, plus R). |
| `scripts/check_printed_compound_recovery.py` | 105 | Replan rejected Overhead replays using the complete known base transform. |
| `scripts/check_printed_compound_routes.py` | 101 | Replay the same Overhead joint samples with compound base errors. |
| `scripts/check_printed_exports.py` | 135 | Verify actual STL, 3MF and STEP output of an Overhead CAD generation. |
| `scripts/check_printed_mount_compound.py` | 128 | Bound contact displacement with simultaneous Overhead installation errors. |
| `scripts/check_printed_mount_error.py` | 154 | Rigioca traiettorie Overhead fisse con errori orizzontali della base. |
| `scripts/check_printed_mount_tilt.py` | 87 | Calcola l'errore dei contatti dovuto a inclinazione e quota ignote della base. |
| `scripts/check_printed_mount_yaw.py` | 81 | Calcola il margine geometrico di contatto con imbardata ignota della base. |
| `scripts/check_printed_plates_orca.py` | 90 | Confronta l'importazione geometrica di ciascun piatto con il suo 3MF. |
| `scripts/check_printed_tilt_recovery.py` | 94 | Ripianifica i rigioghi falliti usando la correzione di base nota. |
| `scripts/check_printed_tilt_routes.py` | 123 | Rigioca traiettorie Overhead con inclinazione e quota di base ignote al planner. |
| `scripts/check_printed_yaw_recovery.py` | 75 | Ripianifica i casi Overhead falliti quando lo scostamento è noto al modello. |
| `scripts/check_printed_yaw_routes.py` | 80 | Verifica percorsi Overhead registrati con imbardata ignota della base. |
| `scripts/code_audit.py` | 348 | Analisi statica del codice di RoboChess AI con la sola libreria standard. |
| `scripts/collaudo_grafico.py` | 204 | Collaudo grafico: schermate di pagine e finestre con controlli automatici. |
| `scripts/compare_neural_vision.py` | 174 | Confronta i candidati locali su un manifesto di immagini con FEN e vertici. |
| `scripts/compare_printed_frames.py` | 60 | Compare the verified envelope and beam scenarios with CAD-derived self-weight. |
| `scripts/development_portability.py` | 308 | Ripristino Windows e verifica delle evidenze, senza avviare campagne. |
| `scripts/diagnose_lateral_500.py` | 304 | Reproduce four representative Phase 4C failures and compare four bounded checks. |
| `scripts/draw_lateral_500.py` | 114 | Export the dimensioned nominal layout as a vector top view. |
| `scripts/export_hybrid_scene.py` | 86 | Extract lightweight render and collision data from the Phase 1 STEP. |
| `scripts/hardware_survey.py` | 56 | Produce JSON e Markdown di compatibilità da campagne geometriche locali. |
| `scripts/overhead_layout_probe.py` | 68 | Sentinelle di deposito, webcam e struttura per il RoArm sospeso. |
| `scripts/overhead_survey.py` | 49 | Campagna OVERHEAD, con risultati distinti dalle misure DESKTOP. |
| `scripts/package_printed.py` | 60 | Pack the Overhead CAD variants with reports and regenerators. |
| `scripts/perf_baseline.py` | 395 | Misure ripetibili delle prestazioni di RoboChess AI su Windows. |
| `scripts/perf_report.py` | 149 | Tabelle Markdown e CSV dai rapporti JSON di ``scripts/perf_baseline.py``. |
| `scripts/piper_voice.py` | 66 | Scarica la voce neurale italiana Piper in .local/voice/piper con verifica SHA-256. |
| `scripts/plan_fingerprint.py` | 86 | Impronta esatta delle traiettorie pianificate per i casi sentinella delle quattro configurazioni. |
| `scripts/portability_archive.py` | 308 | Archivio locale deduplicato del lavoro originale e delle evidenze storiche. |
| `scripts/portable_windows.py` | 128 | Installa il pacchetto Windows nella propria cartella con file verificati. |
| `scripts/prepare_chessred_evaluation.py` | 145 | Estrae un campione del test ChessReD2K dall'archivio ufficiale con richieste HTTP Range. |
| `scripts/printed_cad_weight.py` | 67 | Confronta peso proprio e frequenze ideali usando le masse dei solidi STEP. |
| `scripts/printed_camera_coupon.py` | 86 | Generate the nonstructural three-position webcam mount coupon. |
| `scripts/printed_joint_coupon.py` | 66 | Geometria di un provino di giunzione con ferma-chiavetta tutto stampato. |
| `scripts/printed_joint_measurements.py` | 104 | Stima le rigidezze dei manicotti da un CSV e le applica al FEM Overhead. |
| `scripts/printed_net_sections.py` | 111 | Measure gross and net sections from the published Overhead STEP solids. |
| `scripts/printed_overhead.py` | 468 | Esportazione e analisi riproducibili del telaio Overhead stampato. |
| `scripts/printed_plate_3mf.py` | 109 | Esporta un 3MF geometrico con gli oggetti già disposti per ogni piatto Overhead. |
| `scripts/printed_plate_layout.py` | 179 | Disposizione geometrica riproducibile dei componenti Overhead sugli STL esportati. |
| `scripts/printed_plate_stl.py` | 62 | Salva un piatto geometrico RoboChess 3MF come singolo STL con più solidi. |
| `scripts/printed_sleeve_elastic.py` | 198 | Screen a standard Overhead sleeve under normalized elastic axial traction. |
| `scripts/printed_slicing_trace.py` | 78 | Collega le copie della distinta ai parametri di slicing nominale verificati. |
| `scripts/robotics_full_survey.py` | 70 | Misura 64 caselle e 30 siti per profilo, con salvataggio al termine di ogni scenario. |
| `scripts/robotics_layout_probe.py` | 64 | Confronto limitato fra misure e lati, con criteri identici su più revisioni. |
| `scripts/survey_lateral_variants.py` | 106 | Phase 3 of DESKTOP-004E: level A coverage of separate lateral mounting variants. |
| `scripts/train_square_vision.py` | 174 | Addestra ed esporta un classificatore a 13 classi con dati pubblici e render locali. |
| `scripts/ui_inventory.py` | 116 | Inventario dei controlli Qt raggiungibili e prova di attivazione in simulazione. |
| `scripts/verify_autonomy.py` | 101 | Campagna riproducibile del ciclo ottico virtuale contro Stockfish. |
| `scripts/verify_game.py` | 73 | Partita completa offline fra un generatore legale ripetibile e Stockfish. |
| `scripts/verify_hybrid_vision.py` | 137 | Riproduce sequenze con webcam virtuale per confrontare le tre letture. |
| `scripts/verify_live_chess.py` | 219 | Misura la visione dal vivo e verifica partite assistite con fotogrammi sintetici. |
| `scripts/verify_photo_games.py` | 126 | Misura posizioni e singoli passaggi sulle foto cronologiche di Oliver Butler. |
| `scripts/verify_recorded_gui.py` | 87 | Riproduce un filmato annotato nel percorso normale di RoboChess per Windows. |
| `scripts/verify_recorded_vision.py` | 193 | Confronta i lettori di RoboChess su un filmato con mosse annotate. |
| `scripts/verify_robotics.py` | 267 | Campagna offline Stockfish e riproduzione di preflight robotici interrotti. |
| `scripts/vision_campaign.py` | 196 | Dati annotati e metriche ottiche riproducibili, con indice di foto locali. |
| `scripts/vision_samples.py` | 51 | Crea foto e un breve video sintetico per provare la scheda Visione. |

## Test e supporti

| File | Righe | Scopo |
|---|---:|---|
| `tests/collaudo_grafica_support.py` | 417 | Controlli automatici della qualità grafica per il collaudo software. |
| `tests/collaudo_support.py` | 552 | Supporto comune al collaudo software dell'interfaccia. |
| `tests/conftest.py` | 37 | Raggruppamento della suite senza spostare i moduli storici. |
| `tests/test_advanced_vision.py` | 157 | — |
| `tests/test_alternative_paths.py` | 132 | — |
| `tests/test_atomic_write.py` | 57 | BUG-016: la sostituzione atomica dei file JSON resiste ai blocchi temporanei di Windows. |
| `tests/test_autonomy.py` | 140 | — |
| `tests/test_bench.py` | 136 | — |
| `tests/test_coach.py` | 198 | — |
| `tests/test_coach_insight.py` | 174 | — |
| `tests/test_coach_qt.py` | 257 | — |
| `tests/test_collaudo_grafica.py` | 84 | Collaudo grafico: contrasto, risorse, impaginazione e scacchiera. |
| `tests/test_collaudo_ui.py` | 565 | Collaudo software dell'interfaccia: controlli, flussi, robustezza e risorse. |
| `tests/test_control_center.py` | 466 | — |
| `tests/test_desktop_ux.py` | 133 | — |
| `tests/test_development_portability.py` | 79 | — |
| `tests/test_documentation_links.py` | 53 | I link relativi della documentazione Markdown puntano a file esistenti. |
| `tests/test_engine.py` | 20 | — |
| `tests/test_game.py` | 79 | — |
| `tests/test_gui.py` | 124 | — |
| `tests/test_guided_calibration.py` | 266 | — |
| `tests/test_hybrid_configuration.py` | 187 | — |
| `tests/test_inventory.py` | 131 | — |
| `tests/test_kinematics.py` | 100 | — |
| `tests/test_lateral_configuration.py` | 156 | — |
| `tests/test_lateral_coverage.py` | 139 | Representative cases from the Desktop Lateral coverage campaign (DESKTOP-004E). |
| `tests/test_lateral_pickup_contact.py` | 68 | — |
| `tests/test_live_chess.py` | 441 | — |
| `tests/test_motion.py` | 182 | — |
| `tests/test_neural_vision.py` | 302 | — |
| `tests/test_online.py` | 1148 | — |
| `tests/test_overhead.py` | 69 | — |
| `tests/test_planning_equivalence.py` | 86 | Le ottimizzazioni della pianificazione devono restituire gli stessi risultati del calcolo originale. |
| `tests/test_portable_windows.py` | 41 | — |
| `tests/test_printed_joint_measurements.py` | 36 | — |
| `tests/test_printed_mount_compound.py` | 128 | — |
| `tests/test_printed_net_sections.py` | 37 | — |
| `tests/test_printed_overhead.py` | 1538 | — |
| `tests/test_printed_sleeve_elastic.py` | 62 | — |
| `tests/test_protocol.py` | 252 | — |
| `tests/test_reachability.py` | 65 | — |
| `tests/test_robot_configuration.py` | 375 | — |
| `tests/test_robot_diagnostics.py` | 266 | — |
| `tests/test_robot_preview.py` | 496 | Anteprima 3D del banco nella Partita locale e nella partita Lichess. |
| `tests/test_robotics_reliability.py` | 158 | — |
| `tests/test_session.py` | 99 | — |
| `tests/test_simplified_vision.py` | 198 | Regressioni per la schermata semplificata e la lettura fisica assistita. |
| `tests/test_teach.py` | 211 | — |
| `tests/test_viewport.py` | 208 | — |
| `tests/test_vision.py` | 172 | — |
| `tests/test_vision_panel.py` | 374 | — |
| `tests/test_voice.py` | 188 | — |
| `tests/test_voice_piper.py` | 111 | — |
| `tests/test_voice_qt.py` | 287 | — |
