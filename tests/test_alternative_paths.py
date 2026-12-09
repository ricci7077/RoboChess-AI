from dataclasses import replace
from math import dist, radians
from threading import Event

import chess
import pytest

from robochess.articulated import ArticulatedRun, TrajectoryError, _capsules_overlap, obstacle_check, plan_route
from robochess.geometry import MotionError, MotionProfile
from robochess.kinematics import ArmModel
from robochess.motion import MotionPlan, Step, transfer_plan


def test_redirects_across_a_base_axis_singularity():
    profile = MotionProfile()
    start, target = (-55., 95., profile.safe_z), (0., 195., profile.safe_z)
    initial = ArmModel.from_profile(profile).inverse(start)
    plan = MotionPlan((Step("move", target, "Trasferimento"),), start, (), ())
    with pytest.raises(TrajectoryError, match="continuo e libero") as direct:
        plan_route(profile, plan, initial, max_alternatives=0)
    assert dist(direct.value.target[:2], profile.arm_origin[:2]) < 2.

    run = plan_route(profile, plan, initial, max_alternatives=12)
    assert 0 < run.alternatives_tested <= 12
    assert run.used_alternative
    assert run.plan.waypoints[0] == start and run.plan.waypoints[-1] == target
    assert len(run.plan.waypoints) > 2
    assert run.plan.waypoints == plan_route(profile, plan, initial).plan.waypoints
    clear = obstacle_check(profile, {})
    origin = start
    for step in run.plan.steps:
        for index in range(33):
            cartesian = tuple(a+(b-a)*index/32 for a, b in zip(origin, step.target))
            pose = run.at(step, cartesian)
            assert clear(pose)
            assert dist(pose.tcp, cartesian) <= profile.position_tolerance_mm
            assert pose.tcp[2] >= profile.safe_z - profile.position_tolerance_mm
        origin = step.target


def test_solves_two_blocked_segments_within_one_search_budget():
    profile = MotionProfile()
    start, target = (-55., 95., profile.safe_z), (0., 195., profile.safe_z)
    initial = ArmModel.from_profile(profile).inverse(start)
    plan = MotionPlan((Step("move", target, "Andata"), Step("move", start, "Ritorno")), start, (), ())
    with pytest.raises(TrajectoryError, match="dopo 1 alternative"):
        plan_route(profile, plan, initial, max_alternatives=1)
    run = plan_route(profile, plan, initial, max_alternatives=16)
    assert len(run.plan.waypoints) == 5
    assert run.plan.waypoints[::2] == (start, target, start)
    assert 1 < run.alternatives_tested <= 16


def test_turns_fingers_away_from_a_neighbor_and_keeps_the_piece_and_contact():
    profile = MotionProfile()
    pawn = chess.Piece(chess.PAWN, chess.WHITE)
    king = chess.Piece(chess.KING, chess.BLACK)
    inventory = {"c3": pawn, "c2": king}
    start = (*profile.site_xyz("a1")[:2], profile.safe_z)
    model = ArmModel.from_profile(profile)
    initial = model.inverse(start, is_clear=obstacle_check(profile, inventory))
    plan = transfer_plan(profile, start, inventory, [("c3", "c5")])
    with pytest.raises(TrajectoryError, match="Discesa su c3"):
        ArticulatedRun(profile, plan, initial)

    result = plan_route(profile, plan, initial, max_alternatives=6)
    assert result.used_alternative
    assert dict(result.plan.final_inventory) == {"c5": pawn, "c2": king}
    assert inventory == {"c3": pawn, "c2": king}
    pick, place = [step for step in result.plan.steps if step.kind != "move"]
    picked = result.at(pick, pick.target)
    placed = result.at(place, place.target)
    assert (pick.site, place.site) == ("c3", "c5")
    assert picked.joints[4] == pytest.approx(radians(45.))
    assert max(picked.tilt, placed.tilt) <= radians(profile.grip_tilt_deg)
    assert placed.joints[5] == profile.arm.limits[5][0]
    assert picked.joints[5] == model.grip_angle(2 * profile.radii[0])


def test_direct_plan_is_kept_and_cancellation_interrupts_search():
    profile = MotionProfile()
    start, target = (90., 90., profile.safe_z), (126., 90., profile.safe_z)
    initial = ArmModel.from_profile(profile).inverse(start)
    plan = MotionPlan((Step("move", target, "Trasferimento"),), start, (), ())
    result = plan_route(profile, plan, initial)
    assert result.plan is plan
    assert result.alternatives_tested == 0
    assert not result.used_alternative
    cancelled = Event()
    cancelled.set()
    with pytest.raises(MotionError, match="annullata"):
        plan_route(profile, plan, initial, cancelled)


def test_alternate_search_cannot_bypass_low_lateral_motion_or_a_fabricated_deposit():
    profile = MotionProfile()
    start = (*profile.site_xyz("d4")[:2], 90.)
    initial = ArmModel.from_profile(profile).inverse(start)
    plan = MotionPlan((Step("move", (*profile.site_xyz("e4")[:2], 90.), "Trasferimento"),), start, (), ())
    with pytest.raises(TrajectoryError, match="sotto la quota di sicurezza"):
        plan_route(profile, plan, initial, max_alternatives=2)
    fake = Step("place", start, "Deposito", "d4", chess.Piece(chess.KING, chess.WHITE))
    with pytest.raises(TrajectoryError, match="presa configurata"):
        ArticulatedRun(profile, replace(plan, steps=(fake,)), initial)


def test_waveshare_base_is_checked_as_a_solid():
    profile = MotionProfile()
    target = (18., 126., 24.)
    model = ArmModel.from_profile(profile)
    pose = model.inverse(target, preferred=radians(180.), pitch_window=0.)
    clear = obstacle_check(profile, {})
    assert clear(pose)
    assert not clear(pose, "", chess.Piece(chess.PAWN, chess.WHITE))
    raised = model.inverse((target[0], target[1], target[2] + 30.), pitch_window=0.)
    assert clear(raised, "", chess.Piece(chess.PAWN, chess.WHITE))


def test_capsules_keep_near_boundary_contacts_in_the_exact_check():
    first = ((0., 0., 0.), (4., 0., 0.))
    for height, overlaps in ((1. - 1e-10, True), (1., False), (1. + 1e-10, False), (3., False)):
        second = ((2., 0., height), (6., 0., height))
        assert _capsules_overlap(*first,*second,1.) is overlaps
        assert _capsules_overlap(*second,*first,1.) is overlaps


def test_capsules_detect_a_closest_approach_between_discrete_probe_points():
    first = ((0., 0., 0.), (110., 0., 0.))
    second = ((45., -46., 1.), (45., 64., 1.))
    assert _capsules_overlap(*first, *second, 1.1)
    assert not _capsules_overlap(*first, *second, .9)
