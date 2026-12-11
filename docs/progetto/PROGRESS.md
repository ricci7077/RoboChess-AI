# Stato del progetto

Per le attività da riprendere e i problemi aperti, consulta il [registro di progetto](../registro/README.md).

## Advanced Graphics & Animations · 0.4.9.dev2 · dicembre 2026

- **CORE e interfaccia (TASK-010).** Scacchiera 2D migliorata e 3D prospettica a inquadratura fissa sulla stessa
  partita, animazioni dei pezzi a tempo, selettore 2D/3D e impostazioni «Grafica e animazioni»; nessuna dipendenza
  nuova e nessun calcolo robotico nella vista 3D. [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) ·
  [Prove](../grafica/GRAPHICS_TEST_REPORT.md)
- **Ripresa.** Accettazione dell'utilizzatore; poi versione `0.4.9`.

## Code Quality & Performance Edition · 0.4.7.post2 · dicembre 2026

- **ALL (TASK-006).** Audit di codice, prestazioni, sicurezza e documentazione senza nuove funzioni. Ricerca delle traiettorie e disegno 3D più rapidi con risultati identici, salvataggi affidabili su Windows (BUG-016), prove dell'impaginazione indipendenti dai font della sessione (BUG-018). Misure prima e dopo negli stessi scenari. [Avanzamento](../optimization/WORK_PROGRESS.md) · [Confronto](../optimization/PERFORMANCE_COMPARISON.md)
- **Ripresa.** Decidere il numero di thread BLAS (BUG-017) e consultare il [debito tecnico](../optimization/TECHNICAL_DEBT.md).

## Copertura del Desktop Laterale 50 cm · dicembre 2026

- **DESKTOP e CORE (TASK-002, DESKTOP-004E).** Campagna di copertura in simulazione, livelli A–E, passando dalla sessione come il programma. La presa del re passa a 60 mm, perché a 35 mm il corpo della pinza entrava nel re. Una ricerca a strati, solo per il Laterale, sostituisce il fascio quando questo non trova la sequenza. Le prese fuori portata sono respinte subito con la causa. Dopo le correzioni riescono tutte le mosse raggiungibili: 856/856 trasferimenti, 103/103 casi speciali e 1483/1483 mosse di partita, senza timeout. Prima erano 672/1004, 26/126 e 746/1807. Le altre mosse sono escluse per geometria. Il 100 % non è raggiungibile con nessun montaggio laterale provato: al massimo 38/64 caselle, con base e vassoi su un rialzo di 50 mm. Desktop e Overhead riproducono le campagne registrate. [Copertura](../../hardware/desktop/lateral_500/COPERTURA.md) · [Resoconto](../../reports/COPERTURA_LATERALE.md) · [Prove](../prove/TEST_REPORT.md)
- **Ripresa.** Decidere variante di montaggio e rimedi di robustezza: rilascio sopra la superficie e ganasce in diagonale nei vassoi. Il collaudo supervisionato è descritto e non eseguito. [Procedura](../../hardware/desktop/lateral_500/COLLAUDO.md)

## Riordino della documentazione · dicembre 2026

- **CORE.** La radice conserva solo README, AGENTS, CHANGELOG, configurazione e lanciatori. I documenti sono in `docs/` per argomento e un test controlla i link relativi. Regressione invariata rispetto al collaudo (572 superati, 2 falliti per BUG-013). [Prove](../prove/TEST_REPORT.md) · [Registro](../registro/README.md)

## Collaudo software · dicembre 2026

