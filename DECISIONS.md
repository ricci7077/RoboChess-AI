# Decisioni

- Python 3.13 disponibile sulla macchina. Mantenere compatibilità dichiarata da Python 3.12 e indicare la versione effettivamente provata.
- Stockfish è un processo UCI locale separato, selezionabile per percorso. I test generali devono distinguere un eventuale doppio dal vero motore.
- La prima modalità di gioco assegna il Bianco all'operatore. Promozione scelta esplicitamente quando l'immagine non discrimina il tipo.
- Distinguere sempre la scena simulata, la classificazione dei pixel e la posizione logica. Le verifiche su fotogrammi sintetici non qualificano la visione sui pezzi di legno.
- Profilo virtuale e limiti meccanici di catalogo hanno funzioni diverse. L'integrazione fisica richiede un profilo misurato e un collaudo dedicato.
- La simulazione articolata usa la catena ROS di Waveshare. Ingombri cilindrici e forma delle ganasce sono approssimazioni virtuali. Base a ovest della tavola, catture a nord e riserve a sud nel profilo di esempio. I salvataggi conservano la cronologia. Il profilo di banco determina la ricostruzione dei depositi.
- Per 0.2.0 adottare NumPy e Qt per geometria, collisioni e rendering 3D software. MuJoCo offre ruote Windows e simulazione di contatto. PyBullet offre simulazione e collisioni con licenza zlib. Entrambi richiederebbero la definizione di massa, attriti e parametri della pinza fisica oltre alla catena disponibile. Il modello attuale riusa l’IK analitica, rimane riproducibile e tiene le stime visibili. [MuJoCo](https://mujoco.readthedocs.io/en/stable/python.html) · [PyBullet](https://github.com/bulletphysics/bullet3)
- La campagna limita le prese a 15° dalla verticale, prova sei tipi in uno scenario affollato e usa prove sentinella per confrontare le basi. La decisione di acquisto considera deposito e margini oltre al conteggio delle caselle.
