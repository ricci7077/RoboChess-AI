# Preparazione del banco fisico

## Checklist prima di qualunque attivazione fisica

Registrare revisione e seriale del braccio, alimentatore, pinza, piastra e serraggio, quote del piano, orientamento e accessibilità dell'arresto. In una sessione separata e autorizzata misurare zeri dei giunti, TCP, apertura utile, quote di presa e dispersione su più tentativi. Calibrare tre centri della tavola. Solo dopo il verbale statico procedere per gradi con un pezzo in zona libera e poi con ostacoli e vassoi. La 0.4.3 verifica il software mediante doppi e simulazione.

M11–M13 restano in attesa di acquisto, autorizzazione e supervisione. La modalità di gioco comanda il simulatore. L’interfaccia indica la connessione fisica disabilitata.

1. Raccogliere scheda, firmware, calibro, geometria del tavolo e misure complete dei sei pezzi, vassoi e supporto. Misurare il diametro nel punto di presa. Fotografare la tavola vuota e la disposizione iniziale in luce fissa.
2. Fissare la base al banco, verificare ingombri, fissaggio e cablaggi. Definire una zona libera con sezionamento fisico dell’alimentazione accessibile e un modo per sostenere braccio e carico in caso di perdita di coppia.
3. Con autorizzazione e supervisione, iniziare dalla telemetria. Stabilire unità, riferimenti firmware e ROS, segni, zero dei giunti e trasformazione TCP. Ripetere la misura di a1, h1 e a8 e verificare a campione i centri interni e h8.
4. Verificare risposta all’arresto, disconnessione e recupero prima di qualunque prova di gioco. Qualificare una posa alla volta a velocità ridotta. Provare prima senza pezzo, poi con un pezzo leggero, poi vicino ai vicini e nei depositi. Registrare errore e ripetibilità in tre assi.
5. Validare tutte le zone con le pose insegnate, firmare i risultati e ottenere autorizzazione separata per una partita supervisionata. Dopo un arresto fisico controllare pezzi, pinza e posa prima di riabilitare il sistema.

L’arresto software sospende i comandi e può lasciare un movimento già accettato dal firmware in esecuzione. Il sezionamento fisico e il collaudo sotto supervisione hanno procedure dedicate. [Protocollo e banco offline](../PROTOCOLLO.md) · [Manuale del produttore](https://docs.waveshare.net/RoArm-M3/)

Per la 0.3.0 misurare l'altezza di fissaggio dal riferimento ROS e il vano sotto la superficie di gioco. Controllare separatamente staffa, pressacavo e morsetto. Disporre due vassoi condivisi per 30 originali non-re. Verificare rilascio e recupero a vuoto, con vassoi parzialmente occupati e con il massimo affollamento. Provare anche il ritiro di un pedone seguito dal recupero di un pezzo catturato. Registrare il diametro nei punti di presa e controllare manualmente tipo, colore e identità durante la promozione.

## Preparazione per 0.5.0

1. Verificare revisione, documentazione, montaggio, alimentazione e arresto fisico.
2. Con autorizzazione e supervisione, collegare una sola interfaccia e leggere stato, errori e riferimenti dei giunti. Provare timeout e disconnessione con procedura concordata.
3. Misurare corsa e posizione della pinza, spazio di lavoro, riferimenti a1/h1/a8 e quota della camera. Confermare corrispondenza fra coordinate ROS e firmware.
4. Verificare una presa e una casella a bassa velocità. Proseguire alle 64 caselle, ai depositi e al recupero dopo errore. Inquadrare il banco dopo aver spostato il braccio nella posa di osservazione autorizzata.
5. Confermare arresto e posizione dopo ogni prova. Eseguire una partita soltanto con un nuovo verbale e autorizzazione.

I test 0.4.0 si fermano ai doppi e al simulatore. Il protocollo fisico va verificato a ogni cambio di revisione. [Requisiti della camera](../visione/CAMERA_REQUIREMENTS.md)
