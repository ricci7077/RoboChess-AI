# Pianificazione Overhead

Il riferimento locale viene trasformato mediante `Rz(yaw) Rx(π)` più la traslazione del montaggio. La trasformazione agisce su giunti, TCP e ganasce. La gravità globale verso −Z corrisponde a +Z nel riferimento locale. La cinematica inversa trasforma il bersaglio nel riferimento locale e usa orientamenti e rami spalla-gomito coerenti con il verso globale della pinza. Il controllo verifica residuo cartesiano, margine articolare, continuità, capsule dei segmenti e collisioni fra pinza, pezzi, vassoi e struttura.

Overhead mantiene la verticale al contatto con il piano e usa una tolleranza che cresce allontanandosi dal contatto. Un arco campionato attorno all'asse può superare discontinuità di azimut quando il tratto diretto attraversa la zona centrale. La quota di trasporto è 158 mm con i vassoi alla quota 0. Il preflight scarta il percorso se il pezzo trasportato o i segmenti interferiscono. Il modello è cinematico e campionato. [Modello ROS del produttore](https://github.com/waveshareteam/roarm_ws/blob/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description/urdf/roarm_m3/roarm_m3.xacro)

## Presa del re da 95 mm

Con la quota sintetica di presa di 45 mm, il controllo del volume del polso può intersecare la corona del re prima che le dita raggiungano il contatto. Una presa virtuale a 58–60 mm ha consentito i trasferimenti d4–d5 e d4–h8 nelle prove mirate con un solo pezzo. Il percorso a1–b1 è ancora rifiutato per continuità nella discesa di arrivo. La quota di presa più alta richiede la misura della forma e della larghezza effettive del re e della presa sul pezzo reale.
