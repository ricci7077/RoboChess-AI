"""Statistiche dell'archivio verificate su partite sintetiche con risultati noti."""
from __future__ import annotations

import pytest

from robochess.archive_model import GameRecord, pgn_from_moves
from robochess.archive_stats import ArchiveStatistics, spoken_summary
from robochess.archive_store import ArchiveFilter, ArchiveStore
from scripts.archive_synthetic import synthetic_records

pytestmark = pytest.mark.core

ITALIAN = ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4")
QUEEN_GAMBIT = ("d2d4", "d7d5", "c2c4")


def game(color, result, *, moves=ITALIAN, platform="local", completion="completed", month="2025-01", day=1,
         category="rapid", rating=None, skill=None, profile=None, index=0, diff=None):
    is_online = platform in ("lichess", "chesscom")
    user, other = ("sint_me", "Sintetico Rivale") if is_online else ("Sintetico Utente", "Stockfish")
    white, black = (user, other) if color == "white" else (other, user)
    return GameRecord(
        platform=platform, source="autosave" if platform == "local" else platform,
        mode="digital" if platform == "local" else "online", white_name=white, black_name=black,
        result=result, completion=completion, initial_fen=None, moves_uci=moves,
        pgn=pgn_from_moves(None, moves, {"Result": result}), user_color=color, profile_id=profile,
        platform_game_id=f"G{index:07d}" if is_online else None,
        opponent_kind="human" if is_online else "engine", engine_skill=skill,
        started_at=f"{month}-{day:02d}T10:00:00Z", ended_at=f"{month}-{day:02d}T10:30:00Z",
        time_category=category, white_rating=rating if color == "white" else None,
        black_rating=rating if color == "black" else None,
        white_rating_diff=diff if color == "white" else None, black_rating_diff=diff if color == "black" else None,
        white_account=white if is_online else None, black_account=black if is_online else None)


@pytest.fixture
def stats(tmp_path):
    store = ArchiveStore.open(tmp_path / "archivio.sqlite3")
    profile = store.create_profile("Sintetico Utente")
    store.link_account(profile, "lichess", "sint_me")
    games = [
        game("white", "1-0", skill=5, index=1, profile=profile),
        game("white", "0-1", skill=5, index=2, profile=profile, day=2),
        game("black", "0-1", skill=10, index=3, profile=profile, moves=QUEEN_GAMBIT, day=3),
        game("black", "1/2-1/2", skill=10, index=4, profile=profile, moves=QUEEN_GAMBIT, month="2025-02"),
        game("white", "1-0", platform="lichess", index=5, rating=1500, diff=8, category="blitz", month="2025-02",
             day=2),
        game("black", "1-0", platform="lichess", index=6, rating=1508, diff=-7, category="blitz", month="2025-03"),
        game("white", "*", completion="aborted", platform="lichess", index=7, category="blitz", month="2025-03",
             day=2),
        game("white", "*", completion="interrupted", index=8, profile=profile, month="2025-03", day=3),
        game(None, "1-0", index=9, profile=profile, month="2024-12"),
    ]
    store.save_many(games)
    yield ArchiveStatistics(store), store, profile
    store.close()


def test_summary_counts_and_percentages(stats):
    statistics, _, _ = stats
    summary = statistics.summary()
    assert summary["total"] == 9
    assert summary["score"] == {"games": 6, "wins": 3, "draws": 1, "losses": 2, "win_rate": 50.0,
                                "draw_rate": 16.7, "loss_rate": 33.3}
    assert summary["excluded"] == {"aborted": 1, "unfinished": 1, "unknown_color": 1}
    assert summary["average_moves_games"] == 7
    assert summary["average_moves"] == round((5 * 5 + 3 * 2) / 7 / 2, 1)


