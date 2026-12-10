# Misure di riferimento

Codice originale `0.4.7.post1` (`790f0c4`, tag locale `baseline-audit-0.4.7.post1`), misurato in un worktree
separato il 10 dicembre 2026 con `scripts/perf_baseline.py`. Dati: [JSON interfaccia](data/perf_baseline_ui.json),
[JSON pianificazione](data/perf_baseline_planning.json), [CSV](data/performance_baseline.csv).

## Metodo

- Ogni scenario gira in un processo Python nuovo, con piattaforma Qt nativa `windows` e preferenze in una
  cartella temporanea. 5 ripetizioni (pianificazione 3); si riportano mediana, minimo e massimo.
- **Avvio:** tempi di importazione, costruzione e prima visualizzazione della finestra; memoria del processo
  (working set e memoria privata impegnata, da `GetProcessMemoryInfo`); CPU a riposo per 8 s su Panoramica,
  Partita con anteprima 3D e Simulatore 3D (`process_time` / tempo reale).
- **Partita locale:** tre mosse umane e tre risposte simulate a velocità ×4. Stockfish non è installato:
  la risposta del motore è sostituita da una sequenza fissa (`e7e5`, `b8c6`, `g8f6`), quindi si misurano
  pianificazione, animazione, interfaccia e disegno 3D, non il motore.
- **Pianificazione:** `resolve_move` per la risposta `e7e5` e la cattura `e4d5` nelle quattro configurazioni.
- **Persistenza:** 100 salvataggi e caricamenti di una partita di 44 semimosse.
- **Heap Python:** `tracemalloc` durante la costruzione della finestra (memoria Python, distinta da quella
  del processo, che include Qt, NumPy e OpenBLAS).
- Non misurati: motore Stockfish, inferenza ChessQ e modelli neurali (pesi assenti), caricamento CAD
  (CadQuery non installato), webcam, voce, gioco online reale.
- Queste misure non fissano i processi sui core P della CPU ibrida e alcune ripetizioni della pianificazione
  si sono sovrapposte a profilazioni parallele: servono come fotografia iniziale. Il confronto prima/dopo usa
  esecuzioni alternate sui core P ([PERFORMANCE_COMPARISON.md](PERFORMANCE_COMPARISON.md)).

## Risultati

