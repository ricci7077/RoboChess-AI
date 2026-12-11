# Milestone

## Advanced Graphics & Animations · 0.4.9.dev2 (revisione intermedia della 0.4.9)

- Scacchiera 2D classica migliorata e 3D prospettica con inquadratura fissa sulla stessa partita, animazioni dei
  pezzi a tempo, impostazioni «Grafica e animazioni». Nessuna dipendenza nuova; nessun calcolo robotico nella vista
  3D. Non avvia la 0.4.10. [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) · [Vista 3D](../grafica/CHESSBOARD_3D.md)

## Game Modes & Elo Difficulty · 0.4.9.dev1 (revisione intermedia della 0.4.9)

- Finestra «Nuova partita» con le modalità senza robot (digitale, fisica assistita) e con robot (quattro
  configurazioni simulate), livelli di Stockfish con nome ed Elo, colore, tempo con incremento, Allenatore.
  Modalità digitale senza calcolo robotico; archivio schema 4 e statistiche per livello. Non avvia la 0.4.10.
  [Modalità](../gioco/GAME_MODE_SELECTION.md) · [Difficoltà](../gioco/ENGINE_DIFFICULTY.md)

## Advanced Game Analysis · 0.4.9 (in sviluppo: 0.4.9.dev0)

- Analisi completa delle partite archiviate con Stockfish 19: profili, classificazione, Precisione RoboChess,
  momenti decisivi, spiegazioni tattiche verificate, grafico, Riprova la mossa, coda, cache, esportazioni, voce e
  vista web. Fair Play integro. [Documentazione](../analisi/ADVANCED_GAME_ANALYSIS.md) · [Prove](../analisi/ANALYSIS_TEST_REPORT.md)

## Game Archive & Player Statistics · 0.4.8 (in sviluppo: 0.4.8.dev0)

- Archivio SQLite locale di tutte le partite (locali, simulazione, fisiche, Lichess, Chess.com, PGN, vecchi
  salvataggi), profili giocatori, importazioni incrementali, statistiche, aperture ECO, rating per piattaforma,
  riproduzione, analisi dell'Allenatore conservate, backup. Fair Play integro. [Documentazione](../archivio/GAME_ARCHIVE.md) · [Prove](../archivio/ARCHIVE_TEST_REPORT.md)

## Code Quality & Performance Edition · 0.4.7.post2

- Audit di qualità e prestazioni senza nuove funzioni, base per la 0.4.8. [Rapporti](../optimization/WORK_PROGRESS.md)

## Continuità di sviluppo · 0.4.7.post1

- Ripristino Windows x64 con tre script locali e dipendenze fissate. Archivio degli originali deduplicato e indice di ripresa delle campagne. [Guida](../guide/RESTORE_GUIDE.md) · [Indice](../common/CAMPAIGN_INDEX.md)

## UI & UX Edition · 0.4.7.post1

- Rinnovo del desktop Qt sul ramo `codex/hybrid`, dalla baseline `baseline-ui-ux-0.4.7` del flusso Physical Online Chess.
- Navigazione, Dashboard, viste di gioco, temi, Concentrazione e pannelli tecnici basati sugli stessi servizi locali. [Guida e schermate](../ui/INTERFACCIA.md) · [Rapporto prove](../prove/TEST_REPORT.md)
- Tra i miglioramenti grafici facoltativi figurano set di pezzi alternativi, animazioni, barra grafica di valutazione e uniformazione delle pagine web tecniche.

## Physical Online Chess · 0.4.7

- Lichess Board API con scacchiera fisica, ChessQ Lite V6, conferma manuale e verifica ottica della replica della mossa avversaria.
- Modalità digitale disponibile anche a partita in corso. Annunci vocali tecnici e Fair Play centralizzato.
- Collaudo amichevole con il set dell’utilizzatore da eseguire. La futura replica robotica richiede il collaudo del banco. [Guida](../common/ONLINE_MULTIPLAYER.md) · [Verifiche](../prove/TEST_REPORT.md)

## Online Multiplayer · 0.4.6.dev2

- Partita digitale standard, ricerca e sfide tramite Lichess Board API. Autenticazione con token personale. Fair Play centrale, voce tecnica e vista web locale in sola lettura. [Guida](../common/ONLINE_MULTIPLAYER.md) · [Verifiche](../prove/TEST_REPORT.md)
- Chess.com via PubAPI per profili e partite concluse. Connected Board e OAuth Chess.com richiedono approvazione. [Guida](../common/CHESS_COM_ONLINE.md)
- Una partita Lichess completa è stata confermata dall’utilizzatore con l’Anteprima 2. Resta da valutare OAuth2 PKCE.

