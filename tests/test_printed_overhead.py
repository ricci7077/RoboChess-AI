from dataclasses import asdict, replace
from itertools import islice
from math import isclose
from random import Random
import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import chess
import pytest

from robochess.geometry import MotionError, MotionProfile
from robochess.reachability import layout_candidates
from robochess.robotics.overhead import printed_profile, support_boxes, tray_support_conflicts
from robochess.robotics.printed_beam import midpoint_deflection
from robochess.robotics.printed_cad import assembly_interference, assembly_triangles, export_project, layout_summary, retained_fasteners
from robochess.robotics.printed_controls import decode_settings
from robochess.robotics.printed_frame import KEY_RETAINED, Frame, PRINTERS, bounds, locking_sites, modules, runs
from robochess.session import Session


def test_printed_profile_roundtrips_and_uses_same_geometry():
    frame = Frame()
    p = printed_profile(frame)
    assert p.board_mm == 500
    assert p.arm_origin == (250.,250.,574.)
    assert support_boxes(p) == bounds(frame)
    assert MotionProfile.from_mapping(asdict(p)) == p
    assert decode_settings(json.dumps(asdict(frame))).frame == frame
    printer = decode_settings('{"printer":"Creality K2","printer_z":235,"supported_materials":["PA"]}',
                              {"printer_z":"auto","supported_materials":"PETG, ASA","actual_enclosure":"auto"}).frame
    assert printer.printer_settings.volume == (260, 260, 260)
    assert printer.printer_settings.enclosure == "chiusa"
    assert printer.printer_settings.materials == ("PETG", "ASA")
    assert all(candidate.arm_origin[2] == candidate.printed_frame.height-1
               and support_boxes(candidate) == bounds(candidate.printed_frame) for candidate in layout_candidates(p))
    with pytest.raises(MotionError,match="Overhead"):
        MotionProfile(printed_frame=frame)


def test_printed_mount_yaw_roundtrips_and_migrates_legacy_profiles():
    frame=replace(Frame.stepped_tray_candidate(),arm_yaw_deg=-.25)
    profile=printed_profile(frame)
    assert profile.arm_yaw_deg==-.25
    assert support_boxes(profile)==support_boxes(printed_profile(replace(frame,arm_yaw_deg=0.)))
    assert MotionProfile.from_mapping(asdict(profile))==profile
    assert all(candidate.arm_yaw_deg==candidate.printed_frame.arm_yaw_deg==-.25
               for candidate in layout_candidates(profile))
    previous=asdict(profile)
    previous["printed_frame"].pop("arm_yaw_deg")
    assert MotionProfile.from_mapping(previous)==profile
    nested=asdict(profile)
    nested.pop("arm_yaw_deg")
    assert MotionProfile.from_mapping(nested)==profile
    with pytest.raises(MotionError,match="imbardata"):
        replace(profile,arm_yaw_deg=0.)
    with pytest.raises(ValueError,match="Imbardata"):
        replace(frame,arm_yaw_deg=float("inf"))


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


def test_rectangular_bed_selects_only_geometrically_valid_rotations():
    from robochess.robotics.printed_frame import Printer

    printer = Printer((155,250,250),margin=6.)
    assert printer.flat_rotation((190.,60.,20.))==90
    assert printer.flat_rotation((60.,190.,20.))==0
    assert printer.flat_rotation((155.,190.,20.)) is None
    assert printer.flat_rotation((60.,190.,239.)) is None


def test_cad_step_stl_3mf_are_real_and_sized(tmp_path):
    cq = pytest.importorskip("cadquery")
    report = export_project(Frame(),tmp_path)
    assert report["parts"] > 100
    assert report["assembly_bbox_mm"] == [768.,728.,674.]
    import json
    from robochess.robotics.printed_frame import PRINTERS

    guidance = json.loads((tmp_path/"slicer_profiles"/"geometric_only.json").read_bytes())
    rows = json.loads((tmp_path/"bill_of_materials"/"parts.json").read_bytes())
    assert set(guidance["printers"])==set(PRINTERS)
    assert sum(len(printer["assigned_parts"]) for printer in guidance["printers"].values())==len(rows)
    for row in rows:
        printer = PRINTERS[row["printer_geometric"]]
        dimensions = tuple(row[f"{axis}_mm"] for axis in "xyz")
        assert printer.flat_rotation(dimensions)==row["plate_rotation_deg"]
    tray = next(row for row in rows if row["component"]=="vassoio_5_posizioni")
    assert tray["material_candidate"]=="PETG per prove"
    assert tray["mass_reference_material"]=="ASA"
    assert tray["material_status"]=="presente nei materiali dichiarati"

    step = next((tmp_path/"cad/step").glob("*vassoio*.step"))
    b = cq.importers.importStep(str(step)).val().BoundingBox()
    assert b.xlen == pytest.approx(195.)
    assert any((tmp_path/"cad/stl").glob("*.stl"))
    for file in (tmp_path/"cad/3mf").glob("*.3mf"):
        with ZipFile(file) as z:
            model=ET.fromstring(z.read("3D/3dmodel.model"))
            assert model.attrib["unit"]=="millimeter"
            assert model.findall(".//{*}triangle")

def test_ribbed_geometry_and_uniform_beam_test():
    ref, lean = Frame(), Frame.ribbed_candidate()
    comparison, thin = layout_summary(ref), layout_summary(lean)
    assert thin["section_i_mm4"] > comparison["section_i_mm4"]
    assert thin["thin_shell_j_mm4"] > comparison["thin_shell_j_mm4"]
    assert thin["locking_hole_wall_mm"] == comparison["locking_hole_wall_mm"]
    assert thin["panel_slenderness"] < comparison["panel_slenderness"]
    assert [length for _,length in modules(lean,runs(lean)[0])] == [200.,200.,185.5]
    assert midpoint_deflection(600.,1.6e9,0.,12,uniform_load=.02) == pytest.approx(
        5*.02*600**4/(384*1.6e9))
    assert replace(lean,printer="Creality K2").printer_settings.volume == (260,260,260)


def test_cad_tessellation_matches_assembled_extent():
    pytest.importorskip("cadquery")
    from scripts.check_printed_exports import extent

    f = Frame.ribbed_candidate()
    triangles = assembly_triangles(f)
    assert len(triangles) > 1000
    measured = extent(vertex for face in triangles for vertex in face)
    assert measured == pytest.approx(layout_summary(f)["dimensions_mm"])


def test_spaceframe_reactions_and_lateral_topology():
    from robochess.robotics.printed_spaceframe import solve

    f = Frame.ribbed_candidate()
    two_posts = solve(replace(f,architecture="Portale"),4,(0.,3.,-9.5468))
    four_posts = solve(f,4,(0.,3.,-9.5468),modal=True)
    assert four_posts["support_force_n"] == pytest.approx(
        [-value for value in four_posts["loaded_force_n"]],abs=1e-7)
    assert 0 < four_posts["mount_delta_mm"][1] < two_posts["mount_delta_mm"][1]
    lattice = solve(replace(f,architecture="Reticolare"),4,(0.,3.,-9.5468))
    assert lattice["support_force_n"] == pytest.approx([-n for n in lattice["loaded_force_n"]],abs=1e-7)
    assert 0 < lattice["mount_delta_mm"][1] < four_posts["mount_delta_mm"][1]
    light, loaded = four_posts["modal"]
    assert all(0 < f_loaded <= f_light+1e-8
               for f_loaded,f_light in zip(loaded["frequencies_hz"],light["frequencies_hz"],strict=True))
    assert all(0 <= share <= 1. for share in light["mount_to_max_displacement"])
    refined = solve(f,8,modal=True)["modal"][0]
    assert refined["frequencies_hz"][0] == pytest.approx(light["frequencies_hz"][0],rel=.01)

    moment = (0.,0.,1000.)
    torsion = solve(f,4,(0.,0.,0.),self_weight=False,point_moment=moment)
    assert torsion["support_force_n"] == pytest.approx((0.,0.,0.),abs=1e-8)
    assert torsion["loaded_moment_about_mount_nmm"] == pytest.approx(moment)
    assert torsion["support_moment_about_mount_nmm"] == pytest.approx((0.,0.,-1000.),abs=1e-7)
    assert torsion["mount_rotation_rad"][2] > 0.


def test_splice_screen_keeps_cad_locations_and_balances_service_and_torsion():
    from robochess.robotics.printed_frame import splice_centers
    from robochess.robotics.printed_spaceframe import solve, splice_study

    frame = Frame.ribbed_candidate()
    study = splice_study(frame)
    assert study["splice_centers_mm"] == [point for point, _ in splice_centers(frame)]
    assert len(study["splice_centers_mm"]) == 14
    scenarios = [item["samples"][-1] for item in study["scenarios"]]
    rigid = solve(frame, 8, (0., 3., -9.5468), modal=True)
    # The rediscretization preserves total self-weight. Its lumped nodal distribution changes.
    assert scenarios[0]["service"]["loaded_force_n"] == pytest.approx(rigid["loaded_force_n"],abs=1e-8)
    continuous = solve(frame, 8, self_weight=False)
    with_stations = solve(frame, 8, self_weight=False, splice_stiffness=float("inf"))
    assert with_stations["mount_delta_mm"] == pytest.approx(continuous["mount_delta_mm"], abs=1e-8)
    assert scenarios[0]["service"]["max_splice_rotation_rad"] == 0.
    vertical_deflections = [-case["service"]["mount_delta_mm"][2] for case in scenarios]
    frequencies = [case["service"]["modal"][0]["frequencies_hz"][0] for case in scenarios]
    torsion_angles = [case["unit_torsion"]["mount_rotation_rad"][2] for case in scenarios]
    assert vertical_deflections == sorted(vertical_deflections)
    assert frequencies == sorted(frequencies, reverse=True)
    assert torsion_angles == sorted(torsion_angles)
    assert vertical_deflections[-1] > 4 * vertical_deflections[0]
    for case in scenarios:
        for load in (case["service"], case["unit_torsion"]):
            assert load["support_force_n"] == pytest.approx([-n for n in load["loaded_force_n"]], abs=1e-7)
            assert load["support_moment_about_mount_nmm"] == pytest.approx(
                [-nmm for nmm in load["loaded_moment_about_mount_nmm"]], abs=1e-5)


