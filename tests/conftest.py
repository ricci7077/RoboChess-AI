"""Raggruppamento della suite senza spostare i moduli storici."""
import os
from pathlib import Path
import sys

import pytest

# Qt "offscreen" on Windows does not see the system fonts unless QT_QPA_FONTDIR points to them: it then
# falls back to a font about twice as wide, and layout checks fail or pass depending on the shell (BUG-018).
if sys.platform == "win32":
    _fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    if _fonts.is_dir():
        os.environ.setdefault("QT_QPA_FONTDIR", str(_fonts))


GROUPS = {
    "vision": {"advanced_vision", "live_chess", "neural_vision", "simplified_vision", "vision", "vision_panel"},
    "desktop": {"alternative_paths", "autonomy", "bench", "kinematics", "motion",
                "reachability", "robotics_reliability", "session", "viewport"},
    "overhead": {"overhead", "printed_overhead"},
    "integration": {"archive_gui", "control_center", "gui", "robot_configuration"},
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
