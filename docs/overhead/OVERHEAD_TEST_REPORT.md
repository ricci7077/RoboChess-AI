# Rapporto test Overhead

## Telaio sperimentale interamente stampato

La suite finale, ripetuta dopo il controllo delle caselle di collegamento ai vassoi, ha superato 268 test su Windows x64 con Python 3.13, Qt offscreen e Stockfish locale. Il controllo mirato del configuratore, del loopback web e del CAD ha superato 9 test. La campagna cinematica misura cinque configurazioni finaliste, 384 sequenze di trasferimento e 30 slot per configurazione. Le pose statiche, i trasferimenti e le prove di deposito hanno criteri di accettazione distinti. I test CAD separati hanno riaperto i file STEP, misurato gli ingombri e controllato scala, chiusura delle mesh STL e 3MF e interferenze volumetriche degli assemblaggi. Si aggiungono la prova del provino di giunzione e i controlli di convergenza ed equilibrio delle reazioni del modello lineare.

[Altezze e verifiche cinematiche](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Analisi strutturale](OVERHEAD_STRUCTURAL_ANALYSIS.md) · [Limiti della verifica](OVERHEAD_SAFETY_REPORT.md)

Windows x64, Python 3.13, Qt offscreen, Stockfish locale. La prova indipendente di cinematica confronta la trasformazione di giunti e ganasce, la direzione della gravità, l'inversa e tre imbardate. Sono verificati una mossa completa, i 32 originali, il rifiuto del piano Desktop, le occlusioni nel modello, la persistenza e lo stato condiviso tra Qt e browser.

## Portale parametrico e vassoi posizionati

La suite dopo l'introduzione del portale ha superato 269 test. Dieci test mirati hanno verificato le rifiniture del configuratore e dei controlli CAD, inclusi l'avviso del web locale con i vassoi centrati e l'allineamento dei supporti simulati e del telaio STEP. Sono stati verificati 21 tipi di parte del portale nei tre formati, e le sei piastre dei vassoi nello STEP dedicato.

## Candidato con fermi trasversali

La regressione finale Windows ha superato 271 test. Il controllo CAD ha riletto 149 solidi dell'assieme e verificato 28 tipi di parte nei tre formati. Il provino ha verificato l'interferenza della chiavetta sotto estrazione e 18 posizioni consecutive, distanti 1 mm, lungo l'estrazione del fermo. Una prova separata attraverso la sessione di gioco ha completato e2e4 e confermato le 32 identità originali. [Controllo assiemi](../../hardware/overhead/full_3d_printed/variants/nervato_con_fermi/reports/assembled_joint_verification.json)

## Reticolare modulare

La suite finale Windows ha superato 273 test. Il controllo CAD ha reimportato 85 solidi STEP e verificato 50 tipi di parte. Nessun solido ha un'intersezione di volume positivo con gli altri. I 33.504 vertici campionati risultano tutti coperti dagli inviluppi del simulatore. Il controllo ha compreso la variante con le giunzioni principali a fermo e un caso a montanti monopezzo. Una prova separata ha completato e2e4 nella sessione di simulazione con 32 identità originali. [Controlli CAD](../../hardware/overhead/full_3d_printed/variants/reticolare/reports/lattice_assembly_verification.json)

## Vassoi rialzati

La regressione con geometria dei piedistalli e controllo direzionale della donna ha superato 274 test. Sono verificati il passaggio sopra il piedistallo, l'intersezione quando il pezzo scende sotto il piano previsto, le 30 prese statiche a vassoio vuoto e l'assieme di sei piastre e 12 piedistalli. Il CAD ha verificato 28 tipi di parte nei tre formati. La vista 3D carica i solidi per tutte le architetture stampate quando CadQuery è disponibile. [Verifica delle parti](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/cad_verification.json)

## Recupero integrato nel pianificatore

La regressione Windows ha superato 276 test. Le nuove prove esercitano il recupero da C12 sopra la sede e dal parcheggio, preservano le azioni originali con le loro identità e rifiutano campioni che cambiano il comando della pinza durante un tratto di movimento. Le prove di promozione composte con 32 originali restano parziali. [Pianificazione e casi](OVERHEAD_MOTION_PLANNING.md)

## Vassoi a due quote

La campagna a vassoio vuoto verifica le pose verticali di presa e rilascio per tutti i 150 abbinamenti fra cinque tipi depositabili e 30 sedi. Il controllo CAD ha verificato 29 tipi di parte in STEP, STL e 3MF. Lo STEP dei vassoi posizionati contiene sei piastre e dodici piedistalli, tutti validi e privi di interferenze volumetriche positive. Il controllo in produzione comprende anche le interferenze con il telaio. [Contatti simulati](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/multitype_mixed_height_contacts.json) · [Controllo CAD](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/cad_verification.json) · [Assieme STEP dei vassoi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/positioned_tray_step_verification.json)

La suite nativa Windows con Qt offscreen ha superato 278 test includendo l'applicazione dal web del profilo misto. Due test mirati successivi hanno superato il flusso web di avvio dell'ottimizzazione, lettura dell'esito e applicazione della quota proposta alla stessa sessione Qt. Nel test del flusso, il motore della campagna restituisce dati controllati. I risultati cinematici effettivi hanno rapporti dedicati.

La campagna dinamica mirata del profilo a due quote completa 5 direzioni su 24, partendo dal parcheggio, per pedone e donna tra d4 e C2/C12 nei tre scenari di occupazione. Una prova selezionata di promozione g7g8q completa entrambe le operazioni del braccio. La prova b7b8q si arresta prima di alterare la posizione o le identità. [Depositi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_motion_sample.json) · [Promozioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/promotion_candidate_screen.json)

La suite nativa con Qt offscreen ha superato **279 test** in 790,95 s. Il test di promozione passa da `Session.start_robot`, usa una sede oltre le prime cinque della classifica geometrica e verifica i 32 originali al termine. La suite comprende anche il FEM modale e il flusso web di ottimizzazione. Una prova successiva verifica che due strategie con la stessa quota possano coesistere. La campagna cinematica successiva completa 24 direzioni su 36 nei casi esaminati. [Dati direzionali](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_runtime_followup.json)

