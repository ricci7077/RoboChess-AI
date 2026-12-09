# Ottimizzazione dell'altezza Overhead

H è la distanza verticale fra la superficie di gioco e il piano di appoggio della base invertita. Il CAD mantiene separate la quota H e l'altezza esterna, che include scacchiera, piedi e traversa. La piastra di riferimento riproduce il piano CAD. Una futura staffa portante può modificare quella quota e richiede un nuovo controllo.

## Scansione della presa verticale

| H (mm) | 250 | 275 | 300 | 325 | 350 | 375 | 400 | 425 | 450 | 475 | 500 | 525 | 550 | 575 | 600 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Caselle statiche / 64 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 | 8 | 16 | 32 | 64 | 64 | 64 | 60 |

Il raffinamento ha misurato 64 caselle a 537,5, 562,5 e 587,5 mm e 60 a 612,5 mm. Le prove complete hanno usato tre alternative di traiettoria, vicini dell'ingombro del re da 95 mm e un pezzo per ciascuno dei sei tipi. Per ciascuna casella si provano presa, sollevamento, percorso sopra gli ostacoli e rilascio sulla destinazione di prova, con controlli di collisione, continuità e vincoli articolari. È una copertura di casi rappresentativi, non di tutte le coppie fra caselle o di tutte le posizioni di gioco. I vassoi sono verificati per slot, in entrambi i sensi e con tre livelli di occupazione. La visibilità calcolata riguarda i riferimenti a1, h1, a8 e h8 con il braccio parcheggiato, nel modello virtuale.

| Telaio | H (mm) | Caselle statiche | Trasferimenti / 384 | Caselle con ≥1 tipo / 64 | Caselle con 6 tipi / 64 | Slot completi / 30 | Margine statico minimo (°) | Condizionamento statico minimo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Riferimento | 562,5 | 64 | 312 | 64 | 0 | 0 | 0,611 | 0,18125 |
| Riferimento | 575 | 64 | 128 | 64 | 0 | 0 | 8,130 | 0,54600 |
| Nervato | 562,5 | 64 | 312 | 64 | 0 | 0 | 0,611 | 0,18125 |
| Nervato | 567,5 | 64 | 280 | 64 | 0 | 0 | 0,611 | 0,62420 |
| Nervato | 572,5 | 64 | 200 | 64 | 0 | 0 | 2,907 | 0,57413 |

Tutte le configurazioni della tabella hanno raggiunto staticamente le quattro caselle centrali. A 567,5 mm, quattro perturbazioni indipendenti di ±5 mm lungo X e Y hanno conservato le 64 caselle statiche. Nei campioni dinamici di sei caselle ciascuna hanno superato da 1 a 5 sequenze su 36, con 0 slot completi su 4. I risultati mostrano sensibilità allo spostamento del robot.

La quota di 562,5 mm massimizza i trasferimenti verificati nella campagna, ma lascia 0,61° al limite articolare statico. La quota nervata di 567,5 mm è quella esportata. Conserva 280 trasferimenti e ha il miglior condizionamento minimo fra i finalisti. La quota nervata di 572,5 mm è la migliore fra quelle nervate per margine statico, con 200 trasferimenti. Nessun finalista soddisfa la copertura dinamica dei sei tipi e dei depositi. Tutte le quote rimangono sperimentali.

Le dimensioni esterne del telaio nervato esportato sono 768 × 728 × 684,5 mm. Il riferimento a 575 mm misura 768 × 728 × 674 mm. Sono ingombri dei due modelli CAD, inclusi i rispettivi profili di traversa e appoggio.

## Riproduzione

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead heights --out .local/printed-height
.\.venv\Scripts\python -m scripts.printed_overhead full --config hardware/overhead/full_3d_printed/variants/nervato/cad/source/parameters.json --height 562.5 --height 567.5 --height 572.5 --alternatives 3 --workers 4 --out .local/printed-ribbed-full
```

[Dati grezzi di scansione, riferimento e scostamenti](../../hardware/overhead/full_3d_printed/reports/kinematics_reference.json.gz) · [Dati grezzi delle tre quote nervate](../../hardware/overhead/full_3d_printed/reports/kinematics_ribbed.json.gz)

## Ricerca locale sui vassoi

Sul candidato a H 567,5 mm sono state provate le nove combinazioni di distanza laterale dei primi slot (20, 40 e 60 mm) e altezza della base del pezzo (0, 17,5 e 35 mm), mantenendo le altre quote. Le quattro sentinelle C0, C7, C21 e C29 coprono entrambe le fiancate. Per combinazione sono state eseguite 24 prove direzionali con vassoio vuoto, parziale e pieno e un pezzo delle dimensioni della donna. Hanno restituito 0 trasferimenti su 216 in questa ricerca e 0 slot completi. Le interruzioni ricorrenti riguardano discesa e continuità dei tratti di trasporto. La posizione dei vassoi esportati rimane quella del candidato di confronto. Per proseguire la validazione cinematica occorre verificare la continuità, le pose di presa e un layout fuori dalla griglia provata, senza presumere che basti cambiare la quota.

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead trays --config hardware/overhead/full_3d_printed/variants/nervato/cad/source/parameters.json --alternatives 3 --workers 4 --out .local/tray-layouts.json
```

[Dati per distanza, quota, slot e direzione](../../hardware/overhead/full_3d_printed/reports/kinematics_trays.json.gz)

## Influenza della casella di partenza

