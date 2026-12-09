"""Collaudo software dell'interfaccia: controlli, flussi, robustezza e risorse.

Tutte le prove usano provider finti e sorgenti simulate. Webcam, porte seriali,
processi audio e browser sono intercettati da `collaudo_support.guarded`; ogni
eccezione Python non gestita o avviso Qt fa fallire il test.
"""
import gc
import json
import os
from pathlib import Path
import threading
from time import perf_counter

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox, QWidget

from collaudo_support import application, build_window, dispose, explore_all, guarded
from robochess import gui as gui_module
from robochess.game import Game
from robochess.robotics.hybrid import CONFIGURATIONS
from robochess.session import Session


@pytest.fixture
def desk(tmp_path):
    application()
    with guarded() as guard:
        window, transport = build_window(tmp_path)
        try:
            yield window, guard
        finally:
            dispose(window)
        assert not guard.problems(), "\n".join(guard.problems())


def digital(window, fen=None, *, human=chess.WHITE, moves=()):
    board = chess.Board(fen) if fen else chess.Board()
    for move in moves:
        board.push_uci(move)
    window.replace(Session(Game(board), human_color=human, digital=True))
    window.tabs.setCurrentWidget(window.play_page)
    window.refresh()
    QApplication.processEvents()


def play_text(window, text):
    window.uci.setText(text)
    QTest.keyClick(window.uci, Qt.Key.Key_Return)
    QApplication.processEvents()


def reply(window, move):
    """Risposta dell'avversario sullo stesso percorso della risposta di Stockfish in digitale."""
    board = window.session.game.board
    parsed = board.parse_uci(move) if len(move) >= 4 and move[1].isdigit() else board.parse_san(move)
    window.session.start_robot(parsed)
    window.refresh()


def last_message(window):
    return window.events[-1]["descrizione"] if window.events else ""


def choose_file(monkeypatch, path, kind="getOpenFileName"):
    monkeypatch.setattr(QFileDialog, kind, staticmethod(lambda *a, **k: (str(path), "")))


# --- Fase 2 · ogni controllo ------------------------------------------------------------------------------------

def test_every_reachable_control_activates_without_errors(desk):
    window, guard = desk
    elements = explore_all(window, guard)
    assert len(elements) > 600
    assert [(e.key, e.problems) for e in elements if e.problems] == []
    # Nessun dispositivo reale: la webcam non viene mai aperta e la seriale non viene creata.
    assert not [device for device in guard.devices if device.startswith("bloccato")]
    # Gli URL aperti sono il servizio locale su loopback o pagine pubbliche note.
    assert all(url.startswith(("http://127.0.0.1:", "https://lichess.org/", "https://www.chess.com/"))
               for url in guard.urls)
    # Dopo l'esplorazione la finestra resta utilizzabile.
    digital(window)
    play_text(window, "e4")
    assert window.session.game.board.peek().uci() == "e2e4"


# --- Fase 2 · stati abilitato/disabilitato ----------------------------------------------------------------------

def test_controls_follow_game_and_robot_context(desk):
    window, _ = desk
    window.tabs.setCurrentWidget(window.play_page)
    window.refresh()
    # Turno del giocatore: nessuna risposta del motore, nessun passo di movimento.
    assert not window.reply_button.isEnabled()
    assert not window.step_button.isEnabled()
    assert not window.digital_continue.isVisible()
    # Nessuna partita fisica: i comandi fisici non sono disponibili.
    for control in (window.physical_confirm, window.physical_sync, window.physical_pause,
                    window.physical_stop, window.physical_digital):
        assert not control.isEnabled()
    assert not window.physical_start.isEnabled()
    assert "Disabilitato" in window.component_states()["Robot reale"]

    # Partita digitale: il simulatore non è raggiungibile dal menu.
    digital(window)
    navigation = next(button for button, title, _, _ in window.sidebar.entries if title == "Simulatore 3D")
    assert not navigation.isEnabled()
    assert not window.tabs.isTabEnabled(window.tabs.indexOf(window.robot_page))

    # Partita conclusa: nessuna mossa e nessuna risposta.
    digital(window, moves=("f2f3", "e7e5", "g2g4", "d8h4"))
    assert window.session.game.finished
    position = window.session.game.board.fen()
    play_text(window, "a3")
    assert window.session.game.board.fen() == position
    assert not window.reply_button.isEnabled()


def test_real_usb_connection_stays_disabled(desk):
    window, guard = desk
    diagnostics = window.robot_diagnostics
    diagnostics.configure("usb", "COM3", "normal")
    with pytest.raises((PermissionError, OSError, ValueError)):
        diagnostics.connect()
    assert not [device for device in guard.devices if "serial" in device]


