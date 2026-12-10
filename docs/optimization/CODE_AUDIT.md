# Audit del codice

Audit TASK-006 del 10 dicembre 2026 su RoboChess AI `0.4.7.post1`, commit `790f0c4`
(tag locale `baseline-audit-0.4.7.post1`), ramo `codex/audit-qualita-prestazioni`.
Analisi riproducibile con `python -m scripts.code_audit`; misure con `scripts/perf_baseline.py`.

## Ambiente

Windows 11 Pro 10.0.26300, Intel i7-13700K (16 core, 24 thread logici), 32 GB RAM, SSD NVMe.
Python 3.14.8, PySide6/Qt 6.12.1, NumPy 2.5.5 (OpenBLAS), OpenCV headless 5.1.0, python-chess 1.11.2,
onnxruntime 1.32.0, piper-tts 1.9.0. `pip check`: nessun conflitto. Stockfish e pesi neurali non presenti in
`.local/`: le metriche del motore e dell'inferenza sono **non misurate**.

## Dimensioni

| Cartella | File | Righe | Righe di codice |
|---|---:|---:|---:|
| robochess | 68 | 25 960 | 23 180 |
| scripts (con i 4 strumenti nuovi) | 65 | 9 786 | 8 509 |
| tests (con i 2 file di test nuovi) | 54 | 12 437 | 10 616 |

Il pacchetto contiene 176 classi e 1448 funzioni; 91 funzioni superano 60 righe o complessità 20.
Mappa completa: [MODULE_INDEX.md](MODULE_INDEX.md) · dipendenze: [DEPENDENCY_MAP.md](DEPENDENCY_MAP.md).

## Architettura

- **Cicli di importazione a tempo di esecuzione:** nessuno. Due cicli esistono solo nelle annotazioni
  (`geometry ↔ robotics.hybrid`, `live_vision ↔ neural_vision ↔ optics`), senza effetti.
- **Importazioni pigre:** usate in modo coerente per librerie pesanti o facoltative (onnxruntime, LiteRT,
  CadQuery, Piper, Vosk, sounddevice) e per le rotte composte, riducendo l'avvio.
- **Fonte unica della verità:** la posizione ufficiale è `game.Game` (python-chess); l'inventario fisico è
  `inventory.PhysicalInventory`; il profilo robotico è `geometry.MotionProfile`, immutabile; Fair Play è
  `fair_play.fair_play`. La scrittura dei file passa da `game.write_json` in tutto il pacchetto.
- **Stato globale:** limitato al blocco Fair Play (voluto) e alle cache `lru_cache` di mesh e profili,
  con chiavi immutabili.
- **Classi grandi:** `MainWindow` (3005 righe), `VisionPanel` (1678), `OnlinePanel` (999),
  `OnlineController` (745). Sono controller dell'interfaccia; il refactoring non è giustificato dai tempi
  misurati ed è annotato nel [debito tecnico](TECHNICAL_DEBT.md).
- **Funzioni più complesse:** `session.resolve_move` (complessità 80), `robotics/web.RobotWebView.__init__` (79),
  `geometry.MotionProfile.__post_init__` (78), `articulated.obstacle_check` (76), `gui.MainWindow.refresh` (62).

## Qualità

| Controllo | Esito |
|---|---|
| Importazioni inutilizzate | 11 nomi in 7 file, più `QPolygonF` dopo l'ottimizzazione del disegno: rimossi. Ora nessuna. |
| Definizioni senza riferimenti | `reachability.rank_mounts`, strumento di campagna: conservato e documentato. |
| Codice duplicato o obsoleto | Nessun modulo duplicato. Gli script storici e diagnostici restano in `scripts/` (vedi indice). |
| Eccezioni nascoste | Nessun `except` che nasconda errori di salvataggio o pianificazione nei percorsi esaminati; gli errori arrivano all'interfaccia come messaggi. |
| Code e memoria | Code limitate (`deque(maxlen=…)`) per eventi, log diagnostici, voce, misure della visione e scia del braccio. |
| Thread e processi | Un executor a un thread per ciascuno di motore/preflight, campagne hardware e visione; server web su thread demone; chiusura ordinata in `MainWindow.closeEvent` con annullamento dei lavori. |
| Persistenza | Scrittura atomica ovunque; un difetto su Windows corretto (BUG-016). |

## Prestazioni: punti caldi misurati

Valori della misura di riferimento senza vincolo ai core P; il confronto prima/dopo valido è in
[PERFORMANCE_COMPARISON.md](PERFORMANCE_COMPARISON.md).

| Scenario | Misura di riferimento | Causa |
|---|---|---|
| Cattura `e4d5` Overhead stampato | 56,6 s (mediana su 3, rifiutata) | Controllo collisioni con overhead NumPy su 3 scatole; `np.cross` nella cinematica. |
| Cattura `e4d5` Hybrid | 29,5 s | Telaio di 108 scatole più diagonali, molte pose candidate. |
| Mossa simulata nella partita locale | CPU 96–99 % di un core per 3 s | Disegno del banco 3D: circa 30 ms per fotogramma con un timer a 25 ms. |
| Memoria privata impegnata | 894 MiB a finestra pronta, working set 174 MiB | Circa 740 MiB sono buffer dei 24 thread OpenBLAS creati all'importazione di NumPy. |
| Avvio | 0,49 s importazione + 0,54 s finestra | Nessun singolo responsabile dominante (stili Qt 54 ms, verifica ottica sintetica 48 ms). |
| CPU a riposo | 0,6–1,4 % di un core | Timer dei pannelli, trascurabile. |

Interventi e risultati: [REFACTORING_REPORT.md](REFACTORING_REPORT.md) ·
[PERFORMANCE_BASELINE.md](PERFORMANCE_BASELINE.md) · [PERFORMANCE_COMPARISON.md](PERFORMANCE_COMPARISON.md) ·
sicurezza: [SECURITY_REVIEW.md](SECURITY_REVIEW.md).

## Documentazione e codice

- README, ARCHITECTURE e PROJECT_HANDOVER descrivono correttamente moduli, avvio e regole.
- `CODEX_HANDOVER.md` non esiste più: il contenuto è confluito in `PROJECT_HANDOVER.md`.
- Mancava un'introduzione per assistenti diversi da Codex: aggiunti [CLAUDE.md](../../CLAUDE.md) e
  [DEVELOPMENT_HANDOVER.md](../progetto/DEVELOPMENT_HANDOVER.md).
- Non documentati prima dell'audit: dipendenza dei percorsi `.local` dalla cartella corrente, copia
  installata del pacchetto nel `.venv`, dipendenza del rapporto strutturale dai thread BLAS.
