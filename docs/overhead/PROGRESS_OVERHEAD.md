# Avanzamento Overhead stampato

Dagli STEP originali e del candidato a due quote sono state misurate le sezioni presso 22 aperture delle chiavette. Nel nervato, la flessione nominale attorno a Y aumenta del 14,85% nelle aste e dell'11,16% nei manicotti a parità di momento. [Risultati e riproduzione](OVERHEAD_STRUCTURAL_ANALYSIS.md#sezioni-nette-presso-le-aperture-delle-chiavette)

Baseline `baseline-overhead-0.4.3.dev1` al commit `e5428a0`. Le modifiche introducono un prototipo virtuale a quattro montanti non qualificato, l'esportazione nativa e i provini. Il lavoro è stato svolto direttamente nella sessione disponibile e senza deleghe nuove. I livelli di ragionamento richiesti negli allegati non sono selezionabili in modo verificabile in questa sessione. [Progetto](OVERHEAD_FULL_3D_PRINTED_DESIGN.md) · [Sicurezza](OVERHEAD_SAFETY_REPORT.md)

## Rilascio sperimentale locale

- `b0b560a` conserva il telaio iniziale, le dime e il collegamento al simulatore e ai configuratori.
- `2e18deb` conserva il telaio da 15,02 kg, l'analisi strutturale comparativa e il provino per giunzione stampata.
- `77d0542` conserva le prove integrali a tre quote nervate, nove disposizioni dei vassoi e il provino webcam indicizzato a tre posizioni.
- `1f5bab9` conserva la variante a 50 coppie chiavetta e fermo, i controlli di assemblaggio e il selettore del tipo di giunzione in Qt e web.
- `71f8460` integra il telaio reticolare parametrico, i controventi stampabili, gli inviluppi per il preflight e il confronto FEM aggiornato.
- `4a2d0b6` registra i vassoi rialzati e la correzione delle collisioni al piedistallo. La scansione verifica 30 contatti verticali a vassoio vuoto e sei sedi di deposito da d4. Il recupero ordinario resta aperto.
- `e3aacb3` integra il recupero guidato nel pianificatore, ricontrolla la scena e mantiene le azioni di presa e rilascio originali. La regressione con i recuperi sopra la sede e dal parcheggio supera 276 test.
- `5ebe2ca` aggiunge la ricerca di quote alternative per il transito. I controlli includono ingombro del carico in presa e ostacoli del relativo inventario.
- Il candidato a due quote verifica tutti i 150 contatti di deposito a vassoio vuoto. È disponibile in Qt e nei parametri del web locale. Sono archiviati gli esportati e la verifica degli assiemi. [Rapporto test](OVERHEAD_TEST_REPORT.md)
- `4e79290` mostra nel web locale l'avanzamento della campagna e la proposta di altezza, che può essere applicata al simulatore condiviso con Qt.
- `e5a85e5` verifica il recupero con transito automatico a 230 mm e calcola i primi modi propri ideali di tre architetture. Il modello modale è disponibile nei configuratori e da riga di comando.
- La campagna a due quote completa 24 direzioni su 36. La promozione da g7 a g8 è riprodotta con l'inventario dei 32 originali. [Risultati simulati](OVERHEAD_TEST_REPORT.md)
- `c960933` riduce i calcoli ripetuti e porta il caso C12 della donna da 2/6 a 4/6. Il successivo rigioco costruito dal parcheggio completa anche i due recuperi mancanti. [Risultati C12](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Il raccordo articolare completa la cattura e4d5 e l'en passant e5d6 con l'inventario dei 32 originali. Le campagne di deposito salvano l'esito di ogni sede e possono riprendere dallo stato verificato. [Pianificazione](OVERHEAD_MOTION_PLANNING.md) · [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Dopo la ripresa delle campagne, i salvataggi locali contengono almeno 15 sedi della donna e 17 del pedone. La prova d'arrocco guidato completa e1g1 con presa sintetica del re a 58 mm. [Arrocco e dati di contatto](OVERHEAD_MOTION_PLANNING.md)
- Le campagne della donna e del pedone proseguono con l'impronta di `ed51d8d`. La copia locale `.local/deposit-campaign-source-ed51d8d` riapre il checkpoint originale con lo stesso interprete. Il nuovo filtro delle collisioni dei supporti conserva l'esito profilato a C13 e riduce i controlli esatti. [Prestazioni](OVERHEAD_MOTION_PLANNING.md)
- Il comando di partita del candidato a due quote completa e1g1 con presa sintetica del re impostata a 58 mm. Tre test nativi passano includendo cattura ed en passant. [Rapporto test](OVERHEAD_TEST_REPORT.md)
- La seconda ricerca del raccordo con il re in presa porta a quattro arrocchi simulati riusciti attraverso il comando di partita, uno per lato e colore. La presa di 58 mm è un dato del profilo sintetico. [Quattro casi](OVERHEAD_MOTION_PLANNING.md)
- La copia locale `.local/deposit-campaign-source-ab1f519` conserva la versione del filtro con cui è partita la campagna del cavallo. La ripresa da C0 verifica l'impronta e rilegge l'esito senza ricalcolarlo. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Il pianificatore dei trasferimenti singoli collega le colonne della tavola e del deposito con un raccordo ricontrollato. La donna da d4 completa entrambe le direzioni nei tre stati di occupazione in C0 e C2, per 12/12 complessive. La campagna estesa riusa i due risultati. Le campagne di alfiere e torre possono riprendere dalla copia locale `.local/deposit-campaign-source-ad56122`, verificata su C0 per entrambi i tipi. Passano otto test mirati, inclusi i quattro arrocchi. [Depositi C0 e C2](OVERHEAD_TEST_REPORT.md)
- La campagna completa precedente al raccordo misura 66/180 direzioni per il pedone e sette sedi bidirezionali con tutte e tre le occupazioni. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Lo stesso raccordo recupera il primo trasferimento delle catture composte con sede selezionata. Passano tre regressioni tramite il comando di partita. La campagna dei trasferimenti singoli raggiunge 18/18 direzioni nelle prime tre sedi. La copia locale `.local/deposit-campaign-source-799732b` è verificata con il checkpoint C2 della donna. [Test e campagne](OVERHEAD_TEST_REPORT.md)
- [Verifica dei 28 punti](OVERHEAD_COMPLETION_AUDIT.md), [campagna sulle altezze](OVERHEAD_HEIGHT_OPTIMIZATION.md) e [stato del candidato](OVERHEAD_RELEASE_REPORT.md) documentano i risultati. Entrambe le generazioni e il portale a due montanti sono inclusi nella distribuzione CAD verificata. Il portale e la verifica degli appoggi sono conservati in `892faaa`.

Il raccordo delle colonne copre anche singoli trasferimenti sulla scacchiera. Il configuratore web risponde durante l'analisi strutturale e mostra il rapporto quando è disponibile. La campagna di riferimento della donna è completa su 30 sedi. [Test](OVERHEAD_TEST_REPORT.md) · [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La campagna della donna riutilizza i salvataggi del riferimento 799732b. Un'ulteriore quota a 175 mm risolve il recupero a vassoio vuoto da C5 in una prova mirata del pianificatore. Il filtro dei solidi in presa coincide con il controllo precedente su 14.140 pose di prova. [Movimento](OVERHEAD_MOTION_PLANNING.md)

I sette set di produzione riportano la rotazione sul piatto, lo stato del materiale e il riferimento di massa per ciascun tipo. Le distinte e gli elenchi per macchina coprono 209 righe. [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md)

Il raccordo trova percorsi più corti mantenendo i controlli articolari e cartesiani. Passano cinque regressioni. Il cavallo in C2 e C4 completa 12/12 direzioni dal parcheggio. [Rapporto test](OVERHEAD_TEST_REPORT.md)

Conclusa la suite nativa da 296 casi. Il comando `deposit-matrix` salva per direzione e riprende un caso senza riscriverlo. La donna torna da C8 a vassoio vuoto e il pedone completa 36/36 direzioni nelle prime sei sedi. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Il pannello Desktop usa il lavoro in background per analisi ed esportazioni. La donna completa 6/6 direzioni in C8 dalla stessa impronta del pianificatore. Avviata la campagna per C9–C29. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La campagna del pedone chiude 180/180 sul pianificatore precedente. Quella con ricerca a partire dalla destinazione conclude C8–C29 per la donna e C8/C23 per cavallo, alfiere e torre. Il comando standard completa b7b8q, g7g8q e g7f8q attraverso trasferimenti ricontrollati. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Test](OVERHEAD_TEST_REPORT.md)

