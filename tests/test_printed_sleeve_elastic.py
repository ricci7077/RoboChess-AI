from pathlib import Path

import pytest

from scripts.printed_sleeve_elastic import TRACTION_MPA, check_geometry, solve


def test_sleeve_elastic_intact_control_matches_uniform_traction_solution():
    pytest.importorskip("scipy")
    length, outer = 72., 79.5
    data = solve(length, outer, 3., False)
    area = outer**2 - (outer - 10.)**2
    assert data["volume_full_mm3"] == pytest.approx(area * length)
    assert data["traction_force_at_one_end_n"] == pytest.approx(area * TRACTION_MPA)
    assert data["axial_reaction_at_middle_n"] == pytest.approx(-area * TRACTION_MPA)
    assert data["probe_mean_axial_stress_mpa"] == pytest.approx(TRACTION_MPA, abs=1.e-9)
    assert data["max_sampled_axial_stress_mpa"] == pytest.approx(TRACTION_MPA, abs=1.e-9)
    assert data["max_free_residual_n"] < 1.e-8


def test_sleeve_mesh_matches_candidate_step_volume_and_equilibrium():
    pytest.importorskip("cadquery")
    pytest.importorskip("scipy")
    root = Path(__file__).resolve().parents[1]
    step = (root / "hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/step/"
            "SPERIMENTALE_manicotto_stampa.step")
    length, outer, volume = check_geometry(step)
    data = solve(length, outer, 3., True)
    assert data["volume_full_mm3"] == pytest.approx(volume)
    assert data["axial_reaction_at_middle_n"] == pytest.approx(-data["traction_force_at_one_end_n"])
    assert data["probe_volume_octant_mm3"] == pytest.approx(75.)
    assert data["probe_mean_axial_stress_mpa"] > TRACTION_MPA
    assert data["max_free_residual_n"] < 1.e-8
