# Benchmark dell'analisi completa

Misure reali dell'11 dicembre 2026 con `python -m scripts.analysis_benchmark` (risultati grezzi in
`.local/audit/analysis_benchmark.json`, non versionati). Archivio temporaneo con sole partite sintetiche; nessun
dato personale.

**Macchina.** Windows 11 Pro (build 26300), Intel 64 Family 6 Model 183 (24 processori logici), Python 3.14.8,
Stockfish 19 (`stockfish-windows-x86-64-universal.exe`, SHA-256 `45bc8e49…bcd0`).

**Partite.** Corta (30 semimosse), media (80), lunga (160): mosse casuali legali con preferenza per le catture,
quindi posizioni spesso sbilanciate e più rapide da valutare. Equilibrata (80 semimosse): Stockfish contro sé
stesso a profondità 8 scegliendo fra le mosse entro 40 cp, più vicina a una partita reale. Ogni partita ha
semimosse + 1 posizioni da valutare. Ogni misura è un'analisi completa da zero («Nuova analisi»).

## Tempi per profilo

| Partita | Posizioni | Rapida | Standard | Approfondita |
|---|---|---|---|---|
| Corta | 31 | 1,3 s | 25,9 s | 82,2 s |
| Media | 81 | 2,1 s | 45,3 s | 121,9 s |
| Lunga | 161 | 5,2 s | 57,9 s | 154,3 s |
| **Equilibrata** | 81 | **11,8 s** (0,15 s/posizione) | **64,9 s** (0,80 s/posizione) | **195,8 s** (2,42 s/posizione) |

Per una partita reale di 40 mosse si può quindi attendere circa 10–15 s con Rapida, circa un minuto con Standard e
circa 3–4 minuti con Approfondita su questa macchina; su processori con meno core i profili Standard e
Approfondito usano meno thread e sono più lenti.

## Profondità e limiti raggiunti

| Partita | Profilo | Profondità min / mediana / max | Ricerche fermate dalla profondità | dal tempo |
|---|---|---|---|---|
| Corta | Rapida | 12 / 12 / 12 | 31 | 0 |
| Corta | Standard | 12 / 15 / 16 | 15 | 16 |
| Corta | Approfondita | 14 / 19 / 20 | 13 | 18 |
| Media | Rapida | 12 / 12 / 12 | 81 | 0 |
| Media | Standard | 13 / 16 / 16 | 64 | 17 |
| Media | Approfondita | 11 / 20 / 20 | 62 | 19 |
| Lunga | Rapida | 12 / 12 / 12 | 161 | 0 |
| Lunga | Standard | 13 / 16 / 16 | 138 | 23 |
| Lunga | Approfondita | 13 / 20 / 20 | 140 | 21 |
| Equilibrata | Rapida | 12 / 12 / 12 | 81 | 0 |
| Equilibrata | Standard | 13 / 16 / 16 | 55 | 26 |
| Equilibrata | Approfondita | 13 / 20 / 20 | 46 | 35 |

Nelle posizioni complesse il limite di tempo arriva prima della profondità richiesta: è il comportamento previsto
e viene registrato per ogni posizione. Con Rapida la profondità 12 è sempre raggiunta entro 0,25 s. Tutte le
ricerche superano la profondità minima affidabile (10): nessuna mossa è stata classificata «Analisi preliminare».

## Risorse

| Misura | Valore |
|---|---|
| CPU media del sistema durante l'analisi (24 processori logici; include Stockfish e gli altri processi) | Rapida 11,7–17,2 %, Standard 15,1–17,2 %, Approfondita 23,0–26,2 % |
| Picco di memoria del processo Python (servizio, archivio, metriche) | 79,8 MB |
| Memoria Hash di Stockfish | 64 / 128 / 256 MB secondo il profilo |
| Database dopo 12 analisi (1 029 valutazioni, 1 050 semimosse classificate) | 1,06 MB più 4,1 MB di WAL non ancora consolidato; circa 1 KB per posizione |

La CPU è misurata per tutto il sistema (`GetSystemTimes`): un thread su 24 processori vale circa il 4 %.

## Cache, caricamento, annullamento, ripresa

| Misura | Valore |
|---|---|
| Seconda richiesta della stessa analisi (partita lunga, Rapida) | «Già analizzata» in 0,10 s, nessuna ricerca |
| Caricamento del rapporto della partita lunga dal database (lettura, ricostruzione e metriche, nel thread dell'archivio) | mediana 93 ms, massimo 150 ms su 5 prove |
| Annullamento durante l'analisi (media, Rapida) | 1,0 ms dalla richiesta allo stato «Annullata»; 10 posizioni salvate restano |
| Ripresa dopo l'annullamento | completata in 0,48 s: le posizioni mancanti erano già nella cache compatibile, quindi 0 nuove ricerche |

La ripresa senza cache (chiusura imprevista a metà analisi) è verificata nelle prove
`test_unexpected_exit_leaves_a_resumable_partial_analysis` e `test_progressive_saves_resume_cache_and_completion`:
riprende dalla prima posizione non salvata.

## Reattività dell'interfaccia

Vedi [prove](ANALYSIS_TEST_REPORT.md#reattività-dellinterfaccia): la pagina non esegue ricerche né query nel
thread Qt; le misure del tempo di aggiornamento della pagina sono riportate lì.

## Ripetere le misure

```powershell
.\.venv\Scripts\python -m scripts.analysis_benchmark --output .local\audit\analysis_benchmark.json
.\.venv\Scripts\python -m scripts.analysis_benchmark --profiles quick   # solo il profilo Rapida
```