La suite nativa raggiunge 302/302. Il comando standard completa anche la promozione del Nero g2g1q e la promozione a cavallo g7g8n. La campagna delle 64 caselle salva l'esito per casella e ha ripreso da a1 senza ricalcolarla. [Test](OVERHEAD_TEST_REPORT.md) · [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La matrice di trasferimento della donna si chiude con 180/180 e una sola impronta, con partenza dal parcheggio, d4 sulla tavola e tre occupazioni sintetiche. Restano le matrici di cavallo, alfiere e torre e la campagna affollata delle 64 caselle. [Dati e riproduzione](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Quattro trasferimenti del re in scene affollate riescono con la presa sintetica a 58 mm e il transito a 250 mm. La campagna estesa rilegge i quattro casi già verificati. La geometria reale della presa rimane da misurare. [Trasferimenti simulati del re](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/crowded_king_transfers.json)

Verificata l’apertura di tutti i 217 modelli 3MF con il lettore del consorzio. Il verificatore espone il controllo opzionale e rifiuta anche un 3MF con mesh valida e lista di produzione vuota. [Guida](OVERHEAD_PRINTING_GUIDE.md)

Il filtro delle capsule riduce il calcolo esatto nella pianificazione mantenendo gli esiti delle 34.845 verifiche di posa e delle 21 regressioni mirate. [Dati e tempi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/capsule_collision_filter_benchmark.json)

