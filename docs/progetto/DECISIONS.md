# Decisioni

## 0.4.3

- Riprodurre gli errori con FEN, identità e giunti di partenza. Conservare a parte il risultato della scena parziale.
- Provare l'orientamento neutro mantenendo le soglie cinematiche esistenti. Usare i due ordini disgiunti negli arrocchi standard. Il profilo hardware corrente giustifica queste modifiche. Un nuovo pianificatore globale richiederà un confronto ripetibile.
- Validare i montaggi candidati per impronta e sequenze campione. Disporre un collaudo dedicato per passare dal modello virtuale al dispositivo.

Per ChessQ si conserva l’ingresso sul fotogramma BGR intero della baseline. La prospettiva serve alla mappa fisica e alla verifica dei cambiamenti. L’app offre Default finché un altro profilo dimostra vantaggi misurabili. Il confronto tra sottocampionamento temporale e aumento della finestra è nel [benchmark](../visione/PERFORMANCE_BENCHMARK.md).

## 0.4.1

- Separare le mosse giocate a mano dalle traiettorie. La partita assistita condivide Game e il registro degli originali. La replica UCI resta pendente finché le osservazioni non corrispondono e la politica di conferma dà esito positivo.
- Conservare un singolo fotogramma pendente, la calibrazione versionata e soltanto descrittori nel profilo. L'ultimo profilo viene ricaricato localmente. L'apertura della webcam resta un'azione esplicita.

- Python 3.13 disponibile sulla macchina. Mantenere compatibilità dichiarata da Python 3.12 e indicare la versione effettivamente provata.
- Stockfish è un processo UCI locale separato, selezionabile per percorso. I test generali devono distinguere un eventuale doppio dal vero motore.
- La prima modalità di gioco assegna il Bianco all'operatore. Promozione scelta esplicitamente quando l'immagine non discrimina il tipo.
- Distinguere sempre la scena simulata, la classificazione dei pixel e la posizione logica. Le verifiche su fotogrammi sintetici non qualificano la visione sui pezzi di legno.
- Profilo virtuale e limiti meccanici di catalogo hanno funzioni diverse. L'integrazione fisica richiede un profilo misurato e un collaudo dedicato.
- La simulazione articolata usa la catena ROS di Waveshare. Ingombri cilindrici e forma delle ganasce sono approssimazioni virtuali. Base a ovest della tavola, catture a nord e riserve a sud nel profilo di esempio. I salvataggi conservano la cronologia. Il profilo di banco determina la ricostruzione dei depositi.
- Per 0.2.0 adottare NumPy e Qt per geometria, collisioni e rendering 3D software. MuJoCo offre ruote Windows e simulazione di contatto. PyBullet offre simulazione e collisioni con licenza zlib. Entrambi richiederebbero la definizione di massa, attriti e parametri della pinza fisica oltre alla catena disponibile. Il modello attuale riusa l’IK analitica, rimane riproducibile e tiene le stime visibili. [MuJoCo](https://mujoco.readthedocs.io/en/stable/python.html) · [PyBullet](https://github.com/bulletphysics/bullet3)
- La campagna limita le prese a 15° dalla verticale, prova sei tipi in uno scenario affollato e usa prove sentinella per confrontare le basi. La decisione di acquisto considera deposito e margini oltre al conteggio delle caselle.

## 0.3.0

- L'insieme fisico comprende esattamente i 32 originali. Una promozione recupera dal deposito il tipo e il colore richiesti. L'operatore decide esplicitamente se scegliere un'altra promozione legale o passare al gioco digitale.
- Due vassoi di 15 posizioni utilizzano assegnazione condivisa. I due re restano sul piano di gioco. Al più 30 originali sono depositabili e il movimento seriale usa la pinza come unico appoggio temporaneo. Dopo la cattura di promozione, prima del ritiro del pedone restano almeno due re e il pedone in gioco, quindi c'è un posto libero per il pedone. Il recupero successivo libera lo slot del pezzo promosso.
- La ricerca deterministica con budget conserva il preflight cartesiano e articolare. Il grafo di passaggi sopra la quota sicura consente correzioni locali ripetibili con costi contenuti. Conservare una prova affollata riproducibile per confrontare i montaggi.
- Il modello parametrico usa l'inviluppo ufficiale della base e controlli di auto-interferenza e pinza. Il modello della presa dipende da quote e incertezze configurabili, da misurare al banco.

## 0.4.0

- Continuare con OpenCV e confronto di descrittori locali spiegabili. PyTorch e ONNX Runtime rimangono candidati per un confronto con un corpus reale indipendente, dopo aver misurato copertura ed errori.
- Iniziare con una scacchiera senza marker. ArUco o AprilTag possono integrare l'orientamento se il legno o la riflessione impediscono di riconoscere i vertici. L'app può operare con quattro vertici manuali.
- Collegare il turno autonomo e il piano verificato al medesimo inventario e viewport. Per le promozioni ottiche mantenere conferma esplicita, anche se un tipo può essere suggerito.
- Per il gioco simulato usare una visuale libera nei riscontri della posizione. Riprodurre braccio e mani come prove di occlusione. Sul banco serve misurare una posa di osservazione sicura con campo libero.
