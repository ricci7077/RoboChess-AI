# Rapporto prove · Game Archive & Player Statistics (0.4.8.dev0)

Ambiente: Windows 11 Pro x64, Python 3.14.8, SQLite 3.50.4, PySide6 / Qt 6.12.1, python-chess 1.11.2,
pytest 9.2.0, processore Intel 13ª generazione (i7-13700K). Stockfish 19 presente in `.local/stockfish`
(risorsa locale, non versionata). Ramo `codex/archivio-partite-0.4.8`, attività TASK-007.

Le prove non hanno usato il robot reale, porte seriali, webcam, microfono, account personali o il database
personale `.local/archive/`. Tutti i dati sono generati da `scripts/archive_synthetic.py` (nomi «Sintetico …»)
oppure sono risposte HTTP simulate nei test.

## Prove automatiche dell'archivio

| File | Test | Cosa verificano |
|---|---|---|
| `tests/test_archive_store.py` | 27 | Schema, chiavi esterne, WAL, migrazioni (nessuna doppia applicazione, copia prima della migrazione, migrazione fallita senza effetti, archivio più recente rifiutato, aggiornamento dalla versione 1 all'indice delle statistiche), salvataggio e rilettura, duplicati per ID di piattaforma, UID, posizione nel file e impronta, ID diversi mai uniti, profili e nomi utente, associazione delle partite esistenti solo se non ambigua, note, analisi, eliminazione, esportazione PGN, filtri, ordinamenti, paginazione, backup, verifica, ripristino, rotazione dei backup automatici |
| `tests/test_archive_import.py` | 14 | PGN singoli e multipli, commenti, varianti, partite non valide segnalate senza interrompere il file, codifiche, salvataggi JSON RoboChess (anche precedenti alla 0.4.8), identità del giocatore, classificazione ECO, equivalenza delle chiavi di posizione con la classificazione EPD su 5 865 partite, reimportazione che salta le partite già presenti |
| `tests/test_archive_stats.py` | 7 | Conteggi e percentuali sulle sole partite con esito attribuibile, colori, provenienze, cadenze, periodi, aperture, livelli di Stockfish (mai trattati come rating), serie dei rating solo con valori delle piattaforme, filtri applicati a ogni statistica, archivio vuoto, riepilogo vocale, confronto con conteggi SQL diretti su dati sintetici |
| `tests/test_archive_service.py` | 11 | Thread `robochess-archive`, errori che non fermano il servizio, letture bloccate dal Fair Play e risultati scartati se il Fair Play si attiva nel frattempo, salvataggio automatico locale (frequenza, nessun duplicato, partite interrotte e recuperabili), partite online salvate solo dopo la conferma del server, importazione Lichess (lotti, cursore, annullamento, ripresa, errori HTTP e timeout), importazione Chess.com seriale e incrementale, riepilogo delle importazioni da file. Le risposte di Lichess e Chess.com sono simulate |
| `tests/test_archive_gui.py` | 9 | Cartella locale e barra laterale, archivio temporaneo senza preferenze, partita locale salvata, elencata, riprodotta e ripresa, filtri, paginazione, esportazione, eliminazione, statistiche, Dashboard, profili, quattro temi, blocco Fair Play di pagine e voce, analisi dell'Allenatore conservate, importazione da file e backup dall'interfaccia, pagina web `/archivio` in sola lettura con risposta 423 durante il Fair Play |
| `tests/test_development_portability.py` | +1 | Il database personale è classificato come dato riservato (famiglia F) e non entra nei pacchetti di portabilità |
| `tests/test_control_center.py` | aggiornato | Le pagine passano da 12 a 16; nomi delle quattro pagine dell'archivio |
| `tests/collaudo_support.py` | strumento | L'esplorazione automatica dei controlli gestisce ora anche campi data e modelli a lista, usati per la prima volta dall'archivio |

Esecuzione mirata finale: `tests/test_archive_store.py`, `test_archive_import.py`, `test_archive_stats.py`,
`test_archive_service.py`, `test_archive_gui.py`: **68 superati**, nessun saltato.

## Regressione completa

| Esecuzione | Esito |
|---|---|
| Partenza (fase A, `main` `b1d5241`) | 642 superati, 2 falliti, 18 saltati. Falliti: i due test 3MF di BUG-013, preesistenti |
| Intermedia, dopo l'integrazione nella finestra | 708 superati, 5 falliti, 1 errore, 13 saltati in 755 s. Oltre a BUG-013: numero di pagine atteso ancora 12 (`test_control_center`), strumento di collaudo senza supporto per i campi data e per i modelli a lista (`test_collaudo_ui`, anche l'errore di chiusura), pulsanti compressi a DPI 150 % con i filtri aggiuntivi aperti (`test_collaudo_grafica`). Tutti corretti; nessuna aspettativa preesistente è stata indebolita |
| Finale, codice definitivo (`.\.venv\Scripts\python -m pytest -q -rs`, Qt offscreen) | **716 superati, 2 falliti, 13 saltati** in 756 s. Falliti: solo i due test 3MF di BUG-013, preesistenti e bloccati. [Rapporto prove](../prove/TEST_REPORT.md) |