La campagna su 30 slot parte sempre da d4. Un secondo esperimento ha verificato i quattro slot C0, C7, C21 e C29 da sei caselle distinte. Le quote del candidato (H 567,5 mm, vassoi in posizione di riferimento) sono identiche. Sono riuscite 24 prove direzionali su 144. Tutte riguardano C0, che ha superato entrambe le direzioni nei tre scenari di occupazione da ciascuna casella d'angolo a1, a8, h1 e h8. Da d4 ed e4 il risultato resta zero. Gli altri tre slot campionati non hanno superato alcuna prova. L'occupazione riguarda i vassoi e la scacchiera contiene solo la donna quando si trova sulla casella di prova. Un collegamento riuscito in questo esperimento non garantisce la stessa traiettoria con la scacchiera occupata.

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead anchors --config hardware/overhead/full_3d_printed/variants/nervato/cad/source/parameters.json --alternatives 3 --workers 4 --out .local/deposit-anchors.json
```

[Dati dei 24 abbinamenti fra slot e caselle](../../hardware/overhead/full_3d_printed/reports/kinematics_deposit_anchors.json.gz)

## Confronto con il portale a due montanti

Le due prove integrali usano H 567,5 mm e tre alternative di traiettoria. `tray_y` sposta la prima fila dei depositi. Il centro dei montanti del portale è sulla linea Y 250 mm. I risultati dei depositi si riferiscono alla casella di prova d4.

| Telaio e posizione | `tray_y` | Piastre che intersecano il telaio | Caselle statiche | Trasferimenti / 384 | Caselle con ≥1 tipo / 64 | Slot bidirezionali / 30 |
|---|---:|---:|---:|---:|---:|---:|
| Quattro montanti, nervato | 150 mm | 0/6 | 64 | 280 | 64 | 0 |
| Portale, vassoi centrati | 150 mm | 6/6 | 64 | 224 | 52 | 0 |
| Portale, vassoi avanzati | 20 mm | 0/6 | 64 | 224 | 52 | 0 |

A parità di quota, avanzare le piastre elimina la loro interferenza geometrica e lascia invariata la copertura cinematica rilevata. Le due prove del portale hanno prodotto zero trasferimenti in ciascuno dei 180 controlli direzionali sui depositi. In entrambi i casi il margine statico minimo è 0,611° e i quattro riferimenti restano visibili con il braccio parcheggiato. La minore copertura dinamica del portale e la sensibilità al sollevamento dei piedi motivano la preferenza per il candidato a quattro montanti. [Dati delle due campagne](../../hardware/overhead/full_3d_printed/reports/kinematics_portal.json.gz) · [Analisi degli appoggi](OVERHEAD_STRUCTURAL_ANALYSIS.md)

## Candidato con fermi trasversali

A H 567,5 mm, la campagna completa con gli ingombri dei fermi rileva 64 pose statiche, 280 sequenze riuscite su 384 e zero slot su 30 verificati in entrambe le direzioni partendo da d4. Il confronto con il nervato originale alla stessa quota coincide per il numero di sequenze riuscite per casella e per ciascun controllo direzionale degli slot. I quattro riferimenti restano visibili a braccio parcheggiato. La prova riguarda le traiettorie campionate. [Dati della campagna con fermi](../../hardware/overhead/full_3d_printed/reports/kinematics_retained.json.gz)

## Reticolare con controventi

Il reticolare a H 567,5 mm ha verificato 64 pose statiche e 280 trasferimenti su 384. Le sequenze riuscite per casella e gli esiti dei controlli direzionali dei 30 slot coincidono con il nervato originale alla stessa quota. La copertura dei depositi da d4 resta 0/30. La campagna integrale usava ancora la camera virtuale a Y −300 mm e rileva tre riferimenti visibili a braccio parcheggiato. La prova ottica separata a Y −250 mm verifica quattro riferimenti visibili. La camera virtuale interviene nel controllo di visibilità e le coordinate dei controventi restano le stesse. [Campagna reticolare](../../hardware/overhead/full_3d_printed/reports/kinematics_lattice.json.gz) · [Verifica virtuale camera](../../hardware/overhead/full_3d_printed/variants/reticolare/reports/camera_placement.json)

## Vassoi rialzati e collisioni con i piedistalli

La scansione statica ha incrociato quattro quote del telaio, sei quote dei vassoi, tre distanze laterali e tre posizioni della prima fila. Ogni caso verifica una donna verticale a contatto di ogni sede, sia con pinza aperta e pezzo appoggiato, sia con pinza chiusa e pezzo portato. È una prova a vassoi altrimenti vuoti. Dei 216 profili laterali provati, uno raggiunge tutti i 30 slot in entrambi i controlli. È il nervato a H 567,5 mm con vassoi a 75 mm, distanza laterale 20 mm e prima fila a Y 172 mm. Il nervato originale raggiunge 10 slot con lo stesso criterio.

Il modello dei piedistalli inizialmente dilatava i loro ingombri di tutto il raggio della donna anche in verticale. Il controllo usa ora, verso ogni asse, la proiezione del raggio del cilindro del pezzo. Una regressione verifica che un pezzo verticale sopra la sede C14 rimanga distinto dal piedistallo sottostante e che una discesa più profonda di 10 mm venga rilevata come intersezione. Le prove articolari applicano comunque i controlli di posizione, continuità e collisione.

Nella campagna sui 30 slot da d4 con tre alternative, **18 delle 180 direzioni** hanno avuto successo. Gli slot C10, C12, C14, C25, C27 e C29 hanno ricevuto il pezzo con vassoio vuoto, parziale e pieno. Nessuno ha superato il recupero verso d4. Con il vecchio margine isotropo riuscivano solo C12 e C27 in deposito, pari a sei direzioni. Un controllo separato, a vassoio vuoto, ha provato il ritorno a d4 partendo dall'esatta posa articolare finale del deposito in C12 e C27. Entrambi i tentativi si fermano ancora durante il trasferimento sopra d4. Le pose finali del deposito differiscono di 16,8° in norma articolare da quelle selezionate partendo dallo stesso punto cartesiano.

Un'ulteriore verifica ha rigiocato al contrario i campioni di giunto delle sei sedi utilizzabili per il deposito. Ha accettato il ritorno a d4 da C10, C12, C14, C25, C27 e C29, a vassoi altrimenti vuoti. I percorsi inversi comprendono da 109 a 162 campioni di posa a sede, con controllo delle interpolazioni, collisioni e transizioni della pinza. Per ciascuna sede è stato verificato un raccordo dalla posa nominale sopra il vassoio, usando un rialzo di 1 mm. Nei 303 campioni di quota di ciascun raccordo, la minima coincide con la quota di sicurezza di 230 mm. Restano aperti l'integrazione nella pianificazione ordinaria, il raccordo da altre pose iniziali e la verifica con occupazioni diverse.

La campagna completa a H 567,5 mm, precedente al recupero guidato, verifica 64 caselle statiche, **220 trasferimenti su 384** e 44 caselle con almeno un trasferimento riuscito. Il nervato con vassoi a quota zero ne completa 280 e ne copre almeno uno su ciascuna delle 64 caselle. La quota di transito comune passa da 158 a 230 mm per consentire il passaggio sopra i pezzi sui vassoi rialzati. Le prove sui 30 slot coincidono con la campagna dedicata dello stesso periodo. Il profilo rialzato resta un confronto sperimentale. [Campagna completa del candidato rialzato](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/kinematics_full.json.gz)

### Contatti per tipo di pezzo

Sono stati verificati contatto verticale e presa con un unico pezzo presente, per i cinque tipi ammessi nei depositi. I risultati dipendono dalle sagome del simulatore. Il re rimane sulla scacchiera.

| Pezzo | Nervato, sedi su 30 | Vassoi rialzati, sedi su 30 |
|---|---:|---:|
| Pedone | 8 | 26 |
| Cavallo | 8 | 26 |
| Alfiere | 10 | 30 |
| Torre | 8 | 26 |
| Donna | 10 | 30 |

[Contatti per singola sede](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_contact_types.json)

Una seconda scansione mantiene H 567,5 mm e cambia la quota uniforme del vassoio da 75 a 105 mm. A 75 mm le quattro sedi C10, C14, C25 e C29 mancano almeno di un contatto fra i cinque tipi. A 85 mm il pedone raggiunge tutte le sedi e risultano completi i contatti su entrambe le piastre esterne. Le piastre più vicine alla tavola sono complete a 75 mm. I risultati individuano la combinazione 75/75/85 mm per lato come candidato da verificare con tutte e sei le piastre montate, perché la quota delle piastre adiacenti può influire sulle interferenze. [Scansione per quota e per piastra](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/multitype_uniform_height_screen.json)

La variante a due quote usa quattro piastre a 75 mm e due esterne a 85 mm. La quota standard di transito è 240 mm. Il preflight e l'esportazione ricavano le altezze e gli ingombri dalle stesse sedi. Con tutte e sei le piastre presenti, l'esame a vassoio vuoto verifica presa e rilascio verticali in 30/30 sedi per pedone, cavallo, alfiere, torre e donna. Il controllo riguarda le due pose di contatto di ciascuna combinazione. Copertura delle sequenze complete, occupazioni adiacenti e promozioni richiedono prove separate. [Risultati a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/multitype_mixed_height_contacts.json)

Il primo confronto dinamico a due quote usa d4, partenza dal parcheggio e vassoio vuoto, parzialmente occupato e pieno. Completa 5 direzioni su 24. C2 si arresta in tutte e 12 le prove. In C12 il pedone viene depositato nei tre scenari e recuperato a vassoio vuoto. La donna in C12 viene depositata a vassoio vuoto. Il risultato per la donna in C12 è 1/6 a due quote e 6/6 nella campagna con piastre uniformi a 75 mm. La quota della piastra e l'altezza di transito cambiano insieme fra le due configurazioni. [Prove direzionali a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_motion_sample.json)

La campagna successiva, con scelta automatica della quota interna, completa 24 direzioni su 36 nelle sei combinazioni sito/pezzo esaminate. In C27 pedone e donna completano ciascuno 6/6. In C12 cavallo e torre completano ciascuno 4/6, alfiere e donna 2/6. La scelta automatica a C12 recupera la donna a vassoio vuoto. Il confronto con quota fissata a 230 mm raggiunge anche due depositi della donna con vassoio occupato e indica un margine di miglioramento del budget di ricerca. [Campagna successiva](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_runtime_followup.json)

Con lo stesso budget interno del volo impostato a 230 mm, la scelta automatica passa da 2/6 a 4/6 per la donna in C12. I due nuovi trasferimenti sono depositi con vassoio parziale e pieno. L'estensione a C10, C14, C25 e C29 verifica 16 direzioni su 24 per la donna. Ciascuna delle quattro sedi riesce in tutti i depositi e nel recupero a vassoio vuoto. [Verifica C12](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/c12_staged_budget_campaign.json) · [Quattro sedi esterne](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/outer_deposit_campaign.json)

Il rigioco di un deposito calcolato dal parcheggio completa i due recuperi mancanti della donna in C12. Con la scelta automatica del pianificatore, la sede raggiunge 6/6 da e verso d4, includendo vassoio vuoto, parziale e pieno. [Campagna automatica dopo il rigioco](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/c12_parking_recovery_campaign.json)

La ripetizione sulle quattro sedi esterne C10, C14, C25 e C29 conferma tutti gli esiti precedenti, per un totale di 16/24. Il recupero a vassoio occupato resta da risolvere in queste quattro sedi. [Confronto delle due esecuzioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/outer_deposit_campaign.json)

Le campagne di deposito possono essere riprese con `--checkpoints`. La cartella memorizza ogni sede completata con un'impronta di profilo, parametri, sorgenti e runtime. Una nuova esecuzione con gli stessi parametri riusa i risultati compatibili e calcola le sedi mancanti. La sequenza finale segue l'ordine richiesto in `--slot`, oppure quello di tutte le sedi.

```powershell
python -m scripts.printed_overhead deposits --config hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/source/parameters.json --piece queen --anchor d4 --from-parking --alternatives 4 --workers 2 --checkpoints .local/checkpoints-donna --out .local/depositi-donna.json
```

### Recupero ordinario dopo l'integrazione

Con il rigioco integrato, la campagna a H 567,5 mm prova tutte le 30 sedi verso d4 con la donna, due direzioni e tre stati di occupazione. Dalla posa sopra l'origine, 36 direzioni su 180 riescono. Le sei sedi bidirezionali sono C10, C12, C14, C25, C27 e C29. La campagna precedente accettava il solo deposito nelle stesse sei sedi. [Risultati con partenza sopra l'origine](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_runtime_hover.json.gz)

Partendo dalla posa di parcheggio per ciascuna direzione, la prova ripete 36 successi su 180 e le stesse sei sedi bidirezionali. Le altre 24 sedi rimangono aperte. I due rapporti sono relativi alla donna sul collegamento d4. Le prove composte di promozione verificano separatamente le perdite di copertura prima del recupero. [Risultati dal parcheggio](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_runtime_parking.json.gz)

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead deposits --config hardware/overhead/full_3d_printed/variants/vassoi_rialzati/cad/source/parameters.json --anchor d4 --alternatives 3 --out .local/raised-runtime-final-hover.json
.\.venv\Scripts\python -m scripts.printed_overhead deposits --config hardware/overhead/full_3d_printed/variants/vassoi_rialzati/cad/source/parameters.json --anchor d4 --alternatives 3 --from-parking --out .local/raised-runtime-final-parking.json
```

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead deposit-elevations --config hardware/overhead/full_3d_printed/variants/nervato/cad/source/parameters.json --out .local/printed-raised-screen.json
.\.venv\Scripts\python -m scripts.printed_overhead deposits --config hardware/overhead/full_3d_printed/variants/vassoi_rialzati/cad/source/parameters.json --anchor d4 --alternatives 3 --workers 4 --out .local/printed-raised-directional.json
.\.venv\Scripts\python -m scripts.printed_overhead deposit-retrace --config hardware/overhead/full_3d_printed/variants/vassoi_rialzati/cad/source/parameters.json --anchor d4 --alternatives 3 --slot C10 --slot C12 --slot C14 --slot C25 --slot C27 --slot C29 --out .local/printed-raised-retrace.json
```

[Scansione delle 216 quote e posizioni](../../hardware/overhead/full_3d_printed/reports/deposit_elevation_screen.json.gz) · [Contatti del candidato](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_contacts.json) · [Campagna dei 30 slot](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_routes.json.gz) · [Rigioco inverso](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/deposit_retrace.json)


### Campagna completa del pedone a due quote

Il pianificatore al commit ed51d8d ha provato tutte le 30 sedi dal parcheggio, con d4 come casella di collegamento. Il pedone completa 66 direzioni su 180. A vassoio vuoto riescono 14 depositi e 14 recuperi, con vassoio parziale 12 depositi e 7 recuperi, con vassoio pieno 12 depositi e 7 recuperi. Le sedi C5, C11, C13, C24, C26, C27 e C28 completano entrambe le direzioni nelle tre occupazioni. La campagna precede il raccordo delle colonne e fornisce il riferimento per ripetere la misura con il nuovo pianificatore. [Risultati completi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/pawn_parking_campaign.json.gz)

Il riferimento a due quote precedente al raccordo completa anche la campagna della donna su 30 sedi, con 48 direzioni su 180 da d4 e dal parcheggio. Le quattro sedi bidirezionali nelle tre occupazioni sono C11, C12, C26 e C27. Il riferimento usa quattro alternative. La campagna estesa con il raccordo ha già verificato 30/30 direzioni nelle prime cinque sedi, a fronte di zero nello stesso gruppo di riferimento. [Campagna di riferimento della donna](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/queen_parking_reference_campaign.json.gz)

La campagna estesa raggiunge 47/48 direzioni sulle prime otto sedi, con l'unico arresto in recupero da C5 a vassoio vuoto. La verifica successiva del pianificatore con una quota aggiuntiva a 175 mm completa C5 → d4 dal parcheggio. I due esiti appartengono a versioni diverse del pianificatore. [Dati e verifica mirata](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_contact_columns.json)

Il confronto sulle stesse sedi e occupazioni registra 0→47/48 direzioni per la donna in C0–C7 e 0→18/18 per il pedone in C0–C2, dal parcheggio e con d4 come collegamento. Il riferimento usa quattro alternative e il raccordo ne usa una, secondo i parametri delle rispettive campagne. Il recupero C5 a 175 mm è verificato separatamente nella versione successiva. [Confronto per sede](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_contact_columns.json)


## Verifica di un solo trasferimento

L'operazione `deposit-direction` esegue un caso della stessa campagna e registra sede, pezzo, occupazione, direzione, esito e coordinate finali o causa di arresto. Il comando seguente riproduce il recupero a vassoio vuoto dalla radice del progetto.

```powershell
.\.venv\Scripts\python.exe -m scripts.printed_overhead deposit-direction --config hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/source/parameters.json --piece queen --slot C5 --occupancy empty --direction retrieve --anchor d4 --from-parking --alternatives 1 --out .local/stepped-c5-direction-cli.json
```

La prova ripete con esito positivo il recupero della donna da C5 a 175 mm. Nella stessa campagna mirata, i recuperi a vassoio vuoto di cavallo, alfiere e torre da C0 verso d4 riescono dal parcheggio. I salvataggi dei pianificatori precedenti registravano un arresto per ciascuna di queste tre direzioni. [Risultati delle quattro verifiche](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/directed_deposit_followup.json)

Il cavallo completa anche 12/12 direzioni da d4 nelle sedi C2 e C4. Riescono deposito e recupero nei tre stati di occupazione, partendo dal parcheggio. Il riferimento precedente si arrestava in tutte le direzioni nelle stesse sedi. [Campagna del cavallo](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/directed_deposit_followup.json)


## Salvataggio per direzione

Il comando `deposit-matrix` raggruppa i trasferimenti richiesti e usa lo stesso modello di `deposit-direction`. Con `--checkpoints` salva ogni direzione appena termina e la ricarica al riavvio. I filtri facoltativi `--slot`, `--occupancy` e `--direction` possono estendere una campagna esistente. Geometria, pezzo, casella di collegamento, partenza, budget di ricerca e versione del codice devono coincidere. Scegliere una cartella per i checkpoint per direzione distinta da quella dei checkpoint per sede. Senza filtri il comando prova entrambe le direzioni nelle tre occupazioni per ogni sede.

La prova nativa salva il deposito dell'alfiere in C0 a vassoio vuoto. Il secondo avvio produce lo stesso rapporto e lascia intatto il checkpoint. Nelle campagne affiancate il pedone completa 36/36 direzioni in C0–C5, e cavallo, alfiere e torre completano ciascuno 12/12 in C2 e C4.

Il recupero della donna da C8 a vassoio vuoto termina sopra d4 a 165 mm. Lo screening con vassoio vuoto individua due colonne a ciascuna estremità nelle dieci quote provate fra 155 e 240 mm. Lo screening riguarda sezioni locali del percorso. La prova con ricerca a partire dalla destinazione completa tutti e tre i depositi da d4 a C8. La campagna completa registra 6/6 direzioni con un'impronta unica. È avviata la verifica delle sedi C9–C29 con lo stesso pianificatore. [Risultati e ripresa](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/direction_matrix_followup.json)

La campagna con la donna registra 24/24 direzioni in C8, C9, C10 e C11 con la stessa impronta del pianificatore, partendo dal parcheggio e collegando d4. [Risultati per sede](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/direction_matrix_followup.json)

La campagna precedente con il raccordo completa **180/180 direzioni per il pedone** e **179/180 per la donna**. Per la donna resta il recupero a vassoio vuoto da C5, riuscito nella successiva prova mirata a 175 mm. La campagna successiva con ricerca a partire dalla destinazione completa **132/132** direzioni per la donna in C8–C29 con una sola impronta e **12/12** per ciascuno fra cavallo, alfiere e torre in C8 e C23. Tutte le prove partono dal parcheggio, usano d4 e tre occupazioni sintetiche. La campagna uniforme successiva della donna si chiude con **180/180** direzioni dallo stesso pianificatore, incluse C0–C7. I checkpoint e il rapporto finale coincidono caso per caso. Le campagne uniformi di cavallo, alfiere e torre proseguono. [Matrici e impronte](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_matrix_progress.json)


## Verifica riprendibile delle 64 caselle

`board-matrix` riusa lo scenario affollato di `full`. Da ogni casella prova i sei tipi verso l'angolo opposto, conserva l'esito per casella e rilegge soltanto risultati con la stessa geometria e impronta del pianificatore. L'opzione `--square` consente di ripetere una casella o un gruppo senza cambiare lo scenario.

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead board-matrix --config hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/source/parameters.json --alternatives 1 --workers 2 --checkpoints .local/stepped-board-matrix-checkpoints --out .local/stepped-board-matrix.json
```

