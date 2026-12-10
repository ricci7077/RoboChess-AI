# ADR 0001 · Ottimizzare la pianificazione solo con traiettorie identiche

- **Stato:** accettata, 10 dicembre 2026 (TASK-006).
- **Contesto:** la ricerca delle traiettorie è il principale consumo di CPU (fino a 55 s per una cattura
  Overhead stampato). Le traiettorie, gli esiti e i rifiuti sono risultati robotici che alimentano rapporti
  e campagne: un cambiamento anche minimo nelle decisioni del controllo collisioni li renderebbe non confrontabili.
- **Decisione:** un'ottimizzazione di `articulated`, `kinematics`, `motion` o `robotics/*` è ammessa solo se
  `scripts/plan_fingerprint.py` produce impronte SHA-256 identiche a quelle del codice di riferimento per tutti
  i casi sentinella delle quattro configurazioni. Sono esclusi cache con chiavi parziali, tolleranze diverse,
  geometrie semplificate e limiti articolari modificati. Ogni ottimizzazione ha un test di equivalenza con
  l'implementazione precedente (`tests/test_planning_equivalence.py`).
- **Conseguenze:** restano possibili solo riformulazioni esatte (stesse operazioni in virgola mobile, stesso
  insieme di candidati). Interventi più ampi (indici spaziali, ricerca diversa) richiedono una nuova campagna e
  una decisione esplicita.
