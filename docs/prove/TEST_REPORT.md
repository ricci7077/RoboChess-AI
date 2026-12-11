# Rapporto prove

## Advanced Graphics & Animations · 0.4.9.dev2 · 11 dicembre 2026

**Ambiente.** Come la 0.4.9.dev1; schermo 1920×1080 al 150 %. Ramo `codex/grafica-animazioni` da `4d89b94`
(TASK-010). Nessun robot, porta seriale, webcam, microfono, account o archivio personale: preferenze temporanee e
posizioni sintetiche.

| Esecuzione | Esito |
|---|---|
| Regressione completa | 912 test in tre parti, Qt offscreen: **897 superati**, 13 saltati (CadQuery 10, SciPy 2, Vosk 1), 2 falliti, cioè i due 3MF di BUG-013 già noti. Nessun fallimento dovuto a questo lavoro |
| Nuovi test | 96: `test_board_animation` 35 (tipi di mossa, tempo reale, nessuna coda, sincronizzazione, Fair Play), `test_board3d` 61 (pezzi, telecamera fissa, 64 caselle, interazione, promozioni, palette, qualità, ripiego sul 2D, preferenze, nessuna robotica). Le prove a pixel della 2D (`test_collaudo_grafica`) sono invariate |
| Qt nativo e offscreen | `scripts/capture_graphics.py --check-layout`: 10 scenari × 4 temi × 3 risoluzioni + finestra massimizzata, DPI 100 / 125 / 150 / 200 %: 496 combinazioni senza rilievi. 2560×1440 e 3840×2160 in offscreen (con i caratteri di Windows) a 100 / 150 / 200 %: 244 combinazioni senza rilievi; massimizzata offscreen a 150–200 % sotto la dimensione minima, non reale |
| Robotica | Nessun modulo robotico modificato; `plan_fingerprint` sul codice definitivo identico al riferimento negli 8 casi |
| Prestazioni | Ridisegno 2D da 2,6–11,6 a 0,5–1,6 ms, 3D 0,9–4,9 ms; animazioni 56–60 fotogrammi/s; nessun disegno a riposo; avvio invariato |

[Prove della grafica](../grafica/GRAPHICS_TEST_REPORT.md) · [Benchmark](../grafica/GRAPHICS_BENCHMARK.md)

## Game Modes & Elo Difficulty · 0.4.9.dev1 · 11 dicembre 2026

**Ambiente.** Come la 0.4.9.dev0: Windows 11 Pro x64, Python 3.14.8, SQLite 3.50.4, PySide6 / Qt 6.12.1,
python-chess 1.11.2, pytest 9.2.0, Stockfish 19 in `.local/stockfish` (UCI_Elo dichiarato 1320–3190). Ramo
`codex/modalita-elo` da `24295ce` (TASK-009). Nessun robot, porta seriale, webcam, microfono, account o archivio
personale usati: preferenze e archivi temporanei, dati sintetici.

