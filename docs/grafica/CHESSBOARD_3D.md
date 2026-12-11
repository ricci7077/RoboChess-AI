# Scacchiera 3D prospettica · 0.4.9.dev2

Vista 3D della partita con **inquadratura fissa**: scacchiera e pezzi, nessun elemento robotico. Codice in
`robochess/board3d.py` (scacchiera, telecamera, disegno, selezione) e `robochess/piece_models.py` (modelli dei
pezzi).

## Scelta della tecnologia

Valutate sul PC di sviluppo (Windows 11, Python 3.14.8, PySide6 6.12.1), in ordine di preferenza:

| Opzione | Esito della verifica | Decisione |
|---|---|---|
| Qt Quick 3D (`PySide6.QtQuick3D`) | Modulo assente nella distribuzione PySide6 installata. | Scartata: richiederebbe un'installazione diversa. |
| Qt 3D (`PySide6.Qt3DCore`) | Modulo assente; Qt 3D è inoltre in manutenzione. | Scartata. |
| OpenGL (`QOpenGLWidget`) con shader | `QtOpenGL` presente, ma nessun binding Python delle funzioni GL (`PyOpenGL`, `moderngl` assenti); le prove offscreen non hanno GPU. | Scartata: nuova dipendenza e prove non eseguibili senza GPU. |
| Motore esterno (Panda3D, Ursina, Godot…) | Non installati. | Scartati: dipendenze pesanti senza beneficio per una scena fissa. |
| **QPainter 2.5D** (scelta) | Funziona con il solo PySide6, anche offscreen e senza GPU; risultato deterministico. | **Adottata.** Nessuna nuova dipendenza. |

Con sprite dei pezzi e omografia del piano la vista 3D anima a 56–60 fotogrammi al secondo e ridisegna una
posizione in 1–5 ms; le misure sono in [Benchmark](GRAPHICS_BENCHMARK.md). Non c'è finta 3D: piano e pezzi sono proiettati da una
telecamera prospettica reale.

## Telecamera fissa

| Parametro | Valore | Note |
|---|---|---|
| Inclinazione sul piano | **52°** (`ELEVATION_DEG`) | Scelta con la misura qui sotto: compromesso fra effetto prospettico e caselle coperte dai pezzi. |
| Distanza dell'occhio | 26 caselle (`DISTANCE`) | Focale lunga: poca distorsione, i pezzi lontani restano grandi. |
| Posizione | Davanti al centro del lato del giocatore in basso | Vista frontale e simmetrica (provata). |
| Adattamento | Scala calcolata da scacchiera, cornice, spessore e pezzi più alti | Mai tagliata, a ogni rapporto d'aspetto. |
| Controlli | Nessuno | Niente rotazione, panoramica, zoom o rotellina. |

Taratura dell'inclinazione (finestra 640×520, posizione iniziale e un mediogioco, 25 punti per casella; misura
dell'11 dicembre 2026):

| Inclinazione | Punti che selezionano la casella più coperta | Larghezza lato lontano / vicino | Profondità / larghezza del piano |
|---|---|---|---|
| 40° | 13 / 25 (e2 nel mediogioco) | 0,79 | 0,58 |
| 45° | 16 / 25 | 0,80 | 0,64 |
| 48° | 18 / 25 | 0,81 | 0,67 |
| **52°** | **21 / 25** | **0,83** | **0,72** |
| 55° | 22 / 25 | 0,84 | 0,75 |
| 60° | 24 / 25 | 0,86 | 0,80 |

Sotto i 48° i pezzi della prima traversa coprono troppo la seconda; sopra i 55° la scacchiera si avvicina alla vista
dall'alto e la profondità si perde. Le prove richiedono almeno 10 punti su 25 per ogni casella.

Con il Nero in basso la scacchiera è ruotata di 180°: la telecamera resta la stessa e cambia solo la corrispondenza
fra caselle e coordinate di vista.

## Disegno

1. **Strato statico** (rigenerato solo se cambiano dimensione, DPI, palette, orientamento, coordinate o qualità):
   ombra sul tavolo, bordo anteriore con lo spessore (0,30 caselle), piano con caselle, cornice (0,50 caselle),
   venatura procedurale del legno (palette Legno) e coordinate sulla cornice. Il piano è una texture proiettata
   con un'**omografia esatta** (`QTransform.quadToQuad`), quindi caselle e coordinate stanno davvero sul piano.
