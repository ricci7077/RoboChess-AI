# Rapporto prove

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