La prova iniziale a1 verso h8 ha sei prese statiche e cinque trasferimenti completi. Il re si arresta durante la discesa su a1 con presa predefinita a 45 mm. Lo stesso comando ha riletto il risultato salvato senza riscriverlo e ha prodotto un rapporto identico. [Quote di presa del re](OVERHEAD_MOTION_PLANNING.md)

Una prova separata mantiene i vicini sintetici e la stessa destinazione del controllo affollato. Con presa del re a 58 mm e transito a 250 mm riescono a1–h8, d4–h8, e4–a8 e h8–a1. Il profilo di serie conserva i parametri originali. La verifica del re su tutte le caselle con la configurazione sperimentale prosegue. [Quattro casi e parametri](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/crowded_king_transfers.json)

La campagna del profilo predefinito salva le 49 caselle da a1 ad a7. Tutte hanno sei prese statiche e cinque trasferimenti completi su sei. Il re è il caso dinamico mancante in ciascuna. La campagna riprende sulle 15 caselle rimanenti con il raccordo inverso esteso ai pezzi diversi dal re. I risultati precedenti conservano la propria impronta. [Checkpoint e note per casella](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_matrix_progress.json)

Il profilo predefinito conclude la matrice sulle 64 caselle. Sono verificate 384/384 prese statiche e 320/384 sequenze complete verso l'angolo opposto, sempre cinque tipi su sei per casella. I 64 casi del re si arrestano con la geometria predefinita. Il rapporto separa i 49 checkpoint precedenti e i 15 successivi. La presa sperimentale del re a 58 mm richiede un transito nominale di almeno 241 mm per il controllo geometrico del profilo. La prova del re usa 250 mm e resta distinta. [Matrice predefinita](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_matrix_progress.json)

