# Affidabilità robotica · RoboChess AI 0.4.3.dev0

## Base, correzione e controlli

Anteprima 3 identificata dal tag `baseline-0.4.2-anteprima-3` e dal commit locale `e2acddf`. Il riferimento ha superato 245 test con Stockfish locale. Il caso V42-01 è riprodotto e risolto nel banco virtuale ricostruito. La geometria di contatto, la tolleranza di presa, i limiti articolari, la continuità e l'inventario rimangono applicati. [Rapporto di pianificazione](MOTION_PLANNING_REPORT.md)

L'arresto conserva i pezzi effettivamente in mano e il movimento pendente. L'archivio salvato riparte dall'ultima posizione confermata e mantiene un rilievo separato della scena parziale. Il comando di ripetizione chiede conferma prima di ripristinare la scena virtuale. La diagnostica esporta i giunti e l'inventario da cui riprodurre un preflight. La procedura si applica alla simulazione. I doppi seriale e Wi-Fi restano il riferimento di verifica del protocollo.

## Campagna Stockfish

Comando `python -m scripts.verify_robotics --max-plies 14 --workers 2 --out .local/043-campaign`. Stockfish locale, 500 nodi per scelta, livelli 5 e 20, venti esecuzioni. I casi mirati forzano la prima mossa verificata, poi affidano le scelte a Stockfish. Aperture e casi speciali comprendono en passant, arrocchi e promozione con cattura. Il conteggio esclude le mosse di preparazione della posizione.

| Esito | Risultato |
|---|---:|
| Casi eseguiti | 20 |
| Conclusi per regola | 2 |
| Arrivati al limite di 14 semimosse pianificate | 10 |
| Arrestati in pianificazione | 8 |
| Arrestati per promozione indisponibile | 0 |
| Semimosse simulate e registrate | 196 |
| Trasferimenti completati | 238 |
| Trasferimenti richiesti tra le mosse tentate con esito noto | 246 |
| Tasso di trasferimenti completati | 96,75% |
| Semimosse riuscite con almeno una variante | 39 |
| Tempo di pianificazione mediano delle semimosse completate | 0,59 s |

I dati accoppiati, inclusi PGN e istantanee, sono in `reports/robotics-043-campaign.json.gz`. Il denominatore include gli otto trasferimenti delle mosse rifiutate prima di avviare il robot virtuale. Il replay degli otto arresti ritrova in tutti i casi almeno una collisione di posa e un rifiuto di continuità fra candidati. In quattro casi scarta anche un assetto lungo l’interpolazione. Le categorie possono coesistere nella stessa ricerca. Le partenze e le destinazioni sono registrate per ogni arresto. Sono usati FEN, PGN, profilo, giunti, TCP, inventario iniziale e parziale. `python -m scripts.verify_robotics --replay percorso.json` riesegue un preflight sull'istantanea prima dell'errore. I risultati delle prese non misurano la forza fisica.

| Scenario interrotto nella nuova versione | Mossa | Ultima fase rifiutata nel replay |
|---|---|---|
| 04 Gambetto di donna | d1a4 | Discesa su d1 |
| 05 Caro-Kann | d8a5 | Discesa su d8 |
| 07 Arrocco bianco | f6a6 | Discesa su a6 |
| 10 Finale | g2g7 | Discesa su g7 |
| 14 Gambetto di donna | d1a4 | Discesa su a4 |
| 15 Caro-Kann | d8a5 | Discesa su d8 |
| 17 Arrocco bianco | f6a6 | Discesa su a6 |
| 20 Finale | g1g7 | Discesa su g7 |

## Confronto con Anteprima 3

Sono state riprodotte le stesse scelte grazie a `--repeat`, inclusa l'ultima mossa tentata in ogni caso. Quando il preflight dell'Anteprima 3 si arresta, le successive mosse della stessa partita appartengono solo al collaudo della 0.4.3.

| Indicatore | Anteprima 3 | 0.4.3.dev0 |
|---|---:|---:|
| Conclusi per regola | 2 | 2 |
| Arrivati al limite | 6 | 10 |
| Arresti di preflight | 12 | 8 |
| Semimosse confermate | 162 | 196 |
| Trasferimenti completati / richiesti | 197 / 212 | 238 / 246 |
| Percentuale su trasferimenti tentati | 92,92% | 96,75% |
| Pianificazione mediana, mosse riuscite | 0,27 s | 0,59 s |

La nuova versione supera quattro arresti del riferimento. I casi sono un arrocco corto nero, due arrocchi lunghi bianchi e una cattura con `e3d2`. Nei 20 replay nessuno scenario si arresta prima del riferimento. Le mediane includono insiemi di mosse riuscite differenti e i processi concorrenti sullo stesso PC. Servono misure isolate per quantificare il costo del pianificatore.

## Compatibilità ottica e banco

La distribuzione conserva i modelli e le impostazioni dell'Anteprima 3. Il flusso robotico, i benchmark ottici e il futuro collaudo con la webcam sono evidenze distinte. Per geometria, impronte di montaggio e dati di acquisto fare riferimento a [Compatibilità hardware](HARDWARE_COMPATIBILITY.md) e [Raccomandazione](PURCHASE_RECOMMENDATION.md). M11–M13 restano aperte fino al banco misurato e supervisionato.
