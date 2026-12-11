# Avanzamento · Game Archive & Player Statistics (0.4.8)

Attività TASK-007: archivio unificato delle partite, profili giocatori, importazioni e statistiche.
Ramo di lavoro: `codex/archivio-partite-0.4.8`, da `main` (`b1d5241`, 0.4.7.post2).
Versione di sviluppo: `0.4.8.dev0`; la `0.4.8` definitiva solo dopo l'accettazione dell'utilizzatore.

Questo registro è aggiornato a ogni fase per permettere la ripresa del lavoro in caso di interruzione.

## Stato per fase

| Fase | Contenuto | Stato |
|---|---|---|
| A | Analisi del progetto, regressione di partenza (642 superati, 2 falliti preesistenti BUG-013, 18 saltati) | Completata |
| B | Schema SQLite, migrazioni, backup e ripristino (`archive_db.py`) | Completata · commit `3bbc3be` |
| C | Modello, store, aperture ECO, statistiche (`archive_model/store/openings/stats.py`) | Completata · commit `3bbc3be` |
| D | Importazione PGN e salvataggi JSON (`archive_import.py`) | Completata · commit `3bbc3be` |
| E | Servizio in background, salvataggio automatico, Lichess e Chess.com (`archive_service/recorder/sync.py`) | Completata · commit `8022a59` |
| F | Grafici Qt (`archive_charts.py`) | Completata · commit `b53bf97` |
| G | «Le mie partite», riproduzione, Dashboard, controller (`archive_qt.py`) | Completata · commit `b53bf97` |
| H | Statistiche, Profili, Importa e backup (`archive_pages.py`) | Completata · commit `b53bf97` |
| I | Integrazione nella finestra, Fair Play, voce, Allenatore, vista web `/archivio` | Completata · commit `b53bf97` |
| J | Benchmark 100 / 1 000 / 10 000 partite, indice delle statistiche (migrazione 2), reimportazione rapida | Completata · [prestazioni](ARCHIVE_TEST_REPORT.md#prestazioni) |
| K | Verifica grafica: 4 temi × 3 risoluzioni × 8 viste × 3 DPI senza rilievi, schermate sintetiche | Completata · [interfaccia](ARCHIVE_TEST_REPORT.md#interfaccia) |
| L | Documentazione e registri | Completata |
| M | Controlli di pubblicazione, push del ramo (senza unione in `main`) | Vedi [verifiche finali](ARCHIVE_TEST_REPORT.md#pubblicazione) |

## Documenti

[GAME_ARCHIVE](GAME_ARCHIVE.md) · [PLAYER_STATISTICS](PLAYER_STATISTICS.md) ·
[DATABASE_SCHEMA](DATABASE_SCHEMA.md) · [DATABASE_MIGRATIONS](DATABASE_MIGRATIONS.md) ·
[GAME_IMPORT](GAME_IMPORT.md) · [DATABASE_BACKUP](DATABASE_BACKUP.md) · [ARCHIVE_TEST_REPORT](ARCHIVE_TEST_REPORT.md)

## Come riprendere

1. `git status --short --branch` sul ramo `codex/archivio-partite-0.4.8`; confrontare con `origin` se pubblicato.
2. Eseguire `.\.venv\Scripts\python -m pytest -q tests\test_archive_store.py tests\test_archive_import.py
   tests\test_archive_stats.py tests\test_archive_service.py tests\test_archive_gui.py`.
3. Proseguire dalla prima fase non completata della tabella; non avviare la 0.4.9.
