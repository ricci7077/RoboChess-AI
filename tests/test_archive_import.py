"""Importazione PGN, salvataggi JSON precedenti, Lichess e Chess.com nell'archivio (solo dati sintetici)."""
from __future__ import annotations

import json

import chess
import pytest

from robochess.archive_import import (
    Identity, lichess_analysis, record_from_chess_com, record_from_lichess, record_from_saved_game,
    records_from_pgn_text, scan_folder,
)
from robochess.archive_model import RecordError, parse_time_control, platform_identity, time_category
from robochess.archive_store import ArchiveStore
from robochess.game import Game

pytestmark = pytest.mark.core

PGN_MULTI = """[Event "Torneo sintetico"]
[Site "Circolo di prova"]
[Date "2025.02.03"]
[Round "1"]
[White "Sintetico Bianco"]
[Black "Sintetico Nero"]
[Result "1-0"]
[WhiteElo "1800"]
[TimeControl "600+5"]
[Annotator "Prova"]

1. e4 { apertura centrale } e5 2. Nf3 (2. f4 exf4) 2... Nc6 3. Bb5 a6 4. Ba4 Nf6 1-0

[Event "Torneo sintetico"]
[Site "Circolo di prova"]
[Date "2025.02.04"]
[Round "2"]
[White "Sintetico Nero"]
[Black "Sintetico Bianco"]
[Result "1/2-1/2"]

1. d4 d5 2. c4 e6 1/2-1/2

[Event "Errore"]
[White "Sintetico A"]
[Black "Sintetico B"]
[Result "0-1"]

1. e4 e5 2. Ke3 Ke6 0-1

[Event "Variante"]
[Variant "Chess960"]
[White "Sintetico A"]
[Black "Sintetico B"]
[Result "*"]
[FEN "bqnb1rkr/pp3ppp/3ppn2/2p5/5P2/P2P4/NPP1P1PP/BQ1BNRKR w HFhf - 2 9"]
[SetUp "1"]

9. g3 *
"""

PGN_FEN = """[Event "Finale sintetico"]
[White "Sintetico Bianco"]
[Black "Sintetico Nero"]
[Result "1-0"]
[SetUp "1"]
[FEN "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1"]

1. Kd6 Kd8 2. e6 Ke8 3. e7 Kf7 4. Kd7 Kf6 5. e8=Q 1-0
"""

LICHESS_PGN = """[Event "Rated Blitz game"]
[Site "https://lichess.org/AbCd1234"]
[Date "2025.05.06"]
[White "sint_me"]
[Black "sint_rivale"]
[Result "0-1"]
[UTCDate "2025.05.06"]
[UTCTime "18:20:00"]
[WhiteElo "1500"]
[BlackElo "1520"]
[WhiteRatingDiff "-6"]
[BlackRatingDiff "+6"]
[TimeControl "180+2"]
[Termination "Normal"]

1. f3 e5 2. g4 Qh4# 0-1
"""


def lichess_record(**changes):
    data = {"id": "AbCd1234", "rated": True, "variant": "standard", "speed": "blitz", "perf": "blitz",
            "createdAt": 1746555600000, "lastMoveAt": 1746555900000, "status": "mate",
            "players": {"white": {"user": {"name": "sint_me", "id": "sint_me"}, "rating": 1500, "ratingDiff": -6},
                        "black": {"user": {"name": "sint_rivale", "id": "sint_rivale"}, "rating": 1520,
                                  "ratingDiff": 6}},
            "winner": "black", "opening": {"eco": "A00", "name": "Barnes Opening: Fool's Mate", "ply": 4},
            "moves": "f3 e5 g4 Qh4#", "clock": {"initial": 180, "increment": 2, "totalTime": 260}}
    data.update(changes)
    return data