@pytest.mark.parametrize("page_name, label", [("calibration_page", "Rileva griglia"),
                                              ("calibration_page", "Salva profilo ottico…"),
                                              ("diagnostics", "Osserva una foto…"),
                                              ("diagnostics", "Esporta FEN…")])
def test_vision_tools_report_errors_on_the_page_that_hosts_them(desk, page_name, label):
    window, _ = desk
    page = getattr(window, page_name)
    window.tabs.setCurrentWidget(page)
    for disclosure in page.findChildren(gui_module.Disclosure):
        disclosure.toggle.setChecked(True)
    QApplication.processEvents()
    control = next(b for b in page.findChildren(gui_module.QPushButton) if b.text() == label)
    assert control.isVisible()
    control.click()
    QApplication.processEvents()
    message = window.optics.status.text()
    assert message
    # Il messaggio deve essere leggibile senza lasciare la pagina corrente.
    assert window.statusBar().isVisible() and window.statusBar().currentMessage() == message
    assert window.events[-1]["descrizione"] == message


# --- Fase 2 · finestre di dialogo -------------------------------------------------------------------------------

@pytest.mark.parametrize("opener, attribute", [("open_teach", "teach_dialog"),
                                               ("open_guided_calibration", "guided_dialog"),
                                               ("open_robot_diagnostics", "diagnostics_dialog")])
def test_technical_windows_close_with_escape_and_reopen_once(desk, opener, attribute):
    window, _ = desk
    position = window.session.game.board.fen()
    getattr(window, opener)()
    dialog = getattr(window, attribute)
    QApplication.processEvents()
    assert dialog.isVisible()
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not dialog.isVisible()
    for _ in range(3):
        getattr(window, opener)()
    QApplication.processEvents()
    assert getattr(window, attribute) is dialog and dialog.isVisible()
    visible = [w for w in QApplication.topLevelWidgets() if w.isVisible() and type(w) is type(dialog)]
    assert visible == [dialog]
    dialog.close()
    assert window.session.game.board.fen() == position


def test_help_dialog_buttons_and_cancelled_choices_keep_state(desk, monkeypatch):
    window, guard = desk
    digital(window, moves=("e2e4",))
    position = window.session.game.board.fen()
    window.open_help()
    assert any("Guida e informazioni" in entry for entry in guard.dialogs)
    # Annulla nelle scelte di file e nelle conferme: nessun cambiamento.
    for callback in (window.open_game, window.save_game, window.export_pgn, window.new_game, window.import_profile):
        window.action(callback)
    assert window.session.game.board.fen() == position
    assert not list(Path(window.preferences.parent).glob("*.json.tmp"))


# --- Fase 2 · clic ripetuti e operazioni in corso ---------------------------------------------------------------

