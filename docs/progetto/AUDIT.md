# Audit delle versioni

## Verifica 0.4.3

Cinematica, protocolli, geometria, inventario, recupero e pipeline ottica sono stati riesaminati. Le collisioni nel modello usano capsule, cilindri e campioni di interpolazione. Per il rilascio si verifica anche l'ingombro del pezzo trasportato durante la manovra delle dita. Il caso V42-01 è riproducibile da un rilievo sintetico archiviato. [Rapporto di pianificazione](../robotica/MOTION_PLANNING_REPORT.md)

## Riferimento 0.3.0

Branch 0.4 dalla linea `main` con tag funzionale `v0.3.0`. Regressione iniziale 176 test. Le prove meccaniche hanno riprodotto i risultati per 25, 35 e 36 mm, con soglie, collisioni e geometria del braccio della 0.3.0. Restano limiti di accesso e recupero. La nuova pipeline affronta la verifica ottica e conserva questi esiti come vincoli del turno.

## Riferimento 0.2.0

Tag Git `v0.2.0`, commit `03c2aea`. In un worktree separato sono stati riprodotti 156 test su entrambe le versioni di Python, due partite Stockfish terminanti per matto e i tre punteggi pubblicati per 25 mm, Dal Negro A ottimizzata e Dal Negro B standard. Le due partite di riferimento hanno avuto 26 e 40 semimosse.

L'audit ha confermato gli slot di riserva aggiuntivi, le collisioni articolari approssimate e la ricerca limitata alla traiettoria cartesiana diretta. Gli archivi precedenti contengono mosse e posizione iniziale. Un FEN con più pezzi di un tipo di quanti ne esistano nella dotazione originale richiede la visualizzazione digitale. I confronti 0.3.0 applicano criteri nuovi, compresa la verifica dei vassoi in entrambe le direzioni.

## Riferimento 0.1.0

Riferimento riproducibile: tag Git `v0.1.0`, commit `8ae11fa`. Worktree iniziale pulito. Suite Windows Python 3.13: 130 superati in 3,69 s. Catalogo locale Codex conferma Luna basso, Sol medio/alto e Astra alto. È stata aperta una sola delega Sol alta per il nuovo viewport.

| Area | Evidenza di base | Limite e priorità 0.2 |
|---|---|---|
| Scacchi, persistenza e UCI | python-chess, replay, test di mosse speciali, motore Stockfish locale | Aggiungere modalità, colori, orologi, difficoltà, PGN e conservare il formato precedente |
| Coordinamento | Session registra la mossa dopo conferma di scena, arresto e recupero testati | Spostare il preflight dalla GUI e gestire annullamento e risultati obsoleti |
| Geometria | FK confrontata con trasformazioni ROS Waveshare. Quote dei pezzi e base virtuali | Configurare meccanica e montaggio. Documentare gradi di fedeltà |
| IK | Ricerca analitica delle due soluzioni planari per inclinazioni campionate | Analizzare presa verticale, condizionamento, distanza dai limiti e continuità |
| Collisioni | Controllo cartesiano e campioni articolari ogni 12 mm più punto medio. Contatti semplificati | Controllare ingombri, giunti, banco e aree di deposito lungo la traiettoria. Quantificare la risoluzione e rappresentare il guasto |
| Acquisto | Profilo sintetico di esempio | Verificare ogni casella, tipi di pezzo, traiettorie e montaggi. Preparare rapporto con dati mancanti |
| GUI | Tema scuro, 2D e vista assonometrica fissa | Viewport interattivo, controllo articolare, pausa, passo, Home, configuratore e diagnostica |
| OpenCV | Foto, MJPEG, stabilità, modello cromatico e deduzione legale | Aggiungere overlay, affidabilità e diagnostica. Valutare deriva d'illuminazione su immagini sintetiche |
| Driver e sicurezza | Timeout, seriale/HTTP, stop e telemetria su trasporti di prova | Preservare separazione dal gioco e mantenere bloccato il banco fisico |
| Dipendenze e test | NumPy, OpenCV headless, PySide6, python-chess, pyserial. Prove isolate e native | Misurare avvio, pianificazione e campagna, verificare wheel su Windows |

Priorità alta: profilo e geometria, validazione del movimento, analisi di acquisto. Seguono viewport, controlli, gioco e visione. Il rilascio richiede regressione, impacchettamento e prova grafica nativa. L'hardware M11–M13 attende acquisto e autorizzazione.
