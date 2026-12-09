# Compatibilità hardware · RoboChess AI

## 0.4.3 · Confronto abbinato

Il test sentinella misura le pose statiche per sei tipi su tutte le caselle, cinque trasferimenti da posizioni affollate verso destinazioni fissate e cinque slot. Ogni slot è provato in entrambe le direzioni con vassoio vuoto, parziale e pieno. È ammessa una variante per prova. Con lo stesso input, il JSON delle dodici configurazioni principali coincide fra l'Anteprima 3 e la 0.4.3. I totali di sequenze e slot in questa tabella riguardano il campione indicato.

| Configurazione | Statiche 6/6 | Trasferimenti rappresentativi 6/6 | Slot bidirezionali |
|---|---:|---:|---:|
| 25.0 | 16/64 | 0/5 | 4/5 |
| 30.0 | 24/64 | 0/5 | 4/5 |
| 31.25 | 28/64 | 0/5 | 4/5 |
| 32.0 | 32/64 | 1/5 | 4/5 |
| 33.0 | 34/64 | 1/5 | 4/5 |
| 35.0 | 44/64 | 2/5 | 4/5 |
| 36.0 | 52/64 | 2/5 | 4/5 |
| 40.0 | 64/64 | 2/5 | 2/5 |
| 45.0 | 64/64 | 2/5 | 2/5 |
| 50.0 | 58/64 | 0/5 | 2/5 |
| A | 26/64 | 0/5 | 4/5 |
| B | 52/64 | 2/5 | 4/5 |

### Analisi completa abbinata

Entrambe le versioni hanno usato lo stesso profilo, 64 caselle e 30 siti, cinque alternative per prova, sei tipi per casella e tre livelli di occupazione per deposito e recupero. I conteggi coincidono tra Anteprima 3 e 0.4.3 per tutti e tredici i profili comuni. Il 35-ovest è un nuovo candidato verificato soltanto nella 0.4.3.