Il raccordo inverso a pinza vuota risolve c1–h8 nelle prove con la presa sintetica a 58 mm. Passano tre regressioni. Il controllo completo conserva le verifiche di margini, collisioni, presa e inventario. [Pianificazione](OVERHEAD_MOTION_PLANNING.md)

Il raccordo inverso sblocca il trasferimento affollato a6–h1 per pedone, cavallo e torre con la geometria predefinita. Il rapporto conserva l'esito delle 49 caselle del pianificatore precedente. La campagna rimanente usa il nuovo pianificatore. [Pianificazione](OVERHEAD_MOTION_PLANNING.md) · [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Completata la matrice di 64 caselle con il profilo predefinito e 320 sequenze riuscite. Le prove del re a 58 mm proseguono con il profilo a 250 mm. Due recuperi sperimentali a vassoio vuoto completano C14 per la torre e C10 per l'alfiere. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Pianificazione](OVERHEAD_MOTION_PLANNING.md)

Completati tutti i 64 trasferimenti mirati del re con presa sperimentale e tutte le 180 direzioni della torre nei depositi. Restano le matrici di cavallo e alfiere e la verifica comparabile dei sei tipi con un solo profilo. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Il recupero inverso dal parcheggio entra nel pianificatore per alfiere e torre a vassoio vuoto. La regressione della donna C5 conserva 175 mm. Il cavallo in C14 a vassoio pieno ha un percorso verificato in un prototipo separato. Avviata la matrice delle 64 caselle con la stessa presa e lo stesso transito per i sei tipi. [Test](OVERHEAD_TEST_REPORT.md) · [Quote](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Il recupero del cavallo a vassoio occupato dal parcheggio usa ora la ricerca centrata già verificata. Passano quattro regressioni, incluso C14 con 29 altri pezzi. [Rapporto delle prove](OVERHEAD_TEST_REPORT.md)

Completata la matrice dei sei tipi con un solo profilo sperimentale. Sono riusciti 384/384 trasferimenti affollati verso l'angolo opposto. Restano aperte altre posizioni, le matrici dei depositi per cavallo e alfiere e il collaudo meccanico. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La matrice dell'alfiere mantiene 105 prove concluse e il recupero C14 a vassoio vuoto verificato dal comando corrente. Le 74 prove mancanti proseguono dalla copia del pianificatore 3c01e3e con checkpoint separati. La suite da 309 test è conclusa. [Dati e limiti](OVERHEAD_TEST_REPORT.md)

Completati 900 controlli sui depositi dei cinque tipi e 384 trasferimenti sulla scacchiera con il profilo sperimentale unico. La suite Windows aggiornata termina con 311 test superati. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Test](OVERHEAD_TEST_REPORT.md)

Con il profilo CAD sperimentale, Stockfish locale completa due sequenze di sei semimosse, incluso un arrocco. La campagna registra i progressi e distingue l'esaurimento del limite di pianificazione dalle altre interruzioni. Avviati dieci scenari estesi e la suite da 312 test. [Risultati](OVERHEAD_TEST_REPORT.md)

