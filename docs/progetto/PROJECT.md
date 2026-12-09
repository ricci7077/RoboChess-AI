# Requisiti e perimetro

L’anteprima Windows **Visione semplificata** avvia ChessQ Lite V6 con Default per le nuove configurazioni. Il percorso **Attiva webcam → Pronto per giocare → Gioca** controlla la posizione iniziale e avvia Stockfish con replica manuale. Il profilo e le preferenze sono documentati in [Profili](../visione/PERFORMANCE_PROFILES.md).

Un giocatore muove i bianchi su una scacchiera vista dall'alto. L'applicazione riconosce il cambiamento, lo confronta con le mosse legali e chiede chiarimento per le promozioni. Stockfish calcola la risposta nera. Il gestore del turno prepara tutte le prese e deposizioni, verifica le osservazioni e registra la mossa soltanto dopo la verifica finale. Una posizione incerta richiede riconciliazione.

La postazione desktop in italiano deve mostrare scacchiera, traiettoria, coordinate, stato e cronologia, offrire controllo manuale, arresto, calibrazione, salvataggio e ripresa. Restano accessibili una partita simulata completa e prove riproducibili senza webcam o robot. Requisiti trasversali: dipendenze locali, configurazione validata, timeout finiti, diagnostica esplicita, limiti cinematici, arresto e recupero, separazione tra dati sintetici e osservazioni reali. I test e il registro delle attività definiscono l'accettazione.

Il modello 3D deve seguire le articolazioni del RoArm-M3-S e verificare posizione, limiti, raggiungibilità e ingombri virtuali lungo il piano prima della riproduzione.

La versione 0.2.0 aggiunge un centro di controllo con prove di compatibilità ripetibili, visualizzazione 3D interattiva, movimento XYZ e articolare, stima di affidabilità OpenCV, gioco con selezione del colore e fra motori, orologio, PGN, log e configurazioni persistenti. La relazione di acquisto espone i dati stimati e le misure mancanti.

La 0.3.0 adotta due vassoi condivisi per i 32 originali, ripianifica attorno agli ostacoli, registra le posizioni dei pezzi e rende disponibile il gioco digitale quando il vincolo fisico impedisce una mossa legale. Il confronto per l'acquisto considera occupazione dei vassoi, continuità dei movimenti, margini cinematici e ingombri sul piano.

La 0.4.0 aggiunge la camera virtuale, osservazione e verifica dei vassoi, macchina a stati del turno ottico e la scheda Visione AI. L'analisi dei dati e Stockfish funzionano offline. I risultati di laboratorio su pixel sintetici sono separati dai futuri collaudi nel banco reale. [Visione](../visione/VISION_ARCHITECTURE.md)
