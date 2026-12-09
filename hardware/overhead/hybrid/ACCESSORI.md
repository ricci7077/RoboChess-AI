# Accessori stampati · P01

## Depositi riutilizzati

| Accessorio | Quantità | Ingombro per pezzo | Stampante disponibile | Volume geometrico a pieno |
|---|---:|---|---|---:|
| [Vassoio da cinque posizioni](stl/SPERIMENTALE_vassoio_5_posizioni.stl) | 6 | 195 × 39 × 7 mm | Flashforge AD5X o Creality K2. Su A1 Mini il pezzo richiede orientamento obliquo e verifica dei margini | 270 cm³ totali |
| [Piedistallo 88](stl/SPERIMENTALE_supporto_vassoio_rialzato_88_mm.stl) | 8 | 32 × 26 × 91 mm inclusa lingua | Voron 350. Creality K2 come alternativa con profilo materiale verificato | 237 cm³ totali |
| [Piedistallo 98](stl/SPERIMENTALE_supporto_vassoio_rialzato_98_mm.stl) | 4 | 32 × 26 × 101 mm inclusa lingua | Voron 350. Creality K2 come alternativa con profilo materiale verificato | 131 cm³ totali |

Si riusano le sei piastre posizionate sui dodici piedistalli. I vassoi centrano le 30 sedi storiche. Nello STEP ogni vassoio e ogni piedistallo è un solido separato. Per limitare lo spostamento dei depositi occorre riferire i piedi al banco con un fermo o con una dima a basso profilo, da scegliere dopo il rilievo della superficie. I vassoi sono accessori per i pezzi. [Distinta di origine, quote e orientamenti](../full_3d_printed/variants/vassoi_due_quote/bill_of_materials/parts.csv)

## Webcam e materiale

Il braccio opzionale P05 è un profilato commerciale. Il centro ottico di riferimento del profilo storico è `(250; −300; 667,5)` mm. Il terminale del profilato offre un punto di partenza per il provino. Offset fra centro ottico e attacco, passaggio del cavo e accessibilità della scacchiera vanno misurati con la webcam disponibile. Il provino regolabile si riusa al banco con [base](stl/PROVINO_webcam_base.stl), [culla](stl/PROVINO_webcam_culla.stl), [perno](stl/PROVINO_webcam_perno.stl) e [indice](stl/PROVINO_webcam_indice.stl), uno per tipo, sulla Bambu Lab A1 Mini. L'interfaccia definitiva deve trattenere la webcam con un fissaggio positivo adatto all'unità effettiva. [Provino e quote esistenti](../full_3d_printed/variants/nervato/test_samples/webcam/assembly_check.json) · [Guida Overhead](../../../docs/overhead/OVERHEAD_ASSEMBLY_GUIDE.md)

Il volume dei 18 accessori dei depositi è circa 638 cm³ a pieno, pari a circa **0,81 kg di PETG** assumendo 1,27 g/cm³. I quattro provini webcam aggiungono circa 54 cm³, pari a 0,07 kg equivalenti. Una bobina da **1 kg** è una riserva indicativa per entrambe le serie. Il consumo va verificato nello slicer con riempimento, supporti, brim, spurgo ed eventuali ristampe. PETG è il candidato di prototipazione per vassoi e provini. La distinta storica usa anche ASA come candidato per i piedistalli, da verificare per temperatura, creep e compatibilità della stampante. Riutilizzando i pezzi già stampati, si acquista filamento solo per i ricambi necessari.