2. **Evidenziazioni** sotto i pezzi (ultima mossa, selezione, scacco, Allenatore), proiettate con la stessa omografia.
3. **Ombre** morbide dei pezzi sul piano (disattivabili; assenti in qualità Bassa).
4. **Pezzi** dal più lontano al più vicino, ciascuno ridotto secondo la profondità.
5. **Frecce**, casella sotto il puntatore e cursore da tastiera, sopra i pezzi.

Ogni pezzo è uno **sprite** ricavato dal suo solido 3D: vista ortografica locale con l'inclinazione con cui la
telecamera vede quella casella (quantizzata), luce principale e di riempimento, riflesso satinato, occlusione
ambientale alla base, sovracampionamento e contorno sottile. Gli sprite si memorizzano per tipo, colore,
inclinazione, risoluzione e qualità; la risoluzione procede a scaglioni geometrici di 2^(1/4), così ridimensionare
la finestra non rigenera tutto.

## Modelli dei pezzi: provenienza e licenza

I sei pezzi Staunton sono **modelli procedurali originali** di RoboChess AI, scritti per questo progetto in
`robochess/piece_models.py` e distribuiti con la licenza del progetto. Non usano file, texture o modelli di
terzi: nessun download e nessuna risorsa aggiunta a `RESOURCE_MANIFEST.json`.

| Pezzo | Altezza (caselle) | Costruzione | Facce Bassa / Media / Alta |
|---|---|---|---|
| Pedone | 0,62 | Profilo di rivoluzione con collare e testa sferica | 588 / 1420 / 3450 |
| Torre | 0,69 | Rivoluzione con 4 merli e feritoie | 416 / 884 / 1964 |
| Cavallo | 0,81 | Base di rivoluzione e testa estrusa da un profilo laterale, spessore rastremato, occhi | 325 / 636 / 1342 |
| Alfiere | 0,91 | Rivoluzione con mitra e bottone | 660 / 1560 / 3720 |
| Donna | 0,98 | Rivoluzione con corona di 8 sfere | 928 / 1836 / 4006 |
| Re | 0,93 + croce fino a 1,06 | Rivoluzione e croce in due blocchi | 516 / 1152 / 2622 |

Nella vista 3D le altezze sono moltiplicate per 1,25 (`PIECE_STRETCH`) per le proporzioni Staunton. I cavalli
sono ruotati di circa 11° per mostrare il muso di tre quarti. Materiali: avorio (236, 226, 204) ed ebano
(64, 54, 49), bianco e nero puri con la palette Alto contrasto. Le icone 2D derivano dagli stessi profili.

## Selezione delle caselle

La casella sotto il puntatore si ricava invertendo l'omografia del piano: è l'equivalente del ray casting sul piano
della scacchiera. Poiché in prospettiva un pezzo alto può coprire parte della casella dietro, la scelta segue
quest'ordine (`Renderer3D.square_at`):

1. con un pezzo selezionato, una destinazione legale visibile (il pezzo da catturare oppure la casella del piano);
2. il pezzo che si trova proprio nella casella del piano sotto il puntatore;
3. il pezzo visibile più vicino (canale alfa dello sprite), per esempio la testa che sporge sulla casella dietro;
4. la casella del piano.

Le prove verificano, per la posizione iniziale, un mediogioco e la scacchiera vuota, con il Bianco e con il Nero in
basso, che il centro di ogni casella occupata selezioni il proprio pezzo e che **ogni casella** abbia almeno 10
punti su 25 che la selezionano. La casella che verrà scelta è sempre mostrata dal contorno sotto il puntatore.

## Qualità e ombre

| Qualità | Lati dei solidi | Sovracampionamento | Passo dell'inclinazione | Ombre |
|---|---|---|---|---|
| Bassa | 12 | 2× | 4° | Assenti |
| Media (predefinita) | 20 | 2× | 2° | Facoltative |
| Alta | 30 | 3× | 1° | Facoltative |

## Ripiego sul 2D

- Prima dell'attivazione, `three_d_support()` prova la proiezione in questo sistema grafico.
- Durante il disegno, qualsiasi eccezione della vista 3D termina il disegno, riporta la scacchiera in 2D, emette
  `view_fallback` e la finestra principale mostra il messaggio. L'avvio non dipende mai dalla vista 3D.

## Limiti noti

- I pezzi sono sprite orientati per riga: un pezzo in movimento cambia inclinazione a scatti di 1–4°, impercettibili
  nelle prove visive ma non nulli.
- Le ombre sono macchie morbide, non proiezioni geometriche della sagoma.
- Il primo passaggio alla 3D e l'attraversamento di uno scaglione di risoluzione generano gli sprite (fino a circa
  100 ms una tantum; vedi [Benchmark](GRAPHICS_BENCHMARK.md)).
