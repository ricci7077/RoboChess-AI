# Limiti residui dell'audit

Cosa l'audit TASK-006 non ha potuto verificare o misurare, e perché. Il debito tecnico individuato è in
[TECHNICAL_DEBT.md](TECHNICAL_DEBT.md); i limiti d'uso dell'applicazione in
[KNOWN_LIMITATIONS.md](../guide/KNOWN_LIMITATIONS.md).

## Non misurato

| Area | Motivo |
|---|---|
| Stockfish (tempo di risposta, CPU, chiusura del processo) | Eseguibile assente in `.local/stockfish`; la partita misurata usa una sequenza fissa di risposte. |
| Inferenza ChessQ Lite V6 e altri modelli ONNX | Pesi assenti in `.local/model-evaluation`; nessun download senza richiesta. |
| Caricamento ed esportazione CAD | CadQuery non installato nel `.venv`. |
| Webcam, microfono, voce Piper/Vosk dal vivo | Dispositivi esclusi dalle verifiche automatiche; voce Piper disattivata nelle misure (`ROBOCHESS_PIPER_DIR` vuota). |
| Gioco online reale | Nessun account personale e nessuna partita reale nelle verifiche automatiche; coperto dal provider mock dei test. |
| Robot reale e seriale | Esclusi per regola: nessun movimento e nessun collegamento. |
| Avvio a freddo dopo il riavvio del sistema | Le misure partono da processi nuovi ma con file già nella cache del sistema operativo. |

## Non verificato

- Equivalenza delle traiettorie oltre gli 8 casi sentinella: le riformulazioni sono esatte per costruzione e
  coperte da test di confronto casuali, ma non è stata rieseguita una campagna completa (vietato rieseguire
  campagne di più ore senza richiesta).
- Comportamento con un numero diverso di core: le misure valgono per il PC di sviluppo (24 thread logici).
  Il rapporto strutturale dipende dal numero di thread BLAS (BUG-017).
- Vulnerabilità note delle dipendenze: `pip-audit` non disponibile.

## Decisioni lasciate all'utilizzatore

- Numero di thread NumPy/OpenBLAS e rigenerazione dei rapporti strutturali (BUG-017,
  [ADR 0003](../architecture/decisions/0003-thread-blas-invariati.md)).
- Reinstallazione modificabile del pacchetto nel `.venv` (`pip install -e ".[dev]"`).
- Separazione del telaio statico Hybrid dal disegno per fotogramma, che cambierebbe i pixel della vista 3D.