def chess_com_game(**changes):
    data = {"url": "https://www.chess.com/game/live/123456789", "end_time": 1746556000, "rated": True,
            "time_class": "rapid", "rules": "chess", "time_control": "600",
            "white": {"username": "SintCom", "rating": 1200, "result": "win"},
            "black": {"username": "Rivale_Sint", "rating": 1180, "result": "resigned"},
            "eco": "https://www.chess.com/openings/Scandinavian-Defense",
            "pgn": ('[Event "Live Chess"]\n[Site "Chess.com"]\n[Date "2025.05.06"]\n[White "SintCom"]\n'
                    '[Black "Rivale_Sint"]\n[Result "1-0"]\n[ECO "B01"]\n[TimeControl "600"]\n'
                    '[Link "https://www.chess.com/game/live/123456789"]\n\n1. e4 d5 2. exd5 Qxd5 1-0\n')}
    data.update(changes)
    return data


@pytest.fixture
def store(tmp_path):
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    yield store
    store.close()


def test_time_control_parsing_and_categories():
    assert parse_time_control("600+5") == (600, 5, "rapid")
    assert parse_time_control("180+2") == (180, 2, "blitz")
    assert parse_time_control("60") == (60, 0, "bullet")
    assert parse_time_control("15") == (15, 0, "ultrabullet")
    assert parse_time_control("1/259200") == (None, None, "daily")
    assert parse_time_control("-") == (None, None, None)
    assert time_category(1800, 0) == "classical" and time_category(0, 0) == "untimed"


def test_platform_links_are_recognised():
    assert platform_identity("https://lichess.org/AbCd1234") == ("lichess", "AbCd1234")
    assert platform_identity("https://lichess.org/AbCd1234wxyz") == ("lichess", "AbCd1234")
    assert platform_identity("https://lichess.org/AbCd1234/black") == ("lichess", "AbCd1234")
    assert platform_identity("https://www.chess.com/game/live/42") == ("chesscom", "live/42")
    assert platform_identity("https://www.chess.com/game/daily/7") == ("chesscom", "daily/7")
    assert platform_identity("https://example.org/AbCd1234") is None


def test_multi_game_pgn_with_annotations_variations_and_errors(store):
    items = list(records_from_pgn_text(PGN_MULTI, source_key="file1"))
    records = [item for item, _ in items if item]
    problems = [problem for item, problem in items if problem]
    assert len(records) == 2 and len(problems) == 2
    assert "illegale" in problems[0].lower() or "illegal" in problems[0].lower()
    assert "Variante" in problems[1]
    first = records[0]
    assert "{ apertura centrale }" in first.pgn and "( 2. f4 exf4 )" in first.pgn
    assert first.white_rating == 1800 and first.time_category == "rapid" and first.extra["Annotator"] == "Prova"
    assert first.started_at == "2025-02-03" and first.platform == "other"
    counts = store.save_many(records)
    assert counts.imported == 2
    assert store.save_many(records).duplicates == 2
    game = store.game(store.ids()[-1])
    assert "{ apertura centrale }" in game["pgn"]


def test_pgn_from_fen_keeps_the_initial_position(store):
    (record, problem), = records_from_pgn_text(PGN_FEN, source_key="fen")
    assert problem is None
    assert record.initial_fen == "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1"
    saved = store.save(record)
    game = store.game(saved.game_id)
    assert game["initial_fen"] == "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1" and game["ply_count"] == 9
    assert game["opening_id"] is None


def test_identity_assigns_profile_only_when_unambiguous(store):
    profile = store.create_profile("Sintetico")
    identity = Identity(profile, ("Sintetico Bianco",))
    records = [r for r, _ in records_from_pgn_text(PGN_MULTI, source_key="f", identity=identity) if r]
    assert [(r.profile_id, r.user_color) for r in records] == [(profile, "white"), (profile, "black")]
    both = Identity(profile, ("Sintetico Bianco", "Sintetico Nero"))
    records = [r for r, _ in records_from_pgn_text(PGN_MULTI, source_key="g", identity=both) if r]
    assert all(r.profile_id is None for r in records)


def test_malformed_input_never_crashes():
    for text in ("", "nonsense", "[Event \"x\"]\n\n1. e4 e5 2. Nf9 *", "1. e4 {commento non chiuso", "\x00\x01"):
        list(records_from_pgn_text(text, source_key="x"))


