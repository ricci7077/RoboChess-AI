# Raccomandazione d'acquisto · RoboChess AI 0.4.3

Il **RoArm-M3-S con caselle da 35 mm** è una configurazione promettente per un prototipo supervisionato. Per un acquisto finalizzato alla partita autonoma servono ulteriori verifiche. La campagna virtuale mostra che il braccio, con la pinza e la disposizione modellate, è potenzialmente insufficiente per tutte le caselle e tutti i recuperi.

| Elemento | Quote per il prototipo | Evidenza e limiti |
|---|---|---|
| Tavola | Passo 35 mm, area di gioco 280 × 280 mm, lato esterno di riferimento 302 mm | Migliore copertura affollata fra i riferimenti confrontati a oggi. Le quote dipendono dai bordi effettivi e la copertura migliore richiede ancora verifica della staffa. |
| Pezzi | Re alto circa 62 mm con base Ø24,3 mm. Altezze indicative in mm da pedone a re 37,3 / 46,7 / 50,4 / 42,9 / 56,0 / 62,2 | Misurare anche presa sul fusto, diametro della testa, massa e centro di gravità. Conservare i 32 originali. |
| Base | Montaggio iniziale a ovest con staffa regolabile. Il candidato a impronta separata usa origine ROS XYZ −56,5 / 151 / −55 mm e imbardata 0° | Z è la quota dell'origine ROS sotto il piano di gioco, da convertire in altezza di fissaggio con il disegno e il pezzo effettivo. Nell’analisi integrale completa 6/64 sequenze affollate e 14/30 siti bidirezionali. La proiezione della base lascia 14 mm dal bordo ovest della tavola nel profilo. La staffa serve a confrontare più posizioni nel prototipo. |
| Varianti di base | Il riferimento centrato usa −26 / 151 / −55 mm e 0°. La variante per più caselle usa −38 / 151 / −35 mm e −15° | Centrato 34/64 sequenze e 18/30 siti bidirezionali. Variante 36/64 e 16/30. Verificare la sovrapposizione delle impronte nella quota fisica e la staffa prima di replicarle. |
| Depositi | Due vassoi da 175 × 105 mm, cinque colonne e tre righe ciascuno, passo 35 mm, uno per ciascun lato nord e sud | 30 siti nominali per catture e pedoni ritirati. La recuperabilità va verificata con il pezzo e l’occupazione effettivi. |
| Ingombro | Circa 415 × 544 mm in pianta con montaggio ovest e vassoi fissi | Comprende impronte di tavola, vassoi e base. Aggiungere spazio per swing del gomito, cablaggi, fissaggio, vano sotto piano e accesso. |
| Camera | 1080p a 30 fps su supporto superiore rigido. A 800 mm e 78° diagonali si stimano circa 59 px per casella da 35 mm | Tenere visibili griglia e vassoi. Verificare l'occlusione del braccio e i riflessi con i pezzi definitivi. |
| Dal Negro B | 310 × 310 mm, caselle 36 mm, re modellato alto 64 mm con base Ø25 mm | Candidata a visione e prese singole. Il profilo affollato completa 12/64 sequenze e offre 16/30 siti bidirezionali nel riferimento storico. |

### Quote della configurazione da 35 mm

Le dimensioni della tabella sono parametri del profilo Staunton sintetico. Il diametro d'ingombro deriva dal cilindro usato per le collisioni. La quota di presa è misurata dal piano della casella o del deposito. Il diametro di presa sul fusto va rilevato sui pezzi scelti.

| Tipo | Altezza (mm) | Diametro d'ingombro (mm) | Quota di presa (mm) |
|---|---:|---:|---:|
| Pedone | 37,33 | 15,56 | 19,78 |
| Cavallo | 46,66 | 17,50 | 24,73 |
| Alfiere | 50,40 | 18,08 | 26,71 |
| Torre | 42,93 | 18,48 | 22,75 |
| Donna | 56,00 | 21,38 | 29,68 |
| Re | 62,22 | 24,30 | 32,98 |

Nel riferimento della tavola i primi siti dei vassoi sono a XYZ (28,5, 334, 0) e (28,5, −35, 0) mm. I vassoi si sviluppano verso l'esterno a passo 35 mm. Lo spazio nominale tra due inviluppi massimi su caselle adiacenti è 10,7 mm, prima di considerare l'orientamento della pinza. L'apertura utile stimata della pinza è 10–40 mm e le dita del modello sono lunghe 28 mm e spesse 4 mm.

Nel profilo affollato della variante 35 mm il minimo articolare storico fra le caselle complete è 11,25°. Il modello usa uno sgombero nominale di 2 mm e avvicinamento fino a 15° dalla verticale nelle prove di raggiungibilità. I risultati dipendono dalla geometria delle dita, dai vincoli di tutti i giunti, dagli ostacoli e dall'occupazione dei vassoi. Misurare apertura, gioco, forza di presa, spessore e lunghezza delle dita e ripetibilità sotto carico. Può valere la pena confrontare dita più sottili con apertura regolata sul pezzo, dopo avere verificato rigidità, forza e slittamento.

Waveshare dichiara un diametro di lavoro di circa 1 m e 0,2 kg a 0,5 m per la famiglia RoArm-M3. La portata utile va misurata con la pinza verticale e il braccio sopra tavola e vassoi. Per un eventuale M3-Pro confrontare la geometria, la coppia disponibile in posa, il gioco e la compatibilità della pinza. Configurazioni alternative comprendono un montaggio rialzato con profondità regolabile, un altro braccio con presa verticale verificata ai quattro angoli, o un sistema cartesiano sopra il piano. [Scheda Waveshare RoArm-M3](https://docs.waveshare.net/RoArm-M3/) · [FAQ Waveshare](https://docs.waveshare.net/RoArm-M3/FAQ/)

Per passare all'autonomia servono prove di presa e rilascio ai bordi, ripetibilità con pezzi alti vicini, recupero dai vassoi occupati, verifica dell'inventario dopo un arresto e partite supervisionate. Una promozione può comunque richiedere la prosecuzione digitale quando l'originale necessario è già in gioco.

[Compatibilità meccanica](HARDWARE_COMPATIBILITY.md) · [Telecamera](../visione/CAMERA_REQUIREMENTS.md) · [Collaudo progressivo](HARDWARE_SETUP.md)
