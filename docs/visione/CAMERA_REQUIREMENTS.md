# Requisiti della telecamera

## Scacchiera fisica assistita 0.4.1

Una webcam USB o integrata può essere provata con la sola area di gioco inquadrata. Monta la webcam rigida, quasi perpendicolare alla scacchiera. Lascia visibili i quattro vertici dell'area 8×8 e un bordo di contesto. Inizia con 1280×720 o 1920×1080 e controlla la nitidezza dei pezzi, la continuità degli FPS di acquisizione e la classificazione di tutte le 64 caselle. La distanza dipende dall'ottica. Usa una luce diffusa, evita ombre dirette e riflessi del legno, e limitati a un solo dispositivo aperto durante la prova.

Su Windows il backend automatico tenta DirectShow e poi Media Foundation se l'apertura fallisce. I backend sono anche selezionabili singolarmente. Le proprietà supportate dipendono da driver, telecamera e backend. La GUI mostra dimensioni effettive dei fotogrammi, frequenze misurate e parametri rifiutati. La prova Full HD usa una sorgente artificiale temporizzata. [OpenCV Video I/O](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html) · [Procedura Windows](LIVE_CAMERA_SETUP.md) · [Risultati](VISION_TEST_REPORT.md)

## Postazione con robot e vassoi

Per il prototipo con caselle da 35 o 36 mm, partire da **1080p a 30 fotogrammi/s** e campo diagonale vicino a **78°**. Montare il sensore circa **800 mm sopra il piano di gioco**, centrato fra tavola e vassoi, con asse quasi perpendicolare. Usare un supporto rigido regolabile fissato al banco con trattenuta di sicurezza. Valutare 1440p se il ritaglio riduce troppo il numero di pixel disponibili.

## Copertura stimata

`python -m scripts.camera_analysis` proietta tavola e slot per 60 combinazioni di risoluzione, altezza, campo visivo e profilo. Le cifre seguenti assumono sensore 16:9, angolo diagonale 78°, asse perpendicolare e 800 mm sopra il piano.

| Risoluzione | Pixel minimi per casella da 25 mm | 35 mm | 36 mm | Posti inquadrati nel modello |
|---|---:|---:|---:|---:|
| 1280 × 720 | 28 | 40 | 41 | 30/30 |
| 1920 × 1080 | 43 | 59 | 61 | 30/30 |
| 2560 × 1440 | 57 | 79 | 82 | 30/30 |
| 3840 × 2160 | 85 | 119 | 122 | 30/30 |

Una camera Full HD da 78° a 650 mm ottiene 75 px per casella sulla Dal Negro B e inquadra 20 posti. A 950 mm inquadra tutti i posti con circa 52 px per casella. A 800 mm e 90° ottiene 50 px. Il modello supporta la prova con una sola sorgente e due vassoi compatti. Durante il movimento verificare i siti coperti e acquisire dopo il rientro del braccio. Se restano siti nascosti, provare una visuale obliqua o specchi. Valutare una seconda camera solo dopo aver misurato gli ingombri.

Usare due luci diffuse laterali. Preferire messa a fuoco e bilanciamento bloccabili dopo la configurazione. L'autofocus è utile per scegliere la quota, ma i cambi in corso di partita possono alterare nitidezza e scala. Misurare la distorsione con un bersaglio e collegare il profilo alla stessa risoluzione, orientamento e area di interesse.

- Logitech C920e. Il produttore indica 1080p a 30 fps, 78° diagonali, autofocus e filetto da 1/4″. Candidata Full HD per la verifica sul banco, compresi i controlli disponibili attraverso OpenCV. [Scheda Logitech C920e](https://www.logitech.com/content/dam/logitech/en_gb/video-collaboration/pdf/c920e-datasheet.pdf)
- Logitech Brio 4K. Il produttore offre 65°, 78° e 90° e modalità Full HD, 1440p e 4K. Verificare la risoluzione esposta al PC con cavo, porta e driver definitivi. [Specifiche Logitech Brio 4K](https://support.logi.com/hc/en-us/articles/31952740030999-Specification-BRIO-4K)

Misurare campo effettivo, vassoi occlusi, contrasto, latenza e immagini mosse con i pezzi definitivi. [Prove ottiche](VISION_TEST_REPORT.md) · [Decisione d'acquisto](../robotica/PURCHASE_RECOMMENDATION.md)

La proiezione con braccio a quota sicura sopra a1, d4 e h8 copre rispettivamente **2, 8 e 14 centri** sulla Dal Negro B e sul 35 mm. Il conteggio usa campioni intorno al centro, quindi i bordi possono risultare coperti anche in altre caselle. Durante il collaudo occorre confermare una posa di osservazione con banco visibile.
