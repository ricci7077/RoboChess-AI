# Pianificazione e verifica del RoArm-M3-S · 0.4.3

## V42-01 · arrocco lungo del Nero

La partita riprodotta è `e4 e5 Nf3 Nc6 Nc3 Nf6 d3 d5 exd5 Nxd5 Nxd5 Qxd5 Be3 f5 Be2 Bd7 O-O`. La FEN prima dell'arrocco è `r3kb1r/pppb2pp/2n5/3qpp2/8/3PBN2/PPP1BPPP/R2Q1RK1 b kq - 3 9`. Il profilo predefinito dell'Anteprima 3 ha riprodotto il punto `(126, 270, 22) mm` e il rifiuto della discesa su d8 dopo 16 alternative. Il robot virtuale ha eseguito le risposte del Nero fino a Bd7. Il TCP iniziale dell'arrocco era `(126, 234, 155) mm`, roll +45°, presa aperta. La posizione Home sulla stessa scacchiera ha superato il preflight diretto. Le quote e l'inventario sono quelli della ricostruzione simulata. Il profilo esportato e il rilievo della sessione originale non erano disponibili.

Dopo il deposito del re in c8, il pianificatore trasporta la torre da a8 a d8 a quota sicura e scende a 22 mm. A posizione e assetto ricostruiti, le 73 soluzioni cinematiche del bersaglio con roll +45° sono tutte scartate dal controllo della scena. Una prova di isolamento sui solidi del simulatore ha trovato una posa libera a +45° eliminando soltanto l'alfiere d7 dalla copia diagnostica. A −45° la stessa prova ha isolato il re c8. A 0° e a +90° il controllo trova una posa libera con tutti i pezzi. Le prove di isolamento servono a spiegare il vincolo. Il percorso accettato mantiene la scena intera.

Il solutore ora prova 0° quando eredita un roll non neutro, prima dei detour sopra la quota sicura. Nel caso ricostruito completa il secondo tentativo alternativo con roll finale 0°, con re originale in c8, torre originale in d8 e 32 identità. Sono provati i quattro arrocchi e i due ordini disgiunti dei trasferimenti. Per una mossa composta l'esecuzione parte soltanto dopo la verifica dell'intera sequenza. Nel replay il minimo margine articolare campionato è 6,64° al polso durante la discesa del re su c8. L'archivio di riproduzione è `reports/v42-01-reconstructed.json`.

## Controlli e livelli di ricerca

1. Il preflight cartesiano verifica limiti, supporti, quota di trasporto, cilindri dilatati e trasferimenti di inventario. Il contatto intenzionale usa la posizione e la quota del sito configurato.
2. Le soluzioni di cinematica inversa sono confrontate per inclinazione, distanza dalla posa precedente e, nella ricerca, margine articolare e distanza da una configurazione singolare. Un piccolo insieme di traiettorie candidate è mantenuto nei campioni di ricerca.
3. Si tentano orientamenti consentiti e, quando occorre, waypoint alternativi sopra la quota sicura. La scelta limita gli spostamenti tra campioni, verifica il resto del movimento, controlla le collisioni e restituisce fase, pezzo e punto in caso di arresto.
4. Il percorso verifica capsule dei segmenti, impronta della base, dita, piano, pezzi e carico. Il rilascio include l'ingombro del pezzo mentre si aprono le dita. Il controllo all'aggancio considera ancora il pezzo sostenuto nella sua posizione iniziale. La risalita verifica il pezzo trasportato. Nessuna soglia di collisione è stata ridotta.
5. I campioni di riferimento sono a massimo 12 mm sul percorso cartesiano e con suddivisioni da massimo 5° tra giunti, includendo il punto medio. Velocità e accelerazione del simulatore sono configurabili. Questa discretizzazione e i volumi conservativi non forniscono una prova continua sui solidi CAD del prodotto. RRT-Connect e A* rimangono possibili approfondimenti per casi che mostrino un vantaggio riproducibile.

## Provenienza delle quote

| Categoria | Evidenza |
|---|---|
| Dichiarato da Waveshare | RoArm-M3-S e Pro hanno 5 assi più apertura della pinza. Il produttore indica diametro operativo di circa 1 m e carico di 0,2 kg a 0,5 m. Configurazione dei servo e massa differiscono tra S e Pro. Questi dati non garantiscono una posa verticale su ogni casella. |
| Derivato da ROS | Catena fissata a `40dbd84b553695212fab713e8465f817ba95454d`, lunghezze in mm e angoli del modello in radianti. Valori chiave 70,1 / 51,959 mm per la base, 236,815 / 30,002 mm per il primo segmento, 144,586 mm per l'avambraccio, 53,653 / 15,147 mm per il polso e TCP 115,428 mm. Test indipendenti confrontano cinematica diretta e inversa. |
| Ricavato dalla mesh | Inviluppo di base `(-56, -40,8, -71,1)` a `(42,522, 40,8, 1,5)` mm rispetto al primo asse. |
| Stimato dal profilo | Capsule dei link, larghezza della pinza, spessori, geometria dei pezzi, quote di presa, rigidezza del montaggio e volumi dei vassoi. |
| Da misurare | TCP effettivo, zeri firmware, apertura utile e profilo delle dita sotto carico, forza di presa, ripetibilità, serraggio, ingombri di cavi e servo, arresto fisico. |

Nel modello i limiti dei cinque assi sono ±180° alla base, ±90° alla spalla, circa −57,3°/+169,0° al gomito, ±90° al polso e ±180° in rotazione pinza. L'apertura usa una sesta coordinata virtuale. Prima del collaudo vanno confrontati segni, zeri e corsa effettiva con firmware e montaggio. Il codice usa radianti e millimetri. I valori ROS e quelli di interfaccia vanno convertiti dal rispettivo riferimento.

Fonti primarie consultate: [Specifica Waveshare](https://docs.waveshare.net/RoArm-M3/), [confronto S e Pro](https://docs.waveshare.net/RoArm-M3/FAQ/), [xacro alla revisione del modello](https://github.com/waveshareteam/roarm_ws/blob/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description/urdf/roarm_m3/roarm_m3.xacro), [SDK ufficiale](https://github.com/waveshareteam/waveshare_roarm_sdk).