def test_splice_directional_stiffness_follows_member_axis_and_preserves_equilibrium():
    from robochess.robotics.printed_spaceframe import SpliceStiffness, solve

    frame = Frame.ribbed_candidate()
    k = 3.e6
    soft_twist = SpliceStiffness(k,k/10.)
    assert soft_twist.along_axis(0).diagonal().tolist()==[k/10.,k,k]
    assert soft_twist.along_axis(2).diagonal().tolist()==[k,k,k/10.]
    case = dict(self_weight=False,point_force=(0.,0.,0.),point_moment=(1000.,0.,0.))
    legacy = solve(frame,8,splice_stiffness=k,**case)
    isotropic = solve(frame,8,splice_stiffness=SpliceStiffness(k,k),**case)
    soft = solve(frame,8,splice_stiffness=soft_twist,**case)
    assert isotropic["mount_rotation_rad"]==pytest.approx(legacy["mount_rotation_rad"],abs=1e-10)
    assert soft["mount_rotation_rad"][0]>4*isotropic["mount_rotation_rad"][0]
    assert soft["support_force_n"]==pytest.approx((0.,0.,0.),abs=1e-7)
    assert soft["support_moment_about_mount_nmm"]==pytest.approx((-1000.,0.,0.),abs=1e-5)
    assert solve(replace(Frame(),height=567.5),8,splice_stiffness=k)["minimum_element_mm"]>20.
    with pytest.raises(ValueError,match="finite e positive"):
        SpliceStiffness(k,0.)


def test_member_end_actions_match_an_analytical_cantilever():
    import numpy as np

    from robochess.robotics.printed_spaceframe import _member_end_actions, element, solve

    base, tip = (0.,0.,0.), (100.,0.,0.)
    stiffness, length = element(base, tip, 1000., 400., 25., 50., 75.)
    displacement = np.zeros(12)
    displacement[6:] = np.linalg.solve(stiffness[6:,6:], (10.,5.,0.,100.,0.,0.))
    root, free_end = _member_end_actions(base,tip,stiffness@displacement,25.,50.,5.)
    assert root[0] == base and free_end[0] == tip
    expected = {"axial_force_n":10., "shear_force_n":5., "torsion_nmm":100.,
                "bending_nmm":5.*length, "nominal_normal_stress_bound_mpa":50.4}
    assert root[1] == pytest.approx(expected)
    assert free_end[1]["bending_nmm"] == pytest.approx(0.,abs=1.e-10)
    assert free_end[1]["axial_force_n"] == pytest.approx(10.)

    frame = Frame.lattice_candidate()
    detailed = solve(frame,4,member_actions=True)
    peaks = detailed.pop("member_action_peaks")
    assert detailed.pop("modeled_member_mass_kg") > 0.
    assert detailed == solve(frame,4)
    assert set(peaks) == {"posts","crossbeams","braces"}
    assert "nominal_normal_stress_bound_mpa" not in peaks["braces"]
    assert all(peak["end_mm"] in peak["element_mm"] for family in peaks.values() for peak in family.values())


def test_cad_weight_projection_replaces_gravity_and_preserves_its_eccentric_moment():
    import numpy as np

    from robochess.robotics.printed_spaceframe import GRAVITY, SpliceStiffness, _cad_point_motion, solve

    mass, center = 2., (25.,10.,5.)
    a,b = (0.,0.,0.),(100.,0.,0.)
    motion,gap = _cad_point_motion(((mass,center),),((a,b),),(((a,b,list(range(12))),),),12)
    loads = -mass*GRAVITY*motion[0,2,:]
    ends = loads.reshape(2,6)
    weight = (0.,0.,-mass*GRAVITY)
    assert gap == pytest.approx((10.**2+5.**2)**.5)
    assert ends[:,2] == pytest.approx((weight[2]*.75,weight[2]*.25))
    assert (ends[:,3:] + np.cross((a,b),ends[:,:3])).sum(axis=0) == pytest.approx(np.cross(center,weight))

    frame = Frame.stepped_tray_candidate()
    masses = ((1.,(50.,563.,640.)),(3.,(340.,245.,592.)))
    result = solve(frame,4,point_force=(0.,0.,0.),splice_stiffness=SpliceStiffness(3.e6,1.e6),cad_masses=masses)
    moment = sum(np.cross(np.subtract(point,result["mount_load_point_mm"]),(0.,0.,-kg*GRAVITY))
                 for kg,point in masses)
    assert result["cad_body_mass_kg"] == 4.
    assert result["loaded_force_n"] == pytest.approx((0.,0.,-4.*GRAVITY))
    assert result["loaded_moment_about_mount_nmm"] == pytest.approx(moment)
    assert result["support_moment_about_mount_nmm"] == pytest.approx(-moment,abs=1.e-6)


def test_cad_modal_solver_matches_point_masses_with_massless_rotations():
    from math import pi

    import numpy as np

    from robochess.robotics.printed_spaceframe import ROBOT_MASS_KG, _cad_point_modes

    diagonal = np.array((1.,4.,9.,10.,10.,10.,3.,5.,8.,10.,10.,10.))
    motion = np.zeros((1,3,12))
    motion[0,:,:3] = np.eye(3)
    modes = _cad_point_modes(np.diag(diagonal),list(range(12)),motion,[2.],6,np.zeros(3),12)
    for mode in modes:
        robot_mass = ROBOT_MASS_KG + mode["hypothetical_payload_kg"]
        expected = np.sort(np.r_[diagonal[:3]*500.,diagonal[6:9]*1000./robot_mass])
        assert mode["frequencies_hz"] == pytest.approx(np.sqrt(expected[:4])/(2*pi))
        assert all(0. <= ratio <= 1. for ratio in mode["mount_to_max_displacement"])


def test_cad_projection_keeps_the_same_line_when_beam_mesh_changes():
    from robochess.robotics.printed_spaceframe import _cad_point_motion

    a,b,c,d = (0.,0.,0.),(100.,0.,0.),(0.,0.,2.),(100.,0.,2.)
    middle = (50.,0.,2.)
    lines = ((a,b),(c,d))
    coarse = (((a,b,list(range(12))),),((c,d,list(range(12,24))),))
    fine = (((a,b,list(range(12))),),
            ((c,middle,list(range(12,18))+list(range(24,30))),
             (middle,d,list(range(24,30))+list(range(18,24)))))
    for model in (coarse,fine):
        motion,distance = _cad_point_motion(((1.,(30.,0.,1.)),),lines,model,30)
        assert distance == pytest.approx(1.)
        assert not motion[:,:,12:].any()
        assert motion[0,2,2] == pytest.approx(.7)
        assert motion[0,2,8] == pytest.approx(.3)


def test_cad_splice_sweep_combines_elastic_joints_and_step_mass():
    from robochess.robotics.printed_spaceframe import directional_splice_study

    frame = Frame.stepped_tray_candidate()
    masses = ((2.,(50.,563.,640.)),(3.,(340.,245.,592.)))
    result = directional_splice_study(frame,3.e6,cad_masses=masses)
    modes = {(row["bending_ratio"],row["twisting_ratio"]):row["samples"][-1]["frequencies_hz"]
             for row in result["scenarios"]}
    assert len(modes) == 9
    for mode in modes.values():
        assert len(mode) == 4 and 0. < mode[0] <= mode[-1]
    for bending in (.1,1.,10.):
        assert modes[bending,.1][0] <= modes[bending,1.][0] + 1.e-8
        assert modes[bending,1.][0] <= modes[bending,10.][0] + 1.e-8
    for sample in (item for row in result["scenarios"] for item in row["samples"]):
        assert sample["max_force_residual_n"] < 1.e-8
        assert sample["max_moment_residual_nmm"] < 1.e-5


def test_spaceframe_respects_configured_mount_offsets_and_load_equilibrium():
    from robochess.robotics.printed_spaceframe import solve

    frame = Frame.ribbed_candidate()
    force = (0.,0.,-9.5468)
    center = solve(frame,4,force,self_weight=False,modal=True)
    positive = replace(frame,offset_x=5.,offset_y=25.)
    negative = replace(positive,offset_y=-25.)
    plus = solve(positive,4,force,self_weight=False,modal=True)
    minus = solve(negative,4,force,self_weight=False,modal=True)
    assert plus["beam_load_node_mm"][:2] == [255.,250.]
    assert plus["mount_load_point_mm"][:2] == list(printed_profile(positive).arm_origin[:2])
    assert minus["mount_load_point_mm"][:2] == [255.,225.]
    assert plus["support_force_n"] == pytest.approx((0.,0.,9.5468),abs=1e-8)
    assert plus["loaded_moment_about_mount_nmm"] == pytest.approx((0.,0.,0.),abs=1e-8)
    assert plus["support_moment_about_mount_nmm"] == pytest.approx((0.,0.,0.),abs=1e-6)
    assert plus["mount_rotation_rad"][0] == pytest.approx(-minus["mount_rotation_rad"][0],abs=1e-9)
    assert plus["mount_rotation_rad"][0] < -1e-6
    equivalent = solve(replace(positive,offset_y=0.),4,force,self_weight=False,
                       point_moment=(25.*force[2],0.,0.))
    assert plus["mount_rotation_rad"] == pytest.approx(equivalent["mount_rotation_rad"],abs=1e-9)
    theta_x,_,theta_z = equivalent["mount_rotation_rad"]
    dx,dy,dz = equivalent["mount_delta_mm"]
    assert plus["mount_delta_mm"] == pytest.approx((dx-25.*theta_z,dy,dz+25.*theta_x),abs=1e-9)
    assert plus["mount_delta_mm"][2] == pytest.approx(minus["mount_delta_mm"][2],abs=1e-8)
    assert plus["modal"][0]["frequencies_hz"] == pytest.approx(minus["modal"][0]["frequencies_hz"],rel=1e-7)
    assert plus["modal"][0]["frequencies_hz"][0] < center["modal"][0]["frequencies_hz"][0]


