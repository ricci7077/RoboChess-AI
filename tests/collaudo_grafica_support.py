"""Controlli automatici della qualità grafica per il collaudo software.

Le funzioni lavorano su widget già mostrati e restituiscono rilievi testuali. Non
dipendono da dispositivi: le schermate usano Qt offscreen con i caratteri di
Windows indicati in `QT_QPA_FONTDIR`.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

import chess
import numpy as np
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractScrollArea, QAbstractSpinBox, QCheckBox, QComboBox, QGroupBox, QLabel, QLineEdit,
    QPushButton, QRadioButton, QScrollArea, QScrollBar, QSplitterHandle, QStackedWidget, QStyle,
    QStyleOptionComboBox, QTabBar, QTabWidget, QWidget,
)


@dataclass(frozen=True)
class Finding:
    kind: str
    widget: str
    detail: str

    def __str__(self):
        return f"{self.kind} · {self.widget} · {self.detail}"


def name_of(widget: QWidget) -> str:
    text = ""
    for attr in ("text", "title", "currentText", "placeholderText"):
        value = getattr(widget, attr, None)
        if callable(value):
            try:
                text = value()
            except TypeError:
                text = ""
            if text:
                break
    text = (text or widget.accessibleName() or widget.objectName() or "").replace("\n", " ")[:48]
    return f"{type(widget).__name__}«{text}»"


def chain(widget):
    while widget is not None:
        yield widget
        widget = widget.parentWidget()


def clip_rect(widget: QWidget, root: QWidget) -> QRect:
    """Area della finestra in cui il widget è effettivamente visibile (ritaglio dei contenitori)."""
    rect = QRect(widget.mapTo(root, QPoint(0, 0)), widget.size())
    for ancestor in list(chain(widget.parentWidget()))[:-1] if widget.parentWidget() else []:
        if ancestor is root:
            break
        rect &= QRect(ancestor.mapTo(root, QPoint(0, 0)), ancestor.size())
    return rect & root.rect()


def in_popup(widget) -> bool:
    return any(type(item).__name__ == "QComboBoxPrivateContainer" for item in chain(widget))


def in_scroll_content(widget, root) -> bool:
    for item in chain(widget.parentWidget()):
        if item is root:
            return False
        if isinstance(item, QAbstractScrollArea):
            return True
    return False


def needed_width(widget) -> int:
    if isinstance(widget, (QPushButton, QCheckBox, QRadioButton)):
        return widget.sizeHint().width()
    if isinstance(widget, QLabel):
        return widget.sizeHint().width()
    return 0


def layout_findings(root: QWidget) -> list[Finding]:
    findings = []
    window = root.rect()
    widgets = [w for w in root.findChildren(QWidget) if w.isVisible() and not w.isWindow() and not in_popup(w)]
    for widget in widgets:
        if isinstance(widget, (QScrollBar, QSplitterHandle)) or widget.objectName().startswith("qt_"):
            continue
        rect = QRect(widget.mapTo(root, QPoint(0, 0)), widget.size())
        shown = clip_rect(widget, root)
        if shown.isEmpty():
            continue  # fuori dall'area visibile di un contenitore a scorrimento
        interactive = isinstance(widget, (QAbstractButton, QComboBox, QLineEdit, QAbstractSpinBox, QTabBar))
        if (interactive or isinstance(widget, QLabel) and widget.text()) and (widget.width() < 2 or widget.height() < 2):
            findings.append(Finding("dimensione nulla", name_of(widget), f"{widget.width()}×{widget.height()}"))
            continue
        if not window.contains(rect) and not in_scroll_content(widget, root):
            findings.append(Finding("fuori finestra", name_of(widget),
                                    f"{rect.x()},{rect.y()} {rect.width()}×{rect.height()} in {window.width()}×{window.height()}"))
        if isinstance(widget, QLabel) and widget.text() and widget.pixmap().isNull():
            if widget.wordWrap():
                need = widget.heightForWidth(widget.width())
                if need > widget.height() + 2:
                    findings.append(Finding("testo troncato", name_of(widget),
                                            f"altezza {widget.height()} < {need}"))
            elif needed_width(widget) > widget.width() + 2:
                findings.append(Finding("testo troncato", name_of(widget),
                                        f"larghezza {widget.width()} < {needed_width(widget)}"))
        elif isinstance(widget, (QPushButton, QCheckBox, QRadioButton)) and widget.text():
            if needed_width(widget) > widget.width() + 2:
                findings.append(Finding("testo troncato", name_of(widget),
                                        f"larghezza {widget.width()} < {needed_width(widget)}"))
        elif isinstance(widget, QComboBox) and widget.currentText():
            option = QStyleOptionComboBox()
            widget.initStyleOption(option)
            field = widget.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                                  QStyle.SubControl.SC_ComboBoxEditField, widget)
            need = widget.fontMetrics().horizontalAdvance(widget.currentText())
            if need > field.width() + 1:
                findings.append(Finding("testo eliso", name_of(widget), f"campo {field.width()} < {need}"))
        if interactive and not isinstance(widget, QTabBar) and widget.minimumSizeHint().height() > widget.height() + 2:
            findings.append(Finding("controllo compresso", name_of(widget),
                                    f"altezza {widget.height()} < {widget.minimumSizeHint().height()}"))
        elif isinstance(widget, QTabBar):
            for index in range(widget.count()):
                if widget.tabRect(index).width() < widget.fontMetrics().horizontalAdvance(widget.tabText(index)) + 8 \
                        and not widget.usesScrollButtons():
                    findings.append(Finding("scheda elisa", name_of(widget), widget.tabText(index)))
    findings += overlap_findings(root, widgets)
    findings += scroll_findings(root)
    return findings


def overlap_findings(root, widgets) -> list[Finding]:
    findings = []
    by_parent = {}
    for widget in widgets:
        parent = widget.parentWidget()
        if parent is None or isinstance(parent, (QStackedWidget, QAbstractScrollArea, QTabWidget)):
            continue
        if isinstance(widget, (QScrollBar, QSplitterHandle)) or widget.objectName().startswith("qt_"):
            continue
        if parent.layout() is None or parent.layout().indexOf(widget) < 0 and not _nested(parent.layout(), widget):
            continue
        by_parent.setdefault(id(parent), []).append(widget)
    for siblings in by_parent.values():
        for i, first in enumerate(siblings):
            for second in siblings[i + 1:]:
                common = first.geometry() & second.geometry()
                if common.width() > 2 and common.height() > 2:
                    shown = clip_rect(first, root) & clip_rect(second, root)
                    if not shown.isEmpty():
                        findings.append(Finding("sovrapposizione", f"{name_of(first)} ∩ {name_of(second)}",
                                                f"{common.width()}×{common.height()} px"))
    return findings


def _nested(layout, widget) -> bool:
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item.widget() is widget:
            return True
        if item.layout() is not None and _nested(item.layout(), widget):
            return True
    return False


def scroll_findings(root) -> list[Finding]:
    findings = []
    for area in root.findChildren(QScrollArea):
        if not area.isVisible() or clip_rect(area, root).isEmpty() or area.widget() is None:
            continue
        horizontal = area.horizontalScrollBar()
        if horizontal.isVisible() and horizontal.maximum() > 0 and area.width() >= 400:
            findings.append(Finding("barra orizzontale", name_of(area.widget()),
                                    f"contenuto {area.widget().minimumSizeHint().width()} px in {area.viewport().width()} px"))
    return findings


# --- Contrasto ---------------------------------------------------------------------------------------------------

def luminance(color: str) -> float:
    value = QColor(color)
    channels = []
    for component in (value.redF(), value.greenF(), value.blueF()):
        channels.append(component / 12.92 if component <= .03928 else ((component + .055) / 1.055) ** 2.4)
    return .2126 * channels[0] + .7152 * channels[1] + .0722 * channels[2]


def contrast(foreground: str, background: str) -> float:
    a, b = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (a + .05) / (b + .05)


def theme_pairs(theme) -> dict[str, tuple[str, str]]:
    """Coppie testo/sfondo usate nel QSS di `design.stylesheet`."""
    t = theme
    return {
        "testo su sfondo": (t.text, t.background), "testo su superficie": (t.text, t.panel),
        "testo su controllo": (t.text, t.control), "testo su selezione": (t.text, t.selected),
        "secondario su sfondo": (t.muted, t.background), "secondario su superficie": (t.muted, t.panel),
        "secondario su controllo": (t.muted, t.control), "azione principale": (t.on_accent, t.accent),
        "arresto": ("#FFFFFF", t.danger), "esito positivo": (t.good, t.panel), "avviso": (t.warning, t.panel),
        "coordinate scacchiera": (t.text, t.background),
    }


# --- Testi in inglese --------------------------------------------------------------------------------------------

ENGLISH = re.compile(r"\b(Cancel|Apply|Close|Yes|No|Open|Save|Browse|Error|Warning|Loading|Settings|Help|Back|"
                     r"Next|Finish|Retry|Ignore|Abort|Reset|Discard|Restore Defaults|Select|Delete|Remove|Add|"
                     r"Start|Stop|Pause|Resume|Connect|Disconnect|Refresh|Export|Import|Search|Clear|Edit|Copy|"
                     r"Paste|Undo|Redo|Scroll Left|Scroll Right|Show|Hide|Details|None|Unknown|Failed|Success|"
                     r"Ready|Done|Running|Waiting|Enabled|Disabled|Untitled|Choose)\b")


def visible_texts(root: QWidget) -> list[tuple[str, str]]:
    texts = []
    for widget in [root, *root.findChildren(QWidget)]:
        if not widget.isVisible() or in_popup(widget):
            continue
        for attr in ("text", "title", "placeholderText", "windowTitle", "toolTip"):
            value = getattr(widget, attr, None)
            if callable(value):
                try:
                    text = value()
                except TypeError:
                    continue
                if isinstance(text, str) and text.strip():
                    texts.append((name_of(widget), text))
        if isinstance(widget, QComboBox):
            texts += [(name_of(widget), widget.itemText(i)) for i in range(widget.count())]
        if isinstance(widget, QTabBar):
            texts += [(name_of(widget), widget.tabText(i)) for i in range(widget.count())]
    return texts


def english_findings(root: QWidget) -> list[Finding]:
    found = []
    for owner, text in visible_texts(root):
        plain = re.sub(r"<[^>]+>", " ", text)
        for match in ENGLISH.finditer(plain):
            found.append(Finding("testo inglese", owner, f"«{match.group(0)}» in «{plain.strip()[:70]}»"))
    return found


# --- Scacchiera --------------------------------------------------------------------------------------------------

def to_array(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width(), image.height()
    data = np.frombuffer(image.constBits(), dtype=np.uint8, count=image.bytesPerLine() * height)
    return data.reshape(height, image.bytesPerLine())[:, :width * 3].reshape(height, width, 3).copy()


def square_regions(view, image: np.ndarray):
    """Regioni centrali delle 64 caselle, in pixel dell'immagine."""
    x, y, size = view.geometry_cells()
    ratio = image.shape[1] / view.width()
    white = view.white_at_bottom()
    regions = {}
    for square in chess.SQUARES:
        col, rank = chess.square_file(square), chess.square_rank(square)
        left = x + (col if white else 7 - col) * size
        top = y + (7 - rank if white else rank) * size
        inset = size * .08
        regions[square] = tuple(round(v * ratio) for v in (left + inset, top + inset, left + size - inset,
                                                           top + size - inset))
    return regions


