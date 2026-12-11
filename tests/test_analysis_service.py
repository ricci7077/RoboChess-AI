"""Servizio dell'analisi: coda, riuso della cache, pausa, cessione del motore, Fair Play, ripresa e Riprova."""
from threading import Event
import time

import chess
import pytest

from robochess import analysis_store as persistence
from robochess.analysis_engine import AnalysisEngine
from robochess.analysis_model import PROFILES, AnalysisProfile, GameInput
from robochess.analysis_service import FINAL, AnalysisWorker
from robochess.archive_service import ArchiveService
from robochess.engine import locate_engine
from robochess.fair_play import FairPlayError, fair_play

from analysis_support import (
    BLUNDER_GAME, SCHOLAR, MaterialEngine, engine_factory, fake_executable, record,
)

QUICK = PROFILES["quick"]


@pytest.fixture
def archive(tmp_path):
    service = ArchiveService(tmp_path / "archivio.sqlite3", tmp_path / "backups")
    yield service
    service.close()


@pytest.fixture(autouse=True)
def fair_play_released():
    yield
    fair_play.set("prova-analisi", False)


def save(service, *records):
    return [service.submit(lambda store, item=item: store.save(item).game_id).result(10) for item in records]


def wait(predicate, timeout=10.):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.01)
    return False


def worker_for(service, engine, tmp_path, **options):
    events = []
    worker = AnalysisWorker(service, fake_executable(tmp_path), notify=events.append,
                            engine_factory=engine_factory(engine), **options)
    return worker, events


def finished(worker, token):
    state = worker.state(token)
    return state is not None and state.status in FINAL


def test_full_game_is_analysed_saved_and_then_reused(archive, tmp_path):
    first, second = save(archive, record(SCHOLAR, uid="a"), record(SCHOLAR, uid="b"))
    engine = MaterialEngine()
    worker, events = worker_for(archive, engine, tmp_path)
    try:
        token = worker.enqueue(first, QUICK, title="Prova")
        assert wait(lambda: finished(worker, token))
        state = worker.state(token)
        assert state.status == "completed", state.message
        assert len(engine.calls) == 7   # 8 posizioni, l'ultima è matto: nessuna ricerca
        assert engine.configured[0] == {"Threads": 1, "Hash": 64, "UCI_ShowWDL": True}
        assert all(limit.depth == 12 and limit.time == .25 and multipv == 2 for _, limit, multipv in engine.calls)
        run = archive.submit(persistence.latest_run, first).result(5)
        assert run["status"] == "completed" and run["done_positions"] == 8 and run["profile"] == "quick"
        assert run["engine_name"] == "Stockfish 19 (simulato)" and len(run["engine_sha256"]) == 64
        report = state.report
        assert report.complete and report.moves[-1].label == "Migliore mossa"
        assert report.moves[-1].situation == "mate_found"
        assert any(event["type"] == "report" for event in events)
        # Stessa partita, stessi parametri: risultato caricato senza ricalcolo.
        again = worker.enqueue(first, QUICK)
        assert wait(lambda: finished(worker, again))
        assert worker.state(again).status == "already" and len(engine.calls) == 7
        # Altra partita con le stesse posizioni: tutte riusate dalla cache.
        other = worker.enqueue(second, QUICK)
        assert wait(lambda: finished(worker, other))
        assert worker.state(other).status == "completed" and len(engine.calls) == 7
        assert worker.state(other).reused == 8
        # Un profilo diverso non riusa valutazioni incompatibili.
        deep = worker.enqueue(first, PROFILES["standard"])
        assert wait(lambda: finished(worker, deep))
        assert len(engine.calls) == 14
    finally:
        worker.shutdown()


def test_pause_resume_cancel_and_queue_order(archive, tmp_path):
    ids = save(archive, *(record(BLUNDER_GAME, uid=f"g{index}") for index in range(3)))
    engine = MaterialEngine(delay=.03)
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        tokens = [worker.enqueue(game_id, QUICK) for game_id in ids]
        worker.move(tokens[2], -1)
        assert [item["token"] for item in worker.snapshot()["queue"]] == [tokens[0], tokens[2], tokens[1]]
        assert wait(lambda: len(engine.calls) >= 3)
        worker.pause()
        calls = len(engine.calls)
        time.sleep(.2)
        assert len(engine.calls) <= calls + 1
        assert worker.snapshot()["paused"] and worker.state(tokens[0]).status == "paused"
        assert wait(lambda: archive.submit(persistence.latest_run, ids[0]).result(5)["status"] == "paused")
        worker.cancel(tokens[1])
        assert worker.state(tokens[1]).status == "cancelled"
        worker.resume()
        assert wait(lambda: finished(worker, tokens[0]) and finished(worker, tokens[2]), 20)
        assert worker.state(tokens[0]).status == "completed" and worker.state(tokens[2]).status == "completed"
        assert archive.submit(persistence.latest_run, ids[1]).result(5) is None
    finally:
        worker.shutdown()


