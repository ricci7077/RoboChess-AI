# Analisi completa delle partite · 0.4.9

RoboChess AI 0.4.9 (revisione di sviluppo `0.4.9.dev0`, *Advanced Game Analysis*) analizza, rivede e spiega le
partite concluse dell'[archivio](../archivio/GAME_ARCHIVE.md) con Stockfish 19, in locale e senza servizi a
pagamento. Tutte le partite archiviate sono analizzabili: locali digitali, in simulazione, con scacchiera fisica,
contro Stockfish, Lichess, Chess.com, PGN e vecchi salvataggi JSON.

Documenti collegati: [architettura](ANALYSIS_ARCHITECTURE.md) · [database](ANALYSIS_DATABASE.md) ·
[classificazione](MOVE_CLASSIFICATION.md) · [Precisione RoboChess](ACCURACY_METRIC.md) ·
[profili del motore](ENGINE_ANALYSIS_PROFILES.md) · [spiegazioni tattiche](TACTICAL_EXPLANATIONS.md) ·
[prove](ANALYSIS_TEST_REPORT.md) · [benchmark](ANALYSIS_BENCHMARK.md) · [avanzamento](WORK_PROGRESS.md).

## Dove si trova

- **Impara → Analisi partita** nella barra laterale apre la pagina dell'analisi completa (la revisione puntuale
  dell'Allenatore resta nel pannello Allenatore AI).
- **Archivio → Le mie partite**: nel riquadro della partita «Analizza partita completa», «Apri analisi»,
  «Elimina analisi…»; nella barra delle azioni multiple «Analizza partite selezionate». La colonna **Analisi**
  indica lo stato (Non analizzata, In attesa, In corso, Parziale, Completata, Errore) e il profilo; il filtro
  Analisi distingue analisi complete e parziali.
- **Riproduzione** di una partita archiviata: «Analisi completa» apre la stessa partita nella pagina di analisi.
- **Impostazioni → Analisi partite**: analisi automatica delle partite concluse (Disattivata, Solo partite locali,
  Solo partite online concluse, Tutte) e profilo da usare. Disattivata per impostazione predefinita.
- **Statistiche**: precisione media del profilo separata per profilo e versione della formula.
- **Vista web locale** `/analisi` in sola lettura (stesso server 127.0.0.1 della configurazione robotica).

## La pagina «Analisi partita»

- In alto: profilo (Rapida, Standard, Approfondita, Personalizzata e «Personalizza…»), «Analizza partita
  completa», menu «Altro» (Nuova analisi che ignora la cache, esportazioni, eliminazione), Pausa/Riprendi,
  Annulla, barra di avanzamento con posizioni analizzate, profilo, motore, tempo trascorso e, dopo almeno cinque
  ricerche reali, il tempo rimanente stimato.
