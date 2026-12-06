from dataclasses import replace
import os

import chess
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from robochess.game import Game
from robochess.geometry import MotionProfile
from robochess.session import Session
from robochess.viewport import BenchViewport, Camera, Projection, bench_mesh, chessboard_coordinates, piece_mesh


@pytest.fixture
def application():
    return QApplication.instance() or QApplication([])


def test_projection_changes_scale_with_depth_in_perspective_only():
    frame = np.array(((-50., -50., -50.), (50., 50., 50.)))
    points = np.array(((15., -20., 0.), (-15., -20., 0.), (15., 20., 0.), (-15., 20., 0.)))
    for perspective in (True, False):
        camera = Camera(-90., 0., perspective=perspective)
        screen, depth = Projection.fit(camera, frame, 500, 400).project(points)
        near = screen[0, 0] - screen[1, 0]
        far = screen[2, 0] - screen[3, 0]
        assert depth[0] > depth[2]
        if perspective:
            assert near > far
        else:
            assert near == pytest.approx(far)


def test_navigation_and_presets_do_not_change_the_session(application):
    session = Session()
    viewport = BenchViewport(session)
    viewport.resize(710, 420)
    viewport.show()
    original_pose, original_inventory = session.arm_pose, session.sim.inventory
    mouse = Qt.MouseButton
    try:
        QTest.mousePress(viewport, mouse.LeftButton, pos=QPoint(230, 170))
        QTest.mouseMove(viewport, QPoint(280, 190))
        QTest.mouseRelease(viewport, mouse.LeftButton, pos=QPoint(280, 190))
        assert viewport.camera.azimuth != Camera().azimuth
        assert viewport.camera.elevation != Camera().elevation
        QTest.mousePress(viewport, mouse.RightButton, pos=QPoint(230, 170))
        QTest.mouseMove(viewport, QPoint(250, 150))
        QTest.mouseRelease(viewport, mouse.RightButton, pos=QPoint(250, 150))
        assert viewport.camera.pan == (20., -20.)
        position = QPointF(250., 150.)
        wheel = QWheelEvent(position, position, QPoint(), QPoint(0, 120), mouse.NoButton,
                            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        application.sendEvent(viewport, wheel)
        assert viewport.camera.zoom > 1.
        for view in ("top", "side", "perspective"):
            viewport.set_view(view)
            assert viewport.view_name == view
            assert viewport.camera.perspective == (view == "perspective")
            assert not viewport.grab().isNull()
        QTest.mouseDClick(viewport, mouse.LeftButton, pos=QPoint(250, 150))
        assert viewport.camera == Camera()
        assert session.arm_pose == original_pose
        assert session.sim.inventory == original_inventory
    finally:
        viewport.close()


def test_mesh_respects_calibrated_board_and_piece_sizes():
    profile = replace(MotionProfile(), yaw_deg=2., file_rise_mm=.25, rank_rise_mm=-.18,
                      board_thickness_mm=22., second_tray_capacity=0)
    for i in chess.SQUARES:
        coordinate = chessboard_coordinates(profile, chess.square_file(i), chess.square_rank(i))
        np.testing.assert_allclose(coordinate, profile.square_xyz(i), atol=1e-10)
    _, _, frame, labels = bench_mesh(profile)
    np.testing.assert_allclose((frame[:4] - frame[4:8])[:, 2], profile.board_thickness_mm)
    assert "Deposito 1" in {label for label, _ in labels}
    assert "Riserva" not in {label for label, _ in labels}
    outlines = []
    for kind, (height, radius) in enumerate(zip(profile.heights, profile.radii), start=1):
        piece = piece_mesh(kind, chess.WHITE, height, radius)
        vertices = piece.faces.reshape(-1, 3)
        assert vertices[:, 2].max() == pytest.approx(height)
        assert vertices[:, 2].min() == pytest.approx(0.)
        assert np.linalg.norm(vertices[:, :2], axis=1).max() == pytest.approx(radius)
        outlines.append(piece.faces.tobytes())
    assert len(set(outlines)) == 6


def test_overhead_scene_renders_the_calibrated_arm_and_carried_piece():
    from robochess.kinematics import ArmModel
    from robochess.robotics.overhead import printed_profile
    from robochess.robotics.printed_frame import Frame
    from robochess.robotics.printed_mount import MountCorrection
    from robochess.viewport import held_piece_mesh, roarm_mesh

    profile = printed_profile(Frame.stepped_tray_candidate())
    correction = MountCorrection(.2,45.,-.5,.5)
    calibrated = replace(profile,mount_correction=correction)
    arm = ArmModel.from_profile(profile)
    command = arm.inverse(profile.home_xyz).joints
    nominal_pose = arm.forward(command)
    corrected_pose = ArmModel.from_profile(calibrated).forward(command)
    nominal = roarm_mesh(nominal_pose,profile)
    corrected = roarm_mesh(corrected_pose,calibrated)
    forward,_ = correction.transforms(profile.arm_origin)
    expected = np.asarray([forward(vertex) for vertex in nominal.faces.reshape(-1,3)])
    np.testing.assert_allclose(corrected.faces.reshape(-1,3),expected,atol=1.e-8)
    np.testing.assert_allclose(forward(nominal_pose.tcp),corrected_pose.tcp,atol=1.e-9)
    np.testing.assert_allclose(np.linalg.norm(corrected.normals,axis=1),1.,atol=1.e-9)

    held = chess.Piece(chess.QUEEN,chess.WHITE)
    tcp = np.asarray(corrected_pose.tcp)
    axis = np.subtract(corrected_pose.origins[-2],tcp)/calibrated.arm.tcp
    distance = (held_piece_mesh(held,corrected_pose,calibrated).faces-tcp)@axis
    grasp = profile.grip_heights[held.piece_type-1]
    assert distance.min() == pytest.approx(-grasp)
    assert distance.max() == pytest.approx(profile.heights[held.piece_type-1]-grasp)


def test_printed_overhead_views_use_the_two_tray_deck_heights(monkeypatch):
    from robochess.robotics import printed_cad
    from robochess.robotics.overhead import printed_profile, tray_plate_surfaces
    from robochess.robotics.printed_frame import Frame
    from robochess.virtual_camera import VirtualCamera

    profile = printed_profile(Frame.stepped_tray_candidate())
    surfaces = list(tray_plate_surfaces(profile))
    assert sorted(surface[0][2] for surface,_ in surfaces) == [77.,77.,77.,77.,87.,87.]
    for surface,sites in surfaces:
        assert all(point[2] == profile.site_xyz(sites[0])[2]+2. for point in surface)

    monkeypatch.setattr(printed_cad,"assembly_triangles",lambda _: ())
    mesh,markings,_,_ = bench_mesh(profile)
    for surface,_ in surfaces:
        assert np.any(np.all(np.isclose(mesh.faces,surface),axis=(1,2)))
    assert sum(np.all(np.isclose(markings.faces[:,:,2],87.1),axis=1)) == 10
    assert sum(np.all(np.isclose(markings.faces[:,:,2],77.1),axis=1)) == 20

    projected = []
    project = VirtualCamera.project

    def observe(camera, points):
        if points.shape == (4,3):
            projected.append(points.copy())
        return project(camera,points)

    monkeypatch.setattr(VirtualCamera,"project",observe)
    VirtualCamera(profile)
    for surface,_ in surfaces:
        assert any(np.allclose(polygon,surface) for polygon in projected)


def test_viewport_follows_pick_capture_paths_and_collision(application, monkeypatch):
    game = Game(chess.Board("7k/8/8/8/3pP3/8/8/K7 b - e3 0 1"))
    session = Session(game)
    viewport = BenchViewport(session)
    viewport.resize(850, 480)
    rendered = []
    render_meshes = viewport._render_meshes

    def render(projection, board, markings, profile, arm, inventory, held):
        rendered.append((arm, {site for site, _, _ in inventory}, held))
        return render_meshes(projection, board, markings, profile, arm, inventory, held)

    monkeypatch.setattr(viewport, "_render_meshes", render)
    viewport.show()
    try:
        viewport.grab()
        assert "e4" in rendered[-1][1]
        assert len(rendered[-1][1]) == 32
        assert not any(site.startswith("R") for site in rendered[-1][1])
        session.start_robot(chess.Move.from_uci("d4e3"))
        for _ in range(30):
            session.tick(10.)
            if session.sim.held:
                break
        with_trails = viewport.grab().toImage()
        pose, sites, held = rendered[-1]
        assert pose == session.arm_pose
        assert "e4" not in sites and held == chess.Piece(chess.PAWN, chess.WHITE)
        assert len(session.planned) > 2 and len(session.sim.trajectory) > 2
        viewport.set_option("planned", False)
        viewport.set_option("trail", False)
        without_trails = viewport.grab().toImage()
        assert with_trails != without_trails
        assert len(rendered) == 2
        for _ in range(40):
            session.tick(10.)
            if not session.sim.active:
                break
        viewport.grab()
        assert "C0" in rendered[-1][1] and rendered[-1][2] is None
        without_collision = viewport.grab().toImage()
        session.collision_point = session.arm_pose.tcp
        session.stop("Collisione simulata sul percorso")
        assert viewport.grab().toImage() != without_collision
        viewport.set_option("envelope", True)
        assert not viewport.grab().isNull()
    finally:
        viewport.close()
