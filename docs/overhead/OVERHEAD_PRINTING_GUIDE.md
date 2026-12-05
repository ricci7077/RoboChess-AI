# Preparazione dei provini e verifica di stampa

STL in millimetri e 3MF con unità esplicita. Aprire i moduli su un progetto sperimentale nello slicer previsto per ciascuna macchina. Il CSV riporta quotatura, compatibilità geometrica, orientamento iniziale, ugello e stime. Verificare orientamento del foro e degli strati, pareti, linee su incastri, necessità di brim e supporti, collisioni con le zone proibite e ritiro effettivo. Per i provini dimensionali il punto di partenza è ugello 0,4 mm, strato 0,2 mm, quattro pareti e 25% di riempimento. Queste impostazioni riguardano i campioni dimensionali.

Le tolleranze di prova sono 0,20, 0,35 e 0,50 mm per lato. Registrare filamento, lotto, condizioni, gioco inserito, forza di sfilamento e cambiamento del gioco dopo ripetizioni. Le impostazioni di sezioni portanti e carichi richiedono prove dedicate. Il progetto include 3MF geometrici con parti singole. La disposizione, i supporti e i tempi finali richiedono lo slicer della macchina. [Distinta](OVERHEAD_BILL_OF_MATERIALS.md)

## Preparazione per le quattro macchine

| Configurazione | Preparazione del progetto nello slicer |
|---|---|
| Voron 350 | Selezionare in OrcaSlicer il profilo locale effettivo. Confermare Z e camera della macchina assemblata. Controllare gli appoggi delle traverse, le pareti dei giunti e la direzione degli strati. |
| Creality K2 | Selezionare la K2 effettiva in Creality Print. Usare la variante esatta e verificare l'interferenza con brim e supporti dei moduli laterali. |
| Bambu Lab A1 Mini | Selezionare A1 Mini e ugello reale in Bambu Studio. Usare per dime e provini un materiale consentito dalle condizioni di una macchina aperta. |
| Flashforge AD5X | Usare il profilo AD5X effettivamente installato nello slicer indicato per la macchina. Controllare la planarità dei vassoi e l'ingombro con eventuale brim. |

Per tutti i progetti importare in millimetri e verificare almeno una quota nota prima di salvare. Se l'importazione 3MF non offre una corrispondenza delle impostazioni, importare STL e applicare il profilo locale. Nessun file 3MF del progetto trasferisce impostazioni validate. Se l'AD5X non è disponibile nella configurazione di FlashPrint, usare il software previsto dal produttore per quella configurazione. Limitare i valori di strato, pareti e riempimento indicati alla prova dimensionale. Nella distinta le impostazioni portanti e i supporti restano da definire, in attesa di un processo verificabile.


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

La prova su Windows con OrcaSlicer portatile 2.5.2 importa tutti i 26 piatti e verifica ingombro, posizione, numero di triangoli e presenza di ciascuna delle 244 copie. Lo scarto massimo sugli estremi degli ingombri è 0,000006714 mm. Il riordino predefinito ha spostato gli oggetti del piatto A1 Mini del nervato. La prova geometrica usa `--arrange 0`. Per riprodurla, usare `python -m scripts.check_printed_plates_orca hardware/overhead/full_3d_printed --orca ESEGUIBILE --scratch CARTELLA_TEMPORANEA --out RAPPORTO_JSON`. La prova riguarda l'importazione CLI e lascia da verificare l'interfaccia, i preset, lo slicing e il processo FDM. [Esiti per piatto](../../hardware/overhead/full_3d_printed/reports/three_mf_plate_orca_validation.json) · [Distribuzione portatile ufficiale](https://github.com/OrcaSlicer/OrcaSlicer/releases/tag/v2.5.2)
