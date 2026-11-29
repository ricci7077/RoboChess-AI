# Benchmark di ChessQ Lite V6

## Filmati pubblici

Due riprese indipendenti, fotogrammi BGR interi, primi tre turni annotati per filmato e geometria annotata per il confronto di inferenza. Windows x64, Python 3.13.18, ONNX Runtime 1.32.0, CPU. Misure raccolte mentre erano attive altre verifiche. La mediana è indicativa di questa esecuzione.

| Filmato | Posizioni esatte a mano fuori campo | Caselle corrette | Pezzi corretti | Falsi positivi | Falsi negativi | Inferenza mediana |
|---|---:|---:|---:|---:|---:|---:|
| Morais | 16/16 | 1024/1024 | 512/512 | 0 | 0 | 1645 ms |
| Samegardner | 20/21 | 1343/1344 | 671/672 | 0 | 1 | 1612 ms |

Le firme di occupazione, tipi, caselle incerte e punteggi arrotondati a sei decimali coincidono con la baseline Git sui 68 fotogrammi campionati, inclusi quelli con la mano in movimento. Il tempo CPU mediano del processo per inferenza è 3,04–3,09 s su più thread. [Filmato Morais](https://github.com/rondinellimorais/chess_recognition/blob/c47fd6c22dced3adc85d5875eb33642669dbffb2/assets/videos/cam_example.mp4) · [Filmato Samegardner](https://github.com/samegardner/chess-vision/blob/9517ce421f3896ef3e922ee2bc10f306ba32a761/assets/demo.mp4)

## Sequenza e confronto dei profili

| Strategia candidata | Fotogrammi analizzati | Occlusioni segnalate | Mosse confermate | Conferme errate |
|---|---:|---:|---:|---:|
| Default, tre osservazioni | 68 | 11 | 0/6 | 0 |
| Un fotogramma su due, stesso controllo | 34 | 6 | 0/6 | 0 |
| Cinque osservazioni | 68 | 11 | 0/6 | 0 |

Nella prova a cadenza originale campionata a 5 Hz, alcuni intervalli tra una posa e il movimento successivo sono più corti dei 0,75 s richiesti. La variante a metà frequenza riduce le inferenze e vede meno occlusioni. Cinque osservazioni non migliorano l’esito. Queste erano strategie di prova della prima anteprima. Nessun confronto controllato con GPU, VRAM o riflessi reali annotati.

Per riprodurre la prova, eseguire `scripts/benchmark_default_profile.py` con i due manifesti locali e `--output`. L’opzione `--paced` ripresenta fotogrammi reali distinti in intervalli più lunghi per verificare la catena di conferma quando il giocatore aspetta. Il rapporto non equipara tale prova alla velocità della partita filmata. [Profili](PERFORMANCE_PROFILES.md) · [Confronto storico dei modelli](AI_MODEL_COMPARISON.md)

### Fotogrammi reali ripresentati a cadenza ridotta

La riproduzione ha rilevato automaticamente la geometria in entrambi i filmati. Sul filmato Samegardner ha confermato e2e4, e7e5 e d2d4. Sul filmato Morais il controllo delle variazioni sul piano ha segnalato campo coperto dopo f2f4. Le posizioni seguenti contenevano più mosse rispetto a quella confermata e nessuna è stata registrata. In totale 3/6 mosse confermate e zero conferme errate. Il test GUI sintetico separato verifica la replica assistita e l’arresto della conferma durante l’occlusione.

### Temporizzazione dei profili dell’Anteprima 2

Su osservazioni sintetiche separate da circa 0,2 s, la stabilità è stata raggiunta dopo 0,40 s con **Rapida**, 0,80 s con **Default** e 1,20 s con **Prudente**. Una lettura con campo coperto sospende la conferma e azzera la sequenza in tutti i profili. La prova misura i tempi del filtro, non un vantaggio di accuratezza o prestazioni su webcam reale.
