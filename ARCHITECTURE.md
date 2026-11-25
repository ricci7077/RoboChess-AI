# Architettura

Pacchetto robochess. La GUI PySide6 invia intenti al coordinatore di sessione. python-chess mantiene la posizione e lo storico delle sole mosse completate. Il motore UCI locale riceve una copia della posizione. Il sottosistema visivo trasforma fotogrammi in osservazioni per casella. Il pianificatore converte una mossa legale in trasferimenti tra caselle, deposito catture e riserva di promozione. La scena simulata mantiene un inventario distinto dalla posizione logica.

Confini: motion gestisce geometria, profilo configurabile, piano e robot virtuale; vision gestisce sorgenti, calibrazione e classificazione; protocol gestisce comandi e trasporti Waveshare; session coordina transazioni e verifica; gui presenta lo stato e scandisce il movimento attraverso il ciclo eventi. Il movimento reale richiede misura di giunti, ingombri, presa e arresto sul banco. Un errore sospende la transazione. La ripresa simulata ricostruisce il mondo dall'ultima posizione confermata.

Il pianificatore cartesiano verifica spazio, ingombri e quote. Il preflight articolare converte ogni tratto in una sequenza continua di giunti nel riferimento ROS, controlla ostacoli e autocollisioni approssimate e consegna le pose alla sessione e alla vista 3D. Il trasporto lavora nel riferimento del firmware. L'adattatore didattico offline verifica sequenze insegnate con trasporto simulato. [Modello articolato](docs/SIMULAZIONE.md)

La persistenza conserva posizione iniziale e sequenza di mosse per ripristinare anche ripetizioni, diritti di arrocco ed en passant. Il salvataggio usa sostituzione atomica. Configurazione del motore e profili di calibrazione sono distinti dalla partita.
