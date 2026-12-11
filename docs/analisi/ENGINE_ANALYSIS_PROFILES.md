# Profili di analisi del motore

Stockfish 19 via UCI (`robochess/analysis_engine.py`), processo dedicato all'analisi completa. Profili in
`robochess/analysis_model.py`; il numero di thread si adatta ai processori logici disponibili.

| Profilo | Profondità massima | Tempo massimo per posizione | MultiPV | Thread | Hash |
|---|---|---|---|---|---|
| Rapida | 12 | 0,25 s | 2 | 1 | 64 MB |
| Standard (predefinito) | 16 | 1 s | 3 | min(2, CPU) | 128 MB |
| Approfondita | 20 | 3 s | 3 | min(4, CPU) | 256 MB |
| Personalizzata | 1–40 | 0,05–60 s | 1–5 | 1–CPU | 16–4096 MB, nodi facoltativi |

La ricerca termina al **primo** limite raggiunto; la profondità richiesta non è garantita. Per ogni posizione il
database registra profondità e seldepth raggiunte, nodi, tempo e il motivo dell'arresto:

| Motivo | Testo mostrato |
|---|---|
| `depth` | profondità richiesta raggiunta |
| `time` | tempo massimo per ricerca |
| `nodes` | numero massimo di nodi |
| `mate` | matto individuato prima dei limiti |
| `engine` | conclusa dal motore prima dei limiti |

La riga di provenienza nel Riepilogo e nei file esportati riporta i parametri richiesti, l'intervallo di
profondità effettivamente raggiunto e i limiti che hanno fermato le ricerche.

## Comportamento del processo

- Avvio con timeout di 8 s; motore mancante o non UCI → errore esplicito in italiano, nessun blocco dell'interfaccia.
- `Threads` e `Hash` sono impostati solo quando cambiano; `UCI_ShowWDL` attivato se disponibile (le percentuali
  vittoria/patta/sconfitta compaiono nelle continuazioni).
- Un solo processo per l'analisi, chiuso dopo 30 s di inattività o alla chiusura dell'applicazione.
- Annullamento immediato con `SearchCancellation`: il processo viene chiuso e riaperto alla ricerca successiva,
  così nessun risultato tardivo può essere attribuito alla posizione sbagliata.
- La partita locale (mossa di Stockfish, pianificazione robotica) ha la precedenza: la ricerca in corso viene
  interrotta e la coda attende.
- Durante una partita online contro persone nessuna ricerca viene avviata (`fair_play.calculation`).

## Scelta del profilo

Rapida per una prima revisione di molte partite, Standard per l'uso normale, Approfondita per le partite
importanti. Analisi con profili diversi sono conservate separatamente e non si mescolano nelle statistiche. Tempi
misurati in [ANALYSIS_BENCHMARK.md](ANALYSIS_BENCHMARK.md).
