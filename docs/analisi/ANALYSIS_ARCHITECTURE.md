# Architettura dell'analisi completa

Moduli separati per motore, metriche, persistenza, servizio, interfaccia ed esportazione. Nessuna logica in
`MainWindow`, che si limita a creare `AnalysisController` e a inoltrare tema, Fair Play e chiusura.

```mermaid
flowchart LR
    UI["analysis_qt.AnalysisPage<br/>(thread Qt)"] -- enqueue / pause / cancel --> W["analysis_service.AnalysisWorker<br/>thread robochess-analysis"]
    W -- evaluate --> E["analysis_engine.AnalysisEngine<br/>1 processo Stockfish dedicato"]
    W -- submit --> S["archive_service.ArchiveService<br/>thread robochess-archive"]
    S --> DB[("SQLite schema 3<br/>.local/archive")]
    W -- Bridge.event (Signal) --> UI
    UI -- ArchiveClient.call(guarded) --> S
    M["analysis_metrics<br/>funzioni pure"] --> W
    M --> UI
    X["analysis_explain"] --> UI
    P["analysis_export"] --> UI
    FP["fair_play.py"] -. blocca .-> W
    FP -. blocca .-> UI
    FP -. 423 .-> WEB["analysis_web /analisi"]
```

| Modulo | Responsabilità |
|---|---|
| `analysis_model.py` | Profili, chiavi della cache (`position_key`, `params_key`, `game_hash`), linee e valutazioni grezze, validazione della partita (`GameInput.boards`). |
| `analysis_engine.py` | Processo UCI dedicato: avvio con timeout, `Threads`/`Hash`/`UCI_ShowWDL`, MultiPV, annullamento tramite `SearchCancellation`, motivo dell'arresto, chiusura dopo 30 s di inattività, impronta SHA-256 dell'eseguibile. |
| `analysis_metrics.py` | Classificazione RC-MOVE-2, Precisione RCA-1, perdita media, fasi, momenti decisivi. Funzioni pure. |
| `analysis_explain.py` | Spiegazioni e temi tattici verificati, riepilogo testuale e vocale. |
| `analysis_store.py` | Esecuzioni, cache delle valutazioni, salvataggio progressivo, ripresa, tentativi, riepiloghi per le statistiche. Gira solo nel thread dell'archivio. |
| `analysis_service.py` | Coda, priorità, pausa, ripresa, annullamento, cessione del motore alla partita locale, Fair Play, Riprova la mossa. |
| `analysis_widgets.py` | Barra e grafico della valutazione (`QPainter`, temi, accessibilità). |
| `analysis_qt.py` | Pagina, coda, profilo personalizzato, impostazioni, voce, esportazioni, collegamento con archivio e Fair Play. |
| `analysis_export.py` | PGN annotato, CSV, JSON, HTML (anche base del PDF). |
| `analysis_web.py` | Vista web locale in sola lettura. |

## Thread e motore

- Il thread Qt non esegue mai ricerche né query: la pagina usa `ArchiveClient.call(..., guarded=True)` e il
  servizio pubblica eventi tramite un `Signal` (`Bridge.event`), scartati se il Fair Play è attivo.
- `AnalysisWorker` ha un solo thread (`robochess-analysis`) e un solo processo Stockfish, separato
  dall'esecutore condiviso «stockfish» della partita locale, dell'Allenatore e della pianificazione robotica.
  In questo modo una partita in corso non attende mai la fine di un'analisi lunga.
- Ogni passo esegue **una** ricerca. Prima di ogni passo il lavoratore verifica pausa, Fair Play e
  `hold()`: il controller imposta `hold` quando la finestra calcola una mossa (`window.future`) o una
  pianificazione (`window.preflight`) e interrompe la ricerca in corso (`preempt`). L'analisi riprende da sola.
- Le richieste di Riprova la mossa hanno priorità e interrompono la ricerca della coda.
- Ogni ricerca entra in `fair_play.calculation(cancel)`: l'attivazione del blocco annulla la ricerca, chiude il
  processo e sospende la coda (motivo `fair_play`); al rilascio la coda riparte. Una pausa decisa
  dall'utilizzatore non viene tolta dal rilascio del Fair Play.

## Flusso di un'analisi

1. `_load`: lettura protetta della partita, validazione delle mosse (mossa illegale → errore esplicito con il
   numero di semimossa), chiavi delle posizioni, identità del motore, `params_key`, `open_run` (riprende
   l'esecuzione esistente con gli stessi parametri o la azzera se la partita è cambiata).
2. Riuso: posizioni già collegate a questa esecuzione e valutazioni compatibili della cache (stessa posizione con
   storico rilevante, stesso motore, stessi parametri e formato). Con «Nuova analisi» la cache è ignorata e
   sovrascritta.
3. `_search`: una posizione per volta, salvata subito (`save_positions`); un rapporto provvisorio al massimo ogni
   0,4 s.
4. `_complete`: metriche, temi, righe `analysis_plies`, riepilogo; stato `completed` solo se tutte le posizioni
   sono valutate, altrimenti `partial`.

All'avvio `mark_interrupted` porta a `partial` le esecuzioni rimaste `running`/`queued` dopo una chiusura
imprevista: si riprendono con «Analizza partita completa» senza ripetere le posizioni salvate.

## Coda

Stati: In coda, Caricamento, In corso, In attesa del motore, Sospesa, Sospesa · Fair Play, Completata, Già
analizzata, Annullata, Errore. Si possono riordinare e annullare le voci; una sola partita è in esecuzione. Non
esiste un'analisi automatica dell'intero archivio: si aggiungono solo partite scelte o, se attivata, le partite
appena concluse.

## Integrazione con l'archivio

`ArchiveController.saved_hooks` riceve `(tipo, id, conclusa)` dopo i salvataggi automatici (partite locali e
online confermate dal server); `AnalysisController.auto_enqueue` decide in base all'impostazione. `ArchiveStore.query`
restituisce per ogni partita lo stato dell'ultima esecuzione (`analysis_run`); `ArchiveStatistics.analysis_overview`
raggruppa la precisione per profilo e versione della formula.

## Preparazione dell'allenatore futuro

Ogni posizione ha un identificativo stabile (`position_key`), ogni semimossa analizzata conserva in
`analysis_plies` classificazione, situazione e temi verificati, e i tentativi di Riprova la mossa sono in
`analysis_attempts`. Questi dati permetteranno in seguito esercizi personalizzati senza ricalcolo; in 0.4.9 non è
stato costruito alcun centro di allenamento.
