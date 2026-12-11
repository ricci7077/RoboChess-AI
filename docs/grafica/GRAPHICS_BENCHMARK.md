# Benchmark della grafica · prima e dopo la 0.4.9.dev2

Misure di `scripts/graphics_benchmark.py` sullo stesso PC, con lo stesso script, sul codice **prima**
(`main` `4d89b94`, 0.4.9.dev1, estratto con `git archive`) e **dopo** (0.4.9.dev2, ramo `codex/grafica-animazioni`).
Ogni scenario gira in un processo separato e in una finestra Qt nativa; nessun dispositivo, rete o archivio
personale, solo posizioni sintetiche e preferenze temporanee.

Ambiente: Windows 11 Pro, processore Intel64 Family 6 Model 183, Python 3.14.8, PySide6 6.12.1; schermo
1920×1080 al 150 %, quindi le dimensioni in pixel logici valgono 1,5 pixel del dispositivo. JSON delle esecuzioni in
`.local/audit/grafica/benchmark/` (non versionati).

```powershell
.\.venv\Scripts\python -m scripts.graphics_benchmark --output .local\audit\graphics_after.json --label dopo
.\.venv\Scripts\python -m scripts.graphics_benchmark --only resize first_paint idle startup --output <file>
```

## Correzioni del metodo durante la misura

Tre campi della prima versione dello script misuravano altro: sono stati corretti e **rimisurati su entrambe le
versioni** del codice. I numeri errati non compaiono qui.

- **Primo disegno.** Un `repaint()` subito dopo `show()` non disegna, perché la finestra nativa non è ancora
  esposta: i circa 57 ms registrati erano la creazione della finestra. Ora si cronometra il primo `paintEvent`.
- **Disegni a riposo.** Per il codice di prima il contatore restava a 0 senza misurare nulla. Ora si contano i
  `paintEvent` della classe, uguali in entrambe le versioni. Anche il ciclo d'attesa, ogni 2 ms, pesava sulla CPU
  misurata: ora attende 20 ms fra un giro di eventi e l'altro, su 6 s.
- **«Secondo disegno»** sommava tutti i campioni: è stato tolto e sostituito dallo scenario di ridimensionamento.

Un controllo a parte conferma che i ridisegni cronometrati degli altri scenari disegnano davvero, in entrambe le
versioni: 40 su 40 e 5 ridimensionamenti su 5.

## Ridisegno completo della scacchiera

Mediana / 95° percentile di 40 ridisegni, in millisecondi. Il prima ha solo la 2D.

| Posizione | Lato (px logici) | Prima 2D | Dopo 2D | Dopo 3D |
|---|---|---|---|---|
| iniziale | 480 | 7,34 / 13,38 | 0,59 / 2,11 | 1,84 / 2,50 |
| iniziale | 720 | 8,93 / 13,81 | 1,06 / 2,70 | 3,21 / 3,98 |
| iniziale | 960 | 11,58 / 16,87 | 1,46 / 3,47 | 4,89 / 6,71 |
| mediogioco | 480 | 6,80 / 13,40 | 0,59 / 1,24 | 1,98 / 3,13 |
| mediogioco | 720 | 9,50 / 12,43 | 1,14 / 1,91 | 3,19 / 3,94 |
| mediogioco | 960 | 10,98 / 15,23 | 1,61 / 2,04 | 4,65 / 5,87 |
| finale | 480 | 2,63 / 3,39 | 0,50 / 0,97 | 0,86 / 1,35 |
| finale | 720 | 3,44 / 4,34 | 0,80 / 3,49 | 1,58 / 2,28 |
| finale | 960 | 4,13 / 7,94 | 1,25 / 2,72 | 3,05 / 5,02 |

La 2D è 3–12 volte più rapida perché case e coordinate sono uno strato in cache e ogni pezzo è un'immagine già
pronta. La 3D resta sotto i 5 ms di mediana anche a 960 px.

