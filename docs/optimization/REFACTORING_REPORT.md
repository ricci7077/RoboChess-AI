# Modifiche al codice

Audit TASK-006 sul riferimento `baseline-audit-0.4.7.post1` (`790f0c4`). Ogni modifica riporta problema,
causa, intervento, misura prima e dopo, effetti collaterali e prova. Nessuna nuova funzione.

## 1 · Collisioni con i supporti: prefiltro senza NumPy per pochi elementi

- **Problema:** la cattura `e4d5` con Overhead stampato richiedeva 54,6 s (rifiutata). Il profilo cProfile
  attribuiva 28,7 s su 89 s a `collides`, chiamata 828 698 volte.
- **Causa:** `_support_collision_checker.collides` creava array NumPy a ogni chiamata (`np.maximum`,
  `np.minimum`, due `np.all`, `np.flatnonzero`) anche quando il telaio Overhead ha solo 3 scatole.
- **Intervento:** (`robochess/articulated.py`) con al massimo `SMALL_BOX_SET = 16` scatole il prefiltro usa
  confronti Python sugli stessi limiti float64 (`expanded_boxes`, in cache per raggio); oltre questa soglia
  resta vettoriale con una sola riduzione `all(axis=1)`. Il test esatto `_touches_box` è invariato e
  l'insieme dei candidati è identico.
- **Prima → dopo** (punti 1 e 2 insieme, core P, esecuzioni alternate, mediane): cattura Overhead 25,0 → 16,2 s
  (−35 %), risposta Overhead 0,378 → 0,228 s (−40 %), cattura Hybrid 12,8 → 8,66 s (−33 %), risposta Hybrid
  0,955 → 0,655 s (−31 %), Desktop e Laterale −4 / −13 %. [PERFORMANCE_COMPARISON.md](PERFORMANCE_COMPARISON.md)
- **Effetti collaterali:** nessuno sui risultati: impronte SHA-256 identiche per gli 8 casi sentinella.
- **Prova:** `tests/test_planning_equivalence.py::test_support_prefilter_matches_reference` confronta 3000
  segmenti casuali con l'implementazione 0.4.7.post1 per 1, 3, 16, 17 e 108 scatole, inclusi contatti al bordo.

## 2 · Cinematica diretta: prodotto vettoriale senza `np.cross`

- **Problema:** `ArmModel.forward` (110 531 chiamate nella cattura Overhead) passava 6,9 s su 12,6 s in `np.cross`.
- **Causa:** la funzione generale di NumPy gestisce assi e broadcasting; per un vettore di tre componenti il
  costo fisso domina.
- **Intervento:** (`robochess/kinematics.py`) le tre componenti sono calcolate con la stessa formula e lo
  stesso ordine di operazioni di NumPy (`a1*b2 - a2*b1`, …), quindi con risultati identici bit per bit.
- **Prima → dopo:** compreso nella misura del punto 1 (nel profilo della cattura Overhead `np.cross` pesava 6,9 s su 89 s).
- **Prova:** `test_forward_jaws_are_bit_identical_to_numpy_cross` (500 pose casuali entro i limiti ROS) e
  impronte identiche delle traiettorie.

## 3 · Disegno del banco 3D senza `QPolygonF` per faccia

- **Problema:** durante una mossa simulata il banco 3D occupava circa 30 ms per fotogramma, con CPU vicina al
  100 % di un core.
- **Causa:** `draw_meshes` creava un `QPolygonF` per ognuna delle migliaia di facce visibili.
- **Intervento:** (`robochess/viewport.py`) `drawConvexPolygon` riceve direttamente l'elenco di `QPointF`.
  In un banco di prova con 3000 quadrilateri: 17,7 → 6,4 ms.
- **Prima → dopo:** nella partita simulata (core P, esecuzioni alternate) disegno del banco 34,4 → 20,5 ms per
  fotogramma (−41 %) e mosse simulate −26 / −28 %. Render singolo a 900 × 520 (prospettiva, alto, lato):
  Desktop 51/32/28 → 43/25/21 ms, Hybrid 154/99/81 → 107/68/48 ms.
