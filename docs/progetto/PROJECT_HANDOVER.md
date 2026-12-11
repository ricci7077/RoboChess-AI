# RoboChess AI · Passaggio di consegne

## Continuità del progetto su Windows

Usa [RESTORE_GUIDE.md](../guide/RESTORE_GUIDE.md) per il ripristino in una cartella nuova, la [ripresa dello sviluppo](#ripresa-dello-sviluppo) per aprire una nuova chat e l’[indice campagne](../common/CAMPAIGN_INDEX.md) per recuperare gli esiti già disponibili. Le risorse scaricabili sono attestate dal [manifesto](../../RESOURCE_MANIFEST.json). Gli originali locali conservano alias, provenienza e hash nel backup complementare.

## Ripresa dello sviluppo

- **Ramo e versione.** `main`, 0.4.7.post1. Il tag locale della UI punta a f79b6cf. Prima di intervenire verifica lo stato Git e leggi [AGENTS.md](../../AGENTS.md), [MODEL_POLICY.md](MODEL_POLICY.md), [TASKS.md](TASKS.md) e [ROADMAP.md](ROADMAP.md).
- **Registro.** Per scegliere il prossimo lavoro e vedere i problemi aperti consulta il [registro di progetto](../registro/README.md) e aggiornalo dopo ogni modifica o verifica.
- **Architettura.** Python 3.13, Qt, OpenCV, Stockfish UCI, ONNX Runtime e LiteRT. Sono presenti partita digitale, fisica assistita, Lichess, Allenatore, voce italiana, simulatore 3D, Teach & Playback e calibrazione guidata virtuale. [Architettura](ARCHITECTURE.md)
- **Banco virtuale.** Desktop originale e Desktop Laterale 50 cm conservano geometrie e prove indipendenti. Overhead Full 3D Printed ha più candidati con esiti e limiti distinti. Overhead Hybrid usa il telaio P01 e il banco da 500 × 500 mm, area utile 440 × 440 mm, caselle da 55 mm. Il Laterale rimane sperimentale. [Rapporti e risultati](../common/CAMPAIGN_INDEX.md)
- **Regole del progetto.** L’inventario fisico e simulato usa i 32 pezzi originali. La promozione fisica recupera un originale compatibile. Online Lichess è autorevole e il Fair Play blocca l’analisi. I profili restano distinti per configurazione. Il collaudo con dispositivi reali richiede autorizzazione e supervisione.
- **Ripristino.** Usa [RESTORE_GUIDE.md](../guide/RESTORE_GUIDE.md) per dipendenze fissate, SHA256 e dati originali. Tieni il manifesto del backup e la revisione Git insieme. Consulta le evidenze prima di valutare nuove campagne.
- **Vincoli.** Sol diretto secondo la politica del progetto, al massimo un sottoagente se serve e Astra solo con autorizzazione esplicita. Usa risorse gratuite. La pubblicazione richiede autorizzazione. [Modelli e costi](MODEL_POLICY.md)

## Advanced Graphics & Animations · 0.4.9.dev2 · TASK-010

Ramo `codex/grafica-animazioni` da `main` (`4d89b94`, 0.4.9.dev1), ambito interfaccia. Revisione intermedia della
0.4.9: la 0.4.10 non è avviata.

- **Contenuto.** Scacchiera 2D classica migliorata (pezzi vettoriali originali, trascinamento che segue il
  puntatore, evidenziazioni con forme, tastiera) e 3D prospettica con inquadratura fissa (52°, omografia esatta del
  piano, pezzi Staunton procedurali, ombre, qualità Bassa/Media/Alta, selezione delle 64 caselle, ripiego sul 2D).
  Animazioni a tempo per mossa, cattura, arrocco, en passant, promozione e cavallo; selettore 2D/3D e categoria
  «Grafica e animazioni». [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) · [Vista 3D](../grafica/CHESSBOARD_3D.md)
- **Garanzie.** Un solo stato autorevole, nessuna regola duplicata; nessun import o calcolo robotico nella 3D;
  impronte `plan_fingerprint` identiche; Fair Play anche sulle frecce di entrambe le viste; prove a pixel della 2D
  invariate. [Architettura del rendering](../grafica/RENDERING_ARCHITECTURE.md)
- **Stato.** Regressione 897/912 superate, 13 saltate, falliti solo i due 3MF di BUG-013; 496 combinazioni grafiche native e 244 offscreen senza rilievi.
  [Prove](../grafica/GRAPHICS_TEST_REPORT.md) · [Benchmark](../grafica/GRAPHICS_BENCHMARK.md)
- **Prossimo passo.** Accettazione dell'utilizzatore; nessuna unione in `main` senza autorizzazione.

## Game Modes & Elo Difficulty · 0.4.9.dev1 · TASK-009

Ramo `codex/modalita-elo` da `main` (`24295ce`, 0.4.9.dev0), ambito CORE e interfaccia. Revisione intermedia della
0.4.9: la 0.4.10 non è avviata.

- **Contenuto.** Finestra «Nuova partita»: senza robot (scacchiera digitale o fisica assistita) o con robot
  (quattro configurazioni simulate); 12 livelli con Elo (800–3190, sotto 1320 sperimentali), Stockfish al massimo,
  Personalizzato validato; colore Bianco/Nero/Casuale; tempo con incremento Fischer; Allenatore facoltativo.
  Partita digitale senza alcun calcolo robotico; passaggio controllato da simulazione a digitale; cambio di livello
  con conferma (difficoltà variabile); preferenze ricordate e compatibili con le precedenti.
- **Archivio.** Migrazione 4 non distruttiva (livello, Elo obiettivo, tipo di forza, configurazione del banco) e
  statistiche per livello e colore, senza stima del rating. [Difficoltà](../gioco/ENGINE_DIFFICULTY.md)
- **Garanzie.** Pianificatore invariato (impronte `plan_fingerprint` identiche a `main` negli 8 casi); analisi
  0.4.9 e Fair Play integri. [Modalità](../gioco/GAME_MODE_SELECTION.md) · [Limiti](../gioco/ELO_LIMITATIONS.md)
- **Stato.** Regressione completa in due parti: restano solo i due fallimenti noti di BUG-013. Pubblicato sul ramo e in
  `main` (avanzamento rapido, su richiesta dell'utilizzatore).
- **Prossimo passo.** Accettazione dell'utilizzatore, poi versione `0.4.9`. La 0.4.10 non è avviata.

## Advanced Game Analysis · 0.4.9.dev0 · TASK-008

Ramo `codex/analisi-partite-0.4.9` da `main` (`c64735d`, 0.4.8.dev0), ambito CORE e interfaccia. Versione di
sviluppo `0.4.9.dev0` fino all'accettazione dell'utilizzatore.

- **Contenuto.** Analisi completa delle partite archiviate con Stockfish 19 (profili Rapida, Standard,
  Approfondita, Personalizzata), classificazione RC-MOVE-2 con le soglie dell'Allenatore, Precisione RoboChess
  RCA-1, momenti decisivi, spiegazioni con temi tattici verificati, barra e grafico della valutazione, frecce,
  Riprova la mossa, coda con pausa e ripresa, cache e ripresa dopo chiusura imprevista, analisi automatica
  facoltativa, esportazioni PGN/HTML/CSV/JSON/PDF, voce e vista web `/analisi`. Migrazione dell'archivio allo
  schema 3. [Analisi](../analisi/ADVANCED_GAME_ANALYSIS.md)
- **Fair Play.** Pagina svuotata, coda sospesa, ricerca annullata, risultati tardivi scartati, voce, esportazioni
  e web bloccati durante le partite online contro persone.
- **Strumenti.** `scripts/analysis_benchmark.py`, `scripts/capture_analysis.py`, `tests/analysis_support.py`.
  [Prove](../analisi/ANALYSIS_TEST_REPORT.md) · [Benchmark](../analisi/ANALYSIS_BENCHMARK.md) · [Avanzamento](../analisi/WORK_PROGRESS.md)
- **Stato.** Regressione 764 superati, 2 falliti (BUG-013), 13 saltati. Pubblicato sul ramo e in `main` (avanzamento
  rapido, su richiesta dell'utilizzatore).
- **Prossimo passo.** Accettazione dell'utilizzatore, poi versione `0.4.9`. La 0.4.10 non è avviata.

## Game Archive & Player Statistics · 0.4.8.dev0 · TASK-007

Ramo `codex/archivio-partite-0.4.8` da `main` (`b1d5241`, 0.4.7.post2), ambito CORE e interfaccia. Versione di
sviluppo `0.4.8.dev0` fino all'accettazione dell'utilizzatore.

- **Contenuto.** Archivio SQLite in `.local/archive/` con migrazioni, backup e ripristino; salvataggio automatico
  delle partite locali e Lichess (dopo la conclusione confermata); importazione PGN, JSON, Lichess pubblico e
  Chess.com PubAPI; profili locali; statistiche, aperture ECO, rating per piattaforma; riproduzione; analisi
  dell'Allenatore conservate; voce e vista web `/archivio` in sola lettura. [Archivio](../archivio/GAME_ARCHIVE.md)
- **Fair Play.** Pagine, letture, esportazioni, riproduzione, voce «archivio» e web bloccati durante le partite
  online contro persone; resta solo il salvataggio passivo.
- **Strumenti.** `scripts/archive_synthetic.py`, `scripts/archive_benchmark.py`, `scripts/capture_archive.py`,
  `scripts/eco_dataset.py`. [Prove e misure](../archivio/ARCHIVE_TEST_REPORT.md) · [Avanzamento](../archivio/WORK_PROGRESS.md)
- **Non verificato.** Importazioni reali da Lichess e Chess.com con account personali (provate solo con risposte
  simulate); partita Lichess reale archiviata a fine partita.
- **Prossimo passo.** Accettazione dell'utilizzatore, poi versione `0.4.8`. La 0.4.9 (Advanced Game Analysis) è
  sviluppata sul ramo `codex/analisi-partite-0.4.9`.

## Code Quality & Performance Edition · 0.4.7.post2 · TASK-006

Ramo `codex/audit-qualita-prestazioni` da `790f0c4` (tag locale `baseline-audit-0.4.7.post1`), ambito ALL, nessuna nuova funzione.

- **Regole comuni.** [DEVELOPMENT_HANDOVER.md](DEVELOPMENT_HANDOVER.md) raccoglie le regole valide per qualsiasi assistente; [CLAUDE.md](../../CLAUDE.md) le riassume per Claude Code. AGENTS.md e MODEL_POLICY.md restano per Codex; i modelli GPT, Sol, Luna e Astra sono riferimenti storici.
- **Modifiche.** Controllo collisioni e cinematica più rapidi con traiettorie identiche, disegno del banco 3D con pixel identici, scrittura atomica affidabile su Windows (BUG-016), font di sistema per le prove `offscreen` (BUG-018), importazioni inutilizzate rimosse. [Modifiche](../optimization/REFACTORING_REPORT.md)
- **Strumenti.** `scripts/code_audit.py`, `scripts/perf_baseline.py`, `scripts/perf_report.py`, `scripts/plan_fingerprint.py`. [Guida per lo sviluppo](../guide/DEVELOPER_GUIDE.md)
- **Da decidere.** Numero di thread BLAS e rapporti strutturali (BUG-017); reinstallazione modificabile del pacchetto nel `.venv`. [Debito tecnico](../optimization/TECHNICAL_DEBT.md)

## Anteprima 3D integrata · TASK-005

Ramo locale `codex/anteprima-robot-integrata` da `9caf82b`, versione 0.4.7.post1, ambito CORE con verifica delle quattro configurazioni. Il file `CODEX_HANDOVER.md` è stato accorpato in questo documento (sezione [Ripresa dello sviluppo](#ripresa-dello-sviluppo)) e non esiste più.

- **Causa del problema.** Dopo il redesign l’anteprima dipendeva da una casella non selezionata e non salvata. Spariva in Concentrazione e restava alta 160 px in una colonna a scorrimento che tagliava il braccio e spingeva fuori i comandi.
- **Struttura.** `robochess/robot_preview.py` contiene pannello, modalità di vista, registrazione del movimento per il replay (`MotionRecorder`, `ReplayScene`) e scena online in sola lettura (`ConfirmedScene`). In `gui.py`, `play_split` ha tre colonne: scacchiera, colonna estesa e colonna destra. `fit_play_split` mantiene la scacchiera alla dimensione della vista classica e la colonna destra non sotto il minimo dei suoi controlli.
- **Fonte unica.** `bench`, `large_bench` e la sessione sono lo stesso oggetto. La pianificazione resta nel preflight in background e il timer da 25 ms anima la sessione. Il replay sostituisce solo la scena disegnata. La scheda Lichess legge la scacchiera confermata dal controller online, senza pianificare.
- **Preferenze.** La chiave `play_view` di `.local/settings.json` contiene vista, dimensioni per disposizione e opzione automatica. I valori non validi tornano ai predefiniti senza toccare le altre preferenze.
- **Verifica.** `tests/test_robot_preview.py`; `scripts/capture_robot_preview.py` per schermate, `--window-states` e `--check-layout` in Qt nativo. [Prove](../prove/TEST_REPORT.md#anteprima-3d-integrata--10-dicembre-2026)

## UI & UX Edition · 0.4.7.post1

La revisione continua da `c562429` sul ramo locale `codex/hybrid`. Il tag `baseline-ui-ux-0.4.7` identifica il riferimento prima del redesign. Il nuovo menu conserva i pannelli desktop e la transizione tra lobby e partita. Il flusso online mantiene Lichess come fonte autorevole e il blocco centrale Fair Play. Profili robotici, salvataggi e archivi rimangono compatibili con le versioni precedenti.

La palette e la navigazione condivise sono in `robochess/design.py`. Le preferenze della scacchiera si aggiungono al JSON locale esistente. Gli indici precedenti del tema e della pagina di avvio restano validi. [Guida operativa](../ui/INTERFACCIA.md) · [Sistema grafico](../ui/DESIGN_SYSTEM.md) · [Verifiche](../prove/TEST_REPORT.md)

## Physical Online Chess · 0.4.7

La scheda **Online** su `codex/hybrid` integra la webcam per partite Lichess con i 32 pezzi originali. La validazione richiede una lettura stabile, un confronto univoco dei colori e dei tipi con la posizione verificata e una conferma manuale prima dell’invio. Il flusso di gioco conserva le conferme e gli orologi Lichess. La replica manuale di ogni mossa avversaria è verificata prima di consentire una nuova proposta. In caso di promozione impossibile o di problemi ottici si può continuare in digitale nella stessa partita.

Il controllo Fair Play resta comune a entrambe le modalità. Il percorso webcam è verificato attraverso simulazioni in Qt e un provider Lichess di prova. Il prossimo passaggio è una partita amichevole supervisionata dall’utilizzatore con il proprio set. La modalità robotica online è disabilitata. [Procedura e collaudo](../common/ONLINE_MULTIPLAYER.md) · [Verifiche](../prove/TEST_REPORT.md)

## Baseline multiplayer · 0.4.6.dev2

L’Anteprima 3 separa la vista partita dalla lobby e mette in evidenza turno, orologi, cronologia ed esito. **Nuova partita** torna all’abbinamento e **Vedi ultimo risultato** riapre la posizione finale. L’utilizzatore ha completato una partita Lichess reale con l’Anteprima 2. [Guida Online](../common/ONLINE_MULTIPLAYER.md) · [Verifiche](../prove/TEST_REPORT.md)

L’Anteprima 2 aggiunge trascinamento, invio con coordinate UCI e un resoconto copiabile, separando clic, invio e conferma. Due tentativi reali hanno raggiunto la prima mossa avversaria, seguita da annullamento. La prova in Qt nativo usa il client HTTP effettivo con un server locale di test e riproduce 1.c4 con il Nero. [Esiti del collaudo](../prove/TEST_REPORT.md)

Il ramo operativo `codex/hybrid` parte dall’anteprima vocale `b455258`. La scheda **Online** usa la Board API Lichess per partite standard, matchmaking, sfide, riconnessione e storico. La PubAPI Chess.com copre profilo, statistiche e archivio PGN. Stockfish, Allenatore, suggerimenti vocali e analisi nel web locale condividono il blocco Fair Play. [Guida](../common/ONLINE_MULTIPLAYER.md) · [Rapporto delle prove](../prove/TEST_REPORT.md)

## Baseline vocale · 0.4.5.dev0

Le schede **Allenatore** e **Voce** integrano l’assistente vocale nello stesso desktop Qt. La sintesi italiana usa le voci locali Windows OneCore. Il riconoscimento opzionale usa Vosk Small italiano e PortAudio con acquisizione a pulsante. La voce legge mosse confermate e risultati dello stesso allenatore Stockfish. [Guida e installazione](../common/ITALIAN_VOICE_ASSISTANT.md) · [Rapporto dei test](../prove/TEST_REPORT.md)

## Baseline di gioco · 0.4.4.dev0

Il ramo operativo è `codex/hybrid`. Smart Chess Assistant aggiunge analisi locale Stockfish 19 e python-chess per partita digitale, partita fisica confermata, posizioni FEN e revisione. Qt condivide un solo esecutore UCI con l’avversario, annulla richieste obsolete e mostra le varianti con la prospettiva esplicita. Il web locale espone in sola lettura lo stesso risultato. [Guida](../common/SMART_CHESS_ASSISTANT.md) · [Rapporto dei test](../prove/TEST_REPORT.md)

Il lavoro meccanico è sospeso. Overhead Hybrid resta il riferimento virtuale per la tavola da 50 cm e Desktop Laterale resta sperimentale. Il collaudo con dispositivi reali appartiene a una sessione supervisionata.

## Identità della baseline

La baseline storica descritta qui è **0.4.3.dev1**; la versione corrente è 0.4.7.post1 (vedi [pyproject.toml](../../pyproject.toml)). RoboChess AI è una postazione scacchistica locale per Windows. Offre partita digitale con Stockfish, assistenza via webcam per la scacchiera fisica e simulazione del RoArm-M3-S. La copia Hybrid è il punto di partenza della prossima fase. Lo sviluppo precedente proviene da `codex/printed-overhead`, commit `d949de484d4650de6281d5e855bc42fe7ed3b23c`. La migrazione conserva il tag `baseline-overhead-local-2026-12-07`. Il tag `baseline-pre-hybrid` indica il commit del presente passaggio sul ramo `codex/hybrid`, prima di ogni sviluppo Hybrid.

La migrazione ibrida proviene dal checkout Overhead 0.4.2. La versione effettiva è quella di [pyproject.toml](../../pyproject.toml).

## Architettura e funzioni disponibili

- **Applicazione**. Python 3.12 o 3.13, PySide6/Qt, python-chess, Stockfish UCI, OpenCV e NumPy. [Architettura](ARCHITECTURE.md) · [Architettura condivisa](../common/SHARED_ARCHITECTURE.md)
- **Gioco e simulazione**. Sessione condivisa, inventario con 32 identità originali, scacchiera e braccio in 3D, pianificazione, cinematica diretta e inversa, controllo delle collisioni e preflight, percorsi alternativi e arresti. Le promozioni fisiche dipendono da un pezzo originale disponibile e hanno un proseguimento digitale quando serve. [Pianificazione](../overhead/OVERHEAD_MOTION_PLANNING.md) · [Guida](../guide/USER_GUIDE.md)
- **Visione AI**. Interfaccia semplificata con menu fotocamera e ChessQ Lite V6 come modello predefinito. Il profilo Default conserva l'inferenza CPU originale. La partita fisica assistita osserva la scacchiera, verifica i movimenti visibili e richiede che la risposta di Stockfish sia replicata a mano. Esistono profili ottici, sorgenti simulate e prove registrate. [Visione](../visione/VISION_ARCHITECTURE.md) · [Guida webcam](../visione/LIVE_CAMERA_SETUP.md) · [Profili e modelli](../visione/PERFORMANCE_PROFILES.md)
- **Desktop e web**. Il configuratore nella scheda Hardware e la vista web locale condividono la sessione Qt e la validazione dei profili. La vista web è un servizio locale dell'applicazione. I profili DESKTOP e OVERHEAD sono salvati separatamente. [Confronto](../common/ROBOT_CONFIGURATION_COMPARISON.md) · [Configuratore](../overhead/OVERHEAD_FULL_3D_PRINTED_DESIGN.md)

## Configurazioni e riferimenti spaziali

**DESKTOP** mantiene il robot appoggiato, il profilo storico a caselle da 35 mm e i risultati storici sul proprio banco virtuale. Il tag `baseline-desktop-0.4.3` e la documentazione DESKTOP restano disponibili. [Rapporto Desktop](../desktop/DESKTOP_TEST_REPORT.md)

**OVERHEAD_PRINTED** è il candidato completamente stampato. Nel software usa la configurazione `OVERHEAD` con `printed_frame`. Il nervato a quattro montanti con vassoi a due quote è il candidato virtuale selezionato. Il piano di montaggio è a **567,5 mm** dal piano di gioco, l'ingombro del telaio è 768 × 728 × 684,5 mm, la distinta ha 128 componenti per 15,41 kg CAD nello scenario ASA, rispetto a 16,92 kg del riferimento. Il nervato senza rialzi pesa 15,02 kg nel modello. Sono disponibili anche portale, reticolare, variante con fermi e vassoi a quota unica. [Rapporto del candidato](../overhead/OVERHEAD_RELEASE_REPORT.md) · [Distinta e criteri di stampa](../overhead/OVERHEAD_BILL_OF_MATERIALS.md)

La tavola Overhead misura **500 × 500 mm**, con 440 mm giocabili e caselle da 55 mm. Il centro della prima casella è `a1 = (57,5, 57,5, 0)` mm. Il piano virtuale di montaggio a 567,5 mm e l'origine cinematica a `(250, 250, 566,5)` mm sono riferimenti distinti del profilo sintetico. La posa cartesiana di parcheggio del profilo sperimentale 58/250 è `(250, 100, 250)` mm.

Nei depositi, la quota Z è il fondo delle sedi. Per ogni gruppo, la coordinata Y delle cinque sedi è nell'ordine **172, 211, 250, 289, 328 mm**. [Profilo sorgente](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_motion_profile_58_250.json)

| Sedi | X (mm) | Fondo Z (mm) | Superficie della piastra (mm) |
|---|---:|---:|---:|
| C0–C4 | −20 | 75 | 77 |
| C5–C9 | −59 | 75 | 77 |
| C10–C14 | −98 | 85 | 87 |
| C15–C19 | 520 | 75 | 77 |
| C20–C24 | 559 | 75 | 77 |
| C25–C29 | 598 | 85 | 87 |

## Evidenze già disponibili

- **Cinematica**. Il profilo a due quote predefinito verifica 384/384 prese statiche e 320/384 trasferimenti affollati verso l'angolo opposto. Con presa sintetica del re a 58 mm e transito a 250 mm verifica 384/384 trasferimenti su quella matrice. Passano inoltre 108/108 trasferimenti dal parcheggio su 18 coppie selezionate e 900/900 direzioni fra d4 e i 30 depositi in tre occupazioni sintetiche. Con i vassoi pieni si registrano 80/80 trasferimenti fra a1, h8 e i quattro depositi più lontani per i cinque tipi depositabili. [Dati e limiti](../overhead/OVERHEAD_HEIGHT_OPTIMIZATION.md)
- **Allineamento della base**. La correzione nota di quota e inclinazione recupera 373/373 casi della relativa campagna. Il rigioco con errori simultanei ignoti comprende 272 casi e rileva 169 interferenze campionate. Il pilota con correzione combinata recupera 32/32 casi. Della campagna da 196 casi sono conservati 194 recuperi verificati sulla base dei checkpoint. Il processo è terminato senza rapporto finale. Mancano `C14-d4-queen-11` e `C14-d4-queen-12`. [Riepilogo parziale e hash](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_compound_recovery_partial_baseline.json) · [Checkpoint versionati](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/checkpoints/known_mount_compound_recovery) · Checkpoint originali e altre campagne nella cartella locale non versionata `.local/`
- **Prove software**. La suite Windows della revisione `eeeeace` ha registrato 358 test riusciti, zero errori e zero casi saltati. Le revisioni successive hanno prove mirate proprie, comprese le verifiche di Qt, web, cinematica e strutture. [Registro completo Overhead](../overhead/OVERHEAD_TEST_REPORT.md) · [Registro Visione](../visione/VISION_TEST_REPORT.md)
- **Struttura**. Esistono modelli a travi per azioni, masse STEP, frequenze ideali e sensibilità dei manicotti. Con massa STEP e giunti rigidi si registrano 0,0917 mm di freccia di servizio e 22,60 Hz nel primo modo del nervato. Nel manicotto, la prova elastica con trazione normalizzata di 1 MPa restituisce circa 1,821 MPa medi vicino all'apertura. Le prove ortotrope confrontano direzioni degli strati e rigidezze ipotetiche. Nessuno di questi valori è una capacità di carico certificata. [Analisi strutturale e ipotesi](../overhead/OVERHEAD_STRUCTURAL_ANALYSIS.md)

## File di lavoro

La radice CAD è [hardware/overhead/full_3d_printed](../../hardware/overhead/full_3d_printed). Nella [variante a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote) sono disponibili i sottopercorsi `cad/source`, `cad/step`, `cad/stl`, `cad/3mf`, `assembly`, `slicer_profiles`, `structural_analysis` e `reports`. Gli export e gli archivi sperimentali preesistenti sono in `.local/dist-printed` e nelle altre `.local/dist-*`. Il sorgente parametrico è in `robochess/robotics/printed_cad.py` e `printed_frame.py`. I test si trovano in `tests` e gli script di installazione, compilazione, verifica ed export in `scripts`.

I pesi di ChessQ Lite V6 e degli altri modelli locali sono in `.local/model-evaluation`. Stockfish è in `.local/stockfish/stockfish`. L'applicazione cerca questi file dalla cartella del progetto. Le configurazioni dei sottoagenti sono in `.codex`. Si conservano i profili e le preferenze esistenti nelle prove e negli archivi. Nel checkout sorgente non era presente il file utente attivo `.local/settings.json`. [Licenze e attribuzioni](../visione/MODEL_SOURCES.md)

Il salvataggio integrale precedente `RoboChess-dati-locali.zip`, che include cache, venv e duplicati, rimane affiancato al suo manifesto nella sorgente sotto `.local/baselines/2026-12-07`. Nella copia migrata sono conservati i dati di progetto direttamente accessibili e il bundle locale precedente. Gli ambienti virtuali della sorgente, le installazioni ausiliarie ricostruibili e il grande ZIP duplicato restano nella sorgente. Nella copia è stato creato un ambiente Python locale usando il runtime copiato e le distribuzioni già disponibili. Le dipendenze CAD sono in `.local/runtime-deps/printed-cad` e l'ambiente le carica con un percorso relativo. I percorsi assoluti nei log storici e nei manifesti diagnostici indicano il luogo originale di acquisizione. Il runtime Python della copia si avvia dalla directory con la versione esplicita, senza dipendere dal collegamento Windows del progetto originale.

## Avvio

Aprire PowerShell nella nuova radice e avviare `./Avvia RoboChess.cmd` oppure `.\.venv\Scripts\python.exe -m robochess`. L'ambiente migrato è già disponibile. Per ricrearlo dopo un ulteriore spostamento, usare il Python 3.13 incluso nella copia o un Python 3.12/3.13 del sistema.

```powershell
$python = ".\.local\runtimes\cpython-3.13.18-windows-x86_64-none\python.exe"
& $python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[dev,cad,vision]"
.\.venv\Scripts\python.exe -m robochess
```

Per le prove specifiche LiteRT è disponibile l'extra `vision-mobile`. Per la riproduzione dei rapporti FEM locali del manicotto serve anche SciPy. Una reinstallazione può richiedere pacchetti locali o accesso all'indice, a seconda di ciò che è disponibile. Stockfish e i pesi esistono già nella copia. Dopo la preparazione si può usare anche `Avvia RoboChess.cmd`. [Avvio e dipendenze](../../README.md) · [Manifesto portatile Windows](../../scripts/portable_windows.lock.json)

Per il configuratore web, aprire RoboChess, scegliere **Hardware → Vista web locale** e usare l'indirizzo loopback aperto dall'app. Per il telaio stampato selezionare **Overhead** e aprire **Struttura 100% stampata in 3D**. Il servizio funziona mentre resta aperta la sessione Qt.

## Regole per continuare

Lavori e problemi aperti si trovano nel [registro di progetto](../registro/README.md).

Leggere [AGENTS.md](../../AGENTS.md), [MODEL_POLICY.md](MODEL_POLICY.md), [ROADMAP.md](ROADMAP.md), [TASKS.md](TASKS.md), [attività Overhead](../overhead/TASKS_OVERHEAD.md) e [verifica dei 28 requisiti](../overhead/OVERHEAD_COMPLETION_AUDIT.md). La politica usa Sol 6.2 Medio come coordinatore, profili economici per operazioni semplici, Sol Alto per attività avanzate e al massimo un sottoagente attivo quando serve. Astra richiede autorizzazione esplicita. Conservare il profilo ChessQ Default e distinguere revisioni, prove sintetiche e misure reali.

Il montaggio sospeso è sperimentale. Restano aperti la conferma del produttore per l'uso invertito, la verifica di fissaggi, carichi, baricentri, arresto e perdita di coppia, la staffa e il ritegno indipendente, il comportamento fra strati e il collaudo con carichi sostitutivi in ambiente controllato. I risultati di simulazione non autorizzano movimenti su hardware o montaggio sospeso. [Vincoli e collaudo](../overhead/OVERHEAD_SAFETY_REPORT.md)

## Overhead Hybrid · Fase 1 meccanica preliminare

La revisione P01 seleziona un telaio a quattro montanti 4040, portanti superiori 4080 cava 8, controventi in acciaio, piastra regolabile e appoggio vincolato al banco. La faccia di montaggio è a 567,5 mm dal piano di gioco. Il telaio riusa le posizioni dei 30 depositi e il riferimento cinematico 58/250 della variante stampata a due quote. Il fascicolo include sorgente CadQuery, STEP, tavole SVG, DXF del grezzo con l'interfaccia al telaio, STL delle parti riutilizzate, distinta, prezzi verificati e verifica geometrica statica. [Fascicolo P01](../../hardware/overhead/hybrid/README.md) · [Distinta e acquisti](../../hardware/overhead/hybrid/DISTINTA_E_ACQUISTI.md)

Restano aperti il rilievo del banco, l'interfaccia del M3-S, la conferma del montaggio invertito, la resistenza delle giunzioni e degli ancoraggi, il ritegno indipendente, il cablaggio, il corpo webcam e la verifica dei nuovi ingombri rispetto ai percorsi. La piastra e l'assieme sono elaborati preliminari per revisione. [Verifiche richieste](../../hardware/overhead/hybrid/VERIFICHE_MECCANICHE.md)

## Overhead Hybrid · Fase 2 software

**OVERHEAD_HYBRID** è selezionabile in Hardware e nel web locale. Condivide la cinematica Overhead e usa geometria e ingombri di collisione derivati dall’assieme STEP P01. Il configuratore modifica quota di montaggio, tavola, depositi e webcam virtuale e salva le impostazioni del profilo Hybrid. Le traiettorie precedenti sono invalidate quando cambia la geometria. **DESKTOP** e **OVERHEAD_PRINTED** conservano i profili esistenti. Gli archivi con ID storico `OVERHEAD` restano compatibili.

La prova finale nominale ha verificato sette trasferimenti su otto, con un timeout su a8 → h1. La webcam virtuale nominale con braccio P05 incluso ha 0/4 angoli liberi nel controllo della linea di vista dalla posa di parcheggio. La verifica del supporto reale e dei percorsi fuori dal campione resta aperta. [Avvio, comportamento e rapporto](../../hardware/overhead/hybrid/INTEGRAZIONE.md)

## Teach & Playback · Fase 3

In **Hardware** e nel web locale è disponibile la stessa sessione didattica. Il banco virtuale consente di insegnare 96 riferimenti per ciascuna configurazione nominale. Le pose includono articolazioni, TCP, orientamento, apertura e origine virtuale. L'utente può verificare in anteprima e riprodurre le transizioni controllate dal simulatore. I profili sono separati per geometria e configurazione e sono esportabili in JSON. La riproduzione usa una scena didattica vuota. [Guida e limiti](../common/TEACH_PLAYBACK.md) · [Test](../prove/TEST_REPORT.md)

## Connessione e diagnostica robot · Fase 4A

Il pannello **Connessione e diagnostica robot** condivide stato e registro fra Qt e web locale. L'emulatore produce feedback T1051 dalla posa corrente del banco didattico e riproduce ritardo, timeout, risposta incompleta e perdita della connessione. Teach & Playback può salvare e riutilizzare queste pose con origine virtuale e metodo di acquisizione emulato. La modalità USB elenca le porte COM e rimane predisposta. Il trasporto futuro è limitato a T105, con prove condotte usando soltanto doppi seriali. [Avvio, specifiche e limiti](../common/ROBOT_DIAGNOSTICS.md) · [Prove](../prove/TEST_REPORT.md)

## Calibrazione guidata intelligente · Fase 4B

La procedura nella sezione **Hardware** e nel web locale acquisisce angoli, centri, depositi e riferimenti di servizio dall'emulatore. Stima un piano e una griglia dai riferimenti e prepara 64 caselle candidate. Registra le correzioni e verifica le transizioni su richiesta con il pianificatore di Teach. Lo stato si salva e si riprende per configurazione e geometria. Le revisioni virtuali si esportano con un rapporto di precisione sintetica e punti da controllare. [Guida e limiti](../common/GUIDED_CALIBRATION.md) · [Prove](../prove/TEST_REPORT.md)

## Desktop Laterale 50 cm · Fase 4C

`DESKTOP_LATERAL_500` è il quarto profilo di simulazione. La base è a 50 mm dal bordo destro, orientata verso la tavola e a quota di appoggio comune. I due depositi da 15 posti sono separati per colore. Il simulatore 3D dispone di un selettore sincronizzato con Hardware e con il web locale. Teach & Playback e calibrazione guidata usano archivi distinti. Il profilo ha 38 caselle con contatto statico per tutti i tipi e 30 depositi con contatto statico. Nei 12 trasferimenti sintetici controllati risultano 0 riusciti e zero timeout. [Rapporto comparativo](../../hardware/desktop/lateral_500/FATTIBILITA.md) · [Pianta quotata](../../hardware/desktop/lateral_500/PIANTA_QUOTATA.svg)

## Diagnosi del Laterale 50 cm · Fase 4D

La discesa del profilo Laterale ora verifica l'ingombro del pezzo agganciato prima di scegliere la posa finale. H2 → h3 supera il preflight completo. Tre altri casi restano bloccati per ingombri o continuità in discesa. Il rialzo sperimentale di 9 mm non ha migliorato le caselle sentinella. La prova Teach sul deposito C1 si è fermata prima del punto intermedio. Overhead Hybrid resta il riferimento virtuale per l'intera scacchiera da 50 cm. [Diagnosi e risultati](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md)
