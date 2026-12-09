# Collaudo software · 9 dicembre 2026

Collaudo dell'interfaccia desktop di RoboChess AI 0.4.7.post1 sul branch `codex/collaudo-software`, base `8599ded`. Tutte le prove sono offline, in simulazione e con dati sintetici: provider Lichess e Chess.com finti, sorgenti video simulate, emulatore robot. Webcam, porte seriali, robot, firmware e servizi online reali non sono stati usati. Schermate, log grezzi e inventario completo restano in `.local/collaudo/`, fuori dal repository.

## Ambiente

| Voce | Valore |
|---|---|
| Sistema | Windows 11 Pro 10.0.26300 x64 |
| Python e Qt | Python 3.14.8 (zlib-ng 2.2.4), PySide6 / Qt 6.12.1, python-chess 1.11.2, pytest 9.2.0 |
| Piattaforma Qt | Suite: `offscreen` impostato dai test. Grafica: `offscreen` con schermo virtuale 2560 × 1440 a 96 DPI, caratteri di Windows, `QT_SCALE_FACTOR` 1, 1,25, 1,5, 2 |
| Non disponibili | Stockfish, CadQuery, SciPy, modello Vosk: i test relativi risultano saltati |

## Esito

| Esecuzione | Raccolti | Superati | Falliti | Saltati | Durata |
|---|---|---|---|---|---|
| Baseline `8599ded` | 533 | 511 | 4 | 18 | 308 s |
| Finale (dopo `5e77f60`) | 590 | 570 | 2 | 18 | 298 s |

I 57 test aggiunti sono in `tests/test_collaudo_ui.py` e `tests/test_collaudo_grafica.py`. I due falliti finali sono BUG-013 (piatti 3MF con zlib-ng), bloccato su una decisione di progetto. Saltati: 5 richiedono Stockfish, 10 CadQuery, 2 SciPy, 1 Vosk. In entrambe le esecuzioni complete il processo è terminato senza `0xC0000005`. BUG-003 si è ripresentato su una selezione mirata (test di visione, calibrazione guidata e `test_desktop_ux.py`) con e senza le correzioni: il comportamento non è cambiato.

## Difetti

| ID | Ambito | Priorità | Stato | Correzione | Test |
|---|---|---|---|---|---|
| BUG-004 | CORE | Alta | Chiuso | `a6c6cf5` | `test_startup_with_unreadable_preferences_opens_with_defaults` |
| BUG-005 | CORE | Alta | Chiuso | `4cdd9e4` | `test_startup_with_unreadable_preferences_keeps_a_copy`, `test_invalid_preference_does_not_overwrite_robot_calibration` |
| BUG-006 | CORE | Media | Chiuso | `ac5330d` | `test_damaged_physical_archive_reports_error` |
| BUG-007 | VISION | Media | Chiuso | `0ebe399` | `test_vision_tools_report_errors_on_the_page_that_hosts_them` |
| BUG-008 | CORE | Media | Chiuso | `2c98e25` | `test_keyboard_reaches_main_play_controls` |
| BUG-009 | VISION | Media | Chiuso | `509e9b0` | `test_pages_dialogs_and_board_render_without_layout_defects` |
| BUG-012 | OVERHEAD | Media | Chiuso | `1497b7b` | `tests/test_hybrid_configuration.py` |
| BUG-010 | CORE | Bassa | Chiuso | `1245489` | `test_theme_change_keeps_interface_font` |
| BUG-011 | CORE | Bassa | Chiuso | `5e77f60` | `test_repeated_dialogs_do_not_leak_objects_threads_or_timers` |
| BUG-013 | OVERHEAD | Bassa | Bloccato | Decisione sul criterio di riproducibilità | `test_geometric_3mf_plates_are_reproducible` |
| BUG-014 | CORE | Bassa | Bloccato | Lettura diagnostica asincrona da convalidare al banco | Misura manuale con l'emulatore |

Passi, osservato e atteso di ogni difetto sono nel [registro di progetto](../docs/registro/README.md). Ogni test elencato fallisce sul codice precedente alla correzione.

Effetti visibili delle correzioni:

- Barra di stato, orologi e finestre di dialogo passano da 9 a 10 pt.
- L'altezza minima della finestra passa da 430 a 440 px.
- Gli errori ottici compaiono nella barra di stato.
- Le preferenze illeggibili sono conservate in una copia.

## Copertura dell'interfaccia

L'inventario per introspezione Qt (`scripts/ui_inventory.py`) raggiunge tutte le pagine del menu laterale, i menu, le finestre tecniche e le finestre modali aperte dai pulsanti, fino al primo livello.