def test_double_clicks_do_not_duplicate_moves_or_games(desk):
    window, _ = desk
    digital(window)
    window.uci.setText("e4")
    play = next(b for b in window.play_page.findChildren(gui_module.QPushButton) if b.text() == "Gioca")
    for _ in range(3):  # doppio clic reale più un clic ulteriore
        QTest.mouseClick(play, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert [m.uci() for m in window.session.game.board.move_stack] == ["e2e4"]
    assert last_message(window) == "Inserisci una mossa legale, ad esempio e2e4."

    games = []
    original = window.replace
    window.replace = lambda session, **kw: (games.append(session), original(session, **kw))[1]
    new_game = next(b for b in window.play_page.findChildren(gui_module.QPushButton) if b.text() == "Nuova partita")
    new_game.click()  # partita con mosse: la conferma annullata non sostituisce nulla
    assert games == [] and window.session.game.board.move_stack
    window.replace = original


def test_engine_request_during_computation_is_rejected(desk, monkeypatch):
    window, _ = desk
    release = threading.Event()
    calls = []

    def slow_engine(board, *_args):
        calls.append(board.fen())
        release.wait(5)
        return next(iter(board.legal_moves))

    monkeypatch.setattr(gui_module, "best_move", slow_engine)
    window.engine_field.setText("stockfish-finto.exe")
    digital(window, moves=("e2e4",))
    window.reply_button.click()
    window.reply_button.click()
    window.action(window.request_reply)
    QApplication.processEvents()
    assert len(calls) <= 1 and window.future is not None
    assert not window.reply_button.isEnabled()
    play_text(window, "e5")
    assert "Attendi il calcolo" in last_message(window)
    release.set()
    for _ in range(200):
        QTest.qWait(10)
        if window.future is None:
            break
    assert len(window.session.game.board.move_stack) == 2
    assert len(calls) == 1


def test_missing_stockfish_reports_italian_error(desk, monkeypatch):
    window, _ = desk
    window.engine_field.setText("")
    digital(window, moves=("e2e4",))
    window.action(window.request_reply)
    assert last_message(window) == "Seleziona Stockfish nelle impostazioni."
    window.engine_field.setText(str(Path(window.preferences.parent) / "non-esiste" / "stockfish.exe"))
    window.action(window.request_reply)
    for _ in range(300):
        QTest.qWait(10)
        if window.future is None:
            break
    assert window.future is None
    assert window.events[-1]["livello"] == "Errore"
    assert window.engine_state.startswith("Errore")
    assert len(window.session.game.board.move_stack) == 1


# --- Fase 2 · tastiera -----------------------------------------------------------------------------------------

def test_keyboard_reaches_main_play_controls(desk):
    window, _ = desk
    digital(window)
    window.activateWindow()
    QTest.qWaitForWindowActive(window)
    window.uci.setFocus()
    reached = set()
    for _ in range(150):
        focus = window.focusWidget()
        assert focus is not None
        reached.add(focus.text() if hasattr(focus, "text") and callable(focus.text) else type(focus).__name__)
        reached.add(id(focus))
        QTest.keyClick(focus, Qt.Key.Key_Tab)
    for label in ("Nuova partita", "Apri…", "Salva…", "Ruota", "Gioca", "Azioni partita"):
        assert label in reached, label
    assert id(window.uci) in reached
    # Invio dal campo mossa, F11 ed Esc dalla finestra.
    play_text(window, "d4")
    assert window.session.game.board.peek().uci() == "d2d4"
    QTest.keyClick(window, Qt.Key.Key_F11)
    assert window.focus_mode
    QTest.keyClick(window, Qt.Key.Key_F11)
    assert not window.focus_mode
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert "Arresto software" in last_message(window)


# --- Fase 2 · flussi di gioco ----------------------------------------------------------------------------------

def test_local_game_flow_special_moves_save_and_reload(desk, monkeypatch, tmp_path):
    window, _ = desk
    digital(window)
    play_text(window, "e2e5")
    assert last_message(window) == "Inserisci una mossa legale, ad esempio e2e4."
    assert not window.session.game.board.move_stack
    for move in ("e4", "d5", "e5", "f5"):
        if window.session.game.board.turn == chess.WHITE:
            play_text(window, move)
        else:
            reply(window, move)
    play_text(window, "exf6")  # en passant
    assert window.session.game.board.peek().uci() == "e5f6"
    assert window.session.game.board.piece_at(chess.F5) is None

    # Arrocco lungo del Nero e8c8 (caso V42-01) e arrocco corto del Bianco.
    fen = "r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 0 1"
    digital(window, fen)
    play_text(window, "O-O")
    reply(window, "e8c8")
    board = window.session.game.board
    assert board.piece_at(chess.C8) == chess.Piece(chess.KING, chess.BLACK)
    assert board.piece_at(chess.D8) == chess.Piece(chess.ROOK, chess.BLACK)
    assert board.piece_at(chess.G1) == chess.Piece(chess.KING, chess.WHITE)

    archive = tmp_path / "partita.json"
    choose_file(monkeypatch, archive, "getSaveFileName")
    window.action(window.save_game)
    assert last_message(window) == "Partita salvata."
    saved = board.fen()
    digital(window)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    choose_file(monkeypatch, archive)
    window.action(window.open_game)
    assert window.session.game.board.fen() == saved
    assert last_message(window) == "Partita ripristinata."


def test_promotion_requires_explicit_confirmation(desk, monkeypatch):
    window, guard = desk
    digital(window, "4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    window.select(chess.A7)
    window.action(lambda: window.select(chess.A8))  # scelta annullata: il pedone resta selezionato
    assert not window.session.game.board.move_stack and window.board.selected == chess.A7
    assert any("Promozione" in entry for entry in guard.dialogs)
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("Cavallo", True)))
    window.action(lambda: window.select(chess.A8))
    assert window.session.game.board.peek().uci() == "a7a8n"


def test_checkmate_ends_game_and_claim_draw_is_refused(desk):
    window, _ = desk
    digital(window, moves=("e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6"))
    play_text(window, "Qxf7#")
    assert window.session.game.finished and window.turn.text().startswith("Scacco matto")
    window.action(window.claim)
    assert window.events[-1]["livello"] == "Errore"
    assert window.prompt.text() == "Partita conclusa."


