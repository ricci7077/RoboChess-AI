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
