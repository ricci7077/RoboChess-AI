# Dati dell'analisi nel database · schema 3

La migrazione 3 «Analisi completa delle partite 0.4.9» aggiunge cinque tabelle all'archivio SQLite
(`robochess/archive_db.py`). Non modifica tabelle esistenti, non tocca i PGN e conserva le analisi dell'Allenatore
(`analyses`). Regole generali e storico: [migrazioni](../archivio/DATABASE_MIGRATIONS.md).

```mermaid
erDiagram
    games ||--o{ analysis_runs : "ON DELETE CASCADE"
    games ||--o{ analysis_attempts : "ON DELETE CASCADE"
    analysis_runs ||--o{ run_positions : "ON DELETE CASCADE"
    analysis_runs ||--o{ analysis_plies : "ON DELETE CASCADE"
    position_evals ||--o{ run_positions : "eval_id"
```

| Tabella | Contenuto |
|---|---|
| `position_evals` | Cache delle valutazioni grezze: `position_key`, `params_key`, FEN, profondità, seldepth, nodi, tempo, motivo dell'arresto, esito terminale, linee MultiPV in JSON (mosse UCI, cp o matto, profondità, WDL). Unica per `(position_key, params_key)`. |
| `analysis_runs` | Un'esecuzione per partita e insieme di parametri: impronta della partita, profilo, parametri, nome e SHA-256 di Stockfish, formato, versioni di classificazione e precisione, stato, posizioni totali/fatte/riusate, riepilogo JSON, messaggio, date. Unica per `(game_id, params_key)`. |
| `run_positions` | Collegamento semimossa → valutazione, con l'indicazione del riuso dalla cache. |
| `analysis_plies` | Risultato per semimossa: classificazione, situazione, perdita in cp e in punteggio atteso, precisione, fase, momento, temi verificati. |
| `analysis_attempts` | Tentativi di Riprova la mossa (facoltativi): posizione, parametri, mossa, giudizio, accettato. |

Il trigger `run_positions_release` elimina le valutazioni non più collegate a nessuna esecuzione, anche quando
l'eliminazione avviene a cascata dalla partita. Stati ammessi: `queued`, `running`, `paused`, `partial`,
`completed`, `failed`, `cancelled`.

## Chiavi della cache

- `position_key`: SHA-256 di EPD + contatore delle semimosse senza cattura né mossa di pedone + EPD delle posizioni
  dall'ultima mossa irreversibile (ripetizioni). Il numero della mossa non conta: trasposizioni identiche si
  riusano, posizioni uguali con storico di ripetizione diverso no.
- `params_key`: SHA-256 di nome e impronta del motore, formato dei dati (`ANALYSIS_FORMAT = 1`) e parametri del
  profilo (profondità, tempo, nodi, MultiPV, thread, Hash). Un cambio di motore o di parametri impone un nuovo
  calcolo. Le versioni di classificazione e precisione non entrano nella chiave perché le metriche si ricalcolano
  dai dati grezzi.
- `game_hash`: impronta di posizione iniziale e mosse; se la partita cambia, l'esecuzione viene azzerata.

## Migrazione e ripristino

Su un archivio esistente `ArchiveStore.open` crea prima la copia `archivio-pre-migrazione-v3-…` nella cartella dei
backup, poi applica la migrazione in una transazione `BEGIN IMMEDIATE`. Se la migrazione si interrompe, l'archivio
resta allo schema 2 intatto e viene ritentata all'avvio successivo (prova
`test_interrupted_migration_keeps_schema_two_and_can_be_repeated` in `tests/test_analysis_store.py`). Per tornare allo stato precedente
basta ripristinare la copia pre-migrazione dalla pagina Importa partite → Backup; una versione di RoboChess
precedente alla 0.4.9 rifiuta un archivio di schema 3 senza modificarlo.

## Eliminazione

«Elimina analisi…» rimuove, dopo conferma, esecuzioni e tentativi delle partite scelte; partita, PGN, note e
analisi dell'Allenatore restano. L'eliminazione di una partita rimuove a cascata anche le sue analisi.
