"""Palette, componenti e navigazione condivisi del desktop Qt."""
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget


VERSION = "0.4.9.dev2"
EDITION = "Advanced Graphics & Animations"
# The header has room for about as much text as "0.4.7.post1 · UI & UX Edition" at the minimum window size.
SHORT_EDITION = "Graphics Edition"
LOGO = Path(__file__).with_name("assets") / "robochess.svg"


@dataclass(frozen=True)
class Theme:
    background: str
    panel: str
    control: str
    border: str
    text: str
    muted: str
    accent: str
    on_accent: str
    selected: str
    good: str
    warning: str
    danger: str


# L'indice 1 conserva il tema verde delle preferenze precedenti.
THEMES = {
    "Scuro · Ardesia": Theme("#0F172A", "#172238", "#1E293B", "#475569", "#F1F5F9",
                            "#A9B8CD", "#78ACFF", "#0A1B33", "#243D62", "#7EE0B0", "#F8C477", "#A33547"),
    "Scuro · Verde": Theme("#11201E", "#172B27", "#223831", "#4D685D", "#EDF8F2",
                          "#ABC4B7", "#90D4AF", "#11291E", "#264D3E", "#9FE7BF", "#FFD290", "#A33547"),
    "Chiaro": Theme("#EEF2F7", "#FFFFFF", "#E6EDF6", "#889AB3", "#15243B",
                   "#465A75", "#2158AD", "#FFFFFF", "#CFE1FC", "#136743", "#78500B", "#A52D43"),
    "Alto contrasto": Theme("#000000", "#0B0B0B", "#141414", "#D1D1D1", "#FFFFFF",
                           "#EEEEEE", "#FFDC60", "#000000", "#383013", "#86FFC5", "#FFDD75", "#AB243B"),
}
DEFAULT_THEME = THEMES["Scuro · Ardesia"]

WEB_STYLE = f"""
:root {{color-scheme:dark;--panel:{DEFAULT_THEME.panel};--control:{DEFAULT_THEME.control};
       --border:{DEFAULT_THEME.border};--text:{DEFAULT_THEME.text};--accent:{DEFAULT_THEME.accent};
       --on-accent:{DEFAULT_THEME.on_accent};}}
body {{font:1rem system-ui;color:var(--text);background:{DEFAULT_THEME.background};margin:0;}}
a {{color:var(--accent);}}
:focus-visible {{outline:2px solid var(--accent);outline-offset:3px;}}
"""


def qt_palette(theme: Theme) -> QPalette:
    palette = QPalette()
    for role, value in {
        QPalette.ColorRole.Window: theme.background,
        QPalette.ColorRole.WindowText: theme.text,
        QPalette.ColorRole.Base: theme.control,
        QPalette.ColorRole.AlternateBase: theme.panel,
        QPalette.ColorRole.Text: theme.text,
        QPalette.ColorRole.PlaceholderText: theme.muted,
        QPalette.ColorRole.Button: theme.control,
        QPalette.ColorRole.ButtonText: theme.text,
        QPalette.ColorRole.Highlight: theme.accent,
        QPalette.ColorRole.HighlightedText: theme.on_accent,
    }.items():
        palette.setColor(role, QColor(value))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(theme.muted))
    return palette


