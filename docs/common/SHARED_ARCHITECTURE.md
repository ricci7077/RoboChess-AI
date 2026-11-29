# Architettura condivisa

La baseline `baseline-desktop-0.4.3` punta a `5063e35`. I riferimenti di partita sono espressi in millimetri nel mondo della tavola e le coordinate articolari del RoArm sono espresse in radianti.

| Categoria | Proprietà e codice | Evidenze |
|---|---|---|
| CORE | Regole e archivio in `game.py`, Stockfish, inventario con 32 identità e promozioni, partita assistita, componenti Qt e protocollo di base | Marcatori `core`, `robotics_common`, `integration`. Le partite fisiche assistite usano replica manuale |
| VISION | Webcam, OpenCV, ChessQ Lite V6, modelli precedenti e calibrazione ottica | Marcatore `vision`. L'ottica simulata del banco ha evidenze indipendenti |
| DESKTOP | Montaggio appoggiato, quote predefinite, parametri, geometria di presa, Home, suite e rapporti originari | Marcatore `desktop` e [rapporti Desktop](../desktop/DESKTOP_TEST_REPORT.md) |
| OVERHEAD | Riferimento invertito, profilo 500 mm, parcheggio, volumi della struttura, vincoli di presa e percorsi attorno all'asse | Marcatore `overhead` e [rapporti Overhead](../overhead/OVERHEAD_TEST_REPORT.md) |

La catena ROS, gli algoritmi generali di collisione, il pianificatore e l'inventario sono usati tramite interfacce comuni. Il profilo seleziona il modello articolare e i vincoli di esecuzione. Le coordinate di presa, le caratteristiche dei pezzi, i vassoi e i risultati mantengono il relativo identificatore. La lettura di un profilo precedente senza identificatore è interpretata come Desktop per compatibilità. Un file che dichiara una modalità diversa genera un errore al caricamento. Le preferenze salvano due profili separati.

Il selettore Hardware e la vista web su **127.0.0.1** convergono sulla stessa operazione eseguita sul thread Qt. Il server parte su richiesta e chiude con l'applicazione. Il cambio aspetta la conclusione dei lavori in corso e crea una nuova sessione con il profilo selezionato. Gli archivi Desktop e Overhead vengono aperti nella modalità rispettiva.
