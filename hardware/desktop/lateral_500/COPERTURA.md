# Desktop Laterale 50 cm · copertura delle mosse (DESKTOP-004E)

**Con il montaggio nominale il braccio esegue in simulazione tutte le mosse le cui prese sono raggiungibili: 856/856 trasferimenti singoli, 103/103 casi speciali e 1483/1483 mosse di 20 partite sintetiche, senza timeout.** Le mosse restanti toccano caselle che questo montaggio non può prendere in verticale. **La copertura del 100 % non è raggiungibile con un montaggio laterale su una scacchiera da 500 mm.** Le colonne a e b sono oltre la portata e la colonna c richiede una presa inclinata, che il pezzo agganciato non consente. Nessuna variante provata supera 38/64 caselle.

Tutti i risultati vengono dal simulatore con dati sintetici. Nessuna funzione fisica è valida senza il [collaudo supervisionato](COLLAUDO.md). [Esiti per caso](COPERTURA.json) · [Varianti](VARIANTI.json) · [Script](../../../scripts/check_lateral_coverage.py)

## Metodo

`scripts/check_lateral_coverage.py` passa da `Session.prepare_robot` e `resolve_move`, come il programma. Usa l'inventario dei 32 originali, un budget di 30 s per mossa e 20 processi. Riprende da un checkpoint in `.local/lateral_coverage/`. Ogni esito registra mossa, FEN, fase, XYZ, J1–J6 dell'ultima posa verificata, categoria e tempo. Il tempo comprende la pianificazione, l'esecuzione simulata e il rigioco del livello E.

| Livello | Contenuto |
|---|---|
| A | Pose statiche di presa e rilascio: 64 caselle × 6 tipi e 30 depositi × 5 tipi, scena vuota e scena affollata |
| R | I 12 trasferimenti storici della Fase 4C |
| B | 2160 trasferimenti singoli: mossa vicina, mossa legale più lontana e cattura verso il deposito, per ogni casella e ogni pezzo dei due colori |
| C | 222 casi speciali: arrocchi con i due ordini di trasferimento, 28 en passant, 64 promozioni e 64 promozioni con cattura con recupero dal deposito, 2 casi in modalità digitale, 60 catture per coppia di tipi |
| D | 20 partite sintetiche con seme fisso, fino a 160 semimosse. Stockfish non è disponibile in locale: nessuna partita con il motore |
| E | Ogni piano accettato è rigiocato con i giunti pianificati in 11 scene perturbate: base ±5 mm in x e y, ±1° di imbardata, pezzi ±3 mm, tavola ±2 mm, quota di presa ±3 mm |

Categorie: estensione, inclinazione, continuità, collisione-braccio, collisione-pezzo-trasportato, vassoio/base, budget/timeout, difetto-pianificatore. Le prime due sono limiti geometrici del montaggio, le altre riguardano il pianificatore. **Inclinazione** indica che la presa verticale esiste solo con la base ruotata di 180° e il braccio all'indietro. Sotto il soffitto di 260 mm questa famiglia articolare non si collega con continuità alla quota di crociera, quindi per l'avvicinamento resterebbero solo pose inclinate.

## Prima e dopo

«Prima» è il codice di `03c6eee`, «dopo» comprende le correzioni di DESKTOP-004E. Le partite usano le stesse mosse in entrambe le campagne. Il conteggio fra parentesi esclude i casi esclusi per geometria.

| Livello | Prima | Dopo |
|---|---|---|
| A · caselle con tutti i tipi | 0/64 | **32/64** |
| A · caselle con almeno un tipo | 42/64 | 36/64 |
| A · depositi con tutti i tipi | 30/30 | 30/30 |
| R · trasferimenti storici 4C | 8/12 | 9/12 (9/9) |
| B · trasferimenti singoli | 672/2160 (672/1004), 5 timeout | **856/2160 (856/856)**, 0 timeout |
| C · casi speciali | 26/222 (26/126), 1 timeout | **103/222 (103/103)**, 0 timeout |
| D · mosse delle partite | 746/3071 (746/1807), 62 timeout | **1483/3071 (1483/1483)**, 0 timeout |
| E · piani robusti in tutte le perturbazioni | B 467/672, C 0/24, D 552/746 | B 567/856, C 0/101, D 1134/1483 |

