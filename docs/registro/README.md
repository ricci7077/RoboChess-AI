# Registro di progetto

Qui si aggiornano i lavori in sospeso e i problemi di RoboChess AI. Le tabelle mostrano cosa richiede un intervento, cosa serve per procedere e come verificare il risultato. Il registro è in Markdown e le modifiche sono tracciate da Git.

## Lavori da fare

| ID | Ambito | Priorità | Stato | Prossimo passo e criterio di chiusura |
|---|---|---|---|---|
| TASK-010 | CORE | Alta | In accettazione | Advanced Graphics & Animations sul ramo `codex/grafica-animazioni` (versione `0.4.9.dev2`, revisione intermedia della 0.4.9), da `main` `4d89b94`. Scacchiera 2D migliorata e 3D prospettica a inquadratura fissa sulla stessa partita, animazioni a tempo, selettore 2D/3D e impostazioni «Grafica e animazioni». Nessuna dipendenza nuova, nessun import robotico nella 3D, impronte del pianificatore identiche, Fair Play anche sulle frecce. 35 + 61 prove nuove; 496 combinazioni native e 244 offscreen senza rilievi. Regressione 897/912 superate, 13 saltate, falliti solo i due 3MF di BUG-013. Per chiudere: accettazione dell'utilizzatore; nessuna unione in `main` senza autorizzazione. [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) · [Prove](../grafica/GRAPHICS_TEST_REPORT.md) · [Benchmark](../grafica/GRAPHICS_BENCHMARK.md) |
| TASK-009 | CORE | Alta | In accettazione | Game Modes & Elo Difficulty sul ramo `codex/modalita-elo` (versione `0.4.9.dev1`, revisione intermedia della 0.4.9), basato su TASK-008. Finestra «Nuova partita» senza/con robot, livelli di Stockfish con Elo (nativi 1320–3190, sperimentali 800–1319), Personalizzato validato, colore, tempo con incremento, cambio di livello e di modalità, schema 4 e statistiche per livello. Modalità digitale senza calcolo robotico; impronte del pianificatore identiche a `main`; 216 combinazioni grafiche senza rilievi. Regressione completa eseguita in due parti (interruzione del sistema per memoria): restano solo i due fallimenti noti di BUG-013. Unito in `main` su richiesta dell'utilizzatore. Per chiudere: accettazione dell'utilizzatore; nessuna unione in `main` senza autorizzazione. [Modalità](../gioco/GAME_MODE_SELECTION.md) · [Difficoltà](../gioco/ENGINE_DIFFICULTY.md) · [Limiti](../gioco/ELO_LIMITATIONS.md) |
| TASK-008 | CORE | Alta | In accettazione | Advanced Game Analysis 0.4.9 sul ramo `codex/analisi-partite-0.4.9` (versione `0.4.9.dev0`), basato su TASK-007. Analisi completa, classificazione, Precisione RoboChess, spiegazioni, Riprova la mossa, coda, schema 3, esportazioni, voce e web; prove con motore simulato e Stockfish reale, benchmark e verifica grafica. Regressione finale 764 superati, 2 falliti (BUG-013), 13 saltati; 288 combinazioni grafiche senza rilievi. Pubblicato sul ramo e, su richiesta dell'utilizzatore, in `main` con avanzamento rapido. Per chiudere: accettazione dell'utilizzatore e passaggio alla versione `0.4.9`. [Avanzamento](../analisi/WORK_PROGRESS.md) · [Prove](../analisi/ANALYSIS_TEST_REPORT.md) |
| TASK-007 | CORE | Alta | In accettazione | Game Archive & Player Statistics 0.4.8 sul ramo `codex/archivio-partite-0.4.8` (versione `0.4.8.dev0`). Implementazione, prove con dati sintetici e documentazione completate; regressione finale 716 superati, 2 falliti (BUG-013), 13 saltati; 288 combinazioni grafiche senza rilievi. Ramo pubblicato su `origin` l'11 dicembre 2026 ([controlli](../archivio/ARCHIVE_TEST_REPORT.md#pubblicazione)), senza unione in `main`. Per chiudere: accettazione dell'utilizzatore, prova facoltativa delle importazioni con i propri account pubblici e passaggio alla versione `0.4.8`. [Avanzamento](../archivio/WORK_PROGRESS.md) · [Prove](../archivio/ARCHIVE_TEST_REPORT.md) |
| V47-03 | VISION | Alta | Bloccato | Organizzare un collaudo amichevole avviato dall'utilizzatore. Registrare esito della conferma fisica, invio a Lichess e replica con la webcam e il set effettivi. Le prove simulate sono già disponibili. [Procedura](../common/ONLINE_MULTIPLAYER.md) · [Prove](../prove/TEST_REPORT.md) |
| TASK-002 | DESKTOP e CORE | Alta | In corso | Copertura del Desktop Laterale 50 cm (DESKTOP-004E). Correzioni e campagna A–E completate in simulazione: tutte le mosse raggiungibili riescono, 32/64 caselle con tutti i tipi e 30/30 depositi. Il 100 % non è raggiungibile con un montaggio laterale. Per chiudere serve la decisione dell'utilizzatore su variante di montaggio e rimedi del livello E (rilascio sopra la superficie, ganasce in diagonale nei vassoi). Il collaudo fisico dipende da M11-01. [Copertura](../../hardware/desktop/lateral_500/COPERTURA.md) · [Resoconto](../../reports/COPERTURA_LATERALE.md) · [Prove](../prove/TEST_REPORT.md) |
| TASK-004 | CORE | Bassa | Da fare | Aggiungere `piper-tts` 1.9.0, le sue dipendenze e la voce Paola ai manifesti portabili Windows (`requirements-windows-dev.lock.json`, `RESOURCE_MANIFEST.json`), oggi installati con `scripts/piper_voice.py`. Chiudere con la verifica della copia portabile. [Voce neurale](../common/ITALIAN_VOICE_ASSISTANT.md#voce-neurale-piper) |
| OVERHEAD-002 | OVERHEAD | Alta | Da fare | Estendere la campagna virtuale a tutte le caselle e documentare la copertura e i casi non riusciti. La validazione fisica dipende dal collaudo al banco. [Rapporto](../overhead/OVERHEAD_HARDWARE_COMPATIBILITY.md) |
| M11-01 | ALL | Alta | Bloccato | Servono banco e autorizzazione al collaudo. Chiudere con le calibrazioni misurate e firmate. [Procedura](../robotica/HARDWARE_SETUP.md) |
| M12-01 | ALL | Alta | Bloccato | Dipende da M11-01. Registrare precisione, arresto e collisioni nel collaudo supervisionato. [Procedura](../robotica/HARDWARE_SETUP.md) |
| M13-01 | ALL | Alta | Bloccato | Dipende da M12-01. Registrare l'esito della partita fisica supervisionata. [Procedura](../robotica/HARDWARE_SETUP.md) |

## Problemi aperti

| ID | Ambito | Priorità | Stato | Problema e prossimo passo |
|---|---|---|---|---|
| BUG-001 | OVERHEAD | Media | Confermato | [Timeout durante un trasferimento simulato di Overhead Hybrid](#bug-001--timeout-in-overhead-hybrid). Ripetere il caso e isolare la causa del timeout. |
| BUG-003 | CORE | Bassa | Confermato | [Violazione di accesso alla chiusura di Python su Windows](#bug-003--violazione-di-accesso-alla-chiusura). Indagare la causa nella chiusura di Qt nativo. |
| BUG-017 | OVERHEAD | Media | Da verificare | [Rapporto strutturale dipendente dal numero di thread BLAS](#bug-017--rapporto-strutturale-e-thread-blas). Serve una decisione sul numero di thread di NumPy/OpenBLAS: con un thread il rapporto è più rapido e riproducibile tra PC, ma cambiano cifre finali, segni dei modi ed elementi scelti tra membri simmetrici. |
| BUG-013 | OVERHEAD | Bassa | Bloccato | [Piatti 3MF non identici byte per byte con zlib-ng](#bug-013--3mf-e-versione-di-zlib). Serve una decisione di progetto sul criterio di riproducibilità. |
| BUG-014 | CORE | Bassa | Bloccato | [Scenario «Timeout» dell'emulatore attende 300 ms nel thread grafico](#bug-014--attesa-dellemulatore-nel-thread-grafico). La lettura diagnostica è sincrona anche per l'USB reale: renderla asincrona richiede una decisione di progetto e la verifica al banco. |

### BUG-001 · Timeout in Overhead Hybrid

- **Contesto:** campagna virtuale Hybrid P01 (HYBRID-002), otto casi con limite di 45 s per caso.
- **Osservato:** sette trasferimenti verificati e un timeout. Il caso senza esito resta bloccato; il timeout non dimostra che la traiettoria sia impossibile.
- **Atteso per chiudere:** riprodurre il caso e allegare una verifica che dimostri il trasferimento o il motivo del rifiuto, mantenendo i controlli del simulatore.
- **Evidenza:** [procedura e risultati della campagna](../../hardware/overhead/hybrid/INTEGRAZIONE.md).
- **Osservato il 9 dicembre 2026:** `scripts/check_hybrid_transfers.py` ha verificato 8/8 trasferimenti, con a8 → h1 in 9,8 s, sia su `03c6eee` sia sul ramo `codex/desktop-lateral-copertura`. Il rapporto versionato non è stato sostituito. Per chiudere serve una ripetizione che spieghi il timeout storico.

### BUG-002 · Download Stockfish 19 interrotto

- **Contesto:** avvio dal codice di RoboChess AI 0.4.7.post1 su Windows, con l'ambiente Python preparato e Stockfish ancora assente.
- **Passi:** eseguire `scripts/stockfish.ps1` da una copia che non contiene già il motore.
- **Osservato:** la connessione si è interrotta durante il download. L'interfaccia si avvia; in questa prova il motore non è stato installato. La causa dell'interruzione è da verificare.
- **Atteso per chiudere:** ripetere su un ambiente pulito e registrare il download riuscito, la verifica SHA-256 e la risposta al comando UCI `isready`, oppure documentare un problema riproducibile con una segnalazione separata.
- **Riferimento:** [script di installazione e controllo dell'archivio](../../scripts/stockfish.ps1).
- **Chiuso l'11 dicembre 2026:** su questo PC, con una copia priva del motore, `scripts/stockfish.ps1` ha scaricato e
  verificato l'archivio e installato `.local/stockfish/stockfish/stockfish-windows-x86-64-universal.exe`
  (SHA-256 `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`); il motore risponde `id name
  Stockfish 19` e `readyok`. L'interruzione precedente è attribuita alla connessione.

### BUG-003 · Violazione di accesso alla chiusura

- **Contesto:** Windows 11 x64, Python 3.13.18, PySide6 6.12.0, Qt nativo. Riprodotto anche sulla baseline isolata `c562429`.
- **Osservato:** le selezioni estese di pytest terminano con tutti i test superati e `pytest.main` restituisce 0, poi il processo si chiude con `0xC0000005`. L'esecuzione di acquisizione delle schermate chiude normalmente.
- **Atteso per chiudere:** isolare quale test o risorsa Qt lascia l'oggetto aperto alla chiusura e ottenere uscita 0 del processo, oppure documentare la causa nell'ambiente Qt.
- **Evidenza:** [Suite mirate Windows](../prove/TEST_REPORT.md).

I problemi BUG-004…BUG-014 provengono dal collaudo software del 9 dicembre 2026 sul branch `codex/collaudo-software` (base `8599ded`). Ambiente: Windows 11 Pro, Python 3.14.8, PySide6 6.12.1, solo simulazione e sorgenti sintetiche. [Rapporto](../../reports/COLLAUDO_SOFTWARE.md)

### BUG-004 · Avvio interrotto da preferenze non oggetto

- **Passi:** scrivere in `settings.json` un JSON valido che non sia un oggetto (`[]`, `null`, `"testo"`, `3`) e avviare l'interfaccia.
- **Osservato:** `load_preferences` solleva `AttributeError` dal costruttore della finestra principale e il programma non si apre.
- **Atteso:** avviso in italiano, copia del file illeggibile e avvio con i valori predefiniti.
- **Test:** `tests/test_collaudo_ui.py::test_startup_with_unreadable_preferences_keeps_a_copy`.

### BUG-005 · Calibrazioni sovrascritte dopo una preferenza non valida

- **Passi:** salvare un profilo robot con `square_mm` 37.5, rendere non valido un altro campo delle preferenze, riaprire e chiudere l'interfaccia.
- **Osservato:** il caricamento si interrompe al primo campo non valido. Alla chiusura `save_preferences` riscrive il file con i valori predefiniti (`square_mm` 36.0) senza conservare l'originale.
- **Atteso:** il file illeggibile resta disponibile come `settings.illeggibile-AAAAMMGG-HHMMSS.json` e l'evento d'errore lo indica.
- **Test:** `tests/test_collaudo_ui.py::test_invalid_preference_does_not_overwrite_robot_calibration`.

### BUG-006 · Archivio fisico con profilo danneggiato

- **Passi:** aprire un archivio di partita fisica assistita privo di `physical_profile` o con un campo estraneo nel profilo.
- **Osservato:** `MotionProfile.from_mapping` solleva `TypeError`, che `MainWindow.action` non intercetta.
- **Atteso:** rifiuto dell'archivio con un messaggio in italiano e partita corrente invariata.
- **Test:** `tests/test_collaudo_ui.py::test_damaged_physical_archive_reports_error`.

### BUG-007 · Errori ottici invisibili fuori da Visione AI

- **Passi:** dalla pagina Calibrazione o Diagnostica usare «Salva profilo ottico…», «Rileva griglia», «Osserva una foto…» o «Esporta FEN…» senza i dati necessari.
- **Osservato:** l'errore compare solo nell'etichetta di stato della pagina Visione AI, non visibile.
- **Atteso:** lo stesso messaggio nella barra di stato e nel registro eventi.
- **Test:** `tests/test_collaudo_ui.py::test_vision_tools_report_errors_on_the_page_that_hosts_them`.

### BUG-008 · Tab bloccato sul menu laterale

- **Passi:** con la finestra attiva premere più volte Tab dalla pagina Partita locale.
- **Osservato:** il fuoco resta sull'area scorrevole del menu laterale perché la barra nascosta delle pagine accetta il fuoco.
- **Atteso:** il ciclo raggiunge menu laterale, campo UCI e pulsanti principali.
- **Test:** `tests/test_collaudo_ui.py::test_keyboard_reaches_main_play_controls`.

### BUG-009 · Strumenti ottici compressi in Calibrazione

- **Passi:** aprire la pagina Calibrazione a 1280 × 720 o più, scala 100 %, 125 % o 150 %.
- **Osservato:** i sette pulsanti ottici sono alti 13 px invece di 29 e l'anteprima copre «Calibrazione · da eseguire» e il dettaglio della casella. L'anteprima usa la politica `Ignored` anche in verticale e il calcolo altezza-per-larghezza la conta zero.
- **Atteso:** nessun controllo compresso né sovrapposto.
- **Test:** `tests/test_collaudo_grafica.py::test_pages_dialogs_and_board_render_without_layout_defects`.

### BUG-010 · Carattere ridotto dopo il cambio di tema

- **Passi:** cambiare tema in Impostazioni.
- **Osservato:** i widget della finestra passano da Segoe UI 10 pt al carattere dell'applicazione (9 pt su Windows, «Sans Serif» offscreen). La sostituzione del foglio di stile interrompe l'ereditarietà del carattere della finestra. Barra di stato e orologi dei giocatori erano a 9 pt già all'avvio.
- **Atteso:** carattere invariato con ogni tema.
- **Test:** `tests/test_collaudo_grafica.py::test_theme_change_keeps_interface_font`.

### BUG-011 · Finestre modali non rilasciate

- **Passi:** aprire e chiudere 50 volte guida, rapporto delle prove, confronto, calibrazione a tre centri, impostazioni della sorgente e telecamera virtuale.
- **Osservato:** ogni apertura lascia in memoria la finestra e i suoi figli (da 9 a 76 oggetti Qt per apertura).
- **Atteso:** crescita entro 5 oggetti dopo 50 cicli.
- **Test:** `tests/test_collaudo_ui.py::test_repeated_dialogs_do_not_leak_objects_threads_or_timers`.

### BUG-012 · STEP Hybrid convertiti in CRLF

- **Passi:** clonare su Windows con `core.autocrlf=true` ed eseguire `tests/test_hybrid_configuration.py`.
- **Osservato:** due test falliscono: l'hash SHA-256 del file STEP letto (`fc2fdd…`) differisce da quello registrato con terminatori LF (`8fa424…`). Solo `hardware/overhead/full_3d_printed` dichiara i CAD come binari.
- **Atteso:** file CAD identici su ogni sistema.

### BUG-013 · 3MF e versione di zlib

- **Passi:** eseguire `tests/test_printed_overhead.py::test_geometric_3mf_plates_are_reproducible` con Python 3.14.8 per Windows, che usa zlib-ng 2.2.4.
- **Osservato:** i 13 piatti hanno nomi, CRC, date e contenuto decompresso identici, ma i flussi deflate sono diversi, quindi l'hash dell'archivio cambia.
- **Bloccato da:** scelta del criterio. Si può confrontare il contenuto decompresso, salvare senza compressione oppure fissare la versione di zlib.

### BUG-014 · Attesa dell'emulatore nel thread grafico

- **Passi:** nella finestra Connessione e diagnostica scegliere l'emulatore con scenario «Timeout» e inviare un comando.
- **Osservato:** l'emulatore attende 300 ms nel thread grafico (120 ms con «Risposta ritardata»), oltre il limite di 200 ms del collaudo.
- **Atteso:** risposta simulata senza bloccare l'interfaccia.
- **Bloccato da:** `RobotDiagnostics.read` è sincrona per l'emulatore e per `DiagnosticUsb` (timeout 0,5 s). Correggere solo l'emulatore lo renderebbe diverso dal percorso reale. Spostare la lettura in un thread di lavoro cambia il percorso USB, che si convalida solo con il banco autorizzato (M11-01).

### BUG-015 · Nuova partita bloccata dopo un rifiuto del pianificatore

- **Contesto:** segnalazione dell'utilizzatore del 10 dicembre 2026 su `codex/anteprima-robot-integrata` (`44331f2`), Partita locale simulata.
- **Passi:** con una configurazione che non trova la traiettoria per la risposta del motore (per esempio Desktop Laterale 50 cm, 1.e4 d5), oppure durante una ricerca lunga, premere **Nuova partita** o **Apri…**.
- **Osservato:** la partita resta ferma e **Nuova partita** non fa nulla di visibile. `can_replace()` rifiutava la sostituzione con «Ripristina il simulatore prima di continuare» oppure «Attendi il calcolo in corso», mostrati solo nella barra di stato.
- **Correzione:** con il solo banco virtuale, **Nuova partita** e **Apri…** chiedono conferma indicando cosa interrompono (verifica della traiettoria, calcolo di Stockfish, movimento simulato o arresto), annullano i calcoli e ripartono dalla posizione iniziale. La partita fisica assistita conserva il controllo rigoroso. Il pannello 3D indica come proseguire dopo un rifiuto e durante una verifica lunga.
- **Evidenza:** `test_new_game_resets_after_an_unplannable_move`, `test_new_game_cancels_a_long_trajectory_search`, `test_new_game_can_be_declined_while_the_arm_is_blocked`. Durante la ricerca lunga di Overhead Printed l'interfaccia resta reattiva (pausa massima 79 ms) e la nuova partita la interrompe in 11 ms.

### BUG-016 · Salvataggio atomico interrotto da un blocco temporaneo di Windows

- **Contesto:** audit del 10 dicembre 2026 su `codex/audit-qualita-prestazioni` (base `790f0c4`), Windows 11, Python 3.14.8.
- **Passi:** salvare e rileggere ripetutamente lo stesso file JSON (partita, preferenze, profili) con `game.write_json`.
- **Osservato:** `os.replace` falliva saltuariamente con `PermissionError [WinError 5]` mentre antivirus o indicizzazione tenevano aperto il file appena scritto: 2–3 casi su 300 salvataggi, 1 su 100 nella misura di riferimento. L'utente vedeva un salvataggio non riuscito.
- **Correzione:** `_replace` ripete `os.replace` fino a sette volte con attese crescenti (1,38 s in totale). Il file precedente resta intatto finché la sostituzione non riesce; un blocco persistente solleva ancora l'errore e gli altri errori non vengono ripetuti.
- **Evidenza:** `tests/test_atomic_write.py` (4 test, falliti prima della correzione), 0 errori su 300 salvataggi e letture alternati.

### BUG-018 · Prove dell'impaginazione dipendenti dai font della sessione

- **Contesto:** regressione dell'audit del 10 dicembre 2026 (TASK-006), Windows 11, Qt 6.12.1, piattaforma `offscreen` impostata dai supporti di prova.
- **Osservato:** `test_preview_is_visible_by_default_and_the_checkbox_hides_it` e `test_view_mode_sizes_and_automatic_preview_are_saved` fallivano anche sul codice di riferimento `790f0c4` e su `4230f4a`, per cui il rapporto prove indicava 22 test superati. Senza `QT_QPA_FONTDIR` la piattaforma `offscreen` non trova i font di Windows e usa un ripiego largo circa il doppio: «Overhead · Hybrid Metal Frame» misura 377 px invece di 184 e la vista estesa ripiega sulla sola colonna. L'esito dipendeva dalle variabili della shell che avvia pytest.
- **Correzione:** `tests/conftest.py` imposta `QT_QPA_FONTDIR` sulla cartella dei font di Windows, se non già definita. Il codice dell'applicazione non cambia; nella finestra nativa i font erano già corretti.
- **Evidenza:** `tests/test_robot_preview.py` 22 superati senza variabili d'ambiente aggiuntive.

### BUG-017 · Rapporto strutturale e thread BLAS

- **Contesto:** audit del 10 dicembre 2026, `structural_report(Frame())` di Overhead stampato 3D, NumPy 2.5.5 con OpenBLAS, i7-13700K (24 thread logici).
- **Osservato:** con il numero di thread predefinito il rapporto richiede 1,35–2,43 s e l'importazione di NumPy impegna circa 760 MiB di memoria privata; con `OPENBLAS_NUM_THREADS=1` servono 0,36–0,37 s e 20 MiB. I due rapporti non sono identici: 1842 valori su 4028 differiscono per arrotondamento, 7 per il segno di un autovettore e alcuni picchi cadono su membri simmetrici diversi. Ogni impostazione è ripetibile, ma il risultato predefinito dipende dal numero di core del PC.
- **Prossimo passo:** decidere se fissare il numero di thread (per esempio a 1 all'avvio) e rigenerare i rapporti strutturali di riferimento con l'impostazione scelta. Finché la decisione manca, il comportamento resta invariato per non cambiare risultati robotici registrati.

## Come aggiornare il registro

1. Cerca una voce esistente prima di aggiungerne una. Riusa l'ID se proviene da [TASKS.md](../progetto/TASKS.md). Per le voci nuove usa il prossimo numero libero `TASK-NNN` o `BUG-NNN`, senza riutilizzare ID già assegnati.
2. Scegli l'ambito (`CORE`, `VISION`, `DESKTOP`, `OVERHEAD`, `ALL`) e la priorità. **Alta** per un blocco del flusso principale o di una verifica necessaria, **Media** per un impatto circoscritto, **Bassa** per miglioramenti minori.
3. Usa **Da fare → In corso → Chiuso** per i lavori e **Da verificare → Confermato → In corso → Chiuso** per i problemi. Usa **Bloccato** quando manca un prerequisito e indica quale. Per un problema specifica versione o commit, profilo, passi, risultato atteso e osservato, distinguendo prove virtuali e fisiche. Tieni dati personali, token e log grezzi in locale.
4. Alla chiusura sposta la riga in **Chiusi** con l'esito e un link alla prova o al commit. Conserva l'ID. Se la voce si ripresenta, riaprila con la nuova evidenza.

Aggiorna lo stato operativo qui. [TASKS.md](../progetto/TASKS.md) conserva i criteri e le tappe per versione, [PROGRESS.md](../progetto/PROGRESS.md) riepiloga i risultati, [TEST_REPORT.md](../prove/TEST_REPORT.md) conserva le prove e [KNOWN_LIMITATIONS.md](../guide/KNOWN_LIMITATIONS.md) descrive i limiti d'uso.

## Chiusi

| ID | Voce | Esito ed evidenza |
|---|---|---|
| BUG-002 | [Download Stockfish 19 interrotto](#bug-002--download-stockfish-19-interrotto) (CORE) | Download, verifica dell'archivio e risposta UCI `readyok` riusciti l'11 dicembre 2026 durante TASK-007; i test che richiedono Stockfish ora vengono eseguiti. |
| TASK-006 | Audit di qualità, prestazioni e documentazione tecnica (ALL), revisione 0.4.7.post2 | Nessuna nuova funzione. Pianificazione −31 / −40 % (Overhead, Hybrid) con traiettorie identiche, banco 3D −41 % con pixel identici, BUG-016 e BUG-018 corretti, BUG-017 aperto. Rapporti in `docs/optimization/`, architettura in `docs/architecture/`, `CLAUDE.md`. [Avanzamento](../optimization/WORK_PROGRESS.md) · [Confronto](../optimization/PERFORMANCE_COMPARISON.md) · [Prove](../prove/TEST_REPORT.md#audit-di-qualità-e-prestazioni--10-dicembre-2026) |
| BUG-018 | [Prove dell'impaginazione dipendenti dai font della sessione](#bug-018--prove-dellimpaginazione-dipendenti-dai-font-della-sessione) (CORE) | `tests/conftest.py` fornisce i font di Windows alla piattaforma `offscreen`; i due test dell'anteprima passano senza variabili esterne. Nessun cambiamento nell'applicazione. |
| BUG-016 | [Salvataggio atomico interrotto da un blocco temporaneo di Windows](#bug-016--salvataggio-atomico-interrotto-da-un-blocco-temporaneo-di-windows) (CORE) | Nuovo tentativo limitato di `os.replace` in `game.write_json`; il file precedente resta integro. `tests/test_atomic_write.py`, 0 errori su 300 cicli. [Avanzamento](../optimization/WORK_PROGRESS.md) |
| BUG-015 | [Nuova partita bloccata dopo un rifiuto del pianificatore](#bug-015--nuova-partita-bloccata-dopo-un-rifiuto-del-pianificatore) (CORE) | Con il banco virtuale, Nuova partita e Apri… interrompono calcoli e arresti dopo una conferma. Tre test in `tests/test_robot_preview.py`; regressione 631 superati, 2 falliti (BUG-013). [Prove](../prove/TEST_REPORT.md#anteprima-3d-integrata--10-dicembre-2026) |
| TASK-005 | Anteprima 3D integrata nella partita (CORE, quattro configurazioni) | Banco 3D nella Partita locale simulata, attivo per impostazione predefinita, con viste Classica, Digitale + Robot 3D e Robot 3D esteso salvate. Stessa sessione del Simulatore 3D, comandi di vista, pausa, arresto e replay virtuale. Scheda Lichess in sola lettura. Test `tests/test_robot_preview.py`, schermate 20–30 e controllo dell’impaginazione in Qt nativo. Regressione 628 superati, 2 falliti (BUG-013). [Prove](../prove/TEST_REPORT.md#anteprima-3d-integrata--10-dicembre-2026) |
| TASK-003 | Allenatore più didattico e voce naturale (CORE) | Giudizi in pedoni, minacce, posizioni critiche, esito della variante, mossa migliore e risposta dell’avversario dopo un errore. Voce neurale Piper offline come scelta automatica, con ritorno a Windows. Regressione 609 superati, 2 falliti (BUG-013). [Prove](../prove/TEST_REPORT.md#allenatore-e-voce-naturale--9-dicembre-2026) |
| TASK-001 | Riordino della radice del progetto (CORE) | 33 documenti spostati in `docs/` per argomento, 4 duplicati accorpati o rimossi, link, rapporti dell'interfaccia, pacchetto e ZIP Windows aggiornati. Test `tests/test_documentation_links.py`; regressione 572 superati, 2 falliti (BUG-013). [Prove](../prove/TEST_REPORT.md#riordino-della-documentazione--9-dicembre-2026) |
| V42-01 | Arrocco lungo del Nero e8c8 con il profilo predefinito | Correzione verificata nella scena ricostruita in simulazione. [Rapporto di affidabilità](../robotica/ROBOTICS_RELIABILITY_REPORT.md) |
| BUG-004 | [Avvio interrotto da preferenze JSON non oggetto](#bug-004--avvio-interrotto-da-preferenze-non-oggetto) | Le preferenze devono essere un oggetto JSON, anche con BOM; altrimenti avviso in italiano e valori predefiniti. Test `test_startup_with_unreadable_preferences_opens_with_defaults` |
| BUG-005 | [Calibrazioni robot sovrascritte dopo una preferenza non valida](#bug-005--calibrazioni-sovrascritte-dopo-una-preferenza-non-valida) | Il file illeggibile viene copiato in `settings.illeggibile-AAAAMMGG-HHMMSS.json` e l'avviso ne riporta il nome. Test `test_startup_with_unreadable_preferences_keeps_a_copy`, `test_invalid_preference_does_not_overwrite_robot_calibration` |
| BUG-006 | [Archivio di partita fisica con profilo danneggiato](#bug-006--archivio-fisico-con-profilo-danneggiato) | Profilo mancante o con campi estranei: archivio rifiutato in italiano, partita corrente invariata. Test `test_damaged_physical_archive_reports_error` |
| BUG-007 | [Errori ottici invisibili fuori da Visione AI](#bug-007--errori-ottici-invisibili-fuori-da-visione-ai) | Gli errori degli strumenti ottici compaiono anche nella barra di stato e negli eventi. Test `test_vision_tools_report_errors_on_the_page_that_hosts_them` |
| BUG-008 | [Tab bloccato sul menu laterale](#bug-008--tab-bloccato-sul-menu-laterale) | Il contenitore delle pagine e la sua barra nascosta non ricevono più il fuoco; il ciclo raggiunge menu, campo UCI e pulsanti di gioco. Test `test_keyboard_reaches_main_play_controls` |
| BUG-009 | [Strumenti ottici compressi in Calibrazione](#bug-009--strumenti-ottici-compressi-in-calibrazione) | L'anteprima ha un'altezza preferita tra 160 e 270 px: pulsanti alti 29 px e nessuna sovrapposizione a 100 % e 150 %. Test `test_pages_dialogs_and_board_render_without_layout_defects` |
| BUG-012 | [STEP Hybrid convertiti in CRLF](#bug-012--step-hybrid-convertiti-in-crlf) | `hardware/overhead/hybrid/.gitattributes` dichiara STEP, STL e 3MF come binari, come in `full_3d_printed`. Dopo un nuovo checkout `tests/test_hybrid_configuration.py` passa su Windows (5 su 5). |
| BUG-010 | [Carattere ridotto dopo il cambio di tema](#bug-010--carattere-ridotto-dopo-il-cambio-di-tema) | Segoe UI 10 pt è anche il carattere dell'applicazione: resta dopo ogni tema e vale ora anche per barra di stato, orologi e finestre di dialogo, prima a 9 pt. Altezza minima della finestra portata da 430 a 440 px perché in Partita scacchiera e orologi non si sovrappongano. Test `test_theme_change_keeps_interface_font`, `test_pages_dialogs_and_board_render_without_layout_defects` |
| BUG-011 | [Finestre modali non rilasciate](#bug-011--finestre-modali-non-rilasciate) | Le dieci finestre modali chiamano `deleteLater()` dopo `exec()`, dopo la lettura dei campi. Su 50 cicli la crescita passa da 12 500 oggetti Qt a meno di 5. Test `test_repeated_dialogs_do_not_leak_objects_threads_or_timers` |
