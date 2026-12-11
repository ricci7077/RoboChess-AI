# Schema del database dell'archivio

Database SQLite locale (modulo standard `sqlite3`, nessun server), versione dello schema **4** (dalla 0.4.9.dev1; le tabelle dell'analisi completa, schema 3, sono descritte in
[ANALYSIS_DATABASE.md](../analisi/ANALYSIS_DATABASE.md)).
Percorso predefinito: `.local/archive/robochess-archive.sqlite3`, backup in `.local/archive/backups/`.
La cartella `.local/` è esclusa da Git e classificata come riservata dal sistema di portabilità.

Definizione: [`robochess/archive_db.py`](../../robochess/archive_db.py) (`MIGRATIONS`). Le query sono sempre
parametrizzate (`?`); i filtri testuali usano `LIKE … ESCAPE '\'` con i caratteri speciali protetti.

## Connessioni

- Una connessione per thread (`connect`), mai condivisa: l'archivio vive nel thread `robochess-archive` di
  [`ArchiveService`](../../robochess/archive_service.py); i backup aprono connessioni proprie.
- `PRAGMA journal_mode = WAL`, `synchronous = NORMAL`, `foreign_keys = ON`, `busy_timeout = 10000`.
- Transazioni esplicite `BEGIN IMMEDIATE` (`transaction`); `save_many` usa un `SAVEPOINT` per partita, così
  una partita non valida non annulla le altre del lotto.

## Diagramma

```mermaid
erDiagram
    profiles ||--o{ platform_accounts : "nomi utente pubblici"
    profiles ||--o{ games : "partite associate"
    profiles ||--o{ rating_history : ""
    openings ||--o{ games : "apertura"
    imports ||--o{ games : "importata da"
    games ||--o| rating_history : "rating prima della partita"
    games ||--o{ analyses : "posizioni analizzate"
    games ||--o{ analysis_runs : "analisi complete (schema 3)"
    games ||--o{ analysis_attempts : "Riprova la mossa (schema 3)"
```

## Tabelle

| Tabella | Contenuto | Vincoli principali |
|---|---|---|
| `schema_migrations` | versione, descrizione, data delle migrazioni applicate | chiave `version` |
| `profiles` | profili locali (nome, date) | `name_key` unico (nome normalizzato, senza maiuscole) |
| `platform_accounts` | nomi utente **pubblici** Lichess/Chess.com collegati a un profilo | `UNIQUE(platform, username_key)`, cancellazione a cascata col profilo |
| `openings` | aperture usate dalle partite: ECO, nome, famiglia, variante | `UNIQUE(eco, name)`, ECO `[A-E][0-9][0-9]` o nullo |
| `imports` | storico delle importazioni con conteggi e stato | `kind` e `status` enumerati |
| `games` | una riga per partita (vedi sotto) | `uid` unico; `(platform, platform_game_id)` unico se presente |
| `rating_history` | rating fornito dalla piattaforma per la partita | una riga per partita (`game_id` unico) |
| `analyses` | analisi di posizioni (motore, parametri, profondità, valutazione, variante, spiegazione) | `UNIQUE(game_id, ply, engine, parameters)` |
| `sync_state` | cursore delle importazioni incrementali per account | `UNIQUE(platform, username_key)` |
| `archive_settings` | impostazioni JSON (profilo attivo, backup automatico) | chiave testuale |

Nessuna tabella contiene password, token, cookie o percorsi di credenziali.

## Tabella `games`

| Gruppo | Colonne | Note |
|---|---|---|
| Identità | `uid`, `platform` (`local`, `lichess`, `chesscom`, `other`), `platform_game_id`, `source`, `source_ref`, `fingerprint` | vedi [riconoscimento dei duplicati](GAME_IMPORT.md#duplicati) |
| Modalità | `mode`: `digital`, `simulation`, `physical`, `online`, `online_physical`, `imported` | |
| Profilo | `profile_id` (nullo se non attribuibile), `user_color` | mai assegnati in caso di ambiguità |
| Giocatori | `white_name`, `black_name`, `opponent_name`, `opponent_key`, `opponent_kind` (`engine`/`human`), rating, variazioni, provvisorio | i dati mancanti restano nulli |
| Esito | `result` (`1-0`, `0-1`, `1/2-1/2`, `*`), `user_outcome` (`win`, `draw`, `loss` o nullo), `termination`, `completion` | `completion`: `completed`, `interrupted`, `aborted`, `in_progress` |
| Cadenza | `time_initial_s`, `time_increment_s`, `time_control`, `time_category`, `rated` | categoria con la stima Lichess: iniziale + 40 × incremento |
| Date | `started_at`, `ended_at` (UTC ISO 8601), `sort_date`, `imported_at`, `updated_at` | date sconosciute: nulle; `sort_date` usa la data d'importazione solo per l'ordinamento |
| Mosse | `ply_count`, `initial_fen` (nullo = posizione iniziale), `moves_uci`, `final_fen`, `pgn` | mosse verificate con python-chess prima del salvataggio |
| Apertura | `opening_id`, `opening_source` (`platform`/`eco_dataset`), `opening_ply` | |
| Avversario Stockfish (schema 4) | `engine_level`, `engine_elo`, `engine_strength` (`native`, `experimental`, `unlimited`, `skill`, `variable`), `robot_configuration` | Elo **obiettivo dell'avversario**, mai il rating dell'utilizzatore; nulli nelle partite precedenti. [Difficoltà](../gioco/ENGINE_DIFFICULTY.md#archivio-schema-4) |
| Altro | `site_url`, `engine_name`, `engine_skill` (0–20, non è un rating), `notes`, `import_id`, `extra` (JSON) | `extra` conserva intestazioni PGN non mappate e metadati di piattaforma; `extra.engine` i parametri di ricerca, il seme e i cambi di livello e di modalità |

Le mosse sono una stringa UCI nella riga della partita: una tabella per mossa non serve alle funzioni della 0.4.8 e
moltiplicherebbe le righe per 80; una tabella delle posizioni potrà essere aggiunta con una migrazione nella 0.4.9.

## Indici

`games_platform_identity` (parziale e unico), `games_fingerprint`, `games_profile_date`, `games_date`,
`games_platform_date`, `games_opening`, `games_opponent`, `games_category`, `games_completion_outcome`,
`games_source_ref`, `games_statistics` (copertura delle colonne usate dalle statistiche, migrazione 2),
`games_engine_strength` (statistiche per livello, migrazione 4),
`rating_history_series`, `analyses_game`, `platform_accounts_profile`, `openings_family`.
Gli indici coprono l'elenco ordinato per data e per profilo, i filtri più comuni e il riconoscimento dei duplicati;
le misure sono in [ARCHIVE_TEST_REPORT](ARCHIVE_TEST_REPORT.md#prestazioni).
