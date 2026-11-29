from dataclasses import asdict, replace
from math import isclose
import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import chess
import pytest

from robochess.geometry import MotionError, MotionProfile
from robochess.reachability import layout_candidates
from robochess.robotics.overhead import printed_profile, support_boxes
from robochess.robotics.printed_cad import export_project, layout_summary
from robochess.robotics.printed_controls import decode_frame
from robochess.robotics.printed_frame import Frame, PRINTERS, bounds, modules, runs
from robochess.session import Session


def test_printed_profile_roundtrips_and_uses_same_geometry():
    frame = Frame()
    p = printed_profile(frame)
    assert p.board_mm == 500
    assert p.arm_origin == (250.,250.,574.)
    assert support_boxes(p) == bounds(frame)
    assert MotionProfile.from_mapping(asdict(p)) == p
    assert decode_frame(json.dumps(asdict(frame))) == frame
    assert all(candidate.arm_origin[2] == candidate.printed_frame.height-1
               and support_boxes(candidate) == bounds(candidate.printed_frame) for candidate in layout_candidates(p))
    with pytest.raises(MotionError,match="Overhead"):
        MotionProfile(printed_frame=frame)


def test_size_and_beam_screen_depend_on_printed_configuration():
    f = Frame()
    assert PRINTERS["Creality K2"].volume == (260,260,260)
    assert all(length <= f.segment for r in runs(f) for _,length in modules(f,r))
    report = layout_summary(f)
    assert report["dimensions_mm"] == [768.,728.,674.]
    beam = report["beam_fem"]
    assert all(isclose(value,beam["ideal_analytic_mm"],rel_tol=1e-7)
               for value in beam["cases"][0]["midspan_mm"])
    assert beam["cases"][-1]["midspan_mm"][-1] > beam["ideal_analytic_mm"]
    with pytest.raises(ValueError,match="fuori intervallo"):
        replace(f,wall=0)


def test_frame_validates_a_simulation_move():
    s = Session(profile=printed_profile(Frame()), human_color=None)
    s.start_robot(chess.Move.from_uci("e2e4"))
    while s.active:
        s.tick(2)
    assert not s.fault and len(s.confirmed.records)==32
    assert s.game.board.peek().uci()=="e2e4"


def test_cad_step_stl_3mf_are_real_and_sized(tmp_path):
    cq = pytest.importorskip("cadquery")
    report = export_project(Frame(),tmp_path)
    assert report["parts"] > 100
    assert report["assembly_bbox_mm"] == [768.,728.,674.]
    step = next((tmp_path/"cad/step").glob("*vassoio*.step"))
    b = cq.importers.importStep(str(step)).val().BoundingBox()
    assert b.xlen == pytest.approx(195.)
    assert any((tmp_path/"cad/stl").glob("*.stl"))
    for file in (tmp_path/"cad/3mf").glob("*.3mf"):
        with ZipFile(file) as z:
            model=ET.fromstring(z.read("3D/3dmodel.model"))
            assert model.attrib["unit"]=="millimeter"
            assert model.findall(".//{*}triangle")