La campagna del re da 58 mm con transito a 250 mm completa **64/64** origini affollate verso l'angolo opposto. Conserva cinque casi confermati dal pianificatore precedente, con l'impronta indicata per ogni riga. I risultati restano distinti dai 320 trasferimenti del profilo predefinito. Anche la torre chiude **180/180** direzioni per 30 depositi e tre occupazioni, partendo dal parcheggio e collegando d4 con un'unica impronta. [Trasferimenti del re](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/crowded_king_transfers.json) · [Dati dei depositi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_matrix_progress.json)


## Verifica dei sei tipi con un solo profilo sperimentale

La nuova matrice applica la presa sintetica del re a 58 mm e la quota nominale di transito a 250 mm a tutte le 64 caselle. Prova gli altri cinque tipi con la stessa geometria di transito. Il rapporto salva le due quote e rifiuta il riutilizzo di un checkpoint appartenente a un profilo diverso. La validazione geometrica del profilo si applica prima dell'avvio dei processi.

```powershell
.\.venv\Scripts\python -m scripts.printed_overhead board-matrix --config hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/source/parameters.json --king-grip-mm 58 --transit-mm 250 --alternatives 1 --workers 3 --checkpoints .local/stepped-board-combined-profile-checkpoints --out .local/stepped-board-combined-profile.json
```

