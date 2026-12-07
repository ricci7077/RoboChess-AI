# Analisi strutturale Overhead

Modello lineare a elementi di trave Euler–Bernoulli. Campata 608 mm, sezione cava quadrata 76 × 76 mm con pareti da 7 mm e momento d'inerzia 1.548.820 mm⁴. Il carico è la sola massa nominale del M3-S, 0,9735 kg ossia 9,55 N statici a metà campata. Gli estremi sono semplicemente appoggiati. È assunto E = 1.000 MPa per la sensibilità. Non è un parametro ricavato dalle parti stampate.

| Modello della giunzione | Freccia al centro (mm) |
|---|---:|
| Trave continua | 0,02886 |
| Due molle torsionali, ciascuna 10 EI/L | 0,03656 |
| Due molle, ciascuna EI/L | 0,10583 |
| Due molle, ciascuna 0,1 EI/L | 0,79851 |

I risultati con 6, 12 e 24 elementi coincidono entro l'arrotondamento riportato. Nella trave senza giunzioni il calcolo coincide con la soluzione analitica. Le molle hanno rigidezza ipotetica e mostrano sensibilità. Un basso valore nella trave ideale fornisce solo un riferimento. Restano fuori dal modello attrito, gioco reale, creep, torsione, carico sul giunto, fatica e dinamica, massa e peso del telaio, braccio in arresto, ancoraggio, carico utile e anisotropia. La verifica tridimensionale richiede rigidezze e leggi di contatto da provini e scenari di carico misurati. [Dati numerici](../../hardware/overhead/full_3d_printed/structural_analysis/beam_screen.json) · [Dati produttore](https://docs.waveshare.net/RoArm-M3/)

## Confronto con il telaio nervato

Il candidato da 94 mm ha pareti da 3,5 mm, due nervature per faccia e zone da 7 mm presso i fori. Il modello della sezione ha I di 1,732 milioni di mm⁴, circa il 12% in più del riferimento, e J a parete sottile di 2,594 milioni di mm⁴, circa il 13% in più. Il rapporto nominale luce libera su spessore passa da 8,86 a 8,29 assumendo le nervature come appoggi. Questi tre indicatori riguardano la sezione. L'effettivo trasferimento di carico nei giunti resta da misurare.

La campata ideale passa da 608 a 572 mm. Con il peso proprio CAD della traversa centrale e la forza statica del braccio, la freccia ideale passa da 0,0558 a 0,0379 mm. Con due molle ipotetiche da EI/L passa da 0,2094 a 0,1421 mm. Nel caso da 0,1 EI/L passa da 1,5921 a 1,0791 mm. Il file numerico contiene anche forze ipotetiche di 2 e 3 volte il peso del braccio. Queste moltiplicazioni servono a leggere la sensibilità e non descrivono arresti o urti misurati. [Carichi combinati](../../hardware/overhead/full_3d_printed/structural_analysis/combined_static_scenarios.json)

## Modello tridimensionale a telaio

Le tre topologie sono confrontate anche con aste a flessione biassiale, torsione e carico assiale, E ipotetico di 1.000 MPa, peso proprio stimato delle sezioni e azione laterale di 3 N sul centro. Sono assunti nodi rigidi e incastri ideali ai piedi. Nel calcolo aggiornato lo spostamento laterale lungo Y è 0,0819 mm per il portale, 0,0172 mm con quattro montanti e 0,0068 mm per il reticolare. Il reticolare usa gli assi delle quattro diagonali proiettati sui montanti, la sezione rettangolare 28 × 16 mm e l'inerzia debole in entrambe le direzioni. Il modello assume giunti rigidi e trascura eccentricità, fori, dimezzamento della sezione alle sovrapposizioni, giochi e flessione degli attacchi. I valori confrontano modelli ideali. L'analisi conserva tre discretizzazioni e le reazioni globali. [Risultati reticolari aggiornati](../../hardware/overhead/full_3d_printed/variants/reticolare/structural_analysis/spaceframe_screen.json)

Il confronto giustifica la scelta dei quattro montanti per lo studio CAD. Gli incastri e i nodi reali saranno più cedevoli e mancano dati su creep, gioco, torsione dei giunti, fatica, urti, ancoraggio e comportamento in assenza di alimentazione. Nessun verificatore ha autorizzato un montaggio fisico. [Telaio tridimensionale](../../hardware/overhead/full_3d_printed/structural_analysis/spaceframe_screen.json)

## Modi propri nel modello ideale

Lo stesso FEM a 567,5 mm stima le prime quattro frequenze non smorzate. Le masse delle aste dipendono da sezione, lunghezza e densità ASA di 1.070 kg/m³ e sono distribuite ai nodi. La massa nominale di 0,9735 kg del braccio è concentrata al centro della traversa. Lo studio confronta anche una massa ipotetica aggiuntiva di 50 g. Le rotazioni prive di massa sono condensate prima di risolvere il problema agli autovalori. Lo studio conserva i risultati con 2, 4 e 8 elementi per asta.