## Assistente vocale italiano · 0.4.5.dev0

- Anteprima Qt con annunci e lettura delle spiegazioni tramite le voci italiane Windows, scheda Allenatore e riconoscimento vocale locale con Vosk e push-to-talk. [Guida](../common/ITALIAN_VOICE_ASSISTANT.md) · [Verifiche](../prove/TEST_REPORT.md)

## Smart Chess Assistant · 0.4.4.dev0

- Anteprima locale in Qt per partita digitale e confermata via webcam, allenamento, analisi FEN e revisione su richiesta. La vista web locale mostra il risultato corrente in sola lettura. [Guida](../common/SMART_CHESS_ASSISTANT.md) · [Verifiche](../prove/TEST_REPORT.md)
- La 0.4.6 aggiunge la revisione delle partite online concluse. Archivio completo, persistenza delle valutazioni e statistiche storiche sono attività successive.

## Percorsi Desktop e Overhead

- [Desktop](../desktop/DESKTOP_KNOWN_LIMITATIONS.md) conserva l'anteprima robotica e le verifiche del braccio appoggiato.
- [Overhead](../overhead/OVERHEAD_KNOWN_LIMITATIONS.md) parte dalla simulazione a 500 mm. Le attività successive riguardano continuità angolare, accesso ai depositi e misure della pinza. La progettazione della struttura reale dipende dalle evidenze e dalle specifiche del produttore.
- [CORE e Visione](../common/SHARED_ARCHITECTURE.md) mantengono un solo flusso di gioco e di acquisizione.

## Overhead Hybrid · 0.4.3.dev1

- **Fase 1 · Fascicolo meccanico preliminare P01 consegnato.** Quattro montanti metallici, piano di montaggio a 567,5 mm, depositi della variante a due quote riutilizzati, elaborati CAD e distinta commerciale. [Progetto e disegni](../../hardware/overhead/hybrid/README.md)
- **Fase 2 · Configurazione P01 integrata in simulazione.** Selettore Qt e web locale, scena 3D e ingombri STEP, profilo separato e campione nominale con sette trasferimenti verificati e un timeout. [Integrazione e risultati](../../hardware/overhead/hybrid/INTEGRAZIONE.md)
- **Revisione e collaudo meccanico aperti.** Rilievo sul banco e sul M3-S, verifica dell'uso capovolto, dei fissaggi e della ritenuta indipendente, prove con carichi sostitutivi e verifica dei nuovi ingombri. [Condizioni di passaggio](../../hardware/overhead/hybrid/VERIFICHE_MECCANICHE.md)
- **Fase 3 · Teach & Playback virtuale.** Profili didattici indipendenti, controlli Qt e web, anteprima e riproduzione verificate nella scena del simulatore. [Guida](../common/TEACH_PLAYBACK.md)
- **Fase 4A · Diagnostica emulata e predisposizione USB.** Feedback T1051 dal banco didattico, pannello Qt e web locale e trasporto USB di sola lettura verificato con doppi. Il collaudo USB e la verifica delle misure sono rinviati alla disponibilità del robot. [Guida](../common/ROBOT_DIAGNOSTICS.md)
- **Fase 4B · Calibrazione guidata virtuale.** Riferimenti emulati, stima del piano e generazione delle posizioni candidate, correzioni individuali, ripresa e profili indipendenti in Qt e web. Le misure fisiche saranno effettuate sul banco supervisionato. [Guida](../common/GUIDED_CALIBRATION.md)
- **Fase 4C · Desktop Laterale 50 cm.** Quarto profilo sperimentale, con selettore sincronizzato nel Simulatore 3D. Sei montaggi vagliati e campione limitato di 12 trasferimenti. La copertura statica e gli esiti in movimento sono riportati separatamente. [Fattibilità e pianta](../../hardware/desktop/lateral_500/FATTIBILITA.md)
- **Fase 4D · Diagnosi del Laterale 50 cm.** Anticipato il controllo del pezzo agganciato nella scelta della presa. Un preflight riuscito su quattro casi dopo la correzione. Restano i limiti di estensione delle colonne lontane, gli ingombri dei pezzi alti e i vincoli di continuità. Il Laterale rimane sperimentale e Hybrid è il riferimento virtuale. [Rapporto diagnostico](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md)

## Attività indipendenti dal robot fisico

