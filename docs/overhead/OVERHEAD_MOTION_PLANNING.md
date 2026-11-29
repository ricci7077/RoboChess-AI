# Pianificazione Overhead

## Recupero guidato dai vassoi rialzati

Quando il percorso diretto fallisce, il pianificatore può usare una delle alternative per ricostruire un percorso di deposito nel verso opposto. Il calcolo usa l'inventario previsto dopo il recupero per produrre i campioni di giunto del deposito. Poi controlla quei campioni in ordine inverso sulla scena effettiva di partenza. Ripete il controllo dei limiti, del contatto verticale, della continuità, delle collisioni e dei movimenti della pinza. Le azioni di presa e rilascio conservano le identità originali e lo stato finale del piano che le ha richieste.

Il raccordo diretto collega due posture sopra la sede. Se il raccordo è impossibile, il braccio può raggiungere la casella di destinazione e riusare a pinza vuota i campioni di avvicinamento al vassoio. La presa avviene nella posa di contatto del percorso di deposito. Il ritorno usa i campioni verificati a partire da quella posa. Le interpolazioni sono controllate di nuovo anche quando la geometria del pezzo nella scena differisce tra i due versi. L'alternativa è attiva nella simulazione Overhead con vassoi rialzati e un solo recupero dal deposito per piano.

Quattro prove di promozione con 32 identità originali, un pedone sulla settima traversa e una sola sede libera nel vassoio si arrestano prima del recupero. Gli arresti si verificano durante l'avvicinamento al pedone o il suo trasferimento nel deposito. Le configurazioni e i messaggi di arresto restano disponibili per il confronto. [Prove di promozione](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/reports/promotion_preflight_probe.json)

Il riferimento locale viene trasformato mediante `Rz(yaw) Rx(π)` più la traslazione del montaggio. La trasformazione agisce su giunti, TCP e ganasce. La gravità globale verso −Z corrisponde a +Z nel riferimento locale. La cinematica inversa trasforma il bersaglio nel riferimento locale e usa orientamenti e rami spalla-gomito coerenti con il verso globale della pinza. Il controllo verifica residuo cartesiano, margine articolare, continuità, capsule dei segmenti e collisioni fra pinza, pezzi, vassoi e struttura.

Overhead mantiene la verticale al contatto con il piano e usa una tolleranza che cresce allontanandosi dal contatto. Un arco campionato attorno all'asse può superare discontinuità di azimut quando il tratto diretto attraversa la zona centrale. La quota di trasporto è 158 mm con i vassoi alla quota 0. Il preflight scarta il percorso se il pezzo trasportato o i segmenti interferiscono. Il modello è cinematico e campionato. [Modello ROS del produttore](https://github.com/waveshareteam/roarm_ws/blob/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description/urdf/roarm_m3/roarm_m3.xacro)

## Presa del re da 95 mm

Con la quota sintetica di presa di 45 mm, il controllo del volume del polso può intersecare la corona del re prima che le dita raggiungano il contatto. Una presa virtuale a 58–60 mm ha consentito i trasferimenti d4–d5 e d4–h8 nelle prove mirate con un solo pezzo. Il percorso a1–b1 è ancora rifiutato per continuità nella discesa di arrivo. La quota di presa più alta richiede la misura della forma e della larghezza effettive del re e della presa sul pezzo reale.
