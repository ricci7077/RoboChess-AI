# Rapporto prove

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