La regressione mirata del rigioco verifica il recupero da C12 con 14 sedi vicine occupate. Mantiene l'identità della donna e termina sopra d4 alla quota del transito. La campagna automatica prova anche il vassoio pieno e completa **6 direzioni su 6**. [C12 automatico](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/c12_parking_recovery_campaign.json)

La revisione del budget e del riuso dei campioni completa **279 test nativi** in 810,44 s prima dell'aggiunta del nuovo rigioco. Tre test nativi mirati verificano anche l'ultimo calcolo dei momenti unitari e la sua presenza nel configuratore locale. [Analisi strutturale](OVERHEAD_STRUCTURAL_ANALYSIS.md)

La suite nativa del rigioco con il percorso dal parcheggio completa **280 test** in 892,95 s. L'estensione successiva del FEM dispone della regressione mirata di tre test indicata sopra. La ripetizione del confronto sulle quattro sedi esterne conferma tutte le 24 risposte direzionali, con 16 successi. [Quattro sedi esterne](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/outer_deposit_campaign.json)

Due test mirati Windows superano cattura e4d5 ed en passant e5d6 tramite il comando di partita, con tutte le identità conservate. Il test di ripresa conserva il file già calcolato e rifiuta il riuso della stessa sede con una casella di collegamento diversa. [Cattura ed en passant](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/compound_capture_campaign.json)

Dopo il filtro dei supporti, cinque test nativi Windows passano in 135,14 s. Coprono equivalenza con il controllo esatto e contatto al limite, geometria dei vassoi, cattura, en passant e recupero da C12. Sul recupero difficile da C13 il filtro mantiene lo stesso arresto e riduce i controlli esatti da 18.313.796 a 1.117.530. [Benchmark](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/support_collision_filter_benchmark.json)

La suite Windows x64 con Python 3.13 e Qt offscreen sul commit delle catture, precedente al filtro, completa **282 test** in 2.263,60 s, senza errori o casi saltati. Dopo l'integrazione del raccordo d'arrocco, **3 test mirati** passano in 99,45 s. L'arrocco e1g1 usa la sessione standard e conserva le 32 identità con il profilo sintetico a 58 mm, insieme alle regressioni di cattura ed en passant.

Con il secondo tentativo per il raccordo del re in presa, **6 test mirati** passano in 209,49 s. I quattro arrocchi, la cattura e l'en passant passano dal comando di partita. La regressione Desktop e della sessione comune completa **11 test** in 18,13 s. Le prove degli arrocchi Overhead usano un unico scenario sintetico per lato e colore con presa a 58 mm e transito a 250 mm. [Campagna arrocchi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/castling_move_campaign.json)

La suite da 283 casi del filtro completa 282 test e incontra un timeout nel collegamento HTTP locale fra Qt e web. La prima esecuzione dei 287 casi del nuovo raccordo incontra due scadenze nei test dell'avvio del ciclo ottico virtuale e dello scacco matto con Stockfish. Il timeout ottico isolato si ripete anche nel riferimento ab1f519 in ambiente ristretto. I tre casi rieseguiti in Windows nativo con Qt offscreen e Stockfish locale passano insieme in **15,50 s**. La suite da 287 casi è riavviata in Windows nativo.

Il raccordo delle colonne dei vassoi supera **8 test mirati** in 345,97 s. Le quattro nuove prove completano il trasferimento della donna fra d4 e C0 o C2 nelle due direzioni con vassoio vuoto. Le quattro regressioni di arrocco passano nello stesso albero. Tramite la campagna da riga di comando, la donna in C0 e C2 completa anche i trasferimenti nei due stati occupati, per 12/12 direzioni complessive. [Depositi C0 e C2](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_contact_columns.json)

La campagna estesa raggiunge 18/18 direzioni includendo C1. Il nuovo raccordo per il primo trasferimento di una cattura supera tre test mirati in 132,17 s. Il comando standard con candidato C0 selezionato nell'allestimento della prova completa e4d5 e preserva le 32 identità. Passano anche le due regressioni con scelta ordinaria del deposito, e4d5 ed e5d6. Avviata la suite Windows nativa con 292 casi. [Confronto delle catture](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/capture_contact_columns.json)

## Campagna di partita a 575 mm

Stockfish livello 5 o 20, 500 nodi, fino a 12 semimosse per caso, 20 scenari. Il setup usa aperture, finali, arrocchi, en passant e promozioni con cattura. Sono riuscite 47 semimosse robotiche e 47 trasferimenti su 84 richiesti (**55,95%**). Tutti i casi si sono fermati prima della movimentazione di una mossa ulteriore. Il denominatore include i trasferimenti delle mosse multioperazione rifiutate dal preflight. Il tempo medio di pianificazione delle mosse riuscite è 1,54 s e la mediana 1,48 s sul PC di prova. I tempi variano con il carico. Il replay degli arresti in questa esecuzione ha riportato continuità articolare in 19 casi e assenza di una soluzione cinematica in uno. Gli arrocchi mirati, l'en passant e le promozioni con cattura sono stati tentati e fermati nel preflight. Le prove archiviano PGN, FEN, posa, inventario e motivo.

```powershell
.\.venv\Scripts\python -m scripts.verify_robotics --configuration OVERHEAD --height 575 --games 20 --max-plies 12 --out .local/overhead-games
.\.venv\Scripts\python -m pytest -m overhead
```

[Dati della campagna](../../reports/overhead-043-campaign.json.gz) · [Compatibilità Overhead](OVERHEAD_HARDWARE_COMPATIBILITY.md)

Il raccordo fra caselle supera tre regressioni mirate in 206,09 s e una prova separata della mossa legale e1e2 in 50,73 s. La suite da 287 casi si chiude con 286 successi e un timeout del configuratore web durante l'analisi strutturale. [Prove sulla tavola](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_contact_columns.json)

La verifica nativa del modello e del ciclo locale Qt/web supera tre test in 4,68 s. Il test HTTP legge lo stato mentre il lavoro è trattenuto in modo controllato, poi verifica il rapporto con giunti rigidi e momenti unitari. Avviata una suite nativa da 294 casi.

