# Prove della grafica e delle animazioni · 0.4.9.dev2

Ambiente: Windows 11 Pro, Python 3.14.8, PySide6 6.12.1, python-chess 1.11.2; schermo 1920×1080 al 150 %.
Ramo `codex/grafica-animazioni` da `main` (`4d89b94`). Solo dati sintetici; nessun robot, webcam, seriale, rete o
archivio personale. Date: 11 dicembre 2026.

## Prove automatiche nuove

| File | Prove | Contenuto | Esito |
|---|---|---|---|
| `tests/test_board_animation.py` | 35 | Mossa normale; cattura con dissolvenza; arrocco corto e lungo per entrambi i colori e in notazione «re cattura torre»; en passant con la vittima nella casella reale; le quattro promozioni con dissolvenza incrociata e la promozione con cattura; salto del cavallo; trascinamento senza ritorno; navigazione all'indietro con ricomparsa della vittima; nessuna animazione per più mosse o scena incoerente; velocità, movimento ridotto e limiti; tempo reale e non bloccante; nessuna coda con mosse rapide; animazioni disattivate e cambio di velocità; catture disattivate; scacchiera che termina sulla posizione autorevole; mosse rapide senza pezzi duplicati; nuova partita e caricamento immediati; cambio 2D/3D, pagina nascosta e chiusura durante un'animazione; scacchiere nascoste senza animazioni e, al ritorno visibili, allineate senza animare le mosse avvenute nel frattempo; navigazione dell'analisi; Fair Play in 2D e 3D; preferenze di frecce ed evidenziazioni. | 35 superate |
| `tests/test_board3d.py` | 61 | Solidi dei sei pezzi nelle tre qualità; proporzioni Staunton e sprite distinti per colore; moduli grafici senza import robotici; telecamera fissa, frontale, simmetrica e insensibile alla rotellina; adattamento a cinque dimensioni e rapporti d'aspetto; orientamento Bianco/Nero; **64 caselle** selezionabili in posizione iniziale, mediogioco e scacchiera vuota, con entrambi gli orientamenti; cattura parzialmente coperta; clic fuori dalla scacchiera; cinque palette con pezzi ed evidenziazioni; frecce proiettate sul piano; qualità e ombre; scacco e matto; strato statico riusato; ripiego sul 2D se la 3D non è disponibile o se il disegno fallisce; nella finestra principale: due clic, trascinamento anche del pezzo già selezionato (che un secondo clic deseleziona), tastiera senza robotica, mossa non valida, le quattro promozioni, cambio di vista con partita, orologi, livello e preferenze invariati, preferenze salvate e tolleranti, predefinito 2D. | 61 superate |

## Prove esistenti che vincolano la grafica

`tests/test_collaudo_grafica.py` (lettura a pixel dei pezzi, colori delle caselle, coordinate, orientamento di a1,
impaginazione nativa a più DPI), `tests/test_desktop_ux.py` (clic, trascinamento e promozione), `test_robot_preview`,
`test_online`, `test_analysis_gui`, `test_archive_gui`, `test_coach_qt`, `test_collaudo_ui` (raggiungibilità da
tastiera) e `test_game_modes` passano senza che le loro attese siano state cambiate: la 2D mantiene
`geometry_cells()`, riempimenti `#F8F3DF`/`#26322C`, colori delle caselle e coordinate esterne. L'unica aggiunta è in
`test_online`, che ora verifica anche le animazioni accorciate in Blitz e invariate in Rapida.

Durante lo sviluppo la lettura a pixel ha segnalato la donna bianca letta come re con il Nero in basso: le sagome
erano troppo simili a un pixel di scostamento. Correzioni: corona a punte della donna, croce del re più marcata, una
sola linea interna e pezzi fermi allineati ai pixel. Dopo la correzione: nessun rilievo nelle cinque palette.

## Difetti trovati nella revisione finale

| Difetto | Correzione | Prova |
|---|---|---|
| Premere su un pezzo già selezionato lo deselezionava subito: non si poteva poi trascinarlo. | La deselezione avviene al rilascio, e solo se non c'è stato trascinamento. | `test_selected_piece_can_be_dragged_or_deselected` |
| Una scacchiera nascosta, tornando visibile, poteva animare una mossa giocata mentre era nascosta. | `hideEvent` azzera la posizione mostrata: al ritorno la scacchiera si allinea senza animazione. | `test_hidden_boards_do_not_animate` |
| Ridimensionamento della 2D più lento di prima (14,2 ms di mediana contro 11 ms), perché ogni nuova dimensione ripassava il tratto delle icone. | Contorno convertito in superficie una volta per pezzo: 8 ms per passo, con differenze di al massimo 4/255 sui bordi. | `test_collaudo_grafica` invariata; [Benchmark](GRAPHICS_BENCHMARK.md) |
| Il benchmark misurava male il primo disegno, i disegni a riposo del codice di prima e il «secondo disegno». | Metodo corretto e rimisurato su entrambe le versioni. | [Benchmark](GRAPHICS_BENCHMARK.md) |

## Regressione completa

Eseguita in tre parti per contenere la memoria (`QT_QPA_PLATFORM=offscreen`, `-p no:cacheprovider`).

