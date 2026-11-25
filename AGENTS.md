# Lavorare su RoboChess AI

Leggere prima PROGRESS.md e TASKS.md, poi ARCHITECTURE.md, PLANS.md e HARDWARE.md. Riprendere dalla prima attività disponibile rispettando le dipendenze. Per ciascuna attività fissare piano e accettazione, implementare, aggiungere test, correggere gli errori, eseguire la regressione e revisionare. Aggiornare registri, risultati e commit locali verificabili. Conservare i test che rivelano problemi.

Per il centro 0.2.0 usare `v0.1.0` come riferimento. Rieseguire `scripts/hardware_survey.py` e aggiornare la tabella del rapporto se cambiano cinematica, ingombri, profili della campagna o criteri di classificazione. Le pose statiche e le sequenze complete hanno evidenze distinte.

Applicare MODEL_POLICY.md prima di ogni attività. Preferire lavoro diretto e letture mirate. Se serve delega, tenere un solo sottoagente attivo. Astra richiede consenso esplicito. Nessuna API a pagamento o acquisto di crediti.

Simulazione predefinita e funzionamento ordinario locale. Nomi del codice in inglese, interfaccia, manuale e registri in italiano. Preferire Python 3.12+, PySide6, python-chess, Stockfish UCI, OpenCV, NumPy, PySerial e pytest. Parametri meccanici e calibrazioni configurabili. Proteggere le partite e la cronologia durante errori e ripristino. Distinguere misure reali, esempi sintetici e dati del produttore.

Richiedere autorizzazione esplicita prima di accesso a dispositivi fisici, movimenti, firmware, installazioni di sistema, operazioni distruttive, modifiche esterne al progetto, pubblicazione, dati personali o servizi a pagamento. Nessun movimento fisico automatico in sviluppo. Non disattivare protezioni. I test devono funzionare offline senza dispositivi. Lasciare documentato ogni impedimento, continuando con le attività indipendenti. Prima di dichiarare valida una funzione fisica richiedere il relativo verbale di collaudo supervisionato.

Per la 0.3.0 usare il tag `v0.2.0` come riferimento. La simulazione fisica usa i 32 originali con identità immutabili. Le promozioni recuperano un eventuale pezzo catturato del colore e tipo richiesti. Conservare la modalità digitale per le promozioni che richiedono pezzi supplementari. Aggiornare il rapporto di acquisto con la campagna effettivamente eseguita, distinguendo le verifiche statiche, le sequenze complete e le due direzioni nei depositi.
