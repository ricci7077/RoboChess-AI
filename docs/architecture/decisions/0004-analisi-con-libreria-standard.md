# ADR 0004 · Analisi statica e misure con la libreria standard

- **Stato:** accettata, 10 dicembre 2026 (TASK-006).
- **Contesto:** l'audit richiede inventario dei moduli, cicli di importazione, codice inutilizzato e misure di
  tempo e memoria. Strumenti come ruff, vulture o pip-audit non sono installati e le regole del progetto
  escludono installazioni non necessarie.
- **Decisione:** `scripts/code_audit.py` usa `ast` per moduli, importazioni (anche pigre e solo di tipo),
  complessità e riferimenti; `scripts/perf_baseline.py` usa `perf_counter`, `process_time`, `tracemalloc` e
  `GetProcessMemoryInfo` in processi separati; `scripts/plan_fingerprint.py` confronta le traiettorie.
- **Conseguenze:** le misure sono riproducibili senza rete; l'analisi delle vulnerabilità note delle
  dipendenze resta non eseguita e va indicata come tale.
