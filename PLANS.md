# Piano di implementazione

## 0.4.7.post1

1. Fissare `baseline-ui-ux-0.4.7` e mappare i pannelli Qt, i collegamenti alla sessione e le protezioni della partita online.
2. Integrare la navigazione e il tema in Qt conservando le pagine e i loro riferimenti. Verificare che ogni azione riusi il comando esistente.
3. Riorganizzare partita locale, lobby e partita Lichess. Accettare il percorso online dopo l’invio della prima risposta del Nero al server di prova e la conferma separata dello stream, anche attraverso Concentrazione.
4. Collegare le preferenze estetiche, uniformare la visione e i pannelli tecnici. Verificare la geometria a più dimensioni, i quattro profili e i flussi simulati.
5. Salvare schermate sintetiche dell’applicazione Qt nativa, registrare le prove e fare il commit locale.

## 0.4.1

1. Riprodurre la baseline 0.4.0. Lavorare su un branch locale e registrare la segnalazione e8c8.
2. Disaccoppiare acquisizione e analisi con un solo fotogramma disponibile. Verificare selezione dei backend, rilascio e guasti con doppi.
3. Usare flussi e immagini note per rilevamento automatico e manuale, perdita di calibrazione, apprendimento e ripristino dei profili.
4. Collegare una macchina a stati ottica alla partita senza invocare la pianificazione. Verificare posizione iniziale, mosse speciali, istruzioni Stockfish, errore e correzione, pausa e ripresa.
5. Verificare la GUI Windows, misurare i flussi sintetici e concludere con regressione, guida al collaudo fisico e release locale.

1. Inventariare ambiente, verificare fonti primarie, definire responsabilità e criteri (M0).
2. Realizzare modello legale, archivio riproducibile e adattatore UCI, verificare casi limite e motore effettivo (M1–M2).
3. Sviluppare i sottosistemi isolabili con contratti espliciti: scena e movimento (M4–M6), trasporto senza dispositivo (M7), visione e deduzione legale (M8–M9).
4. Collegare i sottosistemi prima di completare le azioni desktop (M3, M10). Riprodurre una partita, interrompere anche tra presa e deposito, ricaricare una partita, ispezionare la finestra e verificare errori.
5. Eseguire regressione e installazione del pacchetto (M14). Registrare separatamente le prove al banco (M11–M13).

M4-02 e M6-02 aggiungono catena cinematica dal modello ROS, simulazione articolata e verifica di collisione per ogni piano del gioco. Accettazione con confronto indipendente delle trasformazioni, andata e ritorno FK/IK, rifiuto di collisioni e fuori portata, riproduzione di mosse speciali e partite complete contro Stockfish.

Le dipendenze e le condizioni di chiusura sono in TASKS.md. Ordine di integrazione scelto per testare la GUI su uno stato effettivo.

Per 0.2.0 conservare la catena e le transazioni di 0.1.0. Prima validare il profilo meccanico e i controlli della presa, poi misurare traiettorie e raggiungibilità e confrontare posizioni della base. Collegare viewport interattivo e comandi allo stesso stato. Integrare il configuratore, le modalità di gioco e la diagnostica. Chiudere con visione, regressione e prova nativa. I riscontri preliminari sono in AUDIT.md.

Per 0.3.0 congelare il riferimento 0.2.0. Introdurre identità immutabili e piano con inventario iniziale e finale. Verificare il percorso completo prima di avviare una promozione o assegnare un deposito. Confrontare assetti e depositi con la stessa geometria dei pezzi e criteri dichiarati, di recente più conservativi. Aggiornare GUI, vision e persistenza. Accettazione con scenari speciali, partite riproducibili, annullamento, conservazione dei 32 pezzi tra fasi e campagna di raggiungibilità. Le verifiche fisiche restano in M11–M13.

## Criteri per la 0.4.0

- Riprodurre la regressione 0.3.0 e i profili d'acquisto prioritari. Conservare le soglie di collisione del riferimento.
- Verificare i 64 campioni ottici, i quattro orientamenti e i casi di esposizione, movimento, occlusione, errore di lettura e perdita dell'inquadratura. Su dati sintetici ripetibili puntare ad almeno il 95% di precisione e richiamo dell'occupazione nei fotogrammi puliti. Ogni anomalia introdotta deve impedire una conferma automatica errata. La classificazione del tipo deve pubblicare copertura e precisione separatamente.
- Confermare più fotogrammi coerenti prima di accettare una mossa. Arrestare i turni con discrepanze, depositi non osservabili quando richiesti o dati mancanti. Provare tutte le mosse speciali e mantenere 32 identità a ogni fase.
- Completare almeno una partita da posizione iniziale con Stockfish su immagini generate attraverso la camera virtuale. Registrare anche gli arresti. Verificare la GUI nativa Windows e pubblicare localmente artefatti riproducibili.
