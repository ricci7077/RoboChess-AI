# Passaggio di consegne per lo sviluppo

Regole comuni a chiunque sviluppi RoboChess AI, persona o assistente (Claude Code, Codex o altri).
Le istruzioni specifiche restano in [AGENTS.md](../../AGENTS.md) (Codex) e [CLAUDE.md](../../CLAUDE.md) (Claude);
la storia delle versioni è in [PROJECT_HANDOVER.md](PROJECT_HANDOVER.md).

## Stato di partenza

- Ultima revisione pubblicata: `0.4.7.post1` (UI & UX Edition), più l'anteprima 3D integrata (TASK-005).
- In sviluppo: `0.4.9.dev2` · Advanced Graphics & Animations (TASK-010), ramo `codex/grafica-animazioni` da `main`
  (`4d89b94`, 0.4.9.dev1). [Grafica](../grafica/CHESSBOARD_GRAPHICS.md) · [Architettura del rendering](../grafica/RENDERING_ARCHITECTURE.md)
- Precedente: `0.4.9.dev1` · Game Modes & Elo Difficulty (TASK-009), unito in `main`.
  [Modalità](../gioco/GAME_MODE_SELECTION.md) · [Difficoltà](../gioco/ENGINE_DIFFICULTY.md)
- Precedente: `0.4.9.dev0` · Advanced Game Analysis (TASK-008), ramo `codex/analisi-partite-0.4.9`, basato su
  `0.4.8.dev0` · Game Archive & Player Statistics (TASK-007, ramo `codex/archivio-partite-0.4.8`).
  [Avanzamento 0.4.9](../analisi/WORK_PROGRESS.md) · [Avanzamento 0.4.8](../archivio/WORK_PROGRESS.md)
- Audit di qualità e prestazioni: ramo `codex/audit-qualita-prestazioni`, riferimento locale
  `baseline-audit-0.4.7.post1`. [Avanzamento e rapporti](../optimization/WORK_PROGRESS.md)
- Lavori e problemi aperti: [registro](../registro/README.md). Architettura: [ARCHITECTURE.md](ARCHITECTURE.md)
  e [diagrammi](../architecture/README.md). Guida tecnica: [DEVELOPER_GUIDE.md](../guide/DEVELOPER_GUIDE.md).

## Flusso di lavoro

1. Controllare `git status --short --branch`; partire da `main` su un ramo `codex/<attività>`.
2. Scegliere la voce dal registro rispettando le dipendenze; fissare piano e criterio di accettazione.
3. Implementare con il codice esistente (nessuna riscrittura estetica), aggiungere test mirati,
   eseguire le prove pertinenti e poi la regressione completa.
4. Aggiornare registro, [TEST_REPORT.md](../prove/TEST_REPORT.md), [CHANGELOG.md](../../CHANGELOG.md) e i
   rapporti toccati; commit locali piccoli e verificabili. Pubblicazione solo su autorizzazione.

## Protezioni

| Area | Regola |
|---|---|
| Robot reale | Nessun movimento, firmware o porta seriale durante lo sviluppo; validità fisica solo con verbale di collaudo supervisionato. |
| Dispositivi | Webcam, microfono, seriale e account personali solo su azione dell'utilizzatore. |
| Fair Play | `robochess/fair_play.py` blocca centralmente ogni assistenza nelle partite online; non si aggira. |
| Risultati robotici | Rapporti, campagne, FEM, CAD, calibrazioni e traiettorie storiche non si sovrascrivono; le ottimizzazioni della pianificazione devono dare impronte identiche (`scripts/plan_fingerprint.py`). |
| Visione | ChessQ Lite V6 predefinito, profilo Default come riferimento (`baseline-vision-default`), nessun addestramento. |
| Dati | Dati personali, foto, video, diagnostica e configurazioni del PC in `.local/`; evidenze versionate solo sintetiche; segreti nel Gestore credenziali di Windows. |
| Git | Nessun `reset --hard`, `clean` distruttivo, force push, cancellazione di rami o tag. |
| Risorse | Nessuna API a pagamento, nessun acquisto di crediti, al massimo un sottoagente attivo. |
| Archivio partite | Database personale in `.local/archive/`, mai versionato né pubblicato; prove, benchmark e schermate solo con dati sintetici (`scripts/archive_synthetic.py`). Nessun token nell'archivio. Le letture dell'archivio passano dal thread `robochess-archive` e dal Fair Play. |
| Analisi completa | Processo Stockfish dedicato (`robochess-analysis`) che cede il motore alla partita locale; Fair Play su ricerche, risultati, voce, esportazioni e web `/analisi`; prove con il motore simulato e archivi temporanei. |
| Grafica e animazioni | La vista 3D (`board3d.py`) e i moduli grafici non importano robotica, simulatore, visione o seriale (prova sugli import); le animazioni rappresentano solo mosse confermate e non attendono mai; il Fair Play si applica alle frecce in `BoardView.frame()` in entrambe le visualizzazioni; i pezzi 2D mantengono i riempimenti `#F8F3DF`/`#26322C` delle prove a pixel; nessuna risorsa grafica di terzi. Prove in `tests/test_board_animation.py` e `tests/test_board3d.py`, impaginazione con `scripts/capture_graphics.py` (in offscreen impostare `QT_QPA_FONTDIR=C:/Windows/Fonts`). |
| Modalità e difficoltà | La modalità digitale non costruisce simulatore, cinematica, pianificatore o collisioni (`Session.robotics_ready`); la difficoltà della partita resta nel processo `best_move` e non raggiunge Allenatore e analisi; l'Elo è dell'avversario, mai dell'utilizzatore; un Elo non valido si rifiuta, non si sostituisce. Prove in `tests/test_game_modes.py` e `tests/test_difficulty.py` (motore UCI simulato `tests/uci_double.py`). |

## Ambiente

- Windows: `.\.venv\Scripts\python -m pytest -q`; avvio `.\.venv\Scripts\python -m robochess` dalla radice
  del progetto oppure `Avvia RoboChess.cmd`.
- Avviare sempre dalla radice: preferenze, Stockfish, modelli e voci sono cercati in `.local/` rispetto
  alla cartella corrente. Il `.venv` di questo PC contiene anche una copia installata (non modificabile)
  del pacchetto, più vecchia del sorgente: avviando da un'altra cartella verrebbe eseguita quella.
  [Debito tecnico](../optimization/TECHNICAL_DEBT.md)
- Risorse scaricabili descritte in [RESOURCE_MANIFEST.json](../../RESOURCE_MANIFEST.json); backup e ripristino
  nella [guida al ripristino](../guide/RESTORE_GUIDE.md).
