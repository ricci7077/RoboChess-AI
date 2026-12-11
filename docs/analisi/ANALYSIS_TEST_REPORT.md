# Prove dell'analisi completa · 0.4.9.dev0

**Ambiente.** Windows 11 Pro x64 (build 26300), Python 3.14.8, SQLite 3.50.4, PySide6 / Qt 6.12.1,
python-chess 1.11.2, pytest 9.2.0, Intel 64 Family 6 Model 183 (24 processori logici). Stockfish 19 in
`.local/stockfish` (SHA-256 `45bc8e49…bcd0`, `readyok` verificato). CadQuery, SciPy e Vosk assenti. Ramo
`codex/analisi-partite-0.4.9` da `c64735d` (TASK-008). Nessun robot, porta seriale, webcam, microfono, account
personale o archivio personale usati: archivi temporanei e partite sintetiche.

## Nuove prove

48 prove nuove, tutte offline e senza dispositivi; il motore è simulato (`tests/analysis_support.py`,
`MaterialEngine`: valutazione materiale e matto in una, formato `InfoDict` di python-chess) salvo la prova con
Stockfish reale.

| File | Prove | Contenuto |
|---|---|---|
| `test_analysis_metrics.py` | 22 | profili e chiavi della cache, chiave di posizione con storico di ripetizione, partite illegali, posizioni terminali, prospettiva del Bianco, punteggio atteso senza conversione dei matti, classificazione per Bianco e Nero, soglie identiche all'Allenatore, situazioni dei matti, mosse forzate, mosse preliminari e mancanti escluse, formula RCA-1 e copertura, momenti raggruppati, unica mossa, fasi, varianti legali e motivo dell'arresto, spiegazioni con fatti verificati, temi tattici, minaccia diretta |
| `test_analysis_store.py` | 5 | migrazione da schema 2 sintetico con backup e dati intatti, migrazione interrotta e ripetuta, salvataggio progressivo e ripresa, cache condivisa e pulizia con il trigger, tentativi e nuova analisi forzata |
| `test_analysis_service.py` | 10 | analisi salvata e riusata, pausa/ripresa/annullamento/ordine della coda, precedenza della partita locale, Fair Play (ricerca annullata, coda sospesa, lavoro conservato), risultato tardivo scartato, ripresa dopo chiusura imprevista, Riprova con gli stessi parametri, partite non valide e motore mancante, motore che non risponde, **Stockfish 19 reale** su una partita breve |
| `test_analysis_gui.py` | 11 | pagina e impostazioni (analisi automatica disattivata), analisi dall'archivio con navigazione, frecce, grafico, varianti, esportazioni PGN/CSV/JSON/HTML/PDF e PGN originale invariato, riuso senza motore, Riprova la mossa con soluzione nascosta e tentativi salvati, coda multipla ed eliminazione delle sole analisi, analisi automatica facoltativa, Fair Play su pagina, voce, esportazioni e coda, impaginazione a 1280×720, 1366×768, 1920×1080 con tutti i temi, vista web `/analisi` (405 e 423), preferenza del profilo all'avvio |

Modificate: `test_control_center.py` (17 pagine invece di 16, nuova scheda «Analisi partita»).

## Regressione

| Esecuzione | Esito |
|---|---|
| Base `c64735d` | 716 superati, 2 falliti (BUG-013, 3MF), 13 saltati in 780 s |
| Regressione intermedia sul ramo | 762 superati, 3 falliti, 13 saltati in 855 s. Falliti: i due 3MF di BUG-013 e il controllo dei link per questo rapporto non ancora scritto |
| Prima regressione finale | 763 superati, 3 falliti, 13 saltati in 772 s. Oltre a BUG-013, `test_pages_dialogs_and_board_render_without_layout_defects` (instabile, 1 volta su 3): lo strumento misurava la Dashboard mentre arrivava il riepilogo asincrono dell'archivio. Attendendo lo stato stabile è emerso un difetto reale (riepilogo di «Le mie partite» schiacciato a una riga a 1280×720), corretto; anche una prova di Riprova la mossa era instabile ed è stata resa deterministica |
| **Regressione finale, codice definitivo** | **764 superati, 2 falliti, 13 saltati** in 821 s. Falliti: solo i due test 3MF di BUG-013, come nella base. Saltati: 10 CadQuery, 2 SciPy, 1 Vosk, come nella base. Le prove grafiche e dell'analisi sono state ripetute 6 volte di seguito senza errori |

## Interfaccia

`scripts/capture_analysis.py --check-layout` in Qt nativo (finestra reale, non offscreen) con un archivio
sintetico in `.local/analysis-demo/` e Stockfish reale (profilo Rapida): 8 viste (Riepilogo, Mossa, Variante,
Riprova, Coda, Archivio, Impostazioni, Fair Play a blocco attivo) × 4 temi (Scuro · Ardesia, Scuro · Verde,
Chiaro, Alto contrasto) × 3 risoluzioni (1280×720, 1366×768, 1920×1080) × DPI 100 / 125 / 150 %:
**288 combinazioni senza rilievi** (controlli compressi, testi troncati o elisi, sovrapposizioni, elementi fuori
finestra).

