# Stato del progetto

## 0.4.1

27 novembre 2026. Rilascio locale sul branch codex/robochess-0.4.1 dalla baseline v0.4.0.

- **Completato** — V41-01–05. Flusso video con selezione dei backend, calibrazione guidata, profili, scacchiera osservata, modalità libera e partita assistita con replica manuale Stockfish.
- **Ultimo stato verificato** — 215 test in Python 3.12.16 e 3.13.3. Tre partite concluse su immagini sintetiche, 92 semimosse, 6.080/6.080 caselle corrette per occupazione e colore. Su flusso Full HD sintetico 29,76 FPS di acquisizione e 10,66 analisi/s. Wheel e sorgente in dist, prova Windows nativa dalla wheel.
- **In attesa di collaudo** — V41-06 su webcam e pezzi dell'utilizzatore. M11–M13 restano in attesa del robot e della supervisione. I dati sintetici non misurano l'accuratezza sul set reale.
- **Problema aperto** — V42-01, arrocco robotico e8c8 e discesa su d8. Il ciclo assistito supera la verifica indipendente della stessa mossa.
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

M11–M13 bloccate finché il braccio e il banco autorizzato non sono disponibili. La proposta software per 0.3.0 dà priorità alla ripianificazione su più rami e ai vassoi. Conservare simulazione predefinita e collaudo separato. [Procedura](HARDWARE_SETUP.md)

## 0.1.0

25 novembre 2026. M0–M10 e M14 completate e verificate in simulazione. RoboChess AI 0.1.0 si avvia con Python 3.12 o 3.13 e Stockfish 19 locale.

- **Completato** — Regole e ripristino, GUI italiana, visione su foto e video, riconoscimento continuativo delle mosse, simulatore 3D, cinematica inversa, traiettorie, collisioni, arresto, recupero, driver USB e Wi-Fi su trasporti simulati e banco offline per pose insegnate. Configurazione locale dei quattro profili Codex verificata nel catalogo.
- **In corso** — Nessuna attività software con criterio di accettazione aperto.
- **Bloccato** — M11, M12 e M13. Il braccio deve essere acquistato. Calibrazione fisica, verifica della precisione, arresto e partita sul banco richiedono autorizzazione e supervisione.
- **Ultimo stato verificato** — 130 test su Python 3.12.16 e 3.13.3. Partite complete contro Stockfish con scenario articolato e inventario ripristinato. Artefatti wheel e archivio sorgente in `dist`. Dettagli in TEST_REPORT.md.
- **Limiti noti** — Collisioni articolari campionate con ingombri approssimati. La visione stima occupazione e colore. Il montaggio virtuale è configurabile e una modifica può rendere alcune pose irraggiungibili. I dati fisici devono essere raccolti al banco.
- **Ripresa** — Leggere TASKS.md e HARDWARE.md. Quando sono disponibili il braccio e l'autorizzazione, partire da M11-01. Effettuare prima la verifica della telemetria e registrare posa del banco, dimensioni dei pezzi e calibrazione ottica.
