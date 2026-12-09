# Banco di lavoro

RoArm-M3-S, ESP32, cinque assi e pinza, seriale USB e rete Wi-Fi. La documentazione descrive il controllo JSON e la seriale a 115200 baud. La scheda commerciale indica una ripetibilità unidirezionale di circa ±5 mm a parità di carico. Questo dato richiede prove di centraggio sulla singola casella. [Wiki](https://www.waveshare.com/wiki/RoArm-M3) · [Prodotto](https://www.waveshare.com/roarm-m3.htm) · [Comandi M3-S](https://www.waveshare.com/wiki/RoArm-M3-S_Robotic_Arm_Control)

Dati di progetto forniti: tavola nominale 310 × 310 mm, otto caselle da 36 mm per lato (area di gioco 288 mm), pezzi Staunton. Misurare margine, altezza, diametro e quota di presa di ciascun tipo, posa e inclinazione del piano, i due depositi condivisi. Installare la webcam in alto e calibrare sull'area di gioco.

M11–M13 sono bloccate perché il RoArm-M3-S deve essere acquistato. Il riferimento ROS del simulatore e le coordinate dei comandi firmware richiedono la verifica della corrispondenza prima di comandare una posa. [Modello virtuale](../SIMULAZIONE.md) · [Protocollo](../PROTOCOLLO.md)

La campagna 0.3.0 include dieci passi di casella, Dal Negro A e Dal Negro B, e confronta montaggi e accesso ai depositi con tre livelli di occupazione. [Rapporto d’acquisto](HARDWARE_COMPATIBILITY.md) · [Guida al banco supervisionato](HARDWARE_SETUP.md)

Collaudo supervisionato: fissare braccio e piano, liberare e delimitare l'area; rendere accessibile l'interruzione fisica di alimentazione e sostenere il braccio contro la caduta. Con autorizzazione, verificare firmware e sola telemetria. Misurare limiti, offset e ripetibilità. Provare arresto e recupero a velocità ridotta con spazio libero. Provare singoli avvicinamenti senza pezzi, con pezzo leggero e poi con pezzi adiacenti e depositi. Registrare errori, margini e configurazione. Autorizzare separatamente la partita reale dopo accettazione. In caso di guasto interrompere il ciclo, accertare fisicamente la scena, ripristinare posizione e calibrazione prima di ogni nuova abilitazione.

La base usa l'inviluppo dei vertici STL nel riferimento `base_link`. Nei profili le configurazioni sono riferite alla superficie della tavola. Staffa, morsetto, offset, cavo e ingombro sotto piano sono da dimensionare sul banco. [Modello ROS ufficiale](https://github.com/waveshareteam/roarm_ws/tree/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description)

La 0.4.0 esercita il driver JSON, seriale e Wi-Fi tramite doppi locali. La documentazione ufficiale Waveshare descrive il modello a cinque assi e pinza e la diagnostica. Per la camera e gli ingombri seguire i due rapporti. [Manuale Waveshare](https://docs.waveshare.net/RoArm-M3/) · [FAQ ufficiali e diagnosi](https://docs.waveshare.net/RoArm-M3/FAQ/) · [Telecamera](../visione/CAMERA_REQUIREMENTS.md) · [Raccomandazione](PURCHASE_RECOMMENDATION.md)

## Politica hardware

La sorgente video e il backend di inferenza sono distinti. Default riproduce ONNX Runtime CPU con due thread per ChessQ; gli altri modelli usano i backend locali documentati. L’accelerazione automatica usa il backend distribuito e verificato. Il pacchetto Windows richiede risorse standard della piattaforma x64. Non è stato validato un provider GPU alternativo. La diagnostica riporta CPU logiche, consumo CPU del processo, risoluzione, frequenze e latenza. La modalità fisica assistita richiede webcam e Stockfish e usa movimentazione manuale. Il robot reale richiede il collaudo separato già previsto.
