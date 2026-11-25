# Limitazioni note · 0.2.0

- Il modello articolare usa le quote ROS. Il rendering parametrico approssima forme e occlusioni. La collisione dei link usa capsule, cilindri e verifiche campionate. Le forze, attriti, giochi, elasticità, cavi e risposta dinamica dei servo richiedono dati fisici.
- La ricerca campiona l’inclinazione e verifica la continuità della soluzione scelta. Un rosso può richiedere una traiettoria alternativa o un montaggio diverso. I waypoint a bordo e nei depositi sono una campagna rappresentativa, quindi non provano tutte le coppie di partenza e arrivo.
- La compatibilità fisica, incluso l’arresto, resta da collaudare. I valori della pinza nei profili di studio sono stime.
- OpenCV riconosce occupazione e colore e combina fotogrammi stabili con legalità della mossa. La percentuale indica la quota di caselle classificate secondo le soglie. Non misura una probabilità di correttezza. Due pezzi dello stesso colore scambiati e una promozione richiedono controllo umano.
- Per i profili con riserva ridotta una promozione può richiedere disponibilità del tipo e del colore corretti.
- L’orologio addebita il tempo di scelta e di calcolo Stockfish. Preflight, movimento e pausa sospendono il conteggio. La gestione del materiale alla scadenza usa la verifica di python-chess.
- Il controllo manuale e la pianificazione possono rifiutare una posa vicina ai limiti, per evitare salti articolari. La calibrazione e le prove valgono per il profilo selezionato. 
- La GUI è in italiano. Per la prima specializzazione meccanica personalizzata è disponibile la topologia a cinque assi più pinza, con quote e limiti configurabili. 
- Per la 0.3.0, la priorità è ripianificare traiettorie con ricerca su più rami, ottimizzare i depositi e, se disponibile il banco, aggiungere dati fisici di pinza, ripetibilità e arresto.
