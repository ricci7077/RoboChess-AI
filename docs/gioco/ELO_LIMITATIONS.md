# Limiti dell'Elo dei livelli · RoboChess AI 0.4.9.dev1

L'Elo mostrato accanto a un livello è la **forza obiettivo dell'avversario**, non una misura del giocatore.

## Elo nativi (1320–3190)

- Applicati da Stockfish con `UCI_LimitStrength` e `UCI_Elo`. Secondo il codice sorgente di Stockfish, la scala è
  tarata su partite rapide (CCRL Blitz, «approssimativamente» da 1320 a 3190) tramite un adattamento dell'abilità
  interna; un `UCI_Elo` impostato prevale su `Skill Level`.
- La documentazione in linea di Stockfish non era raggiungibile durante il lavoro (pagine wiki non trovate): i
  dati provengono dal sorgente e dalle opzioni dichiarate dal motore installato, lette all'avvio.
- La forza effettiva dipende dal tempo di calcolo per mossa, dall'hardware e dalla cadenza: con 0,25 s per mossa
  e un solo thread su un PC diverso da quello di taratura lo scarto può essere di centinaia di punti.
- La scala CCRL non coincide con l'Elo FIDE né con i rating di Lichess o Chess.com.

## Elo sperimentali (800–1319)

- Stockfish non scende sotto 1320; RoboChess ottiene livelli più bassi scegliendo talvolta varianti peggiori
  (vedi [ENGINE_DIFFICULTY.md](ENGINE_DIFFICULTY.md)).
- I numeri 800, 1000 e 1200 sono **etichette indicative**: non sono stati tarati con partite contro giocatori o
  motori di forza nota. La progressione è verificata solo in senso qualitativo: su posizioni tattiche semplici,
  «Primi passi» sbaglia più spesso della forza piena (prova con Stockfish 19 reale in `tests/test_difficulty.py`).
- Lo stile può risultare innaturale (mosse forti alternate a imprecisioni), diverso da quello di un principiante.

## Statistiche

- Le percentuali per livello descrivono i risultati contro quel livello in questa postazione; con poche partite
  non sono significative.
- RoboChess non stima il rating dell'utilizzatore dai risultati contro Stockfish; i rating online restano
  separati e vengono solo da Lichess e Chess.com.

## Che cosa non è stato fatto

- Nessuna campagna di taratura degli Elo sperimentali (richiederebbe migliaia di partite contro avversari tarati).
- Nessun servizio esterno, nessun addestramento, nessun download di tabelle Elo.
