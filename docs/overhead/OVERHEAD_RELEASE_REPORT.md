# RoboChess Overhead stampato

## Configurazione distribuita

Il modello nervato a quattro montanti è il candidato sperimentale distribuito. È più leggero dell'11,2% rispetto al riferimento. È disponibile con la struttura di riferimento, il portale a due montanti per confronto e provini separati per la giunzione e per il supporto webcam a tre inclinazioni. Le quote della struttura si possono rigenerare da CadQuery con i parametri del progetto. Desktop, ChessQ Lite V6 e la visione mantengono i propri profili.

È disponibile anche il nervato con fermi trasversali su tutte le 50 sedi. Pesa 15,11 kg nella stima CAD e occupa 778 × 728 × 693,5 mm. La variante rimane selezionabile separatamente nel configuratore, in attesa delle prove fisiche di sfilamento e durata. [Dettagli delle giunzioni](OVERHEAD_ASSEMBLY_GUIDE.md)

Il reticolare è esportato e selezionabile come terza architettura. A H 567,5 mm usa 16 segmenti e 20 perni oltre al telaio nervato, per 16,52 kg totali. Il modello FEM ideale è meno cedevole e la copertura cinematica provata coincide con il nervato alla stessa quota. Ho mantenuto il nervato come candidato principale per il minore ingombro, la massa di 15,02 kg e l'assenza dei giunti diagonali ancora da caratterizzare. [Dettagli del reticolare](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

La variante con piano dei vassoi rialzato di 75 mm pesa 15,40 kg e ha 12 piedistalli. Raggiunge staticamente tutte le 30 sedi della donna a vassoio vuoto. Con il recupero guidato, sei sedi superano entrambe le direzioni verso d4 nei tre stati di occupazione provati, anche dal parcheggio. Le prove composte di promozione si arrestano prima del recupero. Rimane un'opzione di confronto. [Risultati dei vassoi rialzati](OVERHEAD_HEIGHT_OPTIMIZATION.md)

La variante con piastre interne e intermedie a 75 mm e piastre esterne a 85 mm pesa 15,41 kg nella stima CAD. L'assieme sperimentale contiene sei piastre e dodici piedistalli. Il contatto statico a vassoio vuoto è verificato in 30 sedi per ognuno dei cinque tipi depositabili. Con d4 come origine e destinazione sulla tavola, il raccordo verifica 180/180 direzioni per il pedone e 179/180 per la donna. Il recupero mancante della donna da C5 è riuscito in una prova mirata successiva. Con la ricerca a partire dalla destinazione, tutte le 180 direzioni della donna nei 30 depositi e le 12 in C8/C23 per ciascuno fra cavallo, alfiere e torre sono verificate. Il comando standard completa cinque promozioni nelle posizioni di prova, con una cattura, una promozione del Nero e una promozione a cavallo. [CAD e risultati](../../hardware/overhead/full_3d_printed/README.md)

| Parametro | Candidato nervato |
|---|---:|
| Altezza del piano di montaggio dalla superficie di gioco | 567,5 mm |
| Ingombro esterno L × P × H | 768 × 728 × 684,5 mm |
| Moduli, manicotti, nodi e chiavette | 25, 14, 6 e 46 |
| Totale di pezzi d'assieme | 116 |
| Massa CAD in scenario ASA | 15,02 kg |
| Materiale con extra ipotetico del 12% | 16,82 kg |
| Costo materiale a 25 €/kg | circa 421 € |
| Tempo macchina ed energia stimati | circa 602 ore e 84 kWh |
| Piatti geometrici Voron 350, Creality K2, Flashforge AD5X, Bambu Lab A1 Mini | 9, 2, 2, 1 |

L'ASA è il candidato per i provini per il compromesso documentato fra rigidezza e condizioni d'esercizio. L'effettiva compatibilità termica e la rigidezza delle giunzioni dipendono dalla stampante, dal filamento, dall'orientamento e dal processo. La distinta associa ogni pezzo a una macchina candidata e registra dimensioni, quote di accoppiamento e stime. [Materiali](OVERHEAD_MATERIAL_COMPARISON.md) · [Distinta](OVERHEAD_BILL_OF_MATERIALS.md) · [Stampanti](OVERHEAD_PRINTER_COMPATIBILITY.md)

