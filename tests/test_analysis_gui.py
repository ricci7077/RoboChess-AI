"""Pagina «Analisi partita» nella finestra principale: archivio temporaneo, motore simulato, nessun dispositivo."""
from __future__ import annotations

import json
import os
from time import monotonic

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QTabWidget

from robochess import analysis_store as persistence
from robochess.analysis_metrics import ERRORS
from robochess.design import THEMES
from robochess.fair_play import fair_play
from robochess.gui import MainWindow
from tests.analysis_support import BLUNDER_GAME, SCHOLAR, MaterialEngine, engine_factory, fake_executable, record


def pump(app, condition=lambda: False, timeout=8.0):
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
    engine = MaterialEngine()
    worker = window.analysis.worker
    executable = fake_executable(tmp_path)
    worker.executable = lambda: executable
    worker.engine_factory = engine_factory(engine)
    pump(app, lambda: window.archive.profiles is not None, 1)
    yield app, window, engine
    window.close()
    app.processEvents()


def run(window, fn):
    return window.archive.service.submit(fn).result(10)


def save(window, moves, uid, **kwargs):
    return run(window, lambda store: store.save(record(moves, uid=uid, **kwargs)).game_id)


def latest(window, game_id):
    return run(window, lambda store: persistence.latest_run(store, game_id))


def analysed(app, window, game_id, timeout=15.0):
    return pump(app, lambda: (latest(window, game_id) or {}).get("status") == "completed", timeout)


def test_page_is_reachable_and_settings_default_off(desktop):
    app, window, _ = desktop
    titles = [title for _, title, _, _ in window.sidebar.entries]
    assert "Analisi partita" in titles
    window.open_review()
    assert window.tabs.currentWidget() is window.analysis.page
    categories = window.controls.findChild(QTabWidget)
    assert "Analisi partite" in [categories.tabText(index) for index in range(categories.count())]
    assert pump(app, lambda: window.analysis.settings_widgets["mode"].currentData() == "off", 2)
    assert window.analysis.auto_mode == "off"
    page = window.analysis.page
    assert not page.analyse_button.isEnabled() and page.report is None


def test_full_analysis_from_archive_navigation_and_exports(desktop, tmp_path):
    app, window, engine = desktop
    game_id = save(window, BLUNDER_GAME, "analisi-1")
    window.archive.open_analysis(game_id, start=True)
    page = window.analysis.page
    assert window.tabs.currentWidget() is page
    assert analysed(app, window, game_id)
    assert pump(app, lambda: page.report is not None and page.report.complete and page.run is not None
                and page.run["status"] == "completed")
    plies = len(BLUNDER_GAME.split())
    assert page.moves.count() == plies + 1 and len(page.boards) == plies + 1
    assert page.accuracy_labels[chess.WHITE].text() != "—"
    assert "RCA-1" in page.provenance.text() and "Stockfish 19 (simulato)" in page.provenance.text()
    assert page.summary.toPlainText()
    # Navigazione: errori e momenti, grafico, frecce e barra sincronizzati.
    page.show_ply(0)
    errors = [move.ply for move in page.report.moves if move.label in ERRORS]
    assert errors
    page.jump("error", 1)
    assert page.ply == errors[0]
    assert page.graph.current == page.ply and page.moves.currentRow() == page.ply
    assert page.board.arrows and page.bar.score is not None
    assert page.retry_button.isEnabled()
    page.arrows.setChecked(False)
    assert not page.board.arrows
    page.arrows.setChecked(True)
    page.graph.selected.emit(2)
    assert page.ply == 2 and page.board.analysis_board == page.boards[2]
    page.show_ply(errors[0])
    if page.continuation_lines:
        page.explore(0)
        assert page.variation is not None and not page.variation_bar.isHidden()
        page.variation_step(1)
        assert page.board.analysis_board.move_stack[-1] == page.variation["moves"][0]
        page.leave_variation()
        assert page.board.analysis_board == page.boards[errors[0]]
    # Esportazioni: il PGN originale nell'archivio non cambia.
    original = run(window, lambda store: store.game(game_id))["pgn"]
    for kind in ("pgn", "csv", "json", "html", "pdf"):
        path = page.write_export(kind, tmp_path / f"analisi.{kind}")
        assert path.exists() and path.stat().st_size > 0
    assert "[%eval" in (tmp_path / "analisi.pgn").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "analisi.json").read_text(encoding="utf-8"))["provenance"]["accuracy_version"] == "RCA-1"
    assert (tmp_path / "analisi.pdf").read_bytes().startswith(b"%PDF")
    assert run(window, lambda store: store.game(game_id))["pgn"] == original
    # L'archivio mostra lo stato dell'analisi.
    games = window.archive.games_page
    window.tabs.setCurrentWidget(games)
    assert pump(app, lambda: any(row["id"] == game_id and str(row.get("analysis_run", "")).startswith("completed")
                                 for row in games.model.rows))
    # Una seconda richiesta riusa la cache e non rilancia il motore.
    calls = len(engine.calls)
    window.archive.open_analysis(game_id, start=True)
    assert pump(app, lambda: "Già analizzata" in page.progress_text.text() or
                page.progress_text.text().startswith("Completata"), 6)
    app.processEvents()
    assert len(engine.calls) == calls


