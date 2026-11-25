from dataclasses import replace
import json

import chess
import pytest

from robochess.bench import BenchRun, TeachingTable
from robochess.motion import Simulator
from robochess.protocol import ArmFault


def setup_bench(fen=chess.STARTING_FEN, uci="e2e4"):
    board = chess.Board(fen)
    scene = Simulator(board)
    plan = scene.plan(board, board.parse_uci(uci))
    draft = TeachingTable.template(plan, scene.profile)
    accepted = replace(draft, segments=tuple(replace(s, accepted=True) for s in draft.segments))
    return scene, plan, accepted


@pytest.mark.parametrize(("fen", "uci", "transfers"), [
    (chess.STARTING_FEN, "e2e4", 1),
    ("k7/8/8/3pP3/8/8/8/7K w - d6 0 1", "e5d6", 2),
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1", 2),
    ("7k/P7/8/8/8/8/8/7K w - - 0 1", "a7a8n", 2),
    ("r6k/1P6/8/8/8/8/8/7K w - - 0 1", "b7a8r", 3),
])
def test_complete_sequence_and_intermediate_grips(fen, uci, transfers):
    scene, plan, table = setup_bench(fen, uci)
    bench = BenchRun(scene, plan, table)
    picked = 0
    while not bench.finished:
        before = scene.held
        bench.advance(confirmed=True)
        if before is None and scene.held is not None:
            picked += 1
    assert picked == transfers
    expected = chess.Board(fen)
    expected.push_uci(uci)
    assert scene.scene == expected.piece_map()
    assert scene.inventory == dict(plan.final_inventory)
    assert bench.joints == table.segments[-1].samples[-1]
    with pytest.raises(ArmFault):
        bench.advance(confirmed=True)


def test_explicit_approval_and_stop_after_pick_keep_partial_world():
    scene, plan, table = setup_bench()
    bench = BenchRun(scene, plan, table)
    with pytest.raises(PermissionError):
        bench.advance()
    assert bench.sample == 0 and scene.inventory == dict(plan.start_inventory)
    while scene.held is None:
        bench.advance(confirmed=True)
    bench.stop()
    assert not bench.finished and bench.stopped
    assert chess.E2 not in scene.scene and chess.E4 not in scene.scene
    with pytest.raises(ArmFault):
        bench.advance(confirmed=True)


@pytest.mark.parametrize("failure", ["missing", "pose", "accepted", "units", "gripper", "jump", "samples"])
def test_preflight_rejects_whole_table_before_any_advance(failure):
    scene, plan, table = setup_bench()
    changed = list(table.segments)
    seg = changed[-1]
    if failure == "missing":
        changed.pop()
    elif failure == "pose":
        changed[-1] = replace(seg, xyz_mm=(0, 0, 0))
    elif failure == "accepted":
        changed[-1] = replace(seg, accepted=False)
    elif failure == "samples":
        changed[-1] = replace(seg, samples=())
    else:
        target = list(seg.samples[-1])
        if failure == "units":
            target[0] = float("nan")
        elif failure == "gripper":
            target[-1] += 0.01
        elif failure == "jump":
            target[0] = 2.0
        changed[-1] = replace(seg, samples=(tuple(target),))
    with pytest.raises(ValueError):
        BenchRun(scene, plan, replace(table, segments=tuple(changed)))
    assert not scene.active
    assert scene.inventory == dict(plan.start_inventory)


def test_scene_mismatch_after_capture_pick():
    scene, plan, table = setup_bench("k7/8/8/3pP3/8/8/8/7K w - d6 0 1", "e5d6")

    def observe():
        # La presa è avvenuta; il sensore sintetico non rileva più il pezzo in pinza.
        return scene.inventory, None

    bench = BenchRun(scene, plan, table, observe=observe)
    with pytest.raises(ArmFault, match="osservata"):
        while not bench.finished:
            bench.advance(confirmed=True)
    assert bench.stopped and scene.stopped
    assert scene.held == chess.Piece.from_symbol("p")
    assert "C0" not in scene.inventory


def test_mismatch_in_deposit_before_first_sample():
    scene, plan, table = setup_bench("k7/8/8/3pP3/8/8/8/7K w - d6 0 1", "e5d6")

    def observe():
        actual = scene.inventory
        actual.pop(next(site for site in actual if site.startswith("C")))
        return actual, None

    with pytest.raises(ArmFault, match="osservata"):
        BenchRun(scene, plan, table, observe=observe)
    assert not scene.active


def test_table_roundtrip_and_profile_binding(tmp_path):
    scene, plan, table = setup_bench()
    file = tmp_path / "session.json"
    table.save_new(file)
    assert TeachingTable.load(file) == table
    with pytest.raises(FileExistsError):
        table.save_new(file)
    data = json.loads(file.read_text(encoding="utf-8"))
    data["segments"][-1]["accepted"] = "true"
    file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="accettata"):
        BenchRun(scene, plan, TeachingTable.load(file))
    profile = replace(scene.profile, speed_mm_s=scene.profile.speed_mm_s / 2)
    scene = Simulator(chess.Board(), profile)
    different = scene.plan(chess.Board(), chess.Move.from_uci("e2e4"))
    with pytest.raises(ValueError, match="altro piano"):
        BenchRun(scene, different, table)
