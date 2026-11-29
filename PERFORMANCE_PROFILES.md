# Profili di analisi di Visione AI

La baseline Git locale `baseline-vision-default` identifica il codice esaminato prima dell’aggiornamento. La configurazione personale effettivamente attiva al momento del precedente collaudo webcam non era disponibile nella copia verificata. Preferenze e calibrazioni esistenti sono lette dalle installazioni in cui furono salvate.

## ChessQ Lite V6 · Default

| Parametro | Riferimento verificato |
|---|---|
| Modello | ViT-S, ChessQ Lite V6, `seed1`, INT8, revisione r1 |
| Pesi | `cq-vit-s-644-v6-seed1-onnx-int8-r1.onnx`, 35.905.331 byte |
| SHA-256 | `b5469a816bbc0c0574c4c02da6aff95286b1e3c90cb233e4e3d8750e1eed6e51` |
| Input | Fotogramma intero BGR ridimensionato a 644 × 644. Interpolazione AREA se entrambi i lati superano 644, altrimenti LINEAR |
| Tensorizzazione | RGB float32, /255, medie 0,485 / 0,456 / 0,406, deviazioni 0,229 / 0,224 / 0,225, NCHW |
| Output | 64 × 13 logits, softmax per casella, righe invertite per l’ordine python-chess, argmax |
| Confidenza | Casella incerta sotto 0,65 |
| Backend | ONNX Runtime 1.32.0 nel pacchetto Windows, CPUExecutionProvider, due thread intra-op |
| Prospettiva | Omografia sulla vista di calibrazione e per i controlli fisici. Il classificatore riceve il fotogramma intero |
| Frequenza | Acquisizione separata, analisi al massimo ogni 75 ms, coda di un fotogramma con priorità al più recente |
| Posizione e mosse | Tre osservazioni stabili, almeno 0,75 s, nitidezza ≥25, soglia di moto globale 0,09. Il motore fisico applica i controlli di pixel, occupazione, tipo e legalità |

I parametri d’inferenza risiedono in `ChessQLiteClassifier` e `NeuralFreeOptics`. La stabilizzazione del flusso assistito usa un valore immutabile separato dalle preferenze della modalità precedente. L’evidenza della posizione iniziale richiede 32 pezzi con colore e tipo coerenti. Le promozioni continuano a richiedere conferma.

## Compatibilità

I profili si applicano alla webcam avviata da **Attiva webcam**, per tutti i modelli. La risoluzione, il modello e i controlli di nitidezza, movimento, occlusione e legalità sono gli stessi.

| Profilo | Letture stabili | Attesa minima | Quando usarlo |
|---|---:|---:|---|
| Default | 3 | 0,75 s | Mantiene la configurazione dell’anteprima precedente |
| Rapida | 3 | 0,40 s | Riduce l’attesa minima quando la webcam e il modello producono abbastanza letture utili |
| Prudente | 5 | 1,20 s | Attende un riscontro più lungo prima di confermare |

L’attesa è misurata dalla prima lettura coerente. Il tempo effettivo dipende dalla frequenza d’inferenza. Il selettore salva la scelta e, se la webcam è già attiva, rinnova la verifica con il nuovo profilo.

La selezione **Automatica** usa il backend CPU distribuito. Un computer con una GPU conserva la stessa configurazione Default. L’eventuale supporto a un altro provider richiede misure di equivalenza, prestazioni e uso delle risorse. [Misure](PERFORMANCE_BENCHMARK.md)
