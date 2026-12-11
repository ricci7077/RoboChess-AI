# Fair Play durante il gioco online

In una partita Lichess le mosse sono scelte dall’utilizzatore. La scacchiera visualizza i pezzi, le destinazioni legali, lo scacco, le mosse confermate, gli orologi e l’esito. I comandi vocali disponibili in partita descrivono lo stato tecnico. [Fair Play Lichess](https://lichess.org/page/fair-play)

In modalità webcam le immagini sono elaborate sul PC. La conferma è disponibile solo dopo che l’utilizzatore ha effettuato sul tavolo una mossa legale, letta stabilmente e in modo univoco. La replica di una mossa avversaria richiede la posizione esatta confermata da Lichess prima di poter riconoscere una nuova mossa del giocatore. [Regole Lichess per scacchiere elettroniche](https://lichess.org/page/eboards)

Il blocco condiviso copre avversario Stockfish, Smart Chess Assistant, allenamento, analisi FEN, revisione, risultati in cache, frecce e spiegazioni vocali. La sua attivazione cancella il lavoro UCI avviato e rimuove i risultati dai pannelli. L’endpoint locale **Allenatore** mostra l’avviso Fair Play senza restituire analisi.

Dalla 0.4.9 il blocco copre anche l’**analisi completa delle partite**: la pagina Analisi partita viene svuotata, la coda è sospesa e la ricerca in corso annullata, i risultati asincroni arrivati dopo l’attivazione sono scartati, voce, esportazioni, Riprova la mossa e la vista web `/analisi` (HTTP 423) sono bloccati. Il lavoro già salvato resta e la coda riparte solo dopo la conclusione confermata. [Analisi completa](../analisi/ADVANCED_GAME_ANALYSIS.md#fair-play) RoboChess usa le regole di python-chess per la legalità delle mosse e applica aggiornamenti dalla Board API.

L’applicazione controlla le partite in corso quando colleghi l’account e quando ripristina la connessione. Una perdita dello stream, la chiusura della scheda e la disconnessione dall’account conservano il blocco per le partite da verificare. Se riapri la stessa installazione con un recupero pendente, **Online** chiede di ricollegare lo stesso account. In `.local/online-recovery.json` rimangono solo lo username necessario al recupero, gli ID delle partite da verificare e lo stato del recupero. Il token è in memoria o nel Gestore credenziali Windows tramite la scelta esplicita al collegamento.

Un invio di mossa in attesa tiene ferma la posizione locale finché arriva la cronologia confermata. In caso di timeout o divergenza, RoboChess recupera un nuovo stato completo. Una mossa incerta richiede una nuova decisione dell’utilizzatore dopo il riallineamento. In caso di HTTP 429 le richieste attendono almeno un minuto e rispettano un eventuale `Retry-After` più lungo. [Indicazioni ufficiali sull’API](https://lichess.org/page/api-tips)

Per la revisione usa una partita conclusa presente nello storico o un PGN con esito conclusivo. Se sei ancora bloccato dopo una disconnessione, ricollega l’account, premi **Aggiorna** e attendi la conferma della conclusione dal server. [Guida al gioco online](ONLINE_MULTIPLAYER.md)
