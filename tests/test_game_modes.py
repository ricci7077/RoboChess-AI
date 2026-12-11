"""Modalità di gioco (senza robot / con robot), finestra «Nuova partita» e difficoltà nella finestra principale.

Motore sostituito da una funzione che registra la forza richiesta; nessun dispositivo, rete o archivio personale.
"""
from __future__ import annotations

import json
import os
import sqlite3
from time import monotonic

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

import robochess.gui as gui_module
import robochess.session as session_module
from robochess import archive_db
from robochess.archive_store import ArchiveStore
from robochess.desktop_state import ChessClock
from robochess.difficulty import EXPERIMENTAL, NATIVE, UNLIMITED, Strength, resolve
from robochess.fair_play import FairPlayError, fair_play
from robochess.game_modes import DIGITAL, PHYSICAL, ROBOT, GameConfig
from robochess.gui import MainWindow, startup_digital
from robochess.new_game_qt import NewGameDialog
from robochess.robotics.hybrid import LATERAL
from robochess.session import Session


def pump(app, condition=lambda: False, timeout=6.0):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
    return condition()


class Engine:
    """Sostituisce `best_move`: registra la forza richiesta e gioca mosse scelte dalla prova."""

    def __init__(self, replies=()):
        self.replies = list(replies)
        self.strengths = []
        self.states = []

    def __call__(self, board, executable, seconds=.25, strength=20, *args, **kwargs):
        self.strengths.append(strength)
        self.states.append(kwargs["rng"].getstate() if "rng" in kwargs else None)
        if self.replies:
            return board.parse_uci(self.replies.pop(0))
        return sorted(board.legal_moves, key=lambda move: move.uci())[0]


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    win = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False, startup_from_preferences=True)
    win.engine_field.setText("stockfish-prova")
    win.resize(1366, 768)
    win.show()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


@pytest.fixture
def no_robotics(monkeypatch):
    """Ogni ingresso nella robotica del banco fa fallire la prova."""
    calls = []

    def forbidden(name):
        def call(*args, **kwargs):
            calls.append(name)
            raise AssertionError(f"robotica invocata in modalità digitale: {name}")
        return call

    monkeypatch.setattr(session_module, "Simulator", forbidden("Simulator"))
    monkeypatch.setattr(session_module.ArmModel, "inverse", forbidden("ArmModel.inverse"))
    monkeypatch.setattr(session_module, "resolve_move", forbidden("resolve_move"))
    monkeypatch.setattr(gui_module, "resolve_move", forbidden("resolve_move"))
    monkeypatch.setattr(session_module, "plan_route", forbidden("plan_route"))
    monkeypatch.setattr(session_module, "obstacle_check", forbidden("obstacle_check"))
    return calls


def accept_dialog(monkeypatch, configure=lambda dialog: None):
    """Conferma la finestra «Nuova partita» dopo averla configurata come farebbe l'utilizzatore."""
    seen = []

    def exec_(dialog):
        seen.append(dialog)
        configure(dialog)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", exec_)
    return seen


def play(app, window, uci):
    window.uci.setText(uci)
    window.action(window.submit_text)
    pump(app, lambda: window.future is None and not window.session.active, 3)


# Nuova installazione e preferenze ------------------------------------------------------------------------------

def test_new_installation_starts_without_robot_and_without_robotic_computation(app, tmp_path, no_robotics):
    assert startup_digital(tmp_path / "assente.json") is True
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False, startup_from_preferences=True)
    try:
        assert window.session.digital and not window.session.robotics_ready
        assert window.next_config().mode == DIGITAL
        assert window.mode_label.text().startswith("Senza robot")
        for index in range(window.tabs.count()):
            if window.tabs.isTabEnabled(index):
                window.tabs.setCurrentIndex(index)
                window.refresh()
        assert not window.session.robotics_ready and no_robotics == []
    finally:
        window.close()
        app.processEvents()


def test_previous_preferences_keep_their_mode_and_skill_without_inventing_an_elo(app, tmp_path):
    legacy = {"digital": False, "skill": 7, "mode": 1, "minutes": 5}
    config, notes = GameConfig.from_preferences(legacy)
    assert (config.mode, config.level, config.legacy_skill, config.color, config.minutes) == (
        ROBOT, "legacy", 7, "black", 5) and notes == []
    assert startup_digital_from(tmp_path, legacy) is False
    assert GameConfig.from_preferences({"skill": 20})[0].level == "maximum"
    broken, notes = GameConfig.from_preferences({"new_game": {"mode": "volo", "level": "x", "minutes": -3,
                                                              "color": "black"}})
    assert (broken.mode, broken.level, broken.minutes, broken.color) == (DIGITAL, "intermediate", 0, "black")
    assert len(notes) == 3
    strength = Strength.legacy(7)
    assert strength.elo is None and "7/20" in strength.label


