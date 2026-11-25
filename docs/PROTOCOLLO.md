# Collegamento RoArm-M3-S

Il modulo `robochess.protocol` offre lo stesso controller articolare su tre trasporti. `JointArm()` usa la memoria del processo. Le fabbriche `JointArm.usb` e `JointArm.wifi` richiedono rispettivamente una porta o un indirizzo IP esplicito, un profilo articolare e il consenso al collegamento. L'interfaccia di gioco usa il simulatore geometrico. L'adattatore articolare è destinato al successivo collaudo al banco.

| Operazione | Protocollo | Verifica |
|---|---|---|
| Leggere lo stato | Richiesta T105, risposta T1051 | XYZ in mm, sei angoli in rad, carichi, coppia abilitata su ogni servo, tensione in centesimi di volt |
| Eseguire un passo | T102, campi `base shoulder elbow wrist roll hand spd acc` | Prima della scrittura controlla stato, limiti e distanza dall'assetto letto. Dopo la scrittura interroga i sei giunti fino alla tolleranza o al timeout |
| USB | JSON ASCII seguito da LF a 115200 baud | Timeout di lettura e scrittura. Scarto di eco e messaggi d'avvio. Nessuna ritrasmissione del movimento |
| Wi-Fi | HTTP GET con obiettivo `/js` e parametro `json` codificato | Connessione diretta, stato HTTP, limite sulla dimensione e timeout socket. Reindirizzamenti respinti |

Waveshare descrive gli angoli in radianti e le unità della modalità articolare. Il parametro di velocità è in passi/s, con 4096 passi/giro. Un'unità di accelerazione vale 100 passi/s². Il programma richiede valori interi positivi per entrambe le impostazioni, perché lo zero seleziona le prestazioni massime. Le escursioni di comando sono quelle della tabella in radianti M3 con pinza. Il profilo può restringerle per ciascun asse. [Protocollo M3 e tabella dei giunti](https://docs.waveshare.net/RoArm-M3/JSON-Command-Control/) · [Campi di comando e risposta](https://www.waveshare.com/wiki/RoArm-M3-S_Robotic_Arm_Control) · [Schema HTTP e UART](https://www.waveshare.com/wiki/RoArm-M3)

## Prova offline

Dalla radice del progetto con l'ambiente virtuale attivo:

```powershell
python -m pytest -q tests/test_protocol.py
```

Il seguente frammento esercita il banco in memoria, compreso il consenso al singolo comando.

```python
from robochess.protocol import JointArm

arm = JointArm()
try:
    target = list(arm.feedback().joints_rad)
    target[0] += 0.05
    reached = arm.move_joints(target, speed=40, acceleration=4, authorized=True)
    print(reached.joints_rad)
finally:
    arm.close()
```

Il doppio di trasporto aggiorna gli angoli a ogni comando e restituisce XYZ sintetiche fisse. Il simulatore grafico mostra invece la geometria cartesiana del gioco. Le soglie di esempio su corrente di carico, tensione, incrementi e velocità appartengono al profilo virtuale. Il campo di carico è confrontato nelle unità grezze documentate dal firmware.

## Errori e supervisione

Un arresto software inibisce il passo successivo e interrompe l'attesa di posizione. Un comando già trasmesso o in trasmissione può terminare sul controller. Pericolo immediato o perdita del collegamento richiedono l'arresto fisico e la messa in sicurezza del carico. Un quadro con alimentazione insufficiente, sovraccarico, coppia disattivata, dati incoerenti o posizione non raggiunta rende persistente il blocco. Il firmware può avere ulteriori guasti che la risposta T1051 non espone.

Dopo verifica dell'operatore, `recover(scene_verified=True)` legge di nuovo lo stato e riarma soltanto con telemetria valida. Per un cavo scollegato, chiudere il trasporto e autorizzare una nuova sessione. I comandi di posa non sono riprodotti. Su USB l'eventuale telemetria spontanea non contiene un identificativo transazionale. L'arrivo di una risposta valida e l'accordo fotografico con la scena vanno verificati al banco. Il feedback articolare conferma una posa entro la tolleranza. Verificare separatamente presa e deposizione con la webcam.

Per M11–M12 rilevare con supervisione il rapporto tra i riferimenti della tavola e i giunti, il volume occupato da braccio e pinza durante il percorso, la risposta allo stop, la ripetibilità delle pose e il carico di ciascun pezzo. Registrare le soglie di `JointLimits` misurate, il firmware e i risultati di ogni prova. Un target articolare valido può portare il braccio a urtare tavola o ostacoli. Il trasporto da solo non costruisce né valida una traiettoria fisica. La mossa automatica sul banco dipende dal collaudo del modello e dallo stato autorizzato della postazione.
