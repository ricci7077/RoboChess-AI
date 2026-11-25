# Compatibilità hardware · RoboChess AI 0.2.0

**Esito per l’acquisto.** I risultati giustificano un prototipo con tavola compatta e deposito riprogettato. I dati disponibili sono insufficienti per raccomandare l’acquisto del RoArm-M3-S con la Dal Negro intarsiata come combinazione già compatibile. La tavola da 25 mm è la più promettente nella simulazione. Per le due Dal Negro, A da 31,25 mm offre più sequenze complete di B da 36 mm nei montaggi provati.

## Dati e fonti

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

## Risultati delle 64 caselle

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

## Montaggio e prossime verifiche

- Montaggio di partenza per 25 mm: base a ovest, X −26 mm, Y 111 mm, Z −55 mm rispetto al piano della tavola. La coordinata Z è riferita all’origine world del modello ROS. Prima di costruire una staffa, ricavare la quota della superficie reale di fissaggio dal disegno e misurare l’assetto del banco.
- A con base a ovest spostata di una casella verso nord mantiene 54/64 sequenze e migliora i depositi da 12 a 16. B centrata completa 48/64. Lo spostamento a nord porta B a 47/64 e migliora i depositi da 12 a 16. Il confronto parte da sei montaggi per ciascun profilo, con tre quote Z, variazioni orizzontali, 384 pose statiche e 11 sequenze sentinella. La campagna completa verifica sia il montaggio iniziale sia il vincitore della preanalisi.
- Provare prima basi dei pezzi proporzionate al passo della scacchiera e superfici con collo o testa afferrabile. Per la prova su 25 mm partire da re intorno a 44 mm e base intorno a Ø17–18 mm. Verificare dal vivo se dita sottili entro l’ingombro di 4 mm e apertura sufficiente per tutti i diametri sono praticabili con il materiale e il carico reali. Il gioco della pinza e la forza richiesta possono cambiare la scelta.
- Riposizionare o dividere i depositi per mantenerli vicini al robot. I 56 siti sono 48 posizioni di cattura e otto di riserva. Anche nella configurazione più favorevole 33 siti non completano la prova. Prima di acquistare per uso autonomo, richiedere al venditore le quote della pinza oppure fare una prova con diritto di reso e confermare deposito, tutti i tipi e le tolleranze con un campione reale.
- Dal Negro B è adatta al confronto ottico e alla prova di presa come campione, con buon spazio laterale nominale. La larghezza penalizza la continuità verso le colonne lontane. Evitare un acquisto combinato destinato subito alle partite su 64 caselle.

Campagna rigenerabile con `python scripts/hardware_survey.py --out .local/compatibilita-020`. Il comando salva dettagli e waypoint per casella in JSON e la tabella aggregata. In **Hardware** si possono ripetere analisi, confrontare le basi, ispezionare le celle e consultare questo rapporto. [Procedura futura](HARDWARE_SETUP.md)