| Topologia | Primo modo senza carico aggiuntivo | Primo modo con 50 g | Spostamento al centro rispetto al massimo nodale |
|---|---:|---:|---:|
| Portale | 20,76 Hz | 20,52 Hz | 100% |
| Quattro montanti | 29,47 Hz | 29,35 Hz | 100% |
| Reticolare | 26,36 Hz | 26,36 Hz | 0,91% |

Tra 4 e 8 elementi per asta la prima frequenza varia meno dello 0,33% per ciascuna topologia. Nel modello reticolare i primi quattro modi hanno spostamento al centro inferiore all'1% del massimo nodale. Piedi ideali e giunti rigidi restano ipotesi. Le frequenze cambiano con irrigidimenti, massa distribuita del braccio, inerzie rotazionali, materiali e vincoli reali. Smorzamento, eccitazione dei motori, arresti e margini di risonanza restano senza misura. Il rapporto è riproducibile con `scripts.printed_overhead structure` ed è visibile nel comando **Analizza struttura** di Qt e del web locale. [Risultati modali](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/modal_screen.json)

## Momenti unitari al centro della traversa

Il modello lineare a 567,5 mm e otto elementi per asta applica separatamente 1 N·m attorno a ciascuno degli assi globali. Il peso proprio e le forze sono esclusi in questi nove scenari, così da isolare la risposta alla coppia. La verifica del bilancio dei momenti attorno al centro della traversa chiude entro 0,000001 N·mm in tutti i casi.

| Topologia | Rotazione attorno a X | Rotazione attorno a Y | Rotazione attorno a Z |
|---|---:|---:|---:|
| Portale | 0,020390° | 0,001915° | 0,007939° |
| Quattro montanti | 0,010844° | 0,002215° | 0,003179° |
| Reticolare | 0,010821° | 0,002210° | 0,002494° |

Il confronto usa un carico ipotetico e la geometria ideale già adottata per il FEM. Per stimare il comportamento in servizio servono lo spettro di coppie del robot, la cedevolezza delle giunzioni stampate e l'ancoraggio reale. Il rapporto è disponibile nel comando **Analizza struttura**. [Carichi, rotazioni e reazioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/unit_moment_screen.json)

## Confronto del sollevamento di un bordo

Ho confrontato i corpi STEP reimportati del portale e del telaio nervato a quattro montanti a H 567,5 mm. Il modello rigido appoggia su un piano orizzontale, usa la gravità dei corpi d'assieme e la massa nominale del braccio concentrata nel punto di montaggio. Una forza orizzontale ipotetica applicata al piano della base del braccio ha una leva di 590,5 mm. Il sollevamento di un bordo è il punto in cui la reazione sul lato opposto si annulla nel bilancio dei momenti.

| Assieme | Massa del modello con braccio (kg) | Forza ipotetica lungo X (N) | Forza ipotetica lungo Y (N) |
|---|---:|---:|---:|
| Nervato, quattro montanti | 15,120 | 96,425 | 91,403 |
| Nervato, portale | 5,961 | 38,013 | 5,049 |

Il calcolo include i corpi dell'assieme STEP ed esclude vassoi, accessori sciolti e fissaggi. Dipende dall'appoggio ideale, dal carico applicato e dal baricentro ipotizzato. Scivolamento, carichi in movimento, giochi, deformazioni e terreno reale sono fuori dal modello. Il portale evidenzia la forte sensibilità frontale dei piedi distanti appena 102 mm tra i bordi esterni lungo Y. Questo è un motivo per mantenere il telaio a quattro montanti come candidato sperimentale. [Confronto numerico](../../hardware/overhead/full_3d_printed/structural_analysis/topology_tipping_comparison.json)

## Sensibilità alla direzione della forza laterale

Con 3 N lungo ±X e ±Y e lo stesso carico verticale, il modulo dello spostamento orizzontale ideale varia fra 0,0069 e 0,0122 mm nel reticolare, fra 0,0154 e 0,0172 mm nel quattro montanti e fra 0,0273 e 0,0819 mm nel portale. Il reticolare risponde in modo diverso al verso della forza perché l'orientamento delle diagonali accoppia il carico verticale e gli spostamenti laterali nel modello. Le risultanti ai piedi equilibrano le forze applicate in tutti i dodici casi. [Dati per direzione](../../hardware/overhead/full_3d_printed/variants/reticolare/structural_analysis/lateral_directions.json)


### Calcolo dei carichi e risposta del configuratore