def stylesheet(theme: Theme) -> str:
    t = theme
    return f"""
    QWidget {{color:{t.text};}}
    QMainWindow, QDialog, QMenu, QWidget#workspace {{background:{t.background};}}
    QLabel#brand {{font-size:15pt;font-weight:700;}}
    QLabel#version, QLabel#muted, QLabel#navGroup {{color:{t.muted};}}
    QLabel#navGroup {{font-size:8pt;font-weight:700;padding:5px 8px 0;}}
    QLabel#pageTitle {{font-size:23pt;font-weight:700;}}
    QWidget#quickStart {{background:{t.panel};border-radius:11px;}}
    QLabel#heading {{font-size:15pt;font-weight:700;}}
    QFrame#sidebar, QWidget#topbar, QStatusBar {{background:{t.panel};}}
    QFrame#sidebar {{border-right:1px solid {t.border};}}
    QScrollArea, QScrollArea > QWidget > QWidget {{background:transparent;}}
    QScrollArea {{border:0;}}
    QLabel#mode, QLabel#metric, QLabel#onlineConnection {{
        background:{t.panel};border:1px solid {t.border};border-radius:8px;padding:5px 9px;
    }}
    QLabel#metric[ready="true"], QLabel#onlineConnection[state="ready"] {{color:{t.good};}}
    QLabel#onlineConnection[state="warning"], QLabel#firstMoveClock {{color:{t.warning};}}
    QFrame#matchState, QFrame#playerClock, QFrame#physicalControls, QWidget#visionSelection {{
        background:{t.panel};border:1px solid {t.border};border-radius:8px;
    }}
    QFrame#matchState[state="turn"], QFrame#playerClock[active="true"] {{
        background:{t.selected};border-color:{t.good};
    }}
    QFrame#matchState[state="wait"] {{border-color:{t.warning};}}
    QFrame#matchState[state="result"] {{border-color:{t.accent};}}
    QLabel#matchTitle {{font-size:15pt;font-weight:700;}}
    QLabel#playerName, QLabel#physicalTitle, QLabel#onlineSection {{font-weight:700;}}
    QLabel#playerTime {{font:700 19pt Consolas;}}
    QLabel#visionProfileDetail {{color:{t.muted};}}
    QPushButton, QToolButton {{
        background:{t.control};border:1px solid {t.border};border-radius:6px;padding:5px 9px;
    }}
    QPushButton:hover, QToolButton:hover, QMenu::item:selected {{background:{t.selected};}}
    QPushButton:pressed, QToolButton:pressed {{border-color:{t.accent};}}
    QPushButton#segmentLeft {{border-top-right-radius:0;border-bottom-right-radius:0;}}
    QPushButton#segmentRight {{border-top-left-radius:0;border-bottom-left-radius:0;border-left-width:0;}}
    QPushButton#segmentLeft:checked, QPushButton#segmentRight:checked {{
        background:{t.selected};border-color:{t.accent};font-weight:700;
    }}
    QPushButton#primary, QPushButton#visionPlay {{
        background:{t.accent};color:{t.on_accent};font-weight:700;
    }}
    QPushButton#primary:hover, QPushButton#visionPlay:hover {{border-color:{t.text};}}
    QPushButton#stop {{background:{t.danger};color:white;font-weight:700;}}
    QPushButton#stop:hover {{border-color:white;}}
    QPushButton:disabled, QPushButton#primary:disabled, QPushButton#visionPlay:disabled,
    QPushButton#navigation:disabled {{background:{t.panel};color:{t.muted};border-color:transparent;}}
    QPushButton#navigation {{background:transparent;text-align:left;border-color:transparent;min-height:17px;}}
    QPushButton#navigation:hover {{background:{t.control};}}
    QPushButton#navigation:checked {{background:{t.selected};border-color:{t.accent};font-weight:700;}}
    QPushButton#navigation[compact="true"] {{text-align:center;padding:5px 0;}}
    QPushButton#squareTile {{background:{t.panel};font:9pt 'Segoe UI';padding:3px;}}
    QPushButton#squareTile[light="true"] {{background:{t.control};}}
    QPushButton#squareTile[chosen="true"] {{border:2px solid {t.accent};font-weight:700;}}
    QPushButton#squareTile:hover {{background:{t.selected};}}
    QPushButton#squareTile:disabled {{color:{t.muted};border-color:{t.border};}}
    QPushButton#quickAction {{text-align:left;padding:10px;font-weight:600;}}
    QPushButton#quickAction[featured="true"] {{background:{t.selected};border-color:{t.accent};padding:13px 10px;}}
    QPushButton#quickAction[featured="true"]:hover {{border-color:{t.text};}}
    QPushButton#modeChoice {{text-align:left;padding:10px 12px;font-weight:600;}}
    QPushButton#colorChoice {{padding:7px 10px;font-weight:600;}}
    QPushButton#modeChoice:checked, QPushButton#colorChoice:checked {{
        background:{t.selected};border:2px solid {t.accent};
    }}
    QPushButton:focus, QPushButton#navigation:focus, QPushButton#stop:focus, QToolButton:focus,
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border:1px solid {t.accent};
    }}
    QTabWidget::pane {{border:1px solid {t.border};border-radius:6px;}}
    QTabWidget#pages::pane, QTabWidget#matchDetails::pane {{border:0;}}
    QTabBar::tab {{padding:6px 10px;color:{t.muted};background:{t.panel};}}
    QTabBar::tab:selected, QTabBar::tab:focus {{color:{t.text};border-bottom:2px solid {t.accent};}}
    QGroupBox {{border:1px solid {t.border};border-radius:8px;margin-top:12px;padding:10px 8px 8px;}}
    QGroupBox::title {{subcontrol-origin:margin;left:8px;color:{t.text};}}
    QLineEdit, QSpinBox, QDoubleSpinBox, QDateTimeEdit, QComboBox, QTableView, QTextEdit, QListWidget,
    QPlainTextEdit, QComboBox QAbstractItemView {{
        background:{t.control};border:1px solid {t.border};border-radius:5px;padding:3px;
        selection-background-color:{t.selected};selection-color:{t.text};
    }}
    QTableView {{alternate-background-color:{t.panel};gridline-color:{t.border};}}
    QDateTimeEdit:disabled {{color:{t.muted};}}
    QHeaderView::section {{background:{t.panel};color:{t.text};border:0;padding:4px;}}
    QProgressBar {{background:{t.control};color:{t.text};border:1px solid {t.border};border-radius:5px;
                   min-height:18px;text-align:center;}}
    QProgressBar::chunk {{background:{t.selected};border-radius:4px;}}
    QScrollBar:vertical {{background:{t.panel};width:13px;margin:0;}}
    QScrollBar:horizontal {{background:{t.panel};height:13px;margin:0;}}
    QScrollBar::handle {{background:{t.border};border-radius:4px;}}
    QScrollBar::handle:vertical {{min-height:20px;}}
    QScrollBar::handle:horizontal {{min-width:20px;}}
    QScrollBar::handle:hover {{background:{t.muted};}}
    QScrollBar::add-line, QScrollBar::sub-line {{width:0;height:0;}}
    QScrollBar::add-page, QScrollBar::sub-page {{background:transparent;}}
    QMenu {{border:1px solid {t.border};padding:4px;}}
    QMenu::item {{padding:5px 20px;}}
    QMenu::item:disabled {{color:{t.muted};}}
    QToolTip {{background:{t.panel};color:{t.text};border:1px solid {t.border};}}
    QSplitter::handle {{background:{t.border};}}
    QFrame#robotPreview {{background:{t.panel};border:1px solid {t.border};border-radius:8px;}}
    QFrame#robotPreview QToolButton {{padding:4px 5px;}}
    QLabel#previewTitle {{font-weight:700;}}
    QLabel#previewState[level="active"] {{color:{t.good};}}
    QLabel#previewState[level="warning"] {{color:{t.warning};}}
    QLabel#previewState[level="error"] {{color:{t.text};background:{t.danger};border-radius:5px;padding:4px 6px;}}
    """