La campagna Stockfish estesa verifica 39 semimosse e 47 trasferimenti con il profilo CAD. Gli arresti conservano la posizione confermata. L'analisi dei tre arrocchi lunghi identifica la salita utile al transito come passo da verificare. [Test](OVERHEAD_TEST_REPORT.md) · [Pianificazione](OVERHEAD_MOTION_PLANNING.md)

La suite Windows completa da 312 test è conclusa. Conservati scenari, pose, FEN e inventari della campagna estesa. [Rapporto](OVERHEAD_TEST_REPORT.md)

Completati due rigioghi già interrotti nella campagna estesa, l'arrocco lungo del Nero e la cattura d5c4. Restano aperti due arrocchi lunghi del Bianco e le due mosse del re nei finali. La validazione meccanica rimane separata. [Test](OVERHEAD_TEST_REPORT.md)

La suite Windows con i due recuperi conclude con 314 test superati. Nei due finali del re sono state individuate le quote a cui risultano accessibili presa e arrivo separatamente. Le prove con corridoi locali non hanno prodotto una traiettoria completa. La diagnosi e i limiti delle ricerche sono conservati nel fascicolo. [Rapporto di test](OVERHEAD_TEST_REPORT.md)

La ricerca ha isolato il cambio di ramo della base nelle due mosse del re. Il nuovo raccordo cerca colonne compatibili e usa una quota vincolata al corridoio realmente percorso. Nelle prove mirate supera i due finali h8g7 e h8h7 e i due arrocchi lunghi e1c1 dalla posa salvata. [Pianificazione](OVERHEAD_MOTION_PLANNING.md)

Il rigioco dall'inizio riproduce le dieci sequenze già registrate. Completa 45 semimosse e 57 trasferimenti e supera tutti e sei i punti in cui la campagna originale si era fermata. [Verifica delle sequenze](OVERHEAD_TEST_REPORT.md)

La nuova campagna Stockfish fino a 16 semimosse individua due avvicinamenti sulla tavola che terminavano prima della presa. Il simulatore riproduce e completa dalla posa confermata f1c4 e c6d4. Passano 48 verifiche mirate, comprese le regressioni di movimento. [Evidenze](OVERHEAD_TEST_REPORT.md)

Il rigioco delle due sequenze originali, dall'inizio fino a f1c4 e c6d4 inclusi, chiude senza arresti dopo 17 semimosse e 19 trasferimenti. [Risultati](OVERHEAD_TEST_REPORT.md)

La suite Windows del recupero precedente supera 319 test. Le prove successive dalla posa salvata confermano anche a8a1, d6d7 e d1d8. La nuova campagna di 16 semimosse ha trovato inoltre una cattura a8a2 che richiede di migliorare la scelta del deposito entro il budget di preflight. Avviata la regressione completa da 324 test. [Risultati](OVERHEAD_TEST_REPORT.md)

La ricerca su una rosa di quattro depositi porta a8a2 entro il limite di preflight dalla posa registrata. La prova impiega 81,19 s e conserva le 32 identità. Il rigioco di a5b4, a3b4 e a8a2 completa tutte le catture entro 120 s ciascuna, ripartendo dalla posa lasciata dalla mossa precedente. [Rapporto delle prove](OVERHEAD_TEST_REPORT.md)

