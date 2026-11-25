# Stato del progetto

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
