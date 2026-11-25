# RoboChess AI 0.3.0

Robotics & Chess Control Center per Windows. La postazione desktop in italiano integra Stockfish, visione, calibrazione, configurazione hardware e simulazione articolata del RoArm-M3-S. La simulazione fisica usa i 32 pezzi originali e due vassoi condivisi. Se manca il pezzo per una promozione, si può continuare in modalità digitale.

Aprire **Avvia RoboChess.cmd** oppure eseguire dalla cartella del progetto:

```powershell
.\.venv\Scripts\python -m robochess
```

Python e Stockfish 19 sono già disponibili nella copia locale. Per una nuova installazione Windows x64:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install ".[dev]"
.\scripts\stockfish.ps1
.\.venv\Scripts\python -m robochess
```

Python 3.13 è supportato. Lo script scarica Stockfish ufficiale e convalida SHA-256. Un eseguibile esistente si può selezionare in Impostazioni oppure indicare con `ROBOCHESS_STOCKFISH`. La partita ordinaria funziona offline.

| Attività | Dove |
|---|---|
| Avvio, PGN, orologio, modalità, controllo 3D e visione | [Guida utente](USER_GUIDE.md) |
| Mappa di raggiungibilità e acquisto | [Rapporto di compatibilità](HARDWARE_COMPATIBILITY.md) |
| Calibrazione futura e sicurezza | [Procedura del banco fisico](HARDWARE_SETUP.md) |
| Criteri, risultati e ripresa | [Rapporto prove](TEST_REPORT.md) · [Limitazioni](KNOWN_LIMITATIONS.md) · [Progresso](PROGRESS.md) |

## Verifiche e distribuzione

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m scripts.verify_game --nodes 12000 --seed 1 --report .local/esito.json --save .local/prova.json
.\.venv\Scripts\python scripts/vision_samples.py
.\.venv\Scripts\python -m scripts.hardware_survey --out .local/compatibilita
.\.venv\Scripts\python -m robochess.bench e2e4 --demo
.\.venv\Scripts\python -m build
```

Con i campioni di visione generati caricare `.local/campioni/profilo-ottico.json` e aprire `03-e2e4.png` o `e2e4.avi`. La campagna hardware produce JSON e Markdown. Wheel e sorgente si trovano in `dist`. Stockfish è distribuito separatamente. La GUI è in modalità simulazione. M11–M13 richiedono hardware, misure e autorizzazione.