| Esecuzione | Esito |
|---|---|
| Regressione completa `pytest -q -rfs`, Qt offscreen | 816 test in due parti, perché la prima esecuzione è stata interrotta dal sistema per memoria insufficiente al test 681. **Parte 1 (1–681):** 3 falliti, gli altri superati o saltati (CadQuery, SciPy). Falliti: i due 3MF di BUG-013 e `test_collaudo_grafica` (etichetta Fair Play troncata di 5 px a 744×440 per l'edizione più lunga, corretto abbreviandola). **Parte 2 (682–816) più archivio, modalità e difficoltà:** 182 superati, 1 saltato (Vosk), 2 falliti dovuti a questo lavoro e corretti: suggerimento dell'anteprima senza «simulate» e `test_voice_qt` che usava l'impostazione rimossa `digital_mode` (ora avvia la partita con `GameConfig`). **Dopo le correzioni:** `test_voice_qt` e `test_robot_preview` 29/29; suite grafiche, Allenatore, analisi, online e link 187/187. Restano solo i due fallimenti noti di BUG-013 |
| Nuovi test | 37: `test_difficulty` 16 (livelli, validazione, intervallo dichiarato, opzioni UCI al comando `go` con il motore simulato `tests/uci_double.py`, riduzione sperimentale, promozioni, Allenatore e analisi a forza piena, 2 con Stockfish 19 reale), `test_game_modes` 21 (nuova installazione senza robot, preferenze precedenti, scelte ricordate, partita digitale con simulatore, cinematica, `resolve_move`, `plan_route` e `obstacle_check` sostituiti da funzioni che falliscono, promozioni, Nero con Stockfish che apre, incremento, configurazione simulata, passaggio a senza robot, cambio di modalità e di livello, seme riproducibile, webcam mai accesa, Fair Play, finestra a tre risoluzioni × quattro temi, migrazione 3 → 4, statistiche per livello). Aggiornati `test_robot_preview`, `test_control_center`, `test_archive_gui`, `test_analysis_store` |
| Qt nativo | `scripts/capture_game_modes.py --check-layout`: 6 viste × 4 temi × 3 risoluzioni × DPI 100 / 125 / 150 %, 216 combinazioni senza rilievi (ricontrollato a DPI 150 % dopo il cambio dell'edizione). Durante lo sviluppo una prova offscreen aveva rilevato lo scorrimento del pannello della partita a 1280×720, corretto. Schermate sintetiche in `docs/ui/screenshots/modalita/`, esaminate una per una |
| Robotica | `scripts/plan_fingerprint.py` su `main` e sul ramo: SHA-256 identici negli 8 casi sentinella (incluso il rifiuto previsto di printed-capture). Modifiche ai moduli robotici limitate alla lettura del profilo (`session.profile`) |

[Modalità](../gioco/GAME_MODE_SELECTION.md) · [Difficoltà](../gioco/ENGINE_DIFFICULTY.md) · [Limiti dell'Elo](../gioco/ELO_LIMITATIONS.md)

## Advanced Game Analysis · 0.4.9.dev0 · 11 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8, SQLite 3.50.4, PySide6 / Qt 6.12.1, python-chess 1.11.2, pytest 9.2.0, 24 processori logici. Stockfish 19 in `.local/stockfish`; CadQuery, SciPy e Vosk assenti. Ramo `codex/analisi-partite-0.4.9` da `c64735d` (TASK-008). Nessun robot, porta seriale, webcam, microfono, account o archivio personale usati: archivi temporanei e partite sintetiche.

| Esecuzione | Esito |
|---|---|
| Regressione di partenza su `c64735d` | 716 superati, 2 falliti (BUG-013), 13 saltati in 780 s |
| Regressione finale `pytest -q -rs`, Qt offscreen | **764 superati, 2 falliti, 13 saltati** in 821 s. Falliti: solo i due 3MF di BUG-013. Saltati: 10 CadQuery, 2 SciPy, 1 Vosk, come nella base. Le regressioni intermedie avevano rilevato un controllo dei link (rapporto non ancora scritto) e una misura instabile dello strumento di collaudo grafico, che ha portato a correggere il riepilogo schiacciato di «Le mie partite» |
| Nuovi test | 48: `test_analysis_metrics` 22, `test_analysis_store` 5, `test_analysis_service` 10 (uno con Stockfish 19 reale), `test_analysis_gui` 11; aggiornato `test_control_center` (17 pagine) |
| Qt nativo | `scripts/capture_analysis.py --check-layout`: 8 viste × 4 temi × 3 risoluzioni × DPI 100 / 125 / 150 %, 288 combinazioni senza rilievi dopo le correzioni; archivio ricontrollato, 288 senza rilievi. Schermate sintetiche in `docs/ui/screenshots/analisi/` |
| Benchmark | Stockfish reale su partite sintetiche: partita equilibrata di 80 semimosse in 11,8 s (Rapida), 64,9 s (Standard), 195,8 s (Approfondita); cache 0,10 s; annullamento 1 ms. [Benchmark](../analisi/ANALYSIS_BENCHMARK.md) |
| Robotica | Nessun modulo robotico modificato salvo il server web locale (pagina `/analisi` in sola lettura) |

[Rapporto completo dell'analisi](../analisi/ANALYSIS_TEST_REPORT.md)

## Game Archive & Player Statistics · 0.4.8.dev0 · 11 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8, SQLite 3.50.4, PySide6 / Qt 6.12.1, pytest 9.2.0, i7-13700K. Stockfish 19 in `.local/stockfish` (BUG-002 chiuso); CadQuery, SciPy e Vosk assenti. Ramo `codex/archivio-partite-0.4.8` da `b1d5241` (TASK-007). Nessun robot, porta seriale, webcam, microfono, account personale o database personale usati: solo dati sintetici e risposte HTTP simulate.

| Esecuzione | Esito |
|---|---|
| Regressione completa finale `.\.venv\Scripts\python -m pytest -q -rs`, Qt offscreen | **716 superati, 2 falliti, 13 saltati** in 756 s. Falliti: solo i due test 3MF di BUG-013. Saltati: 10 CadQuery, 2 SciPy, 1 Vosk; i 5 test Stockfish ora vengono eseguiti |
| Regressione intermedia | 708 superati, 5 falliti, 1 errore: aspettative della finestra (12 pagine), strumento di collaudo senza supporto per campi data e modelli a lista, pulsanti compressi a DPI 150 %. Corretti; nessuna aspettativa preesistente indebolita |
| Nuovi test | 68 nell'archivio: `test_archive_store` 27, `test_archive_import` 14, `test_archive_stats` 7, `test_archive_service` 11, `test_archive_gui` 9; più la classificazione riservata del database personale in `test_development_portability` |
| Qt nativo | `scripts/capture_archive.py --check-layout`: 4 temi × 3 risoluzioni × 8 viste × DPI 100 / 125 / 150 %, 288 combinazioni senza rilievi. Schermate sintetiche esaminate una per una (corretti i colori di tabelle e date nel tema scuro) |
| Prestazioni | 10 000 partite: prima pagina 0,9 ms, filtri combinati 30 ms, statistiche 207 ms, importazione PGN 124 partite/s in background, reimportazione 0,1 s, database 23 MB |
| Robotica | Nessun modulo robotico modificato, salvo il server web locale (nuova pagina `/archivio` in sola lettura): traiettorie, pose e rapporti invariati |

[Rapporto completo dell'archivio](../archivio/ARCHIVE_TEST_REPORT.md)

## Audit di qualità e prestazioni · 10 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8, PySide6 / Qt 6.12.1, pytest 9.2.0, i7-13700K. Stockfish, CadQuery, SciPy e Vosk assenti; pesi neurali assenti. Ramo `codex/audit-qualita-prestazioni` da `790f0c4` (tag locale `baseline-audit-0.4.7.post1`), ambito ALL (TASK-006). Nessun robot, porta seriale, webcam, microfono o account usati.

| Esecuzione | Esito |
|---|---|
| Regressione completa `.\.venv\Scripts\python -m pytest -q -rs`, Qt offscreen | **641 superati, 3 falliti, 18 saltati** in 635 s, prima della stesura del confronto prestazioni. Falliti: i due test 3MF di BUG-013 (bloccato) e il controllo dei link, per il rapporto di confronto non ancora scritto. Saltati: 5 Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk, come nella baseline. Esito finale nella riga seguente |
| Regressione completa finale, codice definitivo | **642 superati, 2 falliti, 18 saltati** in 318 s, uscita 1. Falliti: solo i due test 3MF di BUG-013. Saltati: 5 Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk. Una regressione intermedia aveva rilevato il nome lungo dell'edizione troncato nell'intestazione a 744 × 440 (`test_collaudo_grafica`): l'intestazione usa ora il nome breve, il titolo della finestra quello completo |
| Primo giro della regressione | 640 superati, 4 falliti: oltre a BUG-013, due test dell'anteprima falliti anche sul codice di riferimento per i font della piattaforma offscreen (BUG-018, corretto in `tests/conftest.py`) |
| Nuovi test | `tests/test_atomic_write.py` (4, BUG-016, falliti sul codice di riferimento), `tests/test_planning_equivalence.py` (7: prefiltro delle collisioni contro l'implementazione 0.4.7.post1 su 3000 segmenti per 5 dimensioni, contatti al bordo, cinematica bit per bit con `np.cross`) |
| Traiettorie | `scripts/plan_fingerprint.py`: impronte SHA-256 identiche al codice di riferimento per 8 casi sentinella (risposta e cattura in Desktop, Laterale, Overhead stampato, Hybrid), esiti e numero di pose compresi |
| Banco 3D | Hash dei pixel identici al codice di riferimento per 4 configurazioni × 3 viste |
| Qt nativo | `scripts/capture_robot_preview.py --check-layout`: 15 combinazioni di vista e finestra (1280 × 720, 1366 × 768, 1920 × 1080) senza rilievi; schermate locali in `.local/audit/screens` con titolo `0.4.7.post2 · Code Quality & Performance Edition` |
| Prestazioni | Esecuzioni alternate sui core P: pianificazione −31 / −40 % (sospese), −4 / −13 % (appoggiate); disegno del banco −41 %; mosse simulate −26 / −28 %; salvataggi falliti da 1–2 su 100 a 0 su 500; avvio e memoria invariati. [Confronto](../optimization/PERFORMANCE_COMPARISON.md) |

## Anteprima 3D integrata · 10 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8, PySide6 / Qt 6.12.1, pytest 9.2.0. Monitor 2560 × 1440 a 96 DPI. Stockfish, CadQuery, SciPy e Vosk assenti. Ramo `codex/anteprima-robot-integrata` da `9caf82b`. Ambito CORE (TASK-005), con verifica delle quattro configurazioni. Non cambiano cinematica, profili, CAD o pianificazione. Nessun robot, porta seriale o webcam usati.

Il motore manca, quindi le prove sostituiscono soltanto la scelta della mossa di Stockfish. Traiettorie, prese, depositi e rifiuti sono pianificati ed eseguiti dal simulatore reale.

| Esecuzione | Esito |
|---|---|
| Regressione completa `.\.venv\Scripts\python -m pytest -q`, Qt offscreen | **631 superati, 2 falliti, 18 saltati** in 656 s, uscita 1, sul codice finale con la correzione di BUG-015 (prima della correzione: 628 superati, stessi falliti). Falliti: i due test 3MF di BUG-013, bloccato. I saltati coincidono con la baseline: 5 Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk. Nessuna violazione di accesso alla chiusura |
| `tests/test_robot_preview.py` | **22 superati**. Coprono: anteprima predefinita e casella; Nuova partita dopo un rifiuto del pianificatore, durante una ricerca lunga e con la conferma rifiutata (BUG-015); scena completa al primo fotogramma dopo una partita digitale; tre viste e scacchiera almeno al 97 % della vista classica, senza scorrimento a 1280 × 720, 1366 × 768 e 1920 × 1080; due clic, trascinamento e SAN con anteprima visibile; nessun calcolo nelle partite digitali; nessun disegno ad anteprima nascosta; animazione, pausa, arresto e replay senza modifiche alla partita; cattura e4d5 verso il deposito; rifiuto di d7d5 sul Laterale non registrato e recuperabile; selettori sincronizzati e bloccati in movimento; mossa e7e5 verificata sulle quattro configurazioni; preferenze salvate e valori non validi; Concentrazione e menu compresso; limite del registratore; scheda Lichess con le sole mosse confermate e Fair Play attivo |
| Suite interessate: `test_gui`, `test_desktop_ux`, `test_viewport`, `test_robot_configuration`, `test_control_center`, `test_online`, `test_collaudo_ui`, `test_collaudo_grafica` e la nuova suite | 159 superati, 3 saltati (Stockfish) in 132 s |

### Nuova partita dopo un rifiuto (BUG-015)

Segnalazione dell'utilizzatore: dopo un rifiuto del pianificatore la partita restava ferma e **Nuova partita** non rispondeva. Sul codice di `44331f2` falliscono i due test che riproducono il blocco. Il terzo, che rifiuta la conferma e verifica che la partita resti intatta, passa sia prima sia dopo. Dopo la correzione passano tutti. Durante la ricerca della risposta g8f6 su Overhead Printed, dopo 1.e4 d5 2.exd5, il timer Qt da 10 ms ha registrato 666 scatti in 8 s, con pausa massima di 79 ms. **Nuova partita** ha interrotto la ricerca in 11 ms. Suite interessate dopo la correzione: 165 superati, 3 saltati (Stockfish).

### Impaginazione in Qt nativo

`scripts/capture_robot_preview.py --check-layout`, finestra Windows nativa con `QT_SCALE_FACTOR` 1, 1,25 e 1,5. Dimensioni 1280 × 720, 1366 × 768 e 1920 × 1080. Viste: Digitale + Robot 3D, esteso, Classica, Concentrazione e menu compresso. In tutte le 45 combinazioni ci sono **0 rilievi** dei controlli del collaudo grafico (sovrapposizioni, testo eliso, controlli compressi o fuori finestra) e nessuno scorrimento orizzontale.

| Scala | Casella della scacchiera, Classica → anteprima | Altezza della scena (anteprima / esteso) | Scorrimento verticale della colonna |
|---|---|---|---|
| 100 % | 55,9 → 55,9 px a 1280 × 720; 100,9 → 100,9 px a 1920 × 1080 | 167–452 px / 461–821 px | no |
| 125 % | 37,1 → 37,1 px a 1280 × 720; 73,1 → 73,1 px a 1920 × 1080 | 160–273 px / 160–601 px | sì a 1280 × 720 e 1366 × 768 |
| 150 % | 25,1 → 25,1 px a 1280 × 720; 55,1 → 55,1 px a 1920 × 1080 | 160 px / 160–457 px | sì, tranne la vista estesa a 1920 × 1080 |

La prima esecuzione ha trovato una colonna destra tagliata in orizzontale nelle viste Classica ed estesa e il nome della configurazione eliso. Correzioni: larghezza minima della colonna calcolata sui controlli, passaggio alla vista estesa in colonna quando tre colonne non entrano, selettore adattato al nome, margine articolare spostato nel suggerimento. Il controllo è conservato nello script.

`--window-states`: finestra normale 1240 × 760 e massimizzata 2560 × 1369 su schermo 2560 × 1440, scacchiera quadrata e banco visibile in entrambe.

`scripts/collaudo_grafico.py` offscreen, scale 1, 1,25 e 1,5, con le nuove viste partita, Concentrazione, menu compresso, banco Lichess e quattro temi: 141, 89 e 89 schermate e 10 finestre per scala, nessun avviso Qt, scacchiera senza differenze. L’unico rilievo è quello già accettato di Hardware alla larghezza minima. Le esecuzioni precedenti avevano trovato:

- sovrapposizioni nella scheda Lichess **Banco 3D** alla dimensione minima e a 150 %, corrette con lo scorrimento della scheda e una nota più breve;
- a 150 % e 1280 × 720, una scena schiacciata e una barra orizzontale nel primo fotogramma della Partita dopo una partita digitale. La scena, nascosta nelle partite digitali, tornava visibile dentro un divisore dimensionato a vuoto. Ora il divisore viene ricalcolato e l’area di scorrimento si adatta alla comparsa della pagina. Test `test_preview_is_complete_on_the_first_frame_after_a_digital_game`.

### Schermate

Undici schermate Qt native a 1366 × 768 in `docs/ui/screenshots/20-…` – `30-…`, acquisite in 35 s da `scripts/capture_robot_preview.py`, con partite e account sintetici. [Indice](../ui/INTERFACCIA.md#schermate-acquisite)

**Non verificato.** Robot reale, webcam e Lichess reale: fuori ambito e non autorizzati. DPI di sistema Windows al 125 e 150 %: simulati con `QT_SCALE_FACTOR` sullo stesso monitor. Risposte reali di Stockfish: motore assente.

## Allenatore e voce naturale · 9 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8, PySide6 / Qt 6.12.1, pytest 9.2.0, Qt offscreen. Piper 1.9.0 con onnxruntime 1.32.0 su CPU e voce `it_IT-paola-medium` in `.local/voice/piper`, SHA-256 verificato. Voci Windows OneCore: Cosimo ed Elsa. Stockfish, CadQuery, SciPy e Vosk assenti. Ramo `codex/coach-voce-naturale` da `917c3b1`. Ambito CORE (TASK-003): allenatore, voce e interfaccia. Nessuna modifica a robotica, visione o profili Desktop e Overhead. Nessun robot, porta seriale o webcam usati.

| Esecuzione | Esito |
|---|---|
| Regressione completa `.\.venv\Scripts\python -m pytest -q` | **609 superati, 2 falliti, 18 saltati** in 417 s, uscita 1. Falliti: i due test 3MF di BUG-013, bloccato. I saltati coincidono con la baseline: 5 Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk |
| Nuovi test `tests/test_coach_insight.py` | 20 superati: giudizi a parole, minacce (matto, pezzo non difeso, attaccante minore, scacco), esito della variante con ultima cattura esclusa, posizioni critiche, consigli dopo un errore, risposta dell’avversario conservata e pannello Qt |
| Nuovi test `tests/test_voice_piper.py` | 6 superati, compresa la sintesi Piper reale in memoria: WAV mono 16 bit a 22 050 Hz, più corto con velocità maggiore. Installatore verificato offline contro un file manomesso |
| `tests/test_voice_qt.py` | 7 superati, compresa la preferenza automatica per Piper e il ritorno a Windows dopo un errore simulato |
| Suite mirate dopo l’ultima modifica a `voice_qt.py` | 96 superati, 2 saltati (Vosk, Stockfish) |
| Riproduzione reale sugli altoparlanti | Un processo Piper ha pronunciato una frase di circa 2 s, completata in 3,0 s compreso l’avvio. La qualità percepita va confermata dall’utilizzatore |

Le prove dell’allenatore usano analisi Stockfish simulate, perché il motore manca. `conftest.py` punta `ROBOCHESS_PIPER_DIR` a una cartella vuota, quindi le prove dell’interfaccia non riproducono audio reale.

## Copertura del Desktop Laterale 50 cm · 9 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8 (zlib-ng), PySide6 / Qt 6.12.1, pytest 9.2.0. Stockfish, CadQuery, SciPy e Vosk assenti. Ramo `codex/desktop-lateral-copertura` dalla base `03c6eee`. Ambito DESKTOP e CORE (TASK-002, DESKTOP-004E): `articulated.py` e `session.py` cambiano solo nei rami attivi con la configurazione Laterale. Nessuna prova ha usato robot, porte seriali, Wi-Fi o webcam.

| Esecuzione | Esito |
|---|---|
| Regressione completa, baseline `03c6eee` | 572 superati, 2 falliti, 18 saltati in 486 s. Falliti: i due test 3MF di BUG-013. BUG-003 non osservato |
| Regressione completa, finale `d00a131` | **581 superati, 2 falliti, 18 saltati** in 339 s, uscita 1. Falliti: i due test 3MF di BUG-013, bloccato. BUG-003 non osservato. I saltati sono gli stessi della baseline: 5 Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk |
| Nuovi test `tests/test_lateral_coverage.py` | 9 superati: re catturato in e6 → f7, en passant e5 → f6 e promozione h7 → h8 con recupero dal deposito, che fallivano prima; rifiuto geometrico immediato di b2b4 e d7d5; presa del re; parametri di sicurezza invariati; ricerca a strati con salti entro 0,55 rad; rigioco perturbato; prova dei due ordini dopo un arrocco riuscito, che falliva prima della correzione dello script |
| Campagna di copertura, livelli A–E, «prima» e «dopo» | B da 672/1004 a 856/856, C da 26/126 a 103/103, D da 746/1807 a 1483/1483 mosse raggiungibili. Timeout da 68 a 0. Nessun caso riuscito prima fallisce dopo. [Rapporto](../../hardware/desktop/lateral_500/COPERTURA.md) |
| Desktop originale, rigioco di `reports/robotics-043-campaign.json.gz` con `scripts/verify_robotics.py --repeat` | 20/20 scenari con lo stesso esito e lo stesso numero di mosse registrati |
| Overhead, rigioco di `reports/overhead-043-campaign.json.gz` | 20/20 scenari con lo stesso esito e lo stesso numero di mosse registrati |
| Overhead Hybrid, `scripts/check_hybrid_transfers.py` | 8/8 verificati, uguale su `03c6eee`. Il rapporto versionato P01 (7/8, BUG-001) è stato ripristinato dopo la prova |
| V42-01 e8c8 | Superato `test_v42_01_neutral_roll_clears_d8_without_changing_inventory` nella regressione completa |

Il tag `baseline-desktop-0.4.3` non esiste né in locale né sul remoto. Il confronto Desktop usa quindi la campagna 0.4.3 registrata in `reports/`. `scripts/hardware_survey.py` non comprende il profilo Laterale e non è stato rieseguito. Le partite con Stockfish non sono state eseguite perché il motore manca.

## Riordino della documentazione · 9 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8 (zlib-ng), PySide6 / Qt 6.12.1, pytest 9.2.0, branch `main`. Stockfish, CadQuery, SciPy e Vosk assenti. Solo documentazione, percorsi dei rapporti e packaging: nessuna modifica a logica di gioco, visione o robotica, quindi l'impatto su Desktop e Overhead è limitato ai link dei loro rapporti (TASK-001).

| Esecuzione | Esito |
|---|---|
| `tests/test_documentation_links.py` prima dello spostamento | Link relativi validi; il controllo della radice fallisce come atteso con 40 documenti |
| `tests/test_documentation_links.py` e `tests/test_portable_windows.py` dopo lo spostamento | 4 superati |
| Regressione completa `.\.venv\Scripts\python -m pytest -q` | **572 superati, 2 falliti, 18 saltati** in 299 s, uscita 1. Falliti: i due test 3MF di BUG-013, bloccato, come nel collaudo software |
| Saltati | 5 richiedono Stockfish, 10 CadQuery, 2 SciPy, 1 Windows con il modello Vosk |
| `data-files` di `pyproject.toml` | Ogni voce corrisponde ad almeno un file esistente |

## Collaudo software · 9 dicembre 2026

**Ambiente.** Windows 11 Pro x64, Python 3.14.8 (zlib-ng 2.2.4), PySide6 / Qt 6.12.1, pytest 9.2.0, Qt offscreen. Stockfish, CadQuery, SciPy e Vosk assenti. Branch `codex/collaudo-software` dalla base `8599ded`. [Rapporto](../../reports/COLLAUDO_SOFTWARE.md)

| Esecuzione | Esito |
|---|---|
| Regressione completa, baseline `8599ded` | 511 superati, 4 falliti, 18 saltati in 308 s, uscita 1. Falliti: due test Hybrid per i file STEP estratti in CRLF (BUG-012) e due test di riproducibilità 3MF con zlib-ng (BUG-013) |
| Regressione completa, finale `5e77f60` | **570 superati, 2 falliti, 18 saltati** in 298 s, uscita 1. Falliti: i due test 3MF di BUG-013, bloccato |
| Saltati | 5 richiedono Stockfish, 10 CadQuery, 2 SciPy, 1 Windows con il modello Vosk |
| Nuovi test del collaudo | `tests/test_collaudo_ui.py` (50) e `tests/test_collaudo_grafica.py` (7): tutti superati |
| Selezione mirata: test di visione, calibrazione guidata e `test_desktop_ux.py` | 65 superati, poi `0xC0000005` alla chiusura (BUG-003), uguale con e senza le correzioni |

Le prove richiedono solo Windows con i caratteri di sistema. Nessuna prova ha usato Stockfish, webcam, porte seriali o hardware. Il collaudo ha chiuso BUG-004…BUG-012; BUG-013 e BUG-014 restano bloccati. [Registro](../registro/README.md)

## Portabilità Windows · 9 dicembre 2026

Su Windows x64, un clone di prova ottenuto dal ramo remoto e dal delta locale ha ricreato l’ambiente virtuale con Python 3.13.18 scaricato e verificato. Il ripristino con CAD ha installato gli artefatti fissati e superato pip check. Il controllo ha verificato 33/33 file esterni installati. La suite mirata di portabilità ha verificato i 194 checkpoint Overhead Printed e le operazioni di backup, hash e protezione dei file preesistenti. I due casi mancanti storici restano registrati. [Ripristino](../guide/RESTORE_GUIDE.md) · [Indice campagne](../common/CAMPAIGN_INDEX.md)

Il controllo nativo ha caricato ChessQ Lite V6 in CPU, ChessCam LiteRT e Vosk, aperto Qt con quattro configurazioni e completato l’handshake Stockfish. CadQuery 2.8.0, CasADi 3.8.2 e Lib3MF si importano in un processo dedicato. L’import CadQuery nello stesso processo dopo Qt e i runtime di inferenza ha incontrato un conflitto DLL su questa postazione. Il controllo di portabilità separa i processi.

## UI & UX Edition · 0.4.7.post1

**Ambiente.** Windows 11 x64, Python 3.13.18, PySide6 6.12.0 e OpenCV 5.1.0. Verifica UCI separata con Stockfish 19 locale. Baseline `baseline-ui-ux-0.4.7` sul commit `c562429`.

### Regressione generale Windows

L’unica esecuzione completa, in Qt nativo, ha dato **522 superati, 0 falliti, 0 saltati** in 36 min 08,65 s, con uscita 0. La suite completa era partita sul primo assetto del redesign. Le prove mirate e di impaginazione riportate di seguito coprono i sorgenti finali, compreso il controllo aggiuntivo delle preferenze precedenti.

### Suite mirate Windows

| Esecuzione | Esito |
|---|---|
| Selezione estesa Qt nativo, sorgenti in staging | 159 superati, 0 falliti, 0 saltati in 3 min 19,65 s. Violazione di accesso alla chiusura di Python dopo il riepilogo di pytest |
| Controllo sulla baseline isolata `c562429` | 155 superati, 0 falliti, 0 saltati in 3 min 05,05 s. `pytest.main` restituisce 0, seguito dalla stessa violazione di accesso Windows `0xC0000005` |
| Selezione estesa con una sola `QApplication` condivisa | 159 superati, 0 falliti, 0 saltati in 3 min 42,05 s. Restituzione 0 da `pytest.main`, seguita da `0xC0000005` |
| Verifica Qt nativa mirata su navigazione, primo turno del Nero e webcam simulata | 8 superati, 0 falliti, 0 saltati in 17,40 s, uscita 0 |
| Nuovi test desktop in Qt offscreen | 4 superati, 0 falliti, 0 saltati in 14,45 s, uscita 0 |

Il controllo della baseline riproduce il problema di chiusura della selezione estesa. L’esecuzione di acquisizione delle schermate chiude normalmente la finestra Qt nativa e il processo.

Le prove di sviluppo hanno fatto correggere la selezione della pagina già aperta, l’identità della scheda Webcam dopo l’introduzione dello scorrimento e il messaggio di origine selezionata nelle mosse online. Le asserzioni di regressione sono conservate.

### Comandi, partite e protezioni

| Area | Evidenza |
|---|---|
| Navigazione e preferenze | Pulsanti Qt, pagina selezionata, menu compatto, F11, riapertura di temi e aspetto scacchiera, preferenze precedenti |
| Locale | Mouse, trascinamento, SAN/UCI, rotazione, orologi, promozione, salvataggi e ripristino |
| Lichess | Server HTTP di prova su loopback. Prima risposta del Nero a 1.c4 con Concentrazione attiva, verifica separata dell’invio e della conferma dallo stream, trascinamento e tastiera |
| Fair Play e webcam | Provider simulato. Navigazione, cambio di modalità, recupero, blocco UCI, Allenatore e web locale, conferma ottica per entrambi i colori |
| Robotica | Desktop originale, Desktop Laterale 50 cm, Overhead Printed e Overhead Hybrid tramite selettore Qt. Teach & Playback, calibrazione virtuale, emulatore, arresto software e inventario |

### Dimensioni e DPI

Qt nativo Windows con `QT_SCALE_FACTOR` a 1, 1,25 e 1,5 su un monitor da 1920 × 1080 e 96 DPI. Le prove hanno visitato le dodici pagine e controllato la scacchiera quadrata e i comandi della partita online a finestra ridotta. A 1920 × 1080 è stato usato lo schermo intero di Qt.

| Dimensione obiettivo | 100% | 125% | 150% |
|---|---|---|---|
| 1280 × 720 | 1280 × 720 | 1280 × 720 | 1280 × 720 |
| 1366 × 768 | 1366 × 768 | 1366 × 768 | 1367 × 768 |
| 1920 × 1080 | 1920 × 1080 | 1920 × 1080 | 1920 × 1080 |

Lo scarto di un pixel deriva dall’arrotondamento a 1,5×. La risoluzione 2560 × 1440 richiede un display più grande. La scala di sistema Windows è rimasta al valore del monitor.

Il controllo della palette ha misurato un rapporto di contrasto minimo di 5,98:1 tra le sei coppie semantiche considerate nei quattro temi, comprese le etichette secondarie sui controlli e il testo del pulsante di arresto.

### Schermate e limiti della verifica

Acquisite 19 schermate dal programma in esecuzione. Le viste del desktop sono a 1366 × 768 e le finestre tecniche hanno le rispettive dimensioni native. Le partite, gli account di esempio e i fotogrammi sono sintetici. Il collaudo con webcam reale e avversario Lichess resta nella procedura supervisionata. [Indice delle immagini](../ui/INTERFACCIA.md#schermate-acquisite)

La build della wheel ha incontrato un errore temporaneo di accesso nella sandbox e il virtualenv non contiene `setuptools`. La consegna usa il launcher dal repository.

## Physical Online Chess · 0.4.7

**Windows x64, Qt nativo, 8 dicembre 2026.** Python 3.13.18, PySide6 6.12.0, OpenCV 5.1.0, ONNX Runtime 1.32.0. La regressione mirata di Online, Visione AI e voce ha dato **114 superati, 0 falliti, 0 saltati** in 44,53 s. Una prova di sintesi Windows e Vosk è stata esclusa dal comando. La regressione generale e le campagne robotiche sono fuori da questa verifica.

| Area | Evidenza simulata |
|---|---|
| Partita fisica, Bianco e Nero | Webcam sostituita da un doppio, fotogrammi sintetici distinti e provider Lichess di prova. Conferma manuale, un invio anche con doppio clic, risposta HTTP distinta dall’eco dello stream, replica avversaria verificata, proposta scaduta, disconnessione, rifiuto e ripresa |
| Riconoscimento e inventario | Quattro orientamenti, pezzo incerto o senza tipo, cambiamento ottico assente, posizione fisica errata, cattura, arrocco corto e lungo, en passant, promozione con originale catturato e promozione impossibile |
| Online digitale e Fair Play | Server HTTP in loopback, selezione, trascinamento e tastiera. Il passaggio esplicito dalla webcam al digitale conserva la partita. Blocco UCI, Allenatore e suggerimenti anche dopo perdita dello stream e cambio di scheda. Scacco, matto, patta, resa, tempo esaurito e annullamento |
| Voce e schermata | Test della consegna dei messaggi tecnici all’assistente esistente, finestre Qt con dati sintetici e controllo di apertura e chiusura dell’anteprima. Ispezione della schermata con una finestra di 1150 × 818 px. Le verifiche vocali usano doppi di prova |

**Prova separata dei pesi reali, senza webcam.** Il modello ChessQ Lite V6 è stato eseguito in CPU su due immagini schematiche di `render_scene`. La posizione iniziale aveva 30 tipi restituiti e 2 caselle incerte. Dopo e2e4 il modello ha restituito 31 tipi e 1 casella incerta. Il criterio di lettura completa rifiuta entrambe le immagini. I tempi osservati sono stati 5,39 s a freddo e 3,24 s al secondo fotogramma. Il test del flusso di gioco fornisce invece alla pipeline immagini e letture sintetiche controllate, per verificare in modo riproducibile anche i casi positivi. Il risultato su immagini schematiche indica la necessità di misurare accuratezza e latenza sul set reale.

**Collaudo personale ancora aperto.** Webcam e illuminazione del banco, effettiva distinzione dei pezzi, voce riprodotta, orologi e scambio di mosse con un avversario Lichess reale. Le partite precedenti riferite dall’utilizzatore riguardano il flusso digitale. [Procedura di prova](../common/ONLINE_MULTIPLAYER.md)

## Interfaccia partita Online · 0.4.6.dev2

L’utilizzatore ha riferito di aver completato una partita Lichess con l’Anteprima 2. Il risultato mostrato nello screenshot è uno scacco matto. Questa è un’osservazione della versione precedente al nuovo layout.

L’Anteprima 3 è stata provata in Qt nativo con dati sintetici. Le prove verificano il passaggio dalla lobby alla partita, il cambio di turno, l’orientamento e l’orologio evidenziato, la cronologia a due colori, la risposta alla patta e la conclusione. Dopo l’esito, **Nuova partita** torna all’abbinamento e **Vedi ultimo risultato** riapre la stessa posizione senza inviare richieste. I test su loopback verificano ancora due clic, trascinamento, tastiera e conferma delle mosse.

**Qt nativo Windows** · 44 superati in 18,68 s, 0 falliti, 0 saltati. Python 3.13.18, PySide6 6.12. Verifica visiva separata di lobby, partita e risultato con dati sintetici, con finestra da circa 1084 a 1440 px.

**Regressione Windows completa con Qt offscreen** · 499 superati in 29 min 18,03 s, 0 falliti, 0 saltati.

## Comandi di gioco online · 0.4.6.dev1

Il secondo tentativo reale del Nero ha mostrato 1.c4 e lo stato finale «Annullata». L’esito finale non documenta il turno visualizzato prima dell’annullamento né la consegna del clic. La causa del caso reale resta da determinare.

La prova Windows nativa usa il client Lichess dell’app contro un server in loopback, con autenticazione sintetica, abbinamento e flussi HTTP a blocchi. I clic sono inviati alla finestra Qt massimizzata e raggiungono il widget attraverso la normale distribuzione degli eventi. Dopo 1.c4 il doppio riceve una mossa da due clic. Nei turni seguenti riceve una mossa per trascinamento e una da tastiera. Le mosse rimangono in attesa fino alla cronologia dello stream. La prova verifica il blocco prima del proprio turno e il resoconto copiabile privo di credenziali, identificativi di gioco e coordinate.

**Qt nativo Windows** · 43 superati in 13,13 s, 0 falliti, 0 saltati. Python 3.13.18, PySide6 6.12, Stockfish locale disponibile.

**Regressione Windows completa con Qt offscreen** · 498 superati in 31 min 48,16 s, 0 falliti, 0 saltati.

## Primo turno online del Nero · 0.4.6.dev0

Il primo collaudo con l’utilizzatore ha mostrato abbinamento Lichess, colore Nero, orologi da 10 minuti e ricezione di 1.d4. L’istantanea disponibile mostra la partita annullata dal server. La causa esatta dell’annullamento e lo stato dei clic prima della conclusione restano da verificare.

La regressione riproduce 1.d4 e i due clic del Nero in Qt. Verifica una prima mossa durante l’interruzione delle notifiche dell’account, mentre il flusso della partita è ancora attivo. Se cade il flusso della partita, l’invio in coda viene annullato. Il tempo della prima mossa usa i campi `idleMillis` e `millisToMove` inviati da Lichess. Un test HTTP su loopback verifica anche il POST con corpo vuoto mentre un flusso NDJSON rimane aperto. [Schema ufficiale Lichess](https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/schemas/GameStateEvent.yaml)

**Qt nativo Windows** · 42 superati in 14,22 s, 0 falliti, 0 saltati. Python 3.13.18, PySide6 6.12, Stockfish locale disponibile e doppio di rete su loopback.

**Regressione Windows completa con Qt offscreen** · 497 superati in 16 min 37,11 s, 0 falliti, 0 saltati.

## Online Multiplayer · 0.4.6.dev0

Windows x64, Python 3.13.18, PySide6 6.12 e TLS Schannel. Per la revisione e le regressioni UCI è disponibile Stockfish 19 locale. L’anteprima parte dal commit `b455258` su `codex/hybrid`, con profili robotici e sorgenti ottiche di prova. Le prove del gioco online non richiedono un account, una sessione remota o dispositivi fisici.

**Regressione Windows completa con Qt offscreen** · 495 superati in 10 min 17,98 s, zero falliti e zero saltati.

**Qt nativo Windows** · 126 superati in 41,43 s, zero falliti e zero saltati. Stockfish locale verificato separatamente tramite risposta UCI `id name Stockfish 19`.

| Area | Evidenza |
|---|---|
| Lichess con mock | Token e scope, stream degli eventi, abbinamento con annullamento, sfide esplicite, partita esistente, mosse e orologi confermati dal server. Scacco matto, abbandono, patta e tempo esaurito. Catture comprese en passant, arrocco lungo e promozione. |
| Errori e recupero | NDJSON frammentato e righe vuote, timeout, HTTP 400, 401, 403, 429 e 503. Invio annullato quando cade lo stream prima della spedizione, cronologia divergente, ripristino senza reinvio automatico, conservazione del blocco dopo disconnessione o riavvio. |
| Fair Play e interfaccia | Annullamento delle ricerche, blocco UCI anche dietro richiesta diretta, blocco delle analisi e della voce strategica, revisione dopo l’esito verificato. Selezione delle caselle con scacchiera dal lato Nero. Vista HTTP e rifiuto delle richieste di modifica su `/online`. |
| Chess.com con mock | Profilo, rating, mesi, PGN conclusivi e cache condizionale ETag/304. Importazione con rifiuto di risultato PGN incompleto o discordante. |
| API ufficiali reali | Il trasporto Qt ha ricevuto HTTP 200 da `/api/version` di Lichess e `/pub/titled/GM` di Chess.com. Il provider Chess.com ha letto profilo e statistiche dell’account pubblico usato come esempio nella documentazione, 234 mesi di indice e 103 PGN standard conclusivi in un archivio mensile. Nessuna credenziale usata. |
| Collaudo aperto | Token di un account reale e scrittura nel Gestore credenziali durante il collegamento, abbinamento o sfida amichevole con una persona, orologi e mosse nei due sensi, riconnessione su una partita reale. Webcam online e robot fuori dal collaudo di questa fase. |

Il primo tentativo nella sandbox Windows ha incontrato limiti per la directory temporanea e i socket loopback. La regressione usa una directory temporanea ignorata dal repository, `-E` per ignorare la configurazione Python ereditata di `SSLKEYLOGFILE` e l’accesso a `127.0.0.1` per la sola suite. Le prove pubbliche HTTPS sono state eseguite separatamente. I test aggiunti conservano i casi che hanno rilevato il blocco dell’allenatore ancora invocabile dalla GUI, la riconciliazione dopo una sfida accettata, il comando vocale del tempo e l’invalidazione delle richieste in coda al logout.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QPA_FONTDIR = 'C:/Windows/Fonts'
$env:NO_PROXY = '127.0.0.1,localhost'
.\.venv\Scripts\python -E -m pytest -q -rs --basetemp .local/online046-regression-staged

$env:QT_QPA_PLATFORM = 'windows'
.\.venv\Scripts\python -E -m pytest -q -rs --basetemp .local/online046-native-staged `
    tests/test_online.py tests/test_coach.py tests/test_coach_qt.py tests/test_voice.py `
    tests/test_voice_qt.py tests/test_engine.py tests/test_game.py tests/test_control_center.py
```

[Guida Lichess e collaudo amichevole](../common/ONLINE_MULTIPLAYER.md) · [Guida Chess.com](../common/CHESS_COM_ONLINE.md) · [Fair Play](../common/ONLINE_FAIR_PLAY.md)

## Assistente vocale italiano · 0.4.5.dev0

**84 test mirati superati in 16,51 s**, zero falliti e zero saltati nell’esecuzione finale. Ambiente Windows x64, Python 3.13.18, Qt offscreen, Stockfish 19, server HTTP locale, Windows Speech OneCore, Vosk 0.3.45 con il modello italiano Small 0.22 e sounddevice 0.5.6. I canali standard reindirizzati sono stati verificati anche con il launcher `pythonw.exe`.

| Area | Verifica |
|---|---|
| Pronuncia | Case e pezzi, catture, en passant, arrocco corto e lungo, promozione, scacco, matto, turno e patta. Sintesi reale in memoria con Microsoft Cosimo ed Elsa. |
| Riconoscimento | Intenzioni ammesse e rifiuto di comandi sconosciuti o incerti. Vosk reale sui campioni «Analizza la posizione», «A chi tocca?», «Spiega la mossa» e «Accendi il robot». Quest’ultimo campione è stato rifiutato. Nel controllo esteso la pronuncia sintetica di «Spiegami la mossa» è stata trascritta in modo incerto. La variante «Spiega la mossa» ha superato la soglia. |
| Audio e Qt | Microfono simulato con apertura su pressione e chiusura al rilascio, limite di acquisizione, interruzione, coda, annullamento dei consigli obsoleti, errore audio, prevenzione dell’autoascolto e ripristino delle preferenze. Le nuove schede conservano la dimensione minima della finestra di riferimento nel confronto offscreen. |
| Gioco | Stesso allenatore Qt e Stockfish per tutti i livelli di aiuto, analisi libera, allenamento, revisione, partita digitale e conferma fisica con doppio ottico. Verificate le preferenze esistenti, il web locale in sola lettura e la continuazione digitale dopo un blocco simulato. |

Durante lo sviluppo, un test ha rilevato che il riepilogo vocale del cavallo ometteva l’attacco al pedone. Il riepilogo ora include quel fatto. La regressione web ha inoltre rilevato una chiusura TCP su Windows prima del codice HTTP 405. Il server ora consuma il corpo limitato della richiesta prima di rispondere. Microfono, altoparlanti, webcam e robot fisici sono rimasti fuori dalle prove. [Guida e componenti](../common/ITALIAN_VOICE_ASSISTANT.md)

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QPA_FONTDIR = 'C:/Windows/Fonts'
$env:PYTHONIOENCODING = 'utf-8'
$env:NO_PROXY = '127.0.0.1,localhost'
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --basetemp .local/voice045-final-02 `
    tests/test_voice.py tests/test_voice_qt.py tests/test_coach.py tests/test_coach_qt.py `
    tests/test_engine.py tests/test_game.py `
    tests/test_control_center.py::test_settings_restore_and_all_tabs `
    tests/test_control_center.py::test_assisted_game_from_frames_preserves_pending_reply_and_blocks_simulation `
    tests/test_control_center.py::test_digital_continuation_reuses_blocked_stockfish_move
```

## Smart Chess Assistant · 0.4.4.dev0

**45 test mirati superati in 11,79 s**, zero falliti e zero saltati nell’esecuzione finale. Ambiente Windows x64, Python 3.13.18, Qt offscreen, Stockfish 19 locale e server web su `127.0.0.1`. I test con l’UCI reale hanno ottenuto tre varianti legali, stime WDL, un matto in una del Nero e la valutazione esatta dopo il matto. Un controllo Qt separato con il motore reale ha mostrato suggerimento in italiano, punteggi, freccia e varianti.

| Area | Verifica |
|---|---|
| Valutazioni | Segni e prospettiva del giocatore, divari in cp e di matto, soglie, profondità preliminare, rifiuto di varianti illegali e cache compatibile |
| Spiegazioni | Sviluppo, centro, cattura, arrocco, en passant, promozione, pedone passato, attacco doppio, inchiodatura, infilata e matto |
| Responsività | Timeout UCI con doppio, annullamento prima e durante la ricerca, invalidazione dei risultati alla mossa successiva e al cambio di partita |
| Interfacce | Attivazione, aiuti progressivi, freccia, FEN, allenamento dopo la risposta, revisione di un JSON, stime e risultati Qt condivisi col web in sola lettura |
| Regressioni | Stockfish avversario, regole e archivi, preferenze, continuazione digitale e partita fisica assistita con fotogrammi sintetici. Il controllo fisico dell’allenatore è verificato anche con lettura assente, incerta, occlusa, discordante e replica in attesa. |

Durante lo sviluppo è stata corretta un’asserzione troppo restrittiva sull’indicazione del pedone indifeso. Una prova aggiunta per la revisione ha poi rilevato che il cambio di archivio attendeva il successivo aggiornamento del pannello. Ora la cronologia si aggiorna durante l’apertura. Le prove sono software, con sorgenti ottiche di prova e senza collaudo con webcam o robot reali.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QPA_FONTDIR = 'C:/Windows/Fonts'
$env:PYTHONIOENCODING = 'utf-8'
$env:NO_PROXY = '127.0.0.1,localhost'
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --basetemp .local/coach-preview-final-02 `
    tests/test_coach.py tests/test_coach_qt.py tests/test_engine.py tests/test_game.py `
    tests/test_control_center.py::test_settings_restore_and_all_tabs `
    tests/test_control_center.py::test_assisted_game_from_frames_preserves_pending_reply_and_blocks_simulation `
    tests/test_control_center.py::test_digital_continuation_reuses_blocked_stockfish_move
```

## Desktop Laterale 50 cm · Fase 4D

**12 test mirati Windows superati in 15,51 s**, zero falliti e zero saltati. La regressione esercita la selezione della posa di presa con l'ingombro del pezzo agganciato, l'integrità dell'inventario nel controllo preventivo e una collisione con un altro pezzo sotto un TCP libero. Include test mirati della cinematica, della geometria Laterale e Hybrid e del movimento Teach sui profili esistenti.

Negli otto preflight diretti, quattro prima e quattro dopo la correzione, **h2 → h3 è l'unico percorso completo accettato**. Il preflight ha verificato 67 campioni articolari e l'inventario finale. Tre casi sono rimasti bloccati dopo la correzione, incluso C1 → g6 con un punto Teach. Zero timeout. I risultati riguardano il simulatore. [Rapporto e misure](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md)

## Desktop Laterale 50 cm · Fase 4C

Su Windows con Python 3.13, Qt offscreen e server HTTP effettivo su 127.0.0.1, **45 test mirati superati in 26,11 s**, zero falliti e zero saltati. La prova copre l'applicazione della geometria dal selettore 3D, la sincronizzazione con Hardware e web, il blocco del cambio durante il movimento, la conservazione dei profili al riavvio, i depositi separati per colore e il mantenimento dei flussi Teach & Playback e di calibrazione. Include le regressioni mirate di inventario, promozione e viewport. La vista 3D dall'alto è stata anche ispezionata con la base e i due depositi a destra della tavola. La verifica della distribuzione è limitata al manifest dei file, perché l'ambiente locale è privo di setuptools.

Lo screening ha confrontato sei montaggi. Il candidato a 50 mm dal bordo e rialzo zero raggiunge la quota di transito sopra 64/64 caselle e 30/30 depositi. I contatti statici sono verificati per tutti i tipi applicabili su 38/64 caselle e 30/30 depositi. Il campione di 12 trasferimenti completi è terminato con **0 riusciti, 12 respinti e zero timeout**. [Fattibilità, metodi e confronto](../../hardware/desktop/lateral_500/FATTIBILITA.md) · [Dati macchina](../../hardware/desktop/lateral_500/PROVE.json)

## Calibrazione guidata intelligente · Fase 4B

Su Windows con Python 3.13, Qt offscreen e server HTTP effettivo su 127.0.0.1, **14 test mirati superati in 8,02 s**, zero falliti e zero saltati. I test acquisiscono i sei riferimenti nominali con feedback emulato su Desktop, Printed e Hybrid. Verificano la generazione di 64 candidate, il recupero di una griglia inclinata e ruotata, il rifiuto di riferimenti incoerenti, la correzione locale, la ripresa, le revisioni separate e la condivisione Qt/web. L'ispezione del pannello Qt ha confermato il passo corrente, l'evidenziazione della casella e i controlli di movimentazione.

Le verifiche di posa e percorso sono limitate a riferimenti e casi rappresentativi. C0 è raggiungibile nella prova statica sui tre banchi. C29 è raggiungibile nella prova statica su Desktop e Hybrid e risulta fuori portata alla quota di riferimento nominale su Printed. Il rapporto conserva l'esito come posizione da controllare. Le misure fisiche saranno raccolte sul banco reale. [Procedura e limiti](../common/GUIDED_CALIBRATION.md)

## Connessione e diagnostica robot · Fase 4A

Su Windows con Python 3.13, Qt offscreen e server HTTP effettivo su 127.0.0.1, **43 test mirati superati in 6,31 s**, zero falliti e zero saltati. La suite combina `tests/test_robot_diagnostics.py`, `tests/test_protocol.py` e `tests/test_teach.py`. Verifica i frame T105/T1051, ritardo emulato, timeout, JSON incompleto o invalido, perdita della connessione e riconnessione, selezione COM con elenco sintetico, blocco dei comandi diversi da T105 e blocco dell'attivazione USB da Qt e web. I test Teach verificano una lettura nuova prima dell'acquisizione, la persistenza e l'origine virtuale su tutti e tre i profili, il rifiuto dei dati incoerenti e la riproduzione nel simulatore. È stata ispezionata anche la finestra Qt con un campione emulato Hybrid.

Le prove USB hanno usato esclusivamente un doppio seriale. Il collaudo con il robot è rinviato alla disponibilità del banco. [Guida e riferimenti del produttore](../common/ROBOT_DIAGNOSTICS.md)

## Teach & Playback virtuale · Fase 3

Su Windows con Python 3.13, Qt offscreen e server HTTP effettivo su 127.0.0.1, **80 test mirati superati in 67,53 s**, con zero falliti e zero saltati. I casi Teach coprono Desktop, Full 3D Printed e Hybrid, movimento cartesiano e articolare, apertura della pinza, registrazione, anteprima a braccio fermo, riproduzione, archivi indipendenti e compatibilità dell'alias Printed. Verificano il rifiuto della collisione, lo scambio delle pose fra Qt e HTTP, il blocco del cambio di configurazione durante il movimento e la risalita Hybrid prima del ritorno a parcheggio. La regressione mirata comprende i test esistenti di configurazione, simulazione, GUI, movimento, cinematica e vista 3D. Ispezionata anche la finestra Qt con banco Hybrid, una posa registrata e l'anteprima visibile. [Flusso e limiti](../common/TEACH_PLAYBACK.md)

La suite Windows generale, avviata prima della correzione finale dell'avvicinamento Hybrid, ha superato **378 test in 34 min 47 s**, con zero falliti e zero saltati. Dopo la correzione sono passati gli 80 test mirati. Sul commit di implementazione `358780a` sono passati anche tutti i 7 test Teach dedicati, in 7,73 s.

## Overhead Hybrid P01 · Fase 2

Su Windows con Python 3.13, Qt offscreen e server HTTP effettivo su 127.0.0.1, **12 test software mirati superati in 25,58 s, zero falliti e zero saltati** nella verifica finale. La selezione delle tre configurazioni, la compatibilità di `OVERHEAD`, la persistenza e l’isolamento dei profili, il blocco durante attività robotiche, il ripristino nominale, lo STEP servito con SHA-256 corrispondente, le trasformazioni della piastra, gli ingombri delle diagonali e i percorsi Qt/web Printed esistenti sono coperti dalla prova. Verificato anche l’avvio della finestra Qt nativa e ispezionato il rendering del configuratore e della scena 3D Hybrid.

La campagna nominale finale da parcheggio ha verificato **7 trasferimenti su 8**, per 874 campioni conservati. Il trasferimento a8 → h1 ha esaurito il limite di 45 s. Il primo passaggio di sviluppo e quello finale hanno usato in totale 16 tentativi su otto casi unici. Con il braccio webcam P05 incluso, la linea di vista nominale dalla posa di parcheggio lascia liberi 0/4 angoli, rispetto a 4/4 con P05 disattivato. [Fascicolo prove Hybrid](../../hardware/overhead/hybrid/INTEGRAZIONE.md) · [Dati dei trasferimenti](../../hardware/overhead/hybrid/reports/P01_TRANSFER_CHECKS.json)

La suite Windows precedente ai recuperi dei corridoi, successiva ai recuperi dell’arrocco lungo nero e della cattura d5c4 supera **314 test** in 750,64 s, senza errori, fallimenti o casi saltati. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

Al commit `482381e`, la suite Windows nativa con Qt e loopback supera **319 test** in 812,32 s, senza errori, fallimenti o casi saltati. I test includono i due finali e i due arrocchi del Bianco recuperati. [Prove dalla sessione simulata](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows con il recupero del cavallo a vassoio occupato e la campagna con profilo CAD salvato supera **311 test** in 646,51 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows dei recuperi a vassoio vuoto supera **309 test** in 901,49 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows del raccordo inverso per le caselle supera **306 test** in 1.017,77 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows che include il filtro conservativo delle capsule supera **303 test** in 1.141,47 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa Windows con i trasferimenti di promozione verificati supera **302 test** in 1.057,34 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa Windows con salvataggio per direzione e raccordi più corti supera **298 test** in 1.009,22 s. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa Windows Overhead con analisi strutturale web in background supera **294 test** in 738,02 s, inclusa la prova del configuratore HTTP locale. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows avviata sul commit `4b7385d` supera **324 test** in 1834,07 s, compresi Desktop, Visione, Qt e loopback. Nessun errore, fallimento o caso saltato. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows nativa sul commit `abd250b` supera **326 test** in 681,83 s, senza errori, fallimenti o casi saltati. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows nativa sul commit `5d6c48e` supera **327 test** in 629,72 s, senza errori, fallimenti o casi saltati. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

Nella campagna Stockfish fino a 16 semimosse, la regressione di due nuovi arresti di avvicinamento passa dalla posa salvata. Superati anche 46 test di regressione su pianificazione, movimento e affidabilità robotica. [Prove dalla sessione simulata](../overhead/OVERHEAD_TEST_REPORT.md)

## Telaio sperimentale Overhead stampato

La suite nativa Windows del raccordo per catture composte supera **282 test** in 37 min 44 s, senza errori o casi saltati. Dopo il filtro sono passati cinque test mirati. L'integrazione successiva completa sei test mirati di cattura, en passant e quattro arrocchi Overhead con presa sintetica configurata. Passano anche 11 test Desktop e della sessione comune. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa del nuovo rigioco ha superato **280 test** in 14 min 53 s. Dopo l'estensione FEM ai momenti unitari sono passati **3 test mirati** del modello strutturale e del configuratore condiviso. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa Windows con Qt offscreen ha superato **279 test** in 13 min 10 s. Comprende la promozione g7g8q nel flusso ordinario, il calcolo modale e il configuratore web. Il controllo mirato successivo delle due strategie alla stessa quota ha superato **1 test**. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La regressione nativa Windows del profilo a due quote ha superato **278 test**. I successivi **2 test** del configuratore hanno verificato il completamento dell'analisi via web e l'applicazione esplicita del profilo suggerito. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite con il recupero integrato nel pianificatore ha superato **276 test**. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite dei vassoi rialzati e della correzione degli ingombri ha superato **274 test**. [Verifiche Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

Il profilo reticolare con la posizione della webcam aggiornata ha superato **273 test**. La regressione include il preflight con i controventi, la configurazione web locale e il confronto degli ingombri con gli export CAD.

La regressione della variante con fermi trasversali ha superato **271 test** con le quote finali dei componenti. Le prove comprendono la riapertura dello STEP d'assieme e l'applicazione della giunzione dal configuratore locale.

Windows x64, Python 3.13, Qt offscreen e Stockfish locale. Suite di regressione **269 superati** dopo l'introduzione del portale e 10 test mirati per i controlli finali Qt, web e CAD. Sono state verificate separatamente le geometrie CAD delle due generazioni e le prove cinematiche virtuali. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

## Configurazioni Desktop e Overhead · 0.4.3.dev1

Windows x64 e Python 3.13. **261 test superati**, zero falliti e zero saltati. I marcatori raggruppano 27 test CORE, 78 VISION, 98 DESKTOP, 6 OVERHEAD, 23 INTEGRATION e 29 sul protocollo comune. La verifica mirata Overhead e integrazione ha ripetuto 29 test. La baseline Desktop conta 253 test.

Per ripetere un gruppo usare `python -m pytest -m core`, `-m vision`, `-m desktop`, `-m overhead`, `-m integration` o `-m robotics_common`. Per la suite completa usare `python -m pytest` con Stockfish locale. I due filmati pubblici hanno restituito le stesse firme di lettura ChessQ di 0.4.3.dev0 su 68 fotogrammi. I test web esercitano la connessione locale e il cambio di configurazione bidirezionale. Le prove fisiche restano aperte. [Desktop](../desktop/DESKTOP_TEST_REPORT.md) · [Overhead](../overhead/OVERHEAD_TEST_REPORT.md) · [Confronto](../common/ROBOT_CONFIGURATION_COMPARISON.md)


## Affidabilità robotica · 0.4.3.dev0

Windows x64, Python 3.13.18, Qt offscreen e Stockfish locale. L'Anteprima 3 ha superato **245 test**. La 0.4.3.dev0 ha superato **253 test, zero falliti e zero saltati**. È rimasta presente l'intera suite precedente. Le otto nuove prove coprono i quattro arrocchi parametrizzati, il caso ricostruito V42-01, il salvataggio diagnostico di una presa interrotta con 32 originali, i montaggi su quattro lati e il recupero dalla GUI con rifiuto e accettazione espliciti.

Una precedente esecuzione durante lo sviluppo aveva rilevato tre problemi, relativi al contratto di salvataggio dell'interfaccia di Session, all'ingombro di un montaggio e al timeout di un test Qt durante il carico concorrente. Dopo il ripristino del contratto e l'aggiornamento del montaggio, la regressione completa è passata con le soglie originali dei test.

Installazione Windows offline da uno ZIP locale estratto in una cartella separata tramite la cache dei componenti vincolati da hash. La prova sull'installazione apre la GUI in offscreen, verifica il selettore webcam e i tre profili di analisi, carica ChessQ Lite V6, richiede una mossa legale al vero Stockfish e pianifica i due trasferimenti di V42-01 dalla fixture installata. Il replay ottico ha restituito le stesse letture di riferimento su tutti i 68 fotogrammi confrontati. A cadenza rallentata ha riprodotto le stesse tre conferme su sei, senza conferme errate. Il file di avvio ha risolto la wheel già installata e avviato il runtime locale. La campagna robotica e il confronto sulla compatibilità sono documentati a parte. I test con webcam, braccio e banco fisici restano da eseguire in una sessione supervisionata. [Affidabilità robotica](../robotica/ROBOTICS_RELIABILITY_REPORT.md) · [Compatibilità](../robotica/HARDWARE_COMPATIBILITY.md)

## Visione semplificata · 0.4.2.dev1

Windows x64, Python 3.13.18, Qt offscreen, Stockfish locale. **243 test superati**, inclusa la regressione della GUI assistita. Il nuovo test esercita attivazione esplicita, posizione iniziale incompleta, calibrazione, blocco ottico durante l’occlusione, riconoscimento della mossa, replica manuale di Stockfish, cambio modello e arresto. La sorgente e la risposta del motore sono controllate in quel test. L’integrazione reale del binario UCI è verificata separatamente nella suite.

Su due filmati pubblici, tutte le 68 letture ChessQ confrontate con `baseline-vision-default` coincidono alla precisione documentata. La prova alle cadenze originali e la riproduzione rallentata sono descritte nel [benchmark](../visione/PERFORMANCE_BENCHMARK.md). Questa verifica non comprende la webcam fisica dell’utilizzatore né movimenti di un braccio reale.

## 0.4.2 in sviluppo

Windows. Suite completa con Stockfish 19 locale e Qt fuori schermo, 242/242 test con Python 3.12.16 e 242/242 con Python 3.13.18. Il rapporto neurale registra il confronto ONNX e LiteRT, i due replay cronologici e la prova della distribuzione Windows installata in una cartella pulita. Le prove usano file locali e sorgenti simulate. [Rapporto neurale](../visione/AI_VISION_TEST_REPORT.md)

## Piccoli spostamenti della ripresa, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16 e OpenCV 5.1.0. Nella nuova immagine dell'utilizzatore il confronto con l'ultima posizione confermata ha recuperato l'allineamento e letto 32 pezzi senza caselle incerte o mosse registrate. Una riproduzione con e2e4 e uno spostamento simulato della camera ha confermato la mossa. Superate 35 prove mirate di visione, webcam e sincronizzazione, compreso il rifiuto di uno spostamento maggiore.

## Casella di partenza incerta, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16, OpenCV 5.1.0 e Stockfish 19. La riproduzione Qt con il nuovo fotogramma ha confermato e2e4 e il turno del Nero a partire da una lettura con e2 incerta. Il recupero richiede una sola mossa legale compatibile, variazioni visibili a entrambi gli estremi e la ricomparsa del legno nella casella di partenza. La suite ha superato 221 test, inclusi i casi in cui la destinazione è invariata o la vista è coperta.

## Mossa dal vivo con riflessi, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16, OpenCV 5.1.0 e Stockfish 19. Una riproduzione Qt con i due fotogrammi dell'utilizzatore e il contorno indicato nell'anteprima ha registrato e2e4 nella partita virtuale e passato il turno al Nero. La suite ha superato 220 test. Le nuove prove verificano che un riflesso sul legno non venga classificato come pezzo e che il recupero delle caselle incerte conservi soltanto quelle rimaste visivamente invariate, senza intervenire su un campo coperto.

## Avvio con gli incroci coperti, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16, OpenCV 5.1.0 e Stockfish 19. L'avvio ha riconosciuto la griglia e il colore di tutti i 32 pezzi sull'ultima immagine dell'utilizzatore, anche nella prova ridimensionata a 640 × 480. La suite ha superato 218 test. La prova sintetica aggiunta verifica la ricerca dalle traverse centrali, il riuso del profilo, mosse di entrambi i colori, una cattura e il rifiuto di un campo coperto. La prova con la webcam reale in movimento resta da eseguire.

## Avvio dalla posizione iniziale, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16, OpenCV 5.1.0 e Stockfish 19. La regressione locale ha superato 217 test. Una sorgente sintetica in prospettiva e ruotata ha verificato l'avvio dalla webcam con i pezzi schierati, il rifiuto di una posizione con un pedone mancante e quattro semimosse dei due colori, inclusa una cattura. Lo screenshot reale con i 32 pezzi ripresi più lateralmente non ha superato la verifica iniziale. Il flusso completo resta da provare con la webcam dell'utilizzatore.

## Calibrazione obliqua, modifica locale alla 0.4.1

28 novembre 2026, Windows x64, Python 3.12.16, OpenCV 5.1.0 e Stockfish 19. La ricerca estesa ha trovato la griglia vuota nell'immagine laterale fornita dall'utente, dopo il fallimento della ricerca iniziale. La verifica di allineamento sulla griglia rettificata ha ottenuto 1,00. La regressione locale ha superato 216 test, compresa una prova di ricerca estesa su una scacchiera sintetica deformata in prospettiva. Resta da verificare il riconoscimento dei pezzi con la stessa inquadratura dal vivo.

## 0.4.1

27 novembre 2026, Windows x64, Python 3.12.16 e 3.13.3, Stockfish 19. La baseline 0.4.0 ha superato 196 test. La regressione 0.4.1 aggiunge prove su video, riallineamento, calibrazione guidata, conferma e ripristino della partita, fallback dei backend, promozioni e trasporto asincrono. La campagna indipendente registra 92 mosse confermate in tre partite con immagini sintetiche. Tutte le repliche usano la mossa restituita dal motore e il riscontro ottico. Il ciclo assistito è esercitato anche con un sostituto che fa fallire qualsiasi invocazione alla pianificazione robotica.

Suite completa **215 test superati** per ciascuna versione di Python. Controlli Ruff E9/F e diff Git superati. Distribuzione in wheel e archivio sorgente. La prova Windows Desktop carica la wheel installata in Python 3.12, apre l'anteprima sintetica a finestra visibile, conferma e2e4 dalla ripresa e verifica la replica e7e5 prodotta da Stockfish. Il dispositivo simulato viene rilasciato all'arresto.

L'arrocco lungo nero e8c8 supera la verifica ottica e di inventario in modalità assistita. La segnalazione di collisione e continuità in simulazione è aperta in V42-01. Webcam reale, compatibilità effettiva dei driver, foto reali e robot restano da collaudare. [Misure](../visione/VISION_TEST_REPORT.md) · [Evidenze](../../reports/robochess-041.json) · [Procedura con webcam](../visione/LIVE_CAMERA_SETUP.md)

## 0.4.0

27 novembre 2026, Windows x64. La regressione completa ha superato **196 test** in Python 3.12.16 e 3.13.3. Il riferimento 0.3.0 aveva riprodotto 176 test. Ruff E9/F e controllo spazi Git eseguiti.

- Visione e partite. 330 fotogrammi prodotti, 110 nel gruppo di test, quattro partite autonome concluse con Stockfish 19 e una sospesa per promozione impossibile. Tutte le acquisizioni sono sintetiche. Rimangono da collaudare webcam, telemetria reale, pinza e arresto fisico.
- Le verifiche riproducono i risultati meccanici dei tre profili 25, 35 e 36 mm. Il driver seriale e Wi-Fi è esercitato da scenari locali simulati. Si conservano i 32 originali e le protezioni della 0.3.0.
- Windows Desktop. Verifica Qt nativa a 1240 × 890 e in vista compatta 950 × 734. Calibrazione virtuale, doppia anteprima, scelta e2e4, risposta Stockfish e7e5 e inventario verificati. La distribuzione comprende wheel e archivio sorgente. La prova della wheel usa un ambiente Python 3.12 isolato dai sorgenti.
- Nelle prime prove, l'illuminazione del rendering aumentava il contrasto dei pezzi chiari e lasciava alcune mosse incerte. La calibrazione sintetica usa una luminanza con peso ridotto e conserva criteri di forma e occlusione. Due test Windows 3.12 hanno rivelato anche fotogrammi distinti con orario identico alla risoluzione dell'orologio. La GUI ordina queste letture senza abbreviare la durata di stabilizzazione.

[Misure di visione](../visione/VISION_TEST_REPORT.md) · [Evidenze grezze](../../reports/robochess-040.json.gz)

## 0.3.0

26 novembre 2026, Windows x64, Python 3.12.16 e 3.13.3, OpenCV e Qt locali, Stockfish 19. Le prove hanno usato scena virtuale, file ottici locali e trasporti simulati.

| Verifica | Esito |
|---|---|
| Riferimento 0.2.0 | Tag `v0.2.0` riprodotto separatamente. 156 test su entrambe le versioni di Python. Due partite terminate per matto in 26 e 40 semimosse. Coincidono anche i risultati di compatibilità 25 mm, A ottimizzata e B riportati nel documento storico. |
| Suite 0.3.0 | 176 test su ciascuna versione, inclusi inventario, quattro promozioni, riuso dopo cattura, indisponibilità, coda degli slot, recupero, persistenza del profilo, scelta digitale e GUI. Ruff E9/F e controllo spazi Git eseguiti. |
| Stockfish con banco simulato | Quattro partite da posizione iniziale terminano per matto con semi 31, 11, 16 e 59 a 12.000 nodi per mossa. Durate 26, 20, 36 e 26 semimosse. Le partite salvate ripristinano inventario e FEN. |
| Arresti attesi | I semi 1, 2 e 7 si fermano dopo 21, 11 e 11 semimosse davanti alle promozioni g2h1q, g2f1r e d2c1q. Il pezzo originale del colore e tipo richiesti è assente dal deposito. È registrata anche una prova precedente a tempo con errore di discesa su a6. |
| Partita fra motori | Scenario finale con matto d8h4 eseguito sul banco simulato con Stockfish. Da posizione iniziale sul banco virtuale, due Stockfish si arrestano dopo 38 semimosse a 500 nodi per h1e1 e dopo 29 a 12.000 nodi per l'arrocco e8c8, con errori di discesa. In digitale, la partita da posizione iniziale a 500 nodi termina per matto in 71 semimosse. |
| Analisi hardware | 15 profili affollati, incluse le 10 misure, le due Dal Negro e tre varianti selezionate. Tre campagne aggiuntive con tavola libera. Per ogni profilo affollato 64 caselle e 30 siti, con deposizione e recupero in tre occupazioni. Dettagli, motivazioni e waypoint in JSON compresso. |
| Visione | Regressione su foto e video, prospettiva, luminanza, occlusioni, stabilità, deduzione legale e conferma della promozione. Una discordanza rende incerto il pezzo interessato e sospende la mossa. |
| Sicurezza | Prove di arresto durante la presa, rollback all'ultimo stato confermato, deposito esaurito, rifiuto fuori spazio o con collisioni, disconnessione, eccezioni del protocollo e annullamento. |
| Windows | Ispezione Qt nativa con tema scuro, nove schede, visualizzazione 1230 × 810 e 950 × 723 e verifica UCI automatica. La wheel 0.3.0 è stata installata su Python 3.12.16 e provata da una cartella esterna ai sorgenti. La GUI nativa ha completato e2e4 ed e7e5, con 32 originali. Rapporto e archivio delle prove sono inclusi. |
| Da collaudare | Braccio reale, webcam fisica, fissaggio, forze e geometria di presa, arresto fisico, ripetibilità e prestazioni sul banco. M11–M13 in attesa dell'hardware. |

Gli otto fallimenti iniziali comprendevano sette riferimenti al vecchio inventario o alla vecchia GUI e una traiettoria che il nuovo preflight rifiuta per mancata continuità. I test adattati mantengono i controlli sul deposito, sulla duplicazione, sulla GUI completa e sulla differenza tra pose statiche e movimenti. Il test per promozione indisponibile ha inoltre individuato e coperto un errore nell'assegnazione delle identità da FEN.

Le prove ripetibili usano `python -m scripts.verify_game --nodes 12000 --seed 31 --report .local/esito.json --save .local/partita.json`. Per due Stockfish aggiungere `--engines --digital` e usare `--nodes 500`. [Risultati e limiti](../robotica/HARDWARE_COMPATIBILITY.md) · [Archivio delle evidenze](../../reports/robochess-030.json.gz)

## 0.2.0

25 novembre 2026, Windows 11 x64, Qt nativo e Stockfish 19. L'hardware del robot è stato sostituito da trasporti di prova. La webcam è stata verificata con video locali e doppi.

| Verifica | Evidenza |
|---|---|
| Confronto col riferimento | `v0.1.0` con 130 test superati prima dell'intervento |
| Regressione 0.2 | 156 test superati su Python 3.13.3 e 156 su Python 3.12.16. Ruff E9/F e controllo spazi Git superati |
| Regole e partita | Mosse speciali, patte, archivi precedenti, PGN, colori, scadenza del tempo e modalità fra motori. Due partite da posizione iniziale contro Stockfish concluse per matto, con 26 e 20 semimosse nell'ultima esecuzione. Il replay ha ricostruito inventario e cronologia |
| Robotica | FK confrontata con trasformazioni URDF indipendenti. IK verticale, limite, fuori portata, singolarità, spazio delle dita, animazione, arresto in presa, recupero, controllo articolare, Home e passaggio di consegne verificati |
| Compatibilità | Tutte le dieci dimensioni, A e B e due varianti selezionate da sei montaggi per tavola. Per ogni campagna 64 caselle e 56 siti di deposito. JSON e tabella riproducibili con `scripts/hardware_survey.py` |
| Visione | Stabilità, occlusioni, cambi di luminanza, prospettive, video, ambiguità e correzione dell'esposizione su dati sintetici e fonti locali |
| Desktop Windows | Ispezione nativa di Dashboard, Partita, Robot 3D, Hardware, mappa B e Visione. Risposta e7e5 a e2e4, matto d8h4 in modalità fra motori, analisi B osservata mentre il ciclo Qt continuava a rispondere. Finestra ispezionata anche a 950×680 |
| Sicurezza | Arresto con calcolo in corso, scarto delle risposte obsolete, timeout, errori di comunicazione e disconnessione su doppi. Nessuna prova meccanica o di webcam fisica |
| Distribuzione | Wheel e archivio sorgente 0.2.0 generati. Wheel installata fuori dall'albero sorgente su Python 3.12.16. Verificati versione, rapporto hardware incluso, finestra nativa e risposta e7e5 |

Durante lo sviluppo il primo collegamento della vista restituiva un errore durante il cambio partita, e l'assert di presa della 0.1 non modellava la transizione animata. I test di regressione ora verificano chiusura, momento di aggancio, apertura e deposito. Le esecuzioni finali non hanno fallimenti né salti.

Misure locali indicative: avvio fino al primo paint 471 ms. Preflight di e2e4 mediano 46,5 ms su dieci chiamate. Mappa B dalla GUI 24,79 s, con 197 cicli di elaborazione eventi nel controllo nativo. Nel viewport 1240×810 il rendering durante otto rotazioni consecutive è sceso da una mediana di 64,4 ms a 44,2 ms per frame dopo la semplificazione delle mesh dei soli vassoi a basso zoom. CPU del processo 359 ms su otto frame. Working set circa 135 MiB. I risultati dipendono dalla macchina, dalla scala del display e dal carico concorrente.

## 0.1.0

25 novembre 2026, Windows 11 x64. OpenCV 5.1, PySide6 6.12 e Stockfish 19 ufficiale con archivio SHA-256 verificato.

| Verifica | Risultato |
|---|---|
| Suite Python 3.13.3 | 130 superati |
| Suite Python 3.12.16 | 130 superati |
| Motore e sessione desktop | Stockfish reale calcola una mossa legale. La GUI esegue e verifica il movimento virtuale |
| Partita completa con braccio articolato | Cinque partite concluse per matto in 20, 22, 26, 26 e 40 semimosse. Riapertura di ogni archivio con inventario coincidente |
| Modellazione | Cinematica diretta confrontata con trasformazioni URDF indipendenti. Cinematica inversa, limiti, collisioni, portata, arresto con pezzo in pinza e recupero verificati |
| Mosse speciali | Arrocco, en passant e cattura con promozione eseguiti nella sessione e ripristinati da archivio |
| Visione | Proiezioni, occlusioni, foto, video MJPEG e più turni consecutivi verificati. Webcam sostituita con un doppio |
| Firmware | USB e Wi-Fi esercitati con doppi, errori di telemetria, disconnessione e timeout. Banco articolare offline eseguito |
| Distribuzione | Build wheel e archivio sorgente. Importazione dalla wheel e ciclo GUI nativo Windows fino alla risposta di Stockfish |
| Codex | TOML validi e caricamento del contesto senza errori con `codex debug prompt-input`. Modelli ed effort presenti in `codex debug models` |
| Controlli statici | Ruff E9/F e `git diff --check` superati |

Comandi riproducibili in README.md. Le partite con calcolo limitato in secondi possono differire nel numero di semimosse. Le prove meccaniche e ottiche sul banco reale sono in attesa di hardware.

La suite nativa Windows avviata sul commit `5d4e985` supera **329 test** in 2.068,57 s, con zero errori, fallimenti e casi saltati. Passano anche quattro test di layout e rigenerazione 3MF sull'export compatibile con OrcaSlicer. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite nativa Windows avviata sul commit `a3203ee` supera **333 test** in 1.225,31 s, con zero errori, fallimenti e casi saltati. Il processo usa un thread OpenBLAS. [Rapporto Overhead](../overhead/OVERHEAD_TEST_REPORT.md)

La suite Windows avviata sul commit `32d0656` con un thread OpenBLAS supera **337 test**, con zero errori, fallimenti o casi saltati. Il calcolo direzionale successivo è coperto dai test mirati. [Stato delle verifiche](../overhead/OVERHEAD_TEST_REPORT.md)
