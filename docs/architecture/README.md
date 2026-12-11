# Architettura in diagrammi

Vista d'insieme di RoboChess AI `0.4.8.dev0`. Il testo di riferimento resta
[ARCHITECTURE.md](../progetto/ARCHITECTURE.md); le decisioni sono in [decisions/](decisions/README.md) e la mappa
dei moduli in [MODULE_INDEX.md](../optimization/MODULE_INDEX.md). Unità: millimetri nel mondo della tavola,
radianti per i giunti del RoArm-M3-S, secondi per i tempi.

## Vista generale

```mermaid
flowchart LR
    UI["gui.MainWindow<br/>PySide6, thread Qt"] --> S["session.Session<br/>partita, scena, transazioni"]
    S --> G["game.Game<br/>python-chess, archivio JSON"]
    S --> P["motion / articulated<br/>piano cartesiano e preflight articolare"]
    P --> K["kinematics<br/>catena ROS del RoArm-M3-S"]
    P --> R["robotics/*<br/>profili Laterale, Overhead, Hybrid"]
    S --> I["inventory<br/>32 identità, vassoi, promozioni"]
    UI --> E["engine<br/>Stockfish UCI"]
    UI --> V["vision_panel / live_vision / neural_vision<br/>OpenCV, ONNX"]
    UI --> O["online_*<br/>Lichess, Chess.com"]
    UI --> C["coach_* / voice_*"]
    UI --> W["robotics.web<br/>vista web su 127.0.0.1"]
    UI --> A["archive_*<br/>archivio SQLite, statistiche, importazioni"]
    O --> F["fair_play<br/>blocco centrale"]
    C --> F
    E --> F
    A --> F
```

## Partita locale simulata

```mermaid
sequenceDiagram
    participant U as Utente
    participant Q as MainWindow (thread Qt)
    participant X as Executor (1 thread)
    participant S as Session
    U->>Q: mossa (clic o UCI)
    Q->>S: submit / commit
    Q->>X: best_move(copia della posizione)
    X-->>Q: Future con la risposta
    Q->>S: prepare_robot(mossa) → MoveRequest
    Q->>X: resolve_move(request, posa, Event di annullamento)
    X-->>Q: ArticulatedRun (pose verificate) oppure MotionError
    loop timer 25 ms
        Q->>S: avanzamento del simulatore
        Q->>Q: refresh() e disegno del banco 3D
    end
    Q->>S: conferma di scena → mossa registrata
```

## Pianificazione robotica e traiettorie

```mermaid
flowchart TD
    M["MoveRequest<br/>mossa legale, inventario, profilo"] --> C["move_candidates<br/>slot liberi e fonti di promozione"]
    C --> D["ArticulatedRun diretto<br/>campioni ogni 12 mm, IK analitica"]
    D -- riuscito --> OK["pose articolari continue"]
    D -- fallito --> A{"tipo di mossa"}
    A -- cattura su due livelli --> CR["compound_route.capture_route"]
    A -- arrocco --> CA["castling_route"]
    A -- promozione --> PR["promotion_route"]
    A -- altro --> PL["plan_route<br/>alternative a budget limitato"]
    CR & CA & PR & PL --> OK
    CR & CA & PR & PL -- tutte fallite --> ERR["MotionError con causa e punto"]
    D -.-> CL["obstacle_check.clear(posa)<br/>superfici, pezzi, base, telaio, autocollisioni"]
```

`clear` usa capsule per i link, cilindri per i pezzi e scatole per i supporti; la stessa geometria
serve la vista 3D. Le ottimizzazioni dell'audit sono verificate con impronte identiche delle traiettorie.

## Visione

```mermaid
flowchart LR
    SRC["Sorgente<br/>foto, video, simulata, webcam su richiesta"] --> Q1["coda a un fotogramma"]
    Q1 --> CAL["calibrazione<br/>omografia della scacchiera"]
    CAL --> CLS["classificazione per casella<br/>ChessQ Lite V6 (ONNX) o modello cromatico"]
    CLS --> ST["stabilità e confronto<br/>con la posizione ufficiale"]
    ST --> PG["PhysicalGame / AutonomousGame<br/>conferma della mossa"]
```

## Partita online