def test_portal_exports_the_geometry_used_for_simulation(tmp_path):
    pytest.importorskip("cadquery")
    frame = replace(Frame.ribbed_candidate(), architecture="Portale")
    assert len(tray_support_conflicts(printed_profile(frame))) == 6
    frame = replace(frame, tray_y=20.)
    profile = printed_profile(frame)
    report = export_project(frame, tmp_path)
    assert MotionProfile.from_mapping(asdict(profile)) == profile
    assert support_boxes(profile) == bounds(frame)
    assert report["assembly_bbox_mm"] == report["dimensions_mm"] == [768., 102., 684.5]
    assert report["solid_interference_mm3"] == []
    assert report["tray_frame_envelope_conflicts"] == []
    x_limit, y_limit = (a["hypothetical_edge_liftoff_n"][0] for a in report["tipping_screen"]["axes"])
    assert 0 < y_limit < x_limit
    assert (tmp_path / "assembly" / "SPERIMENTALE_telaio_virtuale.step").exists()
    assert (tmp_path / "assembly" / "SPERIMENTALE_vassoi_posizionati.step").exists()


def test_retained_joint_assembly_has_a_keeper_at_every_locking_site(tmp_path):
    cq = pytest.importorskip("cadquery")
    frame = replace(Frame.ribbed_candidate(), joint=KEY_RETAINED)
    assert len(locking_sites(frame)) == 50
    report = export_project(frame, tmp_path)
    assert report["parts"] == 170
    assert not report["solid_interference_mm3"]
    rows = json.loads((tmp_path/"bill_of_materials/parts.json").read_text(encoding="utf-8"))
    keeper = next(row for row in rows if row["component"] == "fermo_trasversale")
    assert (keeper["x_mm"], keeper["y_mm"], keeper["z_mm"]) == (17.5, 10., 3.)
    assembly = cq.importers.importStep(str(tmp_path/"assembly/SPERIMENTALE_telaio_virtuale.step"))
    assert len(assembly.solids().vals()) == 149
    assert support_boxes(printed_profile(frame)) == bounds(frame)


def test_keeper_blocks_geometric_key_withdrawal():
    cq = pytest.importorskip("cadquery")
    key, keeper, tail = retained_fasteners(cq, 94.)
    keeper = keeper.translate((tail,0,0))
    assert not assembly_interference([key.val(), keeper.val()])
    assert assembly_interference([key.translate((-2,0,0)).val(), keeper.val()])
    assert not assembly_interference([key.val(), keeper.translate((0,0,-18)).val()])


def test_lattice_braces_are_shared_by_cad_and_collision_bounds(tmp_path):
    cq = pytest.importorskip("cadquery")
    from robochess.robotics.printed_braces import LAP_HALF, brace_layout

    frame = Frame.lattice_candidate()
    braces = brace_layout(frame)
    assert len(braces) == 4 and sum(b.count for b in braces) == 16
    assert all(b.stride+2*LAP_HALF <= frame.segment for b in braces)
    profile = printed_profile(frame)
    assert MotionProfile.from_mapping(asdict(profile)) == profile
    assert len(support_boxes(profile)) > len(bounds(Frame.ribbed_candidate()))
    report = export_project(frame,tmp_path)
    assert report["dimensions_mm"] == report["assembly_bbox_mm"] == [806.,766.,684.5]
    assert report["parts"] == 152 and not report["solid_interference_mm3"]
    assert not report["tray_frame_envelope_conflicts"] and not report["unassigned_sizes"]
    assembly = cq.importers.importStep(str(tmp_path/"assembly/SPERIMENTALE_telaio_virtuale.step"))
    assert len(assembly.solids().vals()) == 85


def test_lattice_camera_position_clears_the_front_brace():
    from robochess.robotics.overhead import camera_visibility

    frame = Frame.lattice_candidate()
    profile = printed_profile(frame)
    parked = Session(profile=profile).arm_pose
    assert not camera_visibility(profile,parked,Frame.ribbed_candidate().camera)["h1"]
    assert all(camera_visibility(profile,parked,frame.camera).values())


def test_raised_trays_add_clearance_without_overlapping_the_frame(tmp_path):
    from scripts.printed_overhead import empty_deposit_contacts
    from robochess.articulated import _touches_box
    from robochess.robotics.overhead import raised_tray_support_boxes

    original = Frame.ribbed_candidate()
    raised = Frame.raised_tray_candidate()
    for frame, reachable in ((original,10),(raised,30)):
        contacts = empty_deposit_contacts(frame)["slots"]
        assert sum(slot["pick_solutions"] > 0 and slot["place_solutions"] > 0 for slot in contacts) == reachable
    profile = printed_profile(raised)
    assert len(support_boxes(profile)) == len(bounds(raised)) + 12
    assert not tray_support_conflicts(profile)
    x,y,z = profile.site_xyz("C14")
    stands = raised_tray_support_boxes(profile)
    bottom,top = (x,y,z),(x,y,z+64.)
    assert any(_touches_box(bottom,top,lo,hi,14.) for lo,hi in stands)
    assert not any(_touches_box(bottom,top,lo,hi,(14.,14.,0.)) for lo,hi in stands)
    assert any(_touches_box((x,y,z-10),top,lo,hi,(14.,14.,0.)) for lo,hi in stands)
    cq = pytest.importorskip("cadquery")
    report = export_project(raised,tmp_path)
    assert report["parts"] == 128 and not report["raised_tray_assembly_interference_mm3"]
    trays = cq.importers.importStep(str(tmp_path/"assembly/SPERIMENTALE_vassoi_posizionati.step")).solids().vals()
    assert len(trays) == 18


def test_support_filter_keeps_exact_collisions_and_boundary_contacts():
    from robochess.articulated import _support_collision_checker, _touches_box

    boxes = (((0.,0.,0.),(10.,10.,10.)),((26.,-8.,3.),(41.,8.,12.)))
    filtered = _support_collision_checker(boxes)
    segments = [((-5.,5.,12.),(15.,5.,12.)),((-5.,5.,12.00000001),(15.,5.,12.00000001)),
                ((-2.,5.,5.),(-2.+1e-10,5.,5.)),((12.,8.,0.),(8.,12.,0.))]
    rng = Random(661)
    segments.extend((tuple(rng.uniform(-15.,50.) for _ in range(3)),
                     tuple(rng.uniform(-15.,50.) for _ in range(3))) for _ in range(500))
    for radius in (0.,2.,6.,14.,(0.,2.,6.),(3.,0.,5.),(2.,2.,0.)):
        for start,end in segments:
            assert filtered(start,end,radius) == any(_touches_box(start,end,low,high,radius)
                                                     for low,high in boxes)
    assert filtered(*segments[0],2.) and not filtered(*segments[1],2.)
    assert filtered(*segments[0],(0.,0.,2.)) and not filtered(*segments[1],(0.,0.,2.))
    assert not _support_collision_checker(())(*segments[0],2.)


def test_stepped_trays_share_site_geometry_and_collision_surfaces():
    from robochess.robotics.overhead import tray_stands
    from scripts.printed_overhead import empty_deposit_contacts

    frame = Frame.stepped_tray_candidate()
    profile = printed_profile(frame)
    profile = MotionProfile.from_mapping(asdict(profile))
    assert len(profile.trays) == 6
    assert profile.safe_z == 240.
    for index in range(30):
        x,y,z = profile.site_xyz(f"C{index}")
        assert z == (85. if index%15 >= 10 else 75.)
        assert profile.surface_z((x,y,z)) == z
    inner, outer = (profile.site_xyz(site) for site in ("C9","C14"))
    boundary = tuple((a+b)/2 for a,b in zip(inner,outer))
    assert max(profile.supports(boundary,margin_mm=.1)) == 85.
    assert sorted(height for _,height in tray_stands(profile)) == [88.]*8 + [98.]*4
    assert not tray_support_conflicts(profile)
    for piece_type in range(chess.PAWN,chess.KING):
        contacts = empty_deposit_contacts(frame,piece_type)["slots"]
        assert len(contacts) == 30
        assert all(slot["pick_solutions"] and slot["place_solutions"] for slot in contacts)


@pytest.mark.parametrize(("history","notation"),[
    (("e2e4","d7d5"),"e4d5"),
    (("e2e4","a7a6","e4e5","d7d5"),"e5d6"),
])
def test_stepped_trays_complete_capture_across_two_joint_branches(history,notation):
    from robochess.game import Game

    board = chess.Board()
    for previous in history:
        board.push_uci(previous)
    move = board.parse_uci(notation)
    session = Session(Game(board),printed_profile(Frame.stepped_tray_candidate()),human_color=None)
    identities = {record.identity for record in session.confirmed.records}

    session.start_robot(move)
    route = session.articulated.plan
    actions = [step for step in route.steps if step.kind!="move"]
    assert [step.identity for step in actions] == ["d7","d7","e2","e2"]
    assert any(step.label=="Raccordo a pinza vuota dopo la cattura" for step in route.steps)
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at(actions[1].site).identity == "d7"
    assert session.confirmed.at(chess.square_name(move.to_square)).identity == "e2"
    assert {record.identity for record in session.confirmed.records} == identities