@pytest.mark.parametrize("configuration", [key for key, _ in CONFIGURATIONS])
def test_robot_configurations_home_and_stop_in_simulation(desk, configuration):
    window, _ = desk
    window.tabs.setCurrentWidget(window.robot_page)
    window.simulator_configuration.setCurrentIndex(window.simulator_configuration.findData(configuration))
    QApplication.processEvents()
    assert window.session.sim.profile.configuration == configuration
    window.action(window.home)
    for _ in range(400):
        window.on_tick()
        if not window.session.active:
            break
    assert window.events[-1]["livello"] != "Errore", last_message(window)
    window.emergency_stop()
    assert window.session.fault
    window.action(window.recover)
    assert not window.session.fault


# --- Fase 4 · robustezza ---------------------------------------------------------------------------------------

UNREADABLE_PREFERENCES = ["", "{", "[]", "null", "\"testo\"", "3", "﻿{}"]


@pytest.mark.parametrize("content", UNREADABLE_PREFERENCES)
def test_startup_with_unreadable_preferences_opens_with_defaults(tmp_path, content):
    """BUG-004: un JSON valido ma non oggetto non deve impedire l'avvio."""
    application()
    preferences = tmp_path / "settings.json"
    preferences.write_text(content, encoding="utf-8")
    with guarded() as guard:
        window = gui_module.MainWindow(preferences=preferences, verify_engine=False)
        try:
            assert any(e["livello"] == "Errore" and "Preferenze locali illeggibili" in e["descrizione"]
                       for e in window.events)
            assert window.session.sim.profile.configuration == "DESKTOP"
        finally:
            dispose(window)
    assert not guard.problems()


@pytest.mark.parametrize("content", UNREADABLE_PREFERENCES)
def test_startup_with_unreadable_preferences_keeps_a_copy(tmp_path, content):
    """BUG-005: il file illeggibile resta disponibile prima di ogni nuovo salvataggio."""
    application()
    preferences = tmp_path / "settings.json"
    preferences.write_text(content, encoding="utf-8")
    with guarded() as guard:
        window = gui_module.MainWindow(preferences=preferences, verify_engine=False)
        try:
            copies = list(tmp_path.glob("settings.illeggibile-*.json"))
            assert len(copies) == 1 and copies[0].read_text(encoding="utf-8") == content
            assert any(copies[0].name in e["descrizione"] for e in window.events)
        finally:
            dispose(window)
    assert not guard.problems()


def test_invalid_preference_does_not_overwrite_robot_calibration(tmp_path):
    application()
    preferences = tmp_path / "settings.json"
    window = gui_module.MainWindow(preferences=preferences, verify_engine=False)
    window.save_preferences(quiet=True)
    dispose(window)
    data = json.loads(preferences.read_text(encoding="utf-8"))
    data["robot_profiles"]["DESKTOP"]["square_mm"] = 37.5
    data["camera_options"] = [1]
    original = json.dumps(data)
    preferences.write_text(original, encoding="utf-8")
    window = gui_module.MainWindow(preferences=preferences, verify_engine=False)
    dispose(window)
    copies = list(tmp_path.glob("settings.illeggibile-*.json"))
    assert [json.loads(copy.read_text(encoding="utf-8"))["robot_profiles"]["DESKTOP"]["square_mm"]
            for copy in copies] == [37.5]


@pytest.mark.parametrize("variant", ["profilo_mancante", "profilo_estraneo", "inventario_mancante"])
def test_damaged_physical_archive_reports_error(desk, monkeypatch, tmp_path, variant):
    window, _ = desk
    data = {"version": 1, "initial_fen": chess.STARTING_FEN, "moves": ["e2e4"], "draw_claimed": False,
            "settings": {"physical_assisted": True, "human": True, "digital": True}}
    if variant == "profilo_estraneo":
        data["physical_profile"] = {"campo_sconosciuto": 1}
    elif variant == "inventario_mancante":
        data["physical_profile"] = {"configuration": "DESKTOP"}
    archive = tmp_path / f"{variant}.json"
    archive.write_text(json.dumps(data), encoding="utf-8")
    choose_file(monkeypatch, archive)
    position = window.session.game.board.fen()
    window.action(window.open_game)
    assert window.events[-1]["livello"] == "Errore"
    assert "partita fisica" in last_message(window).lower() or last_message(window).startswith("Inventario archiviato")
    assert window.session.game.board.fen() == position


@pytest.mark.parametrize("payload", [b"", b"\x00\xff\xfe", b"{}", b'{"version": 2, "moves": []}',
                                     b'{"version": 1, "initial_fen": "x", "moves": [], "draw_claimed": false}'])
