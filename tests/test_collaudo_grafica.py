"""Collaudo grafico: contrasto, risorse, impaginazione e scacchiera.

L'impaginazione e la scacchiera si verificano in un processo separato con Qt
offscreen, schermo virtuale 2560 × 1440 e caratteri di Windows, così il risultato
non dipende dai caratteri disponibili nel processo di pytest.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QIcon

from collaudo_grafica_support import contrast, theme_pairs
from collaudo_support import application, build_window, dispose, guarded
from robochess.design import ICON_PATHS, LOGO, THEMES, icon

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
# Rilievi accettati: alla dimensione minima la pagina Hardware scorre in orizzontale.
ACCEPTED = ("barra orizzontale · QWidget«» · contenuto",)


@pytest.mark.parametrize("theme", list(THEMES))
def test_theme_text_pairs_meet_wcag_aa(theme):
    ratios = {name: contrast(*pair) for name, pair in theme_pairs(THEMES[theme]).items()}
    assert min(ratios.values()) >= 4.5, {name: round(value, 2) for name, value in ratios.items() if value < 4.5}


def test_icons_logo_and_navigation_images_load(tmp_path):
    application()
    assert LOGO.is_file() and not QIcon(str(LOGO)).isNull()
    for name in ICON_PATHS:
        assert not icon(name, "#FFFFFF").pixmap(18, 18).isNull(), name
    with guarded() as guard:
        window, _ = build_window(tmp_path)
        try:
            assert not window.windowIcon().isNull()
            assert all(not button.icon().isNull() for button, _, _, _ in window.sidebar.entries)
            assert all(not button.icon().isNull() for button in window.dashboard_actions)
        finally:
            dispose(window)
    assert not guard.problems()


def test_theme_change_keeps_interface_font(tmp_path):
    """BUG-010: Segoe UI 10 pt prima e dopo ogni cambio di tema, anche per barra di stato e orologi."""
    application()
    with guarded():
        window, _ = build_window(tmp_path)
        try:
            def fonts():
                return {(widget.font().family(), widget.font().pointSizeF()) for widget in
                        (window.uci, window.simulator_configuration, window.statusBar(), *window.local_players)}
            assert fonts() == {("Segoe UI", 10.)}
            for theme in (*THEMES, next(iter(THEMES))):
                window.appearance.setCurrentText(theme)
                assert fonts() == {("Segoe UI", 10.)}, theme
        finally:
            dispose(window)


@pytest.mark.skipif(not FONTS.is_dir(), reason="Richiede i caratteri di Windows per le misure del testo.")
def test_pages_dialogs_and_board_render_without_layout_defects(tmp_path):
    command = [sys.executable, "-m", "scripts.collaudo_grafico", "--quick", "--scales", "1", "1.5",
               "--output", str(tmp_path)]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=600)
    assert completed.returncode == 0, completed.stderr[-3000:]
    summary = json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))
    for scale, result in summary.items():
        assert "errore" not in result, result
        assert result["problemi"] == [] and result["scacchiera"] == [], (scale, result)
        report = json.loads((tmp_path / f"scala-{scale}" / "rilievi.json").read_text(encoding="utf-8"))
        assert report["screens"] and len(report["dialogs"]) >= 10
        findings = [f"{item.get('size', '')} {item.get('page', item.get('title'))}: {finding}"
                    for item in report["screens"] + report["dialogs"] for finding in item["findings"]
                    if not any(accepted in finding for accepted in ACCEPTED)]
        assert findings == [], (scale, findings)