## Ridimensionamento

Lato da 480 a 960 px e ritorno, a passi di 12 px, con un ridisegno a ogni passo: 81 campioni, in ms.

| Versione | Esecuzioni | Mediana | 95° percentile | Massimo |
|---|---|---|---|---|
| Prima 2D | 3 | 10,76–11,26 | 13,01–13,32 | 13,61–14,38 |
| Dopo 2D | 3 | 7,94–8,27 | 11,41–12,97 | 12,53–13,85 |
| Dopo 3D | 3 | 10,05–10,58 | 45,96–48,21 | 92,08–92,93 |

La prima misura della 2D dopo le modifiche dava 14,16 ms di mediana, più lenta di prima: ogni nuova dimensione
ripassava il tratto del contorno delle icone. Ora il contorno è convertito in superficie una volta per pezzo
(`_stroked_outline`), con 4/255 di differenza massima per canale sui bordi; le prove a pixel sono invariate. In 3D
i picchi sono i quattro cambi di scaglione per verso, che rigenerano sprite e texture (limite noto).

## Primo disegno

Primo `paintEvent` di una scacchiera nuova a 720 px, con la preparazione delle risorse, in 3 esecuzioni. Fra
parentesi il tempo dalla comparsa della finestra alla fine del disegno e la memoria (working set) prima e dopo.

| Versione | Primo disegno (ms) | Dalla comparsa (ms) | Memoria (MiB) |
|---|---|---|---|
| Prima 2D | 24,4–25,1 | 84,0–85,6 | 80 → 96 |
| Dopo 2D | 26,3–29,4 | 86,8–89,6 | 81 → 103 |
| Dopo 3D | 108,5–110,0 | 116,2–118,4 | 104 → 123 |

La 3D è misurata dopo la 2D nello stesso processo, quindi non paga la creazione iniziale di Qt. Il suo costo
riguarda una sola volta per sessione: sprite e texture restano poi in cache.

## Animazioni

Il prima non ha animazioni: le mosse comparivano istantaneamente. Fotogrammi effettivi con Qt nativo, scacchiera
da 720 px.

| Vista | Durata | Mossa | Fotogrammi | Fotogrammi/s | Intervallo mediana / p95 / max (ms) |
|---|---|---|---|---|---|
| 2D | 200 ms | pedone | 14 | 56,0 | 15,9 / 23,8 / 23,8 |
| 2D | 200 ms | cavallo | 14 | 55,7 | 15,6 / 17,8 / 17,8 |
| 2D | 200 ms | cattura | 15 | 59,6 | 15,7 / 19,2 / 19,2 |
| 2D | 200 ms | arrocco | 15 | 59,6 | 16,0 / 20,1 / 20,1 |
| 2D | 350 ms | pedone | 24 | 59,9 | 16,1 / 17,2 / 17,3 |
| 2D | 350 ms | cavallo | 23 | 57,4 | 16,1 / 17,3 / 17,3 |
| 2D | 350 ms | cattura | 24 | 59,8 | 16,0 / 18,2 / 19,9 |
| 2D | 350 ms | arrocco | 24 | 59,9 | 15,8 / 18,6 / 19,3 |
| 3D | 200 ms | pedone | 15 | 59,8 | 16,1 / 21,4 / 21,4 |
| 3D | 200 ms | cavallo | 14 | 55,7 | 16,7 / 22,3 / 22,3 |
| 3D | 200 ms | cattura | 15 | 59,9 | 15,6 / 18,4 / 18,4 |
| 3D | 200 ms | arrocco | 15 | 60,0 | 15,9 / 18,8 / 18,8 |
| 3D | 350 ms | pedone | 24 | 59,9 | 16,0 / 19,4 / 20,1 |
| 3D | 350 ms | cavallo | 23 | 57,3 | 15,8 / 17,9 / 18,0 |
| 3D | 350 ms | cattura | 24 | 59,8 | 16,0 / 18,5 / 20,8 |
| 3D | 350 ms | arrocco | 24 | 59,8 | 15,9 / 19,3 / 20,3 |

