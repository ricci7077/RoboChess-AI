"""Supporto comune al collaudo software dell'interfaccia.

Costruisce la finestra con provider finti e isola dispositivi, rete, processi e
finestre modali. Raccoglie eccezioni Python non gestite e messaggi Qt, così che i
test possano trattarli come fallimenti.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import sys
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QProcess, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSlider, QAbstractSpinBox, QApplication, QDateTimeEdit,
    QComboBox, QDialog, QFileDialog, QInputDialog, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
    QPushButton, QRadioButton, QTabBar, QTabWidget, QTextEdit, QWidget,
)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))


def application() -> QApplication:
    """Applicazione Qt con la traduzione italiana di qtbase, come in `robochess.gui.main`."""
    from PySide6.QtCore import QLibraryInfo, QTranslator
    app = QApplication.instance() or QApplication([])
    if not app.property("collaudo_translator"):
        translator = QTranslator(app)
        if translator.load("qtbase_it", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(translator)
        app.setProperty("collaudo_translator", True)
    return app


@dataclass
class Guard:
    """Registro di tutto ciò che il collaudo ha intercettato."""

    exceptions: list[str] = field(default_factory=list)
    qt_messages: list[str] = field(default_factory=list)
    dialogs: list[str] = field(default_factory=list)
    message_boxes: list[str] = field(default_factory=list)
    file_dialogs: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)
    processes: list[str] = field(default_factory=list)
    devices: list[str] = field(default_factory=list)
    on_dialog: object = None

    def problems(self) -> list[str]:
        return [*self.exceptions, *self.qt_messages]


# Messaggi della piattaforma offscreen o del driver, estranei al programma.
BENIGN_QT = (
    "This plugin does not support",
    "QFont::setPointSize",
    "propagateSizeHints",
    "Unable to set geometry",
    "QWindowsWindow::setGeometry",
    "setGeometry: Unable to set geometry",
    "QFontDatabase: Cannot find font directory",
    "Note that Qt no longer ships fonts",
)


@contextmanager
def guarded(monkeypatch=None, *, message_box=QMessageBox.StandardButton.Cancel):
    """Isola dispositivi e finestre modali; restituisce un `Guard`."""
    from robochess import robot_diagnostics, vision

    guard = Guard()
    patches = []

    def patch(target, name, value):
        patches.append((target, name, getattr(target, name)))
        setattr(target, name, value)

    def hook(kind, value, traceback):
        import traceback as tb
        guard.exceptions.append("".join(tb.format_exception(kind, value, traceback)))

    def thread_hook(args):
        import traceback as tb
        guard.exceptions.append("".join(tb.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))

    def qt_handler(kind, _context, message):
        if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            if not any(text in message for text in BENIGN_QT):
                guard.qt_messages.append(f"Qt {kind.name}: {message}")

    def file_dialog(name):
        def chooser(*args, **_kwargs):
            guard.file_dialogs.append(f"{name}: {args[1] if len(args) > 1 else ''}")
            return "" if name == "getExistingDirectory" else ("", "")
        return staticmethod(chooser)

    def message(name):
        def box(*args, **_kwargs):
            guard.message_boxes.append(f"{name}: {args[1] if len(args) > 1 else ''} | {args[2] if len(args) > 2 else ''}")
            return message_box
        return staticmethod(box)

    def dialog_exec(dialog, *_args):
        guard.dialogs.append(f"{type(dialog).__name__}: {dialog.windowTitle()}")
        if callable(guard.on_dialog):
            guard.on_dialog(dialog)
        dialog.reject()
        return 0

    def blocked_device(*args, **_kwargs):
        guard.devices.append(f"bloccato: {args!r}")
        raise PermissionError("Dispositivo bloccato dal collaudo software.")

    def process_start(process, *args, **_kwargs):
        guard.processes.append(f"QProcess: {args[0] if args else process.program()}")

    previous_hook = sys.excepthook
    previous_thread_hook = threading.excepthook
    sys.excepthook = hook
    threading.excepthook = thread_hook
    previous_handler = qInstallMessageHandler(qt_handler)
    try:
        for name in ("getOpenFileName", "getSaveFileName", "getExistingDirectory", "getOpenFileNames"):
            patch(QFileDialog, name, file_dialog(name))
        for name in ("question", "warning", "information", "critical"):
            patch(QMessageBox, name, message(name))
        patch(QMessageBox, "exec", lambda box, *_: guard.message_boxes.append(f"exec: {box.text()}") or int(message_box))
        patch(QInputDialog, "getItem", staticmethod(lambda *a, **k: guard.dialogs.append(f"getItem: {a[1:3]}") or ("", False)))
        patch(QInputDialog, "getText", staticmethod(lambda *a, **k: guard.dialogs.append(f"getText: {a[1:3]}") or ("", False)))
        patch(QInputDialog, "getInt", staticmethod(lambda *a, **k: guard.dialogs.append(f"getInt: {a[1:3]}") or (0, False)))
        patch(QInputDialog, "getDouble", staticmethod(lambda *a, **k: guard.dialogs.append(f"getDouble: {a[1:3]}") or (0., False)))
        patch(QDialog, "exec", dialog_exec)
        patch(QMenu, "exec", lambda *a, **k: None)
        patch(QDesktopServices, "openUrl", staticmethod(lambda url: guard.urls.append(url.toString()) or True))
        patch(QProcess, "start", process_start)
        patch(vision.VideoCamera, "from_device", classmethod(lambda cls, *a, **k: blocked_device("webcam", *a)))
        patch(vision.cv2, "VideoCapture", lambda *a, **k: blocked_device("VideoCapture", *a))
        patch(robot_diagnostics.list_ports, "comports", lambda *a, **k: guard.devices.append("comports") or [])
        import serial
        patch(serial, "Serial", lambda *a, **k: blocked_device("serial", *a))
        yield guard
    finally:
        for target, name, value in reversed(patches):
            setattr(target, name, value)
        qInstallMessageHandler(previous_handler)
        sys.excepthook = previous_hook
        threading.excepthook = previous_thread_hook


def build_window(tmp_path: Path, *, size=(1366, 768)):
    """Finestra principale con Lichess e Chess.com simulati, senza verifica del motore."""
    from robochess.gui import MainWindow
    from robochess.online_providers import ChessComAPI
    from test_online import MockCredentials, MockHTTP, MockProvider

    application()
    transport = MockHTTP()
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False,
                        online_api=MockProvider(transport), chess_com_api=ChessComAPI(MockHTTP()))
    window.online.controller.credentials = MockCredentials()
    window.automatic.setChecked(False)
    window.resize(*size)
    window.show()
    QApplication.processEvents()
    return window, transport


def dispose(window: QWidget) -> None:
    """Chiude e distrugge la finestra: i timer di finestre solo chiuse si accumulano nel processo di pytest
    finché Windows rifiuta nuovi timer precisi."""
    window.close()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


INTERACTIVE = (QAbstractButton, QComboBox, QLineEdit, QAbstractSpinBox, QAbstractSlider, QAbstractItemView,
               QTextEdit, QPlainTextEdit, QTabBar)


def owner_chain(widget: QWidget) -> list[QWidget]:
    chain = []
    while widget is not None:
        chain.append(widget)
        widget = widget.parentWidget()
    return chain


def is_inner_editor(widget: QWidget) -> bool:
    parent = widget.parentWidget()
    return isinstance(widget, QLineEdit) and isinstance(parent, (QAbstractSpinBox, QComboBox))


def interactive_widgets(root: QWidget) -> list[QWidget]:
    found = []
    for widget in root.findChildren(QWidget):
        if not isinstance(widget, INTERACTIVE) or is_inner_editor(widget):
            continue
        if type(widget).__name__.startswith("QScroll") or widget.objectName().startswith("qt_"):
            continue
        if isinstance(widget, QAbstractSlider) and type(widget).__name__ == "QScrollBar":
            continue
        if isinstance(widget, QTabBar) and isinstance(widget.parentWidget(), QTabWidget) and \
                widget.parentWidget().objectName() == "pages":
            continue
        if any(type(item).__name__ == "QComboBoxPrivateContainer" for item in owner_chain(widget)):
            continue
        found.append(widget)
    return found


def custom_views(root: QWidget) -> list[QWidget]:
    from robochess.viewport import BenchViewport
    from robochess.views import BoardView
    from robochess.vision_panel import Preview
    return [w for w in root.findChildren(QWidget) if isinstance(w, (BoardView, BenchViewport, Preview))]


def label_of(widget) -> str:
    if isinstance(widget, QAction):
        return widget.text()
    for name in ("text", "currentText", "placeholderText"):
        value = getattr(widget, name, None)
        if callable(value):
            try:
                text = value()
            except TypeError:
                continue
            if text:
                return text.replace("\n", " ")
    if isinstance(widget, QTabBar):
        return " | ".join(widget.tabText(i) for i in range(widget.count()))
    return widget.accessibleName() or ""


def kind_of(widget) -> str:
    return type(widget).__name__


# Comandi che il collaudo non attiva: aprono dispositivi o processi reali, o sono già
# coperti da prove dedicate che usano doppi di prova.
SKIP_ACTIVATION = {
    "Attiva webcam": "apre la webcam fisica (autorizzazione richiesta)",
}


@dataclass
class Element:
    key: str
    kind: str
    label: str
    tooltip: str
    object_name: str
    accessible: str
    attribute: str
    page: str
    section: str
    enabled: bool
    visible: bool
    effect: str = ""
    problems: list[str] = field(default_factory=list)
    elapsed_ms: float = 0.
    tests: list[str] = field(default_factory=list)


def attribute_names(window) -> dict[int, str]:
    """Mappa gli oggetti Qt sui nomi degli attributi Python che li conservano."""
    owners = {"window": window}
    for name in ("optics", "online", "coach", "voice_panel", "hardware", "teach_dialog", "guided_dialog",
                 "diagnostics_dialog", "sidebar"):
        owner = getattr(window, name, None)
        if owner is not None:
            owners[name] = owner
    names = {}
    for prefix, owner in owners.items():
        for attr, value in list(vars(owner).items()):
            items = value if isinstance(value, (list, tuple)) else (value,)
            for index, item in enumerate(items):
                if isinstance(item, (QWidget, QAction)):
                    suffix = f"[{index}]" if len(items) > 1 else ""
                    names.setdefault(id(item), f"{prefix}.{attr}{suffix}" if prefix != "window" else f"{attr}{suffix}")
    return names


def page_of(window, widget) -> tuple[str, str]:
    from robochess.design import Disclosure
    section = ""
    page = ""
    for item in owner_chain(widget):
        if not section and isinstance(item, Disclosure):
            section = item.toggle.accessibleName()
        if not section and type(item).__name__ == "QGroupBox" and item.title():
            section = item.title()
        if item is window.sidebar:
            return "Menu laterale", section
        if item.objectName() == "topbar":
            return "Barra superiore", section
        index = window.tabs.indexOf(item)
        if index >= 0 and item.parentWidget() is not None and item.parentWidget().parentWidget() is window.tabs:
            return window.tabs.tabText(index), section
        if item.isWindow() and item is not window:
            page = f"Finestra · {item.windowTitle() or type(item).__name__}"
            return page, section
    return page or "Finestra principale", section


def describe(window, widget, names, *, page_hint: str = "") -> Element:
    page, section = page_of(window, widget) if isinstance(widget, QWidget) else (page_hint, "")
    label = label_of(widget)
    return Element(
        key=f"{page} › {section + ' › ' if section else ''}{kind_of(widget)} › {label or widget.objectName() or names.get(id(widget), '?')}",
        kind=kind_of(widget), label=label, tooltip=widget.toolTip(), object_name=widget.objectName(),
        accessible=getattr(widget, "accessibleName", lambda: "")(), attribute=names.get(id(widget), ""),
        page=page_hint or page, section=section, enabled=widget.isEnabled(),
        visible=(widget.isVisible() if isinstance(widget, QWidget) else widget.isVisible()),
    )


def visible_texts(roots) -> dict[int, str]:
    from PySide6.QtWidgets import QLabel
    texts = {}
    for root in roots:
        for widget in root.findChildren(QWidget):
            if not widget.isVisible():
                continue
            if isinstance(widget, (QLabel, QAbstractButton)):
                texts[id(widget)] = widget.text()
            elif isinstance(widget, (QTextEdit, QPlainTextEdit)):
                texts[id(widget)] = widget.toPlainText()[-200:]
            else:
                texts[id(widget)] = ""
    return texts


def snapshot(window, guard: Guard) -> dict:
    roots = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
    return {
        "texts": visible_texts(roots),
        "geometry": (window.sidebar.width(), window.size().toTuple()),
        "page": window.tabs.tabText(window.tabs.currentIndex()),
        "fen": window.session.game.board.fen(),
        "moves": len(window.session.game.board.move_stack),
        "events": len(window.events),
        "status": window.statusBar().currentMessage(),
        "windows": {id(w) for w in QApplication.topLevelWidgets() if w.isVisible()},
        **{name: len(getattr(guard, name)) for name in
           ("dialogs", "message_boxes", "file_dialogs", "urls", "processes", "devices", "exceptions", "qt_messages")},
    }


def effect_between(window, guard: Guard, before: dict, after: dict, widget) -> str:
    parts = []
    if after["page"] != before["page"]:
        parts.append(f"pagina → {after['page']}")
    if after["moves"] != before["moves"]:
        parts.append(f"mosse {before['moves']} → {after['moves']}")
    elif after["fen"] != before["fen"]:
        parts.append("posizione cambiata")
    for name, text in (("dialogs", "finestra"), ("message_boxes", "messaggio"), ("file_dialogs", "selezione file"),
                       ("urls", "apre URL"), ("processes", "processo"), ("devices", "dispositivo")):
        if after[name] > before[name]:
            parts.append(f"{text}: {getattr(guard, name)[-1][:80]}")
    new_windows = after["windows"] - before["windows"]
    if new_windows:
        titles = [w.windowTitle() for w in QApplication.topLevelWidgets() if id(w) in new_windows]
        parts.append("apre " + ", ".join(t or "finestra" for t in titles))
    if after["events"] > before["events"]:
        last = window.events[-1]
        parts.append(f"{last['livello'].lower()}: {last['descrizione'][:90]}")
    elif after["status"] != before["status"] and after["status"]:
        parts.append(f"stato: {after['status'][:90]}")
    if after["geometry"] != before["geometry"]:
        parts.append("impaginazione cambiata")
    if not parts:
        shown = set(after["texts"]) - set(before["texts"])
        hidden = set(before["texts"]) - set(after["texts"])
        changed = [key for key in set(after["texts"]) & set(before["texts"])
                   if after["texts"][key] != before["texts"][key]]
        if shown or hidden:
            parts.append(f"visibilità: +{len(shown)} −{len(hidden)} elementi")
        if changed:
            sample = next((after["texts"][key] for key in changed if after["texts"][key]), "")
            parts.append(f"testo aggiornato ({len(changed)}): {sample[:70]}")
    return "; ".join(parts)


def activate(widget, element: Element) -> str:
    """Attiva un controllo come farebbe l'utente e lo riporta allo stato iniziale quando possibile."""
    if element.label in SKIP_ACTIVATION:
        return "non attivato: " + SKIP_ACTIVATION[element.label]
    if not widget.isEnabled():
        return "disabilitato"
    if isinstance(widget, QAction):
        widget.trigger()
        return ""
    if isinstance(widget, QAbstractButton):
        if isinstance(widget, QPushButton) and widget.menu() is not None:
            return "apre menu"
        widget.click()
        return ""
    if isinstance(widget, QComboBox):
        original = widget.currentIndex()
        for index in range(widget.count()):
            widget.setCurrentIndex(index)
            if hasattr(widget, "activated"):
                widget.activated.emit(index)
            QApplication.processEvents()
        widget.setCurrentIndex(original)
        return f"{widget.count()} voci provate"
    if isinstance(widget, QDateTimeEdit):
        original = widget.dateTime()
        widget.setDateTime(widget.minimumDateTime())
        widget.setDateTime(widget.maximumDateTime())
        widget.setDateTime(original)
        return "intervallo di date"
    if isinstance(widget, QAbstractSpinBox):
        original = widget.value()
        widget.setValue(widget.minimum())
        widget.setValue(widget.maximum())
        widget.setValue(original)
        return f"intervallo {widget.minimum():g}–{widget.maximum():g}"
    if isinstance(widget, QAbstractSlider):
        original = widget.value()
        widget.setValue(widget.minimum())
        widget.setValue(widget.maximum())
        widget.setValue(original)
        return ""
    if isinstance(widget, QLineEdit):
        if widget.isReadOnly():
            return "sola lettura"
        original = widget.text()
        widget.setText("§§ valore non valido §§")
        widget.returnPressed.emit()
        widget.editingFinished.emit()
        QApplication.processEvents()
        widget.setText(original)
        return ""
    if isinstance(widget, QTabBar):
        original = widget.currentIndex()
        for index in range(widget.count()):
            widget.setCurrentIndex(index)
        widget.setCurrentIndex(original)
        return f"{widget.count()} schede"
    if isinstance(widget, QAbstractItemView):
        model = widget.model()
        if model is not None and model.index(0, 0).isValid():
            widget.setCurrentIndex(model.index(0, 0))
            widget.clicked.emit(model.index(0, 0))
            return f"{model.rowCount()} righe"
        return "vuoto"
    return ""