La matrice sperimentale con un solo profilo verifica **384/384 prese statiche e 384/384 trasferimenti**. Ogni tipo parte sopra una delle 64 caselle e raggiunge l'angolo opposto con vicini sintetici a entrambe le estremità. I checkpoint e il rapporto finale coincidono caso per caso con la stessa impronta. La prova usa H 567,5 mm, presa del re a 58 mm e transito a 250 mm. Restano da verificare altre coppie origine–destinazione, altre occupazioni, pose di partenza e quote reali di presa. [Matrice con i sei tipi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/board_matrix_progress.json)

Le matrici dei cinque tipi depositabili chiudono con 900/900 direzioni riuscite. Per ogni tipo vengono provati 30 depositi, nei due sensi, con tre occupazioni sintetiche, avvio dal parcheggio e collegamento con d4. L'alfiere combina 105 checkpoint precedenti, 74 del pianificatore aggiornato e il recupero separato C14. Il cavallo completa la matrice con una sola impronta. [Dati e revisioni](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/deposit_matrix_progress.json)

### Depositi estremi da a1 e h8

Con il candidato a due quote, la donna completa **48/48 trasferimenti** dal parcheggio fra a1 o h8 e ciascuno dei depositi C10, C14, C25 e C29. Ogni casella completa 24 trasferimenti, otto per stato di occupazione, inclusi prelievo e deposito. Trenta percorsi richiedono un'alternativa, 15 per casella. Le scene hanno 0, 14 o 29 altri pezzi nei depositi. Sulla scacchiera il solo pezzo considerato è quello trasferito.

Il ricontrollo confronta i 48 risultati con i checkpoint, riapre il profilo CAD e verifica copertura, direzione, numero di pezzi attesi e coordinate XY finali. La quota finale è sopra il contatto di destinazione. La matrice estende a due angoli la prova già eseguita da d4. Per riprodurla usare `python -m scripts.printed_overhead deposit-matrix --from-parking --alternatives 5 --piece queen --anchor a1 --slot C10 --slot C14 --slot C25 --slot C29` e ripetere con `--anchor h8`, indicando il profilo a due quote con `--config` e un rapporto per casella con `--out`. [Risultati e impronte](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/additional_queen_deposit_anchors.json)

Con 29 altri pezzi nei depositi, pedone, cavallo, alfiere e torre completano **64/64 trasferimenti aggiuntivi**. Ogni tipo completa 16 trasferimenti, otto per angolo tra deposito e prelievo. Sono stati usati 46 percorsi alternativi, inclusi tutti i 16 dell'alfiere. Con i 16 casi pieni della donna già verificati, la copertura di questa scena arriva a **80/80** per tutti e cinque i tipi depositabili. Per riprodurre le nuove prove aggiungere `--occupancy full` al comando e sostituire `--piece queen` con `pawn`, `knight`, `bishop` o `rook`, usando rapporti e checkpoint distinti. Restano da verificare altre coppie e le scene con pezzi vicini sulla scacchiera. [Esiti per tipo e casella](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/additional_full_deposit_anchors.json)

## Coppie ordinate sulla tavola

Il comando `board-matrix` accetta destinazioni esplicite tramite `--destination`, ripetibile, in combinazione con `--square`. Verifica i sei tipi per ogni coppia ordinata di caselle distinte. Ciascuna prova parte sopra l'origine e usa vicini sintetici presso entrambe le estremità. I checkpoint hanno una chiave per coppia e consentono di ampliare una campagna compatibile. Lo scenario verso l'angolo opposto conserva il comportamento precedente. Per provare entrambe le direzioni fra b2 e g7, specificare `--square b2 --square g7 --destination b2 --destination g7` con il profilo e il budget della campagna.

La prima matrice a destinazione esplicita sul profilo H 567,5 mm, presa del re a 58 mm e transito a 250 mm verifica **18/18 coppie ordinate**, **108/108 prese statiche** e **108/108 trasferimenti**. Le destinazioni sono b2 e g7. Le prove includono tratti brevi e lunghi, con partenza sopra l'origine. Sessantatré trasferimenti usano un percorso alternativo. Tutte le coppie sono gialle perché i margini statici minimi per coppia sono compresi fra 1,84° e 4,46°, sotto la soglia verde di 8°. [Risultati e impronta dei checkpoint](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/directed_board_pair_matrix.json)

Il parametro `--from-parking` avvia ogni trasferimento dalla posa simulata di parcheggio, con un controllo della posa a pinza vuota per l'inventario della singola prova. Le prese statiche continuano a essere misurate presso le caselle. Usare una cartella di checkpoint distinta da quella delle prove con partenza sopra l'origine. Se `--destination` è omesso, la destinazione è l'angolo opposto.

La matrice ripetuta dal parcheggio (250, 100, 250) mm sullo stesso profilo chiude con **108/108 prese statiche e 108/108 trasferimenti**. Il limite di ricerca è cinque alternative nominali. Sessantotto trasferimenti usano un percorso alternativo. Le 18 coppie restano gialle per gli stessi margini statici della prova sopra l'origine. [Risultati dalla posa di parcheggio](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/parking_board_pair_matrix.json)

## Sensibilità del profilo a due quote agli scostamenti noti

Sul profilo H 567,5 mm, con presa del re a 58 mm e transito a 250 mm, sono stati ricalcolati geometria e modello per quattro scostamenti indipendenti di ±5 mm lungo X o Y. Ognuna delle quattro configurazioni verifica 64/64 caselle e 384/384 prese statiche. Il margine statico minimo è 1,847° circa in tutte le prove, contro 1,844° per la geometria nominale. Restano margini ridotti rispetto alla soglia verde di 8°.

Per ciascuno scostamento sono stati verificati dal parcheggio i collegamenti da d4 e h8 verso b2 e g7. Le 16 combinazioni di scostamento e coppia completano **96/96 trasferimenti**, di cui 56 con un percorso alternativo. Le prove usano inventari sintetici con vicini presso entrambe le estremità, cinque alternative nominali e uno scostamento noto al modello. Il paragrafo seguente misura anche uno scostamento orizzontale ignoto al planner. [Dati statici e dinamici](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/parking_mount_offset_sensitivity.json)


### Errore della base durante un rigioco a giunti fissi

Il comando `python -m scripts.check_printed_mount_error --profile CONFIG.json --out RAPPORTO.json` pianifica le coppie ordinate sulla tavola affollata usando il profilo nominale. Poi rigioca gli stessi campioni articolari traslando soltanto la base. Il modello mantiene tavola e depositi nelle coordinate originali. La configurazione predefinita verifica le coppie da d4 e h8 a b2 e g7 per tutti e sei i tipi di pezzo. Gli errori orizzontali includono il centro, ±1, ±2 e ±5 mm sui due assi e le quattro diagonali a ±1 mm. `--checkpoints` salva un risultato per traiettoria e controlla la compatibilità con il profilo e il codice al riavvio.

