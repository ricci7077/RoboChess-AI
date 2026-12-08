# Architettura

## Gioco online da 0.4.6

`OnlineController` coordina l’account, gli stream e gli invii Qt. `OnlineGame` ricostruisce la posizione legale da FEN e cronologia UCI del server. I provider condividono il trasporto asincrono, il modello dello storico e la revisione. Lichess fornisce il gioco, Chess.com legge dati pubblici e il provider mock esiste nella suite offline. La scacchiera Qt riusa `BoardView` con orientamento e posizione online separati dalla sessione locale. Il web su loopback legge uno snapshot senza credenziali.

Il blocco Fair Play viene applicato centralmente agli ingressi di analisi. Interrompe i calcoli attivi prima di mostrare la partita e rimane attivo durante il recupero. Il file di recupero locale contiene solo account e partite da verificare. [Guida Fair Play](docs/common/ONLINE_FAIR_PLAY.md)

Il montaggio robotico è selezionato dal profilo e dal modello cinematico della sessione. [Architettura Desktop, Overhead e CORE](docs/common/SHARED_ARCHITECTURE.md)

Nel preflight 0.4.3, `MoveRequest` può produrre due ordini per l'arrocco standard. `ArticulatedRun` restituisce la rotta verificata e conserva, se c'è una variante, i waypoint originari per la vista 3D. L'archivio di un arresto conserva l'ultima posizione confermata e un rilievo separato della scena parziale. Il ripristino simulato parte dall'inventario confermato. [Pianificazione e misure](MOTION_PLANNING_REPORT.md)

La schermata Visione AI osserva la sorgente e abilita Gioca solo a posizione iniziale stabile. La conferma fisica usa `PhysicalGame`, inventario e regole esistenti. Calibrazione, Diagnostica, Impostazioni e Simulatore 3D possiedono i rispettivi controlli. [Visione AI](AI_VISION_ARCHITECTURE.md)

### Scacchiera fisica assistita da 0.4.1

PhysicalGame gestisce l'avanzamento indipendentemente dalla simulazione. Condivide Game, python-chess e i trasferimenti dell'inventario dei 32 originali. Un risultato UCI viene registrato come richiesta. La partita cambia dopo una lettura stabile compatibile con la richiesta. Le sorgenti ottiche e le verifiche della calibrazione risiedono in VisionPanel e live_vision. La GUI conserva separati tipo visivo, deduzione e posizione ufficiale. [Visione](VISION_ARCHITECTURE.md) · [Guida partita](PHYSICAL_CHESS_MODE.md)

Pacchetto robochess. La GUI PySide6 invia intenti al coordinatore di sessione. python-chess mantiene la posizione e lo storico delle sole mosse completate. Il motore UCI locale riceve una copia della posizione. Il sottosistema visivo trasforma fotogrammi in osservazioni per casella. Il pianificatore converte una mossa legale in trasferimenti tra caselle e vassoi condivisi. La scena simulata mantiene un inventario distinto dalla posizione logica.

Confini: motion gestisce geometria, profilo configurabile, piano e robot virtuale; vision gestisce sorgenti, calibrazione e classificazione; protocol gestisce comandi e trasporti Waveshare; session coordina transazioni e verifica; gui presenta lo stato e scandisce il movimento attraverso il ciclo eventi. Il movimento reale richiede misura di giunti, ingombri, presa e arresto sul banco. Un errore sospende la transazione. La ripresa simulata ripristina la posizione confermata e le ubicazioni salvate dei pezzi originali.

Il pianificatore cartesiano verifica spazio, ingombri e quote. Il preflight articolare converte ogni tratto in una sequenza continua di giunti nel riferimento ROS, controlla ostacoli e autocollisioni approssimate e consegna le pose alla sessione e alla vista 3D. Il trasporto lavora nel riferimento del firmware. L'adattatore didattico offline verifica sequenze insegnate con trasporto simulato. [Modello articolato](docs/SIMULAZIONE.md)

La persistenza conserva posizione iniziale e sequenza di mosse per ripristinare anche ripetizioni, diritti di arrocco ed en passant. Il salvataggio usa sostituzione atomica. Configurazione del motore e profili di calibrazione sono distinti dalla partita.

Da 0.2.0 `ArmGeometry` è un parametro immutabile del profilo. `ArticulatedRun` usa pose e geometria per la sequenza cartesiana. `JointRun` controlla l’interpolazione angolare manuale. Il viewport legge posa e scena correnti. `reachability` riusa il pianificatore e produce evidenza per sito senza modificare la partita. Il configuratore avvia una campagna cancellabile su coda separata. Stockfish e preflight si eseguono fuori dal ciclo Qt. Solo il thread GUI applica il piano corrente validato. Il file di partita mantiene il replay della 0.1 e aggiunge preferenze e orologio.

### Inventario e ricerca da 0.3.0

`inventory` mantiene 32 identità, dalla casella iniziale. I piani di gioco portano lo stato iniziale e quello finale e identificano i pezzi ad ogni presa e rilascio. `Session` applica la mossa a python-chess dopo i riscontri di inventario e colore. Entrambi i viewport leggono la stessa scena. In caso di divergenza visiva si sospende la transazione e si marcano incerte le identità interessate. La modalità digitale aggiorna direttamente python-chess.

`move_candidates` ordina alternativamente gli slot liberi e le fonti di promozione. `plan_route` prova il percorso diretto e cerca combinazioni di assetti, rotazioni e passaggi a quota sicura. `reachability` usa lo stesso preflight senza modificare la partita. Gli archivi includono anche l'inventario confermato. Un vecchio archivio viene rigiocato per recuperare lo stato fisico quando le identità sono compatibili. In caso contrario la GUI permette l'apertura digitale.

### Visione e autonomia da 0.4.0

`virtual_camera` produce pixel dalle mesh, `vision` calibra e riconosce l'occupazione, `optics` misura qualità, tempo, tipo e vassoi. `AutonomousGame` coordina acquisizioni e proposte. `Session` registra il turno solo dopo validazione di inventario, percorso e riscontro ottico. Visione AI usa una coda a un fotogramma per le fonti continue. [Dettaglio e transizioni](VISION_ARCHITECTURE.md)