Il filtro dei supporti con il pezzo in presa supera tre test mirati in 19,23 s. La prova separata del recupero da C5 con vassoio vuoto passa in 39,91 s. Il piano finale arriva sopra d4 a 175 mm e mantiene le azioni originali di presa e rilascio. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La distinta geometrica supera tre test in 23,72 s, inclusi la rotazione su piatto rettangolare, gli export STEP, STL e 3MF del riferimento e il portale. Il confronto delle sette distinte verifica 209 righe tra CSV, JSON e raggruppamento per stampante. [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md)

La suite nativa del configuratore strutturale e dei trasferimenti sulla tavola termina con **294 test passati**, senza errori o casi saltati, in 738,02 s. Passa anche la prova HTTP del configuratore condiviso con Qt. Avviata una suite distinta da 296 casi dopo gli aggiornamenti di C5 e delle distinte di produzione.

Il comando mirato supera due test in 4,01 s. La verifica della scena confronta l'inventario inviato al pianificatore dalla campagna completa e dal comando per una sola direzione. I quattro casi eseguiti con il comando completano il recupero da C5 per la donna e da C0 per cavallo, alfiere e torre, con vassoio vuoto e partenza dal parcheggio. [Dati e riproduzione](OVERHEAD_HEIGHT_OPTIMIZATION.md)

I raccordi più corti superano cinque regressioni in 150,53 s. Le prove coprono cattura ordinaria, en passant, arrocco corto, recupero da C5 e trasferimento sulla tavola affollata. Nei due confronti numerici integrati rimangono identiche le azioni di presa e rilascio, l'inventario finale e la quota di arrivo. [Pianificazione](OVERHEAD_MOTION_PLANNING.md)

La suite nativa del recupero C5 e delle distinte passa **296 test** in 889,77 s, senza errori o casi saltati. I due test mirati della campagna per direzione passano in 1,71 s. La verifica con il pianificatore reale riprende il checkpoint del deposito dell'alfiere in C0 e restituisce lo stesso rapporto. Avviata una suite distinta da 298 casi. [Verifica dei vassoi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Quattro test nativi passano in 8,81 s per la configurazione Desktop e web. I due nuovi casi osservano lo stato del pannello durante analisi strutturale ed export STL ritardati in modo controllato, quindi verificano il risultato e i parametri di esportazione.

