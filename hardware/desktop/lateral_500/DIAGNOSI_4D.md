# Desktop Laterale 50 cm · diagnosi mirata Fase 4D

**La correzione recupera h2 → h3 nel preflight completo.** Gli altri tre casi restano bloccati nella discesa, per cause diverse. Il profilo laterale conserva valore come banco sperimentale. Per l'obiettivo di una partita su tutta la scacchiera da 50 cm, Overhead Hybrid resta il riferimento virtuale con le evidenze più favorevoli. [Dati 4D](DIAGNOSI.json) · [Prove 4C](PROVE.json) · [Prove Hybrid P01](../../overhead/hybrid/INTEGRAZIONE.md)

## Dove si fermavano le prove

L'archivio della Fase 4C identifica nove arresti alla presa e tre in discesa. I trasferimenti falliti conservano fase, bersaglio e motivo del rifiuto. Le serie di campioni articolari erano previste per i soli percorsi accettati. In 4D sono stati riprodotti quattro casi e registrati gli assetti e i vincoli al punto di arresto. Per gli altri otto casi il rapporto mantiene il dettaglio disponibile in 4C. [Campagna storica](PROVE.json)

| Prima fase rifiutata in 4C | Trasferimenti | Evidenza storica |
|---|---|---|
| Presa, controllo della scena aggiornata | h2 → h3, h7 → h6, d4 → e5, e5 → a8, h6 → C1, C1 → g6, g3 → C16, C16 → g3, h4 → C29 | La posa viene respinta dopo l'aggancio. Nel caso e5 → a8, l'ultima alternativa si arresta in discesa sulla destinazione |
| Discesa verso l'origine | c5 → d5, a1 → c3, f6 → h5 | Continuità articolare. Anche collisione in posa per c5 e f6 |

### Aggancio e primo sollevamento

Nel modello, il pezzo seduto è verticale. Quando la pinza lo prende, il corpo trasportato viene ancorato al TCP, con la base posta sotto il TCP lungo l'asse della pinza alla quota di presa configurata. Una pinza inclinata sposta lateralmente la base e abbassa il suo bordo inferiore. Le ganasce e il TCP possono accedere alla zona di contatto intenzionale e il pezzo viene rimosso una sola volta dalla sede all'aggancio. I tre replay strumentati superano il controllo del solo braccio a pinza chiusa e mostrano la penetrazione del bordo del pezzo nel supporto.

| Presa prima della correzione | TCP XYZ (mm) | J1–J6 (°) | Inclinazione | Penetrazione verticale nel modello | Distanza XY minima dagli altri pezzi, con margini |
|---|---|---|---:|---:|---:|
| Pedone in h2, tavola Z 0 | 442,5 / 112,5 / 19 | 52,0 / 30,5 / 112,6 / 52,0 / 0 / 64,5 | 15,0° | 2,20 mm | 26,83 mm |
| Donna in e5, tavola Z 0 | 277,5 / 277,5 / 32 | −5,8 / 44,6 / 68,7 / 77,5 / 0 / 43,0 | 10,8° | 2,06 mm | 198,72 mm |
| Alfiere in C1, vassoio Z −9 | 570 / 320 / 18 | −105,9 / 18,8 / 150,7 / 25,5 / 0 / 50,1 | 15,0° | 2,44 mm | 9,64 mm |

La penetrazione equivale alla differenza tra la quota del supporto e il punto più basso del bordo del cilindro virtuale. Le distanze dagli altri pezzi sono proiezioni orizzontali conservative. Nei tre agganci analizzati la collisione è fra il pezzo trasportato e il suo piano di appoggio. Il controllo del solo braccio esclude come causa, in quei campioni, contatti del braccio con tavola, base, altri pezzi o parti dello stesso braccio. I dati del TCP tornano con la cinematica diretta e l'inventario dopo la presa lascia libera la casella d'origine.

Il difetto software dimostrato riguarda la scelta della posa finale. Il pianificatore ammetteva un assetto valido a pinza scarica e verificava il pezzo agganciato soltanto dopo aver completato la discesa. Per il Laterale, ora valuta il corpo agganciato prima di scegliere l'ultimo campione, usando il controllo collisioni esistente e una copia della scena in cui il pezzo è stato rimosso dalla sede. Restano attivi il controllo all'aggancio, gli ingombri delle ganasce, l'interpolazione e il controllo del primo sollevamento. Per h2 la pinza selezionata è verticale al contatto e la base del pedone è a quota zero. Il primo campione di sollevamento porta il bordo inferiore a **11,29 mm** dalla tavola.

### Discese rimaste bloccate