I saltati scendono da 18 a 13 perché Stockfish 19 è ora installato nella cartella locale: i 5 test che lo
richiedono vengono eseguiti. Restano saltati 10 CadQuery, 2 SciPy e 1 Vosk, come nella partenza.

## Interfaccia

Verifica con finestre Qt native di Windows, `scripts/capture_archive.py --check-layout` su un archivio sintetico di
600 partite: 4 temi (Scuro · Ardesia, Scuro · Verde, Chiaro, Alto contrasto) × 3 risoluzioni (1280 × 720,
1366 × 768, 1920 × 1080) × 8 viste (Dashboard, Le mie partite, filtri aggiuntivi aperti, riproduzione, elenco,
Statistiche, Profili, Importa), ripetuta con `QT_SCALE_FACTOR` 1, 1,25 e 1,5 (DPI 100, 125 e 150 %).

| DPI | Viste | Rilievi |
|---|---|---|
| 100 % | 96 | 0 |
| 125 % | 96 | 0 |
| 150 % | 96 | 0 |

Correzioni emerse durante la verifica: colonna dei dettagli e informazioni della riproduzione in aree
scorrevoli (testo troncato a 150 % con finestre piccole); `QTableView` e campi data inclusi nel foglio di stile
del design system (nel tema scuro le righe alternate dell'elenco e le date disattivate risultavano illeggibili:
difetto visibile solo nelle schermate, non nei controlli geometrici).

Il controllo è geometrico (testi troncati, controlli compressi, sovrapposizioni, uscite dalla finestra) e non
sostituisce la verifica dei colori: le schermate sono state esaminate una per una. La DPI è simulata con
`QT_SCALE_FACTOR` sullo stesso monitor, non con monitor fisici diversi.

