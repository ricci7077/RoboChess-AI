# RoboChess AI

Postazione desktop italiana per giocare contro Stockfish con scacchiera, webcam e braccio simulati. Il Bianco appartiene al giocatore. Il Nero pianifica la mossa con il modello articolato 3D del RoArm-M3-S, sposta i pezzi nella scena e registra la mossa dopo aver controllato presa, deposito e posizione finale.

## Avvio su questo computer

Aprire **Avvia RoboChess.cmd** dalla cartella del progetto, oppure eseguire in PowerShell:

```powershell
.\.venv\Scripts\python -m robochess
```

L'ambiente virtuale e Stockfish 19 sono già disponibili in questa copia locale. La partita ordinaria funziona offline. Il pulsante **Arresta** e il tasto **Esc** interrompono il ciclo simulato.

## Installazione da una nuova copia su Windows

Usare Python 3.12 o 3.13 a 64 bit. Su Windows x64 lo script scarica l'archivio ufficiale di Stockfish 19, controlla SHA-256 e lo estrae dentro `.local`. Le dipendenze iniziali richiedono Internet.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install ".[dev]"
.\scripts\stockfish.ps1
.\.venv\Scripts\python -m robochess
```

Con Python 3.13 usare `py -3.13`. Si può anche selezionare un binario già disponibile in **Banco robot → Seleziona eseguibile**, impostare `ROBOCHESS_STOCKFISH` oppure rendere `stockfish` reperibile nel PATH. Il pacchetto Python installa anche il comando `robochess`. Per la sola applicazione basta `pip install .` nell'ambiente virtuale. [Distribuzione ufficiale del motore](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19)

## Giocare e riprendere

1. In **Partita** cliccare un pezzo bianco e una destinazione evidenziata oppure inserire `e2e4`. Nelle promozioni scegliere il pezzo. In alternativa usare un'immagine o un flusso nella scheda **Visione**.
2. Stockfish calcola in background. Seguire la salita, la presa, il trasferimento e il rilascio nella vista del banco. I valori XYZ sono in millimetri. Catture e promozioni impiegano depositi esterni. In **Banco robot** si regolano durata dell'analisi e velocità di riproduzione e si può disattivare la risposta automatica.
3. Usare **Salva** tra due movimenti. **Apri** ricostruisce posizione, cronologia, catture e riserve. Se il turno ripristinato spetta al Nero, premere **Risposta di Stockfish**. **Reclama patta** gestisce ripetizione e cinquanta mosse, anche tramite una mossa dichiarata.
4. Dopo un arresto aprire **Banco robot → Ripristina posizione confermata**. Il ripristino ricostruisce esclusivamente la scena virtuale. Un calcolo interrotto o un pezzo rimasto in pinza richiedono una nuova richiesta di risposta.

## Calibrazione e controllo manuale

**Calibra tre centri** acquisisce le coordinate dei centri a1, h1 e a8 nel riferimento virtuale. Il modello controlla scala e ortogonalità e ricava rotazione e pendenza del piano. **Esporta profilo robot** crea il JSON modificabile con spazio di lavoro, tavola, geometria dei sei pezzi, quota di presa, altezza di sicurezza, velocità, accelerazione, posizioni dei vassoi e origine del braccio. **Carica profilo robot** valida il profilo e la posa iniziale prima dell'applicazione. Ogni movimento manuale o automatico verifica raggiungibilità e collisioni con gli ingombri virtuali prima di essere eseguito. [Modello articolato](docs/SIMULAZIONE.md)

Il banco ottico permette di calibrare con due foto, selezionare quattro angoli manualmente e leggere immagini o video. Per provare con materiale sintetico:

```powershell
.\.venv\Scripts\python scripts/vision_samples.py
```

In **Visione** caricare `.local/campioni/profilo-ottico.json`, aprire `03-e2e4.png` e acquisire la posizione a partire da una nuova partita. Per usare `e2e4.avi`, attivare **Acquisisci automaticamente le mosse del Bianco** e aprire il video. Il modulo valuta occupazione e colore. Il tipo del pezzo deriva dalla storia legale. La promozione richiede la scelta dell'operatore. L'apertura della webcam fisica richiede il consenso dedicato. [Guida alla visione](docs/VISION.md)

## Verifiche e distribuzione

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python scripts/verify_game.py --save .local/prova.json
.\.venv\Scripts\python -m robochess.bench e2e4 --demo
.\.venv\Scripts\python -m build
```

Il secondo comando gioca dalla posizione iniziale fino all'esito e verifica l'inventario dopo il ripristino. Il terzo riproduce una sequenza articolare sintetica. La wheel installa l'applicazione e l'archivio sorgente include manuali, script e test. Stockfish è una dipendenza esterna distribuita separatamente.

## Stato del banco reale

La GUI comanda il simulatore. USB e Wi-Fi dispongono di adattatori verificati su trasporti di prova. La messa in servizio richiede l'insegnamento delle pose, la misura degli ingombri fisici, la taratura ottica sulla tavola reale e la verifica di precisione e arresto. [Procedura hardware](HARDWARE.md) · [Protocollo e banco articolare](docs/PROTOCOLLO.md)

Per proseguire lo sviluppo leggere [istruzioni permanenti](AGENTS.md), [ultimo stato](PROGRESS.md), [attività](TASKS.md) e [rapporto prove](TEST_REPORT.md).
