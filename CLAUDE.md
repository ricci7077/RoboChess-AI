# RoboChess AI · Istruzioni per Claude Code

Postazione di scacchi robotizzati per Windows: partita locale e online, Stockfish UCI, visione con OpenCV e
modelli ChessQ, simulatore 3D del braccio RoArm-M3-S in quattro configurazioni, banco fisico assistito e, dalla
0.4.8, archivio SQLite delle partite con statistiche ([archivio](docs/archivio/GAME_ARCHIVE.md)) e, dalla 0.4.9,
analisi completa delle partite con Stockfish ([analisi](docs/analisi/ADVANCED_GAME_ANALYSIS.md)) e, dalla 0.4.9.dev1,
modalità di gioco senza/con robot e livelli di Stockfish con Elo ([modalità](docs/gioco/GAME_MODE_SELECTION.md),
[difficoltà](docs/gioco/ENGINE_DIFFICULTY.md)) e, dalla 0.4.9.dev2, scacchiera 2D/3D con animazioni dei pezzi
([grafica](docs/grafica/CHESSBOARD_GRAPHICS.md)).
Il robot reale resta disabilitato: il funzionamento ordinario è la simulazione locale.

Le regole comuni a tutti gli assistenti sono in [AGENTS.md](AGENTS.md) e
[DEVELOPMENT_HANDOVER.md](docs/progetto/DEVELOPMENT_HANDOVER.md); questo file le riassume per Claude
e prevale soltanto sulle indicazioni specifiche di Codex.

## Prima di iniziare

1. `git status --short --branch`. Lavorare su un ramo `codex/<attività>` partendo da `main`; riprendere il ramo
   esistente di un'attività dopo averne verificato lo stato locale e remoto.
2. Leggere il [registro](docs/registro/README.md), [PROGRESS.md](docs/progetto/PROGRESS.md) e
   [TASKS.md](docs/progetto/TASKS.md); poi, secondo l'attività, [ARCHITECTURE.md](docs/progetto/ARCHITECTURE.md),
   [docs/architecture/](docs/architecture/README.md), [PLANS.md](docs/progetto/PLANS.md) e
   [HARDWARE.md](docs/robotica/HARDWARE.md).
3. Fissare piano e criterio di accettazione, implementare, aggiungere test, eseguire la regressione,
   aggiornare registro e rapporti, fare commit locali verificabili.

## Comandi

```powershell
.\.venv\Scripts\python -m robochess                 # avvio dell'app
.\.venv\Scripts\python -m pytest -q                 # regressione completa (Windows)
.\.venv\Scripts\python -m pytest -q tests\test_session.py   # prova mirata
.\.venv\Scripts\python -m scripts.code_audit --markdown .local\audit\code_audit.md
.\.venv\Scripts\python -m scripts.perf_baseline --runs 5 --output .local\audit\perf.json
.\.venv\Scripts\python -m scripts.plan_fingerprint --output .local\audit\fingerprint.json
```

In ambienti senza schermo: `QT_QPA_PLATFORM=offscreen`. I test devono funzionare offline e senza
dispositivi; Stockfish e pesi neurali mancanti producono test saltati, da riportare in
[TEST_REPORT.md](docs/prove/TEST_REPORT.md) senza nasconderli.

## Convenzioni

- Codice e nomi in inglese; interfaccia, manuali, registri e messaggi di commit in italiano.
- Python 3.12+, PySide6, python-chess, NumPy, OpenCV, pytest. Nessuna nuova dipendenza senza necessità
  dimostrata; nessun aggiornamento generalizzato.
