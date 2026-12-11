# Smart Chess Assistant — Allenatore intelligente

L’anteprima RoboChess AI **0.4.4.dev0** analizza partite e posizioni in italiano con Stockfish 19 e python-chess. Funziona offline con l’eseguibile locale già configurato in **Impostazioni → Motore locale**. Le analisi sono disponibili anche senza il braccio robotico.

## Prima prova

1. Avvia RoboChess. Per giocare sullo schermo, attiva **Partita solo digitale** in **Impostazioni** e premi **Nuova**.
2. Apri la scheda **Allenatore** o usa il pulsante omonimo nella barra superiore. Spunta **Attiva allenatore**.
3. Premi **Suggerimento** al livello 1 per un indizio generale, con le eventuali minacce dell’avversario. Ripeti al livello 2 per il pezzo e la casa di partenza. Al livello 3 vedrai la mossa in notazione italiana, le due case, il giudizio a parole, il punteggio e i motivi della mossa. [Consigli per l’allenamento](#consigli-per-lallenamento)
4. Spunta **Evidenzia sulla scacchiera** per mostrare la partenza al livello 2 e la freccia con entrambe le case al livello 3. Con **Mostra continuazioni nel suggerimento completo** puoi aggiungere fino a tre varianti. **Analizza posizione** mostra direttamente le continuazioni disponibili.

| Modalità | Come si usa |
|---|---|
| Partita normale | Richiedi suggerimenti e analisi manualmente. **Spiega ultima mossa** valuta l’ultima semimossa confermata. |
| Allenamento | Agli stessi comandi si aggiunge **Valuta le mie mosse confermate**. È facoltativo e mostra il giudizio quando il pannello è aperto, senza svelare in automatico una mossa consigliata. |
| Analisi libera | Incolla una FEN di scacchi standard oppure premi **Copia posizione confermata**. L’analisi usa la propria scacchiera e conserva intatta la partita. Una FEN descrive la posizione e non contiene lo storico delle ripetizioni. |
| Revisione partita | Premi **Apri…** per caricare una partita JSON già salvata, oppure rivedi quella corrente. Seleziona una semimossa e premi **Analizza mossa selezionata**. La lista conserva i giudizi già calcolati per la partita e i limiti correnti finché l’app è aperta. Per analizzare **tutta** una partita archiviata, con precisione, grafico, momenti decisivi ed esportazioni, usa la pagina [Analisi partita](../analisi/ADVANCED_GAME_ANALYSIS.md) (0.4.9), che usa le stesse soglie di classificazione. |

### Scacchiera fisica

Durante una partita assistita o seguita dalla webcam, apri **Allenatore** e attendi una lettura stabile coerente con la posizione confermata. Se un pezzo è in transito, la lettura è incerta, o c’è una mossa o una replica da confermare, verifica la scacchiera prima di chiedere un’analisi. L’allenatore usa la posizione legale della partita e verifica il riscontro ottico con i dati già prodotti da Visione AI. La revisione usa le sole mosse registrate come confermate, anche per un archivio fisico riaperto a webcam spenta.

### Web locale

In **Hardware → Vista web locale → Smart Chess Assistant** puoi consultare l’ultimo risultato mostrato in Qt. Usa **Aggiorna risultato** per rileggerlo. Attivazione, richieste e annullamento si gestiscono dalla finestra desktop.

## Interpretare i risultati

Nell’analisi della posizione i punteggi usano la prospettiva del colore al tratto. Nella revisione, le valutazioni prima e dopo sono entrambe dalla prospettiva di chi ha giocato. La notazione italiana usa **R** per re, **D** per donna, **T** per torre, **A** per alfiere e **C** per cavallo. Le varianti mostrano fino a otto semimosse ciascuna.

- Un punteggio in centipawn, per esempio **+32 cp** o **−18 cp**, è la valutazione di Stockfish per il colore indicato. Il divario in centipawn confronta ciascuna alternativa con la prima variante.
- **Matto +3** indica un matto favorevole previsto in tre mosse. Un valore negativo indica matto avversario. A partita già conclusa il pannello indica **Matto dato** o **Matto subito** dalla prospettiva in uso. Per due matti nella stessa direzione il divario è espresso in mosse. Negli altri confronti che coinvolgono un matto è indicato il cambio di esito di matto.
- **WDL** mostra, quando il motore la fornisce, la stima di vittoria, patta e sconfitta di Stockfish. Le percentuali sono stime del modello e dipendono dalla posizione.

### Classificazione indicativa

L’allenatore confronta la prima variante prima della mossa con la valutazione dopo la mossa giocata, cambiando segno dopo il cambio di turno. Con una profondità effettiva inferiore a **10** in una delle ricerche mostra **Analisi preliminare**. Se la seconda posizione è già terminale, usa il suo esito esatto e la profondità della prima ricerca. Quando la mossa coincide con la prima scelta applica **Migliore mossa**. Negli altri confronti in centipawn calcola la perdita stimata come il massimo fra zero e la differenza tra prima e dopo.

| Perdita stimata | Giudizio di RoboChess |
|---|---|
| 0–15 cp | Ottima mossa |
| 16–45 cp | Buona mossa |
| 46–90 cp | Imprecisione |
| 91–180 cp | Errore |
| Oltre 180 cp | Grave errore |

Per una mossa diversa dalla prima scelta, un nuovo matto avversario è **Grave errore**. Se il matto avversario era rilevato in entrambe le ricerche, il giudizio è **Buona mossa**. Un matto favorevole conservato con distanza maggiore è **Buona mossa**. Un matto favorevole perso è **Errore**. Un matto favorevole ora rilevato con distanza uguale o minore, oppure un matto avversario che scompare entro i limiti della ricerca, dà **Ottima mossa**. Le soglie sono criteri interni e possono produrre giudizi diversi con limiti diversi.

### Consigli per l’allenamento

Oltre ai punteggi, l’allenatore traduce l’analisi in indicazioni pratiche.

- **Giudizio a parole.** Ogni analisi si apre con una frase come «Leggero vantaggio del Bianco, circa mezzo pedone». Le fasce sono: fino a 30 cp posizione equilibrata, fino a 80 leggero vantaggio, fino a 200 vantaggio chiaro, fino a 500 vantaggio netto, oltre vantaggio decisivo. Il valore è arrotondato al mezzo pedone.
- **Minacce.** Prima del suggerimento l’allenatore guarda cosa farebbe l’avversario se fosse il suo turno. Segnala una minaccia di scacco matto, un pezzo attaccato e non difeso o un pezzo attaccato da uno di valore minore. Un pezzo difeso e attaccato da uno di valore uguale o maggiore non viene segnalato.
- **Posizione critica.** Se la seconda mossa vale almeno 150 cp meno della prima, l’indizio lo dice: c’è una sola mossa che mantiene la valutazione. In posizioni già compromesse serve un divario di 300 cp e il messaggio parla di limitare i danni. Se le prime tre mosse sono entro 30 cp, l’allenatore indica che ci sono diverse mosse di valore simile.
- **Perché questa mossa.** Al livello 3 i motivi della mossa sono seguiti dall’esito della variante, per esempio «Nella variante il Bianco guadagna un pezzo leggero» o lo scacco matto. Se l’ultima semimossa della variante è una cattura, il materiale non viene contato, perché la ripresa potrebbe cadere oltre l’orizzonte della ricerca.
- **Dopo un errore.** Per Imprecisione, Errore e Grave errore la revisione indica la mossa migliore con il suo primo motivo e la risposta più forte dell’avversario dopo la mossa giocata. Per Migliore e Ottima mossa conferma che la scelta è in linea con il motore. In **Allenamento** con **Valuta le mie mosse confermate** questi consigli compaiono subito dopo ogni tua mossa.

I livelli restano progressivi. Il livello 1 mostra minacce, avviso di posizione critica e tema senza rivelare la mossa. Il livello 2 aggiunge il pezzo da muovere. Il livello 3 mostra la mossa completa.

### Spiegazioni

Per esempio, dopo `1.e4 e5` la mossa **Cf3** sviluppa il cavallo dalla casa iniziale, libera g1 per l’arrocco corto e attacca il pedone e5. La spiegazione descrive fatti verificabili come scacco, matto, catture, promozioni, sviluppo, centro, pedoni passati, difese e linee tattiche. Attacchi e difese geometrici descrivono le case controllate nella posizione. La possibilità di una cattura al turno seguente dipende dalle risposte legali. Se le regole non trovano un fatto affidabile, il suggerimento completo mostra punteggio e variante Stockfish.

## Limiti e difficoltà

In **Tempo / profondità** puoi impostare da **0,1 a 5 secondi per ricerca** e da **4 a 24** di profondità. I valori iniziali sono 0,6 s e profondità 16. L’analisi di una mossa può richiedere due ricerche. Il tempo totale include l’avvio del processo UCI e l’eventuale attesa del motore già in uso per la partita. **Annulla analisi** interrompe la richiesta in corso o in coda. La cache in memoria riusa fino a 64 analisi compatibili per eseguibile, posizione con cronologia, limiti e numero di varianti.

In **Impostazioni → Livello avversario**, Principiante, Giocatore occasionale, Intermedio, Avanzato ed Esperto applicano rispettivamente **0, 5, 10, 15 e 20** all’opzione UCI **Skill Level** di Stockfish. Puoi scegliere anche un valore intermedio. I livelli regolano le risposte dell’avversario. La profondità e il tempo dell’allenatore si configurano nel suo pannello.