def startup_digital_from(tmp_path, value):
    path = tmp_path / "vecchie.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    return startup_digital(path)


def test_choices_are_remembered_and_unknown_preference_keys_are_kept(app, window, monkeypatch, tmp_path):
    def configure(dialog):
        dialog.difficulty.set_choice("custom", 1150)
        dialog.color_buttons["black"].setChecked(True)
        dialog.select_time(15, 10)
        dialog.coach.setChecked(True)

    accept_dialog(monkeypatch, configure)
    monkeypatch.setattr(gui_module, "best_move", Engine())
    window.preferences.write_text(json.dumps({**json.loads(window.preferences.read_text(encoding="utf-8")),
                                              "chiave_futura": 1}) if window.preferences.exists()
                                  else json.dumps({"chiave_futura": 1}), encoding="utf-8")
    window.action(window.open_new_game)
    saved = json.loads(window.preferences.read_text(encoding="utf-8"))
    assert saved["chiave_futura"] == 1
    assert saved["new_game"] == {**GameConfig().to_preferences(), "level": "custom", "custom_elo": 1150,
                                 "color": "black", "minutes": 15, "increment": 10, "coach": True}
    reopened = MainWindow(preferences=window.preferences, verify_engine=False)
    try:
        config = reopened.next_config()
        assert (config.level, config.custom_elo, config.color, config.minutes, config.increment, config.coach) == (
            "custom", 1150, "black", 15, 10, True)
    finally:
        reopened.close()
        app.processEvents()


# Partita digitale -----------------------------------------------------------------------------------------------

def test_digital_game_uses_only_chess_rules_and_stockfish(app, window, monkeypatch, no_robotics):
    engine = Engine(["e7e5", "b8c6"])
    monkeypatch.setattr(gui_module, "best_move", engine)
    accept_dialog(monkeypatch, lambda dialog: dialog.difficulty.set_choice("expert", 1500))
    window.action(window.open_new_game)
    assert window.session.digital and not window.session.robotics_ready
    assert window.session.game.settings["opponent"] == resolve("expert").to_settings()
    assert "Esperto — 2000 Elo" in window.local_difficulty.text()
    play(app, window, "e2e4")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 2)
    play(app, window, "g1f3")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 4)
    # La forza scelta arriva davvero al motore, non solo all'etichetta.
    assert engine.strengths == [resolve("expert")] * 2
    assert not window.session.robotics_ready and no_robotics == []
    # Archivio: modalità digitale e livello con Elo obiettivo.
    window.archive.flush_local()
    row = pump_row(app, window)
    assert (row["mode"], row["engine_level"], row["engine_elo"], row["engine_strength"]) == (
        "digital", "expert", 2000, NATIVE)
    assert row["robot_configuration"] is None and row["extra"]["engine"]["search"]["uci_elo"] == 2000


def pump_row(app, window, condition=lambda row: True):
    def latest(store):
        rows = store.query()
        return store.game(rows[0]["id"]) if rows else None

    result = {}

    def ready():
        result["row"] = window.archive.service.submit(latest).result(10)
        return result["row"] is not None and condition(result["row"])

    assert pump(app, ready, 8)
    return result["row"]