Il rapporto distingue il residuo cartesiano di presa e deposito dalle collisioni geometriche lungo la traiettoria interpolata. Il controllo collisioni usa la scena che risulterebbe da prese e depositi ideali, anche quando il residuo supera la tolleranza del modello. Il margine di 2 mm del profilo è una soglia numerica e non qualifica una presa reale. Questa prova riguarda errori di pura traslazione orizzontale. Restano da caratterizzare errore di quota, inclinazione, elasticità ed effetti della chiusura fisica della pinza.

La campagna sul candidato a due quote ripete **24 traiettorie nominali** con 17 posizioni della base, per **408 rigioghi e 257.499 pose controllate**. Tutti i 312 casi al centro, a ±1 e ±2 mm lungo gli assi o sulle diagonali da circa 1,41 mm rientrano nella soglia numerica di 2 mm in entrambe le manovre. Nei 96 casi a ±5 mm lungo gli assi, sia la presa sia il deposito risultano scostati di 5 mm. Il controllo geometrico condizionale non rileva collisioni nei campioni esaminati. Il ricalcolo con una base nota a ±5 mm ha completato 96 trasferimenti nella campagna precedente. [Dati per traiettoria](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_mount_error.json)


### Imbardata della base e margine ai contatti

Un errore di imbardata di ampiezza `θ` sposta un contatto a distanza orizzontale `r` dalla base di `2r sin(|θ|/2)`. Con una traslazione orizzontale di direzione ignota il caso peggiore somma la sua ampiezza a quella corda. Il controllo usa le posizioni del profilo sintetico a 567,5 mm e la soglia cartesiana di 2 mm. È stato confrontato con la trasformazione Overhead di RoboChess per tutte le 64 caselle e i 30 depositi.

| Traslazione orizzontale ammessa dal modello | Imbardata massima per tutte le caselle | Imbardata massima per tutti i depositi |
|---|---:|---:|
| 0 mm | 0,421° | 0,321° |
| 0,5 mm | 0,316° | 0,241° |
| 1 mm | 0,210° | 0,161° |

Le posizioni più distanti sono i quattro angoli della scacchiera, a 272,24 mm, e C10, C14, C25 e C29, a 356,63 mm. Con imbardata entro 0,25° e traslazione entro 0,5 mm, il caso peggiore rientra nella soglia per 64/64 caselle e 20/30 depositi. Il calcolo riguarda la posizione orizzontale dei contatti. Restano da verificare collisioni lungo i percorsi con imbardata, altezza, orientamento della pinza e la tolleranza effettiva del contatto fisico. [Rapporto con 25 scenari](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/mount_yaw_contact_screen.json)

Riprodurre con `python -m scripts.check_printed_mount_yaw --profile CONFIG.json --out RAPPORTO.json`, usando il profilo `synthetic_motion_profile_58_250.json` della variante a due quote.


### Rigioco dei percorsi con imbardata ignota

Il comando `python -m scripts.check_printed_yaw_routes --profile CONFIG.json --out RAPPORTO.json` usa lo stesso profilo a due quote. Pianifica dal parcheggio otto percorsi affollati fra d4/h8 e b2/g7 per donna e re. Pianifica anche la donna in entrambe le direzioni fra d4 e ciascuno dei depositi più lontani C10, C14, C25 e C29, con gli altri depositi occupati secondo la scena sintetica piena. Ogni traiettoria nominale è riprodotta con 13 combinazioni di imbardata e traslazione, per **208 rigioghi e 332.571 pose verificate**. Per i casi combinati sono campionati entrambi i segni dell'imbardata e quattro direzioni della traslazione. L'errore dei contatti è stato confrontato con la trasformazione rigida indipendente.

| Errore impostato | Scacchiera, contatti in tolleranza e nessuna collisione | Depositi, contatti in tolleranza e nessuna collisione | Collisioni campionate nei depositi |
|---|---:|---:|---:|
| Base nominale | 8/8 | 8/8 | 0/8 |
| Imbardata ±0,25° | 16/16 | 7/16 | 9/16 |
| Imbardata ±0,25° con traslazione di 0,5 mm | 64/64 | 25/64 | 32/64 |
| Imbardata ±0,5° | 8/16 | 0/16 | 9/16 |

Sulla scacchiera non emerge alcuna collisione nelle 104 prove. Nei depositi, a ±0,25° senza traslazione, entrambi i contatti rientrano nella soglia numerica di 2 mm in tutti i 16 casi, con nove collisioni condizionali. Nel caso da d4 a C10 con imbardata −0,25°, la discesa entra in collisione nel modello mentre i residui sono circa 0,17 mm alla presa e 1,56 mm al deposito. Il campione risulta libero togliendo i pezzi circostanti. Aggiungendo da solo il pezzo nel deposito C11 si riproduce l'interferenza. [Risultati per percorso](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_yaw_routes.json) · [Controllo isolato su C11](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_yaw_collision_probe.json)

La tolleranza di posizione da 2 mm lascia quindi aperto il rischio di collisione durante il percorso. Il controllo assume passaggi ideali del pezzo fra pinza e scacchiera e usa i campioni articolari verificati. La verifica riguarda i 16 percorsi, le occupazioni e le perturbazioni riportate. Il margine fisico e la risposta della presa richiedono dati misurati.


### Ripianificazione con imbardata nota

Con l'imbardata configurabile nel profilo stampato, il comando `python -m scripts.check_printed_yaw_recovery --profile CONFIG.json --replays RIGIOCO.json --out RAPPORTO.json` ripianifica ogni caso fallito del rigioco. Usa le stesse scene sintetiche. Applica le perturbazioni alla geometria effettiva usata per l'inversa e verifica nuovamente tutti i campioni della traiettoria risultante. `--checkpoints` salva un risultato per caso. Il rapporto associa ogni esito al percorso, alla collisione precedente e all'errore dei contatti. La prova assume che posizione e angolo della base siano conosciuti esattamente nel simulatore.


| Casi falliti con comandi nominali | Recuperi con base nota |
|---|---:|
| Depositi pieni, imbardata ±0,25° | 9/9 |
| Depositi pieni, imbardata ±0,25° e traslazione di 0,5 mm | 39/39 |
| Depositi pieni, imbardata ±0,5° | 16/16 |
| Scacchiera affollata, imbardata ±0,5° | 8/8 |
| Totale | **72/72** |

Il controllo dei percorsi ripianificati verifica **180.669 pose**. I 144 contatti rientrano nella soglia del modello, con residui nulli alla precisione riportata. Il planner usa una traiettoria alternativa in 70 casi su 72. Ogni esito è associato al caso fallito precedente tramite percorso, scena, segno dell'imbardata e vettore di traslazione. La ripianificazione presuppone che la trasformazione della base sia nota. La tenuta della presa e le verifiche di montaggio restano da accertare al banco. [Rapporto con i 72 casi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_base_yaw_recovery.json)
## Errore di quota e inclinazione della base

Lo studio usa il profilo sperimentale 58/250 mm e la quota effettiva di presa prevista dal planner. Il calcolo copre 384 contatti per i sei tipi sulle 64 caselle e 150 per i cinque tipi nei 30 depositi. Il modello ruota la base attorno a un asse orizzontale di direzione arbitraria che passa per l'origine del robot e aggiunge uno scostamento verticale di segno ignoto. Per ciascun contatto, il caso peggiore si ottiene con l'asse perpendicolare alla direzione orizzontale dal centro del robot al contatto e con gli effetti verticali concordi. La soglia cartesiana del profilo è 2 mm.