- **Effetti collaterali:** nessuno: hash dei pixel identici per 4 configurazioni × 3 viste.
- **Prova:** confronto degli hash con il worktree di riferimento; suite `tests/test_viewport.py`.

## 4 · BUG-016 · Scrittura atomica con nuovo tentativo

- **Problema:** `write_json` falliva saltuariamente su Windows con `PermissionError` (2–3 su 300; 1 su 100
  nella misura di riferimento).
- **Causa:** antivirus o indicizzazione tengono aperto per qualche millisecondo il file appena scritto e
  `os.replace` non può sostituirlo.
- **Intervento:** (`robochess/game.py`) `_replace` ripete solo `os.replace` e solo per `PermissionError`,
  con attese crescenti fino a 1,38 s, poi solleva l'errore. Il file precedente resta intatto.
- **Prima → dopo:** 2–3 errori su 300 → 0 su 300 nel test di stress; nel benchmark 1–2 errori su 100 → 0 su 500.
- **Prova:** `tests/test_atomic_write.py` (4 test, tutti falliti sul codice di riferimento).
  [ADR 0002](../architecture/decisions/0002-scrittura-atomica-con-nuovo-tentativo.md)

## 5 · Importazioni inutilizzate

Rimosse dopo la verifica che nessun altro modulo le riesporti: `Frame` in `robotics/printed_cad.py`,
`QScrollArea` in `vision_panel.py`, `PhysicalPhase` e `deque` in `scripts/benchmark_default_profile.py`,
`cv2` in `scripts/verify_photo_games.py`, `QGroupBox` in `tests/collaudo_grafica_support.py`, `QCheckBox`,
`QObject`, `QToolButton` in `tests/collaudo_support.py`, `QDialog` e `QWidget` in `tests/test_collaudo_ui.py`.
Nessun effetto funzionale; `scripts/code_audit.py` non segnala più importazioni inutilizzate.

## 6 · Strumenti nuovi

| Script | Scopo |
|---|---|
| `scripts/code_audit.py` | Inventario dei moduli, dipendenze, cicli, importazioni inutilizzate, funzioni complesse; genera [MODULE_INDEX.md](MODULE_INDEX.md) e [DEPENDENCY_MAP.md](DEPENDENCY_MAP.md). |
| `scripts/perf_baseline.py` | Misure di avvio, memoria, CPU a riposo, partita simulata, pianificazione, persistenza e heap Python in processi separati; `--performance-cores` fissa i processi sui core P delle CPU ibride. |
| `scripts/perf_report.py` | Tabelle Markdown e CSV dai rapporti JSON delle misure. |
| `scripts/plan_fingerprint.py` | Impronte esatte delle traiettorie per i casi sentinella delle quattro configurazioni. |

## Valutate e non applicate

| Candidato | Esito della misura | Decisione |
|---|---|---|
| `OPENBLAS_NUM_THREADS=1` | −740 MiB impegnati, rapporto strutturale 3,7–6,7 volte più rapido, ma valori diversi | Rinviata a una decisione (BUG-017, [ADR 0003](../architecture/decisions/0003-thread-blas-invariati.md)). |
| Cache di `clear` o `forward` per posa | Ripetizioni misurate: 0,1–2,9 % per `forward`, 0,1–13,6 % per `clear` | Beneficio troppo piccolo rispetto alla memoria e al rischio di chiavi incomplete. |
| Riduzione dei timer a riposo | CPU a riposo 0,6–1,4 % di un core | Nessun beneficio misurabile. |
| Stili Qt applicati in un'unica passata | 54 ms su 0,54 s di costruzione della finestra | Guadagno piccolo e rischio sull'aspetto di tutte le schermate. |
| Ridisegno del solo braccio sopra la scena statica | L'ordine per profondità mescola pezzi e braccio | Cambierebbe i pixel; rinviato ([TECHNICAL_DEBT.md](TECHNICAL_DEBT.md)). |