- Al centro: barra della valutazione, scacchiera grande con coordinate, ultima mossa e frecce (giocata viola,
  migliore verde, risposta dell'avversario rossa tratteggiata; legenda e interruttore «Frecce»), navigazione
  (prima, precedente, riproduzione/pausa, successiva, ultima, Ruota; errore e momento precedente/successivo).
- A destra, schede **Riepilogo** (giocatori, rating, apertura, risultato, Precisione RoboChess per colore,
  conteggi delle classificazioni, perdita media, copertura, rapporto testuale, provenienza), **Mossa**
  (classificazione con colore e simbolo, spiegazione, tre migliori continuazioni con differenza rispetto alla
  mossa giocata, esploratore di varianti indipendente, Riprova la mossa, Ascolta, Apri nell'Allenatore) e
  **Coda**.
- In basso, ridimensionabili: grafico della valutazione cliccabile, cronologia delle mosse con classificazione,
  momenti decisivi.

Tutti i pannelli sono sincronizzati: un clic sul grafico, sulla cronologia o su un momento sposta scacchiera,
barra, frecce, classificazione e spiegazione.

## Barra e grafico della valutazione

Prospettiva del **Bianco**. La barra trasforma la valutazione nel punteggio atteso
E = 1 / (1 + 10^(−cp/400)); un matto favorevole al Bianco vale 1, al Nero 0. Il testo mostra «+1,2», «−0,4», «M3»,
«−M2» o il risultato. Se la posizione non è analizzata la barra è tratteggiata con «—»: non viene mostrato uno zero
fittizio. La barra segue l'orientamento della scacchiera. Il grafico usa la stessa trasformazione, lascia vuoti
i tratti senza valutazione, segna i matti con triangoli, gli errori con cerchi arancioni, i gravi errori con rombi
rossi e i momenti decisivi con linee tratteggiate.

## Riprova la mossa

Su un'imprecisione, un errore o un grave errore: la posizione precedente viene ripristinata in una sessione
separata, soluzione e frecce sono nascoste. L'utilizzatore sceglie una mossa (clic sul pezzo e sulla casa;
promozione automatica a donna); Stockfish la valuta con gli stessi parametri dell'analisi. Sono accettate tutte le
alternative classificate Migliore, Ottima o Buona mossa. Si può ritentare, chiedere la soluzione o uscire. L'esito
può essere salvato nell'archivio (casella attiva per impostazione predefinita). Non è un sistema di puzzle.

## Riepilogo testuale

In italiano: apertura, risultato, numero di mosse, Precisione RoboChess dei due colori, conteggi, perdita media in
centipawn, momenti decisivi, principali errori con l'alternativa migliore, rendimento per fase con il criterio
documentato in [MOVE_CLASSIFICATION.md](MOVE_CLASSIFICATION.md#fasi-della-partita). Nessuna valutazione
psicologica e nessuna stima di Elo.

## Esportazioni

Dal menu «Altro»: PGN annotato (commenti `[%eval]` dal punto di vista del Bianco, giudizi, NAG, variante migliore
dopo gli errori; intestazioni originali conservate), HTML offline con grafico SVG, CSV (separatore «;»), JSON
completo con provenienza (versione e impronta di Stockfish, parametri, profondità, versioni delle formule,
limitazioni) e PDF tramite la stampa di Qt. Il PGN originale nell'archivio non viene mai modificato.

## Voce

«Ascolta» legge valutazione, classificazione, spiegazione breve e risposta dell'avversario; «Ascolta riepilogo»
e «Ascolta momenti» leggono il riassunto. La categoria vocale «analysis» è bloccata dal Fair Play, non accumula
annunci duplicati e viene interrotta quando cambia la posizione.

## Fair Play

Durante una partita online contro persone (stesso blocco centralizzato di `robochess/fair_play.py`) la pagina
viene svuotata e sostituita dal messaggio FAIR PLAY: niente valutazioni, frecce, barra, grafici, analisi
precedenti, riproduzione, Riprova la mossa, voce, esportazioni, vista web (423). La coda viene sospesa con motivo
«fair_play», la ricerca in corso è annullata, i risultati asincroni arrivati dopo l'attivazione sono scartati; il
lavoro già salvato resta e la coda riparte solo al rilascio del blocco. L'analisi automatica delle partite online
avviene soltanto dopo la conclusione confermata dal server e il rilascio del Fair Play.

## Limiti noti

- Le valutazioni dipendono dai limiti della ricerca: due analisi con parametri diversi possono differire.
- La Precisione RoboChess non è confrontabile con la precisione di Chess.com o Lichess.
- I temi tattici sono riportati solo se dimostrati dalla posizione e dalle varianti calcolate; nessun commento
  strategico inventato.
- Le partite molto lunghe con il profilo Approfondito richiedono minuti (vedi [benchmark](ANALYSIS_BENCHMARK.md)).
- Una partita alla volta: un solo processo Stockfish dedicato; la partita locale ha sempre la precedenza.