ICON_PATHS = {
    "menu": "M4 6h16M4 12h16M4 18h16",
    "home": "M3 11l9-8 9 8v9H3zM9 20v-6h6v6",
    "board": "M4 4h16v16H4zM4 12h16M12 4v16",
    "online": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c-6 5-6 13 0 18 6-5 6-13 0-18",
    "coach": "M4 4h16v13H9l-5 4zM8 9h8M8 13h5",
    "review": "M4 19V5m0 14h16M7 15l4-4 3 2 6-7",
    "robot": "M8 21h11m-8 0v-5l-6-4 3-6 7 3m-7-3L6 3m9 6 3-2 3 2m-3-2v5",
    "camera": "M3 6h12v12H3zM15 10l6-3v10l-6-3z",
    "teach": "M5 4h14v16H5zM10 8l5 4-5 4z",
    "calibration": "M12 2v5m0 10v5M2 12h5m10 0h5M12 6a6 6 0 1 0 0 12 6 6 0 0 0 0-12z",
    "inventory": "M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4m-8 4v10",
    "hardware": "M6 6h12v12H6zM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4",
    "diagnostics": "M3 12h5l2-6 4 12 2-6h5",
    "voice": "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zm-4 6v1a7 7 0 0 0 14 0v-1m-7 8v3",
    "settings": "M4 6h16M4 12h16M4 18h16M8 4v4m8 2v4m-6 2v4",
    "help": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm-3 6a3 3 0 0 1 6 0c0 2-3 3-3 5m0 2v1",
    "focus": "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5",
    "archive": "M3 4h18v4H3zM5 8v12h14V8M10 12h4",
    "stats": "M4 20h16M7 16v-5m5 5V6m5 10v-8",
    "profile": "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c0-4 4-6 8-6s8 2 8 6",
    "import": "M12 3v12m-5-5 5 5 5-5M4 17v3h16v-3",
}


