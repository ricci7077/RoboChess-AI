# Avanzamento audit qualità e prestazioni

Attività TASK-006: audit completo, refactoring mirato, ottimizzazione misurata e documentazione tecnica di
RoboChess AI, senza nuove funzioni e senza avviare la 0.4.8.
Riferimento: `0.4.7.post1`, commit `790f0c4`, tag locale `baseline-audit-0.4.7.post1`.
Ramo di lavoro: `codex/audit-qualita-prestazioni`, unito in `main` su richiesta dell'utilizzatore.
Risultato: revisione `0.4.7.post2` · Code Quality & Performance Edition.

## Stato per fase

| Fase | Contenuto | Stato |
|---|---|---|
| A | Identificazione ambiente, ramo, tag di riferimento | Completata |
| B | Lettura della documentazione e confronto con il codice | Completata |
| C | Inventario moduli, dipendenze, codice inutilizzato | Completata · [CODE_AUDIT](CODE_AUDIT.md), [MODULE_INDEX](MODULE_INDEX.md), [DEPENDENCY_MAP](DEPENDENCY_MAP.md) |
| D | Misure di riferimento sul codice originale | Completata · [PERFORMANCE_BASELINE](PERFORMANCE_BASELINE.md) |
| E–H | Correzioni e ottimizzazioni misurate | Completata · [REFACTORING_REPORT](REFACTORING_REPORT.md), [SECURITY_REVIEW](SECURITY_REVIEW.md) |
| I–J | Regressione completa, verifica Qt nativa, misure finali | Completata · [PERFORMANCE_COMPARISON](PERFORMANCE_COMPARISON.md), [TEST_REPORT](../prove/TEST_REPORT.md) |
| K | Documentazione | Completata · [CLAUDE.md](../../CLAUDE.md), [DEVELOPMENT_HANDOVER](../progetto/DEVELOPMENT_HANDOVER.md), [DEVELOPER_GUIDE](../guide/DEVELOPER_GUIDE.md), [architettura](../architecture/README.md), [decisioni](../architecture/decisions/README.md) |
| L | Controlli prima della pubblicazione, unione e push | Vedi [verifiche finali](#verifiche-finali) |

## Ambiente

- Windows 11 Pro, Python 3.14.8 nel `.venv`, PySide6/Qt 6.12.1, NumPy 2.5.5, OpenCV headless 5.1.0,
  python-chess 1.11.2, onnxruntime 1.32.0, piper-tts 1.9.0; `pip check` senza problemi.
- Intel i7-13700K (8 core P con 16 thread, 8 core E), 32 GB RAM, SSD NVMe. Remoto
  `https://github.com/ricci7077/RoboChess-AI.git`.
- Assenti: Stockfish, pesi neurali, CadQuery, SciPy, Vosk. Le relative misure sono **non misurate**.

## Risultati

| Area | Esito |
|---|---|
| Pianificazione | −31 / −40 % per Overhead e Hybrid, −4 / −13 % per Desktop e Laterale; traiettorie identiche bit per bit sugli 8 casi sentinella |
| Banco 3D | −41 % per fotogramma, mosse simulate −26 / −28 %, pixel identici |
| Persistenza | BUG-016 corretto: salvataggi falliti da 1–2 su 100 a 0 su 500 |
| Prove | BUG-018 corretto: prove dell'impaginazione indipendenti dai font della shell |
| Avvio, memoria, CPU a riposo | Invariati; memoria privata dominata da OpenBLAS (BUG-017, decisione all'utilizzatore) |
| Qualità | Nessun ciclo di importazione a runtime; importazioni inutilizzate rimosse; debito tecnico documentato |
| Sicurezza | Nessuna vulnerabilità sfruttabile nei percorsi esaminati; analisi delle dipendenze note non eseguita |

## File principali

- Codice: `robochess/articulated.py`, `robochess/kinematics.py`, `robochess/viewport.py`, `robochess/game.py`,
  `robochess/design.py`, `robochess/gui.py` (nome dell'edizione), importazioni in 7 file.
- Prove: `tests/test_atomic_write.py`, `tests/test_planning_equivalence.py`, `tests/conftest.py`,
  `tests/test_documentation_links.py` (ammette `CLAUDE.md` nella radice).
- Strumenti: `scripts/code_audit.py`, `scripts/perf_baseline.py`, `scripts/perf_report.py`, `scripts/plan_fingerprint.py`.
- Dati: `docs/optimization/data/` (solo scenari sintetici, senza percorsi locali).

## Verifiche finali

- Regressione completa sul codice definitivo: **642 superati, 2 falliti (BUG-013), 18 saltati** (5 Stockfish,
  10 CadQuery, 2 SciPy, 1 Vosk). [Rapporto prove](../prove/TEST_REPORT.md#audit-di-qualità-e-prestazioni--10-dicembre-2026)
- Qt nativo: 15 combinazioni di vista e finestra senza rilievi; controllo grafico a scala 1 e 1,5 senza testi troncati.
- Prima della pubblicazione: nessuna credenziale, nessun percorso o dato personale nelle differenze; file aggiunti
  sotto 25 KB; nessuna nuova dipendenza, licenze invariate.
- Pubblicazione: unione in `main` e push senza force push, su richiesta esplicita dell'utilizzatore; SHA locale e
  remoto confrontati dopo il push.

## Prossimo passo

Decidere BUG-017 (thread BLAS) e valutare le voci del [debito tecnico](TECHNICAL_DEBT.md) prima della 0.4.8.
