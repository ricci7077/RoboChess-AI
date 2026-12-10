# Confronto delle prestazioni

Codice originale `0.4.7.post1` (`790f0c4`) contro `0.4.7.post2` (ramo `codex/audit-qualita-prestazioni`), stesso PC,
stessi scenari di `scripts/perf_baseline.py`. Misure del 10 dicembre 2026.

## Metodo

Il PC usa un Intel i7-13700K con core ad alte prestazioni (P, processori logici 0–15) ed efficienti
(E, 16–23). Senza vincoli Windows può eseguire un benchmark a thread singolo su un core E: la stessa cattura
Overhead, con lo stesso codice e lo stesso esito, ha richiesto una volta 21 s e un'altra 53 s. Anche le misure
dell'interfaccia sono cambiate nel corso della giornata per entrambe le versioni (`refresh()` da 2 a 4 ms).

Per questo il confronto valido è:

- **processi fissati sui core P** (`--performance-cores`, affinità registrata nei dati);
- **esecuzioni alternate** (originale, nuovo, originale, nuovo…) dal worktree di riferimento e dal ramo, con
  lo stesso interprete e lo stesso script di misura;
- 5 coppie per avvio, partita simulata e persistenza; 3 coppie per la pianificazione. Si riportano mediana,
  minimo e massimo.

Le misure sequenziali della mattina ([riferimento](PERFORMANCE_BASELINE.md)) e del pomeriggio restano nei
dati (`perf_baseline_*.json`, `perf_final_*.json`) ma non sono confrontabili tra loro.

Dati: [interfaccia prima](data/perf_pcores_baseline_ui.json), [interfaccia dopo](data/perf_pcores_final_ui.json),
[pianificazione prima](data/perf_pcores_baseline_planning.json), [pianificazione dopo](data/perf_pcores_final_planning.json),
[CSV](data/performance_comparison.csv), [impronte delle traiettorie prima](data/plan_fingerprint_baseline.json)
e [dopo](data/plan_fingerprint_final.json).

## Risultati

