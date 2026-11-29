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

Le tre topologie sono confrontate anche con aste a flessione biassiale, torsione e carico assiale, E ipotetico di 1.000 MPa, peso proprio stimato delle sezioni e azione laterale di 3 N sul centro. Sono assunti nodi rigidi e incastri ideali ai piedi. Nella geometria nervata lo spostamento laterale calcolato è circa 0,082 mm per il portale, 0,017 mm con quattro montanti e 0,013 mm per il reticolo concettuale. Il portale accorcia il percorso verticale del carico ma ha la risposta laterale meno favorevole. Il reticolo richiede aste e nodi aggiuntivi e rimane un confronto concettuale. L'analisi conserva tre discretizzazioni e le reazioni globali.

Il confronto giustifica la scelta dei quattro montanti per lo studio CAD. Gli incastri e i nodi reali saranno più cedevoli e mancano dati su creep, gioco, torsione dei giunti, fatica, urti, ancoraggio e comportamento in assenza di alimentazione. Nessun verificatore ha autorizzato un montaggio fisico. [Telaio tridimensionale](../../hardware/overhead/full_3d_printed/structural_analysis/spaceframe_screen.json)

## Confronto del sollevamento di un bordo

Ho confrontato i corpi STEP reimportati del portale e del telaio nervato a quattro montanti a H 567,5 mm. Il modello rigido appoggia su un piano orizzontale, usa la gravità dei corpi d'assieme e la massa nominale del braccio concentrata nel punto di montaggio. Una forza orizzontale ipotetica applicata al piano della base del braccio ha una leva di 590,5 mm. Il sollevamento di un bordo è il punto in cui la reazione sul lato opposto si annulla nel bilancio dei momenti.

| Assieme | Massa del modello con braccio (kg) | Forza ipotetica lungo X (N) | Forza ipotetica lungo Y (N) |
|---|---:|---:|---:|
| Nervato, quattro montanti | 15,120 | 96,425 | 91,403 |
| Nervato, portale | 5,961 | 38,013 | 5,049 |

Il calcolo include i corpi dell'assieme STEP ed esclude vassoi, accessori sciolti e fissaggi. Dipende dall'appoggio ideale, dal carico applicato e dal baricentro ipotizzato. Scivolamento, carichi in movimento, giochi, deformazioni e terreno reale sono fuori dal modello. Il portale evidenzia la forte sensibilità frontale dei piedi distanti appena 102 mm tra i bordi esterni lungo Y. Questo è un motivo per mantenere il telaio a quattro montanti come candidato sperimentale. [Confronto numerico](../../hardware/overhead/full_3d_printed/structural_analysis/topology_tipping_comparison.json)