def exercise(window, guard: Guard, widget, element: Element) -> Element:
    from time import perf_counter
    before = snapshot(window, guard)
    start = perf_counter()
    try:
        note = activate(widget, element)
    except Exception as exc:  # noqa: BLE001 - registrato come difetto
        import traceback
        guard.exceptions.append(f"{element.key}: " + traceback.format_exc())
        note = f"eccezione {type(exc).__name__}"
    QApplication.processEvents()
    element.elapsed_ms = (perf_counter() - start) * 1000
    after = snapshot(window, guard)
    observed = effect_between(window, guard, before, after, widget)
    if (isinstance(widget, QAbstractButton) and widget.isCheckable() and widget.isEnabled()
            and widget.objectName() != "navigation" and not isinstance(widget, QRadioButton)):
        try:
            widget.click()  # ripristina lo stato iniziale
        except Exception:  # noqa: BLE001
            import traceback
            guard.exceptions.append(f"{element.key} (ripristino): " + traceback.format_exc())
        QApplication.processEvents()
    element.problems = [*guard.exceptions[before["exceptions"]:], *guard.qt_messages[before["qt_messages"]:]]
    element.effect = "; ".join(part for part in (note, observed) if part) or "nessun effetto visibile"
    return element


def select_page(window, widget):
    item = widget
    while item is not None:
        index = window.tabs.indexOf(item)
        if index >= 0:
            if window.tabs.currentIndex() != index:
                window.tabs.setCurrentIndex(index)
                QApplication.processEvents()
            return
        item = item.parentWidget()