| Gruppo | Metrica | Unità | Prima (mediana) | Intervallo | Dopo (mediana) | Intervallo | Variazione | Esito |
|---|---|---|---|---|---|---|---|---|
| Avvio | Importazione dell'interfaccia | s | 0.437 | 0.415–0.482 (n=5) | 0.422 | 0.409–0.433 (n=5) | -3 % |  |
| Avvio | Costruzione della finestra | s | 0.422 | 0.399–0.457 (n=5) | 0.415 | 0.388–0.425 (n=5) | -2 % |  |
| Avvio | Prima visualizzazione | s | 0.0175 | 0.0169–0.0215 (n=5) | 0.0182 | 0.0158–0.0194 (n=5) | +4 % |  |
| Chiusura | Chiusura della finestra | s | 0.0176 | 0.00871–0.0181 (n=5) | 0.019 | 0.0134–0.0296 (n=5) | +8 % |  |
| Memoria | Working set a finestra pronta | MiB | 171 | 171–174 (n=5) | 172 | 171–173 (n=5) | +0 % |  |
| Memoria | Memoria privata impegnata a finestra pronta | MiB | 893 | 893–894 (n=5) | 893 | 893–894 (n=5) | +0 % |  |
| Memoria | Working set dopo 24 s di inattività | MiB | 185 | 185–187 (n=5) | 185 | 185–187 (n=5) | +0 % |  |
| CPU a riposo | Panoramica | % di un core | 0.586 | 0.391–0.782 (n=5) | 0.782 | 0.196–0.976 (n=5) | +33 % |  |
| CPU a riposo | Partita con anteprima 3D | % di un core | 1.17 | 0.195–1.76 (n=5) | 0.782 | 0.391–1.37 (n=5) | -33 % |  |
| CPU a riposo | Simulatore 3D | % di un core | 1.17 | 0.585–1.95 (n=5) | 0.391 | 0.195–1.76 (n=5) | -67 % |  |
| Partita locale | Ciclo del timer, mediana | ms | 2.32 | 2.13–2.48 (n=5) | 2.25 | 2.2–2.63 (n=5) | -3 % |  |
| Partita locale | Ciclo del timer, 95° percentile | ms | 5.96 | 4.27–6.07 (n=5) | 4.89 | 4.21–5.57 (n=5) | -18 % |  |
| Partita locale | refresh(), mediana | ms | 2.08 | 1.96–2.25 (n=5) | 2.07 | 2.03–2.38 (n=5) | -0 % |  |
| Partita locale | Disegno del banco 3D, mediana | ms | 34.4 | 29.7–34.7 (n=5) | 20.5 | 18.3–22.3 (n=5) | -41 % |  |
| Partita locale | Disegno del banco 3D, 95° percentile | ms | 47.8 | 31.1–49.4 (n=5) | 29.5 | 19.4–35 (n=5) | -38 % |  |
| Partita locale | Disegno del banco 3D, totale su 3 mosse | ms | 8037 | 6663–8183 (n=5) | 5017 | 4137–5189 (n=5) | -38 % |  |
| Memoria | Working set dopo 3 mosse simulate | MiB | 189 | 188–191 (n=5) | 189 | 188–191 (n=5) | +0 % |  |
| Persistenza | Salvataggio partita di 44 semimosse | ms | 3.5 | 3.43–3.75 (n=5) | 3.52 | 3.47–3.6 (n=5) | +0 % |  |
| Persistenza | Caricamento partita di 44 semimosse | ms | 0.91 | 0.895–0.956 (n=5) | 0.928 | 0.9–0.938 (n=5) | +2 % |  |
| Persistenza | Salvataggi non riusciti su 100 | n | 1 | 1–2 (n=5) | 0 | 0–0 (n=5) | -100 % |  |
| Memoria | Memoria privata, processo di pianificazione | MiB | 832 | 831–833 (n=3) | 832 | 832–832 (n=3) | +0 % |  |
| Partita locale | Mossa simulata b8c6, CPU | % di un core | 96.7 | 95.5–98.9 (n=5) | 96.6 | 94.6–97.8 (n=5) | -0 % |  |
| Partita locale | Mossa simulata b8c6, durata | s | 3.83 | 3.13–3.92 (n=5) | 2.85 | 2.43–3 (n=5) | -26 % |  |
| Partita locale | Mossa simulata e7e5, CPU | % di un core | 98.8 | 97.7–99.5 (n=5) | 96 | 94.9–100 (n=5) | -3 % |  |
| Partita locale | Mossa simulata e7e5, durata | s | 3.93 | 3.5–4.03 (n=5) | 2.87 | 2.75–3.23 (n=5) | -27 % |  |
| Partita locale | Mossa simulata g8f6, CPU | % di un core | 97.1 | 96–97.7 (n=5) | 96.3 | 92.8–98.4 (n=5) | -1 % |  |
| Partita locale | Mossa simulata g8f6, durata | s | 3.58 | 2.93–3.77 (n=5) | 2.58 | 2.27–2.66 (n=5) | -28 % |  |
| Pianificazione | Traiettoria DESKTOP e4d5 | s | 0.111 | 0.109–0.113 (n=3) | 0.107 | 0.101–0.116 (n=3) | -4 % | ok |
| Pianificazione | Traiettoria DESKTOP e7e5 | s | 0.361 | 0.351–0.371 (n=3) | 0.313 | 0.299–0.314 (n=3) | -13 % | ok alternativo |
| Pianificazione | Traiettoria DESKTOP_LATERAL_500 e4d5 | s | 1.89 | 1.87–1.91 (n=3) | 1.65 | 1.64–1.66 (n=3) | -13 % | ok |
| Pianificazione | Traiettoria DESKTOP_LATERAL_500 e7e5 | s | 0.0523 | 0.052–0.0536 (n=3) | 0.05 | 0.0469–0.0503 (n=3) | -5 % | ok |
| Pianificazione | Traiettoria OVERHEAD e4d5 | s | 25 | 24.8–25.8 (n=3) | 16.2 | 15.7–16.3 (n=3) | -35 % | rifiuto: Sequenza non eseguibile per e4d |
| Pianificazione | Traiettoria OVERHEAD e7e5 | s | 0.378 | 0.372–0.38 (n=3) | 0.228 | 0.224–0.234 (n=3) | -40 % | ok alternativo |
| Pianificazione | Traiettoria OVERHEAD_HYBRID e4d5 | s | 12.8 | 12.5–13 (n=3) | 8.66 | 8.65–8.68 (n=3) | -33 % | ok alternativo |
| Pianificazione | Traiettoria OVERHEAD_HYBRID e7e5 | s | 0.955 | 0.924–0.988 (n=3) | 0.655 | 0.625–0.682 (n=3) | -31 % | ok alternativo |

Ambiente: python 3.14.8, platform Windows-11-10.0.26300-SP0, machine AMD64, processor Intel64 Family 6 Model 183 Stepping 1, GenuineIntel, pyside6 6.12.1, numpy 2.5.5, opencv 5.1.0, python_chess 1.11.2, git 790f0c4, stockfish assente: mossa del motore sostituita da una sequenza fissa, neural_weights assenti in .local/model-evaluation: inferenza non misurata, affinity [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15].

## Lettura

- **Pianificazione:** −31 / −40 % nelle configurazioni sospese (Overhead e Hybrid), −4 / −13 % in quelle
  appoggiate, con esiti identici (stessi rifiuti, stesse alternative) e impronte delle traiettorie identiche
  in tutti gli 8 casi sentinella. Fonte: prefiltro delle collisioni e cinematica diretta.
- **Partita simulata:** il disegno del banco 3D scende del 41 % (34,4 → 20,5 ms per fotogramma) e le mosse
  simulate durano il 26–28 % in meno, perché l'animazione era limitata dal disegno. La CPU durante una mossa
  resta vicina a un core: il ciclo produce semplicemente più fotogrammi utili.
- **Persistenza:** nessun salvataggio fallito su 500 (prima 1–2 su 100 in ogni ripetizione), con tempi invariati.
- **Avvio, chiusura e memoria:** invariati entro la variabilità. La memoria privata impegnata (circa 893 MiB)
  resta dominata dai buffer OpenBLAS (BUG-017).
- **CPU a riposo:** sotto l'1,2 % di un core in entrambe le versioni; le differenze percentuali riguardano
  frazioni di punto e stanno dentro gli intervalli: nessun effetto attribuibile all'audit.

## Non misurato

Motore Stockfish, inferenza ChessQ e modelli neurali, caricamento CAD, webcam, voce, gioco online reale:
componenti assenti o esclusi dalle verifiche automatiche. [Limiti residui](REMAINING_LIMITATIONS.md)