def test_local_game_takes_priority_over_the_queue(archive, tmp_path):
    game_id, = save(archive, record(BLUNDER_GAME))
    busy = Event()
    busy.set()
    engine = MaterialEngine()
    worker, events = worker_for(archive, engine, tmp_path, hold=busy.is_set)
    try:
        token = worker.enqueue(game_id, QUICK)
        time.sleep(.4)
        assert engine.calls == [] and worker.state(token).status == "waiting"
        busy.clear()
        assert wait(lambda: finished(worker, token))
        assert worker.state(token).status == "completed"
    finally:
        worker.shutdown()


def test_fair_play_stops_analysis_hides_new_requests_and_keeps_progress(archive, tmp_path):
    game_id, = save(archive, record(BLUNDER_GAME))
    engine = MaterialEngine(delay=.05)
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        token = worker.enqueue(game_id, QUICK)
        assert wait(lambda: len(engine.calls) >= 3)
        fair_play.set("prova-analisi", True)   # inizio di una partita online
        assert wait(lambda: worker.snapshot()["reason"] == "fair_play")
        assert worker.state(token).status == "suspended"
        calls = len(engine.calls)
        time.sleep(.3)
        assert len(engine.calls) == calls
        run = archive.submit(persistence.latest_run, game_id).result(5)
        assert 0 < run["done_positions"] < run["total_positions"] and run["status"] == "paused"
        with pytest.raises(FairPlayError):
            worker.evaluate_move(chess.Board(), chess.Move.from_uci("e2e4"), QUICK, None)
        # Una disconnessione non rilascia il blocco: la coda resta ferma anche se si chiede di riprendere.
        worker.resume(reason="fair_play")
        time.sleep(.2)
        assert len(engine.calls) == calls
        fair_play.set("prova-analisi", False)   # conclusione confermata dal server
        worker.resume(reason="fair_play")
        assert wait(lambda: finished(worker, token))
        assert worker.state(token).status == "completed"
    finally:
        worker.shutdown()


def test_result_arriving_after_fair_play_activation_is_discarded(archive, tmp_path):
    game_id, = save(archive, record(BLUNDER_GAME))

    class Racing(MaterialEngine):
        def analyse(self, board, limit, **options):
            infos = super().analyse(board, limit, **options)
            if len(self.calls) == 2:
                fair_play.set("prova-analisi", True)   # il risultato arriva dopo l'attivazione
            return infos

    engine = Racing()
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        token = worker.enqueue(game_id, QUICK)
        assert wait(lambda: worker.snapshot()["reason"] == "fair_play")
        state = worker.state(token)
        assert sum(position is not None for position in state.positions) == 1
        assert archive.submit(persistence.latest_run, game_id).result(5)["done_positions"] == 1
    finally:
        worker.shutdown()


def test_unexpected_exit_leaves_a_resumable_partial_analysis(archive, tmp_path):
    game_id, = save(archive, record(BLUNDER_GAME))
    engine = MaterialEngine(delay=.03)
    worker, _ = worker_for(archive, engine, tmp_path)
    token = worker.enqueue(game_id, QUICK)
    assert wait(lambda: len(engine.calls) >= 4)
    worker.shutdown()   # chiusura del programma durante l'analisi
    time.sleep(.1)
    assert archive.submit(persistence.mark_interrupted).result(5) == 1
    run = archive.submit(persistence.latest_run, game_id).result(5)
    assert run["status"] == "partial" and 0 < run["done_positions"] < 11
    saved = run["done_positions"]
    fresh = MaterialEngine()
    worker, _ = worker_for(archive, fresh, tmp_path)
    try:
        token = worker.enqueue(game_id, QUICK)
        assert wait(lambda: finished(worker, token))
        assert worker.state(token).status == "completed"
        assert len(fresh.calls) == 11 - saved
    finally:
        worker.shutdown()


