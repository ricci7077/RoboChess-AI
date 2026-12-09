# Distinta sperimentale Overhead

Il caso 575 mm comprende 29 moduli strutturali, 18 manicotti, 6 nodi, 54 chiavette, 4 piedi e accessori. In totale sono 132 componenti CAD della configurazione e nove provini o dime. Le chiavette sono in un file separato. Il telaio e gli accessori calcolati pesano 16,92 kg in scenario ASA. L'ipotesi di 12% di materiale aggiuntivo porta il consumo a 18,95 kg. Il costo di scenario a 25 €/kg è circa 474 € a solo materiale. A 8 mm³/s nominali con correzione di tempo e preparazione, la stima è circa 679 ore macchina e 95 kWh a potenza media ipotetica di 140 W. La disposizione rettangolare geometrica indica 14 piatti complessivi, otto su Voron, tre su K2, due su AD5X e uno su A1 Mini. Queste stime non includono prove, sostituzioni, staffa portante e ritenuta da progettare.

[CSV dei componenti e delle macchine](../../hardware/overhead/full_3d_printed/bill_of_materials/parts.csv) · [Rapporto calcolato](../../hardware/overhead/full_3d_printed/reports/production.json)

## Variante nervata a H 567,5 mm

Il CAD nervato usa 25 moduli, 14 manicotti, sei nodi, 46 chiavette, quattro piedi e 21 accessori per 116 pezzi. Sono separati nove provini ordinari e il kit della giunzione di laboratorio. La struttura CAD misura 768 × 728 × 684,5 mm. I montanti usano due elementi riutilizzabili da 200 mm e un elemento superiore da 185,5 mm. Lo scenario di massa è 15,02 kg, circa il 11,2% in meno del riferimento. Con 12% di extra il consumo calcolato è 16,82 kg. Il costo a 25 €/kg è circa 421 €, il tempo calcolato 602 ore macchina e l'energia circa 84 kWh. La proposta di ripartizione geometrica usa nove piatti Voron, due K2, due AD5X e uno A1 Mini. Queste cifre originarie derivano dal volume CAD, dagli ingombri piani e dalle ipotesi del modello. I dati della prova di slicing nominale sono riportati separatamente in fondo alla distinta. [CSV della variante](../../hardware/overhead/full_3d_printed/variants/nervato/bill_of_materials/parts.csv)

## Portale geometrico da confronto

Il portale nervato usa nove moduli, sei manicotti, due nodi, sedici chiavette, due piedi e 21 accessori. Per i 56 pezzi dell'assieme la stima geometrica è 5,53 kg. L'ipotesi del 12% aggiuntivo porta il filamento a 6,20 kg, circa 155 € a 25 €/kg. Lo scenario indica 224 ore di lavoro e circa 31 kWh. La stima dei piatti è quattro per Voron 350, due per AD5X e uno per A1 Mini. Tutti i tipi hanno almeno una macchina assegnata per ingombro. Le macchine e i materiali effettivi richiedono ancora verifica di processo.

[Distinta del portale](../../hardware/overhead/full_3d_printed/variants/portale/bill_of_materials/parts.csv)

## Candidato nervato con fermi trasversali

La distinta comprende 170 componenti contro i 116 del telaio nervato originale. Le 46 chiavette semplici della distinta sono sostituite da 50 chiavette forate e 50 fermi, incluse le quattro coppie sui piedi. A H 567,5 mm la massa CAD stimata è 15,11 kg, con circa 89 g in più rispetto al candidato originale. L'ingombro esterno del telaio assemblato passa da 768 × 728 × 684,5 mm a 778 × 728 × 693,5 mm per le sporgenze dei fissaggi. Lo scenario prevede circa 614 ore macchina, 86 kWh e 423 € di materiale a 25 €/kg con il 12% in più rispetto alla massa CAD. La disposizione geometrica usa dieci piatti Voron, due K2, due AD5X e uno A1 Mini. [Distinta del candidato con fermi](../../hardware/overhead/full_3d_printed/variants/nervato_con_fermi/bill_of_materials/parts.csv)