def test_lichess_pgn_and_lichess_api_are_the_same_game(store):
    profile = store.create_profile("Sintetico")
    store.link_account(profile, "lichess", "sint_me")
    (from_file, _), = records_from_pgn_text(LICHESS_PGN, source_key="lp")
    assert (from_file.platform, from_file.platform_game_id, from_file.rated) == ("lichess", "AbCd1234", True)
    saved = store.save(from_file)
    game = store.game(saved.game_id)
    assert (game["profile_id"], game["user_color"], game["user_outcome"]) == (profile, "white", "loss")
    assert game["started_at"] == "2025-05-06T18:20:00Z" and game["white_rating_diff"] == -6
    api = record_from_lichess(lichess_record())
    second = store.save(api)
    assert second.game_id == saved.game_id and store.count() == 1
    game = store.game(saved.game_id)
    assert game["opening_source"] == "platform" and game["opening_eco"] == "A00"
    assert game["time_initial_s"] == 180 and game["ended_at"] == "2025-05-06T18:25:00Z"
    series = store.connection.execute("SELECT platform, category, rating FROM rating_history").fetchall()
    assert [tuple(row) for row in series] == [("lichess", "blitz", 1500)]


def test_lichess_states_ai_and_analysis():
    assert record_from_lichess(lichess_record(status="started")) is None
    aborted = record_from_lichess(lichess_record(status="aborted", winner=None, moves="f3"))
    assert (aborted.completion, aborted.result, aborted.user_outcome) == ("aborted", "*", None)
    draw = record_from_lichess(lichess_record(status="draw", winner=None, moves="f3 e5"))
    assert draw.result == "1/2-1/2"
    ai = record_from_lichess(lichess_record(players={"white": {"user": {"name": "sint_me", "id": "sint_me"},
                                                               "rating": 1500}, "black": {"aiLevel": 3}}))
    assert ai.black_name == "Stockfish Lichess livello 3" and ai.extra["engine_side"] == "black"
    with pytest.raises(RecordError):
        record_from_lichess(lichess_record(variant="chess960"))
    with pytest.raises(RecordError):
        record_from_lichess(lichess_record(moves="f3 e5 Ke9"))
    with pytest.raises(RecordError):
        record_from_lichess(lichess_record(id="../etc"))
    analysed = lichess_record(analysis=[{"eval": 20}, {"eval": 80, "best": "e7e5"}, {"mate": -1},
                                        {"mate": 0}])
    record = record_from_lichess(analysed)
    evaluations = lichess_analysis(analysed, record)
    assert [entry["ply"] for entry in evaluations] == [1, 2, 3, 4]
    assert evaluations[1]["best_move"] == "e7e5" and evaluations[2]["mate"] == -1


def test_incomplete_lichess_data_stays_unknown():
    data = lichess_record()
    data.pop("clock")
    data.pop("opening")
    data["players"]["white"].pop("rating")
    record = record_from_lichess(data)
    assert record.time_initial_s is None and record.white_rating is None and record.opening_name is None
    assert record.time_category == "blitz"


def test_chess_com_archive_game(store):
    profile = store.create_profile("Sintetico")
    store.link_account(profile, "chesscom", "sintcom")
    record = record_from_chess_com(chess_com_game())
    assert (record.platform, record.platform_game_id, record.time_category) == ("chesscom", "live/123456789", "rapid")
    assert record.termination == "Abbandono" and record.extra["platform_opening_url"].endswith("Defense")
    saved = store.save(record)
    game = store.game(saved.game_id)
    assert (game["profile_id"], game["user_color"], game["user_outcome"], game["white_rating"]) == (
        profile, "white", "win", 1200)
    assert store.save(record_from_chess_com(chess_com_game())).status == "duplicate"
    assert record_from_chess_com(chess_com_game(rules="chess960")) is None
    draw = record_from_chess_com(chess_com_game(white={"username": "SintCom", "result": "agreed"},
                                                black={"username": "Rivale_Sint", "result": "agreed"}))
    assert draw.result == "1/2-1/2" and draw.termination == "Patta d’accordo"
    with pytest.raises(RecordError):
        record_from_chess_com(chess_com_game(pgn=None))


