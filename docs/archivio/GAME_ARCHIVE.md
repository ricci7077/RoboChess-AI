# Archivio partite

RoboChess AI 0.4.8 raccoglie in un unico archivio locale le partite giocate e importate:

- partite locali contro Stockfish: digitali, in simulazione robotica e con scacchiera fisica tramite webcam;
- partite Lichess giocate in RoboChess, anche con la scacchiera fisica;
- partite importate da Lichess, Chess.com, file PGN e vecchi salvataggi JSON di RoboChess.

L'archivio è un database SQLite in `.local/archive/` ([schema](DATABASE_SCHEMA.md)), mai pubblicato né condiviso.

## Architettura

```mermaid
flowchart LR
    subgraph Qt["Thread dell'interfaccia (Qt)"]
        MW[MainWindow] --> AC[ArchiveController<br/>archive_qt.py]
        AC --> GP[Le mie partite<br/>riproduzione]
        AC --> PG[Statistiche · Profili · Importa<br/>archive_pages.py]
        AC --> DP[Pannello Dashboard]
        AC --> REC[LocalRecorder<br/>archive_recorder.py]
        PG --> JOBS[Lavori di importazione<br/>archive_sync.py]
        JOBS --> API[LichessAPI · ChessComAPI<br/>online_providers.py]
    end
    subgraph W["Thread robochess-archive"]
        SVC[ArchiveService] --> ST[ArchiveStore<br/>archive_store.py]
        ST --> DB[(SQLite WAL<br/>archive_db.py)]
        ST --> ECO[Dataset ECO<br/>archive_openings.py]
        STATS[ArchiveStatistics<br/>archive_stats.py] --> ST
        IMP[Conversioni<br/>archive_import.py] --> ST
    end
    AC -- ArchiveClient.call --> SVC
    SVC -- risultato tramite segnale Qt --> AC
    WEB[Vista web /archivio<br/>archive_web.py] -- sola lettura --> SVC
    FP{{fair_play.py}} -. blocca letture, pagine, voce, web .-> AC
```

| Livello | Moduli | Responsabilità |
|---|---|---|
| Database | `archive_db.py` | connessioni, migrazioni, integrità, backup, ripristino |
| Dati | `archive_model.py`, `archive_store.py` | `GameRecord`, validazione, salvataggio, duplicati, filtri, profili |
| Aperture | `archive_openings.py`, `data/eco_openings.tsv.gz` | classificazione ECO per posizione |
| Statistiche | `archive_stats.py` | aggregazioni SQL con gli stessi filtri dell'elenco |
| Importazione | `archive_import.py`, `archive_sync.py` | PGN, JSON, Lichess, Chess.com; lavori annullabili |
| Servizio | `archive_service.py` | thread unico proprietario della connessione, ponte verso Qt |
| Interfaccia | `archive_qt.py`, `archive_pages.py`, `archive_charts.py` | pagine, grafici, riproduzione |
| Web | `archive_web.py` | pagina `/archivio` in sola lettura |

`MainWindow` crea il controller, aggiunge le pagine e inoltra pochi eventi (tick, sostituzione della partita, Fair
Play, tema); la logica dell'archivio non è in `gui.py`.

## Navigazione

Gruppo **Archivio** nella barra laterale: **Le mie partite**, **Statistiche**, **Profili giocatori**,
**Importa partite**. La Dashboard mostra il numero di partite archiviate, le ultime quattro, la sequenza degli
ultimi risultati, il rating della piattaforma scelta (solo valori presenti nelle partite) e i collegamenti rapidi.

## Le mie partite

- Colonne: data, avversario, colore, provenienza, apertura, rating (tuo / avversario), risultato, mosse,
  modalità, analisi. Clic sull'intestazione per ordinare.
- Caricamento progressivo a pagine di 100 righe: l'elenco non carica mai l'intero archivio in memoria.
- Filtri combinabili: testo libero, profilo, provenienza, risultato, colore, cadenza, periodo e, in **Altri filtri**,
  avversario, apertura, ECO, controllo di tempo, rating minimo e massimo, classificata, modalità, analisi, stato.
  I filtri si applicano dopo 250 ms senza bloccare l'interfaccia; **Azzera filtri** li riporta allo stato iniziale.
- Anteprima della posizione finale e dettagli; azioni: **Riproduci**, **Apri nell'Allenatore**, **Esporta PGN…**,
  **Leggi riepilogo**, **Riprendi partita** (partite locali interrotte), **Associa al profilo…**, note personali.
- Selezione multipla: **Esporta selezionate…**, **Esporta filtrate…**, **Elimina…** con conferma (note e analisi
  collegate vengono eliminate; i file importati restano intatti).
- Messaggi chiari ad archivio vuoto o senza risultati. Nessuna partita dimostrativa viene mostrata come reale.

## Riproduzione

Scacchiera di sola lettura, indipendente dalla partita in corso e senza alcun collegamento al robot:
inizio, mossa precedente, riproduzione automatica (da 3 s a 0,3 s per mossa), mossa successiva, fine, rotazione;
cronologia in notazione italiana, informazioni della partita e annotazioni del PGN per ogni posizione.
**Apri nell'Allenatore** apre la partita nella revisione dell'Allenatore sulla posizione mostrata.

## Allenatore e analisi

Le analisi richieste nell'Allenatore su una partita aperta dall'archivio vengono salvate con posizione (FEN),
semimossa, motore, parametri (azione, profondità, tempo, livello, varianti), profondità raggiunta, valutazione,
mossa migliore, variante principale e spiegazione italiana. Non esiste un'analisi automatica dell'intera partita né
una metrica di accuratezza calcolata da RoboChess: arriveranno con la 0.4.9.

## Voce

**Leggi riepilogo** (partita o statistiche) usa il motore vocale locale configurato, offline. Durante una partita
online la categoria «archivio» è bloccata come i commenti dell'Allenatore.

## Fair Play

Durante una partita online contro persone (`fair_play.active`):

- le quattro pagine dell'archivio vengono svuotate e mostrano `PARTITA ONLINE — FAIR PLAY ATTIVO`;
- ogni lettura dell'archivio richiesta dall'interfaccia viene rifiutata; un risultato già in viaggio viene scartato;
- esportazioni, riproduzione, Allenatore, voce «archivio», riepilogo in Dashboard e vista web `/archivio` sono
  bloccati;
- resta attivo solo il salvataggio passivo delle partite (la partita online viene archiviata dopo la conclusione
  confermata dal server). Una disconnessione non riattiva l'assistenza.

## Vista web locale

`http://127.0.0.1:<porta>/archivio` nel server locale della configurazione robotica: riepilogo, ultime 30 partite,
aperture e rating del profilo attivo. Solo lettura (le richieste POST ricevono 405), mai esposta su altre
interfacce di rete, senza note personali, percorsi o credenziali; durante una partita online risponde 423.