Rilievi trovati e corretti durante la verifica:

- a DPI 150 % e 1280×720 scacchiera, barra e navigazione si sovrapponevano e i pulsanti della Coda erano schiacciati:
  la pagina ora scorre in verticale;
- nell'archivio «Analizza partita completa» era troncato e il riepilogo della partita compresso a 1280×720;
- il filtro «Analisi» allargato dalle nuove voci comprimeva il filtro vicino a DPI 150 %;
- nel grafico l'etichetta «Bianco» dell'asse era tagliata; nel Riepilogo un riquadro vuoto restava visibile;
- lo script controllava la vista Fair Play dopo il rilascio del blocco: ora la controlla a blocco attivo.

Anche le pagine dell'archivio sono state ricontrollate con `scripts/capture_archive.py --check-layout`: 288
combinazioni senza rilievi.

Schermate sintetiche esaminate una per una, in `docs/ui/screenshots/analisi/`: Riepilogo, Mossa e Variante,
Riprova, Coda, Archivio, Impostazioni e Fair Play nel tema scuro; Riepilogo e Mossa nei temi Chiaro e Alto
contrasto.

![Mossa analizzata](../ui/screenshots/analisi/analisi-mossa-scuro.png)

## Reattività dell'interfaccia

Misura nella finestra completa (Qt offscreen), partita sintetica di 160 semimosse, Stockfish reale, profilo
Rapida, con un timer di 10 ms nel thread Qt:

| Misura | Valore |
|---|---|
| Durata dell'analisi dalla pagina | 3,2 s (senza interfaccia, stessa partita: da 2,8 a 5,2 s nelle diverse misure) |
| Ritardo aggiunto del ciclo eventi Qt durante l'analisi | mediana 0 ms, 99° percentile 97 ms, massimo 228 ms su 241 campioni; i picchi coincidono con il cambio di pagina e il ricaricamento finale del rapporto |
| Aggiornamento completo della pagina con il rapporto (161 posizioni) | mediana 8,6 ms, massimo 20,8 ms |
| Cambio di posizione (scacchiera, barra, frecce, spiegazione, continuazioni) | mediana 3,0 ms, massimo 4,3 ms |

Durante la misura è emerso che la preferenza di profilo letta in modo asincrono all'avvio poteva sostituire un
profilo scelto nei primi istanti (l'analisi partiva con Standard invece che Rapida). Corretto e coperto da
`test_saved_profile_does_not_override_a_choice_made_at_startup`.

## Fair Play

Verificato con prove automatiche (`test_fair_play_*` in `test_analysis_service.py` e `test_analysis_gui.py`,
`test_result_arriving_after_fair_play_activation_is_discarded`, vista web): all'attivazione la ricerca in corso è
annullata, la coda passa a «Sospesa · Fair Play», la pagina è svuotata (nessuna valutazione, freccia, barra,
grafico, cronologia), voce ed esportazioni sono rifiutate, nuove richieste respinte, `/analisi` risponde 423 senza
dati; i risultati tardivi sono scartati; al rilascio la coda riprende e la pagina ricarica la partita.
`robochess/fair_play.py` non è stato modificato.

## Robotica e visione

Nessun modulo di pianificazione, cinematica, CAD, calibrazione o visione modificato; l'unico file in
`robochess/robotics/` toccato è il server web locale (nuova pagina `/analisi` in sola lettura). Traiettorie,
pose, campagne e rapporti invariati; nessuna campagna rieseguita.

## Pubblicazione

Pubblicazione autorizzata dall'utilizzatore sul repository `https://github.com/ricci7077/RoboChess-AI.git`:
prima sul ramo `codex/analisi-partite-0.4.9`, poi, su sua richiesta esplicita, su `main` con avanzamento rapido
(fast-forward) dal ramo, senza force push e senza cancellare rami o tag.

Controlli prima del push:

- remoto `origin` corretto, ramo `codex/analisi-partite-0.4.9`, `main` locale uguale a `origin/main` (`c64735d`),
  quindi l'unione è un avanzamento rapido;
- nessun file di `.local/` (archivio personale, demo, audit, Stockfish), nessun database, audio, token, password,
  cookie o percorso personale nel diff; `.local/` resta ignorata da Git;
- nessuna nuova dipendenza (cambia solo la versione in `pyproject.toml`), nessuna risorsa scaricabile copiata;
- nessun modulo robotico o di visione modificato salvo la pagina web in sola lettura; risultati robotici intatti;
- regressione finale come sopra; schermate solo sintetiche (circa 1,5 MB).

L'identità fra commit locali e remoti è verificata dopo il push con `git ls-remote` e riportata nel resoconto
finale.
