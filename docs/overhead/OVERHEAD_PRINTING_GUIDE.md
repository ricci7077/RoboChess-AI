# Preparazione dei provini e verifica di stampa

STL in millimetri e 3MF con unità esplicita. Aprire i moduli su un progetto sperimentale nello slicer previsto per ciascuna macchina. Il CSV riporta quotatura, compatibilità geometrica, orientamento iniziale, ugello e stime. Verificare orientamento del foro e degli strati, pareti, linee su incastri, necessità di brim e supporti, collisioni con le zone proibite e ritiro effettivo. Per i provini dimensionali il punto di partenza è ugello 0,4 mm, strato 0,2 mm, quattro pareti e 25% di riempimento. Queste impostazioni riguardano i campioni dimensionali.

Le tolleranze di prova sono 0,20, 0,35 e 0,50 mm per lato. Registrare filamento, lotto, condizioni, gioco inserito, forza di sfilamento e cambiamento del gioco dopo ripetizioni. Le impostazioni di sezioni portanti e carichi richiedono prove dedicate. Il progetto include 3MF per parti singole e piatti geometrici già disposti. I supporti e i tempi finali richiedono lo slicer della macchina. [Distinta](OVERHEAD_BILL_OF_MATERIALS.md)

## Preparazione per le quattro macchine

| Configurazione | Preparazione del progetto nello slicer |
|---|---|
| Voron 350 | Selezionare in OrcaSlicer il profilo locale effettivo. Confermare Z e camera della macchina assemblata. Controllare gli appoggi delle traverse, le pareti dei giunti e la direzione degli strati. |
| Creality K2 | Selezionare la K2 effettiva in Creality Print. Usare la variante esatta e verificare l'interferenza con brim e supporti dei moduli laterali. |
| Bambu Lab A1 Mini | Selezionare A1 Mini e ugello reale in Bambu Studio. Usare per dime e provini un materiale consentito dalle condizioni di una macchina aperta. |
| Flashforge AD5X | Selezionare il profilo AD5X in Flash Studio Desktop o OrcaSlicer. Controllare la planarità dei vassoi e l'ingombro con eventuale brim. |

