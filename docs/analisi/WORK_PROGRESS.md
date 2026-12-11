# Avanzamento · Advanced Game Analysis (0.4.9)

Attività TASK-008: analisi completa, revisione e spiegazione delle partite archiviate.
Ramo di lavoro: `codex/analisi-partite-0.4.9`, da `main` (`c64735d`, 0.4.8.dev0; tag locale
`baseline-analysis-0.4.8.dev0`). Versione di sviluppo: `0.4.9.dev0`; la `0.4.9` definitiva solo dopo
l'accettazione dell'utilizzatore.

Questo registro è aggiornato a ogni fase per permettere la ripresa del lavoro in caso di interruzione.

## Stato per fase

| Fase | Contenuto | Stato |
|---|---|---|
| A | Lettura dei documenti, regressione di partenza: 716 superati, 2 falliti preesistenti (BUG-013), 13 saltati, 780 s | Completata |
| B | Modello, profili, chiavi della cache (`analysis_model.py`) | Completata · commit `3d13215` |
| C | Motore dedicato, annullamento, motivo dell'arresto (`analysis_engine.py`) | Completata · commit `3d13215` |
| D | Classificazione RC-MOVE-2, Precisione RCA-1, fasi, momenti (`analysis_metrics.py`) | Completata · commit `3d13215` |
| E | Spiegazioni e temi tattici verificati (`analysis_explain.py`) | Completata · commit `3d13215` |
| F | Migrazione 3, persistenza, cache, ripresa (`archive_db.py`, `analysis_store.py`) | Completata · commit `3d13215` |
| G | Servizio, coda, priorità della partita locale, Fair Play, Riprova la mossa (`analysis_service.py`) | Completata · commit `3d13215` |
| H | Pagina Qt, barra e grafico, coda, Riprova, impostazioni, archivio, statistiche, voce, esportazioni | Completata · commit `aadbbf1` |
| I | Vista web `/analisi`, versione `0.4.9.dev0`, gestione del motore che non risponde | Completata · commit `f1e58fe` |
| J | Benchmark con Stockfish 19 reale su partite sintetiche | Completata · commit `fd6c3cf` · [benchmark](ANALYSIS_BENCHMARK.md) |
| K | Verifica grafica in Qt nativo (3 risoluzioni × 3 DPI × 4 temi), schermate sintetiche | Completata · commit `d17d826` · [prove](ANALYSIS_TEST_REPORT.md#interfaccia) |
| L | Documentazione e registri | Completata · commit `52f5678` |
| M | Regressione completa: 764 superati, 2 falliti (BUG-013), 13 saltati | Completata · commit `48f50f9` · [prove](ANALYSIS_TEST_REPORT.md#regressione) |
| N | Controlli di pubblicazione, push del ramo e, su richiesta dell'utilizzatore, avanzamento rapido di `main` | Vedi [pubblicazione](ANALYSIS_TEST_REPORT.md#pubblicazione) |

## Documenti

[ADVANCED_GAME_ANALYSIS](ADVANCED_GAME_ANALYSIS.md) · [ANALYSIS_ARCHITECTURE](ANALYSIS_ARCHITECTURE.md) ·
[ANALYSIS_DATABASE](ANALYSIS_DATABASE.md) · [MOVE_CLASSIFICATION](MOVE_CLASSIFICATION.md) ·
[ACCURACY_METRIC](ACCURACY_METRIC.md) · [ENGINE_ANALYSIS_PROFILES](ENGINE_ANALYSIS_PROFILES.md) ·
[TACTICAL_EXPLANATIONS](TACTICAL_EXPLANATIONS.md) · [ANALYSIS_TEST_REPORT](ANALYSIS_TEST_REPORT.md) ·
[ANALYSIS_BENCHMARK](ANALYSIS_BENCHMARK.md)

## Decisioni

- Processo Stockfish **dedicato** all'analisi, separato dall'esecutore condiviso della partita: la partita locale
  non aspetta mai un'analisi; l'analisi cede il motore interrompendo la ricerca in corso.
- Una ricerca per passo, salvata subito: pausa, annullamento, Fair Play e chiusura imprevista perdono al massimo
  la ricerca in corso.
- Le metriche si ricalcolano dai dati grezzi: un cambio di formula non richiede nuove ricerche.
- Classificazione identica all'Allenatore; le situazioni dei matti e delle posizioni compromesse sono
  informazioni aggiuntive, non nuove etichette.

## Funzioni secondarie non realizzate

Nessuna funzione obbligatoria è stata omessa. Restano fuori, come previsto, il centro di allenamento e i
puzzle (preparati solo i dati), qualsiasi stima di Elo e l'analisi automatica dell'intero archivio.