| Profilo | Statiche | Sequenze affollate | Deposito | Bidirezionali | Statiche robuste ±5 mm | Margine minimo fra caselle complete | Spazio nominale tra pezzi (mm) | Ingombro XY (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 16/64 | 0/64 | 30/30 | 28/30 | 0/64 | — | 7,64 | 304,0 × 464,0 |
| 30 | 24/64 | 0/64 | 30/30 | 24/30 | 10/64 | — | 9,16 | 344,0 × 504,0 |
| 31,25 | 28/64 | 18/64 | 30/30 | 23/30 | 12/64 | 20,02° | 9,55 | 354,0 × 514,0 |
| 32 | 32/64 | 22/64 | 30/30 | 22/30 | 12/64 | 19,02° | 9,78 | 360,0 × 520,0 |
| 33 | 34/64 | 28/64 | 30/30 | 22/30 | 14/64 | 8,30° | 10,08 | 368,0 × 528,0 |
| 35 | 44/64 | 34/64 | 30/30 | 18/30 | 16/64 | 12,05° | 10,70 | 384,0 × 544,0 |
| 35-variante | 44/64 | 36/64 | 30/30 | 16/30 | 16/64 | 11,25° | 10,70 | 404,7 × 544,0 |
| 36 | 52/64 | 12/64 | 29/30 | 16/30 | 16/64 | 10,75° | 11,00 | 392,0 × 557,0 |
| 40 | 64/64 | 12/64 | 24/30 | 10/30 | 30/64 | 9,40° | 12,22 | 424,0 × 609,0 |
| 45 | 64/64 | 6/64 | 16/30 | 5/30 | 60/64 | 7,06° | 13,76 | 464,0 × 674,0 |
| 50 | 58/64 | 2/64 | 11/30 | 3/30 | 56/64 | 11,70° | 18,76 | 504,0 × 739,0 |
| A | 26/64 | 24/64 | 30/30 | 16/30 | 8/64 | 8,06° | 9,55 | 382,0 × 542,0 |
| B | 52/64 | 12/64 | 29/30 | 16/30 | 16/64 | 10,75° | 11,00 | 392,0 × 557,0 |
| 35-ovest | 42/64 | 6/64 | 28/30 | 14/30 | 12/64 | 14,38° | 10,70 | 414,5 × 544,0 |

La colonna statica robusta misura sei perturbazioni di ±5 mm della posa del re, oltre alle verifiche statiche della casella. Il margine è il minimo fra le pose statiche dei sei tipi sulle caselle che completano le sequenze. Lo spazio nominale misura il passo meno due raggi massimi del profilo. È una distanza geometrica fra inviluppi di pezzi sulla stessa traversa e va letta insieme all'ingombro della pinza e alle interferenze in traiettoria. I dati di ogni casella e delle sei verifiche per sito sono nell'archivio delle misure.

Il risultato migliore per le sequenze complete è **36/64** nella variante da 35 mm. Il più alto per il recupero bidirezionale è **28/30** nel profilo da 25 mm. Le due soglie desiderate rimangono aperte. Nei profili grandi il braccio raggiunge molte pose statiche, ma il percorso richiesto da un quadrante all’altro e il recupero da siti lontani riducono la copertura. Nei profili compatti lo spazio fra pezzi limita l’avvicinamento. In ciascun caso un risultato rosso indica una ricerca esaurita entro il budget e con i modelli indicati.

### Montaggio

Per il 35 mm sono stati misurati il riferimento storico e dodici montaggi, tre per lato. Sono variati posizione, decentramento, altezza e orientamento. Lo screening delle nuove configurazioni verifica l'impronta della base contro i rettangoli d'ingombro di tavola e vassoi. L'ottimizzatore ordina per impronta compatibile, sequenze complete, slot bidirezionali, stabilità statica e margine. Le configurazioni storiche restano confrontabili. La proiezione XY del 35 mm storico si sovrappone alla tavola nel modello rettangolare. La sua buona copertura richiede verifica del montaggio e dell'eventuale sovrapposizione su quote fisiche.

Il riferimento 35 mm storico completa 2/5 trasferimenti e 4/5 slot nel campione. Dei montaggi a vassoi fissi con impronta separata, due a ovest ottengono 1/5 trasferimenti e 3/5 slot. Il montaggio centrale a ovest usa `(-56,522, 151, -55) mm`, orientamento 0° e ingombro geometrico **414,5 × 544 mm**. La verifica integrale del candidato a ovest completa **6/64** sequenze, con **42/64** caselle statiche per tutti i tipi, **28/30** depositi in ingresso e **14/30** siti bidirezionali. Allontanare la base a nord o sud per lasciare i vassoi fissi riduce la copertura nel campione. Lo spostamento della coppia di vassoi a est/ovest libera il lato di montaggio. Con i vassoi ruotati, il montaggio a nord ottiene 0/5 sequenze e 2/5 siti bidirezionali, quello a sud 0/5 e 3/5. Nel campione nessuno supera il montaggio a ovest con vassoi fissi.

I dati delle simulazioni e i parametri sono raccolti in `reports/robotics-043-layout-probes.json.gz`. Per ripetere il campione usare `python -m scripts.robotics_layout_probe --out .local/prove`. Per l'analisi completa usare `python -m scripts.robotics_full_survey --workers 2 --budget 5 --out .local/analisi-completa`.

## Ripetizione 0.4.0

I tre profili prioritari riproducono gli esiti meccanici della 0.3.0. Il limite di collisione e il pianificatore meccanico restano quelli del riferimento.

| Profilo | Statiche | Sequenze complete affollate | Vassoi in entrambe le direzioni |
|---|---:|---:|---:|
| 25 mm | 16/64 | 0/64 | 28/30 |
| 35 mm | 44/64 | 34/64 | 18/30 |
| Dal Negro B, 36 mm | 52/64 | 12/64 | 16/30 |

La proiezione 1080p, campo diagonale 78° a 800 mm, inquadra geometricamente entrambi i vassoi. Il braccio può oscurare siti a seconda della posa. Questa è una verifica distinta dall'accesso meccanico e dall'esito ottico. La proposta di acquisto resta 35 mm per un prototipo e verifica sul banco prima di procedere verso il gioco autonomo. [Telecamera](../visione/CAMERA_REQUIREMENTS.md) · [Raccomandazione di acquisto](PURCHASE_RECOMMENDATION.md)

## Riferimento 0.3.0

La **Dal Negro B intarsiata da 31 × 31 cm, caselle da 36 mm**, è una candidata per prove di singola presa, calibrazione e visione. Il montaggio migliore tra quelli integralmente verificati completa 12/64 caselle nel test affollato. Il modello supporta una decisione di acquisto per prototipazione supervisionata. Per un acquisto finalizzato alla partita autonoma su tutte le caselle, la copertura e il recupero dai depositi sono ancora insufficienti.

## Campagna 0.3.0 con vassoi condivisi

| Profilo affollato | Casella (mm) | Statiche 6/6 | Complete 6/6 | Deposito | Recupero | Entrambi | Ingombro XY (mm) | Base XYZ (mm) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 25 | 25 | 16/64 | 0/64 | 30/30 | 28/30 | 28/30 | 304 × 464 | -26 / 111 / -55 |
| 30 | 30 | 24/64 | 0/64 | 30/30 | 24/30 | 24/30 | 344 × 504 | -26 / 131 / -55 |
| 31.25 | 31,25 | 28/64 | 18/64 | 30/30 | 23/30 | 23/30 | 354 × 514 | -26 / 136 / -55 |
| 32 | 32 | 32/64 | 22/64 | 30/30 | 22/30 | 22/30 | 360 × 520 | -26 / 139 / -55 |
| 33 | 33 | 34/64 | 28/64 | 30/30 | 22/30 | 22/30 | 368 × 528 | -26 / 143 / -55 |
| 35 | 35 | 44/64 | 34/64 | 30/30 | 18/30 | 18/30 | 384 × 544 | -26 / 151 / -55 |
| 36 | 36 | 52/64 | 12/64 | 29/30 | 16/30 | 16/30 | 392 × 557 | -26 / 155 / -55 |
| 40 | 40 | 64/64 | 12/64 | 24/30 | 10/30 | 10/30 | 424 × 609 | -26 / 171 / -55 |
| 45 | 45 | 64/64 | 6/64 | 16/30 | 5/30 | 5/30 | 464 × 674 | -26 / 191 / -55 |
| 50 | 50 | 58/64 | 2/64 | 11/30 | 3/30 | 3/30 | 504 × 739 | -26 / 211 / -55 |
| A | 31,25 | 26/64 | 24/64 | 30/30 | 16/30 | 16/30 | 382 × 542 | -26 / 150 / -55 |
| B | 36 | 52/64 | 12/64 | 29/30 | 16/30 | 16/30 | 392 × 557 | -26 / 155 / -55 |
| A variante | 31,25 | 25/64 | 23/64 | 28/30 | 16/30 | 16/30 | 402,6 × 542 | -44 / 150 / -55 |
| B variante | 36 | 52/64 | 10/64 | 30/30 | 16/30 | 16/30 | 412,7 × 557 | -38 / 155 / -35 |
| 35 variante | 35 | 44/64 | 36/64 | 30/30 | 16/30 | 16/30 | 404,7 × 544 | -38 / 151 / -35 |

**Criterio caselle.** Ogni posizione viene verificata alle sei altezze di presa del profilo, entro 15° dalla verticale. Il percorso prova presa, salita, trasporto verso il quadrante opposto, discesa e rilascio. Le prove affollate usano vicini con l'ingombro del re vicino all'origine e alla destinazione. È un caso di stress geometrico. Le posizioni e le mosse di partita legali formano una prova separata. Il margine verde richiede inoltre almeno 8° dal limite di giunto, indice cinematico normalizzato ≥ 0,12 e riuscita delle sei perturbazioni statiche del re a ±5 mm. Il giallo indica che la sequenza è riuscita con almeno un margine inferiore. Per ciascuna sequenza si provano fino a cinque alternative oltre al percorso diretto. Un rosso comprende sia limiti geometrici sia tentativi esauriti entro questo budget.

**Criterio depositi.** I due vassoi da 15 posti sono condivisi per colore e funzione. La deposizione va da d4 al posto e il recupero segue il tragitto inverso. Ogni direzione deve riuscire con occupazione vuota, a metà e alla capacità massima per un singolo trasferimento. La prova usa una donna e fino a 29 altri originali non-re. Le capacità della tabella contano posti con tutte e tre le prove positive. Si provano quattro alternative per sequenza. Il gioco usa il pezzo e l'occupazione effettivi. I 30 posti sono la capacità geometrico-logica massima perché due re restano sulla scacchiera. I risultati accessibili indicano una capacità operativa stimata sotto uno specifico carico.

**Ottimizzazione.** La ricerca confronta variazioni di XYZ e orientamento della base e della tavola, quota di sicurezza, posizione, livello, passo, orientamento e colonne dei vassoi. Classifica i candidati con traiettorie sentinella, deposito e recupero, pose statiche, margine articolare, area e distanza del percorso come proxy di durata. La tabella mostra anche il risultato integrale della variante selezionata sulle sentinelle. Per A e B l'esito integrale favorisce il profilo di partenza. Le quote dei pezzi restano corrispondenti a ciascun profilo. Le dimensioni delle dita, i margini e il punto di presa si possono impostare nella GUI per ripetere il confronto con dati misurati.

## Verifica con tavola libera

| Profilo | Pose statiche, tavola libera | Complete, tavola libera | Complete, affollata |
| --- | ---: | ---: | ---: |
| 25 | 64/64 | 60/64 | 0/64 |
| 35 | 64/64 | 50/64 | 34/64 |
| B | 64/64 | 16/64 | 12/64 |

La tavola libera separa l'effetto dell'affollamento dall'accesso geometrico del braccio e della pinza. Anche questa prova mantiene i limiti e i controlli di collisione. Il confronto non usa i vassoi.

## Scelta della postazione e sensibilità

- Il **35 mm generico** offre il compromesso più equilibrato tra i profili con maggiore copertura. Il profilo centrato completa **34/64** caselle, con **18/30** posti verificati in entrambe le direzioni. La variante spostata e rialzata ne completa **36/64**, con **16/30** posti bidirezionali e ingombro **404,7 × 544 mm**. Base della variante a ovest in XYZ **−38 / 151 / −35 mm**, imbardata −15°. La quota Z indica l'origine ROS rispetto alla superficie di gioco. Vassoi da **175 × 105 mm** ciascuno, cinque colonne e tre righe, passo 35 mm. Le quote sono sintetiche. La tavola del profilo è larga 302 mm.
- Nel profilo da 35 mm, re alto **62,22 mm** con base di diametro **24,3 mm**. Le altezze in ordine pedone, cavallo, alfiere, torre, donna e re sono 37,33 / 46,67 / 50,40 / 42,93 / 56,00 / 62,22 mm. La variante ha margine articolare minimo **11,25°** tra le caselle complete, 16 verdi e 20 gialle. Dal Negro B ha altrettanti posti bidirezionali e solo 12 caselle complete, con margine minimo **10,75°**. Il profilo da 25 mm è più compatto e accede in entrambe le direzioni a 28 posti, però con i vicini di prova completa 0/64 caselle. Non si conferma quindi la raccomandazione da 25 mm della 0.2.0 per il test affollato.
- Le prove a tavola libera indicano dove l'affollamento influenza il risultato. Per B restano incomplete 48 caselle anche nel test libero. Sul 25 mm si scende da 60 a 0 sequenze complete aggiungendo i vicini. Le discese devono tenere conto della larghezza dell'inviluppo della pinza e del polso lungo il tragitto. Provare anzitutto pezzi misurati e una pinza con apertura di avvicinamento regolata per pezzo.

- Con la Dal Negro B, l'inviluppo XY scende da **392 × 593 mm** della 0.2.0 a **392 × 557 mm**, pari al **6,1%** di area rettangolare in meno. La capacità nominale passa da 56 a 30 posizioni, con riuso per entrambe le direzioni. Per 25 mm l'area del rettangolo scende del **23,2%** da 368 × 499 a 304 × 464 mm. Il calcolo è applicato a tavola, vassoi e involucro della base. Gli ingombri sotto piano, il volume spazzato, i cavi e l'accesso per l'operatore vanno aggiunti.
- Rispetto a 0.2.0 cambiano verifica di autocollisione, base, pinza, corpi trasportati e recupero a depositi occupati. Per 25 mm i riferimenti erano 64/64 caselle complete e 23/56 siti con prova del singolo tragitto. Per A ottimizzata erano 54/64 e 16/56. Per B erano 48/64 e 12/56. I due metodi producono confronti descrittivi e usano soglie differenti. La variante 35 mm recupera due caselle rispetto al proprio profilo 0.3.0, al costo di due posti con esito bidirezionale e di circa 21 mm in larghezza.
- L'inviluppo della base deriva dai vertici del file STL nel riferimento `base_link`: X da −56 a 42,522 mm, Y da −40,8 a 40,8 mm, Z da −71,1 a 1,5 mm. La collisione usa l'inviluppo, i link usano capsule parametriche e le dita rimangono stimate. Il CAD STEP, il disegno 2D, il Xacro/URDF e le mesh ufficiali sono stati riesaminati. Il profilo virtuale con base abbassata va tradotto in un fissaggio compatibile con il vano sotto il piano. [STL ufficiale](https://raw.githubusercontent.com/waveshareteam/roarm_ws/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description/meshes/roarm_m3/base_link.stl)
- Il banco richiede misura della pinza al vero punto di presa, corsa, forza, spessore utile delle dita, larghezza della testa/busto, massa dei pezzi, gioco dei giunti, staffa di fissaggio e cablaggi. I diametri di profilo sono guardie conservative e la pinza stimata ha apertura 10–40 mm e dita da 4 × 28 mm. Come prima ipotesi provare ganasce con apertura regolata sul singolo pezzo e dita più sottili solo dopo misurazione di rigidità e forza. Il test statico ±5 mm riguarda singole pose e non qualifica la ripetibilità in movimento.
- Se il requisito d'acquisto è l'autonomia su 64 caselle, dare precedenza a un collaudo con campione e diritto di reso. Una struttura cartesiana sopra la tavola con discesa verticale oppure un altro braccio con accesso sopra tutti gli angoli sono alternative da confrontare. Lo scambio di un pedone può comunque richiedere un pezzo supplementare secondo le regole ordinarie. Il vincolo dei 32 originali rimane volontario e si può passare al gioco digitale.

## Riproduzione

`python -m scripts.hardware_survey --out .local/compatibilita-030` produce i 14 scenari principali. Per la variante 35 usare `--optimize --only-optimized --label 35` e una cartella separata. Per le prove a tavola libera usare `--clear-board --label B --label 35 --label 25`. L'archivio include profili, mappe, esiti, fallimenti per casella e partite registrate. [Evidenze della campagna](../../reports/robochess-030.json.gz) · [Rapporto prove](../prove/TEST_REPORT.md) · [Preparazione del banco](HARDWARE_SETUP.md)

## Campagna storica 0.2.0

**Esito storico per l’acquisto.** I risultati giustificano un prototipo con tavola compatta e deposito riprogettato. I dati disponibili sono insufficienti per raccomandare l’acquisto del RoArm-M3-S con la Dal Negro intarsiata come combinazione già compatibile. La tavola da 25 mm è la più promettente nella simulazione. Per le due Dal Negro, A da 31,25 mm offre più sequenze complete di B da 36 mm nei montaggi provati.

### Dati e fonti

| Categoria | Valori e provenienza |
|---|---|
| Ufficiale | RoArm-M3-S, cinque assi e pinza aggiuntiva, ESP32, alimentazione 12 V 5 A, 6 servo ST3215 e 1 ST3215-HS. Waveshare dichiara carico utile di 0,2 kg a 0,5 m e ripetibilità unidirezionale di circa ±5 mm a parità di carico. La ripetibilità non stabilisce l’accuratezza assoluta. |
| Ufficiale | Disegno PDF, assemblaggio STEP, Xacro/URDF e otto mesh STL di base, link e pinza. Il pacchetto ROS dichiara MIT. La distribuzione usa forme originali parametriche e quote tratte dal modello. I file STEP e PDF pubblicati da Waveshare restano riferimenti esterni. |
| Ricavato dalla geometria | Nel riferimento ROS, origine base–world 70,1 mm, offset spalla 51,959 mm, proiezioni del braccio 236,815 × 30,002 mm, avambraccio 144,586 mm, polso 53,653 × 15,147 mm e offset utensile 115,428 mm. Il modello usa TCP XYZ e giunti ROS in radianti. |
| Limiti | Xacro ROS: base e rotazione ±π, spalla e polso ±π/2, gomito −1…2,95 rad, pinza 0…1,5 rad. Il protocollo firmware usa il proprio riferimento e propri limiti. La tabella del firmware e la tabella ROS servono a scopi distinti. |
| Fornito dall’utilizzatore | A: tavola 300 mm, area di gioco 250 mm, re circa 60 mm. B: tavola 310 mm, area 288 mm, re circa 64 mm, base circa Ø25 mm. |
| Stimato nel simulatore | Altezze degli altri pezzi, diametro effettivo di presa, ganasce, ingombri semplificati dei link, spessore tavola, banco esteso e supporti. Corsa ideale delle ganasce 10–40 mm, dita da 4 × 28 mm nei profili della campagna. |
| Da misurare | Corsa utile della pinza e forza sui pezzi veri, presa al collo o alla testa, diametri e masse effettive, ripetibilità su tutta la tavola, giochi dei servo, cavi, collisioni di dettaglio, calibrazione TCP, specifiche della revisione e spazio fisico per il fissaggio. |

[Specifiche Waveshare](https://www.waveshare.com/product/robotics/roarm-m3.htm) · [Scheda e disegni](https://docs.waveshare.net/RoArm-M3/) · [STEP](https://files.waveshare.com/wiki/RoArm-M3/RoArm-M3_STEP_260310.zip) · [Disegno PDF in ZIP](https://files.waveshare.com/wiki/RoArm-M3/RoArm-M3_2Dsize.zip) · [Modello ROS Waveshare](https://github.com/waveshareteam/roarm_ws/tree/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description) · [Comandi firmware](https://docs.waveshare.net/RoArm-M3/JSON-Command-Control/)

### Risultati delle 64 caselle

| Configurazione | Casella (mm) | Statiche 6/6 | Verdi | Gialle | Rosse | Grigie | Depositi completi | Base XYZ |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 25 | 25 | 64 | 64 | 0 | 0 | 0 | 23/56 | (-26.0, 111.0, -55.0) |
| 30 | 30 | 64 | 60 | 0 | 4 | 0 | 17/56 | (-26.0, 131.0, -55.0) |
| 31.25 | 31.25 | 64 | 56 | 0 | 8 | 0 | 17/56 | (-26.0, 136.0, -55.0) |
| 32 | 32 | 64 | 52 | 2 | 10 | 0 | 16/56 | (-26.0, 139.0, -55.0) |
| 33 | 33 | 64 | 54 | 0 | 10 | 0 | 16/56 | (-26.0, 143.0, -55.0) |
| 35 | 35 | 64 | 50 | 0 | 14 | 0 | 14/56 | (-26.0, 151.0, -55.0) |
| 36 | 36 | 64 | 46 | 2 | 16 | 0 | 12/56 | (-26.0, 155.0, -55.0) |
| 40 | 40 | 64 | 40 | 0 | 24 | 0 | 8/56 | (-26.0, 171.0, -55.0) |
| 45 | 45 | 64 | 4 | 2 | 58 | 0 | 5/56 | (-26.0, 191.0, -55.0) |
| 50 | 50 | 58 | 2 | 0 | 62 | 0 | 3/56 | (-26.0, 211.0, -55.0) |
| A | 31.25 | 64 | 54 | 0 | 10 | 0 | 12/56 | (-26.0, 150.0, -55.0) |
| A ottimizzato | 31.25 | 64 | 54 | 0 | 10 | 0 | 16/56 | (-26.0, 181.2, -55.0) |
| B | 36 | 64 | 46 | 2 | 16 | 0 | 12/56 | (-26.0, 155.0, -55.0) |
| B ottimizzato | 36 | 64 | 45 | 2 | 17 | 0 | 16/56 | (-26.0, 191.0, -55.0) |

**Statica 6/6** indica una soluzione IK alle sei quote di presa entro 15° dalla verticale, con verifica degli ingombri modellati e della quota alta. Per ogni casella e tipo di pezzo lo scenario dinamico comprende vicini alla partenza e all’arrivo, un trasferimento verso il quadrante opposto, presa, sollevamento, trasporto e rilascio. Per ciascun sito di cattura o riserva la prova trasferisce il pezzo a d4, con slot vicini occupati. Ogni risultato verde o giallo richiede sei sequenze complete. Il verde richiede anche almeno 8° di distanza dal finecorsa nella peggiore delle pose di presa, condizionamento normalizzato ≥0,12 e sei prove statiche di sensibilità del re a ±5 mm sugli assi. Il rosso può indicare un arresto della sequenza anche con posizione statica valida. Grigio indica analisi assente o parziale. Il gioco effettivo usa le posizioni presenti sul banco virtuale.

I riferimenti numerici scalano i pezzi con la casella. Il re di riferimento per 25 mm è alto 44,44 mm, con base circa Ø17,36 mm. Il re di A è alto 60 mm con base stimata Ø21,70 mm. Quello di B è alto 64 mm con base Ø25 mm. Il margine geometrico residuo stimato fra due re adiacenti, sottratti 2 mm di margine e una parete della pinza da 4 mm, è rispettivamente 1,64 mm, 3,55 mm e 5 mm. Il valore riguarda il modello cilindrico centrato. La prova ±5 mm è statica e non rappresenta la tolleranza dinamica garantita.

### Montaggio documentato per 0.2.0

- Montaggio di partenza per 25 mm: base a ovest, X −26 mm, Y 111 mm, Z −55 mm rispetto al piano della tavola. La coordinata Z è riferita all’origine world del modello ROS. Prima di costruire una staffa, ricavare la quota della superficie reale di fissaggio dal disegno e misurare l’assetto del banco.
- A con base a ovest spostata di una casella verso nord mantiene 54/64 sequenze e migliora i depositi da 12 a 16. B centrata completa 48/64. Lo spostamento a nord porta B a 47/64 e migliora i depositi da 12 a 16. Il confronto parte da sei montaggi per ciascun profilo, con tre quote Z, variazioni orizzontali, 384 pose statiche e 11 sequenze sentinella. La campagna completa verifica sia il montaggio iniziale sia il vincitore della preanalisi.
- Provare prima basi dei pezzi proporzionate al passo della scacchiera e superfici con collo o testa afferrabile. Per la prova su 25 mm partire da re intorno a 44 mm e base intorno a Ø17–18 mm. Verificare dal vivo se dita sottili entro l’ingombro di 4 mm e apertura sufficiente per tutti i diametri sono praticabili con il materiale e il carico reali. Il gioco della pinza e la forza richiesta possono cambiare la scelta.
- Riposizionare o dividere i depositi per mantenerli vicini al robot. I 56 siti sono 48 posizioni di cattura e otto di riserva. Anche nella configurazione più favorevole 33 siti non completano la prova. Prima di acquistare per uso autonomo, richiedere al venditore le quote della pinza oppure fare una prova con diritto di reso e confermare deposito, tutti i tipi e le tolleranze con un campione reale.
- Dal Negro B è adatta al confronto ottico e alla prova di presa come campione, con buon spazio laterale nominale. La larghezza penalizza la continuità verso le colonne lontane. Evitare un acquisto combinato destinato subito alle partite su 64 caselle.

Campagna rigenerabile dal tag `v0.2.0` con `python -m scripts.hardware_survey --out .local/compatibilita-020`. Il comando salva dettagli e waypoint per casella in JSON e la tabella aggregata. In **Hardware** si possono ripetere analisi, confrontare le basi, ispezionare le celle e consultare questo rapporto. [Procedura futura](HARDWARE_SETUP.md)