def test_retry_move_is_evaluated_with_the_same_parameters(archive, tmp_path):
    game_id, = save(archive, record(BLUNDER_GAME))
    engine = MaterialEngine()
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        token = worker.enqueue(game_id, QUICK)
        assert wait(lambda: finished(worker, token))
        report = worker.state(token).report
        boards = GameInput(game_id, None, tuple(BLUNDER_GAME.split())).boards()
        blunder = next(move for move in report.moves if move.move == "d8h4")
        assert blunder.label == "Grave errore"
        before = report.positions[blunder.ply - 1]
        calls = len(engine.calls)
        retry = worker.evaluate_move(boards[blunder.ply - 1], chess.Move.from_uci(blunder.best_move), QUICK,
                                     before).result(10)
        assert retry.accepted and retry.label == "Migliore mossa" and len(engine.calls) == calls + 1
        bad = worker.evaluate_move(boards[blunder.ply - 1], chess.Move.from_uci("d8h4"), QUICK, before).result(10)
        assert not bad.accepted and bad.label == "Grave errore"
        assert engine.calls[-1][1].depth == 12 and engine.calls[-1][2] == 2
        with pytest.raises(ValueError):
            worker.evaluate_move(boards[0], chess.Move.from_uci("e2e5"), QUICK, before).result(10)
    finally:
        worker.shutdown()


def test_invalid_games_and_missing_engine_fail_explicitly(archive, tmp_path):
    good, = save(archive, record(BLUNDER_GAME))
    archive.submit(lambda store: store.connection.execute("UPDATE games SET moves_uci = 'e2e4 e2e4' WHERE id = ?",
                                                          (good,))).result(5)
    engine = MaterialEngine()
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        token = worker.enqueue(good, QUICK)
        assert wait(lambda: finished(worker, token))
        assert worker.state(token).status == "failed" and "illegale" in worker.state(token).message
    finally:
        worker.shutdown()
    missing = AnalysisWorker(archive, "", engine_factory=AnalysisEngine)
    try:
        other, = save(archive, record(SCHOLAR, uid="altra"))
        token = missing.enqueue(other, QUICK)
        assert wait(lambda: finished(missing, token))
        assert missing.state(token).status == "failed" and "Stockfish" in missing.state(token).message
    finally:
        missing.shutdown()


def test_engine_timeout_fails_one_game_and_the_queue_continues(archive, tmp_path):
    first, second = save(archive, record(BLUNDER_GAME, uid="lento"), record(SCHOLAR, uid="seguente"))

    class StuckEngine(MaterialEngine):
        def analyse(self, board, limit, **kwargs):
            if board.fullmove_number == 1 and board.turn == chess.WHITE and len(self.calls) < 1 and \
                    board.fen().startswith("rnbqkbnr/pppppppp"):
                self.calls.append(("timeout", limit, 0))
                raise TimeoutError("nessuna risposta entro il limite")
            return super().analyse(board, limit, **kwargs)

    engine = StuckEngine()
    worker, _ = worker_for(archive, engine, tmp_path)
    try:
        failed = worker.enqueue(first, QUICK)
        following = worker.enqueue(second, QUICK)
        assert wait(lambda: finished(worker, failed) and finished(worker, following), 15)
        assert worker.state(failed).status == "failed" and "Stockfish" in worker.state(failed).message
        assert worker.state(following).status == "completed"
        run = archive.submit(lambda store: persistence.latest_run(store, first)).result(5)
        assert run["status"] == "failed"
    finally:
        worker.shutdown()


@pytest.mark.skipif(not locate_engine(), reason="Stockfish 19 non installato")
def test_real_stockfish_analyses_a_short_game(archive):
    game_id, = save(archive, record(SCHOLAR))
    worker = AnalysisWorker(archive, locate_engine())
    profile = AnalysisProfile("custom", depth=10, seconds=.3, multipv=3, threads=1, hash_mb=16)
    try:
        token = worker.enqueue(game_id, profile)
        assert wait(lambda: finished(worker, token), 60)
        state = worker.state(token)
        assert state.status == "completed", state.message
        assert state.engine.startswith("Stockfish 19")
        report = state.report
        assert report.complete and report.positions[-1].terminal == "checkmate"
        for index, position in enumerate(report.positions[:-1]):
            board = state.boards[index]
            assert position.depth >= 1 and position.stop_reason in ("depth", "time", "mate", "engine")
            assert 1 <= len(position.lines) <= 3
            for line in position.lines:
                probe = board.copy()
                for move in line.moves:
                    assert chess.Move.from_uci(move) in probe.legal_moves
                    probe.push_uci(move)
        mate = report.moves[-1]
        assert mate.situation == "mate_found" and mate.label == "Migliore mossa"
        black_error = report.moves[5]   # 3…Cf6?? consente il matto
        assert black_error.label == "Grave errore" and black_error.situation == "mate_allowed"
    finally:
        worker.shutdown()