def piece_masks(view, image: np.ndarray) -> dict[int, tuple[str | None, np.ndarray]]:
    """Per ogni casella: colore dedotto del pezzo e maschera dei pixel di riempimento del pezzo."""
    regions = square_regions(view, image)
    white_fill, black_fill = np.array((0xF8, 0xF3, 0xDF)), np.array((0x26, 0x32, 0x2C))
    result = {}
    for square, (left, top, right, bottom) in regions.items():
        patch = image[top:bottom, left:right].astype(int)
        # Riempimento esatto dei pezzi: le case chiare di Classico e Verde distano meno di 24 livelli.
        white = (np.abs(patch - white_fill).sum(axis=2) < 6)
        black = (np.abs(patch - black_fill).sum(axis=2) < 6)
        share = patch.shape[0] * patch.shape[1]
        # I pezzi chiari hanno un bordo scuro simile al riempimento dei pezzi scuri: decide il riempimento chiaro.
        if white.sum() > .012 * share:
            result[square] = ("w", white)
        elif black.sum() > .012 * share:
            result[square] = ("b", black)
        else:
            result[square] = (None, white | black)
    return result


def square_fill(view, image: np.ndarray, square: int) -> tuple[int, int, int]:
    left, top, right, bottom = square_regions(view, image)[square]
    corner = image[bottom - 4:bottom - 1, right - 4:right - 1].reshape(-1, 3)  # lontano dall'indicatore dell'ultima mossa
    return tuple(int(v) for v in np.median(corner, axis=0))