## Verifiche simulate

La campagna individua a 562,5 mm il massimo di 312 sequenze riuscite su 384 fra i finalisti, con 0,61° di margine articolare statico minimo. A 567,5 mm il candidato raggiunge 64 caselle staticamente, realizza 280 trasferimenti su 384 e ha almeno un tipo trasferibile da ognuna delle 64 caselle. Le cinque configurazioni finaliste contano zero caselle con tutti e sei i tipi riusciti e zero slot completamente bidirezionali su 30 da d4. Una prova separata ha verificato C0 nei due sensi da tutti e quattro gli angoli, con i tre stati di occupazione dei vassoi. Anche la ricerca locale su nove quote e posizioni dei vassoi ha dato 0 su 216 prove direzionali. Il portale da confronto, a 567,5 mm, ha completato 224 trasferimenti su 384 e 0 slot bidirezionali su 30 da d4, in entrambe le posizioni dei vassoi provate. Gli scenari usano sagome, quote della pinza e occupazioni rappresentative. [Cinematica](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Gli indicatori nominali della sezione nervata crescono dell'11,8% in flessione e del 12,8% in torsione. Il modello lineare a trave riduce la freccia ideale di metà luce da 0,0558 a 0,0379 mm nello scenario statico unitario con vincoli ideali. Il modello spaziale confronta portale, telaio a quattro montanti e reticolare assumendo piedi fissi e giunti rigidi. I risultati non qualificano i giunti, la staffa o i carichi dinamici. [Modelli strutturali](OVERHEAD_STRUCTURAL_ANALYSIS.md)

## File e integrazione

Il progetto si apre in **Hardware → Overhead — Struttura 100% stampata in 3D** nel programma, con controlli equivalenti nel configuratore web locale. Export, verifica degli ingombri e simulatore usano i parametri condivisi. Con CadQuery il simulatore visualizza le triangolazioni dei solidi. Senza la dipendenza opzionale usa gli inviluppi di simulazione. [Progetto CAD](../../hardware/overhead/full_3d_printed/README.md) · [Assemblaggio](OVERHEAD_ASSEMBLY_GUIDE.md) · [Test](OVERHEAD_TEST_REPORT.md)

Nel configuratore web, **Aggiorna stato** mostra l'avanzamento e le sequenze verificate, con un conteggio separato per caselle e depositi bidirezionali. Al termine di **Ottimizza altezza**, il modulo carica il profilo suggerito. **Applica al simulatore** lo attiva nella sessione condivisa con Qt.

Nel pacchetto, `cad/step`, `cad/stl`, `cad/3mf` e `assembly` sono relativi alla cartella del riferimento. Le cartelle equivalenti in `variants/nervato` contengono l'alleggerito. Le istruzioni di stampa e i profili geometrici sono sperimentali. L'archivio include un manifest SHA-256.

## Condizioni per il collaudo successivo

Restano necessari l'accertamento del montaggio invertito con il produttore, la funzione e le quote dei fissaggi reali, gli ingombri dei connettori, la caratterizzazione dei carichi con il braccio in movimento, una ritenuta indipendente, le prove di giunzione, fatica e creep e le misure della webcam effettiva. Il candidato è destinato alla simulazione e ai provini separati. Il montaggio sospeso rimane escluso. [Sicurezza](OVERHEAD_SAFETY_REPORT.md) · [Verifica del perimetro](OVERHEAD_COMPLETION_AUDIT.md)

La matrice recente con i vassoi a due quote, la presa sintetica del re a 58 mm e il transito a 250 mm completa tutti i 384 trasferimenti verso gli angoli opposti. Le altezze di presa e transito appartengono al profilo sperimentale della prova. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)

Le campagne dei depositi con i vassoi a due quote concludono 900/900 direzioni per pedone, cavallo, alfiere, torre e donna. Le prove simulano il collegamento d4 e tre occupazioni. Il rapporto associa gli esiti ai rispettivi pianificatori. [Matrici dei depositi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_matrix_progress.json)