Nel livello A «prima» accettava 40 pose verticali di d1, d2, d7, d8, c4 e c5 ottenute con la base ruotata. Nessun movimento continuo le raggiungeva e nessuna mossa su quelle caselle era riuscita. «Dopo» le classifica come inclinazione. Le altre pose hanno lo stesso esito o migliorano. Nei livelli R, B, C e D nessun caso riuscito prima fallisce dopo.

Nel livello C riescono 16/28 en passant, 32/64 promozioni, 32/64 promozioni con cattura, 21/60 catture per coppia e 2/2 casi in modalità digitale. I 4 arrocchi sono esclusi: il re in e1 ed e8 non si prende in verticale.

## Cause residue

| Categoria | B | C | D |
|---|---:|---:|---:|
| estensione | 854 | 68 | 847 |
| inclinazione | 450 | 51 | 741 |
| continuità, collisioni, vassoio/base, difetto-pianificatore | 0 | 0 | 0 |
| budget/timeout | 0 | 0 | 0 |

La presa verticale con la famiglia diretta arriva a 337,7 mm dall'asse per i pezzi bassi (prima casella esclusa a 355,2 mm) e a 328,7 mm per il re (prima esclusa a 333,6 mm). Le 32 caselle coperte con tutti i tipi sono le colonne e–h, tranne e1 ed e8, più d4 e d5. In e1, e8, d3 e d6 si prendono tutti i pezzi tranne il re.

## Correzioni

| Difetto | Correzione | Commit |
|---|---|---|
| Re impossibile da prendere: con la quota di presa di 35 mm il corpo della pinza, che inizia 39,94 mm sopra il TCP, entrava nel re da 95 mm | Presa del re a 60 mm, che tiene il margine anche con ±3 mm. La quota di crociera sale da 135 a 158 mm, come richiede la validazione del profilo. Ipotesi da misurare | `31aa3fe` |
| Discese e trasferimenti respinti per collisione o continuità: il fascio conserva un solo candidato per campione e non trova la sequenza | Ricerca a strati, attiva solo per il Laterale dopo un fallimento del fascio. Usa gli stessi campioni, gli stessi controlli di posa e di interpolazione e lo stesso limite di 0,55 rad. Sopra una colonna di contatto la base resta ferma | `31aa3fe` |
| Prese fuori portata scoperte solo dopo fino a 48 s di ricerca e contate come timeout | Verifica geometrica preventiva in `resolve_move`, solo per il Laterale. La mossa è respinta in circa 4 ms con casella, pezzo e causa | `31aa3fe` |

I parametri di sicurezza restano invariati: incremento massimo 0,55 rad, inclinazione di presa 15°, margine 3 mm, raggi e altezze dei pezzi, raggi dei link. Il test `test_safety_parameters_are_unchanged` li controlla. L'unica asserzione esistente modificata è la quota di Home in `tests/test_lateral_configuration.py`, da 135 a 158 mm, conseguenza della presa del re.

## Robustezza (livello E)

| Perturbazione | Piani non robusti in D | Causa |
|---|---:|---|
| tavola −2 mm | 258 | Il pezzo preso sulla tavola più bassa è agganciato 2 mm più in alto. Nel vassoio, che non si è spostato, viene premuto di 2 mm |
| base ±1° | 120 / 118 | Ai bordi lontani 1° sposta il TCP di circa 5–6 mm. Fra ganasce aperte e re restano 5 mm di gioco |
| base x −5 mm | 115 | Nei vassoi a passo 40 mm la ganascia aperta lungo la fila tocca il vicino |
| pezzi ±3 mm | 91 | Stessa causa: pezzo vicino spostato verso la ganascia nei vassoi |
| base y ±5 mm, base x +5 mm, tavola +2 mm, presa +3 mm | 20 / 15, 10, 6, 3 | Contatti nei vassoi e pezzo premuto sulla casella |

Il margine di collisione di 3 mm è inferiore alla ripetibilità dichiarata di ±5 mm, quindi un piano corretto nel modello non garantisce da solo l'esecuzione reale. Tutti i casi C passano dal vassoio e falliscono almeno «tavola −2 mm». Due possibili rimedi richiedono una decisione e non sono stati applicati:

1. rilascio qualche millimetro sopra la superficie, invece del contatto esatto;
2. apertura delle ganasce in diagonale nei vassoi, dove il passo vale 56,6 mm invece di 40.

In ogni caso la calibrazione delle quote al banco riduce l'errore verticale.

## Cinematica dei piani accettati