Per ciascuna architettura, la maglia da otto elementi per asta riusa la stessa matrice vincolata per il carico di esercizio e i tre momenti unitari. Le maglie da due e quattro elementi conservano il carico di esercizio e il calcolo modale. Le costruzioni della matrice nello studio passano da 18 a 9. Il confronto integrale fra i due programmi copre i profili di riferimento e a due quote. Le differenze assolute misurate nelle grandezze esportate sono inferiori a 8×10⁻⁹ nelle rispettive unità. I tempi variano con il carico della macchina. [Confronto](../../hardware/overhead/full_3d_printed/reports/spaceframe_batched_loads.json)

Nel configuratore web, **Analizza struttura** avvia il lavoro in background e mostra lo stato. **Aggiorna stato** rende disponibile il rapporto quando termina il calcolo. Il test locale verifica una risposta HTTP con il lavoro ancora in corso e poi la presenza dei risultati sullo stesso configuratore.


## Studio dell'ingombro del candidato a due quote

Il confronto mantiene H 567,5 mm e varia larghezza e profondità in otto combinazioni. Il riferimento nominale è 760 × 720 mm. La combinazione 744 × 704 mm riduce la massa CAD da 15,411 a 15,283 kg. Nel modello a giunti rigidi la freccia verticale di esercizio passa da 0,0651 a 0,0605 mm in valore assoluto. Conserva quattro riferimenti visibili dal parcheggio e zero interferenze fra piastre e supporti. Il controllo CAD del telaio trova zero compenetrazioni anche nelle altre configurazioni esaminate per il sollevamento del piede.

La stessa combinazione riduce il carico orizzontale ipotetico al primo sollevamento del piede da 96,425 a 93,620 N lungo X e da 91,403 a 88,640 N lungo Y. Il confronto assume piano rigido e braccio nominale centrato. Il riferimento resta 760 × 720 mm. Le varianti compatte sono documentate come confronto numerico. [Massa, FEM e confronto del sollevamento](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/footprint_mass_screen.json)

Il pannello Desktop mostra lo stato durante l'analisi strutturale e l'esportazione CAD, insieme al rapporto o all'esito quando il lavoro termina. Il test ritarda le operazioni in modo controllato mentre il pannello elabora gli eventi Qt. La verifica HTTP continua a usare lo stesso calcolo strutturale.


## Sensibilità 3D alle giunzioni stampate

Il modello usa le sedi effettive dei manicotti ricavate dalla suddivisione parametrica CAD. A quota H 567,5 mm ci sono 18 sedi per il telaio originale e 14 per il nervato con vassoi a due quote. Ogni sede condivide le tre traslazioni fra i moduli e usa una molla rotazionale lineare su ciascun asse globale. Nodi angolari e piedi restano rigidi nel confronto. Per entrambe le configurazioni si usa la stessa rigidezza assoluta in ogni riga. Il riferimento `k₀ = EI/L` è circa 3,03 MN·mm/rad, calcolato con la sezione del candidato, E ipotetico di 1.000 MPa e la campata CAD centrale di 572 mm.

| Ipotesi sulle giunzioni | Freccia verticale originale (mm) | Freccia verticale nervato (mm) | Primo modo originale (Hz) | Primo modo nervato (Hz) | Rotazione del nervato per 1 N·m attorno a Z (°) |
|---|---:|---:|---:|---:|---:|
| Rotazioni continue | 0,09536 | 0,06509 | 23,51 | 29,47 | 0,00318 |
| 10 k₀ | 0,10675 | 0,07217 | 22,66 | 28,72 | 0,00371 |
| k₀ | 0,19580 | 0,11427 | 17,77 | 23,76 | 0,00801 |
| 0,1 k₀ | 0,96938 | 0,30049 | 8,12 | 11,94 | 0,03643 |

Nel modello il nervato contiene la freccia rispetto all'originale in tutti e quattro i confronti. Sul nervato stesso la freccia cresce fino a 4,62 volte e la prima frequenza scende da 29,47 a 11,94 Hz passando dal caso continuo a 0,1 k₀. Nel caso più cedevole la rotazione relativa massima sotto gravità e forza laterale si sposta dalla traversa centrale a un montante. Il momento unitario Z sollecita soprattutto le giunzioni della traversa centrale. Le rotazioni relative sui tre assi e le coordinate di ogni sede sono riportate nei risultati numerici.

Il caso di servizio combina 9,5468 N verticali, 3 N laterali ipotetici e il peso delle aste discretizzate. Il caso torsionale applica 1 N·m a parte. I rapporti usano quattro e otto suddivisioni per asse di elemento. Per il nervato, aggiungere suddivisioni cambia la prima frequenza al massimo dello 0,12% e lo spostamento verticale al massimo di 0,00015 mm. I residui massimi di equilibrio verificati nei test sono inferiori a 10⁻⁷ N e 10⁻⁵ N·mm. Il comando `python -m scripts.printed_overhead joint-sensitivity --config FRAME.json --out RISULTATO.json` riproduce lo studio. Il campo `frame` dei due rapporti fornisce l'input. Per il riferimento originale passare anche `--joint-reference 3028137.383449883` così da condividere la scala del nervato. [Telaio originale](../../hardware/overhead/full_3d_printed/structural_analysis/splice_reference_567_5.json) · [Telaio nervato](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/splice_sensitivity.json)