def _render(board: chess.Board, *, white_bottom=True, coordinates=True, theme="Legno", size=640):
    from PySide6.QtGui import QPalette
    from robochess.design import DEFAULT_THEME
    from robochess.game import Game
    from robochess.session import Session
    from robochess.views import BOARD_THEMES, BoardView

    view = BoardView(Session(Game(board.copy()), digital=True))
    palette = view.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor(DEFAULT_THEME.background))
    view.setPalette(palette)
    view.setAutoFillBackground(True)  # stesso sfondo Ardesia della pagina
    view.orientation = white_bottom
    view.coordinates = coordinates
    view.highlight_last = False
    view.board_theme = BOARD_THEMES[theme]
    view.coordinate_color = "#F1F5F9"
    view.resize(size, size)
    image = to_array(view.grab().toImage())
    return view, image


REFERENCE_SQUARES = {(True, chess.KING): chess.E1, (True, chess.QUEEN): chess.D1, (True, chess.ROOK): chess.A1,
                     (True, chess.BISHOP): chess.C1, (True, chess.KNIGHT): chess.B1, (True, chess.PAWN): chess.A2,
                     (False, chess.KING): chess.E8, (False, chess.QUEEN): chess.D8, (False, chess.ROOK): chess.A8,
                     (False, chess.BISHOP): chess.C8, (False, chess.KNIGHT): chess.B8, (False, chess.PAWN): chess.A7}