La ricerca del raccordo a partire dalla destinazione supera cinque regressioni in 120,78 s. I casi includono cattura ordinaria, en passant, deposito del catturato e trasferimenti in C0 e C8. [Risultati C8](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La suite nativa del salvataggio per direzione e dei raccordi più corti passa **298 test** in 1.009,22 s, senza errori o casi saltati.

Il comando standard completa due promozioni senza cattura nelle regressioni, con **2 test passati in 166,77 s**. Nella prova separata g7f8q completa anche la cattura e la promozione, con tre trasferimenti. In tutte le prove rimangono le 32 identità originali. La suite Windows aggiornata supera **302 test** in 1.057,34 s, senza errori o casi saltati. Include Desktop, Visione, robotica e configuratore Overhead. [Dati delle promozioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/promotion_contact_columns.json)

Due prove aggiuntive tramite il comando di partita completano g2g1q in 158,56 s e g7g8n in 147,22 s, con quattro azioni di presa e rilascio ciascuna e 32 identità finali. I tempi riguardano il preflight e il rigioco sul PC con altre campagne in corso. [Azioni e inventari](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/promotion_contact_columns.json)

Lib3MF 2.5.0 importa in modalità rigorosa 217 file 3MF senza avvisi. Sono verificati anche 209 componenti delle sette distinte con il controllo dimensionale e il reimport STEP dello script. La regressione nativa degli export CAD passa in 27,83 s. [Guida e risultati](OVERHEAD_PRINTING_GUIDE.md)

Il filtro delle capsule supera 21 regressioni native in 11,61 s, incluso il contatto attorno alla soglia e i profili Overhead e Desktop. La suite Windows supera 303 test in 1.141,47 s, senza errori o casi saltati. [Confronto delle pose](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/capsule_collision_filter_benchmark.json)

Il raccordo a partire dalla posa di presa del re supera tre test nativi in 88,81 s, inclusi c1–h8 con vicini sintetici e una mossa legale del re avviata dalla sessione.

L'estensione del raccordo a tutti i tipi di pezzo supera cinque test mirati in 163,29 s. Includono c1–h8 per il re, a6–h1 per pedone e cavallo, trasferimento fra caselle affollate e mossa legale del re. La suite Windows del raccordo per le caselle supera 306 test in 1.017,77 s, senza errori o casi saltati.

Con il profilo predefinito, il controllo affollato delle 64 caselle verifica 384 prese statiche e 320 trasferimenti completi. Sono salvati due gruppi separati di checkpoint. [Dati per casella](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_matrix_progress.json)

La campagna separata del re verifica 64/64 origini con presa a 58 mm e transito a 250 mm. La torre completa 180/180 direzioni in un'unica matrice. [Quote e depositi](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Due test del comando di campagna passano in 1,95 s. Verificano che tutte le caselle ricevano lo stesso profilo, che il rigioco riusi i risultati compatibili e che la combinazione 58/240 mm venga rifiutata.

Tre regressioni native passano in 111,59 s dopo la modifica ai recuperi a vassoio vuoto. Comprendono torre in C14, alfiere in C10 e il recupero della donna C5 alla quota verificata di 175 mm. La suite Windows dei recuperi a vassoio vuoto supera 309 test in 901,49 s, senza errori o casi saltati.

Quattro test mirati passano in 183,51 s con la ricerca centrata applicata alla pinza vuota. Coprono cavallo in C14 con 29 altri pezzi, torre da C14 vuoto, alfiere da C10 vuoto e il recupero a 175 mm della donna da C5.


## Partite sintetiche sul profilo CAD stampato

Il comando della campagna accetta con `--profile` il JSON del profilo robotico. Il file conserva struttura CAD, vassoi, quote e configurazione. Il comando usa la configurazione dichiarata dal profilo e interrompe la preparazione se viene richiesta esplicitamente una configurazione diversa. Passano due test in 8,84 s, incluso il replay di un archivio interrotto. Il profilo seguente è quello sperimentale usato per la campagna con presa del re a 58 mm.

```powershell
.\.venv\Scripts\python -m scripts.verify_robotics --profile hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_motion_profile_58_250.json --planning-timeout 35 --games 2 --max-plies 6 --workers 2 --out .local/stepped-stockfish-games
```

La campagna con presa sperimentale del re a 58 mm e transito a 250 mm supera 384/384 trasferimenti affollati. Tutti e sei i tipi completano il caso previsto da ciascuna delle 64 caselle. [Dati e impronta](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_matrix_progress.json)

La suite Windows supera 311 test in 646,51 s senza errori o casi saltati. Comprende il recupero del cavallo a vassoio occupato e la campagna con profilo CAD salvato.

Su Windows, Stockfish locale completa 12 semimosse nelle due simulazioni e il pianificatore conserva tutte le 32 identità. Il secondo scenario include l'arrocco e8g8. L'esecuzione isolata si fermava prima della risposta del motore. Un avvio autorizzato nel processo locale ha ripristinato il flusso. Il limite di preflight e il registro per semimossa permettono di diagnosticare le interruzioni mantenendo la posizione confermata. Tre test mirati passano in 2,83 s. [Risultati delle due partite](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_games_opening_campaign.json)

Dieci scenari Stockfish sul profilo CAD completano 39 semimosse per 47 trasferimenti. Tre raggiungono il limite di otto semimosse e quello di promozione con cattura termina la partita. Passano l'en passant e i due arrocchi corti nello scenario italiano. Tre arrocchi lunghi e la cattura d5c4 superano il budget di 60 s. Due mosse del re si arrestano nel preflight. In tutti e sei gli arresti sono preservati FEN, inventario e posa confermati. [Rapporto delle dieci partite](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_games_extended_campaign.json)

Ripetuti due arresti a partire dalla posa esatta salvata. Nel caso siciliano il pianificatore conclude la ricerca in 53,26 s e rifiuta l'arrocco lungo. La prova a quota di accesso rialzata resta senza colonna verificata. La cattura d5c4 conserva il punto di partenza e viene interrotta dopo 150 s. Questi esiti sono verifiche di simulazione, con geometrie e carichi sintetici.

La suite Windows aggiornata termina con **312 test superati** in 474,10 s, senza errori o casi saltati. Comprende la cancellazione della pianificazione con posizione e inventario preservati.

Risolti due dei sei arresti salvati. Il comando di campagna riproduce e8c8 con vassoi occupati e conserva le 32 identità. Il test della sessione riproduce d5c4 dalla posa e dall'inventario registrati e completa i due trasferimenti. Passano cinque regressioni mirate in 131,79 s. La suite Windows al commit `b695b16` supera **314 test** in 750,64 s, senza errori, fallimenti o casi saltati. [Prove nei due scenari](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/occupied_game_recoveries.json)

I rigioghi di h8g7 e h8h7, avviati con FEN, inventario e posa registrati, verificano colonne verticali su entrambe le caselle alle quote campionate fra 145 e 185 mm. A partire da 204,91 mm, quota minima richiesta dal criterio globale dell'inventario nei due scenari, le ricerche non trovano una colonna di arrivo. I prototipi con un corridoio locale, compreso quello con pose intermedie calcolate tramite cinematica inversa, non completano il raccordo. Questa serie di prove precede il recupero dei quattro scenari. [Dati delle prove nei finali](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/king_endgame_column_search.json)

La regressione successiva supera **7 test** in 111,78 s. Comprende le due mosse del re nei finali, i due arrocchi lunghi del Bianco, l'arrocco lungo del Nero, la cattura d5c4 e un controllo della quota di transito con pezzi vicini e lontani. I quattro rigioghi ripartono dalla posa articolare registrata e verificano l'inventario iniziale, le identità spostate e i pezzi rimasti nelle sedi originarie. Negli arrocchi il simulatore conferma la mossa solo dopo entrambi i trasferimenti. [Risultati del recupero](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_games_replayed_corridors.json)

Il comando di campagna ha rigiocato dall'inizio le scelte registrate nei dieci scenari, comprese le mosse su cui le sequenze si erano interrotte. Esito **45 semimosse, 57 trasferimenti, zero arresti**, con 32 identità originali conservate in ciascuno scenario. Il tempo di preflight più alto durante questa esecuzione è 40,80 s per d5c4. Le sequenze hanno lunghezza massima di otto semimosse e coprono esattamente il prefisso registrato. [Mosse, esiti e inventari finali](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_games_replayed_corridors.json)

Con il limite aumentato a 16 semimosse, due nuovi arresti hanno evidenziato che il recupero articolare non era provato se l'errore iniziale avveniva durante la salita o durante il transito libero prima della presa. Sono stati corretti f1c4 nello scenario iniziale e c6d4 nell'Italiana. I **2 test dalla posa salvata** passano in 47,04 s e verificano l'identità di alfiere e cavallo e l'intero inventario. Passano anche **46 test mirati** su percorsi alternativi, moto e affidabilità robotica in 14,50 s. [Posizioni e pose di regressione](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_board_transit_cases.json)

Il rigioco esatto delle due sequenze originali, dall'inizio fino alle mosse recuperate, completa **17 semimosse e 19 trasferimenti senza arresti**. Entrambe le partite conservano le 32 identità originali. [Sequenze riprodotte e inventari finali](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_board_transit_cases.json)

La suite Windows nativa del commit `482381e` termina con **319 test superati** in 812,32 s, senza errori, fallimenti o casi saltati. Nel primo ampliamento a 16 semimosse, la campagna ha eseguito 81 semimosse e 100 trasferimenti distribuiti su dieci scenari, con cinque arresti. Le regressioni da posa salvata confermano il recupero dei quattro trasferimenti singoli f1c4, c6d4, a8a1 e d6d7. Il rigioco dalla posa salvata conferma anche la cattura d1d8 dopo la correzione dei waypoint coincidenti. Nella ripetizione con nuove scelte di Stockfish, lo scenario iniziale raggiunge 16 semimosse e l'Italiana incontra un ulteriore arresto a 120 s su a8a2 dopo 15 semimosse. Il deposito C11 ha consentito una traiettoria completa per a8a2 in una prova mirata del pianificatore. Il recupero entro il budget è stato verificato dall'ultimo stato confermato nella prova riportata di seguito. [Catture registrate](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_capture_cases.json)

Con la scelta anticipata dei depositi, la sessione standard completa a8a2 da posa salvata con **81,19 s di pianificazione** entro il limite di 120 s. Il deposito scelto è C11 e restano tutte le 32 identità originali. Nel rigioco delle tre catture consecutive passano a5b4 in 62,47 s, a3b4 in 30,96 s e a8a2 in 91,90 s. Superati anche 24 test mirati sulla sessione, l'affidabilità e le alternative di traiettoria. [Scene salvate e misure](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_capture_cases.json)

Il rigioco dell'intera Italiana registrata al commit `897822c` termina in **16 semimosse e 21 trasferimenti senza arresti**. a5b4 richiede 30,78 s, a3b4 10,32 s e a8a2 46,78 s. Tutte le 32 identità originali sono presenti nell'inventario finale. La regressione mirata delle tre catture da posa salvata supera 3 test. Passano anche 3 test sulla continuità dei checkpoint delle matrici. [Rigioco dell'Italiana](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_capture_cases.json)

La ripetizione concorrente dei dieci scenari ha fatto emergere un nuovo esaurimento del limite su `c6d4`, con FEN, inventario, TCP e giunti identici alla scena registrata. Dopo aver anticipato la ricerca articolare quando l'avvicinamento libero fallisce prima della presa, il rigioco dall'inizio completa di nuovo le sei semimosse dell'Italiana breve. Il preflight di `c6d4` impiega **9,03 s** e l'inventario finale conserva 32 identità originali. Passano tutti e quattro i test da posa salvata. [Scena e rigioco](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_board_transit_cases.json)

La matrice diretta sul profilo sperimentale completa **108 trasferimenti su 108** per 18 coppie ordinate con destinazioni b2 e g7. Le prese statiche sono verificate per tutti i sei tipi in ciascuna coppia. I risultati coincidono con i 18 checkpoint della stessa impronta. La classe gialla conserva l'indicazione di margini articolari statici ridotti. [Matrice diretta](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/directed_board_pair_matrix.json)

La suite Windows nativa avviata sul commit `4b7385d` termina con **324 test superati** in 1834,07 s, senza errori, fallimenti o casi saltati. La suite successiva sul commit `abd250b` supera **326 test** in 681,83 s, senza errori, fallimenti o casi saltati.

Il rigioco dei dieci prefissi registrati al commit `1916147` completa 85 semimosse e 105 trasferimenti. Nove scenari raggiungono il termine registrato. L'Italiana esaurisce 120 s su c6d4. Ripetendo dall'inizio quel solo prefisso al commit `d730ed7`, la sesta semimossa supera il preflight in 9,03 s. Le due verifiche coprono insieme **86 semimosse e 106 trasferimenti**, con 32 identità originali conservate in ciascuno dei dieci prefissi completati. [Esiti per scenario e revisioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_replay_summary.json)

Una prova mirata supplementare parte dal parcheggio a (250, 100, 250) mm e completa **12/12 trasferimenti** sui collegamenti d4 → b2 e h8 → g7. Per entrambe le coppie, i cinque tipi diversi dal re passano al primo percorso. Il re usa un'alternativa per entrambe. Il preflight usa la stessa geometria sintetica e cinque alternative di pianificazione. [Esiti dalla posa di parcheggio](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/directed_board_pair_matrix.json)

Il comando di matrice riproduce la prova dal parcheggio su 18 coppie ordinate. Completa 108 trasferimenti, con 68 alternative utilizzate e un'unica impronta nei checkpoint. I tre test mirati verificano il riuso e la separazione dei checkpoint. [Matrice dal parcheggio](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/parking_board_pair_matrix.json)

Nel rigioco su una sola revisione, `c6d4` passa in 4,75 s. `e4c5` esaurisce 120 s nella ricerca anticipata a colonne, mentre il percorso esistente con aggiramento dell'asse supera il preflight in 24,24 s dalla stessa posa. Nel Gambetto di Donna la posa risultante da una traiettoria alternativa di g1f3 impedisce l'arrocco successivo. La correzione dà precedenza ai percorsi cartesiani brevi già disponibili e conserva l'aggiramento ordinario nei passaggi sotto l'asse. [Scena e prova di e4c5](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_board_transit_cases.json)

La nuova precedenza è verificata con cinque test da posa salvata. Nel rigioco dall'inizio lo scenario iniziale completa il prefisso di 11 semimosse con `e4c5` in 21,11 s. Il Gambetto di Donna completa tutte le 16 semimosse, con l'arrocco `e8g8` in 13,46 s. I due rigioghi sommano 32 trasferimenti, senza arresti, e conservano tutte le 32 identità in ciascuno scenario. [Esiti del rigioco](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_board_transit_cases.json)

I dieci prefissi registrati sono stati poi rigiocati sul solo commit `5d6c48e`. La prova completa **86 semimosse e 106 trasferimenti senza arresti**. Tutti gli inventari finali contengono le 32 identità originali. Il preflight di durata maggiore è quello di `a8a1`, con 58,09 s rispetto al limite di 120 s. [Rigioco sulla singola revisione](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/extended16_replay_summary.json)

Lo studio a H 567,5 mm ricalcola il modello per quattro scostamenti noti di ±5 mm lungo X o Y. Le prese statiche sono verificate per ogni tipo sulle 64 caselle in tutte e quattro le configurazioni. Da d4 e h8 verso b2 e g7 il planner completa **96/96 trasferimenti dal parcheggio**. I risultati dinamici coincidono con i checkpoint della rispettiva configurazione. Il margine statico minimo resta circa 1,85°. [Dati di sensibilità](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/parking_mount_offset_sensitivity.json)

La suite Windows nativa del commit `5d6c48e` termina con **327 test superati** in 629,72 s, senza errori, fallimenti o casi saltati. I due nuovi test di disposizione verificano, per il nervato e il telaio con vassoi a due quote, rigenerazione dei JSON, quantità, stampante, materiale, rotazione, altezza utile, margini e assenza di sovrapposizioni. Passano anche i tre test sulle matrici e sui checkpoint.

Un controllo indipendente delle sezioni degli ingombri STL dimostra un limite inferiore di otto piatti sulla Voron, uno in più del solo limite per area. Le altre macchine raggiungono il limite per area. La disposizione da 13 piatti è quindi minima nel modello con assegnazioni, materiali, rotazioni e distanze fissati. [Dati e calcolo](../../hardware/overhead/full_3d_printed/reports/geometric_plate_minimum.json)

Lib3MF 2.5.0 in modalità rigorosa apre i **26 piatti 3MF** delle due varianti. Sono state verificate tutte le **244 copie** attraverso identità, coordinate del volume importato, millimetri, orientamento delle mesh e compatibilità con margini e separazione del layout. [Rapporto per piatto](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_strict_validation.json)

OrcaSlicer 2.5.2 Windows portatile ha rifiutato il primo piatto con namespace XML prefissato. L'export usa ora il namespace Core predefinito. In modalità `--inspect-mesh --arrange 0`, OrcaSlicer importa tutti i 26 piatti e conserva le 244 copie, i loro ingombri e il numero di triangoli. Lib3MF 2.5.0 conferma anche identità, coordinate e mesh orientate per tutti gli export rigenerati. [Prova OrcaSlicer](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_orca_validation.json)

La suite nativa Windows avviata sul commit `5d4e985` termina con **329 test superati** in 2.068,57 s. L'XML registra zero errori, fallimenti o casi saltati. Sull'export aggiornato passano anche i quattro test mirati di layout e rigenerazione dei piatti in 6,22 s.

Bambu Studio 2.9.2.62 mantiene geometria e posizione di 30 copie totali nei due piatti A1 Mini dopo l'importazione e la riesportazione. In slicing offline OrcaSlicer 2.5.2 calcola 22 piatti con i preset originali e quattro K2 con una correzione esplicita nella sola prova diagnostica. Ciascuna delle 244 copie è presente nelle anteprime del primo strato. Sei piatti emettono un avviso sulla temperatura del piano. Il tentativo K2 con Creality Print si ferma alla validazione dell'associazione fra filamento e ugello. [Risultati per piatto](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_nominal_slicing.json)

Il nuovo studio di rigidezza delle giunzioni conserva le sedi CAD e verifica equilibrio delle reazioni, limite rigido, flessione, torsione e modi propri. Passano tre test mirati e quattro test nativi sul configuratore Qt e web. [Analisi e risultati](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Nel configuratore Windows passano quattro test Qt e web, compresa la lettura del riepilogo dei manicotti con interfaccia attiva e il download del rapporto JSON nel browser locale. La prova copre anche il caso con la staffa centrata su un manicotto e la separazione del rapporto dalla modalità Desktop. Passano tre test mirati sul modello strutturale. [Guida e risultati](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Il punto di carico FEM coincide in pianta con l'origine configurata del robot virtuale. La prova confronta anche la traslazione e la rotazione con il caso equivalente di forza e coppia applicate sulla traversa, verifica la simmetria dei modi propri per scostamenti opposti e controlla i residui delle reazioni su 54 calcoli sintetici. Il test web verifica il valore trasmesso dal modulo fino al rapporto scaricato. [Analisi dello scostamento](OVERHEAD_STRUCTURAL_ANALYSIS.md)

Cinque test nativi Windows verificano il configuratore Qt e web, compresi i campi nominati. È verificata la precedenza dei campi sul JSON con virgola decimale, il rifiuto di uno scostamento oltre il limite, il mantenimento della bozza web durante il calcolo e la separazione fra analisi e profilo attivo.

Tre test mirati verificano il rigioco con errore della base e la regressione delle matrici. Il rigioco controlla il contatto nominale, uno scostamento diagonale di circa 1,41 mm e uno scostamento di 5 mm con gli stessi giunti comandati. La tolleranza del profilo è verificata nel riferimento della scacchiera. [Metodo](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La suite nativa Windows avviata sul commit `a3203ee` con un thread OpenBLAS supera **333 test** in 1.225,31 s. Il JUnit registra zero errori, fallimenti e casi saltati. Le integrazioni successive dei campi Qt e web e dello strumento di rigioco sono verificate dalle prove mirate riportate sopra.

La campagna a giunti fissi copre 408 rigioghi e 257.499 pose. I 96 scostamenti da 5 mm portano entrambi i contatti fuori soglia. I 312 casi rimanenti rientrano nella soglia numerica. Nessun campione ha segnalato una collisione nel modello condizionale a presa e deposito ideali. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Due test mirati verificano il rigioco traslato e confrontano lo spostamento da imbardata con la trasformazione Overhead per tutte le 94 postazioni. Il rapporto calcola 25 combinazioni di imbardata e traslazione per la posizione del contatto. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Quattro test mirati coprono la trasformazione composta, la tolleranza cartesiana e la regressione delle matrici. La campagna a giunti fissi con imbardata completa 208 rigioghi e controlla 332.571 pose. Nei depositi pieni, 32 casi presentano collisione campionata pur rientrando nella tolleranza numerica ai contatti. [Risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Per l’imbardata configurabile passano otto test mirati sulla geometria stampata e 18 test di Qt, web, Overhead e cinematica. I test verificano migrazione dei profili esistenti, round-trip e propagazione del valore dal configuratore alla cinematica.

Creality Print 7.3.3.6461 conclude il calcolo offline dei quattro layout K2 tramite STL. Il controllo verifica ingombri di ciascun solido e numero di triangoli. Gli SHA-256 comprovano che il comando di conversione rigenera i file usati nello slicer. Tre test mirati superati. [Esiti](../../hardware/overhead/full_3d_printed/reports/creality_k2_grouped_stl_validation.json)

I quattro STL raggruppati per la K2 sono ora distribuiti nelle due varianti. Il test rigenera ciascun file dal 3MF, confronta i byte con il file distribuito e verifica gli ingombri delle copie e i conteggi dei triangoli. [Guida e riscontri](OVERHEAD_PRINTING_GUIDE.md)

I 72 casi falliti del rigioco a giunti fissi sono stati ripianificati con la trasformazione nota nel modello. La verifica indipendente conferma l'identità di ogni caso rispetto al rapporto precedente e l'esito dei 144 contatti. Tutti i 72 percorsi ripianificati superano il controllo geometrico su 180.669 pose. [Rapporto](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Quattro test strutturali verificano l'orientamento delle molle, la corrispondenza con il modello isotropo a molle uguali e il bilancio delle reazioni. Passano anche cinque test Windows in Qt e sul web locale. I due rapporti FEM confrontano nove combinazioni per struttura con due discretizzazioni. [Rapporti](OVERHEAD_STRUCTURAL_ANALYSIS.md)

La suite Windows avviata sul commit `32d0656` con un thread OpenBLAS supera **337 test**, con zero errori, fallimenti o casi saltati. Il calcolo direzionale successivo è coperto dai test mirati. [Stato delle verifiche](OVERHEAD_COMPLETION_AUDIT.md)

Tredici test Windows mirati superati per manicotti, telaio e importazione CSV. Il primo avvio aveva incontrato un errore nella cartella temporanea predefinita di pytest. La ripetizione con `--basetemp .local/pytest-joint-measurements` ha completato il gruppo. Riprodotte anche tutte le 36 risposte del confronto direzionale dai due rapporti precedenti. Il nuovo risultato da CSV usa esclusivamente dati sintetici con pendenze note. [Dati e metodo](OVERHEAD_STRUCTURAL_ANALYSIS.md#importare-le-misure-dei-provini)

Due test mirati superati per gli errori di contatto dovuti a inclinazione, quota e imbardata. Il nuovo limite è confrontato con una rotazione indipendente su 360 direzioni e due segni di spostamento verticale. La campagna usa le quote di presa del profilo simulato. [Analisi](OVERHEAD_HEIGHT_OPTIMIZATION.md#errore-di-quota-e-inclinazione-della-base)

Il rigioco con quota e inclinazione ignote completa 560 casi su 16 percorsi. I 16 controlli nominali replicano conteggi e assenza di collisioni della precedente campagna sull'imbardata. I 1.120 errori misurati ai contatti rientrano nei limiti del calcolo statico per le rispettive perturbazioni. Passano 17 test mirati di cinematica e 18 di configurazione Qt/web, Desktop e Overhead su Windows. Il test locale Qt/web ha richiesto la ripetizione fuori dal sandbox a causa dell'accesso negato al proxy di monitoraggio della sessione. [Campagna](OVERHEAD_HEIGHT_OPTIMIZATION.md#rigioco-a-comandi-articolari-invariati-con-quota-e-inclinazione-ignote)

Dopo l'introduzione della correzione nota passano 18 test mirati di cinematica e 18 verifiche Windows di configurazione, Qt e web locale. I 32 casi pilota sono stati ricondotti a chiave, trasformazione e collisione del rapporto precedente. Il rigioco indipendente verifica 16 recuperi con solo errore verticale e 30.719 pose libere. Tutti i 16 casi pilota inclinati restano bloccati. [Limiti e risultati](OVERHEAD_HEIGHT_OPTIMIZATION.md#ripianificazione-con-quota-e-inclinazione-note)

La regressione nativa Windows avviata sulla revisione del rigioco con base ignota, poi salvata in `ec231fe`, supera **345 test** in 682,10 s. Il risultato JUnit registra zero errori, fallimenti e casi saltati. I cambi successivi sulla correzione nota e sulla quota di presa sono verificati separatamente.

La suite nativa Windows sulla revisione con il primo rialzo di presa supera **347 test** in 1.217,89 s, con zero errori, fallimenti e casi saltati. La revisione successiva della finestra angolare supera 19 test mirati di cinematica e profilo. [Compensazione sperimentale](OVERHEAD_HEIGHT_OPTIMIZATION.md#compensazione-sperimentale-della-quota-di-presa)

Passano 18 test Windows di configurazione Qt e web locale, profilo e cinematica con la scheda Base virtuale. Le prove inviano valori con virgola decimale, verificano il profilo applicato e il mantenimento della correzione attraverso l'editor hardware. Il web locale respinge un rialzo superiore alla tolleranza conservando il profilo attivo. [Configuratori](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

Le sei verifiche Windows di configurazione e lettura del profilo passano anche con i nuovi campi Stampa. I test applicano valori personalizzati su K2 in Qt e Voron sul web locale, verificano il profilo effettivo e controllano il ripristino dei valori da preset. [Compatibilità stampanti](OVERHEAD_PRINTER_COMPATIBILITY.md)

Quattro test verificano il layout e la rigenerazione dei CSV per copia. Il controllo collega 244 copie ai 26 piatti analizzati tramite hash del 3MF, identificatore dell'oggetto e distinta. [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md#distinta-dei-parametri-nominali-per-copia)

Le tavole delle sette configurazioni sono state rigenerate dai parametri versionati. Il test confronta entrambe le immagini con gli SVG distribuiti e verifica che moduli, nodi, controventi e spessori dei tratti rientrino nell'inquadratura dello schema esploso. [Manuale illustrato](OVERHEAD_ASSEMBLY_GUIDE.md#lettura-dellassieme-nervato-con-vassoi-a-due-quote)

Dieci test mirati superati per il telaio, i manicotti e l'ingestione CSV. Il nuovo test confronta le azioni terminali con la soluzione analitica di una mensola e verifica che la richiesta dei picchi lasci invariati i risultati globali. I rapporti usano tre scenari di giunzione e quattro carichi per ciascuna di due discretizzazioni e due strutture. [Verifica FEM](OVERHEAD_STRUCTURAL_ANALYSIS.md#azioni-interne-e-sezioni-da-verificare)

Dieci test Windows superati per i configuratori, il FEM e i manicotti. Le prove Qt e HTTP verificano il picco di flessione nel riepilogo e le azioni nel JSON. Il test HTTP copre anche il caso in cui la staffa coincide con un manicotto e il riepilogo usa le rotazioni continue. [Guida del configuratore](OVERHEAD_STRUCTURAL_ANALYSIS.md#risultati-nel-configuratore)

Undici test mirati superati sul gruppo strutturale dopo l'aggiunta del peso STEP. Il nuovo test verifica la conservazione di forza e momento durante la proiezione eccentrica, anche in un modello con rotazioni indipendenti ai manicotti. Nei due rapporti STEP, il confronto indipendente con massa e baricentro CAD conferma i carichi, i momenti e l'equilibrio delle reazioni. [Risultati](OVERHEAD_STRUCTURAL_ANALYSIS.md#peso-proprio-dai-solidi-step)

Dodici test strutturali mirati superati dopo l'estensione alle frequenze con masse CAD. Il nuovo test confronta le frequenze con una soluzione analitica a masse puntiformi e gradi privi di massa. Il confronto dei rapporti prima e dopo l'estensione conferma frecce, carichi e reazioni statiche. [Frequenze](OVERHEAD_STRUCTURAL_ANALYSIS.md#frequenze-con-masse-cad)

Quattordici test strutturali mirati superati per la proiezione dei baricentri e le molle direzionali. I quattro rapporti contengono nove coppie di rigidezza per telaio e 90 calcoli complessivi su più discretizzazioni. Il ricontrollo degli hash identifica gli STEP usati. Nel reticolare il confronto sulle griglie da 16 e 24 suddivisioni conferma le frequenze della griglia da otto entro lo 0,0047%. [Confronto](OVERHEAD_STRUCTURAL_ANALYSIS.md#massa-step-e-manicotti-cedevoli)

Passano 31 prove mirate di vista 3D, visione avanzata, cinematica e Overhead dopo l'allineamento della mesh calibrata. I nuovi controlli confrontano tutti i vertici del braccio, la posizione di presa e l'asse del pezzo trattenuto. Il confronto della telecamera virtuale produce gli stessi pixel della scacchiera a braccio nascosto e rileva l'inclinazione del robot quando viene visualizzato. [Configurazione](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

La regressione Windows avviata sulla revisione `5b792e5` dei configuratori supera **347 test** in 2.418,48 s con zero errori, fallimenti e casi saltati nel JUnit. Le revisioni successive hanno verifiche mirate separate.

Venticinque test mirati passano dopo l'allineamento delle sei piastre dei vassoi. La prova verifica sia i vertici della vista 3D portatile sia le superfici proiettate dalla telecamera virtuale. Le 20 sedi delle piastre interne e intermedie sono visualizzate sulla faccia superiore a 77 mm, le dieci esterne a 87 mm. [Geometria](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

La suite Windows della revisione `eeeeace` supera **358 test** in 1.161,91 s. Il risultato JUnit registra zero errori, fallimenti e casi saltati. La suite contiene i test comuni, Desktop, Visione, Overhead, configuratori, viste virtuali e analisi strutturali.

La verifica estesa della revisione cinematica `9e265e9` recupera tutti i 373 arresti del rigioco originario. Il confronto verifica la corrispondenza uno a uno dei casi e controlla 746 contatti e 767.282 pose. [Campagna estesa](OVERHEAD_HEIGHT_OPTIMIZATION.md#esito-della-campagna-estesa-di-ripianificazione)

Sette test Windows superati sulle sezioni nette e sui provini di giunzione. Il nuovo controllo confronta area, inerzie e moduli resistenti con una sezione cava rettangolare calcolata per via analitica e rilegge gli STEP del candidato a due quote. [Sezioni nette](OVERHEAD_STRUCTURAL_ANALYSIS.md#sezioni-nette-presso-le-aperture-delle-chiavette)

Due test mirati della campagna depositi passano su Windows. La matrice aggiuntiva della donna conclude 48/48 trasferimenti. Copertura, direzioni, destinazioni e checkpoint sono stati ricontrollati per tutti i casi. [Rapporto](OVERHEAD_HEIGHT_OPTIMIZATION.md#depositi-estremi-da-a1-e-h8)

Quattro test Windows verificano i limiti di posizione con imbardata e inclinazione separate e con errori simultanei. Il campionamento è stato confrontato con trasformazioni rigide indipendenti. Due generazioni del rapporto hanno lo stesso hash SHA-256. [Rapporto](OVERHEAD_HEIGHT_OPTIMIZATION.md#imbardata-inclinazione-e-traslazioni-simultanee)

Ricontrollati i 64 risultati dei quattro tipi aggiuntivi con depositi pieni, comprese copertura, direzioni, posizioni finali e impronte degli otto gruppi di checkpoint. Tutti i percorsi si concludono in simulazione. [Matrice](OVERHEAD_HEIGHT_OPTIMIZATION.md#depositi-estremi-da-a1-e-h8)

Sei test mirati Windows superati sui controlli di quota, inclinazione, imbardata e rigioco composto. La regressione calcola la trasformazione dei punti di presa e dell'asse della pinza con una rotazione indipendente. I 272 risultati della campagna concordano con i checkpoint. [Rapporto](OVERHEAD_HEIGHT_OPTIMIZATION.md#rigioco-a-comandi-invariati-con-errori-simultanei)

Quattro test Windows superati per la ripianificazione composta e l'applicazione unitaria del profilo nei configuratori Qt e web. I 32 risultati del pilota corrispondono ai casi originali e ai rispettivi checkpoint. [Pilota](OVERHEAD_HEIGHT_OPTIMIZATION.md#ripianificazione-pilota-con-errori-simultanei-noti)

Quattro test strutturali mirati superati. Il modello del manicotto senza aperture riproduce la trazione uniforme e il controllo del manicotto forato confronta volume STEP, volume della fascia e reazioni. [Analisi](OVERHEAD_STRUCTURAL_ANALYSIS.md#distribuzione-locale-della-tensione-nel-manicotto)

Cinque test strutturali mirati superati. Il test ortotropo controlla la reciprocità, i tre moduli di trazione e gli spostamenti di due manicotti integri rispetto alla soluzione analitica. [Scenari](OVERHEAD_STRUCTURAL_ANALYSIS.md#sensibilità-alla-direzione-degli-strati-del-manicotto)