def test_retry_the_move_hides_the_solution_and_stores_attempts(desktop):
    app, window, _ = desktop
    game_id = save(window, BLUNDER_GAME, "analisi-riprova")
    window.archive.open_analysis(game_id, start=True)
    page = window.analysis.page
    assert analysed(app, window, game_id)
    assert pump(app, lambda: page.report is not None and page.report.complete and page.run is not None
                and page.run["status"] == "completed")
    error = next(move for move in page.report.moves if move.label in ERRORS)
    page.show_ply(error.ply)
    page.start_retry()
    assert page.retry is not None and not page.board.arrows and page.continuations.count() == 0
    assert page.board.analysis_board == page.boards[error.ply - 1]
    best = chess.Move.from_uci(page.report.positions[error.ply - 1].lines[0].moves[0])
    page.board_clicked(best.from_square)
    page.board_clicked(best.to_square)
    assert pump(app, lambda: page.retry is not None and page.retry["result"] is not None)
    assert page.retry["result"].accepted and "Corretto" in page.retry_text.text()
    assert pump(app, lambda: run(window, lambda store: persistence.attempts(store, game_id)))
    page.retry_show_solution()
    assert page.board.arrows
    page.stop_retry()
    assert page.retry is None and page.board.analysis_board == page.boards[error.ply]


def test_batch_queue_from_archive_selection(desktop, monkeypatch):
    app, window, _ = desktop
    ids = [save(window, moves, f"coda-{index}") for index, moves in enumerate((SCHOLAR, BLUNDER_GAME, "e2e4 e7e5"))]
    window.analysis.page.profile.setCurrentIndex(window.analysis.page.profile.findData("quick"))
    games = window.archive.games_page
    monkeypatch.setattr(games, "selected_ids", lambda: ids)
    games.analyse_many()
    assert "3 partite" in games.status.text()
    assert pump(app, lambda: all((latest(window, game) or {}).get("status") == "completed" for game in ids), 20)
    assert all(latest(window, game)["profile"] == "quick" for game in ids)
    page = window.analysis.page
    assert pump(app, lambda: page.queue.count() >= 3)
    # Eliminazione delle sole analisi, con conferma.
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    games.delete_analyses()
    assert pump(app, lambda: all(latest(window, game) is None for game in ids))
    assert run(window, lambda store: store.count()) == 3


def test_automatic_analysis_is_opt_in(desktop):
    app, window, _ = desktop
    controller = window.analysis
    game_id = save(window, SCHOLAR, "automatica")
    controller.auto_enqueue("local", game_id, True)
    app.processEvents()
    assert not controller.worker.snapshot()["queue"] and latest(window, game_id) is None
    controller.settings_widgets["mode"].setCurrentIndex(controller.settings_widgets["mode"].findData("online"))
    controller.auto_enqueue("local", game_id, True)
    assert not controller.worker.snapshot()["queue"]
    controller.settings_widgets["mode"].setCurrentIndex(controller.settings_widgets["mode"].findData("local"))
    controller.auto_enqueue("local", game_id, False)
    assert not controller.worker.snapshot()["queue"]
    controller.auto_enqueue("local", game_id, True)
    assert analysed(app, window, game_id)
    assert latest(window, game_id)["profile"] == "quick"
    assert pump(app, lambda: run(window, lambda store: store.setting("analysis_auto"))
                == {"mode": "local", "profile": "quick"})