| Inclinazione | Scostamento verticale | Caselle con tutti i tipi entro soglia | Depositi con tutti i tipi entro soglia | Errore massimo caselle / depositi |
|---:|---:|---:|---:|---:|
| 0,10° | 0,5 mm | 64/64 | 30/30 | 1,37 / 1,38 mm |
| 0,20° | 0 mm | 32/64 | 20/30 | 2,13 / 2,04 mm |
| 0,20° | 0,5 mm | 0/64 | 0/30 | 2,40 / 2,38 mm |
| 0,25° | 0 mm | 0/64 | 0/30 | 2,67 / 2,55 mm |

Il rapporto completo copre 30 combinazioni. Il comando è `python -m scripts.check_printed_mount_tilt --profile PROFILO.json --out RISULTATO.json`. Le soglie esprimono solo la posizione geometrica del punto di presa con comandi nominali. [Profilo simulato](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_motion_profile_58_250.json) · [Risultati](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/mount_tilt_contact_screen.json)

### Imbardata, inclinazione e traslazioni simultanee

Il calcolo valuta 534 punti ideali di presa in 21 scenari sul profilo a due quote. La rotazione applica prima l'imbardata e poi l'inclinazione attorno a un asse orizzontale passante per l'origine del robot. Le traslazioni orizzontale e verticale si applicano dopo la rotazione. Il limite XY riguarda la norma dello spostamento nel piano. Il limite superiore somma le componenti conservativamente per tutti i valori ammessi. Il campionamento dell'asse orizzontale ogni 5° cerca combinazioni che superano la soglia, secondo l'orientamento più sfavorevole delle traslazioni per il singolo contatto.

| Imbardata e inclinazione massime | Traslazioni XY e Z massime | Caselle entro / superamento osservato / indeterminate | Depositi entro / superamento osservato / indeterminati |
|---|---|---:|---:|
| 0,10° e 0,10° | 0,25 mm per ciascuna | 64 / 0 / 0 | 30 / 0 / 0 |
| 0,10° e 0,10° | 0,50 mm per ciascuna | 44 / 4 / 16 | 0 / 10 / 20 |
| 0,25° e 0,05° | 0,25 mm per ciascuna | 64 / 0 / 0 | 10 / 20 / 0 |

Nella prima riga i limiti superiori sono 1,831 mm sulla tavola e 1,894 mm nei depositi, a fronte dei 2 mm usati nel simulatore. Nella seconda riga il massimo osservato è 2,027 mm sulla tavola e 2,053 mm nei depositi. I casi indeterminati hanno un limite superiore oltre soglia e un campionamento privo di superamenti. Le cifre riguardano il solo punto di contatto. Il rigioco più avanti verifica le collisioni e l'orientamento della pinza per una parte delle combinazioni. La qualificazione fisica resta da eseguire.

Per riprodurre usare `python -m scripts.check_printed_mount_compound --profile PROFILO.json --out RISULTATO.json`. [Scenari e impronta del profilo](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/compound_mount_contact_screen.json)

### Rigioco a comandi articolari invariati con quota e inclinazione ignote

Il rigioco riparte dal parcheggio sugli stessi 16 percorsi usati per l'imbardata. Le otto rotte sulla scacchiera affollata usano donna e re. Le altre otto muovono una donna in entrambe le direzioni fra d4 e ciascuno dei quattro depositi esterni pieni. La trasformazione rigida agisce su tutti i giunti, sui segmenti delle ganasce e sul volume virtuale della base del robot. Scacchiera, supporti, telaio e inventario iniziale rimangono nel riferimento nominale. L'orientamento al contatto è calcolato dall'asse del polso e confrontato con la tolleranza angolare del profilo.

Il comando è `python -m scripts.check_printed_tilt_routes --profile PROFILO.json --out RISULTATO.json --checkpoints CARTELLA`. Il campionamento si ferma alla prima interferenza in ogni rigioco. I contatti previsti sono calcolati comunque per classificare separatamente posizione, inclinazione e collisione geometrica. Le transizioni di presa e deposito restano ideali nel modello e la verifica non misura la stabilità della presa.

| Inclinazione | Scostamento verticale | Entrambi i contatti entro 2 mm | Interferenze campionate | Entro soglia e senza interferenze |
|---:|---:|---:|---:|---:|
| 0° | 0 mm | 16/16 | 0/16 | 16/16 |
| 0° | ±0,5 mm | 32/32 | 16/32 | 16/32 |
| 0,10° | 0 mm | 128/128 | 104/128 | 24/128 |
| 0,10° | ±0,5 mm | 256/256 | 147/256 | 109/256 |
| 0,20° | 0 mm | 120/128 | 104/128 | 22/128 |

Nei 560 rigioghi sono state controllate 769.008 pose. I 1.120 contatti previsti rientrano nella soglia angolare del profilo. Le prime interferenze sono comparse in 290 risalite, 79 discese e due trasferimenti. Per esempio, da d4 a C10 con inclinazione di 0,10° attorno all'asse X ed errore verticale di −0,5 mm, gli scostamenti sono 1,08 mm alla presa e 1,01 mm al deposito. Il rigioco si ferma all'inizio della risalita da d4. Per la sola traslazione verticale di −0,5 mm, la donna nel test d4–b2 parte 0,5 mm sotto il piano nel modello di presa rigida. Questa combinazione mostra perché la tolleranza cartesiana non può essere usata come margine di collisione. I paragrafi successivi documentano il rigioco con errori composti e la ripianificazione con inclinazione nota. Le prove fisiche restano da eseguire. [Rapporto con i 560 rigioghi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_tilt_routes.json)

### Rigioco a comandi invariati con errori simultanei

La campagna riprende gli stessi 16 percorsi nominali dal parcheggio, con otto trasferimenti della donna o del re sulla tavola affollata e otto direzioni della donna fra d4 e i quattro depositi più lontani, con gli altri posti occupati. Per ogni percorso applica il riferimento nominale e 16 trasformazioni composte. L'inclinazione è sempre di 0,10° per i casi perturbati. Gli assi sono campionati ogni 45°. Il rigioco accoppia segno dell'imbardata, spostamento XY perpendicolare all'asse di inclinazione e segno dello spostamento verticale. La tavola, i depositi, l'inventario iniziale e il telaio conservano le coordinate nominali.

| Imbardata, inclinazione, traslazione XY e quota | Entrambi i contatti entro soglia | Interferenze campionate | Tutti i controlli superati |
|---|---:|---:|---:|
| Riferimento nominale | 16/16 | 0/16 | 16/16 |
| ±0,10°, 0,10°, 0,25 mm e ±0,25 mm | 128/128 | 89/128 | 39/128 |
| ±0,25°, 0,10°, 0,50 mm e ±0,50 mm | 58/128 | 80/128 | 21/128 |

Nei **272 rigioghi** sono state controllate 376.534 pose e 544 contatti. L'angolo di presa resta entro soglia in tutti i casi. Le 169 prime interferenze sono state osservate in 110 risalite, 55 discese e quattro trasferimenti. Per esempio, nella discesa su b2 della donna proveniente da d4, il modello rileva un'interferenza benché gli scostamenti previsti ai contatti siano 1,154 mm e 0,973 mm, entrambi dentro i 2 mm. Le collisioni sono condizionate al modello di presa e rilascio ideali e al campionamento delle traiettorie.