| Gruppo | Metrica | Unità | Prima (mediana) | Intervallo | Esito |
|---|---|---|---|---|---|
| Avvio | Importazione dell'interfaccia | s | 0.488 | 0.435–0.77 (n=5) |  |
| Avvio | Costruzione della finestra | s | 0.54 | 0.418–0.544 (n=5) |  |
| Avvio | Prima visualizzazione | s | 0.0306 | 0.0159–0.0326 (n=5) |  |
| Chiusura | Chiusura della finestra | s | 0.025 | 0.0147–0.0304 (n=5) |  |
| Memoria | Working set a finestra pronta | MiB | 174 | 172–174 (n=5) |  |
| Memoria | Memoria privata impegnata a finestra pronta | MiB | 894 | 894–894 (n=5) |  |
| Memoria | Working set dopo 24 s di inattività | MiB | 187 | 173–188 (n=5) |  |
| CPU a riposo | Panoramica | % di un core | 1.36 | 0.391–2.15 (n=5) |  |
| CPU a riposo | Partita con anteprima 3D | % di un core | 0.782 | 0–1.95 (n=5) |  |
| CPU a riposo | Simulatore 3D | % di un core | 0.586 | 0.391–1.37 (n=5) |  |
| Partita locale | Ciclo del timer, mediana | ms | 2.17 | 2.15–2.17 (n=5) |  |
| Partita locale | Ciclo del timer, 95° percentile | ms | 4.26 | 4.17–4.31 (n=5) |  |
| Partita locale | refresh(), mediana | ms | 1.98 | 1.96–1.99 (n=5) |  |
| Partita locale | Disegno del banco 3D, mediana | ms | 29.9 | 29.7–30.1 (n=5) |  |
| Partita locale | Disegno del banco 3D, 95° percentile | ms | 31.5 | 31–31.7 (n=5) |  |
| Partita locale | Disegno del banco 3D, totale su 3 mosse | ms | 6721 | 6694–6773 (n=5) |  |
| Memoria | Working set dopo 3 mosse simulate | MiB | 191 | 191–192 (n=5) |  |
| Persistenza | Salvataggio partita di 44 semimosse | ms | 3.39 | 3.35–3.41 (n=5) |  |
| Persistenza | Caricamento partita di 44 semimosse | ms | 0.88 | 0.875–0.892 (n=5) |  |
| Persistenza | Salvataggi non riusciti su 100 | n | 1 | 0–1 (n=5) |  |
| Memoria | Heap Python allocato dalla finestra (tracemalloc) | MiB | 12.7 | 12.7–12.7 (n=5) |  |
| Memoria | Memoria privata, processo di pianificazione | MiB | 832 | 832–832 (n=3) |  |
| Partita locale | Mossa simulata b8c6, CPU | % di un core | 96.9 | 96.4–97 (n=5) |  |
| Partita locale | Mossa simulata b8c6, durata | s | 3.16 | 3.14–3.18 (n=5) |  |
| Partita locale | Mossa simulata e7e5, CPU | % di un core | 98.6 | 97.9–98.9 (n=5) |  |
| Partita locale | Mossa simulata e7e5, durata | s | 3.52 | 3.51–3.55 (n=5) |  |
| Partita locale | Mossa simulata g8f6, CPU | % di un core | 96.2 | 94.8–96.9 (n=5) |  |
| Partita locale | Mossa simulata g8f6, durata | s | 2.95 | 2.93–2.98 (n=5) |  |
| Pianificazione | Traiettoria DESKTOP e4d5 | s | 0.119 | 0.107–0.121 (n=3) | ok |
| Pianificazione | Traiettoria DESKTOP e7e5 | s | 0.366 | 0.357–0.375 (n=3) | ok alternativo |
| Pianificazione | Traiettoria DESKTOP_LATERAL_500 e4d5 | s | 1.94 | 1.81–1.97 (n=3) | ok |
| Pianificazione | Traiettoria DESKTOP_LATERAL_500 e7e5 | s | 0.0538 | 0.0531–0.0554 (n=3) | ok |
| Pianificazione | Traiettoria OVERHEAD e4d5 | s | 56.6 | 51.6–57.3 (n=3) | rifiuto: Sequenza non eseguibile per e4d5. Discesa su C18: N |
| Pianificazione | Traiettoria OVERHEAD e7e5 | s | 0.649 | 0.355–0.713 (n=3) | ok alternativo |
| Pianificazione | Traiettoria OVERHEAD_HYBRID e4d5 | s | 29.5 | 28.9–29.8 (n=3) | ok alternativo |
| Pianificazione | Traiettoria OVERHEAD_HYBRID e7e5 | s | 2.16 | 2.16–2.26 (n=3) | ok alternativo |

Ambiente: python 3.14.8, platform Windows-11-10.0.26300-SP0, machine AMD64, processor Intel64 Family 6 Model 183 Stepping 1, GenuineIntel, pyside6 6.12.1, numpy 2.5.5, opencv 5.1.0, python_chess 1.11.2, git 790f0c4, stockfish assente: mossa del motore sostituita da una sequenza fissa, neural_weights assenti in .local/model-evaluation: inferenza non misurata.

## Osservazioni

- La memoria privata impegnata (894 MiB) è molto più alta del working set (174 MiB): circa 740 MiB sono
  riservati da OpenBLAS per 24 thread all'importazione di NumPy (BUG-017).
- Durante una mossa simulata l'interfaccia usa quasi un core intero: il disegno del banco 3D richiede circa
  30 ms per fotogramma, più del periodo del timer (25 ms).
- La pianificazione è il costo dominante nelle configurazioni sospese: la cattura Overhead viene rifiutata
  dopo quasi un minuto di ricerca.
- Un salvataggio su 100 fallisce con `PermissionError` (BUG-016).