def test_fair_play_hides_everything_and_suspends_the_queue(desktop):
    app, window, engine = desktop
    game_id = save(window, BLUNDER_GAME, "fair-play")
    window.archive.open_analysis(game_id, start=True)
    page = window.analysis.page
    assert analysed(app, window, game_id)
    assert pump(app, lambda: page.report is not None and page.report.complete)
    other = save(window, SCHOLAR, "fair-play-2")
    engine.delay = .05
    owner = object()
    spoken = []
    window.voice_panel.enabled.setChecked(True)
    window.voice_panel.play_next = lambda: spoken.append(list(window.voice_panel.queue))
    window.analysis.enqueue([other], origin="batch")
    fair_play.set(owner, True)
    try:
        window.online_safety(True)
        assert page.stack.currentWidget() is page.locked
        assert page.report is None and not page.board.arrows and page.bar.score is None
        assert not page.graph.points and page.moves.count() == 0
        assert window.analysis.worker.snapshot()["reason"] == "fair_play"
        page.start()
        page.open_game(game_id)
        page.speak_summary()
        window.analysis.say("prova")
        assert not window.voice_panel.queue
        with pytest.raises(Exception):
            window.analysis.enqueue([game_id])
        with pytest.raises(Exception):
            page.write_export("json", window.archive.temporary / "vietato.json")
        window.open_review()
        assert window.tabs.currentWidget() is not page or page.stack.currentWidget() is page.locked
        calls = len(engine.calls)
        pump(app, timeout=.6)
        assert len(engine.calls) <= calls + 1
        assert (latest(window, other) or {}).get("status") != "completed"
    finally:
        fair_play.set(owner, False)
        window.online_safety(False)
    engine.delay = 0
    assert pump(app, lambda: page.stack.currentWidget() is page.content_area)
    assert analysed(app, window, other)
    assert pump(app, lambda: page.report is not None and page.game["id"] == game_id)


@pytest.mark.parametrize("size", [(1280, 720), (1366, 768), (1920, 1080)])
def test_layout_and_themes_at_reference_sizes(desktop, size):
    app, window, _ = desktop
    game_id = save(window, BLUNDER_GAME, f"tema-{size[0]}")
    window.archive.open_analysis(game_id, start=True)
    page = window.analysis.page
    assert analysed(app, window, game_id)
    assert pump(app, lambda: page.report is not None and page.report.complete)
    window.resize(*size)
    for index, name in enumerate(THEMES):
        window.style_choice.setCurrentIndex(index) if hasattr(window, "style_choice") else None
        page.apply_theme(THEMES[name])
        app.processEvents()
        assert page.graph.theme is THEMES[name] and page.bar.theme is THEMES[name]
    assert page.board.width() >= 200 and page.graph.height() >= 60
    assert page.width() <= window.width()


def test_local_web_analysis_is_read_only_and_respects_fair_play(desktop):
    from concurrent.futures import ThreadPoolExecutor
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    from robochess.robotics.web import RobotWebView

    app, window, _ = desktop
    game_id = save(window, BLUNDER_GAME, "web-analisi")
    run(window, lambda store: store.set_notes(game_id, "Nota privata sintetica"))
    window.archive.open_analysis(game_id, start=True)
    assert analysed(app, window, game_id)
    window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    url = window.robot_web.url + "analisi"

    def fetch(request):
        try:
            with urlopen(request, timeout=8) as response:
                return response.status, response.read().decode()
        except HTTPError as exc:
            return exc.code, exc.read().decode()

    with ThreadPoolExecutor(max_workers=1) as pool:
        def get(request):
            future = pool.submit(fetch, request)
            assert pump(app, future.done, 15)
            return future.result()

        code, page = get(url)
        assert code == 200 and "Analisi delle partite" in page and "Sintetico Bianco" in page
        assert "Completata" in page and "RCA-1" in page
        assert "Nota privata" not in page and "sqlite3" not in page and "sha256" not in page.lower()
        assert get(Request(url, b"x=1"))[0] == 405
        owner = object()
        fair_play.set(owner, True)
        try:
            code, page = get(url)
            assert code == 423 and "FAIR PLAY" in page and "Sintetico Bianco" not in page
        finally:
            fair_play.set(owner, False)


def test_saved_profile_does_not_override_a_choice_made_at_startup(tmp_path):
    app = QApplication.instance() or QApplication([])
    first = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    first.analysis.save_setting("analysis_profile", "deep")
    assert pump(app, lambda: first.archive.service.submit(
        lambda store: store.setting("analysis_profile")).result(5) == "deep")
    first.close()
    app.processEvents()
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    try:
        page = window.analysis.page
        page.profile.setCurrentIndex(page.profile.findData("quick"))
        pump(app, timeout=1.)
        assert page.profile_key() == "quick"
    finally:
        window.close()
        app.processEvents()
    restored = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    try:
        assert pump(app, lambda: restored.analysis.page.profile_key() == "quick", 3)
    finally:
        restored.close()
        app.processEvents()
