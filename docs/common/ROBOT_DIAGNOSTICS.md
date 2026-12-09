# Connessione e diagnostica robot · Fase 4A

## Provare l'emulatore

1. Avvia `Avvia RoboChess.cmd` e scegli Desktop, Full 3D Printed o Hybrid in **Hardware**.
2. Apri **Connessione e diagnostica robot**, seleziona **Emulatore locale**, poi premi **Collega** e **Leggi feedback**. Lo stesso pannello è disponibile dal collegamento omonimo in **Vista web locale**. Le due interfacce condividono connessione, ultimo campione e registro.
3. Usa **Scenario emulato** per provare una risposta ritardata di 120 ms, un timeout di 300 ms, una risposta incompleta o la perdita del collegamento. Il timeout e la risposta incompleta eliminano il campione precedente e consentono una nuova lettura. Dopo una perdita, scegli **Normale** e premi **Collega** per aprire una nuova sessione.
4. In **Teach & Playback** muovi il braccio virtuale, fermalo nella posa desiderata e seleziona il riferimento. Usa **Registra da emulatore** oppure **Aggiorna da emulatore** sulle pose già presenti. L'acquisizione richiede una nuova lettura valida e verifica gli angoli, la coerenza delle coordinate e gli ingombri sul banco. Salva il profilo e usa l'anteprima o la riproduzione virtuale esistente.

## Protocollo e unità

La comunicazione documentata è seriale USB/UART bidirezionale a 115200 baud. L'esempio Python del produttore usa i valori PySerial predefiniti per dimensione del byte, parità e bit di stop (8N1), con RTS e DTR bassi e richiesta JSON terminata da LF. Il trasporto diagnostico usa un timeout di lettura e scrittura, ignora i messaggi di avvio e l'eco e accetta una risposta di tipo T1051. [Scheda RoArm-M3](https://www.waveshare.com/wiki/RoArm-M3) · [Guida UART Waveshare](https://www.waveshare.com/wiki/RoArm-M3-S_Python_UART_Communication_Control) · [Parametri predefiniti PySerial](https://pyserial.readthedocs.io/en/latest/pyserial_api.html)

| Campo | Significato |
|---|---|
| `T=105` → `T=1051` | Richiesta e risposta di sola lettura |
| `x y z` | Posizione dell'utensile, in mm |
| `b s e t r g` | Sei angoli, in radianti. L'ultimo è la posizione articolare della pinza |
| `tit` | Postura dell'utensile, in radianti |
| `tB tS tE tT tR tG` | Carichi, visualizzati nelle unità grezze del firmware |
| `torswitchB…torswitchG` | Stato del blocco di coppia di ciascun servo, 0 spento o 1 acceso |
| `v` | Tensione in centesimi di volt sul filo, convertita in volt per la visualizzazione |

Fonti del formato e dei campi. [Significato dei comandi JSON](https://www.waveshare.com/wiki/RoArm-M3-S_JSON_Command_Meaning) · [Risposta ufficiale T1051](https://www.waveshare.com/wiki/RoArm-M3-S_Robotic_Arm_Control)

L'emulatore riproduce il formato del messaggio e usa le coordinate e i giunti del banco virtuale. Postura, angoli e coordinate seguono il riferimento del simulatore, ancora da confrontare con gli offset e gli assi del firmware sul banco reale. La tensione di 12 V, i carichi nulli e il blocco di coppia attivo sono dati sintetici. Il profilo Teach mantiene `source=virtual` e registra `capture_method=roarm-emulator`. Ogni configurazione conserva i propri riferimenti.

## Predisposizione USB

**Rileva porte COM** elenca le porte di Windows senza aprirle. La selezione memorizza la porta della sessione diagnostica. Il registro conserva gli ultimi 50 eventi della sessione in memoria. L'applicazione lascia il collegamento reale in stato predisposto. Il trasporto USB è verificato con un doppio seriale e richiede un'autorizzazione esplicita nella futura integrazione. Accetta esclusivamente la richiesta T105 senza parametri aggiuntivi.

Teach & Playback salva i profili sul PC. Il protocollo Waveshare prevede operazioni separate per le missioni nella flash dell'ESP32. L'applicazione usa la riproduzione virtuale del simulatore e il canale diagnostico di sola lettura. [Registrazione e riproduzione nel firmware](https://www.waveshare.com/wiki/RoArm-M3-S_Step_Recording_and_Reproduction)

Il primo collaudo USB e la corrispondenza delle misure richiedono la disponibilità del robot e un banco supervisionato. Il montaggio sospeso richiede un collaudo meccanico separato. [Condizioni di collaudo](../../hardware/overhead/hybrid/VERIFICHE_MECCANICHE.md)