BOARD_POSITIONS = (
    "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4",
    "8/1P4k1/8/3n4/2B5/8/5q2/R3K2R w KQ - 0 1",
    "rnbqkbnr/pp1ppppp/8/2pP4/8/8/PPP1PPPP/RNBQKBNR w KQkq c6 0 3",
)


def read_board(view, image, references) -> dict[int, chess.Piece | None]:
    seen = {}
    for square, (color, mask) in piece_masks(view, image).items():
        if color is None:
            seen[square] = None
            continue
        white = color == "w"
        kind = max((kind for (side, kind) in references if side == white),
                   key=lambda kind: _iou(mask, references[white, kind]))
        seen[square] = chess.Piece(kind, white)
    return seen


def board_findings(theme: str = "Legno") -> list[Finding]:
    """Confronto a pixel della scacchiera con un riferimento sintetico ricavato dalla posizione iniziale."""
    from robochess.views import BOARD_THEMES

    findings = []
    view, image = _render(chess.Board(), theme=theme)
    masks = piece_masks(view, image)
    references = {key: masks[square][1] for key, square in REFERENCE_SQUARES.items()}
    if read_board(view, image, references) != {sq: chess.Board().piece_at(sq) for sq in chess.SQUARES}:
        findings.append(Finding("scacchiera", theme, "posizione iniziale non riconosciuta"))
    for fen in BOARD_POSITIONS:
        expected = chess.Board(fen)
        for white_bottom in (True, False):
            view, image = _render(expected, white_bottom=white_bottom, theme=theme)
            observed = read_board(view, image, references)
            wrong = [chess.square_name(sq) for sq in chess.SQUARES if observed[sq] != expected.piece_at(sq)]
            if wrong:
                findings.append(Finding("scacchiera", f"{theme} · {'Bianco' if white_bottom else 'Nero'} in basso",
                                        f"{fen}: caselle diverse {wrong}"))
    palette = BOARD_THEMES[theme]
    kings = chess.Board("7k/8/8/8/8/8/8/K7 w - - 0 1")
    for white_bottom in (True, False):
        view, image = _render(kings, white_bottom=white_bottom, theme=theme)
        wrong = []
        for square in chess.SQUARES:
            if kings.piece_at(square):
                continue
            light = bool((chess.square_file(square) + chess.square_rank(square)) % 2)
            target = QColor(palette.light if light else palette.dark)
            fill = square_fill(view, image, square)
            if max(abs(a - b) for a, b in zip(fill, (target.red(), target.green(), target.blue()))) > 3:
                wrong.append(chess.square_name(square))
        if wrong or len(square_regions(view, image)) != 64:
            findings.append(Finding("scacchiera", theme, f"colore delle caselle errato {wrong}"))
        # a1 in basso a sinistra col Bianco in basso, in alto a destra col Nero in basso.
        a1 = square_regions(view, image)[chess.A1]
        corner = (a1[0] < image.shape[1] / 2, a1[1] > image.shape[0] / 2)
        if corner != ((True, True) if white_bottom else (False, False)):
            findings.append(Finding("scacchiera", theme, "orientamento di a1 errato"))
    strips = {}
    for white_bottom in (True, False):
        view, image = _render(kings, white_bottom=white_bottom, theme=theme)
        x, y, size = view.geometry_cells()
        ratio = image.shape[1] / view.width()
        columns = []
        for col in range(8):
            left, top = round((x + col * size) * ratio), round((y + 8 * size) * ratio)
            strip = image[top + 1:top + round(18 * ratio), left:left + round(size * ratio)].mean(axis=2)
            columns.append(float((strip - 60).clip(0).sum()))  # inchiostro chiaro sullo sfondo Ardesia
        strips[white_bottom] = columns
        if not all(columns):
            findings.append(Finding("scacchiera", theme, "coordinate delle colonne assenti"))
        hidden_view, hidden = _render(kings, white_bottom=white_bottom, coordinates=False, theme=theme)
        hx, hy, hsize = hidden_view.geometry_cells()
        below = hidden[round((hy + 8 * hsize) * ratio) + 2:, :].mean(axis=2)
        if (below > 60).any():
            findings.append(Finding("scacchiera", theme, "coordinate visibili con l'opzione disattivata"))
    if not all(abs(strips[True][col] - strips[False][7 - col]) <= .15 * max(strips[True][col], 1.)
               for col in range(8)):
        findings.append(Finding("scacchiera", theme, "lettere delle colonne non speculari al cambio di lato"))
    return findings


def _iou(first: np.ndarray, second: np.ndarray) -> float:
    height, width = min(first.shape[0], second.shape[0]), min(first.shape[1], second.shape[1])
    a, b = first[:height, :width], second[:height, :width]
    union = (a | b).sum()
    return float((a & b).sum() / union) if union else 1.

