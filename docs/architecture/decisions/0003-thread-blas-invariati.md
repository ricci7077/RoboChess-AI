# ADR 0003 · Numero di thread BLAS invariato in attesa di decisione

- **Stato:** proposta, 10 dicembre 2026 (BUG-017).
- **Contesto:** NumPy usa OpenBLAS con un thread per core logico. Sul PC di sviluppo (24 thread logici)
  l'importazione di NumPy impegna circa 740 MiB di memoria privata in più rispetto a un thread solo, e il
  rapporto strutturale Overhead richiede 1,35–2,43 s invece di 0,36–0,37 s. Le matrici del progetto sono
  piccole: il parallelismo non porta benefici.
- **Problema:** con un numero di thread diverso il rapporto strutturale cambia nelle ultime cifre, nel segno
  di alcuni autovettori e nella scelta tra membri simmetrici. Oggi quindi dipende già dal numero di core del PC.
- **Proposta:** impostare `OPENBLAS_NUM_THREADS=1` all'avvio, se non già definito, e rigenerare con questa
  impostazione i rapporti strutturali di riferimento, documentando la differenza.
- **Decisione rinviata:** l'audit non cambia risultati robotici registrati senza l'approvazione dell'utilizzatore.
