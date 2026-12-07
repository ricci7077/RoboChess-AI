from pathlib import Path

import pytest

from scripts.printed_net_sections import compare, study


def test_sleeve_section_matches_analytic_slot_geometry():
    cq = pytest.importorskip("cadquery")
    outer, inner = 80., 70.
    sleeve = cq.Workplane("XY").box(72., outer, outer)
    sleeve = sleeve.cut(cq.Workplane("XY").box(74., inner, inner))
    for x in (-18., 18.):
        sleeve = sleeve.cut(cq.Workplane("XY").box(10., 10., 82.).translate((x, 0, 0)))

    area = outer**2 - inner**2
    inertia = (outer**4 - inner**4) / 12
    for end in compare(cq, sleeve.val()):
        assert end["gross"]["area_mm2"] == pytest.approx(area)
        assert end["net"]["area_mm2"] == pytest.approx(area - 100)
        assert end["net"]["iy_mm4"] == pytest.approx(inertia - 10 * (outer**3 - inner**3) / 12)
        assert end["net"]["iz_mm4"] == pytest.approx(inertia - 1000 * (outer - inner) / 12)
        assert end["net"]["wz_mm3"] == pytest.approx(end["net"]["iz_mm4"] / (outer / 2))


def test_net_section_screen_uses_published_candidate_step_files():
    pytest.importorskip("cadquery")
    candidate = (Path(__file__).resolve().parents[1] /
                 "hardware/overhead/full_3d_printed/variants/vassoi_due_quote")
    parts = study(candidate)["components"]
    assert sum(part["quantity"] for part in parts) == 39
    for part in parts:
        left, right = part["ends"]
        assert left["nominal_stress_ratio"] == pytest.approx(right["nominal_stress_ratio"])
        assert left["net"]["area_mm2"] < left["gross"]["area_mm2"]
        assert left["nominal_stress_ratio"]["bending_about_y"] > 1.1
