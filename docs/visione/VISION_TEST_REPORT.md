# Prove di visione

## 0.4.1 · webcam e scacchiera assistita

Prova offline su Windows 11 Pro con Ryzen 9 7950X3D, Python 3.13.3 e Stockfish 19. Fotogrammi BGR sintetici con prospettiva e set di riferimento. Il produttore Full HD è temporizzato a 30 Hz e passa attraverso lo stesso slot video e la stessa GUI della webcam. Le prove automatiche usano anche video MJPG locale, cambi di illuminazione, angoli, occlusioni, errori di sorgente e un doppio dei backend Windows.

| Misura | Esito |
|---|---:|
| Acquisizione Full HD | 29,76 fotogrammi/s per 6,00 s |
| Analisi effettive in GUI | 64, pari a 10,66/s |
| Tempo per lettura ottica | mediana 3,21 ms · p95 4,51 ms |
| Intervallo del ciclo Qt | p95 10,87 ms · massimo 14,78 ms |
| Rilevamento iniziale 8×8 in Full HD | 25,90 ms a tavola vuota · 23,72 ms con pezzi |
| Caselle corrette per occupazione e colore su posizioni stabilizzate | 6.080/6.080 |
| Copertura del tipo visivo | 1.304/1.960 pezzi osservati, 66,5% |
| Tipo corretto fra i classificati | 1.244/1.304, 95,4% |
| Turni con conflitto di tipo sulle caselle coinvolte | 5, con verifica esplicita |

La campagna ha chiuso tre partite da 86, 1 e 5 semimosse. La prima parte dalla posizione iniziale e termina con vittoria del Nero. Le altre partono da finali, una con l'utente simulato col Nero. Su 92 semimosse sono riconosciute 46 mosse del giocatore e verificate 46 repliche Stockfish. Ogni passaggio controlla tutte le 32 identità. I cinque conflitti sono confermati dallo script confrontando il tipo atteso con il tipo vero usato per generare l'immagine.

Per ripetere eseguire `python -m scripts.verify_live_chess --out .local/live-chess-041.json`. Il report versionato conserva conteggi, tempi, FEN e mosse. Le percentuali valgono per queste immagini sintetiche, con ripetizioni di pezzi dello stesso set. Restano da misurare con il set dell'utente la copertura dei tipi, i falsi positivi, la frequenza reale, le condizioni del banco e i due backend. [Dati grezzi](../../reports/robochess-041.json) · [Collaudo webcam](LIVE_CAMERA_SETUP.md)

## 0.4.0 · campagna virtuale

27 novembre 2026, Windows x64. Le misure provengono dalla camera virtuale e dai test su file sintetici. Il modello è calibrato sulla disposizione iniziale. La campagna misura occupazione, colore, tipo quando disponibile e inferenza legale.

## Campagna per fotogramma

| Condizione | Accuratezza occupazione | Precisione / richiamo | Falsi + / − | Colore* | Copertura / precisione tipo | Mosse corrette / respinte |
|---|---:|---:|---:|---:|---:|---:|
| Pulita | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 97,8% / 96,2% | 10 / 0 |
| Legno | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 97,8% / 96,2% | 10 / 0 |
| Rumore | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 97,8% / 96,2% | 10 / 0 |
| Luce | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 82,8% / 100,0% | 10 / 0 |
| Ombra | 30,6% | 78,2% / 42,5% | 38 / 184 | 100,0% | 34,1% / 100,0% | 0 / 10 |
| Riflesso | 55,5% | 90,0% / 70,0% | 25 / 96 | 100,0% | 59,7% / 100,0% | 0 / 10 |
| Sfocata | 96,2% | 100,0% / 92,5% | 0 / 24 | 100,0% | 46,2% / 100,0% | 0 / 10 |
| Inclinata | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 95,9% / 98,0% | 10 / 0 |
| Pezzi | 100,0% | 100,0% / 100,0% | 0 / 0 | 100,0% | 86,9% / 100,0% | 10 / 0 |
| Mano | 78,4% | 91,4% / 93,4% | 28 / 21 | 100,0% | 88,8% / 98,6% | 0 / 10 |
| Braccio | 83,6% | 90,5% / 95,3% | 32 / 15 | 97,4% | 90,6% / 95,9% | 0 / 10 |

330 immagini generate, di cui 110 di test su 11 condizioni. 60/110 mosse corrette, 50 respinte, 0 ambigue e 0 errate.
Il colore è misurato sulle caselle occupate rilevate. I tipi sono misurati sulle risposte emesse. Una casella occupata rifiutata è un falso negativo. La precisione del tipo riguarda i riconoscimenti emessi. Promozioni ambigue e mosse speciali sono esercitate anche nella suite mirata.

Le percentuali sono calcolate da annotazioni indipendenti per i fotogrammi di prova. I punteggi nella GUI sono indici euristici. Fotogrammi con caselle incerte vengono rifiutati per la conferma. Ombre, riflessi e sfocatura possono richiedere una modifica dell'inquadratura o della luce.

## Partite autonome con Stockfish 19

Stockfish usa 12.000 nodi per mossa e il giocatore virtuale un generatore con seme. Il classificatore riceve tre fotogrammi distinti della scena ferma prima di accettare la mossa. Il riscontro del robot richiede presenza in destinazione, casella di origine liberata e inventario. Il saldo resta di 32 originali.

| Seme | Semimosse | Riscontri robotici | Esito |
|---|---:|---:|---|
| 31 | 26 | 13 | Matto per il Nero |
| 11 | 20 | 10 | Matto per il Nero |
| 16 | 36 | 18 | Matto per il Nero |
| 59 | 26 | 13 | Matto per il Nero |
| 1 | 21 | 10 | Arresto prima di g2h1q. Regina nera originale indisponibile |

Completati 64 turni robotici con verifica ottica. Analisi ottica 3,2 ms mediani e 5,1 ms al p95; Stockfish 218,2 / 230,4 ms. risposta con preflight e controlli 370,1 / 1572,1 ms. I tempi variano con il carico e includono l'avvio del processo UCI.

La GUI nativa ha gestito e2e4/e7e5. Primo disegno dopo circa 390 ms, working set 152 MiB e massimo 157 MiB nel campione. I test sono su CPU. La velocità sostenuta di una webcam reale resta da misurare.

La regressione include orientamento, en passant, arrocchi, promozioni, occlusioni, nitidezza, sequenze, camera disconnessa, inventario incoerente e arresto durante la presa. Il tipo ottico visualizzato è informativo. La scelta della promozione rimane esplicita.

[Riproduzione](DATASET.md) · [Rapporto generale](../prove/TEST_REPORT.md)
## Visione neurale 0.4.2

Il rapporto neurale registra la riproduzione Qt del caso locale e2e4 e due video pubblici con risultati di 8/8 e 6/6 con la lettura aggiuntiva LeYOLO. La partita assistita ha verificato anche e2e4 e la replica e7e5 di Stockfish 19. Il confronto include 38 sequenze 3D e cinque serie di immagini cronologiche. [Prove Windows](AI_VISION_TEST_REPORT.md) · [Misure per modello](AI_MODEL_COMPARISON.md)

