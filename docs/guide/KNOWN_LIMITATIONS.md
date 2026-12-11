# Limitazioni note

Per i problemi aperti e il loro stato consulta il [registro di progetto](../registro/README.md).

## Grafica e animazioni 0.4.9.dev2

- **Esc** resta l'arresto software della finestra principale (sicurezza): dalla scacchiera la selezione si annulla
  con Backspace, con il clic destro o premendo di nuovo Invio sulla casella selezionata.
- Vista 3D realizzata con QPainter (Qt Quick 3D e i binding OpenGL non sono disponibili nell'ambiente): i pezzi sono
  sprite per riga, le ombre sono macchie morbide e non proiezioni della sagoma. Inquadratura fissa per scelta.
- Il primo disegno 3D genera sprite e texture (circa 110 ms, una volta per sessione). Durante il ridimensionamento
  ogni cambio di scaglione di risoluzione li rigenera (fino a circa 90 ms, quattro volte fra 480 e 960 px); fra uno
  scaglione e l'altro un passo costa circa 10 ms. In 2D un passo costa circa 8 ms (11 ms prima).
  [Benchmark](../grafica/GRAPHICS_BENCHMARK.md)
- Le risoluzioni 2560×1440 e 3840×2160 sono state verificate in offscreen (lo schermo del PC di prova è 1920×1080),
  indicando `QT_QPA_FONTDIR=C:/Windows/Fonts`: senza, la piattaforma offscreen non trova caratteri e segnala testi
  troncati inesistenti. La finestra massimizzata in offscreen a 150–200 % è più piccola della dimensione minima
  dell'app e non è una configurazione reale.
- Nessuna GIF: Qt non scrive GIF e non si è aggiunta una dipendenza; le animazioni sono documentate con sequenze di
  fotogrammi reali in PNG.
- Le icone 2D hanno una sola linea interna (sopra la base): con più dettagli le sagome di re e donna diventavano
  troppo simili per la verifica a pixel a un pixel di scostamento.

## Modalità di gioco e difficoltà Elo 0.4.9.dev1

- Gli Elo da 800 a 1200 (e ogni Elo personalizzato sotto 1320) sono **indicativi e sperimentali**: nessuna taratura
  con partite contro avversari di forza nota. [Limiti dell'Elo](../gioco/ELO_LIMITATIONS.md)
- Gli Elo nativi seguono la scala CCRL Blitz di Stockfish: con il tempo di calcolo per mossa e il PC di questa
  postazione la forza effettiva può scostarsi; non corrispondono all'Elo FIDE né ai rating online.
- Il passaggio da senza robot a con robot avvia una nuova partita: la scena non può verificare che i pezzi
  corrispondano alla posizione digitale.
- La scacchiera fisica assistita non accende la webcam da sola; il riconoscimento resta quello della pagina Visione.
- La documentazione in linea di Stockfish non era raggiungibile: l'intervallo 1320–3190 è letto dal motore
  installato e la taratura è descritta dal suo codice sorgente.

## Analisi completa 0.4.9

- Le valutazioni dipendono dai limiti della ricerca: profili o motori diversi danno valori diversi, perciò le
  analisi sono conservate e confrontate solo a parità di parametri.
- La Precisione RoboChess (RCA-1) è una metrica propria, non confrontabile con Chess.com o Lichess; non viene
  calcolata sotto il 90 % di copertura.
- I temi tattici sono quelli dimostrabili con regole esplicite; strategie e piani non sono commentati.
- Una partita alla volta, con un solo processo Stockfish; con il profilo Approfondito una partita lunga richiede
  diversi minuti ([benchmark](../analisi/ANALYSIS_BENCHMARK.md)).
- Riprova la mossa promuove automaticamente a donna: una sottopromozione non si può proporre come tentativo.
- La partita online viene analizzata automaticamente solo dopo la conclusione confermata dal server: senza
  conferma (per esempio dopo una disconnessione) l'analisi resta da avviare a mano.

## Archivio partite 0.4.8

- Le importazioni Lichess e Chess.com sono verificate con risposte simulate: non sono state provate con account
  reali. Lichess è importato senza token, quindi solo le partite pubbliche.
- Il rating attuale dei profili non viene importato: le serie usano i rating riportati nelle singole partite.
- Le partite giocate prima della 0.4.8 compaiono solo dopo l'importazione dei salvataggi JSON o PGN; i vecchi
  salvataggi non hanno la data della partita (la data del file resta solo come informazione).
- Le analisi dell'Allenatore sono conservate solo se richieste su una partita aperta dall'archivio; l'analisi
  dell'intera partita è disponibile dalla 0.4.9 nella pagina Analisi partita.
- La ripresa di una partita interrotta in simulazione richiede che l'inventario del banco sia ricostruibile; in caso
  contrario la partita riprende in modalità digitale.

## Anteprima 3D della partita

- L’anteprima è disponibile nelle partite locali simulate. Nelle partite solo digitali e nella scacchiera fisica assistita non compare.
- **Ripeti ultimo** ripete solo l’ultimo movimento completato della sessione. Oltre circa 2400 pose il replay ne conserva una ogni due o più.
- Nella partita Lichess il banco mostra la posizione confermata con il braccio fermo. Non anima le mosse e la replica con il robot reale resta disabilitata fino al collaudo hardware.
- Con Overhead Full 3D Printed, la cattura e4d5 dopo 1.e4 d5 è respinta dal pianificatore (deposito C18). La verifica richiede circa 16 s sui core ad alte prestazioni (25 s prima della 0.4.7.post2) e fino al doppio se Windows la esegue su un core efficiente, con lo stesso esito. L’interfaccia mostra il rifiuto e non registra la mossa. Il caso non ha avviato nuove campagne.
- A 125 e 150 % con finestre da 1280 × 720 o 1366 × 768, la colonna destra scorre in verticale e la scena resta alta 160 px. Scacchiera e comandi restano raggiungibili.

## 0.4.7.post2 · Prestazioni e ambiente

- Durante i movimenti Hybrid il banco 3D ridisegna a ogni fotogramma le circa 20 000 facce del telaio: l'animazione è meno fluida che nelle altre configurazioni.
- La memoria privata impegnata dal processo (circa 0,9 GB) comprende circa 740 MiB riservati da NumPy/OpenBLAS per i thread di calcolo; la memoria effettivamente usata è circa 0,2 GB. Il rapporto strutturale Overhead può differire nelle ultime cifre tra PC con un numero diverso di core (BUG-017).
- Avviare RoboChess dalla cartella del progetto o con **Avvia RoboChess.cmd**: preferenze, Stockfish, modelli e voci sono cercati in `.local/` rispetto alla cartella corrente.

## 0.4.7 · Problemi aperti

- **Installazione di Stockfish (BUG-002).** In una prova su copia pulita il download eseguito da `scripts/stockfish.ps1` si è interrotto e il motore non è stato installato. Se accade, riesegui lo script o seleziona un eseguibile esistente in Impostazioni. La causa è da verificare.
- **Chiusura dei test Qt su Windows (BUG-003).** Dopo le selezioni estese di pytest in Qt nativo, il processo può terminare con `0xC0000005` dopo il riepilogo, con test superati e `pytest.main` pari a 0.
- **Annullamento delle mosse.** La partita locale non offre l'annullamento dell'ultima mossa; il collaudo software di dicembre 2026 lo registra come funzione assente, non come difetto.
- **Piatti 3MF stampati (BUG-013).** Con Python per Windows che usa zlib-ng, gli archivi 3MF rigenerati hanno lo stesso contenuto ma byte compressi diversi; due test di riproducibilità falliscono. Il criterio è da decidere.
- **Diagnostica robot (BUG-014).** Gli scenari «Risposta ritardata» e «Timeout» dell'emulatore fermano l'interfaccia per 120 e 300 ms, come farebbe la lettura USB reale con il suo timeout.
- **Overhead Hybrid P01 (BUG-001).** In HYBRID-002 un trasferimento su otto non ha concluso entro il limite di 45 s. Il timeout è indeterminato e non prova che la traiettoria sia impossibile. [Integrazione](../../hardware/overhead/hybrid/INTEGRAZIONE.md)

## 0.4.3 · Banco simulato

V42-01 è corretta per la scena ricostruita con il profilo predefinito. Pose e margini restano quelli del modello. Un limite di tentativi esaurito indica che la ricerca configurata non ha trovato una soluzione. L'apertura della pinza, la ripetibilità, i giochi dei servo e i volumi dei cavi richiedono il collaudo supervisionato. [Rapporto](../robotica/ROBOTICS_RELIABILITY_REPORT.md)

Per ChessQ su CPU attendi la conferma di ogni mossa. Brevissimi intervalli fra due mosse possono impedire la conferma. La robustezza dipende da luce, posa della webcam e visibilità dei pezzi. La configurazione personale al momento della prova precedente non è recuperabile dalla copia di lavoro. Il caso robotico e8c8 rimane registrato in V42-01. [Misure](../visione/PERFORMANCE_BENCHMARK.md)

## Visione neurale 0.4.2 in sviluppo

- Lo ZIP portatile è stato collaudato su Windows x64. La prima preparazione richiede circa 475 MiB dai fornitori ufficiali. I successivi avvii usano l'installazione locale. Le condizioni dei modelli scaricati per l'anteprima includono l'uso non commerciale. [Pesi e licenze](../visione/MODEL_SOURCES.md)

- Sul set locale in legno LeYOLO ha identificato esattamente 80/96 pezzi nelle tre foto provate. La conferma ibrida ha registrato 8/8 e 6/6 mosse nelle due riprese pubbliche. Le misure coprono due inquadrature. Riflessi, coperture e pose diverse richiedono ulteriore verifica. [Misure](../visione/AI_MODEL_COMPARISON.md)
- Con ChessCam MobileNetV4 v2 attivo, il percorso di riserva richiede la posizione iniziale completa e una breve attesa prima di muovere. Riflessi diversi, ombre estese, occlusioni e spostamenti della webcam possono sospendere la conferma. La modalità di riconoscimento libero può leggere posizioni arbitrarie con precisione variabile. [Misure](../visione/AI_MODEL_COMPARISON.md)
- ChessSight richiede circa 0,8–0,9 secondi per fotogramma sulla CPU misurata. Le licenze e le misure di ogni candidato sono documentate prima della scelta per la distribuzione.
- Il problema cinematico e8c8 è conservato per la versione dedicata all'affidabilità robotica.

## Webcam e scacchiera assistita 0.4.1

- Webcam USB e integrata, negoziazione DirectShow e Media Foundation e leggibilità sul legno reale richiedono collaudo utente. La ricerca prova gli indici 0–5. Gli indici possono cambiare al ricollegamento e dipendono dal backend.
- La griglia alternata richiede contrasto e bordi leggibili. Rotazioni, ombre locali e cambi di fuoco importanti possono richiedere calibrazione o conferma manuale. La fase di orientamento richiede l'identificazione di a8.
- Il tipo usa descrittori locali. Può restare senza classificazione sui pezzi simili o poco nitidi, o produrre un conflitto da correggere. Due originali identici sono otticamente indistinguibili. La mano viene rilevata tramite movimento, copertura e ambiguità dei pixel.
- La webcam verifica l'area di gioco. Catture e pedoni ritirati si conservano a lato e l'inventario registra le identità per regola. Il conteggio ottico dei depositi resta un'attività distinta.
- Nell'Anteprima 3 l'arrocco robotico e8c8 risultava aperto in V42-01. La prova della stessa mossa nella modalità manuale riguarda soltanto la scacchiera e l'inventario.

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