| Parte | Superate | Fallite | Saltate | Durata |
|---|---|---|---|---|
| `test_[a-f]*` | 416 | 0 | 0 | 142 s |
| `test_[g-o]*` | 208 | 0 | 0 | 51 s |
| `test_[p-z]*` | 273 | 2 | 13 | 229 s |
| **Totale** | **897 su 912** | **2** | **13** | |

- **Fallite:** i due piatti 3MF di `test_printed_overhead` (`nervato-116`, `vassoi_due_quote-128`), già registrati
  come BUG-013 e indipendenti da questo lavoro.
- **Saltate:** 10 per CadQuery e 2 per SciPy assenti, 1 per il modello vocale Vosk locale.
- Eseguita sul codice definitivo, dopo le correzioni della revisione finale. Una prima esecuzione, prima di quelle
  correzioni, aveva dato lo stesso esito più un link a questo benchmark non ancora scritto.

## Verifica grafica nativa

`scripts/capture_graphics.py --check-layout`, finestra Qt reale, controllo di testi troncati o elisi, controlli
compressi o fuori finestra (`tests/collaudo_grafica_support.layout_findings`) e, per ogni scacchiera visibile,
scacchiera 3D intera nel widget e centro di ogni casella occupata selezionabile.

Scenari per ogni tema e risoluzione: partita 2D; partita 3D; 3D con navigazione compressa; 3D in Concentrazione;
3D con il Nero in basso; robot 3D con anteprima del banco visibile; robot 3D con anteprima nascosta; impostazioni
«Grafica e animazioni»; online 3D; analisi 3D con frecce. In più la finestra massimizzata per ogni tema.

| Piattaforma | DPI | Risoluzioni | Temi | Combinazioni | Rilievi |
|---|---|---|---|---|---|
| Windows nativo | 100 % | 1280×720, 1366×768, 1920×1080 + massimizzata | 4 | 124 | 0 |
| Windows nativo | 125 % | idem | 4 | 124 | 0 |
| Windows nativo | 150 % | idem | 4 | 124 | 0 |
| Windows nativo | 200 % | idem | 4 | 124 | 0 |
| Offscreen, taratura | 100 % | 1280×720 + massimizzata | 4 | 44 | 0 (come il nativo) |
| Offscreen | 100 % | 2560×1440, 3840×2160 + massimizzata | 4 | 84 | 0 |
| Offscreen | 150 % | 2560×1440, 3840×2160 | 4 | 80 | 0 |
| Offscreen | 200 % | 2560×1440, 3840×2160 | 4 | 80 | 0 |

Note:

- Le due risoluzioni maggiori superano lo schermo del PC di prova e sono verificate in offscreen con
  `QT_QPA_FONTDIR=C:/Windows/Fonts`. Senza questa variabile la piattaforma offscreen non trova caratteri (0 famiglie)
  e segnala testi troncati inesistenti: 17 rilievi a 1280×720 contro 0 nel nativo.
- In offscreen la finestra massimizzata a 150 % e 200 % (8 combinazioni) dà 8–13 rilievi: lo schermo virtuale
  offscreen è 800×600 pixel, cioè 533×400 o 400×300 punti, sotto la dimensione minima dell'app (744×440). Non è
  una configurazione reale; la finestra massimizzata nativa non ha rilievi a nessun DPI.
- Temi: Scuro · Ardesia, Scuro · Verde, Chiaro, Alto contrasto. Prove con mouse e tastiera nelle prove automatiche
  della finestra principale (`test_board3d.py`).

## Protezione della robotica

- Nessun file della robotica, del pianificatore, della meccanica o del simulatore modificato. `git diff main` tocca
  solo `views`, `gui`, `online_qt` e `design`, più i moduli nuovi `board_render`, `board3d`, `board_animation`,
  `piece_models`, `graphics_qt` e gli script `graphics_benchmark` e `capture_graphics`.
- `scripts/plan_fingerprint.py` sul codice definitivo: impronte **identiche** al riferimento `fingerprint-final.json` negli 8 casi
  (confronto di esito, numero di pose e SHA-256; i tempi variano a ogni esecuzione).
- Nessuna campagna avviata, nessun comando al robot reale, inventario di 32 pezzi invariato.

## Dipendenze e risorse

Nessuna dipendenza nuova (`pyproject.toml` cambia solo nella versione) e nessuna risorsa scaricata: pezzi, venatura
e icone sono generati dal codice, quindi `RESOURCE_MANIFEST.json` resta invariato. Nessun modello o texture di terzi
([provenienza](CHESSBOARD_3D.md)).

## Schermate

Dodici schermate reali con dati sintetici in [docs/ui/screenshots/grafica/](../ui/screenshots/grafica/):
partita 2D e 3D, 3D con il Nero in basso, 3D con l'anteprima del banco, impostazioni, temi Chiaro e Alto
contrasto, palette 2D e 3D, sequenze di fotogrammi reali del cavallo (3D), dell'arrocco (2D) e di una cattura (3D),
prodotte con `python -m scripts.capture_graphics --output docs/ui/screenshots/grafica`. Nessuna GIF (Qt non le
scrive e non si è aggiunta una dipendenza).

## Misure

[Benchmark prima/dopo](GRAPHICS_BENCHMARK.md).