I risultati sono stati confrontati con tutti i checkpoint e con il limite geometrico sugli scostamenti dei contatti. Per riprodurre usare `python -m scripts.check_printed_compound_routes --profile PROFILO.json --out RISULTATO.json --checkpoints CARTELLA`. La ripianificazione con tutte le componenti note è trattata nel pilota dedicato. [Rapporto con i 272 rigioghi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_compound_routes.json)

### Ripianificazione con quota e inclinazione note

Il profilo Overhead stampato accetta la correzione sperimentale di simulazione `mount_correction`, con `tilt_deg`, `axis_azimuth_deg` e `height_offset_mm`. L'asse è orizzontale, passa per l'origine nominale della base e si misura in gradi da +X verso +Y. Il segno positivo del dislivello sposta il robot verso l'alto. Il modello applica la stessa trasformazione alla cinematica diretta, alla soluzione inversa e al volume di collisione della base. Scacchiera, bersagli, depositi e telaio conservano le coordinate nominali. Il controllo della presa usa l'angolo dell'asse del polso rispetto alla verticale mondiale. La correzione è utilizzabile nel profilo JSON sperimentale.

Il comando `python -m scripts.check_printed_tilt_recovery --profile PROFILO.json --replays RIGIOCO.json --out RISULTATO.json --checkpoints CARTELLA` ripianifica ogni caso fallito. L'opzione `--pilot` seleziona per ciascun percorso il primo fallimento di sola quota e il primo con inclinazione. Il programma valida l'identità del profilo e verifica i nuovi comandi con il rigioco indipendente. Un recupero richiede posizione e orientamento entro soglia a entrambi i contatti e assenza di collisioni campionate.

Nel caso della donna su b2 con inclinazione nota di 0,10° attorno a X, il modello può centrare il punto di presa. L'asse della pinza più vicino alla verticale tra gli assetti verificati conserva circa 0,070° di inclinazione. Alla quota nominale, il bordo inferiore del cilindro che rappresenta il pezzo trattenuto scende di circa 0,017 mm sotto il piano. La prova statica sul punto, a scacchiera priva di altri pezzi, ha rifiutato tutti i 536 assetti esaminati. Il limite è quello della scena e del modello rigido. L'eventuale compensazione della quota di presa richiede una nuova verifica di posizione, distanze e collisioni per ogni tratta.

Nel pilota, la ripianificazione recupera tutti i 16 casi di sola quota con errore verticale di −0,5 mm. I 32 contatti sono centrati alla precisione del rapporto e nessuna delle 30.719 pose ricontrollate segnala interferenze. I 16 casi con inclinazione nota di 0,10° restano invece bloccati, otto sulla scacchiera e otto nei depositi. Il risultato riguarda i primi fallimenti per gruppo di ciascun percorso. La campagna estesa riguarda 373 casi distinti. [Risultati pilota](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_tilt_recovery_pilot.json)

### Compensazione sperimentale della quota di presa

Il valore facoltativo `mount_correction.grip_lift_mm` alza il bersaglio di presa e rilascio, mantenendo le dimensioni del pezzo trattenuto e le quote della scena. Il valore predefinito è zero. Il profilo lo limita alla tolleranza cartesiana e all'altezza utile dei tipi configurati. Il pianificatore e la mappa di raggiungibilità usano lo stesso bersaglio, mentre il rigioco misura la distanza sia dal bersaglio comandato sia dal contatto nominale. I controlli di collisione e inclinazione rimangono attivi. Per riprodurre la variante del pilota, aggiungere `--pilot --grip-lift-mm .5` al comando di ripianificazione. Il modello applica la compensazione solo ai casi inclinati della campagna.

Il primo pilota con rialzo di 0,5 mm recupera 8 dei 16 casi inclinati. Tutti i 16 casi di sola quota sono ancora recuperati, con rialzo impostato a zero. Il rigioco indipendente controlla 33.040 pose sui 24 percorsi recuperati. Negli otto casi inclinati ancora in errore, il ramo con colonne guidate respinge la discesa con un campione fuori vincolo. [Pilota con solo rialzo](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_tilt_recovery_lift_pilot.json)

La revisione successiva applica la stessa finestra angolare globale al pianificatore e alle colonne guidate. Al contatto, la finestra può includere l'inclinazione nota della base fino al limite di presa configurato. La cinematica misura l'angolo effettivo e il controllo della scena verifica separatamente le collisioni. La configurazione nominale conserva la finestra a zero gradi al contatto.

### Esito della campagna estesa di ripianificazione

La revisione `9e265e9` recupera **373/373 casi** che erano falliti nel rigioco a comandi fissi. Le prove usano la base nota al pianificatore, un rialzo di 0,5 mm nei casi inclinati e la quota nominale nei casi di solo errore verticale.

| Perturbazione da correggere | Scacchiera affollata | Depositi pieni | Totale |
|---|---:|---:|---:|
| Solo errore verticale | 8/8 | 8/8 | 16/16 |
| Inclinazione di 0,10°, con o senza errore verticale | 118/118 | 133/133 | 251/251 |
| Inclinazione di 0,20° | 54/54 | 52/52 | 106/106 |
| Totale | **180/180** | **193/193** | **373/373** |

Il controllo confronta ogni esito con il caso originario per percorso, trasformazione e collisione precedente. I 746 contatti coincidono con il bersaglio comandato alla precisione del rapporto. Restano entro 0,5 mm dal riferimento nominale, con inclinazione al contatto al massimo di 0,20°. Il rigioco indipendente controlla **767.282 pose**. Il planner usa almeno un percorso alternativo in 334 casi. Per riprodurre usare il comando di ripianificazione con `--grip-lift-mm .5` e la revisione indicata. La copertura riguarda i 16 percorsi e le trasformazioni della campagna. Tenuta reale della presa, errori combinati con imbardata e traslazione orizzontale e altre scene restano verifiche distinte. [Rapporto completo](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_tilt_recovery_compensated.json)

### Ripianificazione pilota con errori simultanei noti

Il pilota seleziona il primo caso respinto di ogni percorso per ciascuna delle due intensità di imbardata. Imposta gli scostamenti XY e l'imbardata nel profilo e applica inclinazione e dislivello tramite la correzione della base. Il rialzo sperimentale di 0,5 mm riprende il valore verificato nella campagna precedente. Ogni nuova sequenza viene rigiocata con l'errore originale nel modello indipendente.

Il pianificatore recupera **32/32 casi selezionati**, di cui 16 sulla tavola affollata e 16 da o verso depositi pieni. Il controllo verifica 65.556 pose e 64 contatti. L'errore rispetto al bersaglio comandato è zero alla precisione del rapporto. Quello rispetto al contatto nominale è 0,5 mm e l'inclinazione al contatto non supera 0,10°. Ventotto casi usano un percorso alternativo. Le interfacce Qt e web applicano insieme i parametri verificati. La matrice dei casi respinti comprende 196 casi, di cui 164 esterni al pilota.

Il comando è `python -m scripts.check_printed_compound_recovery --profile PROFILO.json --replays RIGIOCO.json --out RISULTATO.json --checkpoints CARTELLA --pilot`. Omesso `--pilot`, la campagna completa riusa i checkpoint con le stesse impostazioni. [Rapporto del pilota](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_compound_recovery_pilot.json)