def test_digital_promotions_ignore_the_physical_inventory(app, window, no_robotics):
    window.automatic.setChecked(False)
    board = chess.Board("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    game = gui_module.Game(board, settings={"human": chess.WHITE, "clock": 0})
    window.replace(Session(game, window.session.profile, chess.WHITE, digital=True))
    for piece in "qrbn":
        trial = board.copy()
        move = chess.Move.from_uci(f"a7a8{piece}")
        assert move in trial.legal_moves
    play(app, window, "a7a8n")
    assert window.session.game.board.piece_at(chess.A8) == chess.Piece(chess.KNIGHT, chess.WHITE)
    assert no_robotics == []


def test_black_with_stockfish_moving_first_and_increment_clock(app, window, monkeypatch):
    engine = Engine(["d2d4"])
    monkeypatch.setattr(gui_module, "best_move", engine)

    def configure(dialog):
        dialog.color_buttons["black"].setChecked(True)
        dialog.select_time(15, 10)
        dialog.difficulty.set_choice("maximum", 1500)

    accept_dialog(monkeypatch, configure)
    window.action(window.open_new_game)
    assert window.session.human_color == chess.BLACK
    assert pump(app, lambda: [m.uci() for m in window.session.game.board.move_stack] == ["d2d4"])
    assert engine.strengths == [resolve("maximum")]
    assert window.board.white_at_bottom() is False
    assert (window.clock.initial, window.clock.increment) == (900, 10)
    assert "Forza non limitata" in window.local_difficulty.text()


def test_clock_increment_is_added_to_the_player_who_moved():
    clock = ChessClock.from_settings({"clock": 60, "increment": 5})
    clock.update(chess.WHITE, True, now=0.)
    clock.update(chess.WHITE, True, now=10.)
    assert clock.remaining == [60., 50.]
    clock.update(chess.BLACK, False, now=10.)
    assert clock.remaining == [60., 55.]
    with pytest.raises(ValueError):
        ChessClock.from_settings({"clock": 0, "increment": 5})


# Partita con robot simulato --------------------------------------------------------------------------------------

def test_robot_mode_uses_the_chosen_configuration_and_the_planner(app, window, monkeypatch):
    def configure(dialog):
        dialog.with_robot.setChecked(True)
        dialog.configuration.setCurrentIndex(dialog.configuration.findData(LATERAL))

    accept_dialog(monkeypatch, configure)
    window.action(window.open_new_game)
    assert not window.session.digital and window.session.robotics_ready
    assert window.session.profile.configuration == LATERAL
    assert window.mode_label.text().startswith("Con robot")
    assert "Laterale" in window.local_difficulty.toolTip()
    assert window.next_config().mode == ROBOT


def test_switching_from_simulation_to_digital_keeps_confirmed_moves(app, window, monkeypatch):
    accept_dialog(monkeypatch, lambda dialog: dialog.with_robot.setChecked(True))
    window.automatic.setChecked(False)
    window.action(window.open_new_game)
    session = window.session
    session.game.commit(chess.Move.from_uci("e2e4"))
    # Mossa simulata in corso, non confermata: non deve passare nella partita digitale.
    window.future = window.executor.submit(lambda: chess.Move.from_uci("e7e5"))
    window.clock.remaining = [500., 480.]
    keep = window.clock
    window.action(window.continue_digital)
    assert window.session.digital and window.session.game is session.game
    assert [m.uci() for m in window.session.game.board.move_stack] == ["e2e4"]
    assert window.future is None and window.clock is keep and window.clock.remaining == [500., 480.]
    assert window.session.game.settings["game_mode"] == DIGITAL
    assert window.session.game.settings["mode_changes"] == [{"ply": 1, "from": ROBOT, "to": DIGITAL}]
    assert window.mode_label.text().startswith("Senza robot")


def test_new_game_can_change_mode_without_restarting(app, window, monkeypatch, no_robotics):
    choices = iter([lambda d: None, lambda d: d.with_robot.setChecked(True)])
    accept_dialog(monkeypatch, lambda dialog: next(choices)(dialog))
    window.automatic.setChecked(False)
    window.action(window.open_new_game)
    assert window.session.digital and not window.session.robotics_ready
    monkeypatch.undo()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    accept_dialog(monkeypatch, lambda dialog: dialog.with_robot.setChecked(True))
    window.action(window.open_new_game)
    assert not window.session.digital and window.session.robotics_ready


def test_physical_mode_never_starts_the_webcam(app, window, monkeypatch):
    accept_dialog(monkeypatch, lambda dialog: dialog.board_kind.setCurrentIndex(
        dialog.board_kind.findData(PHYSICAL)))
    started = []
    monkeypatch.setattr(window.optics, "start_camera", lambda *a, **k: started.append(1), raising=False)
    window.action(window.open_new_game)
    assert window.tabs.currentWidget() is window.optics and not window.optics.live and started == []
    assert window.next_config().mode == PHYSICAL and "webcam" in window.statusBar().currentMessage()


# Difficoltà durante la partita --------------------------------------------------------------------------------

def test_changing_level_during_a_game_marks_it_variable(app, window, monkeypatch):
    engine = Engine(["e7e5", "g8f6"])
    monkeypatch.setattr(gui_module, "best_move", engine)
    accept_dialog(monkeypatch, lambda dialog: dialog.difficulty.set_choice("casual", 1500))
    window.action(window.open_new_game)
    play(app, window, "e2e4")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 2)
    window.apply_difficulty_change(resolve("first_steps"), ("first_steps", 1500, None))
    play(app, window, "d2d4")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 4)
    assert engine.strengths == [resolve("casual"), resolve("first_steps")]
    changes = window.session.game.settings["difficulty_changes"]
    assert changes == [{"ply": 2, "from": resolve("casual").to_settings(), "to": resolve("first_steps").to_settings()}]
    assert "difficoltà variabile" in window.local_difficulty.text()
    window.archive.flush_local()
    row = pump_row(app, window, lambda row: row["ply_count"] == 4)
    assert (row["engine_strength"], row["engine_elo"], row["engine_level"]) == ("variable", None, "variable")


