# Scacchiera: grafica 2D e 3D · 0.4.9.dev2

Dalla revisione intermedia **0.4.9.dev2 · Advanced Graphics & Animations** la scacchiera ha due visualizzazioni
della stessa partita:

| Visualizzazione | Cosa mostra | Quando conviene |
|---|---|---|
| **2D — Classica** (predefinita) | Scacchiera vista dall'alto, pezzi vettoriali originali, coordinate esterne. | Lettura rapida, finestre piccole, PC lenti. |
| **3D — Prospettica** | Scacchiera inclinata con spessore, pezzi Staunton tridimensionali, luce e ombre. | Partite rilassate, analisi, presentazioni. |

La vista 3D **non è il simulatore del robot**: non mostra braccio, struttura, vassoi o traiettorie e non avvia
cinematica, pianificatore, collisioni, CAD, calibrazione, webcam o porte seriali. Le due visualizzazioni leggono
la stessa partita, quindi cambiarle non modifica posizione, cronologia, turno, colore, orologi, livello Elo,
Stockfish, stato online o risultato.

## Attivare la vista 3D

1. Apri **Partita locale**.
2. Nell'intestazione, accanto al selettore dell'anteprima del banco, premi **3D**. Per tornare alla vista classica
   premi **2D**.

La scelta vale per tutte le scacchiere (partita, online, Allenatore, archivio, analisi, banco fisico) e resta
salvata. Si può anche impostare in **Impostazioni → Grafica e animazioni → Visualizzazione**. Nelle nuove
installazioni la visualizzazione predefinita è la 2D.

Se il sistema grafico non riesce a disegnare la vista 3D, RoboChess torna da solo alla 2D e lo segnala nella barra
di stato con il messaggio «Scacchiera 3D non disponibile…». La partita continua senza interruzioni.

## Scacchiera 2D migliorata

- **Pezzi vettoriali originali**, ricavati dagli stessi profili dei pezzi 3D (`robochess/piece_models.py`):
  corona a punte della donna, croce del re, merli della torre, taglio dell'alfiere, criniera e occhio del cavallo.
  Riempimenti uniformi avorio `#F8F3DF` ed ebano `#26322C` in tutte le palette: restano riconoscibili anche dalle
  prove a pixel.
- **Pezzi allineati ai pixel** del dispositivo e disegnati una volta per dimensione: nitidi a ogni DPI.
- Stesse dimensioni, margini e coordinate esterne della versione precedente (`geometry_cells()` invariato).
- Il pezzo trascinato **segue il puntatore**, leggermente ingrandito; al rilascio su una casella non valida torna
  al suo posto.

## Evidenziazioni (2D e 3D)

Ogni evidenziazione usa una forma oltre al colore e nessuna lampeggia.

| Stato | Forma | Colore |
|---|---|---|
| Pezzo selezionato | Riquadro interno con bordo | Giallo della palette |
| Mosse legali | Punto centrale | Verde scuro semitrasparente |
| Catture possibili | Quattro triangoli negli angoli | Verde scuro |
| Ultima mossa | Casella colorata e triangolo nell'angolo in alto a sinistra | Toni «ultima mossa» della palette, triangolo blu |
| Scacco | Casella rossa con alone circolare | Rosso |
| Scaccomatto | Come lo scacco, alone più intenso | Rosso |
| Caselle dell'Allenatore | Riquadro con bordo spesso | Blu |
| Frecce dell'Allenatore e dell'analisi | Freccia con bordo scuro sottile; tratteggiata per le risposte | Colori dell'analisi |
| Casella sotto il puntatore (pezzo selezionato) | Doppio contorno bianco e blu | — |
| Cursore da tastiera | Riquadro tratteggiato | Arancione |

Nella vista 3D le frecce e le evidenziazioni sono disegnate **sul piano della scacchiera** con la stessa
proiezione delle caselle, sopra i pezzi per restare leggibili.

## Interazione

| Azione | Mouse | Tastiera |
|---|---|---|
| Selezionare un pezzo | Clic sul pezzo (anche sulla parte che sporge sulla casella dietro, in 3D) | Frecce per muovere il cursore, Invio o Spazio |
| Muovere | Clic sulla destinazione, oppure trascinamento e rilascio | Frecce fino alla destinazione, Invio |
| Annullare la selezione | Clic destro, oppure nuovo clic sul pezzo | Backspace, oppure Invio sulla casella selezionata |
| Promozione | Finestra di scelta del pezzo, come prima | Idem |
| Mossa scritta | Campo «Mossa» (SAN o UCI) | Idem |

Il primo tasto freccia mostra il cursore sul pezzo selezionato, oppure davanti al re, senza spostarlo. **Esc
resta l'arresto software** della finestra principale (funzione di sicurezza): annulla anche la selezione, ma
ferma il simulatore. La rotellina del mouse non ingrandisce e non ruota la vista 3D.

Le regole restano quelle della partita: una mossa non valida mostra «Scegli una delle destinazioni indicate.» e la
posizione resta invariata. In modalità digitale sono disponibili tutte le promozioni; nelle modalità fisica e con
robot valgono i limiti dell'inventario di 32 pezzi, segnalati nella finestra di scelta.

## Modalità di gioco

- **Senza robot · Digitale:** 2D e 3D, animazioni complete. Nessun calcolo robotico (provato con
  `tests/test_board3d.py::test_two_clicks_drag_and_keyboard_in_3d_without_robotics`).
- **Con robot (simulazione):** 2D e 3D accanto all'anteprima del banco. La scacchiera mostra la scena confermata
  del banco simulato: l'animazione grafica è separata dalla traiettoria virtuale e una mossa del robot non riuscita
  non appare mai come eseguita (quando la scena non corrisponde a una mossa, la scacchiera si allinea senza
  animazione).
- **Online:** 2D e 3D disponibili. Le animazioni non ritardano invio delle mosse, orologi o eventi e durano al
  massimo 60 ms in UltraBullet, 80 ms in Bullet e 120 ms in Blitz. Il **Fair Play** nasconde caselle e frecce
  dell'Allenatore e dell'analisi in entrambe le visualizzazioni (controllo in `BoardView.frame()`, oltre ai blocchi
  centralizzati in `robochess/fair_play.py`).

## Documenti correlati

[Vista 3D](CHESSBOARD_3D.md) · [Animazioni](PIECE_ANIMATIONS.md) · [Impostazioni](GRAPHICS_SETTINGS.md) ·
[Architettura del rendering](RENDERING_ARCHITECTURE.md) · [Benchmark](GRAPHICS_BENCHMARK.md) ·
[Prove](GRAPHICS_TEST_REPORT.md) · [Schermate](../ui/screenshots/grafica/)
