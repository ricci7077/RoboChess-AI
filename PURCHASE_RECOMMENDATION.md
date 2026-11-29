# Raccomandazione d'acquisto · RoboChess AI 0.4.0

Per il primo prototipo scegliere caselle da **35 mm** e predisporre una camera **1080p/30 fps** su supporto superiore a circa **800 mm**. Il RoArm-M3-S rimane un candidato per collaudo supervisionato e confronto di pinze. Per acquistare una postazione destinata alla partita autonoma, attendere una prova sul banco con i pezzi definitivi.

| Componente | Configurazione di partenza | Evidenza |
|---|---|---|
| Tavola | 35 mm, lato virtuale 302 mm. Re circa 62 mm con base Ø24,3 mm | Profilo sintetico centrato, 34/64 sequenze affollate e 18/30 posti bidirezionali |
| Dal Negro B | Noce/acero, 310 × 310 mm e caselle da 36 mm. Re assunto 64 mm con base Ø25 mm | Geometria fornita dall'utente. 12/64 sequenze affollate, 16/30 posti bidirezionali. Candidata per prove di visione e singola presa |
| Vassoi | Due da 175 × 105 mm per 35 mm. Due da 180 × 108 mm per 36 mm | 30 posti condivisi per catture e pedoni ritirati, con i soli 32 originali |
| Banco 35 mm | Circa 384 × 544 mm in pianta per tavola, vassoi e impronta della base | Proiezione. Misurare staffa, cavi, fissaggio e volume di movimento |
| Base | Origine ROS a ovest, `(-26, 151, -55)` mm nel riferimento della tavola | Configurazione simulata. Ricavare la quota del fissaggio con la misura effettiva |
| Camera | 1080p 30 fps, 78° e supporto rigido. Logitech C920e come candidata | Fattori nominali del produttore. Circa 59 px/casella da 35 mm in proiezione |
| Pinza | Misurare apertura, forza, gioco e spessore reali | Modello approssimato. Valutare dita o supporti personalizzati dopo misurazione |

Verificare la portata vicino ai pezzi alti, il recupero dai posti, la precisione del TCP e la ripetibilità sotto carico. Per accettare l'autonomia fisica servono anche arresto, recupero dell'inventario e partita supervisionata. Con il vincolo dei 32 originali una promozione può richiedere il passaggio al digitale anche con un banco calibrato.

[Compatibilità meccanica](HARDWARE_COMPATIBILITY.md) · [Telecamera](CAMERA_REQUIREMENTS.md) · [Collaudo progressivo](HARDWARE_SETUP.md)