Per tutti i progetti importare in millimetri e verificare almeno una quota nota prima di salvare. Se l'importazione 3MF non offre una corrispondenza delle impostazioni, importare STL e applicare il profilo locale. Nessun file 3MF del progetto trasferisce impostazioni validate. Per l'AD5X Flashforge indica Flash Studio Desktop o OrcaSlicer. FlashPrint è elencato per altre macchine della serie. La tabella indica il software da valutare per ciascuna macchina. [Guida Flashforge](https://www.flashforge.com/pt/blogs/news/what-slicers-are-compatible-with-flashforge) · [Specifiche Creality K2](https://www.creality.com/support/k2-series-3d-printer) · [Guida Bambu Lab A1 Mini](https://cdn1.bambulab.com/documentation/quick-start-f507128172bdf/Quick%20start%20guide%20-%20A1%20mini-EN.pdf#page=14) Limitare i valori di strato, pareti e riempimento indicati alla prova dimensionale. Nella distinta le impostazioni portanti e i supporti restano da definire, in attesa di un processo verificabile.


## Rotazione e materiale nella distinta esportata

La distinta usa la base del modello esportato sul piano XY. Il campo `plate_rotation_deg` indica la rotazione richiesta attorno a Z per rispettare l'ingombro della macchina assegnata. Un valore di 0 conserva l'orientamento del file. Il valore 90 scambia larghezza e profondità. Il file `slicer_profiles/geometric_only.json` raggruppa tipi, quantità e rotazioni per tutte e quattro le macchine. I parametri della macchina selezionata provengono dal profilo effettivamente impostato nel configuratore. Le altre macchine usano i valori del progetto.

Nella distinta, `material_status` confronta il materiale candidato con i materiali dichiarati per la macchina. `mass_reference_material` identifica il materiale usato per stimare il peso. Quando i due materiali differiscono, come per i vassoi in PETG nello scenario di massa ASA, i grammi restano quelli dello scenario di riferimento. Slicing, pareti portanti e supporti devono ancora essere verificati sulla macchina effettiva.


## Verifica indipendente dei file 3MF

Il lettore ufficiale Lib3MF 2.5.0 apre in modalità rigorosa tutti i 217 file. Ogni file dichiara i millimetri, contiene un solo oggetto da fabbricare e una mesh chiusa e orientata. Per 209 tipi delle sette distinte, il verificatore confronta dimensioni e triangoli con gli export e reimporta anche gli STEP. Gli altri otto file sono i provini separati di giunzione e webcam. Un file di prova con mesh valida e sezione di produzione vuota viene rifiutato. [Verifica per file](../../hardware/overhead/full_3d_printed/reports/three_mf_strict_validation.json) · [Lettore del consorzio](https://github.com/3MFConsortium/lib3mf)

Con Lib3MF disponibile nell'ambiente Python, aggiungere `--reference-3mf` al verificatore. La verifica riguarda l'importazione della geometria. Le prove nei singoli slicer e il processo FDM restano da eseguire.

```powershell
.\.venv\Scripts\python -m scripts.check_printed_exports hardware/overhead/full_3d_printed --reference-3mf --out .local/cad-verifica-lib3mf.json
```

## Coordinate geometriche dei piatti

Il comando `python -m scripts.printed_plate_layout --project PERCORSO_VARIANTE --out PERCORSO_JSON` rigenera le coordinate dagli STL binari e dalla distinta. I file `reports/geometric_plate_layout.json` indicano le copie da collocare su ogni piatto, la stampante, il materiale candidato e la rotazione della distinta. Le coordinate X e Y indicano l'angolo inferiore sinistro dell'ingombro del pezzo dopo la rotazione. Il calcolo arrotonda gli ingombri verso l'alto al centesimo di millimetro e riserva 4 mm fra ingombri, oltre al margine configurato. La disposizione esclude i provini.

La disposizione è geometrica. Zone vietate della macchina, brim, supporti, preparazione del piatto e durata richiedono la verifica nello slicer effettivo. Il comando produce un JSON di coordinate e non genera G-code. [Disposizione a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/geometric_plate_layout.json)

## Piatti 3MF con gli oggetti già disposti

Il comando `python -m scripts.printed_plate_3mf --project PERCORSO_VARIANTE --out CARTELLA` rigenera i piatti nella disposizione verificata. Le cartelle `slicer_profiles/geometric_plates` contengono 13 piatti per il nervato e 13 per la versione a due quote. Ogni copia resta un oggetto separato identificato nel file. La trasformazione la posiziona in millimetri secondo il JSON. Il titolo identifica stampante e materiale candidato.

I file sono 3MF geometrici. La configurazione effettiva di macchina, ugello, materiale, supporti e brim va applicata nello slicer. Il riordino automatico può cambiare le coordinate. In OrcaSlicer preservare la disposizione verificata con `--arrange 0` nella prova a riga di comando e controllare il posizionamento quando si usa l’interfaccia grafica. Lib3MF 2.5.0 importa tutti i 26 piatti in modalità rigorosa, con 244 copie, coordinate verificate e mesh orientate. [Risultati](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_strict_validation.json) · [Specifica 3MF Core](https://3mf.io/wp-content/uploads/sites/55/2025/02/3MF_Core_Specification_v1.3.0.pdf#page=15)

La prova su Windows con OrcaSlicer portatile 2.5.2 importa tutti i 26 piatti e verifica ingombro, posizione, numero di triangoli e presenza di ciascuna delle 244 copie. Lo scarto massimo sugli estremi degli ingombri è 0,000006714 mm. Il riordino predefinito ha spostato gli oggetti del piatto A1 Mini del nervato. La prova geometrica usa `--arrange 0`. Per riprodurla, usare `python -m scripts.check_printed_plates_orca hardware/overhead/full_3d_printed --orca ESEGUIBILE --scratch CARTELLA_TEMPORANEA --out RAPPORTO_JSON`. Questa prova verifica l’importazione CLI. La prova di slicing nominale è riportata nella sezione dedicata. [Esiti per piatto](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_orca_validation.json) · [Distribuzione portatile ufficiale](https://github.com/OrcaSlicer/OrcaSlicer/releases/tag/v2.5.2)

Anche Bambu Studio 2.9.2.62 apre e riesporta i due piatti A1 Mini con il riordino disattivato. La rilettura di ciascun progetto con Lib3MF conferma 15 copie, coordinate e numero di triangoli. La rilettura dei file prodotti da Bambu Studio segnala attributi e metadati che il lettore Core non riconosce. [Prova di andata e ritorno](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_bambu_validation.json)

## Slicing nominale offline

In OrcaSlicer 2.5.2 sono stati calcolati i 26 piatti con ugello nominale da 0,4 mm, strato da 0,2 mm, piano PEI testurizzato e riordino disattivato. I profili di riferimento usano PETG su A1 Mini e AD5X e ASA su K2 e Voron. I preset Standard usano due pareti su A1 Mini, K2 e AD5X e tre su Voron, riempimento 15% e supporti disattivati. Queste impostazioni descrivono il calcolo di riferimento. La scelta dei parametri per i pezzi portanti richiede prove meccaniche e di stampa.

Con i preset originali OrcaSlicer conclude il calcolo di 22 piatti. I quattro piatti della K2 vengono fermati dal preset macchina, che imposta a 30 mm la retrazione durante il taglio mentre la CLI ammette 10–18 mm. Ripetendo il calcolo monomateriale con 18 mm per la sola diagnosi offline, vengono calcolati tutti e quattro. La prova distinta in Creality Print 7.3.3 con il preset ASA K2 si ferma nella CLI per un'associazione incompleta fra filamento e ugello. Il valore della diagnosi resta fuori dai profili di consegna. L'avviso sulla temperatura del piano compare per tutti i sei piatti A1 Mini e AD5X. [Risultati e profili](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_nominal_slicing.json) · [Segnalazione OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer/issues/17996)

Il controllo somma gli oggetti presenti nelle anteprime del primo strato. OrcaSlicer dichiara gli oggetti all'interno del volume nominale di ciascun piatto. Gli output della prova sono temporanei. L'archivio contiene i 3MF geometrici e le evidenze numeriche. Restano da verificare piano, ugello, materiale, supporti, pareti strutturali e condizioni reali delle quattro macchine.


### Percorso STL per Creality Print

Creality Print 7.3.3 rifiuta ancora il 3MF geometrico nella CLI con codice −51, anche indicando manualmente il primo ugello o usando la modalità di associazione automatica confrontata. Lo stesso programma conclude il calcolo offline di tutti e quattro i layout K2 quando riceve un STL con i due solidi nelle posizioni relative del 3MF. La prova usa i preset inclusi per Creality K2 da 0,4 mm, strato Standard da 0,20 mm e ASA generico. Il convertitore `python -m scripts.printed_plate_stl PIATTO.3mf --out PIATTO.stl` conserva le coordinate e i triangoli delle copie nello STL raggruppato. In Creality Print i due solidi sono gestiti come un oggetto e il programma può spostare il gruppo sul piatto. Il fascicolo contiene i quattro STL con gli stessi SHA-256 dei file usati nella prova. Si trovano in `slicer_profiles/creality_k2_stl` per ciascuna variante. I percorsi utensile della diagnosi restano temporanei. [Piatti STL del nervato](../../hardware/overhead/full_3d_printed/variants/nervato/slicer_profiles/creality_k2_stl) · [Piatti STL dei vassoi a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/slicer_profiles/creality_k2_stl) · [Risultati per piatto](../../hardware/overhead/full_3d_printed/reports/creality_k2_grouped_stl_validation.json)
## Distinta dei parametri nominali per copia

Per i due telai nervati, il CSV `nominal_slicing_by_copy.csv` collega ciascuna copia al suo piatto 3MF, alle coordinate, alla rotazione, alla macchina e ai preset usati nella prova OrcaSlicer. Include quota strato, pareti, riempimento, supporti, tolleranza d'incastro e avvisi del piatto. La massa della singola copia e le ore per la quantità indicata provengono dalla stima volumetrica della distinta CAD. Gli esiti dello slicer restano aggregati per piatto. Campo `plate_diagnostic=True` per i quattro piatti K2 calcolati con la correzione diagnostica. Tutti i parametri sono di prova.

Il comando `python -m scripts.printed_slicing_trace --project CARTELLA_VARIANTE --out RISULTATO.csv` confronta l'hash di ogni 3MF con il rapporto di slicing e verifica tutte le identità delle copie rispetto alla distinta. Copre i 26 piatti delle due varianti e 244 copie. I provini separati usano le istruzioni della prima sezione di questa guida. [CSV nervato](../../hardware/overhead/full_3d_printed/variants/nervato/bill_of_materials/nominal_slicing_by_copy.csv) · [CSV con vassoi a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/bill_of_materials/nominal_slicing_by_copy.csv)
