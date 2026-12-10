# Mappa delle dipendenze

Generata da `python -m scripts.code_audit --dependency-map`. Nessun ciclo di importazione a tempo di esecuzione

## Librerie esterne

| Libreria | Moduli che la importano |
|---|---|
| `ai_edge_litert` | neural_vision (pigra) |
| `cadquery` | robotics.printed_cad (pigra) |
| `chess` | articulated, autonomy, bench, coach, coach_explain, coach_insight, coach_qt, desktop_state, engine, game, geometry, gui, guided_calibration, guided_calibration_views, hardware_panel, inventory, live_vision, motion, neural_vision, online, online_controller, online_physical, online_qt, online_web, optics, physical_game, reachability, robot_preview, robotics.compound_route, robotics.lateral, robotics.overhead (pigra), session, teach, teach_qt, teach_web, viewport, views, virtual_camera, vision, vision_panel, voice, voice_qt |
| `cv2` | live_vision, neural_vision, optics, virtual_camera, vision, vision_panel |
| `numpy` | articulated, guided_calibration, kinematics, live_vision, neural_vision, optics, robotics.hybrid, robotics.printed_beam, robotics.printed_spaceframe, session, viewport, virtual_camera, vision, vision_panel, voice_piper (pigra) |
| `onnxruntime` | neural_vision (pigra) |
| `piper_tts` | voice_piper (pigra) |
| `PySide6` | coach_qt, design, gui, guided_calibration_views, hardware_panel, online_controller, online_http, online_qt, robot_diagnostics_views, robot_preview, robotics.hybrid_controls (pigra), robotics.printed_controls (pigra), robotics.web, teach_qt, viewport, views, vision_panel, voice_qt |
| `serial` | protocol, robot_diagnostics |
| `sounddevice` | voice_piper (pigra), voice_recognition (pigra) |
| `vosk` | voice_recognition (pigra) |

## Dipendenze interne

Importazioni pigre: eseguite dentro funzioni, per ridurre l'avvio o evitare cicli.

| Modulo | Importa all'avvio | Importa in modo pigro |
|---|---|---|
| `robochess` | — | — |
| `__main__` | gui | — |
| `articulated` | geometry, kinematics, motion, robotics.hybrid | robotics.compound_route, robotics.overhead, robotics.raised_recovery |
| `autonomy` | articulated, inventory, motion, optics, session, virtual_camera, vision | — |
| `bench` | geometry, motion, protocol | — |
| `coach` | coach_explain, engine, fair_play | — |
| `coach_explain` | fair_play | — |
| `coach_insight` | — | coach_explain |
| `coach_qt` | coach, coach_explain, coach_insight, engine, fair_play, views | — |
| `design` | — | — |
| `desktop_state` | — | — |
| `engine` | fair_play | — |
| `fair_play` | — | — |
| `game` | — | — |
| `geometry` | robotics.hybrid, robotics.printed_frame, robotics.printed_mount | — |
| `gui` | autonomy, coach_qt, design, desktop_state, engine, fair_play, game, geometry, guided_calibration, hardware_panel, inventory, motion, online_controller, online_credentials, online_http, online_providers, online_qt, optics, physical_game, robot_diagnostics, robot_preview, robotics.hybrid, robotics.hybrid_controls, robotics.lateral, robotics.overhead, robotics.web, session, teach, viewport, views, virtual_camera, vision, vision_panel, voice_qt | guided_calibration_views, robot_diagnostics_views, robotics.printed_controls, teach_qt |
| `guided_calibration` | game, geometry, kinematics, teach | — |
| `guided_calibration_views` | design, game, guided_calibration, robotics.hybrid, teach, teach_qt | — |
| `hardware_panel` | game, geometry, reachability | — |
| `inventory` | geometry | — |
| `kinematics` | geometry | robotics.overhead |
| `live_vision` | game, optics, vision | — |
| `motion` | geometry, inventory | — |
| `neural_vision` | live_vision, optics, vision | — |
| `online` | coach_explain | — |
| `online_controller` | fair_play, game, online, voice | — |
| `online_credentials` | — | — |
| `online_http` | — | — |
| `online_physical` | coach_explain, inventory, online, optics, robotics.hybrid, voice | — |
| `online_providers` | online, online_http | — |
| `online_qt` | design, fair_play, online, online_http, online_physical, online_providers, optics, robot_preview, views, vision_panel | viewport |
| `online_web` | design, fair_play | — |
| `optics` | vision | — |
| `physical_game` | autonomy, game, geometry, inventory, optics, vision | — |
| `protocol` | — | — |
| `reachability` | articulated, geometry, kinematics, motion | robotics.hybrid, robotics.overhead |
| `robot_diagnostics` | kinematics, protocol | — |
| `robot_diagnostics_views` | design, protocol, robot_diagnostics | — |
| `robot_preview` | articulated, design, geometry, inventory, kinematics, motion, robotics.hybrid | — |
| `robotics` | — | — |
| `robotics.compound_route` | articulated, geometry, motion | — |
| `robotics.hybrid` | — | articulated, geometry |
| `robotics.hybrid_controls` | robotics.hybrid | hardware_panel, robotics.overhead |
| `robotics.lateral` | articulated, geometry, robotics.hybrid | kinematics |
| `robotics.overhead` | geometry, kinematics, robotics.printed_frame, robotics.printed_mount | articulated, robotics.hybrid |
| `robotics.printed_beam` | — | — |
| `robotics.printed_braces` | — | robotics.printed_frame |
| `robotics.printed_cad` | robotics.printed_beam, robotics.printed_braces, robotics.printed_frame | robotics.overhead |
| `robotics.printed_controls` | robotics.overhead, robotics.printed_cad, robotics.printed_frame, robotics.printed_mount | robotics.printed_spaceframe, session |
| `robotics.printed_frame` | — | robotics.printed_braces |
| `robotics.printed_mount` | — | — |
| `robotics.printed_spaceframe` | robotics.printed_braces, robotics.printed_frame | — |
| `robotics.raised_recovery` | articulated, geometry, kinematics, motion | — |
| `robotics.web` | coach_qt, design, guided_calibration_views, online_web, protocol, robot_diagnostics_views, robotics.hybrid, robotics.hybrid_controls, robotics.printed_controls, teach, teach_web | — |
| `session` | articulated, game, geometry, inventory, kinematics, motion, optics, robotics.hybrid, vision | robotics.compound_route, robotics.lateral |
| `teach` | articulated, game, geometry, kinematics, motion, protocol, robotics.hybrid | — |
| `teach_qt` | design, game, teach, viewport | — |
| `teach_web` | teach | — |
| `viewport` | articulated, geometry, kinematics, robotics.hybrid | robotics.overhead, robotics.printed_cad, robotics.printed_frame |
| `views` | session | — |
| `virtual_camera` | geometry, kinematics, optics, viewport, vision | robotics.overhead |
| `vision` | game | — |
| `vision_panel` | autonomy, design, game, live_vision, neural_vision, optics, physical_game, virtual_camera, vision | — |
| `voice` | coach_explain, coach_insight, fair_play | coach |
| `voice_piper` | — | — |
| `voice_qt` | coach_qt, fair_play, voice, voice_piper, voice_recognition, voice_windows | — |
| `voice_recognition` | — | — |
| `voice_windows` | — | — |
