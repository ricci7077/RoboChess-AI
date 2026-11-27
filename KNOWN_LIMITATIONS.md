# Limitazioni note

## Webcam e scacchiera assistita 0.4.1

- Webcam USB e integrata, negoziazione DirectShow e Media Foundation e leggibilità sul legno reale richiedono collaudo utente. La ricerca prova gli indici 0–5. Gli indici possono cambiare al ricollegamento e dipendono dal backend.
- La griglia alternata richiede contrasto e bordi leggibili. Rotazioni, ombre locali e cambi di fuoco importanti possono richiedere calibrazione o conferma manuale. La fase di orientamento richiede l'identificazione di a8.
- Il tipo usa descrittori locali. Può restare senza classificazione sui pezzi simili o poco nitidi, o produrre un conflitto da correggere. Due originali identici sono otticamente indistinguibili. La mano viene rilevata tramite movimento, copertura e ambiguità dei pixel.
- La webcam verifica l'area di gioco. Catture e pedoni ritirati si conservano a lato e l'inventario registra le identità per regola. Il conteggio ottico dei depositi resta un'attività distinta.
- L'arrocco robotico e8c8 segnalato resta aperto in V42-01. La prova della stessa mossa nella modalità manuale riguarda soltanto la scacchiera e l'inventario.

## Simulazione 0.3.0
- Il modello articolare usa le quote ROS. Il rendering parametrico approssima forme e occlusioni. La collisione dei link usa capsule, cilindri e verifiche campionate. Le forze, attriti, giochi, elasticità, cavi e risposta dinamica dei servo richiedono dati fisici.
- La ricerca campiona l’inclinazione e verifica la continuità della soluzione scelta. Un rosso può richiedere una traiettoria alternativa o un montaggio diverso. I waypoint a bordo e nei depositi sono una campagna rappresentativa, quindi non provano tutte le coppie di partenza e arrivo.
- La compatibilità fisica, incluso l’arresto, resta da collaudare. I valori della pinza nei profili di studio sono stime.
- OpenCV riconosce occupazione e colore e combina fotogrammi stabili con legalità della mossa. La percentuale indica la quota di caselle classificate secondo le soglie. Non misura una probabilità di correttezza. Due pezzi dello stesso colore scambiati e una promozione richiedono controllo umano.
- Il vincolo fisico dei 32 originali impedisce alcune promozioni legali. Per una promozione robotica il corrispondente pezzo catturato deve anche essere recuperabile. Il gioco digitale applica le regole ordinarie.
- L’orologio addebita il tempo di scelta e di calcolo Stockfish. Preflight, movimento e pausa sospendono il conteggio. La gestione del materiale alla scadenza usa la verifica di python-chess.
- Il controllo manuale e la pianificazione possono rifiutare una posa vicina ai limiti, per evitare salti articolari. La calibrazione e le prove valgono per il profilo selezionato. 
- La GUI è in italiano. Per la prima specializzazione meccanica personalizzata è disponibile la topologia a cinque assi più pinza, con quote e limiti configurabili. 
- La ricerca alternativa ha un budget dichiarato. L'esaurimento del budget può indicare una configurazione difficile o incompatibile con il modello. L'altezza di presa è fissata per ciascun tipo nel profilo fino alla misura effettiva delle superfici di contatto.

## Visione e autonomia 0.4.0

- La scelta del tipo confronta campioni locali. Riflessi, ombre e geometrie diverse possono lasciare caselle incerte. Servono fotografie reali annotate per misurare le prestazioni sul banco finale. Il profilo cromatico può essere ricaricato. Per ritrovare il classificatore per tipo nella ripresa reale, riapprendere la posizione iniziale.
- Il rilevamento di mani e braccio individua movimento ed effetti di occlusione dei pixel. La sicurezza fisica richiede protezioni dedicate e collaudo.
- Il ciclo autonomo usa la camera virtuale. Foto, video e webcam esplicitamente autorizzata sono fonti di acquisizione del giocatore. Verifica dei vassoi reali, latenza dei dispositivi e posa a campo libero restano al collaudo.
- Persistono i limiti delle traiettorie affollate e dell'inventario di 32 pezzi. Controlli e conclusioni meccaniche sono in HARDWARE_COMPATIBILITY.md.
