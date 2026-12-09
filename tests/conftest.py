"""Raggruppamento della suite senza spostare i moduli storici."""
import pytest


GROUPS = {
    "vision": {"advanced_vision", "live_chess", "neural_vision", "simplified_vision", "vision", "vision_panel"},
    "desktop": {"alternative_paths", "autonomy", "bench", "kinematics", "motion",
                "reachability", "robotics_reliability", "session", "viewport"},
    "overhead": {"overhead", "printed_overhead"},
    "integration": {"control_center", "gui", "robot_configuration"},
    "robotics_common": {"protocol"},
}


def pytest_collection_modifyitems(items):
    for item in items:
        stem = item.path.stem.removeprefix("test_")
        group = next((name for name, modules in GROUPS.items() if stem in modules), "core")
        item.add_marker(getattr(pytest.mark, group))


@pytest.fixture(autouse=True)
def isolated_piper_voices(monkeypatch, tmp_path_factory):
    """Le prove non usano le voci neurali installate in .local: nessun audio reale."""
    monkeypatch.setenv("ROBOCHESS_PIPER_DIR", str(tmp_path_factory.getbasetemp() / "piper-assente"))
