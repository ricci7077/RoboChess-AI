# Giocare online con RoboChess AI 0.4.7

La scheda **Online** accanto a **Partita** permette di giocare contro una persona su Lichess.org con la scacchiera digitale o con la scacchiera fisica e la webcam. Serve un account Lichess personale e la connessione a Internet. Per le mosse, gli orologi e il risultato fa fede la Board API. La partita locale conserva il proprio archivio. [Board API ufficiale](https://lichess.org/api#tag/board)

## Collega il tuo account Lichess

1. Apri **Online → Lichess.org → Collegamento** e premi **Genera token Lichess**. Nel browser accedi personalmente a Lichess.
2. Crea un token personale con un nome riconoscibile e seleziona **Play games with board API** (`board:play`). Questo permesso copre anche gli eventi di gioco e le sfide della Board API.
3. Incolla il token nel campo protetto di RoboChess e premi **Accedi**. Il pannello mostra username, rating disponibili, partite per cadenza e permessi verificati. Attendi **Collegato**.
4. Se vuoi riutilizzare il token, attiva **Salva nel Gestore credenziali Windows** prima di accedere. Al prossimo avvio premi **Usa token salvato**. Il collegamento funziona per la sola sessione se il gestore è assente o il salvataggio fallisce. **Disconnetti account** rimuove l’eventuale copia del token da RoboChess. Dal sito puoi revocarlo. [Pagina Lichess dei token personali](https://lichess.org/account/oauth/token)

L’autenticazione usa il token personale ufficiale. Se hai già collegato l’account nella 0.4.6 e il token ha il permesso `board:play`, puoi usare lo stesso token. Conserva il token nel campo dell’applicazione o nel gestore credenziali.

## Prima partita amichevole digitale

1. In **Abbinamento** lascia **15+10**, **Casuale** e **Amichevole**. Premi **Cerca avversario**. Puoi interrompere l’attesa con **Annulla ricerca o sfida**.
2. Quando Lichess forma la coppia, RoboChess apre la vista partita e orienta la scacchiera con il tuo colore in basso. Il pannello a destra mostra turno, nomi, orologi e cronologia. Il riquadro evidenziato indica chi deve muovere. Usa **Ruota scacchiera** per cambiare lato.
3. Quando compare **Tocca a te**, clicca una volta sul tuo pezzo e una volta sulla destinazione, oppure trascina il pezzo. In **Mosse** puoi scrivere anche le coordinate UCI di origine e destinazione e premere **Invia**. Per una promozione da tastiera aggiungi la lettera `q`, `r`, `b` o `n`. Se Lichess impone un limite per la prima mossa, il conto alla rovescia compare accanto all’indicazione del turno. La scacchiera cambia posizione dopo la conferma di Lichess.
4. Apri **Azioni partita** per offrire patta o abbandonare. Se l’avversario offre patta, **Accetta patta** e **Rifiuta** compaiono direttamente nel pannello. Quando Lichess conferma l’esito puoi consultare l’ultima posizione e le mosse.
5. Premi **Nuova partita** per scegliere un nuovo abbinamento. Dalla lobby puoi aprire **Vedi ultimo risultato** oppure **Storico partite** per caricare le partite concluse, rivederle nell’Allenatore o esportarle in PGN.

Sono disponibili **10+5**, **15+10**, **20+10**, **30+0**, **30+20** e **60+0**, amichevole o classificata, con Bianco, Nero o Casuale. Il tempo personalizzato usa minuti interi e un incremento in secondi. La ricerca pubblica accetta Rapid e Classical. Blitz è disponibile nelle sfide dirette compatibili. Il gioco da RoboChess supporta gli scacchi standard in tempo reale. [Cadenze Lichess](https://lichess.org/faq#time-controls) · [Regole Board API](https://lichess.org/page/eboards)

Per una sfida diretta imposta la cadenza, inserisci lo username, premi **Sfida un amico** e verifica il riepilogo prima di confermare. Per una sfida ricevuta selezionala e scegli **Accetta** o **Rifiuta**. Se una partita è già aperta sul tuo account, usa **Aggiorna** e **Riprendi partita in corso**. Se si interrompe il flusso della partita, la scacchiera sospende l’invio fino al riallineamento. Un’interruzione delle sole notifiche dell’account lascia giocabile la partita già sincronizzata.

## Prima partita amichevole con scacchiera fisica e webcam

1. Disponi i **32 pezzi originali** nella posizione iniziale. Il banco di riferimento ha una tavola da **500 × 500 mm**, area di gioco **440 × 440 mm**, caselle da **55 mm** e re alto **95 mm** con base di **30 mm**. Inquadra tutta l’area 8×8 con un margine visibile e lascia ferma la webcam. Le misure servono come riferimento per il banco, mentre la calibrazione usa i quattro vertici reali dell’area di gioco.
2. Nella lobby Lichess seleziona **Scacchiera fisica e webcam** e premi **Attiva webcam**. Accetta la richiesta di acquisizione locale. Per scegliere il dispositivo o calibrare, usa **Calibra in Visione AI**. Se serve, seleziona i vertici nell’ordine **a8, h8, h1, a1** e conferma l’orientamento. Torna in **Online** e aspetta **Posizione iniziale verificata**. I pesi di ChessQ Lite V6 devono essere disponibili in locale. [Calibrazione webcam](../visione/LIVE_CAMERA_SETUP.md)
3. Imposta **Amichevole** e scegli, per la prima prova, **30+20** o **60+0**. Una sfida concordata con **Sfida un amico** consente di avvisare l’altra persona che replicherai le mosse a mano. La scacchiera digitale si orienta per il tuo colore. La calibrazione della webcam continua a identificare gli stessi quadrati per entrambi i colori.
4. Quando compare **Tocca a te**, esegui la mossa sul tavolo e togli la mano. Nella scheda **Webcam** verifica la mossa visualizzata e premi **Conferma mossa rilevata**. La scacchiera digitale si aggiorna quando Lichess conferma. **Mostra anteprima webcam** apre la ripresa locale in una finestra spostabile. La scheda **Mosse** conserva la cronologia della partita.
5. Quando compare **Riproduci la mossa dell’avversario**, esegui sul tavolo la mossa confermata indicata sotto **Ultima ricevuta**. In caso di cattura rimuovi il pezzo catturato. Per l’arrocco sposta entrambi i pezzi. Aspetta che la posizione venga verificata prima di muovere di nuovo.
6. Se la lettura è incerta, libera l’inquadratura e usa **Ripeti acquisizione**. Dopo una disconnessione o un invio rifiutato, usa la scacchiera digitale per ripristinare la posizione confermata e attendi la verifica. **Continua in digitale** chiede conferma e riprende la stessa partita dallo stato Lichess. Il tempo del server continua a scorrere durante ogni verifica.

Per una promozione usa un pezzo originale dello stesso colore e tipo già catturato. Se il pezzo richiesto manca, continua in digitale. La modalità **Scacchiera fisica e robot** è disabilitata. Le prove della webcam online sono simulate. Il riconoscimento del proprio set, le prestazioni della webcam e la partita Lichess con scacchiera fisica richiedono il collaudo personale. [Prove eseguite](../prove/TEST_REPORT.md)

## Fair Play, web e voce

La barra mostra **PARTITA ONLINE — FAIR PLAY ATTIVO** mentre è necessaria la protezione. L’Allenatore e Stockfish ritornano disponibili dopo la conferma di conclusione. In **Voce** puoi attivare gli annunci tecnici e gli avvisi. In modalità webcam la voce può leggere la mossa ricevuta per la replica, avvisare quando la posizione è sincronizzata e annunciare l’invio confermato da Lichess. Con i comandi vocali abilitati puoi chiedere **Quanto tempo rimane?** o **Ripeti la mossa**. [Blocco Fair Play](ONLINE_FAIR_PLAY.md) · [Voce italiana](ITALIAN_VOICE_ASSISTANT.md) · [Regole Lichess](https://lichess.org/page/fair-play)

Da **Hardware → Vista web locale → Online** puoi seguire scacchiera, orologi, mosse e stato del collegamento. Il gioco e l’accesso all’account si effettuano nella finestra Qt. [Chess.com e storico pubblico](CHESS_COM_ONLINE.md)

## Collaudo con account

1. Con una persona disponibile a fare la prova, entra con il token e conferma che l’app mostri l’account corretto. Invia una sfida amichevole 15+10 o prova l’abbinamento pubblico. Controlla le prime mosse nei due sensi e il colore su entrambi i lati.
2. In una partita concordata, interrompi e ripristina la rete. Verifica che la posizione venga riallineata e che l’Allenatore resti bloccato. Completa la partita, oppure verifica una proposta di patta accettata dall’altra persona.
3. Verifica che il risultato e il PGN corrispondano alla partita visibile su Lichess. Apri la revisione e controlla che la partita locale precedente sia ancora disponibile.

Se i clic sembrano non produrre effetti, apri **Azioni partita → Copia verifica della mossa**. A partita conclusa la voce si trova in **Strumenti**. Il resoconto indica se la scacchiera ha abilitato il turno, se il clic è arrivato, se è partita una richiesta HTTP e se Lichess ha confermato la mossa. Rimane in memoria per l’ultima partita e contiene soltanto tempi relativi ed esiti tecnici.