- Millimetri e radianti nei moduli robotici, salvo indicazione esplicita nel nome (`_deg`, `_mm`, `_s`).
- Salvataggi JSON con `game.write_json` (scrittura atomica); percorsi relativi alla cartella del progetto.
- Messaggi di commit terminati da `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Regole non negoziabili

- Nessun movimento del robot reale, nessuna modifica al firmware, nessuna attivazione automatica di
  webcam, microfono, porte seriali o account personali. Le funzioni fisiche si dichiarano valide solo
  con un verbale di collaudo supervisionato.
- **Fair Play**: il blocco dell'assistenza durante le partite online classificate resta integro e
  centralizzato in `robochess/fair_play.py`. Nessuna scorciatoia, anche per prestazioni o test.
- **Risultati robotici**: traiettorie, pose, campagne, FEM, CAD, calibrazioni e rapporti storici non si
  sovrascrivono. Un'ottimizzazione della pianificazione deve produrre impronte identiche con
  `scripts/plan_fingerprint.py` rispetto al codice di riferimento; limiti articolari, tolleranze e
  geometria di collisione non si semplificano. Le campagne di più ore non si rieseguono senza richiesta.
- Visione: ChessQ Lite V6 resta predefinito e il profilo Default è il riferimento
  (tag `baseline-vision-default`). Nessun addestramento.
- Git: niente `reset --hard`, `clean` distruttivo, force push, cancellazione di rami o tag. Push e pull
  request solo con autorizzazione esplicita; `main` non si modifica senza richiesta.
- Archivio partite: il database personale (`.local/archive/`) non si apre, non si copia e non si pubblica durante
  lo sviluppo; prove, benchmark e schermate usano solo `scripts/archive_synthetic.py`. Le letture passano dal
  thread `robochess-archive` e restano bloccate dal Fair Play; nessun token nell'archivio.
- Analisi completa (0.4.9): un solo processo Stockfish dedicato nel thread `robochess-analysis`, che cede il motore
  alla partita locale; ricerche, risultati, voce, esportazioni e vista web `/analisi` bloccati dal Fair Play.
  Prove con il motore simulato di `tests/analysis_support.py`, misure con `scripts/analysis_benchmark.py`.
- Modalità e difficoltà (0.4.9.dev1): la partita senza robot non invoca simulatore, cinematica, pianificatore,
  collisioni, CAD, calibrazione, webcam o seriale; la difficoltà resta nella risposta della partita e non passa ad
  Allenatore e analisi; Elo fuori dall'intervallo dichiarato dal motore rifiutati, mai sostituiti; livelli sotto
  1320 dichiarati sperimentali. Prove con `tests/uci_double.py`, schermate con `scripts/capture_game_modes.py`.
- Grafica (0.4.9.dev2): la vista 3D (`board3d.py`) non importa né invoca robotica, simulatore, visione o seriale e non
  è il simulatore del banco; le animazioni rappresentano solo mosse confermate e non accodano né ritardano nulla; il
  Fair Play nasconde frecce e caselle dell'Allenatore in 2D e 3D; i pezzi 2D mantengono i riempimenti `#F8F3DF` e
  `#26322C` usati dalle prove a pixel; nessun modello o texture di terzi. Esc resta l'arresto software. Prove
  `tests/test_board_animation.py`, `tests/test_board3d.py`; impaginazione con `scripts/capture_graphics.py` (in
  offscreen `QT_QPA_FONTDIR=C:/Windows/Fonts`); misure con `scripts/graphics_benchmark.py`.
- Dati personali, foto, video, diagnostica, profili del banco reale e configurazioni del PC restano in
  `.local/` (ignorata da Git). Le evidenze versionate in `reports/` sono sintetiche. Nessun segreto nel
  repository.
- Nessuna API a pagamento, nessun acquisto di crediti, al massimo un sottoagente attivo.

## Risorse e copie

Risorse scaricabili (Stockfish, pesi, voci, runtime) sono descritte in
[RESOURCE_MANIFEST.json](RESOURCE_MANIFEST.json) e non si copiano nel repository. Backup e ripristino:
`Crea Backup RoboChess.ps1`, `Ripristina RoboChess.ps1` e la [guida al ripristino](docs/guide/RESTORE_GUIDE.md).

## Documentazione da aggiornare

Registro, [CHANGELOG.md](CHANGELOG.md), [TEST_REPORT.md](docs/prove/TEST_REPORT.md),
[KNOWN_LIMITATIONS.md](docs/guide/KNOWN_LIMITATIONS.md), [PROJECT_HANDOVER.md](docs/progetto/PROJECT_HANDOVER.md)
e, quando cambiano geometria o attendibilità misurata, i rapporti di robotica e visione indicati in AGENTS.md.
I modelli Codex citati nei documenti storici (GPT, Sol, Luna, Astra) descrivono come è stato svolto il
lavoro passato e non si applicano a Claude.
