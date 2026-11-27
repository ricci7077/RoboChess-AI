# Architettura della visione 0.4.0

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

La GUI accoda una lettura e analisi alla volta per le sorgenti continue. Calcolo UCI, pianificazione e generazione dei fotogrammi virtuali dello spostamento umano avvengono in un worker. Il ciclo Qt gestisce i conferimenti della scena e le conferme. [Prove ottiche](VISION_TEST_REPORT.md) · [Procedura utente](USER_GUIDE.md)
