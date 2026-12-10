# Debito tecnico

Audit TASK-006, 10 dicembre 2026. Elementi individuati e **non** corretti in questa attività, con il motivo.
Priorità: **Alta** blocca un flusso o un risultato, **Media** pesa su prestazioni o manutenzione,
**Bassa** è un miglioramento.

| Area | Elemento | Evidenza | Priorità | Perché non ora |
|---|---|---|---|---|
| Robotica | Rapporto strutturale dipendente dal numero di thread BLAS (BUG-017) | 1842/4028 valori diversi tra 1 e 24 thread; con 1 thread 0,37 s invece di 1,35–2,43 s e 740 MiB in meno impegnati | Media | Cambia risultati strutturali registrati: serve una decisione ([ADR 0003](../architecture/decisions/0003-thread-blas-invariati.md)). |
| Robotica | Ricerca della cattura Hybrid lenta | 18–30 s per `e4d5`; 888 000 chiamate a `collides`, di cui una parte sul telaio di 108 scatole | Media | Un indice spaziale o una ricerca diversa cambierebbero l'ordine dei candidati e vanno validati con una campagna ([ADR 0001](../architecture/decisions/0001-ottimizzazioni-con-impronte-identiche.md)). |
| Interfaccia | Banco 3D ridisegnato a ogni passo del movimento | Durante una mossa Desktop il disegno occupa ancora circa 43 ms per fotogramma dopo l'audit (prima circa 74 ms nelle stesse condizioni), con un timer da 25 ms e CPU vicina al 100 % di un core; Hybrid ridisegna 20 000 facce del telaio a ogni fotogramma (circa 107 ms dopo l'audit) | Media | Separare il telaio statico dagli elementi mobili cambia l'ordine di disegno per profondità e quindi i pixel; serve una verifica visiva dedicata. |
| Interfaccia | `MainWindow` in un unico file di 3 111 righe; `refresh()` con complessità 62 | `scripts/code_audit.py` | Media | Un refactoring ampio senza nuove funzioni non è giustificato dai tempi misurati (`refresh` mediana 2–4 ms secondo lo stato della macchina). |
| Robotica | `session.resolve_move` (complessità 80) e `geometry.MotionProfile.__post_init__` (78) | `scripts/code_audit.py` | Bassa | Ordine dei tentativi e convalide sono parte dei risultati robotici; restano documentati. |
| Portabilità | Percorsi `.local/...` relativi alla cartella corrente (preferenze, Stockfish, modelli, voci) | `gui.main`, `engine.BUNDLED_STOCKFISH`, `vision_panel`, `voice_*` | Media | Il lanciatore e i comandi documentati partono dalla radice; un cambio dei percorsi tocca backup e ripristino. |
| Portabilità | Nel `.venv` di questo PC è installata una copia non modificabile di `robochess` più vecchia del sorgente | 21 file diversi da `robochess/`; avviando da un'altra cartella si eseguirebbe la copia vecchia | Media | Reinstallare (`pip install -e ".[dev]"`) modifica l'ambiente: va fatto dall'utilizzatore. |
| Dipendenze | `python-chess` 1.11.2 usa `asyncio.DefaultEventLoopPolicy`, deprecato in Python 3.14 e rimosso in 3.16 | Avviso nella suite di test | Bassa | Richiede un aggiornamento della libreria quando disponibile. |
| Codice | `reachability.rank_mounts` senza chiamanti dalla semplificazione 0.4.2 | `scripts/code_audit.py` | Bassa | Strumento di valutazione dei montaggi, conservato per le campagne. |
| Codice | Cicli di importazione solo nelle annotazioni (`geometry ↔ robotics.hybrid`, `live_vision ↔ neural_vision ↔ optics`) | `scripts/code_audit.py` | Bassa | Nessun effetto a tempo di esecuzione. |
| Sicurezza | Nessuna analisi delle vulnerabilità note delle dipendenze | `pip-audit` non installato | Bassa | Nessuna installazione non necessaria. |
| Esistenti | BUG-013 (3MF e zlib-ng), BUG-014 (attesa dell'emulatore nel thread grafico) | [Registro](../registro/README.md) | Bassa | Richiedono decisioni di progetto già annotate. |