def test_stepped_trays_capture_from_the_confirmed_game_pose():
    from pathlib import Path
    from robochess.game import Game
    from robochess.inventory import PhysicalInventory

    report_dir = (Path(__file__).resolve().parents[1]
                  /"hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    campaign = json.loads((report_dir/"synthetic_games_extended_campaign.json").read_text(encoding="utf-8"))
    case = next(row for row in campaign["cases"] if row["id"]=="04-gambetto-donna")
    failure = case["failures"][0]
    state = failure["before"]
    board = chess.Board(state["fen"])
    move = board.parse_uci(failure["move"])
    profile = MotionProfile.from_mapping(case["profile"])
    stock = PhysicalInventory.load(state["inventory"],board,profile)
    session = Session(Game(board),profile,human_color=None,stock=stock)
    session.sim.record_manual_pose(tuple(state["tcp"]))
    session.arm_pose = session.arm_model.forward(tuple(state["joints"]))
    captured = stock.at("c4").identity
    advancing = stock.at("d5").identity

    session.start_robot(move)
    route = session.articulated.plan
    assert any(step.label=="Trasferimento articolare sulla scacchiera" for step in route.steps)
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at("c4").identity==advancing
    assert next(r.site for r in session.confirmed.records if r.identity==captured) in profile.deposit_sites
    assert {r.identity for r in session.confirmed.records}=={r.identity for r in stock.records}


def test_stepped_trays_use_contact_columns_for_captured_piece(monkeypatch):
    from robochess.game import Game
    from robochess.motion import MoveRequest

    board = chess.Board()
    for previous in ("e2e4","d7d5"):
        board.push_uci(previous)
    move = board.parse_uci("e4d5")
    session = Session(Game(board),printed_profile(Frame.stepped_tray_candidate()),human_color=None)
    identities = {record.identity for record in session.confirmed.records}
    original_plans = MoveRequest.plans

    def plans_for_c0(request):
        for plan in original_plans(request):
            deposit = next(step for step in plan.steps if step.kind=="place")
            if deposit.site=="C0":
                yield plan

    # Exercise the normal command with a single selected deposit candidate.
    monkeypatch.setattr(MoveRequest,"plans",plans_for_c0)
    session.start_robot(move)
    route = session.articulated.plan
    assert any(step.label=="Trasferimento articolare del deposito" for step in route.steps)
    assert [(step.site,step.identity) for step in route.steps if step.kind!="move"]==[
        ("d5","d7"),("C0","d7"),("e4","e2"),("d5","e2"),
    ]
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at("C0").identity=="d7"
    assert session.confirmed.at("d5").identity=="e2"
    assert {record.identity for record in session.confirmed.records}==identities


@pytest.mark.parametrize(("history","notation","rook_source","rook_target"),[
    (("g1f3","g8f6","e2e4","e7e5","f1c4","f8c5"),"e1g1","h1","f1"),
    (("g1f3","g8f6","e2e4","e7e5","f1c4","f8c5","a2a3"),"e8g8","h8","f8"),
    (("d2d4","d7d5","b1c3","b8c6","c1f4","c8f5","d1d2","d8d7"),"e1c1","a1","d1"),
    (("d2d4","d7d5","b1c3","b8c6","c1f4","c8f5","d1d2","d8d7","a2a3"),"e8c8","a8","d8"),
])
def test_stepped_trays_complete_castling_with_configured_king_contact(history,notation,rook_source,rook_target):
    from dataclasses import replace
    from robochess.game import Game

    board = chess.Board()
    for previous in history:
        board.push_uci(previous)
    move = board.parse_uci(notation)
    default = printed_profile(Frame.stepped_tray_candidate())
    profile = replace(default,grip_heights=(*default.grip_heights[:-1],58.),safe_z=250.)
    session = Session(Game(board),profile,human_color=None)
    identities = {record.identity for record in session.confirmed.records}

    session.start_robot(move)
    route = session.articulated.plan
    king_source = notation[:2]
    assert [s.identity for s in route.steps if s.kind!="move"]==[king_source,king_source,rook_source,rook_source]
    assert any(s.label=="Trasferimento articolare del re" for s in route.steps)
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at(notation[2:]).identity==king_source
    assert session.confirmed.at(rook_target).identity==rook_source
    assert {record.identity for record in session.confirmed.records}==identities


def test_stepped_trays_castle_long_with_an_occupied_tray_from_the_game():
    from dataclasses import replace
    from robochess.game import Game
    from scripts.verify_robotics import initial_board

    board = initial_board("e4 e5 Nf3 Nc6 Nc3 Nf6 d3 d5 exd5 Nxd5 Nxd5 Qxd5 Be3 f5 Be2 Bd7 O-O")
    assert board.fen()=="r3kb1r/pppb2pp/2n5/3qpp2/8/3PBN2/PPP1BPPP/R2Q1RK1 b kq - 3 9"
    move = board.parse_uci("e8c8")
    default = printed_profile(Frame.stepped_tray_candidate())
    profile = replace(default,grip_heights=(*default.grip_heights[:-1],58.),safe_z=250.)
    session = Session(Game(board),profile,human_color=None)
    identities = {record.identity for record in session.confirmed.records}
    assert len(identities)==32 and any(r.site in profile.deposit_sites for r in session.confirmed.records)

    session.start_robot(move)
    route = session.articulated.plan
    assert any(step.label=="Trasferimento articolare del re" for step in route.steps)
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at("c8").identity=="e8"
    assert session.confirmed.at("d8").identity=="a8"
    assert {record.identity for record in session.confirmed.records}==identities


def test_stepped_trays_segment_floor_keeps_nearby_pieces_and_the_global_default():
    from robochess.motion import Step, _clear_segment

    default = printed_profile(Frame.stepped_tray_candidate())
    profile = replace(default, grip_heights=(*default.grip_heights[:-1], 58.), safe_z=250.)
    start = (*profile.site_xyz("h8")[:2], 175.)
    end = (*profile.site_xyz("g7")[:2], 175.)
    held = chess.Piece(chess.KING, chess.BLACK)
    remote = {"C19": chess.Piece(chess.QUEEN, chess.WHITE)}
    default_step = Step("move", end, "Transito", inventory_clearance=True)
    with pytest.raises(MotionError, match="quota di sicurezza"):
        _clear_segment(profile, start, default_step, remote, held)

    scoped_step = replace(default_step, segment_clearance=True)
    _clear_segment(profile, start, scoped_step, remote, held)
    lower_step = replace(scoped_step, target=(*end[:2], 130.))
    nearby = remote | {"g7": chess.Piece(chess.QUEEN, chess.WHITE)}
    with pytest.raises(MotionError, match="quota di sicurezza"):
        _clear_segment(profile, (*start[:2], 130.), lower_step, nearby, held)


@pytest.mark.parametrize(("scenario", "notation", "rook"), [
    ("08-en-passant", "h8g7", None),
    ("10-finale", "h8h7", None),
    ("03-siciliana", "e1c1", ("a1", "d1")),
    ("07-arrocco-bianco", "e1c1", ("a1", "d1")),
])
def test_stepped_trays_king_corridor_from_confirmed_game_pose(scenario, notation, rook):
    from pathlib import Path

    from robochess.game import Game
    from robochess.inventory import PhysicalInventory

    report_dir = (Path(__file__).resolve().parents[1]
                  / "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    campaign = json.loads((report_dir / "synthetic_games_extended_campaign.json").read_text(encoding="utf-8"))
    case = next(row for row in campaign["cases"] if row["id"] == scenario)
    failure = case["failures"][0]
    state = failure["before"]
    board = chess.Board(state["fen"])
    move = board.parse_uci(notation)
    assert failure["move"] == notation
    profile = MotionProfile.from_mapping(case["profile"])
    stock = PhysicalInventory.load(state["inventory"], board, profile)
    session = Session(Game(board), profile, human_color=None, stock=stock)
    session.sim.record_manual_pose(tuple(state["tcp"]))
    session.arm_pose = session.arm_model.forward(tuple(state["joints"]))

    session.start_robot(move)
    route = session.articulated.plan
    assert any(step.segment_clearance for step in route.steps)
    assert session.confirmed == stock
    for _ in range(5 * len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek() == move
    transfers = [(notation[:2], notation[2:])]
    if rook is not None:
        transfers.append(rook)
    for source, target in transfers:
        assert session.confirmed.at(target).identity == stock.at(source).identity
        assert session.confirmed.at(source) is None
    sources = {source for source, _ in transfers}
    targets = {target for _, target in transfers}
    original = {record.identity: record for record in stock.records if record.site not in sources}
    assert {record.identity: record for record in session.confirmed.records
            if record.site not in targets} == original


@pytest.mark.parametrize(("scenario", "notation", "identity"), [
    ("01-iniziale", "f1c4", "f1"),
    ("02-italiana", "c6d4", "b8"),
    ("07-arrocco-bianco", "a8a1", "a8"),
    ("08-en-passant", "d6d7", "a2"),
    ("01-iniziale", "e4c5", "g8"),
])
def test_stepped_trays_recovers_failed_approach_to_quiet_board_move(scenario, notation, identity):
    from pathlib import Path

    from robochess.game import Game
    from robochess.inventory import PhysicalInventory

    report_dir = (Path(__file__).resolve().parents[1]
                  / "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    report = json.loads((report_dir / "extended16_board_transit_cases.json").read_text(encoding="utf-8"))
    case = next(row for row in report["cases"] if (row["id"], row["move"]) == (scenario, notation))
    state = case["before"]
    board = chess.Board(state["fen"])
    move = board.parse_uci(notation)
    assert case["move"] == notation and not board.is_capture(move)
    profile = MotionProfile.from_mapping(case["profile"])
    stock = PhysicalInventory.load(state["inventory"], board, profile)
    session = Session(Game(board), profile, human_color=None, stock=stock)
    session.sim.record_manual_pose(tuple(state["tcp"]))
    session.arm_pose = session.arm_model.forward(tuple(state["joints"]))

    session.start_robot(move)
    route = session.articulated.plan
    expected_label = case.get("expected_route", "Trasferimento articolare sulla scacchiera")
    assert any(step.label == expected_label for step in route.steps)
    assert session.confirmed == stock
    for _ in range(5 * len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek() == move
    assert session.confirmed.at(notation[2:]).identity == identity
    assert session.confirmed.at(notation[:2]) is None
    original = {record.identity: record for record in stock.records if record.identity != identity}
    assert {record.identity: record for record in session.confirmed.records if record.identity != identity} == original


@pytest.mark.parametrize("notation", ["d1d8", "a8a2"])
def test_stepped_trays_recovers_capture_from_saved_position(notation):
    from pathlib import Path

    from robochess.game import Game
    from robochess.inventory import PhysicalInventory

    report_dir = (Path(__file__).resolve().parents[1]
                  / "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
    report = json.loads((report_dir / "extended16_capture_cases.json").read_text(encoding="utf-8"))
    case = next(row for row in report["cases"] if row["move"] == notation)
    state = case["before"]
    board = chess.Board(state["fen"])
    move = board.parse_uci(case["move"])
    profile = MotionProfile.from_mapping(case["profile"])
    stock = PhysicalInventory.load(state["inventory"], board, profile)
    session = Session(Game(board), profile, human_color=None, stock=stock)
    session.sim.record_manual_pose(tuple(state["tcp"]))
    session.arm_pose = session.arm_model.forward(tuple(state["joints"]))

    session.start_robot(move)
    route = session.articulated.plan
    assert sum(step.kind == "place" for step in route.steps) == 2
    assert session.confirmed == stock
    for _ in range(5 * len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek() == move
    source, target = notation[:2], notation[2:]
    assert session.confirmed.at(target).identity == stock.at(source).identity
    assert session.confirmed.at(source) is None
    captured = next(r for r in session.confirmed.records if r.identity == stock.at(target).identity)
    assert captured.site in profile.deposit_sites
    assert {r.identity for r in session.confirmed.records} == {r.identity for r in stock.records}


def test_stepped_trays_complete_promotion_beyond_the_first_deposit_candidates():
    from robochess.game import Game
    from robochess.inventory import PhysicalInventory, PieceState

    board = chess.Board("rnbqkb1r/ppppppPp/5n2/4p3/8/8/PPPPPP1P/RNB1KBNR w KQkq - 0 1")
    move = board.parse_uci("g7g8q")
    profile = printed_profile(Frame.stepped_tray_candidate())
    initial = PhysicalInventory.initial(board,profile)
    stock = PhysicalInventory(tuple(replace(row,site="C12") if row.identity == "d1" else row
                                    for row in initial.records))
    session = Session(Game(board),profile,human_color=None,stock=stock)
    first_deposits = {next(step.site for step in plan.steps if step.kind == "place")
                      for plan in islice(session.sim.prepare(board,move).plans(),5)}
    session.start_robot(move)
    plan = session.articulated.plan
    retired_site = next(step.site for step in plan.steps if step.kind == "place")
    assert retired_site not in first_deposits
    for _ in range(5*len(plan.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.fault and session.game.board.peek() == move
    assert len(session.confirmed.records) == 32
    queen = session.confirmed.at("g8")
    pawn = session.confirmed.at(retired_site)
    assert queen.identity == "d1" and queen.state is PieceState.BOARD
    assert pawn.identity == "g2" and pawn.state is PieceState.RETIRED


def test_stepped_trays_promote_b7_with_two_checked_transfers():
    from robochess.game import Game
    from robochess.inventory import PhysicalInventory,PieceState

    board = chess.Board("r1bqkbnr/pPpppppp/2n5/3p4/8/8/P1PPPPPP/RNB1KBNR w KQkq - 0 1")
    move = board.parse_uci("b7b8q")
    profile = printed_profile(Frame.stepped_tray_candidate())
    initial = PhysicalInventory.initial(board,profile)
    stock = PhysicalInventory(tuple(replace(r,site="C27") if r.identity=="d1" else r for r in initial.records))
    session = Session(Game(board),profile,human_color=None,stock=stock)

    session.start_robot(move)
    route = session.articulated.plan
    assert [(s.site,s.identity) for s in route.steps if s.kind!="move"]==[
        ("b7","b2"),("C12","b2"),("C27","d1"),("b8","d1"),
    ]
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at("C12").state is PieceState.RETIRED
    assert session.confirmed.at("b8").identity=="d1"
    assert {r.identity for r in session.confirmed.records}=={r.identity for r in stock.records}


@pytest.mark.parametrize("from_parking",[False,True])
def test_raised_recovery_reuses_checked_samples_and_original_identity(from_parking):
    from robochess.articulated import ArticulatedRun, TrajectoryError, obstacle_check, plan_route
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan

    profile = printed_profile(Frame.raised_tray_candidate())
    model = ArmModel.from_profile(profile)
    queen = chess.Piece(chess.QUEEN,chess.WHITE)
    world = {"C12":queen}
    start = profile.home_xyz if from_parking else (*profile.site_xyz("C12")[:2],profile.safe_z)
    initial = model.inverse(start,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,world))
    plan = transfer_plan(profile,start,world,[("C12","d4")])
    plan = replace(plan,steps=tuple(replace(step,identity="d1") if step.kind!="move" else step
                                    for step in plan.steps))
    with pytest.raises(TrajectoryError):
        plan_route(profile,plan,initial,max_alternatives=0)
    run = plan_route(profile,plan,initial,max_alternatives=3)
    assert run.used_alternative and run.alternatives_tested <= 3
    assert [step for step in run.plan.steps if step.kind!="move"] == [step for step in plan.steps if step.kind!="move"]
    assert run.plan.final_inventory == (("d4",queen),)
    assert run.at(run.plan.steps[-1],run.plan.steps[-1].target).tcp == pytest.approx(run.plan.steps[-1].target)
    if from_parking:
        assert any(step.label=="Transito guidato a pinza vuota" for step in run.plan.steps)
        return
    bridge = [step for step in run.plan.steps if "Raccordo" in step.label]
    assert bridge and all(step.target[2]>=profile.safe_z for step in bridge)
    moving = bridge[0]
    first,last = run.samples[id(moving)]
    wrong = (*last[:5],last[5]+.1)
    with pytest.raises(TrajectoryError,match="Campione del rigioco"):
        ArticulatedRun(profile,run.plan,initial,_guided_moves={id(moving):(first,wrong)})


@pytest.mark.parametrize(("source","target","height"),[
    ("d4","C0",165.),("C0","d4",165.),("d4","C2",165.),("C2","d4",165.),("C5","d4",175.),
    ("d4","C8",165.),
])
def test_stepped_tray_connects_verified_contact_columns(source,target,height):
    from robochess.articulated import obstacle_check, plan_route
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan

    profile = printed_profile(Frame.stepped_tray_candidate())
    model = ArmModel.from_profile(profile)
    queen = chess.Piece(chess.QUEEN,chess.WHITE)
    inventory = {source:queen}
    pose = model.inverse(profile.home_xyz,grip=profile.arm.limits[5][0],
                         is_clear=obstacle_check(profile,inventory))
    plan = transfer_plan(profile,profile.home_xyz,inventory,[(source,target)])

    run = plan_route(profile,plan,pose,max_alternatives=1)

    assert run.used_alternative and run.original_waypoints==plan.waypoints
    assert any(step.label=="Trasferimento articolare del deposito" for step in run.plan.steps)
    assert [step for step in run.plan.steps if step.kind!="move"]==[
        step for step in plan.steps if step.kind!="move"]
    assert dict(run.plan.final_inventory)=={target:queen}
    end = run.plan.steps[-1]
    assert end.site==target and end.target[2]==pytest.approx(height)
    assert all(step_id in run.samples for step_id in map(id,run.plan.steps))


def test_stepped_tray_uses_contact_columns_between_crowded_board_squares():
    from robochess.articulated import obstacle_check, plan_route
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan
    from robochess.reachability import _neighbors

    profile = printed_profile(Frame.stepped_tray_candidate())
    model = ArmModel.from_profile(profile)
    pawn = chess.Piece(chess.PAWN,chess.WHITE)
    inventory = {**_neighbors("c1",profile),**_neighbors("h8",profile),"c1":pawn}
    start = (*profile.site_xyz("c1")[:2],profile.safe_z)
    pose = model.inverse(start,grip=profile.arm.limits[5][0],
                         is_clear=obstacle_check(profile,inventory))
    plan = transfer_plan(profile,start,inventory,[("c1","h8")])

    run = plan_route(profile,plan,pose,max_alternatives=4)

    assert run.used_alternative and run.original_waypoints==plan.waypoints
    assert any(step.label=="Trasferimento articolare sulla scacchiera" for step in run.plan.steps)
    assert [step for step in run.plan.steps if step.kind!="move"]==[
        step for step in plan.steps if step.kind!="move"]
    assert dict(run.plan.final_inventory)=={site:piece for site,piece in inventory.items() if site!="c1"}|{"h8":pawn}


@pytest.mark.parametrize(("source","target","kind"),[
    ("c1","h8",chess.KING),
    ("a6","h1",chess.PAWN),
    ("a6","h1",chess.KNIGHT),
])
def test_stepped_tray_reaches_the_contact_column_from_above(source,target,kind):
    from dataclasses import replace

    from robochess.articulated import obstacle_check, plan_route
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan
    from robochess.reachability import _neighbors

    profile = printed_profile(Frame.stepped_tray_candidate())
    if kind==chess.KING:
        profile = replace(profile,grip_heights=(*profile.grip_heights[:-1],58.),safe_z=250.)
    model = ArmModel.from_profile(profile)
    neighbors = _neighbors(source,profile)
    piece = chess.Piece(kind,chess.WHITE)
    inventory = {**neighbors,**_neighbors(target,profile),source:piece}
    x,y,z = profile.site_xyz(source)
    start = x,y,profile.safe_z
    initial = model.inverse(start,grip=profile.arm.limits[5][0],
                            is_clear=obstacle_check(profile,neighbors))
    plan = transfer_plan(profile,start,inventory,[(source,target)])
    run = plan_route(profile,plan,initial,max_alternatives=1)
    pick = next(step for step in run.plan.steps if step.kind=="pick")
    assert run.used_alternative
    assert run.at(pick,(x,y,z+profile.grip_heights[kind-1])).tilt<=1e-8
    assert run.plan.final_inventory==plan.final_inventory
    assert dict(run.plan.final_inventory)[target]==piece


def test_stepped_tray_executes_legal_king_move_with_contact_columns():
    from dataclasses import replace
    from robochess.game import Game

    board = chess.Board()
    for previous in ("e2e4","e7e5"):
        board.push_uci(previous)
    move = board.parse_uci("e1e2")
    base = printed_profile(Frame.stepped_tray_candidate())
    profile = replace(base,grip_heights=(*base.grip_heights[:-1],58.),safe_z=250.)
    session = Session(Game(board),profile,human_color=None)
    identities = {record.identity for record in session.confirmed.records}

    session.start_robot(move)
    route = session.articulated.plan
    assert any(step.label=="Trasferimento articolare sulla scacchiera" for step in route.steps)
    for _ in range(5*len(route.steps)):
        if not session.active:
            break
        session.tick(3.)
    assert not session.active and not session.fault and session.game.board.peek()==move
    assert session.confirmed.at("e2").identity=="e1"
    assert {record.identity for record in session.confirmed.records}==identities


@pytest.mark.parametrize(("site","kind","occupancy","other_pieces"),[
    ("C14",chess.ROOK,"empty",0),
    ("C10",chess.BISHOP,"empty",0),
    ("C14",chess.KNIGHT,"full",29),
])
def test_stepped_tray_verifies_recovery_from_parking(site,kind,occupancy,other_pieces):
    from robochess.kinematics import ArmModel
    from robochess.reachability import check_deposit_direction

    profile = printed_profile(Frame.stepped_tray_candidate())
    result = check_deposit_direction(profile,ArmModel.from_profile(profile),site,occupancy=occupancy,
                                     direction="retrieve",from_parking=True,piece_type=kind,
                                     max_alternatives=1)
    assert result["complete"] and result["used_alternative"]
    assert (result["source"],result["target"],result["other_pieces"])==(site,"d4",other_pieces)
    assert result["end_xyz"][:2]==profile.site_xyz("d4")[:2]


def test_single_deposit_probe_reuses_the_selected_campaign_scene(monkeypatch):
    from types import SimpleNamespace
    from robochess import reachability
    from robochess.kinematics import ArmModel

    profile = printed_profile(Frame.stepped_tray_candidate())
    model = ArmModel.from_profile(profile)
    trials = []

    def record(profile, model, world, source, target, from_parking, cancelled, alternatives):
        trials.append((world,source,target,from_parking,alternatives))
        step = SimpleNamespace(target=(0.,0.,175.))
        return SimpleNamespace(used_alternative=True,
                               plan=SimpleNamespace(waypoints=(step.target,),steps=(step,)))

    monkeypatch.setattr(reachability,"_deposit_transfer",record)
    reachability.check_deposit(profile,model,"C5",from_parking=True,board_site="d4",
                               piece_type=chess.BISHOP,max_alternatives=1)
    assert len(trials)==6
    expected = trials[3]
    result = reachability.check_deposit_direction(profile,model,"C5",occupancy="partial",
        direction="retrieve",from_parking=True,board_site="d4",piece_type=chess.BISHOP,max_alternatives=1)
    assert trials[6:]==[expected]
    assert result["complete"] and result["other_pieces"]==14
    assert (result["source"],result["target"])==("C5","d4")


def test_board_matrix_uses_one_validated_profile_and_separates_checkpoints(tmp_path,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from scripts import printed_overhead

    calls = []

    def result(task):
        profile,site,alternatives = task
        calls.append((site,profile.grip_heights[-1],profile.safe_z,alternatives))
        return {"site":site,"static":6,"transfer":True}

    monkeypatch.setattr(printed_overhead,"ProcessPoolExecutor",ThreadPoolExecutor)
    monkeypatch.setattr(printed_overhead,"_board_matrix_result",result)
    frame = Frame.stepped_tray_candidate()
    args = (frame,("a6",),1,1,tmp_path)
    experiment = printed_overhead.board_matrix(*args,king_grip_mm=58.,transit_mm=250.)
    replay = printed_overhead.board_matrix(*args,king_grip_mm=58.,transit_mm=250.)
    assert experiment==replay
    assert (experiment["king_grip_mm"],experiment["transit_mm"])==(58.,250.)
    assert experiment["all_transfers_complete"]==1
    assert calls==[("a6",58.,250.,1)]
    with pytest.raises(ValueError,match="non compatibile"):
        printed_overhead.board_matrix(*args)
    with pytest.raises(MotionError,match="Quota di sicurezza"):
        printed_overhead.board_matrix(*args,king_grip_mm=58.,transit_mm=240.)


def test_board_matrix_resumes_each_directed_pair_separately(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from scripts import printed_overhead

    calls = []

    def result(task):
        _, origin, destination, _, from_parking = task
        calls.append((origin, destination, from_parking))
        return {"site": origin, "destination": destination, "static": 6, "transfer": True}

    monkeypatch.setattr(printed_overhead, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(printed_overhead, "_board_pair_result", result)
    frame = Frame.stepped_tray_candidate()
    args = (frame, ("a1", "b2"), 1, 1, tmp_path)
    original = printed_overhead.board_matrix(*args, destinations=("a1", "b2"))
    expanded = printed_overhead.board_matrix(*args, destinations=("a1", "b2", "g7"))
    assert calls == [("a1", "b2", False), ("b2", "a1", False),
                     ("a1", "g7", False), ("b2", "g7", False)]
    assert original["all_transfers_complete"] == 2
    assert expanded["all_transfers_complete"] == 4
    assert sorted(p.stem for p in tmp_path.glob("*.json")) == ["a1-b2", "a1-g7", "b2-a1", "b2-g7"]
    with pytest.raises(ValueError, match="non compatibile"):
        printed_overhead.board_matrix(*args, destinations=("a1", "b2"), from_parking=True)
    parked = printed_overhead.board_matrix(frame, ("a1",), 1, 1, tmp_path / "parking", from_parking=True)
    assert parked["from_parking"] and parked["start_mm"] == printed_profile(frame).home_xyz
    assert calls[-1] == ("a1", "h8", True)
    assert parked["all_transfers_complete"] == 1
    with pytest.raises(MotionError, match="caselle distinte"):
        printed_overhead.board_matrix(frame, ("a1",), 1, 1, destinations=("a1",))


def test_direction_matrix_reuses_only_matching_saved_transfers(tmp_path,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from scripts import printed_overhead

    calls = []

    def result(task):
        _,site,_,_,_,_,occupancy,direction = task
        calls.append((site,occupancy,direction))
        return {"site":site,"occupancy":occupancy,"direction":direction,"complete":True}

    monkeypatch.setattr(printed_overhead,"ProcessPoolExecutor",ThreadPoolExecutor)
    monkeypatch.setattr(printed_overhead,"_deposit_direction_result",result)
    frame = Frame.stepped_tray_candidate()
    arguments = (frame,("C8",),"d4",1,True,"queen",1,tmp_path)
    single = printed_overhead.deposit_direction_campaign(*arguments,occupancy="empty",direction="retrieve")
    assert len(single["transfers"])==1
    assert (tmp_path/"C8-empty-retrieve.json").exists()
    all_states = printed_overhead.deposit_direction_campaign(*arguments)
    assert len(all_states["transfers"])==6 and len(calls)==6
    assert calls.count(("C8","empty","retrieve"))==1
    with pytest.raises(ValueError,match="non compatibile"):
        printed_overhead.deposit_direction_campaign(frame,("C8",),"e4",1,True,"queen",1,tmp_path)


def test_stepped_tray_replays_a_parking_witness_with_neighbors():
    from robochess.articulated import obstacle_check
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan
    from robochess.robotics.raised_recovery import recovery_route

    profile = printed_profile(Frame.stepped_tray_candidate())
    # The nearest 14 seats to C12 are occupied in the partial-tray campaign.
    symbols = ("r","n","n","b","P","b","B","N","B","r","R","q","Q","N","R")
    world = {f"C{i}":chess.Piece.from_symbol(piece) for i,piece in enumerate(symbols)}
    start = profile.home_xyz
    model = ArmModel.from_profile(profile)
    initial = model.inverse(start,grip=profile.arm.limits[5][0],is_clear=obstacle_check(profile,world))
    plan = transfer_plan(profile,start,world,[("C12","d4")],cruise_z=230.)
    plan = replace(plan,steps=tuple(replace(step,identity="d1") if step.kind!="move" else step
                                    for step in plan.steps))
    result = recovery_route(profile,plan,initial,None,4)
    actions = [step for step in result.plan.steps if step.kind!="move"]
    assert actions == [step for step in plan.steps if step.kind!="move"]
    assert any(step.label=="Transito guidato a pinza vuota" for step in result.plan.steps)
    assert result.plan.final_inventory == plan.final_inventory
    assert result.plan.waypoints[-1] == (*profile.site_xyz("d4")[:2],230.)


def test_inventory_clearance_covers_tall_obstacles_and_carried_piece():
    from robochess.motion import Step, _clear_segment, _inventory_cruise_floor, inventory_cruise_plans, transfer_plan

    raised = printed_profile(Frame.raised_tray_candidate())
    world = {"C12":chess.Piece(chess.QUEEN,chess.WHITE)}
    pawn = chess.Piece(chess.PAWN,chess.WHITE)
    floor = _inventory_cruise_floor(raised,world,pawn)
    x,y,_ = raised.site_xyz("d4")
    step = Step("move",(x+55,y,floor-1),"Test",inventory_clearance=True)
    with pytest.raises(MotionError,match="quota di sicurezza"):
        _clear_segment(raised,(x,y,floor-1),step,world,pawn)
    _clear_segment(raised,(x,y,floor+1),replace(step,target=(x+55,y,floor+1)),world,pawn)
    with pytest.raises(MotionError,match="quota di sicurezza"):
        _clear_segment(raised,(x,y,floor+1),replace(step,target=(x+55,y,floor+1),inventory_clearance=False),world,pawn)
    plan = transfer_plan(raised,raised.home_xyz,{"d4":pawn,**world},[("d4","C0")])
    lowered, staged = next(inventory_cruise_plans(raised,plan))
    assert not staged
    assert lowered.start_inventory==plan.start_inventory and lowered.final_inventory==plan.final_inventory
    assert [s for s in lowered.steps if s.kind!="move"] == [s for s in plan.steps if s.kind!="move"]
    assert any(s.inventory_clearance and s.target[2]<raised.safe_z for s in lowered.steps)

    stepped = printed_profile(Frame.stepped_tray_candidate())
    transfers = [("C12","d4")]
    nominal = transfer_plan(stepped,stepped.home_xyz,world,transfers)
    forced = transfer_plan(stepped,stepped.home_xyz,world,transfers,cruise_z=230.)
    inner, staged = list(inventory_cruise_plans(stepped,nominal))[-1]
    assert staged
    assert inner.waypoints == forced.waypoints
    assert inner.steps[0].target == (*stepped.home_xyz[:2],230.)
    assert not inner.steps[0].inventory_clearance
    assert [s for s in inner.steps if s.kind!="move"] == [s for s in nominal.steps if s.kind!="move"]

    taller = printed_profile(replace(Frame.stepped_tray_candidate(),outer_tray_z=100.))
    nominal = transfer_plan(taller,taller.home_xyz,world,transfers)
    same_height = [alt for alt, _ in inventory_cruise_plans(taller,nominal) if alt.steps[0].target[2]==230.]
    assert len(same_height) == 2
    assert same_height[0].steps[0].inventory_clearance
    assert same_height[1].steps[0].target[:2] == taller.home_xyz[:2]


def test_mount_yaw_contact_screen_matches_robot_transform_on_all_sites():
    from math import dist

    from robochess.kinematics import ArmModel
    from scripts.check_printed_mount_yaw import screen, worst_contact_shift

    profile = printed_profile(Frame.stepped_tray_candidate())
    report = screen(profile)
    nominal = ArmModel.from_profile(profile)
    shifted = ArmModel.from_profile(printed_profile(replace(profile.printed_frame,arm_yaw_deg=.25)))
    for group, expected in (("board",64),("deposits",30)):
        rows = report["groups"][group]
        assert len(rows)==len({row["site"] for row in rows})==expected
        for row in rows:
            before = profile.site_xyz(row["site"])
            after = shifted.to_world(nominal.to_local(before))
            assert dist(before,after) == pytest.approx(worst_contact_shift(row["radius_mm"],.25,0.),abs=1e-10)
        radius = report["limits"][group]["radius_mm"]
        for limit in report["limits"][group]["yaw_by_translation"]:
            assert worst_contact_shift(radius,limit["max_abs_yaw_deg"],limit["translation_mm"]) == pytest.approx(
                profile.position_tolerance_mm,abs=1e-10)
    combined = next(row for row in report["scenarios"]
                    if row["max_abs_yaw_deg"]==.25 and row["max_translation_mm"]==.5)
    assert combined["groups"]["board"]["within_tolerance"]==64
    assert combined["groups"]["deposits"]["within_tolerance"] < 30


def test_mount_tilt_contact_bound_matches_independent_rotations():
    from math import cos, radians, sin

    import numpy as np

    from scripts.check_printed_mount_tilt import screen, worst_contact_error

    radius, depth, tilt, height = 300., 500., .2, .5
    point = np.array([radius, 0., -depth])
    angle = radians(tilt)
    offsets = []
    for azimuth in range(360):
        direction = radians(azimuth)
        axis = np.array([cos(direction), sin(direction), 0.])
        rotated = (point * cos(angle) + np.cross(axis, point) * sin(angle)
                   + axis * (axis @ point) * (1. - cos(angle)))
        for dz in (-height, height):
            offsets.append(np.linalg.norm(rotated - point + [0., 0., dz]))
    assert max(offsets) == pytest.approx(worst_contact_error(radius, depth, tilt, height), abs=1.e-10)
    assert worst_contact_error(radius, depth, 0., height) == height

    report = screen(printed_profile(Frame.stepped_tray_candidate()))
    assert len(report["scenarios"]) == 30
    nominal = report["scenarios"][0]["groups"]
    assert nominal["board"]["contacts_within_tolerance"] == 384
    assert nominal["deposits"]["contacts_within_tolerance"] == 150
    tilted = report["scenarios"][-1]["groups"]
    assert all(group["sites_all_contacts_within_tolerance"] == 0 for group in tilted.values())


def test_known_mount_correction_keeps_printed_geometry_and_targets_fixed():
    from dataclasses import asdict
    from math import atan2, hypot, radians

    from robochess.geometry import MotionError, MotionProfile
    from robochess.kinematics import ArmModel
    from robochess.robotics.overhead import support_boxes
    from robochess.robotics.printed_mount import MountCorrection
    from scripts.check_printed_tilt_routes import base_transform

    profile = printed_profile(Frame.stepped_tray_candidate())
    correction = MountCorrection(.2, 45., -.5)
    calibrated = replace(profile, mount_correction=correction)
    assert MotionProfile.from_mapping(asdict(calibrated)) == calibrated
    assert support_boxes(calibrated) == support_boxes(profile)
    assert calibrated.site_xyz("C10") == profile.site_xyz("C10")
    assert calibrated.home_xyz == profile.home_xyz
    with pytest.raises(MotionError):
        replace(MotionProfile(), mount_correction=correction)

    nominal = ArmModel.from_profile(profile)
    model = ArmModel.from_profile(calibrated)
    point = (*profile.site_xyz("d4")[:2], 32.)
    transform, _ = base_transform(profile.arm_origin, .2, 45., -.5)
    original = nominal.inverse(point, pitch_window=radians(15.))
    changed = model.forward(original.joints)
    assert changed.tcp == pytest.approx(transform(original.tcp), abs=1.e-10)
    assert changed.jaws[0][1] == pytest.approx(transform(original.jaws[0][1]), abs=1.e-10)
    corrected = model.inverse(point, pitch_window=radians(15.))
    assert corrected.tcp == pytest.approx(point, abs=1.e-8)
    x, y, z = (a-b for a, b in zip(corrected.tcp, corrected.origins[-2], strict=True))
    assert corrected.tilt == pytest.approx(atan2(hypot(x, y), -z), abs=1.e-10)


def test_known_mount_grip_lift_preserves_physical_piece_clearance():
    from math import radians

    from robochess.articulated import ArticulatedRun, obstacle_check
    from robochess.geometry import MotionError
    from robochess.kinematics import ArmModel
    from robochess.motion import transfer_plan
    from robochess.robotics.printed_mount import MountCorrection

    nominal = printed_profile(Frame.stepped_tray_candidate())
    calibrated = replace(nominal, mount_correction=MountCorrection(.1, 0., 0.))
    compensated = replace(calibrated, mount_correction=MountCorrection(.1, 0., 0., .5))
    with pytest.raises(MotionError, match="compensazione"):
        replace(nominal, mount_correction=MountCorrection(.1, 0., 0., 2.1))
    target = nominal.grip_target("b2", chess.QUEEN)
    lifted = compensated.grip_target("b2", chess.QUEEN)
    assert lifted == (*target[:2], target[2] + .5)
    assert compensated.grip_heights == nominal.grip_heights
    assert compensated.surface_z(lifted) == nominal.surface_z(target)

    piece = chess.Piece(chess.QUEEN, chess.WHITE)
    model = ArmModel.from_profile(compensated)
    clearance = obstacle_check(compensated, {})
    assert not clearance(model.inverse(target), "b2", piece)
    assert clearance(model.inverse(lifted), "b2", piece)

    scene = {"d4": piece}
    plan = transfer_plan(compensated, compensated.home_xyz, scene, [("d4", "b2")])
    assert [step.target for step in plan.steps if step.kind in ("pick", "place")] == [
        compensated.grip_target("d4", chess.QUEEN), lifted
    ]
    descent = next(step for step in plan.steps if step.kind == "move" and step.site == "d4")
    above = (*descent.target[:2], compensated.safe_z)
    assert ArticulatedRun._pitch_window(compensated, descent, above)(descent.target[2]) == pytest.approx(radians(.1))
    assert ArticulatedRun._pitch_window(nominal, descent, above)(descent.target[2]) == 0.


def test_grouped_stl_preserves_k2_part_placement_and_triangle_counts():
    from pathlib import Path
    from struct import iter_unpack, unpack_from

    from scripts.check_printed_plates_orca import expected_geometry
    from scripts.printed_plate_stl import grouped_stl

    root = Path(__file__).resolve().parents[1] / "hardware/overhead/full_3d_printed/variants"
    plates = sorted(root.glob("*/slicer_profiles/geometric_plates/02-creality-k2-*.3mf"))
    assert len(plates)==4
    for plate in plates:
        blob,objects,triangles = grouped_stl(plate)
        released = plate.parent.parent/"creality_k2_stl"/f"SPERIMENTALE_{plate.stem}.stl"
        assert released.read_bytes()==blob
        expected = list(expected_geometry(plate))
        assert objects==len(expected)==2
        assert triangles==unpack_from("<I",blob,80)[0]==sum(row[2] for row in expected)
        records = iter_unpack("<12fH",blob[84:])
        for _,bounds,count in expected:
            vertices = [tuple(record[i:i+3]) for record in islice(records,count) for i in (3,6,9)]
            axes = tuple(zip(*vertices,strict=True))
            measured = [min(axis) for axis in axes]+[max(axis) for axis in axes]
            assert measured==pytest.approx(bounds,abs=.001)
        assert not list(records)


def test_fixed_joint_mount_replay_keeps_reference_contact_in_board_coordinates():
    from types import SimpleNamespace

    from robochess.articulated import obstacle_check
    from robochess.kinematics import ArmModel
    from robochess.motion import MotionPlan, Step
    from scripts.check_printed_mount_error import replay

    profile = printed_profile(Frame.stepped_tray_candidate())
    model = ArmModel.from_profile(profile)
    site = "d4"
    piece = chess.Piece(chess.QUEEN,chess.WHITE)
    x,y,z = profile.site_xyz(site)
    target = (x,y,z+profile.grip_heights[piece.piece_type-1])
    clear = obstacle_check(profile,{site:piece})
    before = model.inverse(target,grip=profile.arm.limits[5][0],pitch_window=0.,
                           is_clear=lambda pose:clear(pose,site))
    grip = model.grip_angle(2*profile.radii[piece.piece_type-1])
    pick = Step("pick",target,"Presa",site,piece)
    plan = MotionPlan((pick,),target,((site,piece),),(),configuration="OVERHEAD")
    samples = (before.joints,(*before.joints[:5],grip))
    run = SimpleNamespace(plan=plan,samples={id(pick):samples})
    nominal, small, outside = (replay(profile,run,dx,dy) for dx,dy in ((0.,0.),(1.,1.),(5.,0.)))
    assert nominal["contacts"][0]["error_mm"] == pytest.approx(0.,abs=1e-8)
    assert nominal["conditional_collision"] is None
    assert small["contacts"][0]["error_mm"] == pytest.approx(2**.5)
    assert small["contacts"][0]["in_position"]
    assert outside["contacts"][0]["error_mm"] == pytest.approx(5.)
    assert not outside["contacts"][0]["in_position"]

    from math import cos, hypot, radians, sin

    angle = radians(.25)
    a,b = x-profile.arm_origin[0],y-profile.arm_origin[1]
    expected = hypot(.5+a*(cos(angle)-1.)-b*sin(angle),a*sin(angle)+b*(cos(angle)-1.))
    rotated = replay(profile,run,.5,0.,yaw_deg=.25)
    assert rotated["contacts"][0]["error_mm"] == pytest.approx(expected,abs=1e-8)

    from math import dist

    from scripts.check_printed_tilt_routes import base_transform, replay as tilt_replay

    transform, inverse = base_transform(profile.arm_origin, .25, 0., .5)
    mount_z = profile.arm_origin[2]
    shifted_target = (x, profile.arm_origin[1] + b*cos(angle) - (target[2]-mount_z)*sin(angle),
                      mount_z + .5 + b*sin(angle) + (target[2]-mount_z)*cos(angle))
    assert transform(target) == pytest.approx(shifted_target, abs=1.e-10)
    assert inverse(shifted_target) == pytest.approx(target, abs=1.e-10)
    assert inverse(transform(before.origins[1])) == pytest.approx(before.origins[1], abs=1.e-10)
    tilted = tilt_replay(profile, run, .25, 0., .5)
    assert tilted["contacts"][0]["error_mm"] == pytest.approx(dist(target, shifted_target), abs=1.e-8)
    assert tilted["contacts"][0]["grip_angle_deg"] == pytest.approx(.25, abs=1.e-8)
    neutral = tilt_replay(profile, run, 0., 0., 0.)
    assert neutral["pose_samples_checked"] == nominal["pose_samples_checked"]
    assert neutral["conditional_collision"] is None
    assert plan.start_inventory == ((site,piece),) and run.samples[id(pick)] == samples


@pytest.mark.parametrize(("variant", "quantity"), [("nervato", 116), ("vassoi_due_quote", 128)])
def test_nominal_slicing_trace_matches_published_csv(variant, quantity):
    import csv
    from pathlib import Path

    from scripts.printed_slicing_trace import trace_rows

    project = (Path(__file__).resolve().parents[1]
               / "hardware/overhead/full_3d_printed/variants" / variant)
    rows = trace_rows(project)
    assert len(rows) == quantity
    assert len({row["plate_3mf"] for row in rows}) == 13
    assert {row["printer"] for row in rows if row["plate_diagnostic"]} == {"Creality K2"}
    assert all(row["nominal_layer_mm"] == .2 and not row["nominal_supports"] for row in rows)
    with (project / "bill_of_materials/nominal_slicing_by_copy.csv").open(newline="", encoding="utf-8-sig") as file:
        assert list(csv.DictReader(file)) == [{key: str(value) for key, value in row.items()} for row in rows]


def test_published_overhead_drawings_include_geometry_within_their_viewport(tmp_path):
    from pathlib import Path
    import re

    from robochess.robotics.printed_cad import diagram, exploded_diagram

    root = Path(__file__).resolve().parents[1] / "hardware/overhead/full_3d_printed"
    svg = "{http://www.w3.org/2000/svg}"
    projects = (root, *sorted((root / "variants").iterdir()))
    for folder in projects:
        frame = Frame(**json.loads((folder / "cad/source/parameters.json").read_bytes()))
        generated = tmp_path / "drawing.svg"
        diagram(frame, generated)
        assert generated.read_bytes() == (folder / "drawings/schema_quotato.svg").read_bytes()
        exploded_diagram(frame, generated)
        assert generated.read_bytes() == (folder / "assembly/vista_esplosa.svg").read_bytes()
        group = ET.parse(generated).getroot().find(f"{svg}g")
        x0,y0,scale,x1,y1 = map(float, re.findall(r"-?\d+(?:\.\d+)?", group.get("transform")))
        for item in group:
            if item.tag == f"{svg}line":
                xs = [float(item.get(axis)) for axis in ("x1", "x2")]
                ys = [float(item.get(axis)) for axis in ("y1", "y2")]
                padding = float(item.get("stroke-width")) / 2
            else:
                x, y = float(item.get("x")), float(item.get("y"))
                xs, ys, padding = [x, x + float(item.get("width"))], [y, y + float(item.get("height"))], 0.
            assert 20 <= x0 + (min(xs) + x1 - padding)*scale <= x0 + (max(xs) + x1 + padding)*scale <= 940
            assert 40 <= y0 + (min(ys) + y1 - padding)*scale <= y0 + (max(ys) + y1 + padding)*scale <= 670


@pytest.mark.parametrize(("variant", "quantity"), [("nervato", 116), ("vassoi_due_quote", 128)])
def test_published_plate_layout_covers_the_bom_without_overlaps(variant, quantity):
    import csv
    from collections import Counter
    from decimal import Decimal
    from itertools import combinations
    from pathlib import Path

    from scripts.printed_plate_layout import plate_layout

    folder = (Path(__file__).resolve().parents[1]
              / "hardware/overhead/full_3d_printed/variants" / variant)
    published = json.loads((folder / "reports/geometric_plate_layout.json").read_text(encoding="utf-8"))
    calculated = json.loads(json.dumps(plate_layout(folder)))
    assert calculated == published
    with (folder / "bill_of_materials/parts.csv").open(encoding="utf-8-sig", newline="") as stream:
        bom = {row["component"]: row for row in csv.DictReader(stream) if row["sample"] == "False"}
    actual = Counter()
    gap = Decimal(published["gap_mm"])
    assert sum(group["plate_count"] for group in published["groups"]) == 13
    for group in published["groups"]:
        width, depth, height = map(Decimal, group["machine_volume_mm"])
        margin = Decimal(str(group["edge_margin_mm"]))
        assert len(group["plates"]) == group["plate_count"]
        for plate in group["plates"]:
            boxes = []
            for placement in plate:
                name = placement["part"]
                row, part = bom[name], published["parts"][name]
                assert group["printer"] == row["printer_geometric"] == part["printer"]
                assert group["material"] == row["material_candidate"] == part["material"]
                assert part["rotation_deg"] == int(row["plate_rotation_deg"])
                x, y = (Decimal(str(placement[axis])) for axis in ("x_mm", "y_mm"))
                w, d, h = (Decimal(str(size)) for size in part["envelope_mm"])
                assert margin <= x <= width - margin - w - gap
                assert margin <= y <= depth - margin - d - gap
                assert h <= height - 2 * margin
                boxes.append((x, y, x + w + gap, y + d + gap))
                actual[name, placement["copy"]] += 1
            for (x1, y1, right1, back1), (x2, y2, right2, back2) in combinations(boxes, 2):
                assert right1 <= x2 or right2 <= x1 or back1 <= y2 or back2 <= y1
    assert actual == Counter((name, copy) for name, row in bom.items()
                             for copy in range(1, int(row["quantity"]) + 1))
    assert sum(actual.values()) == quantity == published["part_count"]


@pytest.mark.parametrize(("variant", "quantity"), [("nervato", 116), ("vassoi_due_quote", 128)])
def test_geometric_3mf_plates_are_reproducible(variant, quantity, tmp_path):
    from pathlib import Path
    from xml.etree import ElementTree

    from scripts.printed_plate_3mf import export_plates

    folder = (Path(__file__).resolve().parents[1]
              / "hardware/overhead/full_3d_printed/variants" / variant)
    output = export_plates(folder, tmp_path)
    assert len(output) == 13
    total = 0
    for plate in output:
        assert plate.read_bytes() == (folder / "slicer_profiles/geometric_plates" / plate.name).read_bytes()
        with ZipFile(plate) as archive:
            source = archive.read("3D/3dmodel.model")
        assert b'<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"' in source
        model = ElementTree.fromstring(source)
        assert model.get("unit") == "millimeter"
        items = model.findall("{*}build/{*}item")
        assert items and len({item.get("partnumber") for item in items}) == len(items)
        total += len(items)
    assert total == quantity
