"""Interfaccia dell'archivio nella finestra principale, con dati sintetici e senza rete né dispositivi."""
from __future__ import annotations

import os
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from robochess.archive_store import ArchiveStore
from robochess.design import THEMES
from robochess.fair_play import fair_play
from robochess.gui import MainWindow
from scripts.archive_synthetic import synthetic_records


def pump(app, condition=lambda: False, timeout=6.0):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        app.processEvents()
        if condition():
            return True
    return condition()


@pytest.fixture
def desktop(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    window.automatic.setChecked(False)
    window.resize(1366, 768)
    window.show()
    pump(app, lambda: window.archive.profiles is not None, 1)
    yield app, window
    window.close()
    app.processEvents()


def run(window, fn):
    return window.archive.service.submit(fn).result(10)


def fill(window, count=120):
    def build(store: ArchiveStore):
        profile = store.create_profile("Sintetico Utente")
        for platform in ("lichess", "chesscom"):
            store.link_account(profile, platform, "sintetico_utente")
        store.set_active_profile(profile)
        store.save_many([record.with_changes(profile_id=profile) for record in synthetic_records(count)])
        return profile

    profile = run(window, build)
    window.archive.reload_profiles()
    return profile


def test_archive_lives_in_the_local_folder_and_sidebar(desktop, tmp_path):
    app, window = desktop
    assert window.archive.service.path == tmp_path / "archive" / "robochess-archive.sqlite3"
    titles = [title for _, title, _, _ in window.sidebar.entries]
    for title in ("Le mie partite", "Statistiche", "Profili giocatori", "Importa partite"):
        assert title in titles
    for page in window.archive.pages:
        window.tabs.setCurrentWidget(page)
        app.processEvents()
    page = window.archive.games_page
    window.tabs.setCurrentWidget(page)
    assert pump(app, lambda: page.empty.isVisible())
    assert "non contiene ancora partite" in page.empty.text()


def test_windows_without_preferences_use_a_temporary_archive():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(verify_engine=False)
    folder = window.archive.temporary
    assert folder is not None and str(window.archive.service.path).startswith(str(folder))
    window.close()
    app.processEvents()
    assert not folder.exists()


def test_local_game_is_saved_listed_replayed_and_resumed(desktop):
    app, window = desktop
    game = window.session.game
    for uci in ("e2e4", "e7e5", "g1f3"):
        game.commit(chess.Move.from_uci(uci))
    assert pump(app, lambda: run(window, lambda store: store.count()) == 1)
    page = window.archive.games_page
    window.tabs.setCurrentWidget(page)
    assert pump(app, lambda: page.current is not None)
    row = page.current
    assert row["completion"] == "in_progress" and row["moves"] == ("e2e4", "e7e5", "g1f3")
    # La partita iniziale non aveva un avversario fissato: riceve il livello scelto, con il suo Elo obiettivo.
    strength = window.difficulty.strength()
    assert (row["engine_level"], row["engine_elo"], row["engine_strength"]) == (
        strength.level, strength.elo, strength.kind)
    page.replay_current()
    replay = page.replay
    assert page.stack.currentWidget() is replay and replay.ply == 3
    replay.go_start()
    assert replay.board.analysis_board.fen() == chess.STARTING_FEN and not replay.back.isEnabled()
    replay.step_forward()
    assert replay.board.analysis_board.move_stack[-1].uci() == "e2e4"
    replay.toggle_play()
    assert replay.timer.isActive()
    replay.speed.setValue(10)
    assert replay.timer.interval() == 300
    assert pump(app, lambda: replay.ply == 3, 4) and not replay.timer.isActive()
    orientation = replay.board.white_at_bottom()
    replay.rotate()
    assert replay.board.white_at_bottom() != orientation
    # The live game is untouched by the replay.
    assert len(window.session.game.board.move_stack) == 3
    page.show_list()
    # Replacing the game marks it interrupted; it can be resumed with the same archive entry.
    window.can_replace = lambda: True
    window.new_game()
    assert pump(app, lambda: run(window, lambda store: store.game(row["id"]))["completion"] == "interrupted")
    stored = run(window, lambda store: store.game(row["id"]))
    window.resume_archived_game(stored)
    assert [move.uci() for move in window.session.game.board.move_stack] == ["e2e4", "e7e5", "g1f3"]
    window.session.game.commit(chess.Move.from_uci("b8c6"))
    assert pump(app, lambda: run(window, lambda store: store.game(row["id"]))["ply_count"] == 4)
    assert run(window, lambda store: store.count()) == 1


def test_filters_paging_export_and_delete(desktop, tmp_path, monkeypatch):
    app, window = desktop
    fill(window, 260)
    page = window.archive.games_page
    window.tabs.setCurrentWidget(page)
    assert pump(app, lambda: page.model.total == 260)
    assert len(page.model.rows) == 100 and page.model.canFetchMore()
    page.model.fetchMore()
    assert pump(app, lambda: len(page.model.rows) == 200)
    index = page.filters.platform.findData("lichess")
    page.filters.platform.setCurrentIndex(index)
    lichess = run(window, lambda store: store.count(page.filters.selection()))
    assert pump(app, lambda: page.model.total == lichess) and 0 < lichess < 260
    assert all(row["platform"] == "lichess" for row in page.model.rows)
    page.filters.reset()
    assert pump(app, lambda: page.model.total == 260)
    target = tmp_path / "esportate.pgn"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(target), ""))
    page.export(selected=False)
    assert pump(app, lambda: target.exists() and target.read_text(encoding="utf-8").count("[Event ") == 260)
    page.table.selectAll()
    app.processEvents()
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.No)
    page.delete_selected()
    app.processEvents()
    assert run(window, lambda store: store.count()) == 260
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    selected = len(page.selected_ids())
    page.delete_selected()
    assert pump(app, lambda: run(window, lambda store: store.count()) == 260 - selected)


