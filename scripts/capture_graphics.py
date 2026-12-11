"""Verifica grafica e schermate della scacchiera 2D/3D e delle animazioni, in una finestra Qt reale.

Dati solo sintetici: preferenze in `.local/graphics-demo/` (mai l'archivio personale), posizioni scritte qui.
Nessun robot, webcam, porta seriale o rete. Il fattore DPI si sceglie con `QT_SCALE_FACTOR`; le risoluzioni più
grandi dello schermo si verificano con `QT_QPA_PLATFORM=offscreen` (stesso disegno, finestra non mostrata).

    python -m scripts.capture_graphics --check-layout
    python -m scripts.capture_graphics --check-layout --resolutions 2560x1440 3840x2160   (offscreen)
    python -m scripts.capture_graphics --output docs/ui/screenshots/grafica
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys
from time import perf_counter, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import chess  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QTabWidget  # noqa: E402

from robochess.board_render import BOARD_THEMES, VIEW_2D, VIEW_3D  # noqa: E402
from robochess.game import Game  # noqa: E402
from robochess.gui import MainWindow  # noqa: E402
from robochess.robot_preview import CLASSIC  # noqa: E402
from robochess.robotics.hybrid import LATERAL  # noqa: E402
from robochess.session import Session  # noqa: E402
from robochess.views import BoardView  # noqa: E402

RESOLUTIONS = ((1280, 720), (1366, 768), (1920, 1080))
SICILIAN = ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "a7a6")


def settle(rounds=6):
    for _ in range(rounds):
        QApplication.processEvents()
        sleep(.02)


def resize_client(window, width, height, maximized=False):
    ratio = window.devicePixelRatio()
    for _ in range(2):
        if maximized:
            window.showMaximized()
        else:
            window.showNormal()
            window.resize(round(width / ratio), round(height / ratio))
        settle(2)


def position(moves=SICILIAN) -> chess.Board:
    board = chess.Board()
    for move in moves:
        board.push_uci(move)
    return board


def game(window, *, robot=False, preview=True, view=VIEW_3D, black=False):
    settings = {"human": chess.BLACK if black else chess.WHITE, "clock": 600, "increment": 5,
                "game_mode": "robot" if robot else "digital", **window.opponent_settings()}
    profile = window.robot_profiles[LATERAL] if robot else window.session.profile
    color = chess.BLACK if black else chess.WHITE
    window.replace(Session(Game(position(), settings=settings), profile, color, digital=not robot))
    window.tabs.setCurrentWidget(window.play_page)
    window.board_view_toggle.buttons[view].click()
    if robot:
        window.set_play_view("robot" if preview else CLASSIC)
    window.board.selected = chess.F1 if not black else None
    window.refresh()
    settle(10)


def sidebar(window, compact):
    if window.nav_compact != compact:
        window.toggle_sidebar()
    settle(4)


def focus(window, active):
    if window.focus_mode != active:
        window.toggle_focus_mode()
    settle(6)


def settings_page(window):
    window.tabs.setCurrentWidget(window.controls)
    tabs = window.controls.findChild(QTabWidget)
    for index in range(tabs.count()):
        if tabs.tabText(index) == "Grafica e animazioni":
            tabs.setCurrentIndex(index)
    settle(8)


def online_page(window):
    window.tabs.setCurrentWidget(window.online)
    settle(8)


def analysis_page(window):
    window.tabs.setCurrentWidget(window.analysis.page)
    board = window.analysis.page.board
    board.analysis_board = position()
    board.show_arrows([(chess.Move.from_uci("f1e2"), "#2f8f5b", False), (chess.Move.from_uci("e7e5"), "#b3473f", True)])
    settle(8)


SCENARIOS = {
    "partita 2D": lambda w: game(w, view=VIEW_2D),
    "partita 3D": lambda w: game(w),
    "partita 3D · navigazione compressa": lambda w: (game(w), sidebar(w, True)),
    "partita 3D · Concentrazione": lambda w: (sidebar(w, False), game(w), focus(w, True)),
    "partita 3D · Nero in basso": lambda w: (focus(w, False), game(w, black=True)),
    "robot 3D · anteprima visibile": lambda w: game(w, robot=True),
    "robot 3D · anteprima nascosta": lambda w: game(w, robot=True, preview=False),
    "impostazioni grafica": settings_page,
    "online 3D": online_page,
    "analisi 3D": analysis_page,
}


def board_findings(window) -> list[str]:
    """La scacchiera visibile mostra tutte le 64 caselle senza tagli e ogni centro di casella è selezionabile."""
    findings = []
    for board in window.findChildren(BoardView):
        if not board.isVisible() or board.width() < 50:
            continue
        board.grab()
        renderer = board._layout()
        if board.view_mode == VIEW_3D:
            outline = renderer.board_polygon().boundingRect()
            if outline.left() < -1 or outline.top() < -1 or outline.right() > board.width() + 1 \
                    or outline.bottom() > board.height() + 1:
                findings.append(f"scacchiera 3D tagliata · {board.accessibleName()}")
        white = board.white_at_bottom()
        for square in chess.SQUARES:
            centre = board.square_center(square)
            if renderer.square_at(centre, _frame(white)) != square and board.displayed()[1].get(square):
                findings.append(f"{chess.square_name(square)} non selezionabile · {board.accessibleName()}")
    return findings


def _frame(white):
    from robochess.board_render import BoardFrame
    return BoardFrame(white_bottom=white, pieces={})


def check_layout(window, themes, resolutions) -> int:
    from collaudo_grafica_support import layout_findings

    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    failures = 0
    for theme in themes:
        window.appearance.setCurrentText(theme)
        for width, height in resolutions:
            resize_client(window, width, height)
            for name, action in SCENARIOS.items():
                start = perf_counter()
                action(window)
                findings = [str(item) for item in layout_findings(window)] + board_findings(window)
                failures += report(scale, theme, f"{width}×{height}", name, findings, perf_counter() - start)
            focus(window, False)
            sidebar(window, False)
        resize_client(window, 0, 0, maximized=True)
        game(window)
        findings = [str(item) for item in layout_findings(window)] + board_findings(window)
        failures += report(scale, theme, "massimizzata", "partita 3D", findings, 0)
    return failures


def report(scale, theme, size, name, findings, seconds) -> int:
    print(f"DPI {scale} · {theme:14} · {size:12} · {name:36} · rilievi {len(findings)}"
          + "".join(f"\n    {finding}" for finding in findings[:30]), flush=True)
    return bool(findings)


# Schermate ------------------------------------------------------------------------------------------------------------

def save(picture, destination: Path, name: str):
    target = destination / f"grafica-{name}.png"
    if not picture.save(str(target)):
        raise OSError(f"Impossibile salvare {target.name}")
    print(f"{target.name}: {picture.width()} × {picture.height()}", flush=True)


def board_sheet(boards: list[tuple[str, QPixmap]], columns: int) -> QPixmap:
    """Più scacchiere affiancate con didascalia (palette, fotogrammi di un'animazione)."""
    width, height = boards[0][1].width(), boards[0][1].height()
    ratio = boards[0][1].devicePixelRatio()
    rows = (len(boards) + columns - 1) // columns
    caption = round(30 * ratio)
    sheet = QPixmap(width * columns, (height + caption) * rows)
    sheet.fill(QColor("#111827"))
    with QPainter(sheet) as painter:
        font = QFont("Segoe UI")
        font.setPixelSize(round(15 * ratio))
        painter.setFont(font)
        painter.setPen(QColor("#e5e7eb"))
        for index, (label, picture) in enumerate(boards):
            x, y = (index % columns) * width, (index // columns) * (height + caption)
            picture = QPixmap(picture)
            picture.setDevicePixelRatio(1.)   # foglio in pixel del dispositivo: nessuna riduzione
            painter.drawPixmap(x, y, picture)
            painter.drawText(QRectF(x, y + height, width, caption), Qt.AlignmentFlag.AlignCenter, label)
    return sheet


def standalone(fen_or_board, mode, theme="Legno", size=(560, 460), orientation=None):
    board = fen_or_board if isinstance(fen_or_board, chess.Board) else chess.Board(fen_or_board)
    view = BoardView(Session(Game(board), digital=True))
    palette = view.palette()
    palette.setColor(palette.ColorRole.Window, QColor("#111827"))
    view.setPalette(palette)
    view.setAutoFillBackground(True)
    view.board_theme = BOARD_THEMES[theme]
    view.orientation = orientation
    view.resize(*size)
    view.set_view_mode(mode)
    view.show()
    settle(3)
    return view


def frames(moves_before, move, mode, steps=(0., .25, .5, .75, 1.)) -> list[tuple[str, QPixmap]]:
    """Fotogrammi reali di un'animazione: il cronometro dell'animazione viene fermato a ciascun istante."""
    board = position(moves_before)
    view = standalone(board, mode)
    view.animator.duration_ms = 1000
    view.grab()
    board.push_uci(move)
    view.update()
    view.grab()
    pictures = []
    animation = view.animator._animation
    animation.pause()
    for t in steps:
        animation.setCurrentTime(round(t * animation.duration()))
        view.animator.progress = t
        pictures.append((f"{round(t * 100)} %", view.grab()))
    view.animator.finish()
    view.close()
    return pictures


def screenshots(window, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    window.appearance.setCurrentText("Scuro · Ardesia")
    resize_client(window, 1366, 768)
    game(window, view=VIEW_2D)
    save(window.grab(), destination, "partita-2d")
    game(window)
    save(window.grab(), destination, "partita-3d")
    game(window, black=True)
    save(window.grab(), destination, "partita-3d-nero")
    game(window, robot=True)
    save(window.grab(), destination, "partita-3d-robot")
    settings_page(window)
    save(window.grab(), destination, "impostazioni")
    window.appearance.setCurrentText("Chiaro")
    game(window)
    save(window.grab(), destination, "partita-3d-chiaro")
    window.appearance.setCurrentText("Alto contrasto")
    window.board_theme.setCurrentText("Alto contrasto")
    game(window)
    save(window.grab(), destination, "partita-3d-alto-contrasto")
    window.board_theme.setCurrentText("Legno")
    window.appearance.setCurrentText("Scuro · Ardesia")
    for mode in (VIEW_2D, VIEW_3D):
        sheet = []
        for theme in BOARD_THEMES:
            view = standalone(position(), mode, theme, (420, 360))
            view.selected = chess.F1
            sheet.append((theme, view.grab()))
            view.close()
        save(board_sheet(sheet, 3), destination, f"palette-{mode}")
    save(board_sheet(frames(("e2e4", "e7e5"), "g1f3", VIEW_3D), 5), destination, "animazione-cavallo-3d")
    save(board_sheet(frames(("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"), "e1g1", VIEW_2D), 5),
         destination, "animazione-arrocco-2d")
    save(board_sheet(frames(("e2e4", "d7d5"), "e4d5", VIEW_3D), 5), destination, "animazione-cattura-3d")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-layout", action="store_true")
    parser.add_argument("--themes", nargs="+")
    parser.add_argument("--resolutions", nargs="+", help="per esempio 1280x720 2560x1440")
    parser.add_argument("--demo", default="graphics-demo", help="sottocartella di .local per le preferenze di prova")
    args = parser.parse_args()
    folder = ROOT / ".local" / Path(args.demo).name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    app = QApplication([])
    app.setStyle("Fusion")
    window = MainWindow(preferences=folder / "settings.json", verify_engine=False)
    window.automatic.setChecked(False)
    window.show()
    try:
        settle(20)
        failures = 0
        if args.check_layout:
            from robochess.design import THEMES

            resolutions = [tuple(int(v) for v in item.split("x")) for item in args.resolutions] \
                if args.resolutions else RESOLUTIONS
            failures = check_layout(window, args.themes or THEMES, resolutions)
            print(f"Combinazioni con rilievi: {failures}")
        if args.output:
            screenshots(window, args.output)
        return 1 if failures else 0
    finally:
        window.close()
        settle(4)


if __name__ == "__main__":
    raise SystemExit(main())
