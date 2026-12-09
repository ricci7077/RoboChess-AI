# Architettura della visione

## Acquisizione e scacchiera assistita 0.4.1

La webcam consegna fotogrammi dal proprio thread a uno slot. Un nuovo fotogramma sostituisce quello vecchio. Qt mostra l'anteprima e accoda una sola analisi. L'acquisizione e l'analisi hanno contatori temporali indipendenti. Le generazioni scartano i risultati pendenti dopo un cambio di fonte, profilo o configurazione. Stockfish calcola su una copia della posizione in un worker UCI. Qt applica le transizioni della partita.

`live_vision.py` prova gli incroci interni e, in seconda battuta, i bordi quadrilateri. La griglia chiaro/scuro in rettifica verifica i candidati e sospende la conferma se perde allineamento. Due rilevamenti simili stabilizzano la geometria iniziale. La conferma dell'orientamento controlla che h1 sia chiara. L'utente individua a8 e la disposizione iniziale verifica il lato dei colori. Il profilo conserva geometria, descrittori e opzioni video. La compatibilità con i profili cromatici precedenti è mantenuta. La lista dell'ultimo profilo conserva localmente il solo percorso.

`physical_game.py` confronta colore e occupazione con la posizione confermata e i successori legali. Tiene conto del tipo visivo disponibile sulle caselle coinvolte. La stabilità aggiorna la proposta soltanto dopo più immagini coerenti. Il registro delle 32 identità usa i trasferimenti logici già esistenti. Stockfish rimane una proposta fino alla verifica della replica richiesta. Correzioni e risincronizzazione ripartono dalla posizione confermata. La vista a parte distingue tipi misurati, tipi dedotti e sola occupazione con colore. L'esportazione FEN libera usa esclusivamente tipi osservati e metadati espliciti.

## Visione virtuale e ciclo con simulatore 0.4.0

`vision.py` gestisce sorgenti, vertici, rettifica, colore Lab e ricerca tra successori legali. La calibrazione automatica trova 49 incroci, stima l'omografia e controlla l'errore di riproiezione. I quattro vertici manuali partono da a8. La scelta di a8 risolve la simmetria della tavola vuota. Il profilo può includere matrice della camera e coefficienti di distorsione già misurati.

`virtual_camera.py` proietta piano, pezzi e braccio con le mesh del simulatore 3D. L'inventario esatto alimenta il renderer e fornisce i valori attesi per i riscontri. Il classificatore riceve i pixel BGR. La camera virtuale osserva il banco libero durante i riscontri del ciclo autonomo. Il rendering del braccio serve alle prove di occlusione.

`optics.py` usa contrasto rispetto al legno, colore, forma dell'area e controlli alle estremità della casella. L'indice visualizzato misura la risposta euristica fra 0 e 1. Per il tipo opzionale, il calcolo confronta descrittori spaziali di contrasto e rilievo con esempi etichettati. Un margine insufficiente lascia il tipo indeterminato.

La stabilità verifica differenze temporali, nitidezza e caselle incerte. Una copertura compatibile con una mano o con il braccio interrompe la conferma. Il controllo rileva effetti sui pixel. Il riconoscimento semantico delle mani e la sicurezza delle persone richiedono prove e dispositivi dedicati.

I vassoi usano campioni per posto proiettati sul piano e calibrati a vuoto. Il lettore distingue posto libero, occupato bianco o nero, incerto e fuori inquadratura. Identità e idoneità alla promozione derivano dall'inventario. Per riconoscere il tipo nei vassoi occorrono campioni specifici e una validazione separata.

| Fase | Condizione per avanzare |
|---|---|
| Inizializzazione, configurazione e calibrazione | Sessione simulata coerente, profilo leggibile, 32 originali e riferimenti ottici disponibili |
| Verifica iniziale, movimento, stabilizzazione | Tre fotogrammi coerenti in almeno 0,25 s con impostazioni virtuali predefinite |
| Analisi e validazione | Mappa completa confrontata con i successori legali di python-chess |
| Conferma | Tutte le mosse in manuale, ambiguità, promozioni e indice sotto 0,52 in modalità prudente o 0,30 in automatico |
| Stockfish e inventario | Copia della posizione confermata all'UCI e verifica ottica di caselle e vassoi |
| Pianificazione e collisioni | Preflight 0.3.0. Una risposta fisicamente irrealizzabile resta disponibile per il passaggio esplicito al gioco digitale |
| Esecuzione, riscontro finale, conferma | `Session` confronta i pixel prima e dopo i trasferimenti. Solo l'esito coerente registra la mossa |
| Errore, arresto e pausa | Sospensione della movimentazione e ripristino esplicito della scena confermata |
| Fine della partita | Esito confermato da python-chess o dall'orologio |

La GUI accoda una lettura e analisi alla volta per le sorgenti continue. Calcolo UCI, pianificazione e generazione dei fotogrammi virtuali dello spostamento umano avvengono in un worker. Il ciclo Qt gestisce i conferimenti della scena e le conferme. [Prove ottiche](VISION_TEST_REPORT.md) · [Procedura utente](../guide/USER_GUIDE.md)
