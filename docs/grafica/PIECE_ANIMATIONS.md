# Animazioni dei pezzi · 0.4.9.dev2

Codice: `robochess/board_animation.py` (pianificazione e avanzamento) e `robochess/views.py` (sincronizzazione con
lo stato della partita). Le animazioni sono identiche nelle due visualizzazioni: la 2D e la 3D ricevono le stesse
posizioni intermedie in coordinate di scacchiera.

## Principio

Un'animazione **rappresenta soltanto una mossa già confermata**. La scacchiera confronta, al momento del disegno,
la posizione mostrata in precedenza con quella autorevole (partita della sessione, scena del banco simulato o
posizione di analisi):

- se differiscono esattamente di una mossa, in avanti o all'indietro, parte la transizione;
- in tutti gli altri casi (nuova partita, caricamento, più mosse insieme, scena del banco a metà trasferimento) la
  scacchiera si allinea subito, senza animazione.

Registrazione della mossa, orologi, Stockfish, invio online, archivio e voce **non attendono mai** un'animazione.
Una nuova mossa durante un'animazione la conclude all'istante e parte dalla posizione autorevole: non esiste coda,
quindi nessun ritardo che cresce e nessuna scacchiera ferma a metà.

## Tempo, velocità e andamento

- Avanzamento a tempo con `QVariantAnimation`: su un PC lento si disegnano meno fotogrammi, ma la durata resta
  quella scelta. Nessuna attesa nel thread grafico.
- Velocità: **Disattivate** 0 ms, **Rapide** 100 ms, **Normali** 200 ms (predefinite), **Fluide** 350 ms,
  **Personalizzate** 50–1000 ms.
- Andamento con accelerazione e decelerazione (`InOutCubic`); per durate fino a 120 ms e con il movimento ridotto,
  sola decelerazione (`OutCubic`).
- **Movimento ridotto:** i pezzi non scorrono; compaiono nella casella di arrivo con una dissolvenza di 120 ms.

## Tipi di mossa

| Mossa | Rappresentazione |
|---|---|
| Normale | Il pezzo scorre dalla casella di partenza a quella di arrivo. |
| Cattura | Il pezzo catturato resta sotto e svanisce nella seconda metà del movimento (`t` da 0,45 a 1). Disattivabile. |
| Arrocco corto e lungo | Re e torre si muovono insieme in un'unica transizione; anche nella notazione «re cattura torre». |
| En passant | Il pedone catturato svanisce dalla sua casella reale (per esempio c5 per d5×c6). |
| Promozione | La finestra di scelta resta quella della partita; dopo la conferma il pedone scorre e, dal 60 % del percorso, sfuma nel pezzo scelto (donna, torre, alfiere o cavallo). |
| Cavallo | In 2D movimento fluido con un leggero ingrandimento a metà; in 3D un piccolo salto (0,32 caselle) a parabola. Nessun uso della cinematica del robot. |
| Trascinamento | Il pezzo rilasciato resta dove è stato lasciato: non torna indietro per poi animarsi. |
| Navigazione all'indietro (analisi, archivio, «Riprova la mossa») | La mossa si ripercorre al contrario e il pezzo catturato ricompare. |

## Sincronizzazione

| Evento | Comportamento |
|---|---|
| Risposta rapida di Stockfish | La mossa precedente termina all'istante, poi parte la risposta. |
| Più mosse in un solo aggiornamento | Allineamento immediato. |
| Annullamento, nuova partita, caricamento | Allineamento immediato. |
| Cambio 2D/3D | L'animazione in corso termina; posizione, turno e orologi invariati. |
| Partita automatica (computer contro computer) | Ogni mossa si anima con la durata scelta, senza accumulo. |
| Pagina nascosta o finestra chiusa | Nessuna animazione resta in sospeso (`hideEvent`, `closeEvent`). |
| Partita online veloce | Durata massima 60 ms (UltraBullet), 80 ms (Bullet), 120 ms (Blitz). |
| Riconnessione online | Lo stato ricevuto dal server si allinea come una nuova posizione (una mossa: animata; di più: immediata). |
| Modalità con robot | La scacchiera segue la scena confermata del banco simulato: animazione grafica separata dalla traiettoria; una mossa del robot non riuscita non appare mai come eseguita. |

## Contatori e misure

`Animator.started`, `completed` e `interrupted` servono alle prove e a `scripts/graphics_benchmark.py`, che misura
fotogrammi e intervalli durante pedone, cavallo, cattura e arrocco a 200 e 350 ms, in 2D e in 3D
([Benchmark](GRAPHICS_BENCHMARK.md)). Le prove sono in `tests/test_board_animation.py`.