| Attività | Risultato previsto |
|---|---|
| Smart Chess Assistant | Anteprima disponibile con analisi Stockfish, spiegazioni e revisione per singola mossa |
| Assistente vocale italiano locale | Anteprima disponibile con sintesi e comandi controllati offline |
| Archivio delle partite | Realizzato nella 0.4.8: salvataggio, indicizzazione, importazione e riapertura in locale |
| Statistiche | Realizzate nella 0.4.8 dalle partite archiviate; verificate con dati sintetici |
| Stabilizzazione del programma | Consolidare installazione, recupero dagli errori e regressioni dei flussi digitali e simulati |

## Sequenza concordata (aggiornata con la 0.4.8)

| Versione | Ambito |
|---|---|
| 0.4.8 | Game Archive & Player Statistics |
| 0.4.9 | Advanced Game Analysis; revisione intermedia 0.4.9.dev1 Game Modes & Elo Difficulty |
| 0.4.10 | Chess Training Center & Puzzles |
| 0.4.11 | Opening & Endgame Training |
| 0.4.12 | Personal AI Coach |
| 0.4.13 | Advanced Gameplay |
| 0.4.14 | Virtual Robotic Game Replay |
| 0.4.15 | Windows Installer & Updates |
| 0.5.0 | Physical Robot Integration |
| 0.6.0 | Autonomous Physical Chess |
| 0.7.0 | Physical Online Multiplayer |
| 0.8.0 | Advanced Robot Automation |
| 0.9.0 | Reliability & Final Testing |
| 1.0.0 | Stable Release |

La 0.4.9 è in sviluppo su richiesta dell'utilizzatore; le versioni successive non sono avviate e ciascuna richiede
una richiesta esplicita.
La sequenza precedente (0.4.6 Game Archive, poi 0.5.0) è sostituita da questa.

Visione semplificata introduce il percorso webcam/gioco con ChessQ Lite V6. Le successive misure di robustezza devono includere una prova webcam avviata dall’utilizzatore, hardware diversi e immagini indipendenti. La prova V42-01 dell’arrocco lungo nero è riproducibile nel simulatore.

Le righe M0–M14 in TASKS.md associano a ciascuna milestone dipendenze e prova di accettazione. M0 apre lo sviluppo. M1–M10 convergono sulla partita simulata. M11, M12 e M13 richiedono nell'ordine calibrazione, prove di precisione e partita fisica. M14 prepara il pacchetto locale e i documenti anche in assenza dell'hardware.

M4-02 e M6-02 estendono il simulatore cartesiano con modello articolato 3D, cinematica inversa e preflight dei link. Le prove della prima distribuzione sono riportate in TEST_REPORT.md. Il prossimo passaggio sul banco è M11-01.

La 0.2.0 aggiunge le milestone V2-01–V2-07 in TASKS.md. Le attività V3-01–V3-06 aggiungono l'inventario degli originali, i depositi condivisi, la ricerca su più rami cinematici e la campagna comparativa.

Per la 0.4.0 confrontare i profili affollati con occupazioni legali campionate e ripetibili. Cercare più rami di avvicinamento su più assetti finalisti. Quando il banco sarà disponibile e autorizzato, sostituire le stime di pinza e fissaggio con misure e ricalcolare l'intera campagna.

La 0.4.0 introduce la visione 3D e il turno autonomo in simulazione. Seguire V4-01–06 in TASKS.md. Per la 0.5.0 raccogliere immagini e quote reali, misurare presa, apertura e ripetibilità e verificare senza moto la telemetria dopo autorizzazione. Usare i risultati per pianificare le prove progressive M11–M13.

La 0.4.1 introduce webcam dal vivo e scacchiera fisica assistita. V41-01–05 riguardano software, prove offline e distribuzione. V41-06 documenta il collaudo sul set dell'utilizzatore.

La 0.4.2 dà priorità a **Pretrained Neural Vision & Real-Time Object Detection**. Lo ZIP Windows prepara ONNX, LiteRT, Stockfish e i modelli dell'anteprima personale dalle fonti verificate. Due replay pubblici misurano gli esiti con cadenze di gioco diverse. Restano le prove con mosse ravvicinate su ulteriori set e la scelta dei pesi per eventuali altre forme di distribuzione. [Confronto dei modelli](../visione/AI_MODEL_COMPARISON.md)

La successiva versione dedicata all'affidabilità robotica conserva V42-01. La prova parte dall'arrocco lungo nero e8c8 e dalla discesa su d8, usando la configurazione e la posizione della segnalazione quando disponibili.