def test_legacy_json_saves_are_imported_without_changes(store, tmp_path):
    finished = Game(settings={"human": chess.BLACK, "clock": 600, "digital": True})
    for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
        finished.commit(chess.Move.from_uci(uci))
    path = tmp_path / "partita-finita.json"
    finished.save(path)
    unfinished = Game(settings={"human": chess.WHITE, "digital": False})
    unfinished.commit(chess.Move.from_uci("e2e4"))
    other = tmp_path / "partita-aperta.json"
    unfinished.save(other)
    before = path.read_bytes(), other.read_bytes()
    profile = store.create_profile("Sintetico")
    record = record_from_saved_game(path, identity=Identity(profile))
    assert (record.mode, record.user_color, record.result, record.completion) == ("digital", "black", "0-1", "completed")
    assert record.profile_id == profile and record.time_category == "rapid"
    assert store.save(record).status == "inserted"
    assert store.save(record_from_saved_game(path, identity=Identity(profile))).status == "duplicate"
    second = record_from_saved_game(other)
    assert (second.mode, second.completion, second.result) == ("simulation", "interrupted", "*")
    store.save(second)
    assert (path.read_bytes(), other.read_bytes()) == before
    broken = tmp_path / "rotto.json"
    broken.write_text(json.dumps({"version": 1, "initial_fen": "x", "moves": [], "draw_claimed": False}))
    with pytest.raises(RecordError):
        record_from_saved_game(broken)


def test_folder_scan_only_reads_the_chosen_folder(tmp_path):
    (tmp_path / "scelta" / "sotto").mkdir(parents=True)
    (tmp_path / "scelta" / ".git").mkdir()
    (tmp_path / "altrove").mkdir()
    for name in ("scelta/a.pgn", "scelta/sotto/b.json", "scelta/.git/c.pgn", "altrove/d.pgn", "scelta/e.txt"):
        (tmp_path / name).write_text("x")
    found = {path.name for path in scan_folder(tmp_path / "scelta")}
    assert found == {"a.pgn", "b.json"}
    assert {path.name for path in scan_folder(tmp_path / "scelta", recursive=False)} == {"a.pgn"}


def test_fast_opening_keys_match_epd_classification():
    import gzip

    from robochess.archive_openings import DATASET, book
    from scripts.archive_synthetic import synthetic_records

    opening_book = book()
    games = [(record.initial_fen, record.moves_uci) for record in synthetic_records(60, seed=11)]
    with gzip.open(DATASET, "rt", encoding="utf-8") as stream:
        next(stream)
        games += [(None, tuple(line.rstrip("\n").split("\t")[4].split())) for index, line in enumerate(stream)
                  if index % 7 == 0]
    games.append(("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", ("g1f3", "b8c6")))
    assert [opening_book.classify(*game) for game in games] == [opening_book.classify_epd(*game) for game in games]


def test_reimport_skips_known_entries_and_keeps_counts(tmp_path):
    from threading import Event

    from robochess.archive_store import ArchiveStore
    from robochess.archive_sync import import_files

    source = tmp_path / "multiple.pgn"
    games = ['[White "Sintetico A"]\n[Black "Sintetico B"]\n[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0',
             '[White "Sintetico C"]\n[Black "Sintetico D"]\n[Result "*"]\n\n1. e4 e4 *',
             '[White "Sintetico E"]\n[Black "Sintetico F"]\n[Result "1/2-1/2"]\n\n1. d4 d5 {commento} 1/2-1/2']
    source.write_text("\n\n".join(games) + "\n", encoding="utf-8")
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    try:
        first = import_files(store, [source], None, Event())
        assert (first.imported, first.invalid) == (2, 1)
        again = import_files(store, [source], None, Event())
        assert (again.imported, again.duplicates, again.invalid) == (0, 2, 1)
        # Deleted entries come back; the others are still skipped.
        store.delete([store.query()[0]["id"]])
        third = import_files(store, [source], None, Event())
        assert (third.imported, third.duplicates) == (1, 1) and store.count() == 2
    finally:
        store.close()
