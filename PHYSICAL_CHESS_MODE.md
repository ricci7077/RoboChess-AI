# Prima partita su scacchiera fisica

1. Seleziona un eseguibile Stockfish locale in **Impostazioni** e controlla la verifica UCI in **Diagnostica**.
2. In **Visione AI → Live Chess Vision** attiva una webcam calibrata e disponi tutti i 32 pezzi. Premi **Avvia partita fisica**, scegli Bianco o Nero e aspetta la verifica della posizione. Se giochi col Nero, Stockfish indica la prima mossa del Bianco.
3. Gioca sulla tavola fisica. Togli la mano dal campo. In modalità predefinita **Conferma ogni mossa** attendi la proposta ottica e premi **Conferma mossa**. La scheda **Partita** mostra la posizione ufficiale.
4. Leggi la risposta Stockfish nel riquadro di sincronizzazione. Sono evidenziate la partenza e la destinazione, oltre all'eventuale cattura. Esegui la mossa del computer sulla tavola. Con **Conferma ogni mossa** premi **Conferma mossa** dopo la verifica ottica. Il tuo turno inizia a conferma avvenuta.
5. Se l'immagine mostra un'altra mossa, controlla le caselle indicate ed esegui la risposta richiesta. Se il banco è in disordine usa **Correggi posizione** o **Risincronizza**. Consulta la scheda **Partita** e ripristina lo stato confermato.

## Conferme, catture e promozioni

- **Conferma se incerta** propone la revisione per indici sotto la soglia prudente. **Automatico** usa una soglia diversa e continua a richiedere conferma per promozioni e ambiguità. Entrambe sospendono l'avanzamento con griglia disallineata, mano in campo o caselle incerte.
- Se colore e occupazione coincidono ma il tipo stimato differisce, verifica il pezzo nelle caselle indicate. La conferma esplicita è disponibile dopo aver controllato la tavola.
- Metti i pezzi catturati a lato e conserva gli originali. Per l'en passant rimuovi il pedone dalla casella indicata. Per l'arrocco sposta re e torre prima di lasciare l'inquadratura. Il ciclo attende la posizione completa.
- Per promuovere, colloca un originale catturato del tipo e colore richiesti e conserva il pedone ritirato. Se manca l'originale, la mossa non viene confermata in modalità fisica. **Continua in digitale** mantiene la cronologia e, se presente, applica la risposta Stockfish già indicata.
- **Pausa** sospende conferme e orologio. **Arresta partita** e **Arresta** fermano l'acquisizione e mantengono la partita. Per riprendere riapri la sorgente e premi **Risincronizza**. I salvataggi includono posizione confermata, cronologia, inventario e risposta pendente.
- In **Riconoscimento libero** la scacchiera osservata è separata dalla partita. **Esporta FEN…** richiede tipi visivi disponibili per tutti i pezzi, una posizione valida e i metadati di turno, arrocco, en passant e contatori compilati.

I vassoi e la validazione delle traiettorie servono alla simulazione robotica e alla relativa analisi. La modalità fisica assistita richiede soltanto webcam, scacchiera, set di pezzi e Stockfish locale. [Calibrazione](LIVE_CAMERA_SETUP.md) · [Limitazioni](KNOWN_LIMITATIONS.md)