def test_statistics_dashboard_profiles_and_themes(desktop):
    app, window = desktop
    profile = fill(window, 200)
    stats = window.archive.stats_page
    window.tabs.setCurrentWidget(stats)
    assert pump(app, lambda: stats.report is not None and stats.filters.profile.currentData() == profile)
    summary = stats.report["summary"]
    assert int(stats.cards["total"].text()) == summary["total"] > 0
    assert stats.series.count() >= 1 and stats.rating_chart.points
    assert "rating prima di ciascuna partita" in stats.rating_info.text()
    assert stats.openings.rowCount() > 0
    for index in range(window.appearance.count()):
        window.appearance.setCurrentIndex(index)
        app.processEvents()
        theme = THEMES[window.appearance.currentText()]
        assert all(chart.theme is theme for chart in stats.charts)
        for chart in stats.charts:
            assert not chart.grab().isNull()
    # Clicking an opening opens the filtered list.
    stats.open_opening(stats.openings.model().index(0, 0))
    page = window.archive.games_page
    assert window.tabs.currentWidget() is page and page.filters.opening_id is not None
    assert pump(app, lambda: page.model.total == stats.report["openings"][0]["total"])
    window.tabs.setCurrentWidget(window.dashboard)
    panel = window.archive.dashboard_panel
    assert pump(app, lambda: "partite archiviate" in panel.summary.text())
    assert "Sintetico Utente" in panel.summary.text() and panel.recent.text()
    profiles = window.archive.profiles_page
    window.tabs.setCurrentWidget(profiles)
    assert pump(app, lambda: profiles.list.count() == 1 and profiles.accounts.count() == 2)


def test_fair_play_locks_archive_pages_and_voice(desktop):
    app, window = desktop
    fill(window, 30)
    page = window.archive.games_page
    window.tabs.setCurrentWidget(page)
    assert pump(app, lambda: page.model.total == 30)
    owner = object()
    spoken = []
    window.voice_panel.enabled.setChecked(True)
    window.voice_panel.play_next = lambda: spoken.append(list(window.voice_panel.queue))
    fair_play.set(owner, True)
    try:
        window.online_safety(True)
        assert page.stack.currentWidget() is page.locked and not page.model.rows
        assert window.archive.stats_page.stack.currentWidget() is window.archive.stats_page.locked
        assert window.archive.import_page.stack.currentWidget() is window.archive.import_page.locked
        assert window.archive.profiles_page.stack.currentWidget() is window.archive.profiles_page.locked
        errors = []
        window.archive.client.call(lambda store: store.count(), done=errors.append, failed=errors.append,
                                   guarded=True)
        assert pump(app, lambda: errors) and "FAIR PLAY" in str(errors[0])
        window.archive.speak_game({"white_name": "A", "black_name": "B", "completion": "completed",
                                   "user_outcome": "win", "result": "1-0", "ply_count": 10})
        assert not window.voice_panel.queue
        window.archive.open_in_coach({"id": 1, "initial_fen": None, "moves": ("e2e4",)}, 1)
        assert window.coach.review_archive is None
        # Passive saving of the local game stays active.
        window.session.game.commit(chess.Move.from_uci("d2d4"))
        assert pump(app, lambda: run(window, lambda store: store.count()) == 31)
    finally:
        fair_play.set(owner, False)
        window.online_safety(False)
    assert pump(app, lambda: page.stack.currentIndex() == 0 and page.model.total == 31)