L'Italiana registrata completa le 16 semimosse dall'inizio con 21 trasferimenti e senza arresti. Il comando di matrice sulla tavola ora accetta destinazioni esplicite e salva un checkpoint per coppia ordinata. [Verifiche](OVERHEAD_TEST_REPORT.md) · [Comando](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La ricerca articolare anticipata riduce il costo di pianificazione di `c6d4` nel rigioco di sei semimosse. La verifica conserva tutte le identità a partire dalla medesima posizione. [Risultati](OVERHEAD_TEST_REPORT.md)

La prima matrice verso b2 e g7 completa 108 trasferimenti su 108. I 18 risultati restano in classe gialla per i margini articolari statici. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La suite Windows di riferimento chiude a 324 successi. Il rigioco dei dieci prefissi estesi raggiunge 86 semimosse e 106 trasferimenti considerando il recupero mirato dell'Italiana su una revisione successiva. [Rapporto](OVERHEAD_TEST_REPORT.md)

La revisione abd250b supera la suite Windows da 326 test. La matrice con partenza dal parcheggio estende la prova a tutte le 18 coppie selezionate e completa 108 trasferimenti su 108. [Rapporto](OVERHEAD_TEST_REPORT.md)

La scelta fra aggiramento dell'asse e ricerca a colonne conserva i percorsi cartesiani brevi già disponibili. Lo scenario iniziale e il Gambetto di Donna completano 27 semimosse e 32 trasferimenti nei rispettivi prefissi registrati. [Prove](OVERHEAD_TEST_REPORT.md)

Tutti i dieci prefissi registrati completano il rigioco sulla stessa revisione 5d6c48e, con 86 semimosse e 106 trasferimenti. Nessun preflight raggiunge 120 s. [Prove](OVERHEAD_TEST_REPORT.md)

Il profilo sperimentale conserva 64 caselle statiche per ciascuno dei quattro scostamenti noti di ±5 mm. Le quattro coppie campionate per scostamento completano 96 trasferimenti dal parcheggio. [Misure](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Completata la suite da 327 test della revisione cinematica. La disposizione geometrica riproducibile dagli STL riduce da 14 a 13 i piatti stimati per entrambe le configurazioni nervate. [Distinta e coordinate](OVERHEAD_BILL_OF_MATERIALS.md)

Il controllo delle sezioni degli STL conferma che i 13 piatti sono il minimo geometrico per entrambe le configurazioni, a parità di assegnazioni, rotazioni e distanze. [Distinta e prova](OVERHEAD_BILL_OF_MATERIALS.md)

Aggiunti i 26 piatti 3MF rigenerabili dal layout per le due varianti, con 244 copie complessive verificate da Lib3MF. [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md)

Reso l'XML dei piatti compatibile con OrcaSlicer. L'importazione CLI con riordino disattivato conferma coordinate e triangoli di tutte le 244 copie. La verifica rigorosa Lib3MF è stata ripetuta sull'export aggiornato. [Rapporto](OVERHEAD_TEST_REPORT.md)

La suite Windows ha completato 329 test. Verificata anche la riesportazione geometrica dei due piatti A1 Mini con Bambu Studio. Il fascicolo distingue il calcolo nominale di tutti i piatti, il difetto del preset OrcaSlicer K2 e le prove fisiche ancora necessarie. [Rapporto](OVERHEAD_TEST_REPORT.md)

Il FEM 3D considera la cedevolezza rotazionale ipotetica nelle sedi CAD dei manicotti. Con la stessa rigidezza assoluta alle giunzioni, il nervato conserva minore freccia verticale e un primo modo più alto del riferimento nei quattro casi simulati. [Analisi strutturale](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Il configuratore Qt e web mostra il riepilogo numerico dei manicotti dopo **Analizza struttura**. I dettagli restano nel rapporto JSON. La coincidenza fra staffa e manicotto viene segnalata mantenendo disponibile il rapporto a giunti rigidi. [Analisi strutturale](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Gli scostamenti X/Y del robot virtuale ora definiscono anche il punto di carico nel FEM. La scansione del nervato comprende nove posizioni e verifica l'equilibrio delle reazioni in tutte le combinazioni di rigidezza e discretizzazione. [Rapporto](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Il configuratore Overhead offre campi nominati per telaio, posizioni e stampa in Desktop e web locale. Il profilo JSON conserva le altre impostazioni. Il modulo web mantiene le modifiche valide durante gli aggiornamenti di stato. [Guida del configuratore](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

Registrata la suite Windows da 333 test e completato il rigioco a giunti fissi su 24 percorsi. A ±5 mm senza aggiornare le coordinate della base, entrambi i contatti escono dalla tolleranza numerica del modello nei 96 casi. [Rapporto](OVERHEAD_TEST_REPORT.md)

Calcolato il margine all’imbardata ignota per tutte le caselle e i depositi. Per una traslazione possibile di 0,5 mm, il limite numerico comune dei depositi è circa 0,241°. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Verificati 16 percorsi con imbardata ignota della base. Nei depositi pieni emergono collisioni anche con contatti entro la soglia numerica. Nel caso isolato da d4 a C10 il pezzo in C11 riproduce l'interferenza. [Dati e limiti](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Completata la ripianificazione con base nota. Superati tutti i 72 casi falliti nel rigioco con imbardata, con controllo di 180.669 pose. Il fascicolo contiene anche i quattro STL K2 raggruppati già verificati. [Cinematica](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Stampa](OVERHEAD_PRINTING_GUIDE.md)

Lo studio FEM separa flessione e torsione dei manicotti. Con la stessa rigidezza ipotizzata dei giunti, il nervato mantiene una minore freccia rispetto all'originale in nove combinazioni. La nuova discretizzazione conserva le sedi CAD e riduce i residui di equilibrio. [Analisi](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Verificata l'importazione CSV delle letture dei manicotti e l'applicazione delle pendenze stimate al FEM. Il flusso è riproducibile con l'esempio sintetico distribuito. Le letture fisiche sono ancora da acquisire al banco autorizzato. [Analisi](OVERHEAD_STRUCTURAL_ANALYSIS.md#importare-le-misure-dei-provini)

Calcolati gli errori geometrici alle quote di presa per 534 contatti con inclinazione e quota di base ignote. Nel profilo simulato la combinazione di 0,10° e 0,5 mm mantiene tutti i contatti entro 2 mm. [Risultati e limiti](OVERHEAD_HEIGHT_OPTIMIZATION.md#errore-di-quota-e-inclinazione-della-base)

Il rigioco rigido di quota e inclinazione verifica 769.008 pose in 560 casi. Con inclinazione di 0,10° ed errore verticale di ±0,5 mm, 256/256 casi mantengono i contatti entro 2 mm e 147/256 mostrano un'interferenza campionata. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md#rigioco-a-comandi-articolari-invariati-con-quota-e-inclinazione-ignote)

La correzione di base nota recupera tutti i 16 casi pilota di sola quota. Tutti i 16 casi con inclinazione restano bloccati. Il riscontro statico su b2 quantifica la sovrapposizione di circa 0,017 mm fra il cilindro del pezzo e il piano nel migliore assetto trovato. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md#ripianificazione-con-quota-e-inclinazione-note)

Il pilota con rialzo di 0,5 mm recupera otto casi inclinati. Dopo l'allineamento dei vincoli angolari, la campagna estesa ha ripreso dai 288 casi salvati e validati dal checkpoint, su 373 previsti. [Metodo](OVERHEAD_HEIGHT_OPTIMIZATION.md#compensazione-sperimentale-della-quota-di-presa)

Qt e web locale espongono i quattro parametri della Base virtuale. La stessa validazione prepara il profilo usato dal simulatore e dall'analisi di raggiungibilità. [Guida](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

La scheda Stampa espone il volume effettivo, il limite dell'ugello, la camera e i materiali dichiarati della macchina scelta. I campi Qt e web usano gli stessi parametri già disponibili nel profilo JSON. [Compatibilità](OVERHEAD_PRINTER_COMPATIBILITY.md)

I CSV delle due varianti nervate collegano tutte le 244 copie ai rispettivi piatti e ai parametri del calcolo nominale offline. [Tracciabilità](OVERHEAD_PRINTING_GUIDE.md#distinta-dei-parametri-nominali-per-copia)

Rigenerate pianta, prospetto e vista esplosa delle sette configurazioni. Il manuale del candidato a due quote riunisce le immagini, i componenti della distinta e i controlli STEP. [Manuale](OVERHEAD_ASSEMBLY_GUIDE.md#lettura-dellassieme-nervato-con-vassoi-a-due-quote)

Il FEM esporta i picchi di azione interna e le loro coordinate. Sulle sezioni del telaio originale e del nervato, la variazione massima dell'inviluppo di tensione nominale fra due discretizzazioni è 0,293%. [Analisi](OVERHEAD_STRUCTURAL_ANALYSIS.md#azioni-interne-e-sezioni-da-verificare)

Il configuratore mostra il picco di flessione nominale in Qt e sul web locale e include le altre azioni terminali nel JSON. La prova verifica lo scenario con manicotti e il ripiego a rotazioni continue quando la staffa coincide con una giunzione. [Rapporto nel configuratore](OVERHEAD_STRUCTURAL_ANALYSIS.md#risultati-nel-configuratore)

Il peso dei solidi STEP posizionati è ora confrontato con quello delle aste ideali. Nel nervato la freccia verticale simulata di servizio passa da 0,0651 a 0,0917 mm. La verifica conserva forza e momento del peso CAD. [Calcolo](OVERHEAD_STRUCTURAL_ANALYSIS.md#peso-proprio-dai-solidi-step)

Il confronto modale con le masse STEP abbassa da 29,47 a 22,60 Hz la prima frequenza simulata del nervato a giunti rigidi. Quattro modi verificati su due discretizzazioni. [Frequenze](OVERHEAD_STRUCTURAL_ANALYSIS.md#frequenze-con-masse-cad)

Masse STEP e manicotti direzionali confrontati in 90 calcoli sul telaio originale, portale, nervato a due quote e reticolare. L'ultimo è verificato fino a 24 suddivisioni per asse FEM. [Risultati](OVERHEAD_STRUCTURAL_ANALYSIS.md#massa-step-e-manicotti-cedevoli)

La geometria visiva del braccio Overhead segue inclinazione e quota di base usate dalla cinematica. Verificate vista 3D, posizione del pezzo in presa e telecamera virtuale. [Test](OVERHEAD_TEST_REPORT.md)

La vista 3D e la telecamera virtuale mostrano distintamente le sei piastre nelle posizioni CAD. Per il candidato a due quote sono verificate le superfici superiori a 77 e 87 mm. La regressione Windows della revisione `5b792e5` termina con 347 test superati. [Test](OVERHEAD_TEST_REPORT.md)

Campagna estesa conclusa con 373/373 recuperi e 767.282 pose ricontrollate. La revisione Windows `eeeeace` supera 358 test con esito interamente positivo. [Cinematica](OVERHEAD_HEIGHT_OPTIMIZATION.md#esito-della-campagna-estesa-di-ripianificazione) · [Regressione](OVERHEAD_TEST_REPORT.md)

Dal parcheggio, la donna completa 48/48 trasferimenti in entrambe le direzioni fra a1 o h8 e i quattro depositi estremi, con tre occupazioni sintetiche. In 30 casi interviene il pianificatore alternativo. [Esiti](OVERHEAD_HEIGHT_OPTIMIZATION.md#depositi-estremi-da-a1-e-h8)

Verificati 534 contatti ideali con 21 combinazioni simultanee di imbardata, inclinazione e traslazioni. Con entrambi gli angoli entro 0,10° e le traslazioni entro 0,25 mm, il limite geometrico resta sotto 2 mm in tutte le caselle e nei depositi. Il rigioco dei percorsi con errori composti è descritto nel risultato successivo. [Verifica](OVERHEAD_HEIGHT_OPTIMIZATION.md#imbardata-inclinazione-e-traslazioni-simultanee)

Pedone, cavallo, alfiere e torre completano 64/64 direzioni aggiuntive fra a1 e h8 e i quattro depositi più lontani quando gli altri 29 posti sono occupati. Con la donna sono 80/80 direzioni nella scena piena. [Esiti](OVERHEAD_HEIGHT_OPTIMIZATION.md#depositi-estremi-da-a1-e-h8)

Completati 272 rigioghi a comandi invariati con errori simultanei di montaggio. Il controllo ha verificato 376.534 pose e rilevato 169 interferenze. [Rigioco](OVERHEAD_HEIGHT_OPTIMIZATION.md#rigioco-a-comandi-invariati-con-errori-simultanei)

Il pilota di ripianificazione con errori simultanei noti recupera 32/32 casi. La campagna dei 196 rigioghi respinti riusa i 32 checkpoint del pilota. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md#ripianificazione-pilota-con-errori-simultanei-noti)

Il FEM locale del manicotto standard in trazione verifica quattro maglie congruenti allo STEP. La tensione assiale media nella fascia vicino all'apertura è 1,821 MPa con trazione normalizzata di 1 MPa. Il massimo campionato cresce con il raffinamento. [Analisi](OVERHEAD_STRUCTURAL_ANALYSIS.md#distribuzione-locale-della-tensione-nel-manicotto)

Il FEM del manicotto confronta tre normali agli strati in due scenari ipotetici su due maglie. Nel caso di strati normali alla trazione il rapporto 0,50 quasi raddoppia lo spostamento assiale. [Risultati](OVERHEAD_STRUCTURAL_ANALYSIS.md#sensibilità-alla-direzione-degli-strati-del-manicotto)