Le rigidezze dei manicotti e dei pezzi stampati richiedono misure. Il modello non include giochi e scorrimento degli incastri, creep, fatica, smorzamento, proprietà anisotrope o urti. Serve inoltre una rigidezza misurata sui nodi angolari e sul fissaggio della staffa. Il confronto guida le prove dei manicotti centrali e dei montanti. L'autorizzazione al montaggio sospeso richiede ancora la verifica fisica e meccanica.


### Risultati nel configuratore

In **Hardware → Overhead — Struttura 100% stampata in 3D**, il comando **Analizza struttura** calcola anche la sensibilità dei manicotti per i parametri e l'architettura selezionati. Il riepilogo riporta la freccia verticale, la prima frequenza propria e la rotazione per il momento unitario Z. Il calcolo procede in background. Sul web locale usare **Aggiorna stato** e usare **Scarica dati del rapporto (JSON)** per salvare le serie complete. Nel pannello Qt i dettagli seguono il riepilogo. Se il centro della staffa cade su un manicotto, il rapporto spiega perché la sensibilità locale richiede un modello di attacco distribuito. Resta disponibile il confronto con nodi rigidi.

Il riepilogo di **Analizza struttura** mostra anche la flessione nominale massima per il caso di servizio, con famiglia dell'asta e coordinate. Usa lo scenario dei manicotti alla rigidezza di riferimento. Se la staffa coincide con un manicotto, il riepilogo usa lo scenario a rotazioni continue e ne riporta l'ipotesi. Il JSON conserva le altre azioni terminali della discretizzazione più fitta per ogni scenario disponibile. [Significato delle grandezze](#azioni-interne-e-sezioni-da-verificare)


## Posizione del carico virtuale

I parametri `offset_x` e `offset_y` indicano lo scostamento orizzontale del robot rispetto al centro della scacchiera, in millimetri. Il configuratore mostra la coppia X/Y sopra il riepilogo. Nel FEM la coordinata X individua una stazione sulla traversa, mentre Y rappresenta un braccio rigido trasversale. Il momento equivalente comprende il prodotto vettoriale fra tale braccio e la forza. Anche il calcolo modale colloca la massa concentrata all'estremo del braccio virtuale. L'altezza del carico coincide con l'asse della trave in questo modello. La staffa reale, il dislivello del baricentro e l'inerzia propria del robot richiedono dati ulteriori.

Il bilancio delle reazioni viene calcolato attorno al punto di carico eccentrico. Nei casi con uno scostamento lungo Y, il modello condensa le rotazioni prive di massa e mantiene quelle coinvolte nel moto del punto di carico. Il rapporto JSON espone `beam_load_node_mm` e `mount_load_point_mm` per consentire di verificare le due posizioni. Le grandezze usate per il dimensionamento fisico richiedono comunque una caratterizzazione della staffa e dei giunti.


Per il nervato a H 567,5 mm lo studio comprende il centro, i quattro scostamenti separati di ±5 mm e le quattro diagonali a ±30 mm del campo configurabile. Sono 54 calcoli di servizio su tre rigidezze e due discretizzazioni. Nel caso a 0,1 k₀ la freccia al centro è circa 0,3005 mm e sale fino a 0,3010 mm negli scostamenti singoli da 5 mm. Nelle quattro diagonali da 30 mm arriva a 0,3208 mm e la rotazione attorno a X arriva a 0,0306°. Il residuo massimo di equilibrio è 1,01×10⁻⁸ N sulle forze e 4,97×10⁻⁶ N·mm sui momenti. La prova cinematica precedente a ±5 mm rimane un'evidenza distinta. Per le diagonali da 30 mm è qui documentata la sola risposta del modello strutturale. [Rapporto numerico](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/mount_offset_screen.json)


## Flessione e torsione indipendenti nei manicotti

Il modello direzionale distingue una rigidezza alla rotazione intorno all'asse di ciascun modulo e una rigidezza alla flessione nelle due rotazioni trasversali. Varia entrambi i valori fra 0,1, 1 e 10 volte la rigidezza di riferimento `k₀ = 3.028.137,38 N·mm/rad`. Il confronto usa lo stesso `k₀` a H 567,5 mm sul telaio originale e sul nervato a due quote. Le molle descrivono una risposta efficace ipotetica del collegamento. Il materiale delle aste rimane omogeneo nel modello.

| Flessione / torsione del manicotto | Freccia verticale originale (mm) | Freccia verticale nervato (mm) | Prima frequenza nervato (Hz) | Rotazione X del nervato per 1 N·m attorno a X (°) |
|---|---:|---:|---:|---:|
| 0,1 k₀ / 0,1 k₀ | 0,96943 | 0,30051 | 11,95 | 0,10547 |
| 0,1 k₀ / k₀ | 0,59112 | 0,30051 | 11,95 | 0,02032 |
| k₀ / 0,1 k₀ | 0,26716 | 0,11430 | 23,75 | 0,10546 |
| k₀ / k₀ | 0,19586 | 0,11430 | 23,76 | 0,02032 |
| 10 k₀ / 10 k₀ | 0,10683 | 0,07221 | 28,72 | 0,01179 |

Nelle nove combinazioni simulate, a pari rigidezza delle molle il nervato mantiene freccia verticale minore dell'originale. Sul nervato la flessione dei giunti domina la freccia dei casi di servizio campionati. Con flessione pari a k₀, ridurre la rigidezza torsionale a 0,1 k₀ fa salire la rotazione per il momento attorno a X da 0,02032° a 0,10546°. Questi risultati individuano due proprietà da misurare separatamente sui provini. La loro misura dipende anche dall'orientamento di stampa, dal gioco e dal serraggio della giunzione.

La discretizzazione suddivide ora gli intervalli fra nodi e manicotti esatti. Nel riferimento originale la lunghezza minima passa da circa 0,65 mm nella precedente sovrapposizione delle stazioni a 40,25 mm nella griglia usata per questo rapporto. Le reazioni sono sommate solo sui gradi vincolati. Nei 36 calcoli con due discretizzazioni il residuo massimo di equilibrio è 2,14×10⁻¹⁰ N e 4,53×10⁻⁸ N·mm. Fra le due discretizzazioni la prima frequenza varia al massimo dello 0,13%. Per rigenerare il confronto usare `python -m scripts.printed_overhead joint-directional --config FRAME.json --joint-reference 3028137.383449883 --out RISULTATO.json`. Il campo `frame` dei due rapporti fornisce l'input. [Riferimento originale](../../hardware/overhead/full_3d_printed/structural_analysis/splice_directional_reference.json) · [Nervato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/splice_directional_screen.json)
## Importare le misure dei provini

Il comando `python -m scripts.printed_joint_measurements --csv MISURE.csv --config FRAME.json --source bench --out RISULTATO.json` importa le letture di un banco già allestito e calcola la risposta del telaio su due discretizzazioni. `FRAME.json` contiene i parametri del telaio come oggetto JSON, per esempio il contenuto del campo `frame` di un rapporto direzionale.

Il CSV usa il punto decimale e le colonne `mode,run,moment_nmm,relative_deg`. `mode` vale `bending` per la flessione o `twisting` per la torsione. `run` identifica una serie coerente. La rotazione è quella relativa fra i due lati del manicotto, in gradi, e il momento applicato è espresso in N·mm. Una serie richiede almeno due rotazioni distinte. Per confrontare montaggi, materiali, versi o rami di carico e scarico, analizzare gruppi omogenei in file separati.

Il programma stima la pendenza del momento rispetto alla rotazione in radianti con intercetta libera. Il JSON riporta l'intervallo osservato, l'intercetta e il residuo quadratico medio per ciascuna serie. La mediana delle pendenze di ciascun modo alimenta tutte le sedi dei manicotti nel FEM. Il modello applica lo stesso valore di flessione su entrambi gli assi trasversali. La stima è lineare nell'intervallo osservato. Giochi, scorrimenti, creep, fatica, smorzamento e differenze fra sedi o assi trasversali richiedono evidenze separate.

L'esempio distribuito usa `--source synthetic`. Il programma recupera 3.000.000 N·mm/rad in flessione e 300.000 N·mm/rad in torsione. Sul telaio originale a H 567,5 mm il modello produce circa 0,269 mm di freccia verticale e un primo modo a 17,74 Hz con la discretizzazione più fitta. L'origine è dichiarata da chi esegue il comando e il rapporto mantiene `hardware_qualified: false`. Per eventuali letture reali usare l'area locale del progetto secondo AGENTS.md. [CSV sintetico](../../hardware/overhead/full_3d_printed/structural_analysis/splice_measurements_synthetic.csv) · [Risultato](../../hardware/overhead/full_3d_printed/structural_analysis/splice_measurements_synthetic.json)
## Azioni interne e sezioni da verificare

Lo studio ricava le azioni locali a entrambe le estremità di ogni elemento. Riporta forza assiale con trazione positiva, risultante del taglio, momento torcente in valore assoluto e risultante dei momenti flettenti. Per ciascuna famiglia di aste salva il picco di ogni grandezza e le coordinate dell'estremità e dell'elemento. Nelle sezioni cave quadrate calcola anche l'inviluppo della tensione normale nominale come somma di \(|N|/A\) e \((|M_y|+|M_z|)c/I\). Il peso proprio viene applicato alle stazioni FEM. Il calcolo riguarda le sezioni alle estremità degli elementi.

Il caso di servizio combina il peso proprio delle aste con la forza virtuale di 3 N in Y e −9,5468 N in Z sul supporto del robot. Gli altri casi applicano separatamente 1 N·m attorno a X, Y o Z, senza gravità. I piedi sono incastrati idealmente e i nodi angolari sono rigidi. I manicotti sono confrontati come rigidi, elastici con \(k_0\) uguale in flessione e torsione e con la sola torsione ridotta a \(0{,}1k_0\). Per entrambe le strutture, \(k_0\) è 3.028.137,38 N·mm/rad.

| Telaio | Manicotti | Picco di flessione nelle traverse (N·m) | Posizione del picco | Inviluppo nominale nei montanti (MPa) |
|---|---|---:|---|---:|
| Originale | Rigidi | 2,166 | Centro della traversa | 0,0614 |
| Originale | Riferimento | 1,828 | Centro della traversa | 0,0759 |
| Originale | Torsione a 0,1 del riferimento | 2,433 | Centro della traversa | 0,0701 |
| Nervato a due quote | Rigidi | 1,791 | Centro della traversa | 0,0515 |
| Nervato a due quote | Riferimento | 1,477 | Estremità sinistra della traversa centrale | 0,0583 |
| Nervato a due quote | Torsione a 0,1 del riferimento | 1,477 | Estremità sinistra della traversa centrale | 0,0583 |

I risultati della tabella provengono dalla discretizzazione più fitta. Nei 48 confronti di tensione nominale fra le due discretizzazioni, la variazione massima è 0,293%. I residui massimi di equilibrio sono inferiori a 1,64×10⁻¹⁰ N e 4,67×10⁻⁸ N·mm. Le masse di 12,06 kg per l'originale e 7,84 kg per il nervato sono quelle delle sole aste ideali del modello. Le masse di produzione dell'assieme completo sono nella distinta.

Questi picchi indicano dove approfondire il modello, in particolare al centro e presso i collegamenti della traversa. Fori, nervature reali, intagli, gioco, contatto, anisotropia FDM e carichi dinamici locali richiedono dati e modelli specifici. I valori nominali non assegnano un limite di carico ai componenti stampati. Per riprodurre usare `python -m scripts.printed_overhead member-actions --config FRAME.json --joint-reference 3028137.383449883 --out RISULTATO.json`. [Riferimento originale](../../hardware/overhead/full_3d_printed/structural_analysis/member_actions_reference.json) · [Nervato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/member_actions_screen.json)
## Sezioni nette presso le aperture delle chiavette

Sono stati sezionati i solidi STEP di montanti, traverse e manicotti standard. Per ciascuna estremità il piano di sezione passa per il centro dell'apertura, a 18 mm dal bordo, e la sezione integra di confronto è 6 mm più all'interno. Nel telaio nervato la sezione di confronto resta nella zona di rinforzo terminale. Le proprietà geometriche dei contorni sono integrate nel CAD. Il rapporto salva il percorso e l'impronta SHA-256 di ciascun STEP.

| Componente | Area integra → netta (mm²) | Aumento nominale in trazione | Aumento in flessione attorno a Y | Aumento in flessione attorno a Z |
|---|---:|---:|---:|---:|
| Aste originali | 1932 → 1792 | 7,81% | 12,10% | 0,08% |
| Manicotto originale | 1130 → 1030 | 9,71% | 15,21% | 0,14% |
| Aste nervate a due quote | 1575 → 1435 | 9,76% | 14,85% | 0,06% |
| Manicotto nervato a due quote | 1490 → 1390 | 7,19% | 11,16% | 0,06% |

Il confronto mantiene la stessa forza assiale o lo stesso momento flettente nelle due sezioni e usa rispettivamente N/A e M/W. Gli assi sono locali agli STEP, con X longitudinale. Sono state misurate 22 aperture su 11 solidi distinti, corrispondenti a 86 esemplari in distinta. Entrambe le estremità danno gli stessi rapporti per ogni solido. La prova analitica su un manicotto rettangolare verifica area e momenti d'inerzia nei due assi. Restano da stimare il picco di tensione agli spigoli, il contatto fra chiavetta e parete e gli effetti della stampa. La verifica esclude nodi ramificati e capacità di carico.

Per riprodurre usare `python -m scripts.printed_net_sections CARTELLA_VARIANTE --out RISULTATO.json`. [Riferimento originale](../../hardware/overhead/full_3d_printed/structural_analysis/net_section_reference.json) · [Nervato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/net_section_screen.json)

## Distribuzione locale della tensione nel manicotto

Il modello 3D del manicotto standard del candidato a due quote riproduce il solido STEP da 72 × 79,5 × 79,5 mm. Il confronto booleano verifica la corrispondenza del volume, incluso il foro interno e le due aperture delle chiavette. La maglia riproduce tutte le superfici piane degli intagli. Il calcolo usa un ottante con spostamento normale nullo sui tre piani di simmetria e una trazione uniforme di 1 MPa al terminale. Lo scenario elastico isotropo usa E = 1.000 MPa e ν = 0,30 come parametri di calcolo. Le chiavette sono assenti dal modello.

| Passo massimo (mm) | Tetraedri per ottante | Tensione assiale media nella fascia (MPa) | Massimo campionato (MPa) |
|---:|---:|---:|---:|
| 3,00 | 4.608 | 1,8284 | 2,8782 |
| 2,00 | 13.410 | 1,8311 | 2,9733 |
| 1,35 | 38.208 | 1,8240 | 3,4665 |
| 1,00 | 80.580 | 1,8213 | 3,6450 |

La fascia di misura si estende per 10 mm lungo l'apertura e da 0,5 a 2 mm oltre il suo bordo laterale. Nelle due maglie più fini il valore medio varia dello 0,15%. La soluzione di controllo senza aperture restituisce 1 MPa uniforme. La forza assiale su un terminale è 1.490 N nello scenario normalizzato e la reazione opposta chiude il bilancio entro 2 × 10⁻¹⁰ N. Il massimo campionato continua a crescere con il raffinamento vicino agli spigoli e rimane dipendente dalla maglia.

Il modello individua la concentrazione elastica in uno scenario di trazione del singolo manicotto. Restano aperti il contatto con la chiavetta, il raggio effettivo degli spigoli stampati, le proprietà tra strati, la fatica e la resistenza dell'assieme. Per riprodurre usare `python -m scripts.printed_sleeve_elastic --step MANICOTTO.step --out RISULTATO.json`, con NumPy, SciPy e CadQuery. [Risultati e impronta STEP](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/sleeve_local_elastic.json)

### Sensibilità alla direzione degli strati del manicotto

Sullo stesso STEP e con gli stessi vincoli sono stati provati sette scenari su due maglie. Il controllo è isotropo. Negli altri scenari la normale agli strati è parallela a X, Y oppure Z del manicotto. I moduli normale agli strati e di taglio attraverso gli strati valgono rispettivamente il 75% o il 50% del riferimento isotropo. La matrice di cedevolezza è simmetrica e positiva. I rapporti sono ipotesi per misurare la sensibilità del modello.

| Normale agli strati | Rapporto di rigidezza | Tensione assiale media nella fascia (MPa) | Spostamento medio del terminale rispetto al piano centrale (mm) |
|---|---:|---:|---:|
| Isotropo | 1,00 | 1,8240 | 0,03815 |
| X | 0,75 | 1,8011 | 0,05081 |
| X | 0,50 | 1,7732 | 0,07611 |
| Y | 0,75 | 1,8675 | 0,03833 |
| Y | 0,50 | 1,9316 | 0,03864 |
| Z | 0,75 | 1,8242 | 0,03815 |
| Z | 0,50 | 1,8246 | 0,03815 |

La tabella usa la maglia da 1,35 mm. La tensione media cambia al massimo dello 0,46% fra le due discretizzazioni. Lungo X, normale agli strati coincidente con la trazione, il rapporto 0,50 quasi raddoppia lo spostamento del terminale. Con la normale lungo Y, lo stesso rapporto aumenta la tensione media nella fascia di circa il 5,9%. Con la normale lungo Z, che corrisponde al manicotto orizzontale nell'STEP di stampa, la variazione della media nella fascia è inferiore allo 0,04% in questo carico. Restano da verificare la resistenza tra strati, il contatto della chiavetta con il manicotto e la risposta ai carichi reali. Per riprodurre usare il comando del manicotto con `--layer-sensitivity`. [Scenari, maglie e risultati](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/sleeve_layer_sensitivity.json)

## Peso proprio dai solidi STEP

Il confronto usa il peso dei solidi posizionati negli STEP dei telai pubblicati. Per ogni solido il calcolo usa il volume e il baricentro geometrici e la densità ASA dello scenario. La proiezione sceglie l'asse continuo più vicino prima di individuare l'elemento nella discretizzazione. La ripartizione tra le estremità e il momento dovuto all'eccentricità conservano la forza e il momento globali. Il peso STEP sostituisce quello delle aste ideali mantenendo rigidezza, incastri e forza virtuale del robot del modello di riferimento.

| Telaio pubblicato | Solidi nello STEP | Massa modellata delle aste (kg) | Massa STEP (kg) | Freccia verticale con aste / STEP (mm) |
|---|---:|---:|---:|---:|
| Originale a 575 mm | 57 | 12,122 | 16,053 | 0,0958 / 0,1138 |
| Nervato a due quote a 567,5 mm | 49 | 7,836 | 14,147 | 0,0651 / 0,0917 |

I risultati usano la discretizzazione più fitta. La variazione di freccia con peso STEP fra le due discretizzazioni è inferiore allo 0,2% per entrambi i telai. Il picco flettente delle traverse nel nervato aumenta da 1,791 a 2,180 N·m. La massa STEP esclude provini, chiavette prive di posizionamento nello STEP, vassoi, piedistalli e accessori separati. La distinta dell'assieme completo resta il riferimento per lo scenario di produzione. Il carico del robot usa la forza nominale del modello. Per dinamica, arresti, massa effettiva del robot e dei pezzi, dati del materiale stampato e tensioni locali servono verifiche separate.

Usare `python -m scripts.printed_cad_weight --project CARTELLA_VARIANTE --out RISULTATO.json`. Il JSON conserva gli hash dello STEP e dei parametri, il numero di solidi, il baricentro e i risultati per entrambe le discretizzazioni. [Telaio originale](../../hardware/overhead/full_3d_printed/structural_analysis/cad_weight_screen.json) · [Nervato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/cad_weight_screen.json)

### Frequenze con masse CAD

Lo studio modale non smorzato rappresenta ogni solido con una massa puntiforme nel suo baricentro. Lo spostamento del baricentro deriva dalle traslazioni e rotazioni delle due estremità dell'elemento di trave su cui è proiettato. Il calcolo include la distanza fra baricentro e asse della trave. I gradi privi di massa partecipano attraverso la cedevolezza elastica. La massa nominale del robot è puntiforme e il confronto include un secondo caso con 50 g aggiuntivi.

| Telaio pubblicato | Primo modo con masse delle aste (Hz) | Primo modo con masse CAD (Hz) | Primo modo con masse CAD e 50 g (Hz) |
|---|---:|---:|---:|
| Originale a 575 mm | 23,11 | 20,16 | 20,12 |
| Nervato a due quote a 567,5 mm | 29,47 | 22,60 | 22,54 |

Con le masse CAD, le prime quattro frequenze variano al massimo dello 0,141% fra le due discretizzazioni. Lo studio conserva le stesse ipotesi su rigidezza, incastri e componenti inclusi del confronto statico. Le inerzie intrinseche dei solidi e del braccio, lo smorzamento, l'eccitazione dei motori e gli effetti locali dei manicotti restano fuori da questa simulazione. La vicinanza fra le due discretizzazioni misura la stabilità del calcolo, mentre le frequenze della struttura stampata richiedono riscontri al banco.

### Massa STEP e manicotti cedevoli

Il confronto combina i baricentri STEP con nove coppie di rigidezza dei manicotti. Le due componenti, flessione e torsione, variano ciascuna tra 0,1, 1 e 10 volte lo stesso riferimento di 3.028.137,38 N·mm/rad. I piedi restano idealmente incastrati e i nodi angolari sono rigidi. La tabella usa la stessa discretizzazione a otto suddivisioni per asse FEM e la rigidezza di riferimento in entrambe le direzioni.

| Telaio | Massa STEP (kg) | Spostamento Y (mm) | Freccia verticale (mm) | Prima frequenza (Hz) |
|---|---:|---:|---:|---:|
| Originale a 575 mm | 16,053 | 0,0342 | 0,227 | 15,27 |
| Portale a 567,5 mm | 4,987 | 0,2212 | 0,081 | 10,21 |
| Nervato a due quote a 567,5 mm | 14,147 | 0,0248 | 0,156 | 18,20 |
| Reticolare a 567,5 mm | 15,653 | 0,0022 | 0,155 | 23,03 |

Il portale è il più leggero di questo confronto e ha circa nove volte lo spostamento laterale del nervato lungo Y. Il reticolare ha meno spostamento lungo Y e mostra anche una componente X di circa 0,015 mm con il carico applicato. Nel nervato, ridurre la sola rigidezza torsionale di dieci volte aumenta la rotazione per 1 N·m attorno a X da 0,0203° a 0,1055°. La graduatoria dipende dalla direzione del carico, dalle ipotesi sui giunti e dal percorso di carico dei controventi. Questi risultati non qualificano il telaio stampato.

Nel reticolare, alcune frequenze cambiano fino all'8,07% passando da quattro a otto suddivisioni. Per tutte le nove coppie sono state quindi analizzate anche discretizzazioni con 16 e 24 suddivisioni. La variazione massima è dello 0,0047% fra otto e ventiquattro e dello 0,00086% fra sedici e ventiquattro. Nei 90 calcoli complessivi, ciascuno con il caso di servizio e i tre momenti unitari, i residui massimi di equilibrio sono inferiori a 9,0×10⁻⁸ N e 1,47×10⁻⁵ N·mm.

Il comando accetta `--joint-reference` per usare lo stesso valore sui quattro STEP e `--elements` ripetibile per scegliere le suddivisioni. [Originale](../../hardware/overhead/full_3d_printed/structural_analysis/cad_weight_screen.json) · [Portale](../../hardware/overhead/full_3d_printed/variants/portale/structural_analysis/cad_weight_screen.json) · [Nervato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/cad_weight_screen.json) · [Reticolare](../../hardware/overhead/full_3d_printed/variants/reticolare/structural_analysis/cad_weight_screen.json)