```mermaid
sequenceDiagram
    participant Q as OnlinePanel (Qt)
    participant C as OnlineController
    participant H as OnlineHTTP (QNetworkAccessManager)
    participant F as fair_play
    Q->>C: avvio partita (azione dell'utente)
    C->>F: set(owner, True) — annulla i calcoli attivi
    C->>H: stream NDJSON della partita
    H-->>C: eventi (FEN, mosse UCI, orologi)
    C-->>Q: posizione e stato
    Q->>C: mossa dell'utente
    C->>H: POST della mossa (token nel Gestore credenziali)
    C->>F: set(owner, False) a partita conclusa
```

## Fair Play

```mermaid
flowchart LR
    A["Stockfish, allenatore, analisi,<br/>suggerimenti, voce,<br/>archivio, statistiche, /archivio"] -->|fair_play.calculation / require_local| F{"partita online<br/>attiva?"}
    F -- sì --> X["FairPlayError<br/>PARTITA ONLINE — FAIR PLAY ATTIVO"]
    F -- no --> OK["calcolo locale ammesso"]
    ON["inizio partita online"] -->|set True| F
    ON -->|annulla i lavori registrati| A
```

## Qt, web locale e thread

```mermaid
flowchart TB
    subgraph QT["Thread Qt"]
        MW["MainWindow + timer 25 ms"]
        T2["timer di pannello<br/>allenatore 120 ms, online 250 ms,<br/>hardware 120 ms, visione 25/45 ms"]
    end
    subgraph WORK["Lavori in background"]
        EX1["executor stockfish (1)<br/>motore e preflight"]
        EX2["executor compatibility (1)<br/>campagne hardware"]
        EX3["executor robochess-vision (1)<br/>analisi dei fotogrammi"]
        CAM["thread webcam (su richiesta)"]
        HTTP["ThreadingHTTPServer 127.0.0.1<br/>porta casuale, token"]
        PROC["QProcess voce Piper / Vosk"]
        ARC["executor robochess-archive (1)<br/>unica connessione SQLite"]
    end
    MW -->|submit / Future| EX1
    MW --> EX2
    MW --> EX3
    HTTP -->|segnale dispatch + Future, attesa 12 s| MW
    MW --> PROC
    MW -->|ArchiveClient.call, risultato via segnale| ARC
    HTTP -->|/archivio, sola lettura| ARC
```

La vista web non modifica lo stato fuori dal thread Qt: ogni richiesta diventa un segnale con un
`Future`. Le richieste di modifica richiedono `Host` e `Origin` di loopback e un token casuale per sessione.

## Archivio partite

```mermaid
flowchart LR
    LOC["Partita locale<br/>(tick Qt)"] --> REC["LocalRecorder<br/>al più ogni 5 s"]
    ONL["OnlineController.game_concluded<br/>(conclusione confermata)"] --> SVC
    FILES["PGN / JSON"] --> JOB["Lavori annullabili<br/>archive_sync"]
    LI["Lichess export NDJSON"] --> JOB
    CC["Chess.com PubAPI mensile"] --> JOB
    REC --> SVC["ArchiveService<br/>thread robochess-archive"]
    JOB --> SVC
    SVC --> ST["ArchiveStore<br/>duplicati, profili, ECO"]
    ST --> DB[("SQLite WAL<br/>.local/archive")]
    ST --> BK["backup / ripristino<br/>.local/archive/backups"]
    SVC --> UI["Le mie partite · Statistiche<br/>Profili · Importa · Dashboard"]
```

Dettagli: [archivio](../archivio/GAME_ARCHIVE.md), [schema](../archivio/DATABASE_SCHEMA.md),
[importazioni](../archivio/GAME_IMPORT.md).

## Backup e ripristino

```mermaid
flowchart LR
    B["Crea Backup RoboChess.ps1"] --> DP["scripts.development_portability backup"]
    DP --> Z["ZIP con inventario: originali selezionati,<br/>una copia per hash; esclusi download,<br/>ambienti rigenerabili e dati privati"]
    Z --> R["Ripristina RoboChess.ps1 / restore"]
    R --> M["RESOURCE_MANIFEST.json<br/>download verificati con SHA-256"]
    R --> V["Verifica RoboChess.ps1 / verify --smoke"]
```

Guida operativa: [RESTORE_GUIDE.md](../guide/RESTORE_GUIDE.md).
