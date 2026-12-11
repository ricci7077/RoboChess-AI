# Lavorare su RoboChess AI

Usare il [registro di progetto](docs/registro/README.md) per scegliere la prossima attività aperta e aggiornare lo stato dopo una modifica o una verifica. Riutilizzare gli ID esistenti e collegare le prove quando si chiude una voce.

Per la schermata semplificata usare il tag locale `baseline-vision-default` per la regressione di ChessQ. Conservare l’inferenza CPU originale di Default e misurare con evidenze separate letture per fotogramma, sequenze e integrazione. [Configurazione](docs/visione/PERFORMANCE_PROFILES.md)

Leggere prima [PROGRESS.md](docs/progetto/PROGRESS.md) e [TASKS.md](docs/progetto/TASKS.md), poi [ARCHITECTURE.md](docs/progetto/ARCHITECTURE.md), [PLANS.md](docs/progetto/PLANS.md) e [HARDWARE.md](docs/robotica/HARDWARE.md). Riprendere dalla prima attività disponibile rispettando le dipendenze. Per ciascuna attività fissare piano e accettazione, implementare, aggiungere test, correggere gli errori, eseguire la regressione e revisionare. Aggiornare registri, risultati e commit locali verificabili. Conservare i test che rivelano problemi.

Per il centro 0.2.0 usare `v0.1.0` come riferimento. Rieseguire `scripts/hardware_survey.py` e aggiornare la tabella del rapporto se cambiano cinematica, ingombri, profili della campagna o criteri di classificazione. Le pose statiche e le sequenze complete hanno evidenze distinte.

Applicare [MODEL_POLICY.md](docs/progetto/MODEL_POLICY.md) prima di ogni attività. Preferire lavoro diretto e letture mirate. Se serve delega, tenere un solo sottoagente attivo. Astra richiede consenso esplicito. Nessuna API a pagamento o acquisto di crediti.

Simulazione predefinita e funzionamento ordinario locale. Nomi del codice in inglese, interfaccia, manuale e registri in italiano. Preferire Python 3.12+, PySide6, python-chess, Stockfish UCI, OpenCV, NumPy, PySerial e pytest. Parametri meccanici e calibrazioni configurabili. Proteggere le partite e la cronologia durante errori e ripristino. Distinguere misure reali, esempi sintetici e dati del produttore.

Richiedere autorizzazione esplicita prima di accesso a dispositivi fisici, movimenti, firmware, installazioni di sistema, operazioni distruttive, modifiche esterne al progetto, pubblicazione, dati personali o servizi a pagamento. Nessun movimento fisico automatico in sviluppo. Non disattivare protezioni. I test devono funzionare offline senza dispositivi. Lasciare documentato ogni impedimento, continuando con le attività indipendenti. Prima di dichiarare valida una funzione fisica richiedere il relativo verbale di collaudo supervisionato.

Per la 0.3.0 usare il tag `v0.2.0` come riferimento. La simulazione fisica usa i 32 originali con identità immutabili. Le promozioni recuperano un eventuale pezzo catturato del colore e tipo richiesti. Conservare la modalità digitale per le promozioni che richiedono pezzi supplementari. Aggiornare il rapporto di acquisto con la campagna effettivamente eseguita, distinguendo le verifiche statiche, le sequenze complete e le due direzioni nei depositi.

## Continuità tra computer e Codex

Per la 0.4.1 partire da `v0.4.0`. La scacchiera fisica assistita condivide l'inventario e le regole, con replica manuale di Stockfish e conferma ottica. Il robot reale resta disabilitato. Durante lo sviluppo usare foto, file video e sorgenti simulate. Riservare l'attivazione della webcam al collaudo avviato dall'utilizzatore. Per 0.4.2 conservare il caso e8c8 in V42-01 e riprodurlo con profilo e FEN prima di cambiare la pianificazione.

Controllare `git status --short --branch` all'inizio. Usare `main` come base comune e un branch `codex/<attività>` per cambiamenti nuovi. Se l'attività ha già un branch, riprendere quello dopo aver verificato lo stato locale e remoto. Conservare i commit, i tag di rilascio e il lavoro altrui. Usare pull request dopo l'autorizzazione alla pubblicazione.

