# Migrazioni del database dell'archivio

Le migrazioni sono elencate in `MIGRATIONS` in [`robochess/archive_db.py`](../../robochess/archive_db.py) come
`(versione, descrizione, istruzioni SQL)`. La versione corrente è `SCHEMA_VERSION`.

## Regole

1. Una migrazione pubblicata non si modifica: ogni cambiamento aggiunge una nuova versione.
2. Ogni versione è applicata in una sola transazione `BEGIN IMMEDIATE`: o tutte le istruzioni, o nessuna.
3. La versione è registrata sia in `PRAGMA user_version` sia nella tabella `schema_migrations` (data e descrizione).
4. Prima di migrare un archivio **esistente**, `ArchiveStore.open` crea un backup `archivio-pre-migrazione-v<versione>-…`.
5. Un archivio con schema più recente del programma non viene aperto: compare un messaggio che chiede di aggiornare
   RoboChess. Nessun dato viene toccato.
6. Il ripristino di un backup con schema più vecchio applica le migrazioni mancanti dopo la copia.

## Storico

| Versione | Revisione | Contenuto |
|---|---|---|
| 1 | 0.4.8 | Schema iniziale: profili, nomi utente collegati, aperture, importazioni, partite, rating, analisi, stato delle sincronizzazioni, impostazioni |
| 2 | 0.4.8 | Indice di copertura `games_statistics` per le statistiche: con 10 000 partite il rapporto completo scende da circa 410 a circa 200 ms (vedi [prove](ARCHIVE_TEST_REPORT.md#prestazioni)) |
| 3 | 0.4.9 | Analisi completa: `position_evals`, `analysis_runs`, `run_positions` (con trigger di pulizia), `analysis_plies`, `analysis_attempts`. Nessuna tabella esistente modificata. Prove `tests/test_analysis_store.py` (migrazione da schema 2 sintetico con backup, interruzione). [Dettagli](../analisi/ANALYSIS_DATABASE.md) |
| 4 | 0.4.9.dev1 | Modalità di gioco e difficoltà Elo: colonne `engine_level`, `engine_elo`, `engine_strength` (CHECK) e `robot_configuration` in `games`, indice `games_engine_strength`. Solo `ALTER TABLE … ADD COLUMN`: le partite esistenti restano invariate, con colonne nulle. Prova `tests/test_game_modes.py` (migrazione da schema 3 sintetico con backup e controllo d'integrità). [Difficoltà](../gioco/ENGINE_DIFFICULTY.md#archivio-schema-4) |

## Aggiungere una migrazione

```python
MIGRATIONS = (
    (1, "Schema iniziale dell'archivio 0.4.8", (...)),
    (2, "Descrizione in italiano", (
        "ALTER TABLE games ADD COLUMN ...",
        "CREATE INDEX ...",
    )),
)
```

Aggiungere una prova in `tests/test_archive_store.py` che apra un archivio della versione precedente con dati
sintetici, verifichi il backup pre-migrazione e i dati dopo la migrazione (vedi
`test_new_migration_backs_up_existing_archive_first`, `test_archive_from_a_newer_version_is_refused` e `test_failed_migration_leaves_previous_schema`).
