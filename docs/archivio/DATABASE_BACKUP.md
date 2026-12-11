# Backup e ripristino dell'archivio

Sezione **Backup del database dell'archivio** nella pagina **Importa partite**. Codice:
`ArchiveStore.backup`, `auto_backup`, `restore` in [`archive_store.py`](../../robochess/archive_store.py) e
`backup_to`, `inspect_backup`, `restore_from` in [`archive_db.py`](../../robochess/archive_db.py).

## Copie

| Tipo | Nome del file in `.local/archive/backups/` | Quando |
|---|---|---|
| Manuale | `archivio-manuale-AAAAMMGG-hhmmss-mmm.sqlite3` | **Crea backup ora** |
| Automatico | `archivio-automatico-…` | all'avvio, se è trascorso l'intervallo e l'archivio non è vuoto |
| Prima del ripristino | `archivio-prima-del-ripristino-…` | sempre, prima di sostituire l'archivio |
| Prima di una migrazione | `archivio-pre-migrazione-v<versione>-…` | prima di aggiornare lo schema di un archivio esistente |

- La copia usa l'API di backup di SQLite: è coerente anche con il programma aperto e il WAL attivo. La copia è
  verificata (`integrity_check` e chiavi esterne) prima di comparire con il nome definitivo; un file esistente non
  viene mai sovrascritto.
- **Backup automatico**: attivo per impostazione predefinita, ogni 24 ore, 7 copie conservate (configurabile:
  1–720 ore, 1–100 copie). Le copie automatiche oltre il limite vengono eliminate; quelle manuali mai.
- **Esporta copia…**: stessa procedura verso un file scelto dall'utilizzatore.
- **Verifica integrità**: `PRAGMA integrity_check` e `foreign_key_check` sull'archivio aperto.

## Ripristino

1. **Ripristina…** e scelta del file (si apre la cartella dei backup).
2. Il file viene verificato senza modificarlo: intestazione SQLite, integrità, presenza dell'archivio, schema non
   più recente del programma.
3. Conferma con il numero di partite e la versione dello schema.
4. Copia di sicurezza dell'archivio corrente, poi sostituzione del contenuto, ripristino del WAL, eventuali
   migrazioni e nuova verifica d'integrità.

Il file di backup scelto non viene modificato.

## Portabilità

Il sistema di copia del progetto (`scripts/portability_archive.py`) classifica `.local/archive/` come
**riservato (F)**: archivio e backup personali non entrano nei pacchetti condivisi. Gli archivi sintetici di prova
(`.local/archive-demo/`, `.local/archive-dev/`, `.local/archive-bench/`) sono classificati come rigenerabili (E).
Per spostare l'archivio su un altro PC, usare **Esporta copia…** e poi **Ripristina…** sul nuovo PC, oppure
copiare `.local/archive/` con il programma chiuso. Vedi anche la [guida al ripristino](../guide/RESTORE_GUIDE.md).
