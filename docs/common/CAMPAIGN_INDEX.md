# Indice delle elaborazioni conservate

I risultati descrivono campagne sintetiche e modelli strutturali ideali. La disponibilità degli archivi permette di consultare anche gli arresti, i timeout e i candidati scartati. La compatibilità con un banco reale è una verifica separata.

| Area | Dati e consultazione | Ripresa |
|---|---|---|
| Desktop originale | [Prove Desktop](../desktop/DESKTOP_TEST_REPORT.md), [dati di compatibilità](../../reports/) e [riferimento e8c8](../../ROBOTICS_RELIABILITY_REPORT.md) | Selezionare profilo Desktop e FEN della prova prima di interpretare i dati |
| Desktop Laterale 50 cm | [Fattibilità e CAD](../../hardware/desktop/lateral_500/), [diagnosi delle prese](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md) | Le evidenze numeriche individuano le prese riuscite e quelle ancora limitate |
| Overhead Full 3D Printed | [CAD, tavole e varianti](../../hardware/overhead/full_3d_printed/), [sintesi delle quote](../overhead/OVERHEAD_HEIGHT_OPTIMIZATION.md), [rapporti della variante a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/) | scripts/printed_overhead.py accetta **--checkpoints** per depositi e matrici compatibili. Tenere separati statiche, trasferimenti completi e direzioni di deposito |
| Overhead Hybrid | [Sorgenti, STEP, STL, distinta e integrazione](../../hardware/overhead/hybrid/) | Conservare P01, geometria e profilo della sessione |
| FEM e strutture | [Analisi strutturali](../overhead/OVERHEAD_STRUCTURAL_ANALYSIS.md), [rapporti numerici della variante](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/structural_analysis/) e [studio sintetico della coppia](../../reports/portability-selected/stepped-torque-study.json) | Leggere ipotesi, materiali, vincoli e risultati registrati senza avviare il solutore |
| Teach e calibrazione | [Teach & Playback](TEACH_PLAYBACK.md), [calibrazione guidata](GUIDED_CALIBRATION.md) | Un profilo valido identifica origine virtuale, geometria e configurazione. Conservare file utente e calibrazioni nel backup locale |
| Visione | [Rapporti](../../VISION_TEST_REPORT.md), [dataset sintetico](../../DATASET.md), [profili](../../PERFORMANCE_PROFILES.md) e [pesi](../../MODEL_SOURCES.md) | Il backup locale conserva gli elaborati riconosciuti, i risultati delle inferenze e il classificatore RoboChess v1. Le acquisizioni private restano nella custodia dell’utilizzatore |

## Recupero combinato della base Overhead Printed

Sono versionati [194 checkpoint](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/checkpoints/known_mount_compound_recovery/), il [riepilogo con gli SHA256](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/known_mount_compound_recovery_partial_baseline.json), il [profilo nominale](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/synthetic_motion_profile_58_250.json) e i [rigiocati sorgente](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/fixed_joint_compound_routes.json). Mancano storicamente C14-d4-queen-11 e C14-d4-queen-12. Lo script **Verifica RoboChess.ps1** controlla ogni hash e l’impronta registrata senza svolgere elaborazioni cinematiche.

Il comando storico è scripts/check_printed_compound_recovery.py con **--profile**, **--replays**, **--alternatives 5**, **--grip-lift-mm .5**, **--checkpoints** e un nuovo **--out**. L’impronta include byte degli input, sorgenti, versioni Python, python-chess e NumPy. Il comando calcola i casi mancanti quando l’impronta coincide e va avviato solo in una sessione autorizzata. L’impronta della campagna differisce da quella ricostruita con i riferimenti e il runtime provati in questo intervento. I 194 risultati rimangono leggibili. La ripresa automatica dei soli due casi mancanti richiede il contesto esatto.

Gli oggetti JSON dei checkpoint possono registrare contatti, collisioni e numeri di campioni senza salvare i vettori articolari completi. Per un replay servono traiettorie serializzate compatibili con il profilo e il formato del riproduttore. L’archivio locale conserva candidati, rapporti grezzi, script e revisioni distinte quando presenti.