- **c5 → d5, re da 95 mm.** A TCP (167,5, 277,5, 46,11) mm sono disponibili 42 soluzioni cinematiche con i limiti impostati. Per il candidato più vicino, a 14,77° d'inclinazione, l'inviluppo del quinto tratto del braccio interseca il re ancora appoggiato su c5. Il punto finale del tratto controllato è a Z 96,34 mm, con raggio di 12 mm. Il suo limite inferiore scende di 10,66 mm sotto la sommità del re e il margine orizzontale al punto finale vale −13,76 mm. Sono proiezioni dell'inviluppo, non una misura tridimensionale di profondità. Il predicato respinge quella posa con il re e la accetta lasciando libera la casella. Le variazioni del candidato più vicino sono J2 +1,64°, J3 +0,17° e J4 −0,70°. Altri candidati non soddisfano la continuità.
- **e5 → a8, donna.** Con la presa corretta, il limite compare a TCP (57,5, 442,5, 100,67) mm. Il candidato più vicino passa il controllo con la donna trasportata. La distanza articolare vale 0,590 rad contro un limite di 0,550 rad. Le variazioni principali sono J3 −19,99° e J4 +26,90°. L'indice di singolarità del modello cala da 0,58 a 0,27, senza dimostrare una singolarità. La presa virtuale su a8 è inoltre fuori dall'inviluppo di estensione entro l'inclinazione di contatto.
- **C1 → g6, alfiere.** A TCP (570, 320, 18) mm il candidato più vicino conserva 15° d'inclinazione, quindi urta il vassoio con l'alfiere agganciato. Per la rotazione della pinza del ramo in esame esiste un solo assetto finale con il carico libero. Il salto minimo dal precedente campione è 0,562 rad, superiore al limite di 0,550. Il punto Teach (510, 320, 135) mm è stato registrato e verificato in anteprima a vuoto, poi inserito nel piano col carico e i due pezzi circostanti della scena sintetica. La discesa su C1 precede il punto intermedio e blocca il piano. L'anteprima a vuoto resta valida per quella scena.

## Colonne lontane e rialzo

La proiezione massima a qualunque altezza, con pinza entro 15° dalla verticale e senza imporre limiti articolari o collisioni, è **441,69 mm**. I centri più vicini della colonna a richiedono **493,27 mm**. All'angolo a8 il TCP richiede **528,78 mm**. Il vincolo di estensione esiste quindi a prescindere da un semplice rialzo, per la posa di contatto impostata. A b4 servono **438,36 mm**, ma alla quota nominale di presa il limite è **434,60 mm** per il pedone e **431,13 mm** per il re. La cinematica inversa trova soluzioni in a4, a8 e b4 quando si toglie il vincolo di inclinazione nella sola analisi numerica. Queste soluzioni non soddisfano il requisito di presa. I test in a-c non indicano la singolarità come causa primaria.

In c4 e c5 il pedone ha pose di contatto. Il re ha soluzioni inverse entro 15°, ma l'inviluppo a contatto e la geometria del pezzo limitano la discesa. Qui estensione, angoli, altezza del punto di presa e collisioni vanno distinti. Le quote degli altri pezzi, i corpi approssimati e la corrispondenza con l'hardware restano da misurare.

È stato controllato un solo nuovo rialzo, **+9 mm**, su sei caselle sentinella e due depositi. Il risultato statico delle caselle era identico a quello con rialzo zero. Nei depositi C1 e C16 il rialzo ha fatto perdere il contatto statico del pedone, mentre la donna ha conservato un contatto. Il campione sostiene la scelta nominale di rialzo zero.

## Esiti e limiti delle verifiche

| Trasferimento | Prima della correzione | Dopo la correzione |
|---|---|---|
| h2 → h3, pedone | Presa respinta dopo l'aggancio | **Preflight completo verificato, 67 campioni articolari** |
| c5 → d5, re | Discesa respinta | Discesa respinta |
| e5 → a8, donna | Presa respinta dopo l'aggancio | Discesa su a8 respinta |
| C1 → g6, alfiere | Presa respinta dopo l'aggancio | Piano con punto Teach respinto in discesa su C1 |

Quattro casi e otto tentativi complessivi, con un limite di 12 s per tentativo e zero timeout. Ogni tentativo è un preflight diretto. Il caso riuscito verifica tutto il percorso e l'inventario finale nel modello. Overhead Hybrid conserva il precedente risultato di 7 trasferimenti verificati su 8 nel suo campione, con un timeout. Entrambi sono risultati virtuali con protocolli e scenari differenti. [Dati ed esiti](DIAGNOSI.json) · [Script diagnostico](../../../scripts/diagnose_lateral_500.py)