[Schermate sintetiche](../ui/INTERFACCIA.md#schermate-acquisite) in `docs/ui/screenshots/archivio/`, 1366 × 768.

## Prestazioni

`.\.venv\Scripts\python -m scripts.archive_benchmark --sizes 100 1000 10000`, esecuzione unica senza altri processi
di prova attivi. Risultati completi in `.local/audit/archive_benchmark.json` (non versionato). Mediane di 5
ripetizioni (3 per le statistiche, 1 per esportazione e verifica).

| Misura | 100 | 1 000 | 10 000 |
|---|---|---|---|
| Importazione da un file PGN, con classificazione ECO | 0,56 s · 179/s | 7,7 s · 130/s | 80,5 s · 124/s |
| Reimportazione dello stesso file | 0,002 s | 0,011 s | 0,106 s |
| Salvataggio a lotti (partite già analizzate) | 0,14 s | 2,5 s | 28,2 s |
| Prima pagina dell'elenco (100 righe) | 0,45 ms | 0,90 ms | 0,87 ms |
| Conteggio totale | 0,01 ms | 0,06 ms | 0,44 ms |
| Ricerca di testo | 0,10 ms | 1,5 ms | 53 ms |
| Filtri combinati (conteggio) | 0,02 ms | 0,24 ms | 30 ms |
| Pagina filtrata ordinata per rating | 0,20 ms | 1,5 ms | 33 ms |
| Ordinamento per apertura | 0,53 ms | 1,7 ms | 10 ms |
| Ultima pagina | 0,46 ms | 1,2 ms | 26 ms |
| Rapporto statistico completo | 0,83 ms | 9,9 ms | 207 ms |
| Esportazione PGN di tutto l'archivio | 0,22 ms | 3,4 ms | 73 ms |
| Verifica di integrità | 0,9 ms | 16 ms | 269 ms |
| Dimensione del database | 0,33 MB | 2,4 MB | 23,2 MB |
| Picco di memoria Python delle letture | 0,15 MB | 0,19 MB | 2,2 MB |
| Aggiornamento del modello Qt (thread dell'interfaccia) | 13 ms | 36 ms | 38 ms |
| Picco del processo (working set) | 96 MB | 109 MB | 199 MB |

Ottimizzazioni misurate durante il lavoro (10 000 partite):

- classificazione ECO con chiavi di posizione al posto delle stringhe EPD: circa 4 volte più rapida, risultati
  identici;
- reimportazione di un file già archiviato: le partite note non vengono rilette (da 78 s a 0,1 s);
- indice di copertura `games_statistics` (migrazione 2) e serie dei rating lette a partire dalle partite:
  rapporto statistico da 411 a 207 ms, ordinamento per apertura da 37 a 10 ms.

Tutte le letture avvengono nel thread `robochess-archive`; il thread dell'interfaccia riceve una pagina alla volta.
La lentezza dell'importazione dipende dall'analisi PGN di python-chess e dalla rigiocata delle mosse per la
classificazione: è un lavoro in background, annullabile, che non blocca l'interfaccia.

## Non verificato

- Importazioni reali da Lichess e Chess.com: verificate con risposte simulate secondo la documentazione pubblica;
  nessun account personale è stato usato. Il primo uso reale va considerato una prova di accettazione.
- Salvataggio di una partita Lichess reale al termine: verificato con il segnale simulato del controller online.
- Partita fisica con webcam e robot reale: il salvataggio usa la stessa partita della scacchiera digitale; la
  modalità viene registrata, ma la sessione fisica non è stata eseguita.
- Monitor fisici con DPI diversi e lettori di schermo.
- Ripristino di backup su un'altra installazione o su un altro PC.

## Pubblicazione

Controlli eseguiti prima del push del ramo `codex/archivio-partite-0.4.8` su
`https://github.com/ricci7077/RoboChess-AI.git`, autorizzato dall'utilizzatore:

- ramo di lavoro corretto, nessuna unione in `main`, nessun force push, nessun ramo o tag cancellato;
- nessun file di `.local/` versionato (database personali, backup, benchmark, Stockfish); i database
  sintetici di prova restano in `.local/archive-dev` e `.local/archive-demo`;
- ricerca di segreti nei file modificati (token, chiavi, password, indirizzi personali): nessun risultato;
- dataset delle aperture con licenza CC0 e origine documentata in `robochess/data/eco_openings.json`;
- schermate solo con dati sintetici;
- corrispondenza tra SHA locale e remoto verificata dopo il push.

Esito dell'11 dicembre 2026: tutti i controlli superati. Il ramo, 5 commit sopra `main` (`b1d5241`), è stato
pubblicato come nuovo ramo remoto con SHA locale e remoto coincidenti (`516a621`, poi questo aggiornamento del
rapporto); `main` remoto invariato. Unione in `main` e versione `0.4.8` definitiva attendono l'accettazione.