def test_experimental_levels_use_a_reproducible_seed_recorded_in_the_archive(app, window, monkeypatch):
    import random

    engine = Engine(["e7e5", "b8c6"])
    monkeypatch.setattr(gui_module, "best_move", engine)
    accept_dialog(monkeypatch, lambda dialog: dialog.difficulty.set_choice("first_steps", 1500))
    window.action(window.open_new_game)
    play(app, window, "e2e4")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 2)
    play(app, window, "g1f3")
    assert pump(app, lambda: len(window.session.game.board.move_stack) == 4)
    seed = window.session.game.settings["engine_seed"]
    assert engine.states == [random.Random(f"{seed}:1").getstate(), random.Random(f"{seed}:3").getstate()]
    window.archive.flush_local()
    row = pump_row(app, window, lambda row: row["ply_count"] == 4)
    assert row["extra"]["engine"]["seed"] == seed and row["engine_strength"] == EXPERIMENTAL
    assert row["extra"]["engine"]["search"]["multipv"] == 8


def test_fair_play_blocks_the_new_game_dialog_and_level_change(app, window, monkeypatch):
    opened = accept_dialog(monkeypatch)
    owner = object()
    fair_play.set(owner, True)
    try:
        with pytest.raises(FairPlayError):
            window.open_new_game()
        with pytest.raises(FairPlayError):
            window.change_difficulty()
        app.processEvents()
        assert not window.local_difficulty.isVisible() and not window.level_button.isVisible()
    finally:
        fair_play.set(owner, False)
    assert opened == []


# Finestra «Nuova partita» ----------------------------------------------------------------------------------------

def test_dialog_shows_name_and_elo_and_validates_custom_values(app, window):
    dialog = NewGameDialog(window.next_config(), window.engine_caps, window, engine_name="Stockfish 19")
    try:
        texts = [dialog.difficulty.level.itemText(index) for index in range(dialog.difficulty.level.count())]
        assert "Intermedio — 1600 Elo" in texts and "Primi passi — ~800 Elo (sperimentale)" in texts
        assert "Stockfish al massimo — Forza non limitata" in texts
        dialog.difficulty.set_choice("custom", 1000)
        assert dialog.difficulty.custom.isVisibleTo(dialog)
        assert "indicativo" in dialog.difficulty.target.text() and "sperimentale" in dialog.difficulty.note.text()
        dialog.difficulty.elo.setValue(2450)
        assert dialog.difficulty.slider.value() == 2450 and dialog.difficulty.strength().kind == NATIVE
        assert dialog.difficulty.target.text() == "Forza obiettivo: 2450 Elo"
        dialog.difficulty.set_choice("first_steps", 1500)
        assert dialog.difficulty.strength().kind == EXPERIMENTAL
        dialog.difficulty.set_choice("maximum", 1500)
        assert dialog.difficulty.strength().kind == UNLIMITED
        assert dialog.summary.text().startswith("Stockfish 19 · Stockfish al massimo")
        dialog.time.setCurrentIndex(dialog.time.count() - 1)
        assert dialog.custom_time.isVisibleTo(dialog)
        dialog.minutes.setValue(7)
        dialog.increment.setValue(3)
        assert (dialog.config().minutes, dialog.config().increment) == (7, 3)
        dialog.without_robot.setChecked(True)
        assert "nessun braccio" in dialog.mode_note.text()
        dialog.with_robot.setChecked(True)
        assert "Nessun comando al robot reale" in dialog.mode_note.text()
        assert dialog.configuration.isEnabled() and not dialog.board_kind.isEnabled()
    finally:
        dialog.deleteLater()