## Reticolare nervato a quattro controventi

Il reticolare usa la base nervata da 15,02 kg e aggiunge 16 segmenti di controvento e 20 perni. I supporti delle diagonali sono incorporati nei moduli dei montanti. La distinta conta 152 parti, per una massa CAD stimata di 16,52 kg e un ingombro di 806 × 766 × 684,5 mm a H 567,5 mm. Con un 12% di materiale aggiuntivo lo scenario porta il filamento a circa 18,51 kg e il costo a 463 € al prezzo ipotetico di 25 €/kg. La stima è 666 ore macchina e 93 kWh. La disposizione geometrica indica 11 piatti Voron, due K2, due AD5X e uno A1 Mini. Gli export riportano le quote di ogni parte e la macchina candidata. [Distinta reticolare](../../hardware/overhead/full_3d_printed/variants/reticolare/bill_of_materials/parts.csv)

## Nervato con vassoi rialzati

L'opzione aggiunge 12 piedistalli e modifica le sei piastre per accoglierli. Comprende 128 componenti e pesa 15,40 kg nel modello, circa 379 g in più del nervato originale. L'ingombro del solo telaio resta 768 × 728 × 684,5 mm. I supporti sono accessori della postazione. La distinta geometrica assegna una stampante a ogni tipo. [Distinta con piedistalli](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/bill_of_materials/parts.csv)

## Disposizione verificata sui piatti

Per il nervato da 116 componenti e la variante a due quote da 128 componenti, il posizionamento per ingombri degli STL usa **13 piatti** per configurazione. La ripartizione è 8 sulla Voron 350, 2 sulla Creality K2, 2 sulla Flashforge AD5X e 1 sulla Bambu Lab A1 Mini. Si risparmia un piatto sulla Voron nel modello geometrico rispetto alla stima a scaffali da 14. Restano le assegnazioni di stampante, materiale e rotazione della distinta. Il solo calcolo delle aree dà un limite inferiore di 12 piatti. Il controllo delle sezioni orizzontali della Voron dimostra che, con questi vincoli, il minimo è 13 piatti complessivi. [Nervato](../../hardware/overhead/full_3d_printed/variants/nervato/reports/geometric_plate_layout.json) · [Vassoi a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/geometric_plate_layout.json)

Per ogni sezione del piatto Voron lungo X, un ingombro largo almeno 189,50 mm vale 3 e uno largo almeno 76 mm vale 1. Gli ingombri più piccoli valgono 0 in questo calcolo. Le larghezze comprendono il distacco riservato. Su 338 mm utili, due ingombri da almeno 189,50 mm non entrano affiancati. Accanto a uno di essi può entrare al massimo un ingombro da almeno 76 mm. In assenza del pezzo largo, ne entrano al massimo quattro. Il peso di ogni sezione è quindi al massimo 4. Integrato sui 338 mm di profondità dà 1.352 mm ponderati a piatto. Gli STL richiedono 9.562,90 mm ponderati in ciascuna variante, oltre i 9.464 mm di sette piatti. La Voron richiede quindi almeno otto piatti e la disposizione li raggiunge. Per le altre tre macchine basta il limite inferiore per area, anch'esso raggiunto. [Calcolo verificabile e hash delle coordinate](../../hardware/overhead/full_3d_printed/reports/geometric_plate_minimum.json)

## Massa e durata nello scenario di slicing nominale

| Variante | Piatti calcolati | Filamento stimato | Ore macchina sommate |
|---|---:|---:|---:|
| Nervato | 13 | 7,15 kg | 277,91 h |
| Vassoi a due quote | 13 | 7,44 kg | 290,28 h |

Le stime dello slicer usano i preset nominali Standard con 2–3 pareti, infill 15%, supporti disattivati e i quattro esiti diagnostici K2. Sono riferite a quel percorso utensile e includono gli avvisi descritti nella guida. I 15,02 e 15,40 kg del modello corrispondono agli scenari di massa CAD precedenti. Il progetto non dispone ancora di una stima del materiale basata su un processo strutturalmente verificato. [Impostazioni e risultati](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_nominal_slicing.json)
