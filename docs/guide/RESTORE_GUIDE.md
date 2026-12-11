# Ripristino sviluppo su Windows x64

Questa procedura ripristina RoboChess AI 0.4.7.post1 e i dati già elaborati. Usa il ramo codex/hybrid. Il [manifesto risorse](../../RESOURCE_MANIFEST.json), il [manifesto degli artefatti](../../scripts/portable_windows.lock.json) e il [lock di sviluppo](../../requirements-windows-dev.lock.json) fissano Python 3.13.18, versioni, fonti, dimensioni e SHA256. Le attribuzioni dei pesi sono in [MODEL_SOURCES.md](../visione/MODEL_SOURCES.md). Servono Git, PowerShell, spazio per il checkout e connessione alle fonti. Alcune dipendenze native richiedono il runtime Visual C++ x64 di Microsoft.

    git clone --branch codex/hybrid https://github.com/ricci7077/RoboChess-AI.git
    Set-Location RoboChess-AI
    & '.\Ripristina RoboChess.ps1' -Backup 'E:\RoboChess\RoboChess-originali.zip' -Cad
    & '.\Verifica RoboChess.ps1' -Backup 'E:\RoboChess\RoboChess-originali.zip' -Smoke
    & '.\Avvia RoboChess.cmd'

Il parametro **Backup** è facoltativo per l’avvio e serve per gli originali locali. **Cad** aggiunge le dipendenze per gli export e la lettura del CAD. Il ripristino usa un Python 3.13.18 già disponibile o scarica la distribuzione verificata in .local. Crea .venv se manca e installa le dipendenze di sviluppo, Stockfish 19, i modelli di visione e Vosk Small italiano ai percorsi previsti. **Offline** riusa gli artefatti completati di un precedente ripristino. **AssetCache** può indicare anche una cartella con gli artefatti ai nomi del manifesto. Il ripristino controlla il commit di origine del backup e si ferma davanti a un originale preesistente con contenuto diverso.

Lo ZIP degli originali contiene un manifesto con destinazioni e payload deduplicati. Ripristinalo con lo script, che ricostruisce anche i diversi percorsi con lo stesso contenuto. Conserva sul supporto esterno lo ZIP, il suo file .sha256 e l’inventario .inventory.json. L’inventario è locale e contiene anche i nomi da rivedere. Per verificare una copia usa **Get-FileHash -Algorithm SHA256** e confronta il digest col file .sha256. Conserva lo ZIP storico di migrazione finché i dati in revisione sono stati classificati.

## Profili, dispositivi e account

I quattro profili robotici bonificati del backup precedente sono in .local/restauro/settings.portabili.json. Esamina le impostazioni e importale solo in una nuova installazione. Un profilo Teach o una calibrazione ricaricati devono corrispondere al montaggio attivo e alla sua geometria. Le credenziali si riconfigurano nella lobby Online tramite il portachiavi locale. Scegli e calibra la webcam da Visione AI e indica il microfono in Assistente vocale. Usa il simulatore come modalità predefinita. Il controllo automatico usa Qt e Stockfish senza dispositivi o campagne. [Lichess e Fair Play](../common/ONLINE_MULTIPLAYER.md) · [Webcam](../visione/LIVE_CAMERA_SETUP.md) · [Voce](../common/ITALIAN_VOICE_ASSISTANT.md)

## Archivio delle partite

Dalla 0.4.8 le partite, i profili e le statistiche sono in `.local/archive/robochess-archive.sqlite3`, con i backup
in `.local/archive/backups/`. Il backup degli originali li classifica come dati personali e non li include. Per
portare l'archivio su un nuovo PC usa **Archivio › Importa partite › Esporta copia…** e, dopo il ripristino del
progetto, **Ripristina…** dalla stessa sezione. [Backup dell'archivio](../archivio/DATABASE_BACKUP.md)

## Riprendere lo sviluppo

Dopo il ripristino scegli il prossimo lavoro dal [registro di progetto](../registro/README.md).

Apri il checkout nella nuova chat Codex e indica ramo, commit e cartella del backup. Parti dalla [ripresa dello sviluppo](../progetto/PROJECT_HANDOVER.md#ripresa-dello-sviluppo), dal resto di [PROJECT_HANDOVER.md](../progetto/PROJECT_HANDOVER.md) e dall’[indice campagne](../common/CAMPAIGN_INDEX.md). La ripresa automatica richiede la stessa impronta del checkpoint. Se impronta o dati sorgente differiscono, consulta i risultati esistenti e mantieni separato ogni eventuale nuovo studio autorizzato.

## Creare il backup locale

    & '.\Crea Backup RoboChess.ps1' -Destinazione '.local\backup-smart-hybrid\RoboChess-originali.zip' -ArchivioMigrazione 'E:\Storico\RoboChess-dati-locali.zip' -BackupPrecedente 'E:\Storico\RoboChess-AI-risorse-locali.zip'

Le sorgenti storiche sono facoltative. Il backup inventaria la copia corrente e le famiglie storiche riconosciute, confronta i contenuti con Git e conserva una sola copia per hash. Le versioni storiche diverse restano sotto .local/history/. Le cartelle di download e gli ambienti rigenerabili sono esclusi. Le foto, le partite private, le impostazioni grezze e i candidati con possibili segreti restano fuori. Consulta l’inventario per le risorse con provenienza da verificare. Lo script lascia disponibili i vecchi archivi e richiede un nome nuovo per ogni backup.

| Classe | Destinazione o trattamento |
|---|---|
| A | Sorgenti e originali pubblicabili in Git. I duplicati locali sono riconosciuti per contenuto |
| B | Dati originali selezionati, versioni storiche, pesi locali sperimentali e profili bonificati nel backup |
| C | Artefatti esterni da riscaricare ai riferimenti del manifesto e dati pubblici di valutazione alle fonti di DATASET.md |
| D | Runtime installato, ambienti di sviluppo e cache di compilazione rigenerabili con gli artefatti fissati |
| E | Copie, archivi precedenti, prove temporanee e cache sostituibili |
| F | Materiale riservato o con provenienza da verificare. Continua a custodirlo separatamente e consulta l’inventario locale |