- **Salti articolari.** Il salto massimo fra campioni è 0,54 rad, sotto il limite di 0,55.
- **Velocità dei giunti.** Il simulatore muove il TCP a 220 mm/s con profilo cubico. A questa velocità i giunti arrivano a 15,4 rad/s (p95 12,8 rad/s). La velocità dei servo non è modellata. Va confrontata con la scheda ST3215, e il collaudo prevede la velocità ridotta.
- **Inclinazione del pezzo in presa.** Al contatto il pezzo è verticale. Nei transiti alti la finestra del pianificatore consente fino a 40°, una regola comune già esistente. La tenuta del pezzo inclinato va misurata.

## Varianti di montaggio (Fase 3)

Profili separati e non calibrati, livello A in scena vuota e affollata (esiti uguali). Il profilo nominale e `draw_lateral_500.py` non sono stati modificati.

| Variante | Caselle con tutti i tipi | Depositi | Note |
|---|---:|---:|---|
| **Nominale**: asse a 50 mm dal bordo, nessun rialzo | 32 | 30 | |
| Asse a 46 mm | 34 | 30 | Luce minima fra base e tavola circa 3,5 mm |
| Asse a 65 mm | 30 | 30 | |
| Rialzo della sola base 50 mm o 95 mm | 38 | 24 | Depositi più bassi della pinza |
| **Base e vassoi su un rialzo di 50 mm** | **38** | **30** | Crociera a 208 mm. Rialzo di 80 mm non valido per la quota di sicurezza |
| Asse a 46 mm con base e vassoi su un rialzo di 50 mm | 38 | 30 | |
| Base spostata di ±100 mm lungo il lato | 30 | 21 | Ingombro in collisione |
| Base ruotata di 30° | 32 | 28 | Ingombro in collisione |
| Caselle da 36 mm, scacchiera da 348 mm, montaggio nominale | 54 | — | Restano escluse 10 caselle delle colonne a e b |

Sulla variante con base e vassoi su un rialzo di 50 mm sono stati eseguiti anche i livelli B e C, senza partite.

| Variante | B | C | Livello E (B) | Inclinazione massima del pezzo nei transiti |
|---|---|---|---|---|
| Nominale | 856/2160 (856/856), 0 timeout | 103/222 (103/103) | 567/856 | 40° |
| Base e vassoi su un rialzo di 50 mm | 935/2160 (935/938), 3 timeout | 115/222 (115/115). Arrocco corto di entrambi i colori riuscito con i due ordini, arrocco lungo escluso | 607/935 | 65° |

I 3 timeout della variante non sono stati analizzati, perché il profilo non è adottato.

**Raccomandazione.** Per la partita autonoma completa nessuna variante laterale basta. Conviene un montaggio con il braccio più vicino al centro, Overhead o Desktop originale, già documentati nei rispettivi rapporti. Se si mantiene il Laterale, la variante più utile è base e vassoi su un rialzo di 50 mm: +6 caselle e depositi invariati. Le mosse fuori portata restano manuali o digitali. L'adozione richiede l'approvazione dell'utilizzatore e un nuovo disegno. Un'ulteriore ipotesi non verificata è alzare il soffitto dello spazio di lavoro oltre 260 mm per passare alla famiglia con base ruotata: aggiungerebbe al più d1, d2, d7, d8, c4 e c5. È un cambio di limite e richiede approvazione.

## Ipotesi da misurare al banco

Quota di presa del re di 60 mm e degli altri pezzi, spessore della tavola di 18 mm, altezze e diametri reali, masse, apertura utile della pinza, zeri dei giunti e corrispondenza fra ROS e firmware, velocità e coppia dei servo con il carico, flessione del braccio a 330 mm, ripetibilità su tutta la zona coperta, tenuta del pezzo inclinato nei transiti. [Procedura e verbale](COLLAUDO.md)

## Riprodurre

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python scripts\check_lateral_coverage.py --levels ARBCD --workers 20 --label dopo --output hardware\desktop\lateral_500\COPERTURA.json
.\.venv\Scripts\python scripts\survey_lateral_variants.py
```

La campagna «dopo» ha richiesto 369 s su 20 processi. La classificazione di «prima» è stata ricalcolata dal suo checkpoint dopo una correzione della codifica dello script, che registrava i rifiuti per continuità come difetto del pianificatore. Le categorie geometriche e gli esiti non sono cambiati. Un secondo difetto dello script impediva la prova dei due ordini dopo un arrocco riuscito. Sul profilo nominale non ha effetto, perché i quattro arrocchi sono esclusi per geometria. Il test `test_castling_cases_try_both_transfer_orders` lo copre.