| Voce | Numero |
|---|---|
| Elementi interattivi | 870, di cui 37 elenchi a comparsa delle caselle combinate |
| Con un test specifico già esistente | 227 |
| Coperti solo dal collaudo | 643 |
| Attivati senza eccezioni né avvisi Qt | 660 |
| Disattivati nel contesto e verificati come tali | 195 |
| Non attivati | 3 pulsanti «Attiva webcam», che aprono la webcam fisica |
| Viste disegnate (scacchiere, scene 3D, anteprime) | 11 |
| Oltre 200 ms | 2 caselle combinate a 4 voci (tema e configurazione robot), circa 120 ms per cambio |

Durante l'esplorazione sono state intercettate e annullate:

- 13 finestre modali;
- 4 richieste di conferma;
- 14 selezioni di file;
- 4 aperture del browser;
- 1 processo PowerShell (rilevamento dei microfoni);
- 1 elenco delle porte COM.

Nessuna è arrivata al sistema.

Flussi verificati da `tests/test_collaudo_ui.py`:

- Partita locale: arrocco corto, arrocco lungo del Nero e8c8, presa en passant, promozione con conferma esplicita, scacco matto, salvataggio e riapertura.
- Clic ripetuti e richieste al motore durante il calcolo.
- Errore in italiano senza Stockfish.
- Quattro configurazioni robotiche: Home e arresto in simulazione.
- Finestre tecniche chiuse con Esc e riaperte senza duplicati.
- Navigazione da tastiera.
- Archivi danneggiati, percorsi mancanti e salvataggio interrotto (fsync che fallisce) senza perdita dell'archivio precedente.
- Chiusura con calcolo, finestre tecniche e server web attivi.
- 50 aperture delle finestre senza crescita di oggetti, thread o timer.

Allenatore, voce senza microfono, Lichess e Chess.com con provider finti e partita fisica con sorgenti simulate restano coperti dalle suite esistenti, superate nella regressione finale.

## Qualità grafica

`scripts/collaudo_grafico.py` ha acquisito 304 schermate:

- Pagine a 1280 × 720, 1366 × 768, 1920 × 1080, 2560 × 1440 e alla dimensione minima, nelle scale 100, 125, 150 e 200 %.
- I quattro temi a 1366 × 768.
- Dieci finestre di dialogo per scala.

| Controllo | Prima | Dopo |
|---|---|---|
| Controlli compressi sotto l'altezza minima | 144 rilievi, tutti in Calibrazione | 0 |
| Sovrapposizioni | 31 rilievi (anteprima ottica sulle etichette) | 0 |
| Testo eliso o troncato, controlli fuori finestra o di dimensione nulla | 0 | 0 |
| Testo inglese nell'interfaccia italiana | 0 | 0 |
| Contrasto WCAG AA del testo, 4 temi × 12 coppie | minimo 5,98:1 (Chiaro) | invariato |
| Scacchiera, 5 temi | 64 caselle, colori, orientamento, coordinate e pezzi di 4 posizioni FEN confrontati a pixel con il riferimento sintetico della posizione iniziale, per entrambi i lati | nessuna differenza |

La colonna «Prima» viene dall'esecuzione iniziale, con lo schermo offscreen predefinito di Qt. La colonna «Dopo» usa lo schermo virtuale da 2560 × 1440. Le sovrapposizioni e le compressioni in Calibrazione comparivano in ogni scala e dimensione da 1280 × 720 in su, e anche in Qt nativo.

Rilievo accettato: alla larghezza minima di 744 px logici la pagina Hardware scorre in orizzontale (contenuto 755 px in 673 px). A 200 % succede anche nelle finestre da 1280 × 720 e 1366 × 768, che sullo schermo virtuale da 1280 × 720 logici vengono ridotte alla dimensione minima. Il contenuto resta raggiungibile.

## Non verificato

| Elemento | Motivo |
|---|---|
| Webcam fisica, porte seriali, robot reale, firmware | Richiedono autorizzazione e hardware; nel collaudo erano bloccati |
| Lichess e Chess.com reali, browser, rilevamento microfoni | Servizi e processi esterni: chiamate intercettate, verificate solo con provider finti |
| Risposte di Stockfish, modelli CAD, analisi strutturale SciPy, voce Vosk | Componenti non installati; 18 test saltati |
| Schermate in Qt nativo | Le misure grafiche usano Qt offscreen con caratteri di Windows; il layout nativo è stato confrontato a campione per BUG-009 e BUG-010 |
| Permessi negati dal sistema operativo | Non provati per non modificare i permessi reali. Il collaudo copre percorsi mancanti, cartelle al posto di file, archivi danneggiati e salvataggi interrotti |
| Annullamento delle mosse | Funzione non presente; registrata tra le limitazioni |

## Riproduzione

```powershell
.\.venv\Scripts\python -m pytest -q tests\test_collaudo_ui.py tests\test_collaudo_grafica.py
.\.venv\Scripts\python -m scripts.ui_inventory          # .local/collaudo/inventario/
.\.venv\Scripts\python -m scripts.collaudo_grafico      # .local/collaudo/grafica/
```