- **CORE, VISION e OVERHEAD.** Collaudo offline in simulazione degli 870 controlli inventariati (esclusi dall'attivazione i 3 «Attiva webcam»), dei flussi di gioco, della grafica in quattro scale e della robustezza. Nove difetti corretti, ciascuno con test e commit propri: avvio con preferenze illeggibili e copia di sicurezza, archivi fisici danneggiati, errori ottici visibili, navigazione con Tab, Calibrazione compressa, carattere dopo il cambio di tema, finestre modali non rilasciate, STEP Hybrid in CRLF. Regressione 570 superati, 2 falliti (BUG-013), 18 saltati. [Rapporto](../../reports/COLLAUDO_SOFTWARE.md) · [Prove](../prove/TEST_REPORT.md)
- **Ripresa.** Decidere il criterio di riproducibilità dei 3MF (BUG-013) e la lettura diagnostica asincrona (BUG-014). [Registro](../registro/README.md)

## UI & UX Edition · 0.4.7.post1

- **CORE e VISION.** Dashboard, menu laterale, viste di gioco, temi, Concentrazione e pannelli tecnici integrati con i backend esistenti. Il simulatore conserva il selettore dei quattro montaggi. [Schermate native](../ui/INTERFACCIA.md)
- **Ripresa.** Il ramo `codex/hybrid` conserva la baseline `baseline-ui-ux-0.4.7`. Il collaudo amichevole con webcam dell’utilizzatore rimane la prossima verifica fisica. [Procedura](../common/ONLINE_MULTIPLAYER.md)

## Physical Online Chess · 0.4.7

- **CORE e VISION.** La webcam Lichess usa i profili di calibrazione esistenti, ChessQ Lite V6 e la verifica della posizione completa. Lichess conferma l’invio e mantiene orologi, posizione e storico. I test simulano entrambi i colori, replica, recupero, promozione e passaggio controllato al gioco digitale. [Prove](../prove/TEST_REPORT.md)
- **Ripresa.** Provare la partita amichevole con il set dell’utilizzatore. [Guida](../common/ONLINE_MULTIPLAYER.md)

## Online Multiplayer · 0.4.6.dev2

- **Interfaccia Online.** La vista partita riunisce turno, orologi, mosse e comandi accanto alla scacchiera. Il risultato rimane visibile fino alla scelta di un nuovo abbinamento o al ritorno alla lobby. [Guida](../common/ONLINE_MULTIPLAYER.md)
- **Collaudo reale dell’Anteprima 2.** L’utilizzatore ha confermato di aver completato una partita Lichess. Lo screenshot mostra l’esito di scacco matto e la cronologia confermata dal server.

- **Secondo collaudo del Nero.** Lichess ha mostrato una nuova partita annullata dopo 1.c4. Il clic nella partita reale resta da ricostruire. L’Anteprima 2 supporta anche trascinamento e coordinate UCI e conserva il resoconto tecnico della mossa. Verificato il percorso completo Qt e HTTP con 1.c4 sintetica. [Prove](../prove/TEST_REPORT.md)

- **Primo turno del Nero.** Il collaudo dell’utilizzatore ha confermato l’abbinamento Lichess e la ricezione di 1.d4. La partita è stata annullata con una sola semimossa. La correzione mantiene giocabile lo stream della partita durante il recupero delle notifiche dell’account e mostra il limite della prima mossa. [Prove](../prove/TEST_REPORT.md)
- **CORE.** Scheda Online, Board API Lichess, gioco digitale, Fair Play, web locale, voce tecnica e storico pubblico Chess.com. Connessione pubblica verificata su Lichess e Chess.com. Il collaudo con account umano, avversario e partita reale resta aperto. [Guida](../common/ONLINE_MULTIPLAYER.md) · [Prove](../prove/TEST_REPORT.md)

## Assistente vocale italiano · 0.4.5.dev0

- Annunci e spiegazioni con voci Windows locali. Comandi controllati con Vosk e push-to-talk. Il pulsante Allenatore apre la nuova scheda omonima. [Guida](../common/ITALIAN_VOICE_ASSISTANT.md) · [Test](../prove/TEST_REPORT.md)

## Smart Chess Assistant · 0.4.4.dev0

- Suggerimenti a tre livelli, analisi MultiPV, revisione per singola mossa e spiegazioni italiane con Stockfish 19 locale. Qt usa la scacchiera confermata e il web locale legge il risultato corrente. [Guida](../common/SMART_CHESS_ASSISTANT.md) · [Test](../prove/TEST_REPORT.md)

## Configurazioni robotiche · 0.4.3.dev1

- **Desktop Laterale 50 cm · Fase 4D.** Una presa recuperata nel campione virtuale dopo la verifica anticipata del pezzo agganciato. Restano limiti di estensione e di discesa. [Diagnosi](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md)
- **Desktop Laterale 50 cm · Fase 4C.** Quarto profilo sperimentale e selezione diretta nel Simulatore 3D. [Rapporto e pianta](../../hardware/desktop/lateral_500/FATTIBILITA.md)
- **Calibrazione guidata · Fase 4B.** Acquisizione dei riferimenti con l'emulatore, stima della griglia e correzioni salvabili in profili virtuali distinti. [Guida](../common/GUIDED_CALIBRATION.md)
- **Connessione e diagnostica robot · Fase 4A.** Emulatore T105/T1051, acquisizione virtuale in Teach & Playback e USB di sola lettura predisposta. [Guida](../common/ROBOT_DIAGNOSTICS.md)
- **Teach & Playback · Fase 3.** Scena didattica virtuale, tre profili indipendenti e un solo backend per Qt e web locale. [Guida](../common/TEACH_PLAYBACK.md)

- **CORE** · Due profili persistenti in una GUI, selettore web locale e Qt, guardie per moto, presa, calibrazione e partita. Suite comune e protocollo con simulazione.
- **VISION** · Benchmark identico su 68 fotogrammi. Per il banco sospeso, prova geometrica distinta su tre posizioni virtuali.
- **DESKTOP** · Baseline `baseline-desktop-0.4.3` a `5063e35`, evidenze originali e regressione conservate.
- **OVERHEAD** · Montaggio sopra il centro della tavola da 500 mm, trasformazione rigida, collisioni con la traversa, ricerca attorno all'asse e campagna di 20 scenari. Copertura completa e validazione fisica aperte.

Lavoro svolto direttamente nella sessione Codex disponibile, senza nuove deleghe o passaggi a profili specialistici. La sessione non espone un cambio verificabile del livello di ragionamento per questa lavorazione. [Modello e architettura](../common/SHARED_ARCHITECTURE.md) · [Risultati](../common/ROBOT_CONFIGURATION_COMPARISON.md)


## 0.4.3 · Stabilità robotica

Il branch locale `codex/robotics-0.4.3` parte da `baseline-0.4.2-anteprima-3` sul commit `e2acddf`. Il tree coincide con quello pubblicato su main in `e28d6e1`. Baseline rieseguita con 245 test Windows, Stockfish e sorgenti controllate. V42-01 riprodotta e corretta nella scena simulata. La campagna di 20 scenari ha portato il tasso di trasferimenti tentati dal 92,92% al 96,75%. I 68 fotogrammi ChessQ e il replay a cadenza rallentata corrispondono al riferimento. La distribuzione portatile usa una wheel verificata in una installazione Windows offline separata. Il confronto completo su 13 profili comuni lascia come massimi 36/64 sequenze affollate e 28/30 siti bidirezionali. La variante a ovest con impronta separata è stata misurata anche integralmente. Rapporti e comandi nei documenti [Affidabilità robotica](../robotica/ROBOTICS_RELIABILITY_REPORT.md) e [Pianificazione](../robotica/MOTION_PLANNING_REPORT.md).

Anteprima Visione semplificata su branch `codex/vision-semplificata`. La baseline locale conserva i sorgenti esaminati prima dell’aggiornamento; i pesi sono identificati dal manifesto verificato. [Guida](../guide/USER_GUIDE.md) · [Test](../prove/TEST_REPORT.md)

## 0.4.2 in sviluppo

28 novembre 2026. Base di sviluppo ottenuta dalla 0.4.1 effettivamente installata e identificata in [`BASELINE-0.4.1.sha256`](../storico/BASELINE-0.4.1.sha256). Disponibili quattro misure ONNX locali e una prima integrazione Qt per il riconoscimento libero. I risultati preliminari sul set in legno richiedono ancora lavoro prima di scegliere il riconoscitore per le partite. [Confronto](../visione/AI_MODEL_COMPARISON.md) · [Architettura](../visione/AI_VISION_ARCHITECTURE.md) · [Test](../visione/AI_VISION_TEST_REPORT.md)

La conferma ibrida opzionale è disponibile nell'anteprima e ha superato il replay e2e4 con i fotogrammi dell'utilizzatore. Il classificatore RoboChess v1 ha buona copertura di vuoto e colore sul set fotografico tenuto fuori dall'addestramento. La classificazione dei tipi resta insufficiente. L'ambiente Windows Python 3.13 è pronto nella cartella di sviluppo.

L'avvio su una scacchiera già schierata usa anche i vertici proposti da ChessSight, con verifica geometrica e cromatica prima di agganciare la partita. Nel replay su una nuova inquadratura locale, l'anteprima ha ritrovato tutti i 32 pezzi e ha confermato e2e4 una sola volta dopo una copertura simulata.

L'anteprima aggiunge ChessCam MobileNetV4 v2 e ChessQ Lite V6 per il riconoscimento libero. Il confronto riproducibile copre 21 fotografie ChessReD2K e il gruppo di 20 fotografie ChessQ Test con set diversi. Sono verificati i driver CPU locali su Python 3.12 e 3.13 e il caricamento Qt dalla wheel dell'anteprima.

ChessCam MobileNetV4 v2 fornisce anche una lettura di riserva per la partita fisica quando il profilo classico non riesce ad apprendere la scacchiera già schierata. L'avvio richiede la verifica di tutti i tipi e del colore dei 32 pezzi. La lettura con confronto dei pixel ha confermato 8/8 mosse di un video pubblico senza false conferme. La finestra Qt ha ripetuto il risultato in modalità Segui scacchiera e ha verificato il primo scambio e2e4–e7e5 contro Stockfish 19. Restano da ampliare le prove su video e set mai visti e da definire la distribuzione dei pesi. [Confronto e limiti](../visione/AI_MODEL_COMPARISON.md)

Con ChessCam LeYOLO come seconda lettura, la finestra Qt ha confermato 6/6 mosse della seconda ripresa reale, compresa la cattura. Il primo video resta a 8/8. Il selettore del riconoscimento libero espone LeYOLO e i suoi riquadri. Il percorso dell'app impiega circa 26–29 ms mediani per fotogramma sui campioni misurati. Le prove su altri set e la distribuzione dei pesi restano aperte. [Rapporto verifiche](../visione/AI_VISION_TEST_REPORT.md)

Lo ZIP portatile Windows x64 prepara Python, Stockfish e cinque modelli dalle rispettive fonti. Verificati l'installazione pulita, il riutilizzo offline dei file verificati e il lancio dopo uno spostamento della cartella. L'anteprima personale ha una procedura di avvio riproducibile. La validazione su altri set indipendenti rimane aperta. [Procedura di installazione](../../README.md)

## 0.4.1

27 novembre 2026. Rilascio locale sul branch codex/robochess-0.4.1 dalla baseline v0.4.0.

- **Completato** — V41-01–05. Flusso video con selezione dei backend, calibrazione guidata, profili, scacchiera osservata, modalità libera e partita assistita con replica manuale Stockfish.
- **Ultimo stato verificato** — 215 test in Python 3.12.16 e 3.13.3. Tre partite concluse su immagini sintetiche, 92 semimosse, 6.080/6.080 caselle corrette per occupazione e colore. Su flusso Full HD sintetico 29,76 FPS di acquisizione e 10,66 analisi/s. Wheel e sorgente in dist, prova Windows nativa dalla wheel.
- **In attesa di collaudo** — V41-06 su webcam e pezzi dell'utilizzatore. M11–M13 restano in attesa del robot e della supervisione. I dati sintetici non misurano l'accuratezza sul set reale.
- **Segnalazione dell’Anteprima 3** — V42-01, arrocco robotico e8c8 e discesa su d8. Il ciclo assistito supera la verifica indipendente della stessa mossa.
- **Ripresa** — Seguire LIVE_CAMERA_SETUP.md per la prova con webcam. Per la 0.4.2 acquisire FEN, profilo e stato del braccio della segnalazione e riprodurla prima di modificare la ricerca.

## 0.4.0

27 novembre 2026. Branch di sviluppo locale `codex/robochess-0.4`. V4-01–06 completate in simulazione. Camera virtuale, calibrazione orientata, vassoi, procedura autonoma, GUI e dossier di acquisto verificati. Riepilogo nelle prove ottiche e nell'archivio delle evidenze.

- **Ultimo stato verificato** — 196 test in Python 3.12 e 3.13. Quattro partite autonome concluse contro Stockfish e una sospesa prima di una promozione impossibile. 32 pezzi originali conservati. Dataset con 330 immagini e metriche su 110 casi di test sintetici.
- **Limiti aperti** — Portata e recupero di tutti i siti, geometria effettiva della pinza, identificazione ottica sul legno reale, webcam e visibilità del banco durante il moto. La proiezione da 800 mm inquadra i vassoi dei profili prioritari.
- **Bloccato** — M11–M13 e V5-01 in attesa dell'acquisto, dei dati fisici e di autorizzazione. Nessun dispositivo usato in sviluppo.
- **Ripresa** — Leggere TASKS.md, VISION_TEST_REPORT.md e PURCHASE_RECOMMENDATION.md. Per 0.5.0 iniziare dalla metrologia e dalla telemetria supervisionata secondo HARDWARE_SETUP.md.

## 0.3.0

26 novembre 2026, Windows. Milestone corrente V3-06 con rilascio locale in simulazione. Il tag `v0.2.0` resta disponibile come riferimento riprodotto.

- **Completato** — V3-01–V3-06. Inventario di 32 identità, archivi con profilo, promozioni da cattura, due vassoi condivisi, gioco digitale, percorsi alternativi, editor numerico e due viste 3D sincronizzate.
- **Test** — 176 su entrambe le versioni di Python. Quattro partite Stockfish complete con banco virtuale, scenario finale tra motori e una partita completa tra motori in digitale. Le promozioni impossibili restano bloccate prima dell'avvio. Due partite fra motori da posizione iniziale si sono arrestate su traiettorie non eseguibili.
- **Verifica di copertura** — 18 campagne, 15 affollate e tre con tavola libera. Migliore copertura nello stress test 36/64 con 35 mm. La Dal Negro B ottiene 12/64 in montaggio di partenza. Il traguardo 64/64 e l'accesso a tutti i vassoi sono ancora aperti.
- **Bloccato** — M11–M13. Braccio e banco non disponibili. Calibrazione, precisione, arresto fisico, visione sul banco e partita autonoma richiedono acquisto, autorizzazione e supervisione.
- **Ripresa** — Leggere AGENTS.md, TASKS.md e HARDWARE_COMPATIBILITY.md. Per 0.4.0 partire da V4-01. Quando disponibile un banco autorizzato, eseguire M11-01 e registrare i dati fisici prima di qualsiasi partita reale.
- **Stato verificato** — Rapporti e dati grezzi in TEST_REPORT.md, HARDWARE_COMPATIBILITY.md e `reports/robochess-030.json.gz`. La distribuzione Windows si trova nella cartella `dist`.

## 0.2.0

Software verificato in simulazione: viewport interattivo, controlli, progetto hardware, campagna sulle misure richieste, GUI in otto sezioni, Stockfish, gioco completo, OpenCV e rapporti. Baseline `v0.1.0` conservata, 156 test superati per Python 3.12 e 3.13. Nessuna attività software 0.2.0 aperta. Vedere TEST_REPORT.md per i riscontri e HARDWARE_COMPATIBILITY.md per l'acquisto.

M11–M13 bloccate finché il braccio e il banco autorizzato non sono disponibili. La proposta software per 0.3.0 dà priorità alla ripianificazione su più rami e ai vassoi. Conservare simulazione predefinita e collaudo separato. [Procedura](../robotica/HARDWARE_SETUP.md)

## 0.1.0

25 novembre 2026. M0–M10 e M14 completate e verificate in simulazione. RoboChess AI 0.1.0 si avvia con Python 3.12 o 3.13 e Stockfish 19 locale.

- **Completato** — Regole e ripristino, GUI italiana, visione su foto e video, riconoscimento continuativo delle mosse, simulatore 3D, cinematica inversa, traiettorie, collisioni, arresto, recupero, driver USB e Wi-Fi su trasporti simulati e banco offline per pose insegnate. Configurazione locale dei quattro profili Codex verificata nel catalogo.
- **In corso** — Nessuna attività software con criterio di accettazione aperto.
- **Bloccato** — M11, M12 e M13. Il braccio deve essere acquistato. Calibrazione fisica, verifica della precisione, arresto e partita sul banco richiedono autorizzazione e supervisione.
- **Ultimo stato verificato** — 130 test su Python 3.12.16 e 3.13.3. Partite complete contro Stockfish con scenario articolato e inventario ripristinato. Artefatti wheel e archivio sorgente in `dist`. Dettagli in TEST_REPORT.md.
- **Limiti noti** — Collisioni articolari campionate con ingombri approssimati. La visione stima occupazione e colore. Il montaggio virtuale è configurabile e una modifica può rendere alcune pose irraggiungibili. I dati fisici devono essere raccolti al banco.
- **Ripresa** — Leggere TASKS.md e HARDWARE.md. Quando sono disponibili il braccio e l'autorizzazione, partire da M11-01. Effettuare prima la verifica della telemetria e registrare posa del banco, dimensioni dei pezzi e calibrazione ottica.