def test_coach_review_and_analysis_storage(desktop):
    app, window = desktop
    fill(window, 20)
    game = run(window, lambda store: store.game(store.ids()[0]))
    window.archive.open_in_coach(game, len(game["moves"]))
    assert window.tabs.currentWidget() is window.coach and window.coach.review_archive is not None
    assert [move.uci() for move in window.coach.review_archive.move_stack] == list(game["moves"])
    board = window.coach.review_archive.copy()
    best = chess.Move.from_uci(next(iter(board.legal_moves)).uci()) if not board.is_game_over() else None
    if best is None:
        board.pop()
        best = next(iter(board.legal_moves))
    score = SimpleNamespace(white=lambda: SimpleNamespace(score=lambda: 35, mate=lambda: None))
    analysis = SimpleNamespace(candidates=(SimpleNamespace(pv=(best,), score=score, depth=14),))
    job = SimpleNamespace(board=board, action="position", level=2, variations=1)
    window.archive.coach_result(job, analysis)
    assert pump(app, lambda: run(window, lambda store: store.analyses(game["id"])))
    stored = run(window, lambda store: store.analyses(game["id"]))[0]
    assert (stored["ply"], stored["score_cp"], stored["depth"], stored["best_move"]) == (
        len(board.move_stack), 35, 14, best.uci())
    assert stored["parameters"]["depth"] == window.coach.depth.value()
    # A position that does not belong to the archived game is not stored.
    window.archive.coach_result(SimpleNamespace(board=chess.Board("8/8/8/8/8/8/8/K6k w - - 0 1"), action="x",
                                                level=1, variations=1), analysis)
    app.processEvents()
    assert len(run(window, lambda store: store.analyses(game["id"]))) == 1


def test_file_import_and_backup_from_the_import_page(desktop, tmp_path, monkeypatch):
    app, window = desktop
    page = window.archive.import_page
    window.tabs.setCurrentWidget(page)
    source = tmp_path / "sintetiche.pgn"
    source.write_text('[White "Sintetico A"]\n[Black "Sintetico B"]\n[Result "1-0"]\n\n'
                      '1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n', encoding="utf-8")
    page._add_files([source])
    page.identity_names.setText("Sintetico A")
    page.import_files()
    assert pump(app, lambda: "completata" in page.progress_text.text())
    assert "1 importate" in page.progress_text.text()
    game = run(window, lambda store: store.query()[0])
    assert (game["user_color"], game["user_outcome"]) == ("white", "win")
    page.make_backup()
    folder = window.archive.service.backups
    assert pump(app, lambda: len(list(Path(folder).glob("*.sqlite3"))) == 1)
    assert pump(app, lambda: "Backup creato" in page.backup_status.text())
    page.verify()
    assert pump(app, lambda: "nessun problema" in page.backup_status.text())


def test_local_web_archive_is_read_only_and_respects_fair_play(desktop):
    from concurrent.futures import ThreadPoolExecutor
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    from robochess.robotics.web import RobotWebView

    app, window = desktop
    fill(window, 40)
    run(window, lambda store: store.set_notes(store.ids()[0], "Nota privata sintetica"))
    window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    url = window.robot_web.url + "archivio"
    assert window.robot_web.url.startswith("http://127.0.0.1:")

    def fetch(request):
        try:
            with urlopen(request, timeout=8) as response:
                return response.status, response.read().decode()
        except HTTPError as exc:
            return exc.code, exc.read().decode()

    def get(request):
        future = pool.submit(fetch, request)
        assert pump(app, future.done, 15)
        return future.result()

    with ThreadPoolExecutor(max_workers=1) as pool:
        code, page = get(url)
        assert code == 200 and "Archivio partite" in page and "Sintetico Utente" in page
        assert "Nota privata" not in page and "sqlite3" not in page
        assert get(Request(url, b"x=1"))[0] == 405
        owner = object()
        fair_play.set(owner, True)
        try:
            code, page = get(url)
            assert code == 423 and "FAIR PLAY" in page and "Sintetico Utente" not in page
        finally:
            fair_play.set(owner, False)
