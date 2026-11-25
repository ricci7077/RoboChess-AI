# Requisiti e perimetro

Un giocatore muove i bianchi su una scacchiera vista dall'alto. L'applicazione riconosce il cambiamento, lo confronta con le mosse legali e chiede chiarimento per le promozioni. Stockfish calcola la risposta nera. Il gestore del turno prepara tutte le prese e deposizioni, verifica le osservazioni e registra la mossa soltanto dopo la verifica finale. Una posizione incerta richiede riconciliazione.

La postazione desktop in italiano deve mostrare scacchiera, traiettoria, coordinate, stato e cronologia, offrire controllo manuale, arresto, calibrazione, salvataggio e ripresa. Restano accessibili una partita simulata completa e prove riproducibili senza webcam o robot. Requisiti trasversali: dipendenze locali, configurazione validata, timeout finiti, diagnostica esplicita, limiti cinematici, arresto e recupero, separazione tra dati sintetici e osservazioni reali. I test e il registro delle attività definiscono l'accettazione.

Il modello 3D deve seguire le articolazioni del RoArm-M3-S e verificare posizione, limiti, raggiungibilità e ingombri virtuali lungo il piano prima della riproduzione.