def test_colors_platforms_categories_and_periods(stats):
    statistics, _, _ = stats
    colors = statistics.by_color()
    assert (colors["white"]["games"], colors["white"]["wins"], colors["white"]["losses"]) == (3, 2, 1)
    assert (colors["black"]["games"], colors["black"]["wins"], colors["black"]["draws"]) == (3, 1, 1)
    platforms = {row["key"]: row for row in statistics.by_platform()}
    assert platforms["lichess"]["total"] == 3 and platforms["lichess"]["games"] == 2
    assert platforms["local"]["total"] == 6 and platforms["local"]["games"] == 4
    categories = {row["key"]: row["games"] for row in statistics.by_category()}
    assert categories == {"rapid": 4, "blitz": 2}
    months = {row["key"]: (row["total"], row["games"]) for row in statistics.by_month()}
    assert months == {"2024-12": (1, 0), "2025-01": (3, 3), "2025-02": (2, 2), "2025-03": (3, 1)}
    assert {row["key"]: row["total"] for row in statistics.by_year()} == {"2024": 1, "2025": 8}


def test_openings_and_engine_levels(stats):
    statistics, _, _ = stats
    openings = statistics.openings()
    names = {row["name"]: row for row in openings}
    italian = next(row for name, row in names.items() if name.startswith("Italian Game"))
    assert italian["games"] == 4 and italian["small_sample"] is True
    assert italian["white"]["games"] == 3 and italian["white"]["wins"] == 2
    gambit = next(row for name, row in names.items() if name.startswith("Queen's Gambit"))
    assert (gambit["games"], gambit["wins"], gambit["draws"]) == (2, 1, 1)
    levels = {row["key"]: (row["games"], row["wins"], row["draws"], row["losses"])
              for row in statistics.against_stockfish()}
    assert levels == {5: (2, 1, 0, 1), 10: (2, 1, 1, 0), None: (0, 0, 0, 0)}
    online = statistics.against_online()
    assert online[0]["key"] == "lichess" and online[0]["games"] == 2


def test_rating_series_use_platform_values_only(stats):
    statistics, _, _ = stats
    series = statistics.rating_series()
    assert len(series) == 1
    blitz = series[0]
    assert (blitz["platform"], blitz["category"], blitz["games"]) == ("lichess", "blitz", 2)
    assert (blitz["first"], blitz["last"], blitz["change"], blitz["max"], blitz["min"]) == (1500, 1508, 8, 1508, 1500)
    assert blitz["last_after"] == 1501


def test_filters_apply_to_every_statistic(stats):
    statistics, _, profile = stats
    only_feb = ArchiveFilter(date_from="2025-02-01", date_to="2025-02-28")
    assert statistics.summary(only_feb)["score"]["games"] == 2
    assert statistics.rating_series(only_feb)[0]["games"] == 1
    mine = ArchiveFilter(profile_id=profile)
    assert statistics.summary(mine)["total"] == 9
    assert statistics.summary(ArchiveFilter(profile_id=profile + 1))["total"] == 0
    report = statistics.report(ArchiveFilter(platforms=("lichess",)))
    assert report["summary"]["total"] == 3 and report["recent"] == ["loss", "win"]


def test_empty_archive_and_spoken_summary(tmp_path):
    store = ArchiveStore.open(tmp_path / "vuoto.sqlite3")
    statistics = ArchiveStatistics(store)
    report = statistics.report()
    assert report["summary"]["total"] == 0 and report["summary"]["score"]["win_rate"] is None
    assert report["summary"]["average_moves"] is None and report["ratings"] == [] and report["openings"] == []
    assert "non contiene" in spoken_summary(report)
    store.close()


def test_statistics_match_the_database_on_synthetic_data(tmp_path):
    store = ArchiveStore.open(tmp_path / "sintetico.sqlite3")
    records = synthetic_records(300, seed=11)
    store.save_many(records)
    summary = ArchiveStatistics(store).summary()
    valid = [r for r in records if r.completion == "completed" and r.user_outcome]
    assert summary["score"]["games"] == len(valid)
    assert summary["score"]["wins"] == sum(r.user_outcome == "win" for r in valid)
    assert summary["score"]["losses"] == sum(r.user_outcome == "loss" for r in valid)
    assert summary["excluded"]["aborted"] == sum(r.completion == "aborted" for r in records)
    text = spoken_summary(ArchiveStatistics(store).report(), "Profilo sintetico")
    assert f"Su {len(valid)} partite" in text
    store.close()