Il ritmo è quello del timer delle animazioni di Qt (circa 16 ms). I valori intorno a 56 corrispondono a 14
fotogrammi invece di 15 in un'animazione di 200 ms: un fotogramma sposta la media di circa 4. Lo script registra anche la CPU, ma
in finestre di 200–350 ms un tick del timer di Windows (15,6 ms) vale 4–8 punti percentuali: il dato varia fra 0 e
56 % da un'esecuzione all'altra e non si riporta.

## A riposo e all'avvio

| Misura | Prima | Dopo 2D | Dopo 3D |
|---|---|---|---|
| Disegni in 6 s con scacchiera ferma (3 esecuzioni) | 0 | 0 | 0 |
| CPU del processo a riposo | 0–0,26 % | 0–0,26 % | 0–0,52 % |
| Avvio della finestra principale (3 esecuzioni) | 0,414–0,446 s | 0,421–0,428 s | — |
| Memoria dopo l'avvio | 198–201 MiB | 200–201 MiB | — |

A riposo non c'è alcun ridisegno. Le differenze di CPU sono di 0–2 tick su 6 s, cioè entro la risoluzione della
misura. L'avvio è invariato: la 2D resta predefinita e il modulo 3D si carica solo alla prima attivazione. Una
prima esecuzione a freddo del codice di prima aveva dato 0,814 s; non è confrontabile ed è esclusa.

## Scenari della finestra principale

Mediana / 95° percentile, in ms.

| Scenario | Prima 2D | Dopo 2D | Dopo 3D |
|---|---|---|---|
| Scacchiera mentre Stockfish analizza | 6,84 / 7,51 | 1,18 / 2,13 | 3,35 / 6,83 |
| Scacchiera senza motore, stesso processo | 6,42 / 7,31 | 1,13 / 3,43 | 3,28 / 6,32 |
| Con robot simulato: scacchiera | 9,18 / 24,48 | 0,86 / 5,08 | 2,18 / 3,38 |
| Con robot simulato: anteprima del banco | 3,04 / 3,66 | 1,98 / 2,49 | 1,98 / 2,27 |
| Con robot simulato: finestra intera 1366×768 | 19,86 / 24,74 | 8,21 / 9,25 | 9,79 / 10,14 |
| Analisi con frecce | 7,18 / 7,85 | 2,04 / 3,72 | 4,06 / 4,76 |

La finestra con il robot simulato e l'anteprima del banco si ridisegna in circa 10 ms anche con la scacchiera 3D,
contro circa 20 ms di prima.

## Memoria

| Scenario | Prima | Dopo |
|---|---|---|
| Ridisegni: 3 posizioni × 3 dimensioni (dopo: 2D e 3D) | 100,9 MiB | 164,4 MiB (picco 199,7) |
| Finestra con robot simulato e anteprima | 204,8 MiB | 219,3 MiB |

La crescita viene dalle cache di immagini, sprite e texture, che hanno limiti fissi: 96 icone 2D, 160 sprite e 7
texture. Lo scenario dei ridisegni le riempie in entrambe le viste e a tre dimensioni, cosa che durante una
partita normale non accade.

## Sintesi

- **Ridisegno:** la 2D passa da 2,6–11,6 ms a 0,5–1,6 ms di mediana; la 3D sta fra 0,9 e 4,9 ms.
- **Animazioni:** 56–60 fotogrammi al secondo in entrambe le viste.
- **A riposo:** nessun disegno.
- **Avvio:** invariato.
- **Ridimensionamento 2D:** più rapido di prima.
- **Costi noti:** il primo disegno 3D (circa 110 ms, una volta per sessione), i picchi ai cambi di scaglione
  durante il ridimensionamento in 3D (fino a circa 90 ms) e circa 15–65 MiB di cache.