Seguire la configurazione di [README.md](README.md). In Windows eseguire `.\.venv\Scripts\python -m pytest -q`. In Cloud usare `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`. Registrare ambiente, esiti e test saltati in [TEST_REPORT.md](docs/prove/TEST_REPORT.md). Segnalare separatamente le prove native Windows e quelle che richiedono Stockfish o hardware.

Per la 0.4.8 l'archivio partite personale resta in `.local/archive/`: non aprirlo, copiarlo o pubblicarlo durante lo sviluppo e usare per prove, misure e schermate solo i dati di `scripts/archive_synthetic.py`. Le letture dell'archivio passano dal thread dedicato e dal Fair Play. [Archivio](docs/archivio/GAME_ARCHIVE.md)

Per la 0.4.9 l'analisi completa usa un processo Stockfish dedicato, mai nel thread Qt, che cede il motore alla partita locale; il Fair Play blocca ricerche, risultati, voce, esportazioni e la vista web `/analisi`. Le prove usano il motore simulato di `tests/analysis_support.py` e archivi temporanei; benchmark e schermate solo con dati sintetici. [Analisi completa](docs/analisi/ADVANCED_GAME_ANALYSIS.md)

Per la 0.4.9.dev2 la vista 3D della scacchiera (`robochess/board3d.py`, `board_render.py`, `piece_models.py`, `board_animation.py`) è solo grafica: nessun import di robotica, simulatore, visione o seriale; le animazioni rappresentano mosse già confermate e non ritardano mai orologi, motore o invio online; il Fair Play nasconde frecce e caselle dell'Allenatore in entrambe le visualizzazioni; i pezzi sono modelli procedurali originali, senza risorse di terzi. Prove `tests/test_board_animation.py` e `tests/test_board3d.py`, impaginazione con `scripts/capture_graphics.py`, misure con `scripts/graphics_benchmark.py`. [Grafica](docs/grafica/CHESSBOARD_GRAPHICS.md)

Per la 0.4.9.dev1 la partita senza robot non costruisce simulatore, cinematica, pianificatore o controllo collisioni e non accende webcam né porte seriali; la difficoltà Elo resta nella risposta della partita (mai in Allenatore e analisi), un Elo fuori dall'intervallo dichiarato dal motore si rifiuta senza sostituirlo e i livelli sotto 1320 si dichiarano sperimentali. Prove con il motore UCI simulato `tests/uci_double.py`. [Modalità](docs/gioco/GAME_MODE_SELECTION.md) · [Difficoltà](docs/gioco/ENGINE_DIFFICULTY.md)

Prima di ogni commit condiviso esaminare le modifiche e i file in staging. Tenere in `.local/` dati di partita personali, foto, video, diagnostica, profili del banco reale e configurazioni specifiche del PC. Le evidenze versionate in `reports/` devono provenire da scenari sintetici. Conservare le credenziali nel portachiavi del sistema o nel gestore di segreti autorizzato.

Per la 0.4.0 confrontare il codice con `v0.3.0`. Verificare con pixel, posizioni indipendenti e prove riproducibili. I risultati del simulatore e delle acquisizioni reali vanno riportati separatamente, compresi arresti e caselle incerte. La conferma della promozione resta esplicita. Aggiornare [VISION_TEST_REPORT.md](docs/visione/VISION_TEST_REPORT.md), [CAMERA_REQUIREMENTS.md](docs/visione/CAMERA_REQUIREMENTS.md) e il [rapporto d'acquisto](docs/robotica/HARDWARE_COMPATIBILITY.md) quando cambiano geometria o attendibilità misurata.

## Ambito delle attività robotiche

- `SCOPE: DESKTOP` riguarda il montaggio appoggiato, i suoi profili e le sue evidenze.
- `SCOPE: OVERHEAD` riguarda il montaggio sospeso, i suoi profili e le sue evidenze.
- `SCOPE: CORE` riguarda componenti condivisi, salvataggi, inventario e interfaccia generale.
- `SCOPE: VISION` riguarda visione e integrazioni ottiche strettamente necessarie.
- `SCOPE: ALL` richiede la verifica di entrambe le modalità.

Per modifiche comuni documentare l'impatto e provare entrambe le modalità. Conservare il tag `baseline-desktop-0.4.3`, i rapporti storici e le calibrazioni separate. I rapporti delle due configurazioni partono dall'[architettura condivisa](docs/common/SHARED_ARCHITECTURE.md).