def icon(name: str, color: str, path: str | None = None) -> QIcon:
    svg = QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
                     f'<path d="{path or ICON_PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.7" '
                     'stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode())
    renderer = QSvgRenderer(svg)
    pixmap = QPixmap(36, 36)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        renderer.render(painter, QRectF(0, 0, 18, 18))
    return QIcon(pixmap)


def scroll_area(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(content)
    return area


def make_scrollable(page: QWidget):
    content = QWidget()
    content.setLayout(page.layout())
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(scroll_area(content))


def fit_dialog(dialog: QWidget, width: int, height: int):
    screen = dialog.screen().availableGeometry()
    dialog.resize(min(width, screen.width() - 34), min(height, screen.height() - 65))


def restyle(widget: QWidget, name: str, value):
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


class Disclosure(QWidget):
    def __init__(self, title: str, content: QWidget, *, expanded: bool = False):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.toggle = QPushButton()
        self.toggle.setCheckable(True)
        self.toggle.setAccessibleName(title)
        layout.addWidget(self.toggle)
        layout.addWidget(content)

        def display(opened):
            self.toggle.setText(("▾  " if opened else "▸  ") + title)
            content.setVisible(opened)

        self.toggle.toggled.connect(display)
        self.toggle.setChecked(expanded)
        display(expanded)


class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setAccessibleName("Navigazione principale")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 6, 5, 6)
        content = QWidget()
        self.items = QVBoxLayout(content)
        self.items.setContentsMargins(1, 0, 1, 0)
        self.items.setSpacing(2)
        self.scroll = scroll_area(content)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll)
        self.labels = []
        self.entries = []
        self.selection = QButtonGroup(self)

    def group(self, title: str):
        label = QLabel(title)
        label.setObjectName("navGroup")
        self.labels.append(label)
        self.items.addWidget(label)

    def entry(self, title, symbol, hint, activate, page=None):
        button = QPushButton(title.replace("&", "&&"))
        button.setIconSize(QSize(18, 18))
        button.setObjectName("navigation")
        button.setCheckable(page is not None)
        if page is not None:
            self.selection.addButton(button)
        button.setAccessibleName(title)
        button.setToolTip(hint)
        button.clicked.connect(activate)
        self.items.addWidget(button)
        self.entries.append((button, title, symbol, page))

    def set_compact(self, compact: bool):
        self.setFixedWidth(58 if compact else 192)
        for label in self.labels:
            label.setVisible(not compact)
        for button, title, _, _ in self.entries:
            button.setText("" if compact else title.replace("&", "&&"))
            if compact:
                button.setFixedWidth(32)
            else:
                button.setMinimumWidth(0)
                button.setMaximumWidth(182)
            restyle(button, "compact", compact)

    def update_icons(self, color: str):
        for button, _, symbol, _ in self.entries:
            button.setIcon(icon(symbol, color))

    def sync(self, tabs):
        for button, _, _, page in self.entries:
            if page is not None:
                button.setChecked(tabs.currentWidget() is page)
                button.setEnabled(tabs.isTabEnabled(tabs.indexOf(page)))
