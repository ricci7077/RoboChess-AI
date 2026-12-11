# Architettura del rendering della scacchiera · 0.4.9.dev2

Un solo stato autorevole, due visualizzazioni. Nessuna regola degli scacchi, motore, cronologia o partita
duplicati: le regole restano in python-chess e nella sessione, la grafica legge soltanto.

```text
 Stato autorevole                     Scacchiera (BoardView, views.py)                 Visualizzazione
 ─────────────────                    ────────────────────────────────                 ───────────────
 Session.game.board ─┐                sync(): confronta con la posizione       ┌─▶ Renderer2D (board_render.py)
 Session.scene ──────┼─▶ displayed() ─▶ mostrata → plan() → Animator ──┐       │
 analysis_board ─────┘                frame(): BoardFrame ◀─────────────┘──────┤
                                      (pezzi, pezzi in movimento,              └─▶ Renderer3D (board3d.py)
 GraphicsSettings ──────────────────▶  evidenziazioni, frecce, Fair Play)            Camera3D, sprite, omografia
 (preferenze, graphics_qt.py)
                                      Eventi: clic, trascinamento, tastiera ─▶ segnali clicked / dragged
                                      (selezione tramite renderer.square_at)       ─▶ MainWindow.select / drag_local
```

## Moduli e responsabilità

| Modulo | Responsabilità | Non fa |
|---|---|---|
| `robochess/views.py` · `BoardView` | Legge lo stato autorevole, pianifica le animazioni, costruisce il `BoardFrame`, gestisce mouse, trascinamento e tastiera, applica il Fair Play alle frecce, sceglie la visualizzazione e ripiega sul 2D. | Non valida mosse e non modifica la partita: emette `clicked(square)` e `dragged(origine, destinazione)` come prima. |
| `robochess/board_render.py` | `GraphicsSettings` (preferenze), `BoardFrame` (fotogramma), palette, disegno sul piano comune a 2D e 3D (evidenziazioni, punti, triangoli, frecce), `Renderer2D` con strato statico e pezzi in cache. | Nessuna regola, nessun accesso alla sessione. |
| `robochess/board3d.py` | `Camera3D` fissa, `Renderer3D`: strato statico proiettato, sprite dei pezzi, ombre, ordine di profondità, selezione, verifica di supporto. | Nessun import di robotica, simulatore, visione o seriale (provato). |
| `robochess/piece_models.py` | Profili Staunton originali, icone 2D, solidi 3D, triangolazione del cavallo. | Nessuna risorsa esterna. |
| `robochess/board_animation.py` | `plan()` delle transizioni da python-chess, `Track`, `Animator` a tempo, impostazioni. | Non attende, non accoda, non tocca orologi o motore. |
| `robochess/graphics_qt.py` | Selettore `ViewToggle` (2D/3D) e pannello `GraphicsPanel`. | — |
| `robochess/gui.py` | `all_boards()`, `change_graphics()`, `set_board_view()`, ripristino e salvataggio della chiave `graphics`, messaggio di ripiego. | La partita non cambia quando cambia la grafica. |
| `robochess/online_qt.py` | Durata massima delle animazioni per Bullet e Blitz. | Invio delle mosse e orologi indipendenti dalle animazioni. |

## Interfaccia comune delle visualizzazioni

Entrambi i renderer offrono: `layout(larghezza, altezza, coordinate, scala)`, `paint(painter, frame)`,
`plane_transform(bianco_in_basso)`, `square_at(punto, frame, preferite)`, `square_center(casella, bianco_in_basso)`.
Il disegno sul piano usa coordinate di scacchiera (colonna, traversa) con la trasformazione propria della vista:
affine in 2D, proiettiva in 3D. Per questo evidenziazioni e frecce sono identiche nelle due visualizzazioni.

`BoardView.geometry_cells()` resta quello della 2D (le prove grafiche esistenti lo usano);
`BoardView.square_center()` restituisce il centro della casella nella visualizzazione attiva.

## Risorse e prestazioni

- **Nessun ridisegno a riposo:** si ridisegna solo su eventi o durante un'animazione (misurato: 0 disegni in 2 s).
- **Strati statici** in cache per dimensione, DPI, palette, orientamento, coordinate e qualità.
- **Pezzi 2D** rasterizzati una volta per dimensione (`piece_image`, 96 voci); il contorno è convertito in superficie
  una sola volta per pezzo (`_stroked_outline`), così una nuova dimensione costa circa un quarto; **sprite 3D** per tipo, colore,
  inclinazione, risoluzione a scaglioni e qualità (160 voci); **texture del piano** per risoluzione (fino a 7).
- **Pagine nascoste:** Qt non disegna i widget non visibili; le animazioni si concludono in `hideEvent` e, al
  ritorno, la scacchiera si allinea alla posizione senza animare le mosse avvenute nel frattempo.
- **Modulo 3D caricato solo se serve:** `board3d` si importa alla prima attivazione della vista 3D.

## Fair Play

Il blocco resta centralizzato in `robochess/fair_play.py`. In più, `BoardView.frame()` scarta caselle e frecce
dell'Allenatore e dell'analisi quando `fair_play.active`, in qualunque visualizzazione: cambiare fra 2D e 3D non
aggira il blocco (prova `test_fair_play_hides_coach_marks_and_arrows_in_both_views`).

## Robotica

La vista 3D non usa `viewport.py`, `robotics/`, `kinematics`, il pianificatore, le collisioni o il CAD. La prova
`test_three_d_modules_never_import_robotics` controlla gli import dei moduli grafici; la prova
`test_two_clicks_drag_and_keyboard_in_3d_without_robotics` gioca in 3D con simulatore, cinematica inversa,
pianificatore e collisioni sostituiti da funzioni che fanno fallire la prova se chiamate.
