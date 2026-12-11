# Guida per lo sviluppo

Come orientarsi nel codice di RoboChess AI, modificarlo e verificarlo. Regole di progetto:
[DEVELOPMENT_HANDOVER.md](../progetto/DEVELOPMENT_HANDOVER.md). Architettura: [ARCHITECTURE.md](../progetto/ARCHITECTURE.md)
e [diagrammi](../architecture/README.md). Indice dei moduli: [MODULE_INDEX.md](../optimization/MODULE_INDEX.md).

## Preparazione

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m robochess
```

L'installazione modificabile (`-e`) evita che una copia installata del pacchetto diverga dal sorgente.
Avviare dalla radice del progetto: dati locali, Stockfish, modelli e voci sono cercati in `.local/`.

## Struttura

| Livello | Moduli | Note |
|---|---|---|
| Regole e partita | `game`, `inventory`, `physical_game`, `desktop_state` | python-chess è la fonte della posizione; l'inventario conserva 32 identità. |
| Robotica | `geometry`, `kinematics`, `motion`, `articulated`, `reachability`, `robotics/*` | Mondo della tavola in mm, giunti in radianti nel riferimento ROS. |
| Coordinamento | `session`, `autonomy`, `bench`, `teach`, `guided_calibration` | `Session` registra una mossa solo dopo le verifiche di scena. |
| Visione | `vision`, `optics`, `live_vision`, `neural_vision`, `virtual_camera` | ChessQ Lite V6 predefinito, profilo Default di riferimento. |
| Interfaccia | `gui`, `views`, `viewport`, `robot_preview`, `*_qt`, `*_panel`, `design` | Solo il thread Qt modifica lo stato visibile. |
| Scacchiera 2D/3D (0.4.9.dev2) | `views` (`BoardView`), `board_render`, `board3d`, `piece_models`, `board_animation`, `graphics_qt` | Un solo stato autorevole; renderer con la stessa interfaccia (`layout`, `paint`, `square_at`, `square_center`); nessun import robotico nella 3D. [Architettura del rendering](../grafica/RENDERING_ARCHITECTURE.md) |
| Servizi | `engine`, `online_*`, `coach_*`, `voice_*`, `fair_play`, `protocol` | Stockfish fuori dal thread Qt; Fair Play centrale. |
| Analisi (0.4.9) | `analysis_model`, `analysis_engine`, `analysis_metrics`, `analysis_explain`, `analysis_store`, `analysis_service`, `analysis_qt`, `analysis_widgets`, `analysis_export`, `analysis_web` | Motore dedicato fuori dal thread Qt; metriche pure; persistenza nel thread dell'archivio; Fair Play. [Analisi](../analisi/ANALYSIS_ARCHITECTURE.md) |
| Archivio (0.4.8) | `archive_db`, `archive_store`, `archive_model`, `archive_import`, `archive_openings`, `archive_stats`, `archive_service`, `archive_recorder`, `archive_sync`, `archive_qt`, `archive_pages`, `archive_charts`, `archive_web` | SQLite solo nel thread `robochess-archive`; letture con `guarded=True` per il Fair Play. [Archivio](../archivio/GAME_ARCHIVE.md) |

## Unità e riferimenti

- Posizioni cartesiane: `Point = tuple[float, float, float]` in millimetri nel mondo della tavola; `z` verso
  l'alto, piano di gioco secondo `MotionProfile.a1` e le pendenze `file_rise_mm`/`rank_rise_mm`.
- Giunti: `JointPose` di sei valori in radianti (base, spalla, gomito, polso, rotazione pinza, pinza) nel
  riferimento ROS di `roarm_m3.xacro`; limiti in `geometry.ROS_LIMITS`.
- Montaggio sospeso (`profile.is_overhead`): la catena è ribaltata; `robotics.overhead` converte tra
  riferimento nominale del braccio e mondo.
- Tempi in secondi; angoli in gradi solo nei nomi che terminano in `_deg`.

## Flusso di una modifica

1. Leggere la voce nel [registro](../registro/README.md) e i test esistenti del modulo.
2. Scrivere prima un test che riproduca il problema (`tests/test_<area>.py`), poi correggere.
3. Prove mirate: `.\.venv\Scripts\python -m pytest -q tests\test_session.py -k nome`.
4. Regressione completa: `.\.venv\Scripts\python -m pytest -q -rs` (riportare i test saltati).
5. Aggiornare [TEST_REPORT.md](../prove/TEST_REPORT.md), registro e [CHANGELOG.md](../../CHANGELOG.md).

Marcatori pytest: `core`, `vision`, `desktop`, `overhead`, `integration`, `robotics_common`
(`pyproject.toml`). I test non usano rete né dispositivi; quelli che richiedono Stockfish o pesi neurali
vengono saltati con un motivo esplicito.

## Prestazioni

1. Misurare prima di cambiare: `python -m scripts.perf_baseline --performance-cores --runs 5 --output .local\audit\prima.json`
   (scenari `startup`, `local_game`, `planning`, `persistence`, `python_heap`). Su CPU ibride (core P ed E)
   `--performance-cores` fissa i processi sui core più veloci: senza, lo stesso caso può durare il doppio
   se Windows lo esegue su un core efficiente. Per confrontare due versioni alternare le esecuzioni
   (prima, dopo, prima, dopo) invece di misurarle a ore di distanza.
2. Profilare il punto caldo con `cProfile` e confermare la causa.
3. Per la robotica registrare le impronte: `python -m scripts.plan_fingerprint --output .local\audit\prima-fp.json`.
4. Dopo la modifica ripetere misure e impronte; le impronte devono coincidere
   ([ADR 0001](../architecture/decisions/0001-ottimizzazioni-con-impronte-identiche.md)).
5. Confrontare con `python -m scripts.perf_report --before … --after … --markdown …` e annullare la modifica
   se il guadagno non è misurabile.

## Analisi completa

- Le prove usano `tests/analysis_support.py` (motore UCI simulato, partite sintetiche) e archivi temporanei; la
  sola prova con Stockfish reale è saltata se il motore manca.
- Un cambiamento di classificazione o precisione richiede una nuova versione (`CLASSIFICATION_VERSION`,
  `ACCURACY_VERSION`) e l'aggiornamento di [MOVE_CLASSIFICATION](../analisi/MOVE_CLASSIFICATION.md) e
  [ACCURACY_METRIC](../analisi/ACCURACY_METRIC.md); un cambiamento del formato dei dati grezzi aumenta
  `ANALYSIS_FORMAT`.
- `python -m scripts.analysis_benchmark` misura i profili con Stockfish reale;
  `python -m scripts.capture_analysis --check-layout` (con `QT_SCALE_FACTOR` 1, 1.25, 1.5) verifica l'impaginazione.

## Archivio partite

- Una nuova colonna o un nuovo indice richiede una migrazione in coda a `MIGRATIONS` di `archive_db.py`, mai la
  modifica di una migrazione già pubblicata ([migrazioni](../archivio/DATABASE_MIGRATIONS.md)).
- Prove, benchmark e schermate usano solo `scripts/archive_synthetic.py`; il database in `.local/archive/` è
  personale e non si apre durante lo sviluppo.
- `python -m scripts.archive_benchmark --sizes 100 1000 10000` misura importazione, query e statistiche;
  `python -m scripts.capture_archive --check-layout` (con `QT_SCALE_FACTOR` 1, 1.25, 1.5) verifica l'impaginazione.

## Analisi statica

`python -m scripts.code_audit --markdown .local\audit\code_audit.md` segnala cicli di importazione,
importazioni inutilizzate, funzioni lunghe o complesse e definizioni senza riferimenti; con
`--module-index` e `--dependency-map` rigenera gli indici in `docs/optimization/`.

## Errori ricorrenti

- `SessionError: Risposta del robot incompatibile con la partita`: `prepare_robot` richiede che sia il turno
  del robot (`Session(..., human_color=not board.turn)`).
- `PermissionError` nel salvataggio su Windows: gestito da `game.write_json` (BUG-016); un errore
  persistente indica un file bloccato da un altro programma.
- Interfaccia lenta durante i movimenti Hybrid: il telaio ha 20 000 facce ridisegnate a ogni fotogramma
  ([debito tecnico](../optimization/TECHNICAL_DEBT.md)).
