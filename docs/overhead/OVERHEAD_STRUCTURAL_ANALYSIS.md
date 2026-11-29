# Analisi strutturale Overhead

Modello lineare a elementi di trave Euler–Bernoulli. Campata 608 mm, sezione cava quadrata 76 × 76 mm con pareti da 7 mm e momento d'inerzia 1.548.820 mm⁴. Il carico è la sola massa nominale del M3-S, 0,9735 kg ossia 9,55 N statici a metà campata. Gli estremi sono semplicemente appoggiati. È assunto E = 1.000 MPa per la sensibilità. Non è un parametro ricavato dalle parti stampate.

| Modello della giunzione | Freccia al centro (mm) |
|---|---:|
| Trave continua | 0,02886 |
| Due molle torsionali, ciascuna 10 EI/L | 0,03656 |
| Due molle, ciascuna EI/L | 0,10583 |
| Due molle, ciascuna 0,1 EI/L | 0,79851 |

I risultati con 6, 12 e 24 elementi coincidono entro l'arrotondamento riportato. Nella trave senza giunzioni il calcolo coincide con la soluzione analitica. Le molle hanno rigidezza ipotetica e mostrano sensibilità. Un basso valore nella trave ideale fornisce solo un riferimento. Restano fuori dal modello attrito, gioco reale, creep, torsione, carico sul giunto, fatica e dinamica, massa e peso del telaio, braccio in arresto, ancoraggio, carico utile e anisotropia. La verifica tridimensionale richiede rigidezze e leggi di contatto da provini e scenari di carico misurati. [Dati numerici](../../hardware/overhead/full_3d_printed/structural_analysis/beam_screen.json) · [Dati produttore](https://docs.waveshare.net/RoArm-M3/)
