# RoboChess AI 0.4.9.dev2 · Advanced Graphics & Animations (in sviluppo)

La 0.4.9.dev2 aggiunge la **scacchiera 3D prospettica** accanto alla 2D classica migliorata, con animazioni fluide
dei pezzi: premi **2D / 3D** nell'intestazione di **Partita locale**; durata delle animazioni, qualità e ombre in
**Impostazioni → Grafica e animazioni**. La vista 3D è solo grafica: non usa robot, simulatore o webcam.
[Grafica e animazioni](docs/grafica/CHESSBOARD_GRAPHICS.md)

Per riprendere lo sviluppo su un secondo PC Windows, segui la procedura con dipendenze fissate, SHA256 e ripristino degli originali. [Guida al ripristino](docs/guide/RESTORE_GUIDE.md) · [Passaggio di consegne Codex](docs/progetto/PROJECT_HANDOVER.md#ripresa-dello-sviluppo) · [Istruzioni per Claude Code](CLAUDE.md) · [Guida per lo sviluppo](docs/guide/DEVELOPER_GUIDE.md)

La 0.4.8 aggiunge l'**archivio delle partite**: le partite locali e online vengono salvate automaticamente in un database locale, puoi importare lo storico da Lichess, Chess.com e file PGN, rivedere le partite, consultare statistiche, aperture e andamento del rating per piattaforma. [Archivio partite](docs/archivio/GAME_ARCHIVE.md) · [Statistiche](docs/archivio/PLAYER_STATISTICS.md) · [Importazione](docs/archivio/GAME_IMPORT.md)

La revisione precedente 0.4.7.post2 non aggiungeva funzioni: velocizza la ricerca delle traiettorie e il disegno del banco 3D con risultati identici, rende affidabili i salvataggi su Windows e documenta architettura, misure e debito tecnico. [Audit di qualità e prestazioni](docs/optimization/WORK_PROGRESS.md)

La **Dashboard** riunisce i percorsi di gioco e gli stati della postazione. Il menu laterale raggruppa gioco, analisi, robotica e sistema. Premi **F11** durante il gioco per attivare Concentrazione. [Guida alla nuova interfaccia e schermate](docs/ui/INTERFACCIA.md)

Robotics & Chess Control Center per Windows. La postazione desktop in italiano integra Stockfish, visione, calibrazione, configurazione hardware e simulazione articolata del RoArm-M3-S. La simulazione fisica usa i 32 pezzi originali e due vassoi condivisi. Se manca il pezzo per una promozione, si può continuare in modalità digitale.

Apri **Gioca online** per collegare il tuo account Lichess e giocare partite standard con la scacchiera digitale o con la scacchiera fisica e la webcam. In modalità webcam confermi l’invio della tua mossa e replichi a mano quella dell’avversario. Fair Play si attiva in entrambe le modalità. La scheda Chess.com legge profili e partite concluse dalla PubAPI. [Collegamento e prima partita](docs/common/ONLINE_MULTIPLAYER.md) · [Chess.com](docs/common/CHESS_COM_ONLINE.md) · [Fair Play](docs/common/ONLINE_FAIR_PLAY.md)
In **Visione AI** puoi calibrare una webcam e giocare su una scacchiera fisica. Stockfish indica la propria risposta, tu la esegui a mano e la webcam la verifica. Il controllo del robot reale resta disabilitato. [Prima calibrazione](docs/visione/LIVE_CAMERA_SETUP.md) · [Prima partita](docs/robotica/PHYSICAL_CHESS_MODE.md)

Apri **Allenatore AI** per chiedere aiuti a tre livelli, analizzare fino a tre varianti e rivedere le mosse di una partita con Stockfish 19 ed esposizione in italiano. Funziona offline in partita digitale, con una posizione fisica confermata o su una posizione FEN. [Guida allo Smart Chess Assistant](docs/common/SMART_CHESS_ASSISTANT.md)

Apri **Assistente vocale** per attivare annunci e spiegazioni con la voce neurale italiana Piper o con una voce di Windows. Puoi aggiungere i comandi offline con Vosk e parlare tenendo premuto il pulsante. [Guida all’assistente vocale](docs/common/ITALIAN_VOICE_ASSISTANT.md)

## Configurazioni robotiche

In **Hardware**, il menu **Configurazione robotica** seleziona il RoArm appoggiato oppure la simulazione del RoArm sospeso sopra una tavola da 50 cm. Per aprire il selettore nel browser usa **Vista web locale**. Il browser legge la stessa sessione Qt. I profili sono salvati individualmente e vengono applicati solo dopo un cambio consentito. [Confronto delle configurazioni](docs/common/ROBOT_CONFIGURATION_COMPARISON.md)

Con Overhead attivo, apri **Struttura 100% stampata in 3D** in Hardware o nel configuratore web locale. Il pannello applica il profilo al simulatore e genera gli esportati CAD con la dipendenza opzionale `.[cad]`. Gli assiemi salvati sono sperimentali e destinati alla simulazione e ai provini separati. [Rapporto e accesso ai file Overhead](docs/overhead/OVERHEAD_RELEASE_REPORT.md)

## Anteprima portatile per Windows x64

Estrai tutto lo ZIP Windows in una cartella scrivibile e apri **Avvia RoboChess.cmd**. Al primo avvio servono Internet e circa 475 MiB di download. La preparazione installa Python, Stockfish e i modelli verificati nella sottocartella `.local`. I file e le licenze dei modelli provengono dai rispettivi autori. L'anteprima con questi modelli è destinata all'uso personale e non commerciale. [Pesi e licenze](docs/visione/MODEL_SOURCES.md)

Per un’installazione senza rete con la cache verificata di una precedente installazione, usa `scripts/portable_windows.ps1 -AssetCache "percorso-cache" -Offline` nella cartella estratta. Il manifesto `scripts/portable_windows.lock.json` specifica versioni e hash dei componenti.

Agli avvii successivi, apri lo stesso file. Gioco locale e visione funzionano offline. In una nuova installazione, **Visione AI** parte con ChessQ Lite V6 e il profilo Default. Scegli la webcam dal menu e premi **Attiva webcam**. Per spostare l'installazione, conserva l'intera cartella. [Guida utente](docs/guide/USER_GUIDE.md)

## Avvio da una copia del codice

Apri **Avvia RoboChess.cmd** dopo avere preparato l'ambiente virtuale, oppure esegui dalla cartella del progetto.

```powershell
.\.venv\Scripts\python -m robochess
```

Per una nuova installazione Windows x64, eseguire questi comandi dalla radice del progetto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install ".[dev]"
.\scripts\stockfish.ps1
.\.venv\Scripts\python -m robochess
```

Python 3.13 è supportato. Se il download si interrompe, riesegui lo script (vedi BUG-002 nel [registro](docs/registro/README.md)). Lo script scarica Stockfish ufficiale e convalida SHA-256. Un eseguibile esistente si può selezionare in Impostazioni oppure indicare con `ROBOCHESS_STOCKFISH`. La partita ordinaria funziona offline.

| Attività | Dove |
|---|---|
| Avvio, PGN, orologio, modalità, controllo 3D e visione | [Guida utente](docs/guide/USER_GUIDE.md) |
| Mappa di raggiungibilità e acquisto | [Compatibilità](docs/robotica/HARDWARE_COMPATIBILITY.md) · [Raccomandazione](docs/robotica/PURCHASE_RECOMMENDATION.md) |
| Arresti, alternative e replay dei movimenti | [Affidabilità robotica](docs/robotica/ROBOTICS_RELIABILITY_REPORT.md) · [Pianificazione](docs/robotica/MOTION_PLANNING_REPORT.md) |
| Calibrazione futura e sicurezza | [Procedura del banco fisico](docs/robotica/HARDWARE_SETUP.md) |
| Criteri, risultati e ripresa | [Rapporto prove](docs/prove/TEST_REPORT.md) · [Limitazioni](docs/guide/KNOWN_LIMITATIONS.md) · [Progresso](docs/progetto/PROGRESS.md) |
| Lavori da fare e problemi aperti | [Registro di progetto](docs/registro/README.md) |

## Sviluppo da un altro computer

Clonare il repository pubblico e seguire la guida al ripristino per ricreare l’ambiente con le versioni fissate. [Guida al ripristino](docs/guide/RESTORE_GUIDE.md)

```powershell
git clone https://github.com/PROPRIETARIO/RoboChess-AI.git
cd RoboChess-AI
git fetch --tags
git switch main
git pull --ff-only
git switch -c codex/descrizione-breve
```

Dopo le modifiche, eseguire i test, aggiornare i documenti e fare un commit sul branch di lavoro. Con la pubblicazione autorizzata, inviare il branch al remoto con `git push -u origin HEAD` e aprire una pull request verso `main`. Per riprendere su un altro computer usare `git fetch origin` e aprire lo stesso branch. I tag `v0.1.0`, `v0.2.0` e `v0.3.0` identificano i rilasci esistenti.

Il codice Python è in `robochess/`, con test in `tests/`, comandi di verifica in `scripts/`, manuali in `docs/` e dati della simulazione riproducibile in `reports/`. In `docs/` la documentazione è divisa per argomento: `progetto/` (stato, attività, architettura, consegne), `guide/` (manuale, ripristino, limiti), `visione/`, `robotica/`, `prove/` (rapporto delle prove), `registro/`, `ui/`, `common/`, `desktop/`, `overhead/` e `storico/`. Nella radice restano README, AGENTS, CHANGELOG, i file di configurazione e i lanciatori Windows. Per riprendere il lavoro leggere [AGENTS.md](AGENTS.md), [PROGRESS.md](docs/progetto/PROGRESS.md) e [TASKS.md](docs/progetto/TASKS.md). Conservare preferenze, partite personali, profili reali e credenziali in archivi locali.

## Codex Cloud

Nel progetto selezionare **Work in → Cloud**. Se il repository privato manca dall'elenco, collegare l'account GitHub e concedere a Codex accesso al solo repository RoboChess-AI. Se serve un ambiente riutilizzabile, scegliere **Create environment**, selezionare il repository e configurare Python 3.12. Usare `main` come base per un'attività nuova o il branch già aperto per riprenderla. [Ambienti Codex Cloud](https://learn.chatgpt.com/docs/environments/cloud-environments)

Comandi per un ambiente Linux con Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install ".[dev]"
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

Per i test UCI usare Stockfish disponibile nel `PATH` o indicarne il percorso con `ROBOCHESS_STOCKFISH`. In sua assenza, registrare i test di integrazione del motore saltati. Eseguire sul PC Windows le verifiche desktop native, mantenendo le verifiche robotiche e ottiche in simulazione fino al collaudo autorizzato. Consultare il diff di Codex e i risultati dei test prima di integrare la pull request.

## Verifiche e distribuzione

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m scripts.verify_game --nodes 12000 --seed 31 --report .local/esito.json --save .local/prova.json
.\.venv\Scripts\python scripts/vision_samples.py
.\.venv\Scripts\python -m scripts.verify_live_chess --out .local/live-chess-041.json
.\.venv\Scripts\python -m scripts.hardware_survey --out .local/compatibilita
.\.venv\Scripts\python -m robochess.bench e2e4 --demo
.\.venv\Scripts\python -m build
```

Con i campioni di visione generati caricare `.local/campioni/profilo-ottico.json` e aprire `03-e2e4.png` o `e2e4.avi`. La campagna hardware produce JSON e Markdown. Wheel e sorgente si trovano in `dist`. Per assemblare lo ZIP Windows, eseguire `python -m scripts.build_windows_portable dist/<wheel compilata> --output dist/<nome>.zip`, con la wheel prodotta da `python -m build` per la versione di `pyproject.toml` (ora 0.4.9.dev2). La GUI è in modalità simulazione. M11–M13 richiedono hardware, misure e autorizzazione.

## Ciclo ottico virtuale

In **Simulatore 3D** premi **Avvia ciclo virtuale**. Attendi la verifica iniziale, poi gioca dalla scheda **Partita**. Stockfish risponde dopo la verifica dei pixel e dell'inventario. Per riprodurre i risultati usare `python -m scripts.verify_autonomy --seed 31 --seed 11 --seed 16 --seed 59 --seed 1`. [Guida utente](docs/guide/USER_GUIDE.md) · [Campagna ottica](docs/visione/VISION_TEST_REPORT.md) · [Requisiti webcam](docs/visione/CAMERA_REQUIREMENTS.md) · [Acquisto](docs/robotica/PURCHASE_RECOMMENDATION.md)

## Variabili d'ambiente e comandi di sviluppo

| Nome | Uso |
|---|---|
| `ROBOCHESS_STOCKFISH` | Percorso del binario Stockfish, letto da `robochess/engine.py` prima della ricerca automatica. |
| `ROBOCHESS_VOSK_IT` | Cartella alternativa del modello Vosk italiano per i comandi vocali. [Assistente vocale](docs/common/ITALIAN_VOICE_ASSISTANT.md) |
| `ROBOCHESS_PIPER_DIR` | Cartella alternativa delle voci neurali Piper, predefinita `.local/voice/piper`. [Assistente vocale](docs/common/ITALIAN_VOICE_ASSISTANT.md#voce-neurale-piper) |
| `QT_QPA_PLATFORM=offscreen` | Solo per i test in ambienti senza schermo, come Codex Cloud. |

Altri comandi, tutti offline e senza dispositivi. Il resto di `scripts/` è elencato in [ARCHITECTURE.md](docs/progetto/ARCHITECTURE.md#comandi-in-scripts).

```powershell
.\.venv\Scripts\python -m scripts.development_portability restore --offline --asset-cache <cache>
.\.venv\Scripts\python -m scripts.development_portability verify --smoke
.\.venv\Scripts\python -m robochess.bench e2e4 --demo
```

`development_portability` ha i sottocomandi `restore` (opzioni `--asset-cache`, `--backup`, `--offline`, `--cad`), `verify` (`--backup`, `--smoke`) e `backup` (destinazione, `--legacy`, `--previous`). Usa `.local/` per i dati locali. [Guida al ripristino](docs/guide/RESTORE_GUIDE.md)