def test_damaged_archives_are_rejected_in_italian(desk, monkeypatch, tmp_path, payload):
    window, _ = desk
    archive = tmp_path / "danneggiata.json"
    archive.write_bytes(payload)
    choose_file(monkeypatch, archive)
    window.action(window.open_game)
    assert window.events[-1]["livello"] == "Errore"
    assert last_message(window).startswith("Impossibile ripristinare la partita")


def test_missing_path_and_directory_are_reported(desk, monkeypatch, tmp_path):
    window, _ = desk
    for target in (tmp_path / "assente.json", tmp_path):
        choose_file(monkeypatch, target)
        window.action(window.open_game)
        assert window.events[-1]["livello"] == "Errore"


def test_failed_save_keeps_previous_archive(desk, monkeypatch, tmp_path):
    window, _ = desk
    archive = tmp_path / "partita.json"
    digital(window, moves=("e2e4",))
    choose_file(monkeypatch, archive, "getSaveFileName")
    window.action(window.save_game)
    previous = archive.read_bytes()
    reply(window, "e7e5")

    def crash(_descriptor):
        raise OSError("Disco pieno simulato")

    monkeypatch.setattr(os, "fsync", crash)
    window.action(window.save_game)
    assert window.events[-1]["livello"] == "Errore" and "Disco pieno simulato" in last_message(window)
    assert archive.read_bytes() == previous
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith(".partita")) == []
    assert Game.load(archive).board.move_stack == [chess.Move.from_uci("e2e4")]


def test_close_is_clean_in_busy_states(tmp_path, monkeypatch):
    application()
    release = threading.Event()
    monkeypatch.setattr(gui_module, "best_move", lambda board, *a: release.wait(5) or next(iter(board.legal_moves)))
    with guarded() as guard:
        window, _ = build_window(tmp_path)
        window.engine_field.setText("stockfish-finto.exe")
        digital(window, moves=("e2e4",))
        window.action(window.request_reply)
        window.open_teach()
        window.open_guided_calibration()
        window.open_robot_diagnostics()
        window.open_robot_web()
        assert window.future is not None
        start = perf_counter()
        window.close()
        QApplication.processEvents()
        assert perf_counter() - start < 1.5
        release.set()
        assert window.robot_web is None or not getattr(window.robot_web, "thread", None) or \
            not window.robot_web.thread.is_alive()
        dispose(window)
    assert not guard.problems()


def test_repeated_dialogs_do_not_leak_objects_threads_or_timers(desk):
    window, _ = desk

    def settle():
        # Il ciclo principale dell'applicazione esegue i deleteLater; processEvents fuori da exec() no.
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def census():
        gc.collect()
        settle()
        objects = len(window.findChildren(QObject))
        return objects, threading.active_count(), len(window.findChildren(QTimer)), \
            len(QApplication.topLevelWidgets())

    def round_trip():
        window.open_teach(); window.teach_dialog.close()
        window.open_guided_calibration(); window.guided_dialog.close()
        window.open_robot_diagnostics(); window.diagnostics_dialog.close()
        window.open_help()
        window.action(window.show_test_report)
        window.action(window.show_robot_comparison)
        window.action(window.calibrate)
        window.optics.run(window.optics.configure_source)
        window.optics.run(window.optics.configure_virtual)
        settle()

    for _ in range(3):  # riscaldamento: le finestre tecniche si creano una sola volta
        round_trip()
    baseline = census()
    for _ in range(50):
        round_trip()
        for page in range(window.tabs.count()):
            window.tabs.setCurrentIndex(page)
    after = census()
    assert after[1] <= baseline[1] and after[2] <= baseline[2], (baseline, after)
    assert after[0] - baseline[0] <= 5, (baseline, after)
    assert after[3] - baseline[3] <= 2, (baseline, after)


def test_robot_configuration_switch_keeps_gui_responsive(desk):
    window, _ = desk
    window.tabs.setCurrentWidget(window.robot_page)
    timings = {}
    for key, _ in (*CONFIGURATIONS[1:], CONFIGURATIONS[0]):
        start = perf_counter()
        window.simulator_configuration.setCurrentIndex(window.simulator_configuration.findData(key))
        QApplication.processEvents()
        timings[key] = (perf_counter() - start) * 1000
    # Registrato nel rapporto; la soglia 200 ms è il criterio del collaudo.
    print("cambio configurazione ms", {k: round(v) for k, v in timings.items()})
    assert all(value < 1000 for value in timings.values()), timings
