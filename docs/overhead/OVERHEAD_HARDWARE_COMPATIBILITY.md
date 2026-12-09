# Compatibilità Overhead

Tavola da 500 × 500 mm, area di gioco 440 × 440 mm, passo 55 mm e cornice nominale 30 mm. Re da 95 mm con base di diametro 30 mm. I centri agli angoli distano 272,2 mm dall'asse sopra il centro. La quota del montaggio indica il punto base del modello rispetto al piano di gioco.

| Altezza (mm) | Pose verticali per tutti e sei i tipi su 64 caselle |
|---:|---:|
| 250 | 0 |
| 300 | 0 |
| 350 | 0 |
| 400 | 0 |
| 450 | 8 |
| 500 | 32 |
| 550 | 64 |
| 575 | 64 |
| 600 | 60 |
| 625 | 52 |
| 650 | 32 |

I valori applicano una pinza verticale al contatto e richiedono una posa libera anche sopra la casella. In una prima misura con tolleranza angolare, 500, 550 e 600 mm avevano dato 64/64. Il rapporto usa la verticale esatta perché durante il rilascio una sagoma inclinata può toccare il piano prima del punto previsto. Per 500, 550, 575, 600, 625 e 650 mm è stata eseguita anche la prova affollata diretta. Con il trasferimento diretto verso il quadrante opposto, ogni altezza ha ottenuto 0/64 sequenze riuscite per tutti i sei tipi e 0/30 depositi bidirezionali.

## Percorsi con deviazioni

| Prova | Statiche verticali, tutti i tipi | Con almeno un tipo riuscito | Sequenze singole | Con tutti i tipi riusciti | Depositi bidirezionali |
|---|---:|---:|---:|---:|---:|
| 575 mm · diretto, affollato | 64/64 | 36/64 | 84/384 | 0/64 | 0/30 |
| 575 mm · fino a tre deviazioni, affollato | 64/64 | 64/64 | 128/384 | 0/64 | 0/30 |
| 600 mm · fino a tre deviazioni, affollato | 60/64 | 12/64 | 36/384 | 0/64 | 0/30 |
| 575 mm · fino a due deviazioni, senza vicini | 64/64 | 64/64 | 128/384 | 0/64 | 0/30 |
| 575 mm · diretto, presa del re a 60 mm | 64/64 | 36/64 | 84/384 | 0/64 | 0/30 |

Per la quota esplorativa di 575 mm, le deviazioni aumentano il numero di caselle da cui riesce almeno un tipo di trasferimento. La misura usa una destinazione nel quadrante opposto. Ogni riga comprende 384 coppie casella/tipo. Il requisito di riuscita per tutti i tipi e tutti i depositi resta aperto. Una presa alta del re ha dato risultati positivi in due prove mirate, senza cambiare i conteggi globali nel test diretto. I risultati appartengono al modello campionato e alla geometria dichiarata.

## Disposizione e visibilità

Per cinque siti sentinella C0, C7, C14, C21 e C29, nessuna variante diretta ha superato entrambe le direzioni con tutti e tre i livelli di occupazione. Sono stati confrontati i vassoi laterali, perimetrali e modulari, rialzi a 25 e 35 mm, spostamento della base di 15 mm e tre sezioni d'ingombro della struttura. La simulazione mantiene la base centrata in (250, 250) mm. Il parcheggio è a (250, 100, 158) mm con il montaggio a quota 575 mm. La squadra virtuale con profilato da 40 mm dà un ingombro X di 870 mm e una proiezione Y di 500 mm senza camera, cavi o volume spazzato.

In parcheggio, le due viste virtuali (250, −300, 675) e (500, −160, 675) vedono i quattro centri agli angoli sul profilo di riferimento. La vista laterale (−140, 250, 675) ne perde quattro per la sovrapposizione geometrica. Le prime due viste hanno mantenuto 4/4 anche prima e dopo ciascuna delle quattro semimosse di prova. La prima è usata per l'inquadratura Overhead del ciclo ottico virtuale. La verifica geometrica riguarda i quattro raggi, mentre lettura del pezzo, luce e inquadratura reale restano prove distinte.

[Modello strutturale](OVERHEAD_STRUCTURE_DESIGN.md) · [Pianificazione](OVERHEAD_MOTION_PLANNING.md) · [Dati delle misure](../../reports/overhead-043-survey.json.gz)
