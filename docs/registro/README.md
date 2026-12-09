# Registro di progetto

Qui si aggiornano i lavori in sospeso e i problemi di RoboChess AI. Le tabelle mostrano cosa richiede un intervento, cosa serve per procedere e come verificare il risultato. Il registro è in Markdown e le modifiche sono tracciate da Git.

## Lavori da fare

| ID | Ambito | Priorità | Stato | Prossimo passo e criterio di chiusura |
|---|---|---|---|---|
| V47-03 | VISION | Alta | Bloccato | Organizzare un collaudo amichevole avviato dall'utilizzatore. Registrare esito della conferma fisica, invio a Lichess e replica con la webcam e il set effettivi. Le prove simulate sono già disponibili. [Procedura](../common/ONLINE_MULTIPLAYER.md) · [Prove](../../TEST_REPORT.md) |
| OVERHEAD-002 | OVERHEAD | Alta | Da fare | Estendere la campagna virtuale a tutte le caselle e documentare la copertura e i casi non riusciti. La validazione fisica dipende dal collaudo al banco. [Rapporto](../overhead/OVERHEAD_HARDWARE_COMPATIBILITY.md) |
| M11-01 | ALL | Alta | Bloccato | Servono banco e autorizzazione al collaudo. Chiudere con le calibrazioni misurate e firmate. [Procedura](../../HARDWARE_SETUP.md) |
| M12-01 | ALL | Alta | Bloccato | Dipende da M11-01. Registrare precisione, arresto e collisioni nel collaudo supervisionato. [Procedura](../../HARDWARE_SETUP.md) |
| M13-01 | ALL | Alta | Bloccato | Dipende da M12-01. Registrare l'esito della partita fisica supervisionata. [Procedura](../../HARDWARE_SETUP.md) |

## Problemi aperti

| ID | Ambito | Priorità | Stato | Problema e prossimo passo |
|---|---|---|---|---|
| BUG-001 | OVERHEAD | Media | Confermato | [Timeout durante un trasferimento simulato di Overhead Hybrid](#bug-001--timeout-in-overhead-hybrid). Ripetere il caso e isolare la causa del timeout. |
| BUG-002 | CORE | Media | Da verificare | [Download Stockfish 19 interrotto su Windows](#bug-002--download-stockfish-19-interrotto). Riprovare su un'installazione pulita per distinguere una connessione interrotta da un problema di distribuzione. |
| BUG-003 | CORE | Bassa | Confermato | [Violazione di accesso alla chiusura di Python su Windows](#bug-003--violazione-di-accesso-alla-chiusura). Indagare la causa nella chiusura di Qt nativo. |

### BUG-001 · Timeout in Overhead Hybrid

- **Contesto:** campagna virtuale Hybrid P01 (HYBRID-002), otto casi con limite di 45 s per caso.
- **Osservato:** sette trasferimenti verificati e un timeout. Il caso senza esito resta bloccato; il timeout non dimostra che la traiettoria sia impossibile.
- **Atteso per chiudere:** riprodurre il caso e allegare una verifica che dimostri il trasferimento o il motivo del rifiuto, mantenendo i controlli del simulatore.
- **Evidenza:** [procedura e risultati della campagna](../../hardware/overhead/hybrid/INTEGRAZIONE.md).

### BUG-002 · Download Stockfish 19 interrotto

- **Contesto:** avvio dal codice di RoboChess AI 0.4.7.post1 su Windows, con l'ambiente Python preparato e Stockfish ancora assente.
- **Passi:** eseguire `scripts/stockfish.ps1` da una copia che non contiene già il motore.
- **Osservato:** la connessione si è interrotta durante il download. L'interfaccia si avvia; in questa prova il motore non è stato installato. La causa dell'interruzione è da verificare.
- **Atteso per chiudere:** ripetere su un ambiente pulito e registrare il download riuscito, la verifica SHA-256 e la risposta al comando UCI `isready`, oppure documentare un problema riproducibile con una segnalazione separata.
- **Riferimento:** [script di installazione e controllo dell'archivio](../../scripts/stockfish.ps1).

### BUG-003 · Violazione di accesso alla chiusura

- **Contesto:** Windows 11 x64, Python 3.13.18, PySide6 6.12.0, Qt nativo. Riprodotto anche sulla baseline isolata `c562429`.
- **Osservato:** le selezioni estese di pytest terminano con tutti i test superati e `pytest.main` restituisce 0, poi il processo si chiude con `0xC0000005`. L'esecuzione di acquisizione delle schermate chiude normalmente.
- **Atteso per chiudere:** isolare quale test o risorsa Qt lascia l'oggetto aperto alla chiusura e ottenere uscita 0 del processo, oppure documentare la causa nell'ambiente Qt.
- **Evidenza:** [Suite mirate Windows](../../TEST_REPORT.md).

## Come aggiornare il registro

1. Cerca una voce esistente prima di aggiungerne una. Riusa l'ID se proviene da [TASKS.md](../../TASKS.md). Per le voci nuove usa il prossimo numero libero `TASK-NNN` o `BUG-NNN`, senza riutilizzare ID già assegnati.
2. Scegli l'ambito (`CORE`, `VISION`, `DESKTOP`, `OVERHEAD`, `ALL`) e la priorità. **Alta** per un blocco del flusso principale o di una verifica necessaria, **Media** per un impatto circoscritto, **Bassa** per miglioramenti minori.
3. Usa **Da fare → In corso → Chiuso** per i lavori e **Da verificare → Confermato → In corso → Chiuso** per i problemi. Usa **Bloccato** quando manca un prerequisito e indica quale. Per un problema specifica versione o commit, profilo, passi, risultato atteso e osservato, distinguendo prove virtuali e fisiche. Tieni dati personali, token e log grezzi in locale.
4. Alla chiusura sposta la riga in **Chiusi** con l'esito e un link alla prova o al commit. Conserva l'ID. Se la voce si ripresenta, riaprila con la nuova evidenza.

Aggiorna lo stato operativo qui. [TASKS.md](../../TASKS.md) conserva i criteri e le tappe per versione, [PROGRESS.md](../../PROGRESS.md) riepiloga i risultati, [TEST_REPORT.md](../../TEST_REPORT.md) conserva le prove e [KNOWN_LIMITATIONS.md](../../KNOWN_LIMITATIONS.md) descrive i limiti d'uso.

## Chiusi

| ID | Voce | Esito ed evidenza |
|---|---|---|
| V42-01 | Arrocco lungo del Nero e8c8 con il profilo predefinito | Correzione verificata nella scena ricostruita in simulazione. [Rapporto di affidabilità](../../ROBOTICS_RELIABILITY_REPORT.md) |