def window_actions(window) -> list[tuple[QAction, str]]:
    found = [(action, "Scorciatoie della finestra") for action in window.actions()]
    for button in window.findChildren(QPushButton):
        if button.menu() is not None:
            found += [(action, f"Menu «{button.text()}»") for action in button.menu().actions() if action.text()]
    return found


def explore_all(window, guard: Guard) -> list[Element]:
    """Elenca e attiva ogni controllo della finestra, delle finestre modali e delle finestre tecniche."""
    elements, seen = [], set()

    def explore_root(root, page_hint="", depth=0):
        names = attribute_names(window)
        for widget in interactive_widgets(root):
            if id(widget) in seen:
                continue
            seen.add(id(widget))
            element = describe(window, widget, names, page_hint=page_hint)
            if widget.window() is window:
                select_page(window, widget)
            exercise(window, guard, widget, element)
            elements.append(element)

    def on_dialog(dialog):
        guard.on_dialog = None  # niente esplorazione annidata oltre il primo livello
        try:
            dialog.show()
            QApplication.processEvents()
            explore_root(dialog, f"Finestra modale · {dialog.windowTitle() or type(dialog).__name__}")
        finally:
            guard.on_dialog = on_dialog

    guard.on_dialog = on_dialog
    explore_root(window)
    names = attribute_names(window)
    for action, page in window_actions(window):
        if id(action) not in seen:
            seen.add(id(action))
            element = describe(window, action, names, page_hint=page)
            elements.append(exercise(window, guard, action, element))
    for view in custom_views(window):
        if id(view) not in seen:
            seen.add(id(view))
            element = describe(window, view, names)
            element.effect = "vista personalizzata: provata nei test dedicati"
            elements.append(element)
    for opener, attribute in ((window.open_teach, "teach_dialog"), (window.open_guided_calibration, "guided_dialog"),
                              (window.open_robot_diagnostics, "diagnostics_dialog")):
        opener()
        QApplication.processEvents()
        dialog = getattr(window, attribute)
        explore_root(dialog)
        dialog.close()
        QApplication.processEvents()
    guard.on_dialog = None
    return elements