def test_cancel_keeps_the_current_game(app, window, monkeypatch):
    monkeypatch.setattr(NewGameDialog, "exec", lambda dialog: QDialog.DialogCode.Rejected)
    window.session.game.commit(chess.Move.from_uci("e2e4"))
    game = window.session.game
    window.action(window.open_new_game)
    assert window.session.game is game and len(game.board.move_stack) == 1


@pytest.mark.parametrize("size", [(1280, 720), (1366, 768), (1920, 1080)])
def test_dialog_layout_has_no_defects(app, window, size):
    from collaudo_grafica_support import layout_findings

    for theme in range(window.appearance.count()):
        window.appearance.setCurrentIndex(theme)
        window.resize(*size)
        dialog = NewGameDialog(window.next_config(), window.engine_caps, window)
        try:
            for setup in (lambda: None, lambda: dialog.with_robot.setChecked(True),
                          lambda: dialog.difficulty.set_choice("custom", 900)):
                setup()
                dialog.show()
                app.processEvents()
                assert dialog.height() <= window.screen().availableGeometry().height()
                findings = [str(item) for item in layout_findings(dialog)]
                assert findings == [], (size, theme, findings)
        finally:
            dialog.close()
            dialog.deleteLater()
    window.appearance.setCurrentIndex(0)


# Archivio ----------------------------------------------------------------------------------------------------

def test_schema_three_archive_migrates_to_four_keeping_old_games(tmp_path):
    from test_analysis_store import schema_two

    path = tmp_path / "archivio.sqlite3"
    ids = schema_two(path)
    connection = archive_db.connect(path)
    archive_db.migrate(connection, migrations=archive_db.MIGRATIONS[:3])
    connection.close()
    store = ArchiveStore.open(path, backups=tmp_path / "backups")
    try:
        assert archive_db.schema_version(store.connection) == archive_db.SCHEMA_VERSION == 4
        assert list((tmp_path / "backups").glob("archivio-pre-migrazione-v3-*.sqlite3"))
        old = store.game(ids[0])
        assert (old["engine_level"], old["engine_elo"], old["engine_strength"], old["robot_configuration"]) == (
            None, None, None, None)
        assert archive_db.integrity_check(store.connection) == []
    finally:
        store.close()
    raw = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError):
        raw.execute("UPDATE games SET engine_strength = 'inventato' WHERE id = ?", (ids[0],))
    raw.close()


def test_statistics_keep_native_experimental_unlimited_and_legacy_levels_apart(tmp_path):
    from robochess.archive_recorder import local_snapshot, record_from_local
    from robochess.archive_stats import ArchiveStatistics
    from robochess.game import Game

    store = ArchiveStore.open(tmp_path / "archivio.sqlite3", backups=tmp_path / "backups")
    try:
        def finished(result_moves, human, strength=None, skill=None, changes=()):
            game = Game()
            for uci in result_moves:
                game.commit(chess.Move.from_uci(uci))
            engine = None if strength is None else {"name": "Stockfish 19", "strength": strength.to_settings(),
                                                    "search": {}, "changes": list(changes)}
            snapshot = local_snapshot(game, human=human, mode="digital", engine_skill=skill, profile_id=None,
                                      profile_name=None, session="s", engine=engine)
            store.save(record_from_local(snapshot))

        mate = ("f2f3", "e7e5", "g2g4", "d8h4")  # il Nero dà matto
        finished(mate, chess.BLACK, resolve("intermediate"))
        finished(mate, chess.WHITE, resolve("intermediate"))
        finished(mate, chess.BLACK, resolve("first_steps"))
        finished(mate, chess.BLACK, resolve("maximum"))
        finished(mate, chess.BLACK, skill=7)
        finished(mate, chess.BLACK, resolve("casual"), changes=[{"ply": 1}])
        levels = ArchiveStatistics(store).against_levels()
        summary = {(entry["kind"], entry["elo"]): entry for entry in levels}
        assert [entry["kind"] for entry in levels] == ["experimental", "native", "unlimited", "variable", "skill"]
        native = summary[("native", 1600)]
        assert (native["total"], native["wins"], native["losses"]) == (2, 1, 1)
        assert native["black"]["wins"] == 1 and native["white"]["losses"] == 1
        assert summary[("skill", None)]["skill"] == 7
        assert ArchiveStatistics(store).report()["levels"] == levels
    finally:
        store.close()
