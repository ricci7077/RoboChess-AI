"""Shared P01 configurator fields and document links for the desktop and local web."""
from __future__ import annotations

from dataclasses import replace
from math import isfinite
from pathlib import Path
import sys

from .hybrid import HybridFrame, mount_heights, nominal_profile


FIELDS = (
    ("board_x", "Scacchiera · centro a1 X"),
    ("board_y", "Scacchiera · centro a1 Y"),
    ("left_x", "Deposito C0 · X"),
    ("left_y", "Deposito C0 · Y"),
    ("right_x", "Deposito C15 · X"),
    ("right_y", "Deposito C15 · Y"),
    ("camera_x", "Webcam virtuale · X"),
    ("camera_y", "Webcam virtuale · Y"),
    ("camera_z", "Webcam virtuale · Z"),
)
FLAGS = (
    ("camera_support", "Supporto webcam P05"),
    ("envelopes", "Mostra ingombri di collisione nel 3D"),
    ("trajectories", "Mostra traiettorie nel 3D"),
)
DOCUMENTS = {
    "struttura": ("Disegno quotato", "disegni/PRELIMINARE_struttura_quotata.svg"),
    "esploso": ("Vista esplosa", "disegni/PRELIMINARE_vista_esplosa.svg"),
    "assieme": ("Assieme CAD (STEP)", "step/PRELIMINARE_assieme_hybrid.step"),
    "piastra-step": ("Piastra (STEP)", "step/PRELIMINARE_piastra_grezza.step"),
    "piastra-dxf": ("Piastra (DXF)", "disegni/PRELIMINARE_piastra_solo_interfaccia_telaio.dxf"),
    "distinta": ("Distinta e lista della spesa", "DISTINTA_E_ACQUISTI.md"),
    "meccanica": ("Verifiche meccaniche", "VERIFICHE_MECCANICHE.md"),
    "accessori": ("Accessori e piano di stampa", "ACCESSORI.md"),
    "vassoio": ("Vassoio (STL)", "stl/SPERIMENTALE_vassoio_5_posizioni.stl"),
    "piedistallo-88": ("Piedistallo 88 (STL)", "stl/SPERIMENTALE_supporto_vassoio_rialzato_88_mm.stl"),
    "piedistallo-98": ("Piedistallo 98 (STL)", "stl/SPERIMENTALE_supporto_vassoio_rialzato_98_mm.stl"),
    **{f"webcam-{part}": (f"Provino webcam {part} (STL)", f"stl/PROVINO_webcam_{part}.stl")
       for part in ("base", "culla", "perno", "indice")},
    "trasferimenti": ("Rapporto trasferimenti P01", "reports/P01_TRANSFER_CHECKS.json"),
}
EXPERIMENTAL = "P01 sperimentale · solo simulazione · montaggio invertito in attesa di validazione"
DEFAULT_DISPLAY = (False, True)


def document_path(key):
    if key not in DOCUMENTS:
        raise ValueError("Documento Hybrid sconosciuto.")
    relative = Path("hardware/overhead/hybrid") / DOCUMENTS[key][1]
    for root in (Path(__file__).resolve().parents[2], Path(sys.prefix) / "share/robochess-ai"):
        candidate = root / relative
        if candidate.is_file():
            return candidate
    raise ValueError("Documento Hybrid non presente nella distribuzione.")


def values(profile, display):
    if profile.hybrid_frame is None:
        raise ValueError("Seleziona Overhead Hybrid.")
    frame = profile.hybrid_frame
    coordinates = (*profile.a1[:2], *profile.capture_origin[:2], *profile.second_tray_origin[:2], *frame.camera)
    return {"height": frame.height, **dict(zip((key for key, _ in FIELDS), coordinates, strict=True)),
            "camera_support": frame.camera_support, "envelopes": display[0], "trajectories": display[1]}


def edited_profile(profile, display, submitted, *, reset=False):
    current = values(profile, display)
    if reset:
        return nominal_profile(), DEFAULT_DISPLAY
    if set(submitted) != set(current):
        raise ValueError("Parametri Hybrid incompleti.")

    def decimal(key):
        try:
            value = float(str(submitted[key]).replace(",", "."))
        except ValueError as error:
            raise ValueError(f"Valore numerico Hybrid non valido per {key}.") from error
        if not isfinite(value):
            raise ValueError("Coordinate Hybrid non finite.")
        return value

    def flag(key):
        value = submitted[key]
        if type(value) is not bool:
            raise ValueError("Opzione Hybrid non valida.")
        return value

    height = decimal("height")
    frame = HybridFrame(height, tuple(decimal(f"camera_{axis}") for axis in "xyz"), flag("camera_support"))
    board = decimal("board_x"), decimal("board_y")
    changes = {}
    if board != profile.a1[:2]:
        calibrated = nominal_profile()
        changes.update(a1=(*board, calibrated.a1[2]), square_mm=calibrated.square_mm,
                       yaw_deg=calibrated.yaw_deg, file_rise_mm=0., rank_rise_mm=0.)
    candidate = replace(profile, hybrid_frame=frame, arm_origin=(*profile.arm_origin[:2], height - 1.),
                        high=(*profile.high[:2], height),
                        capture_origin=(decimal("left_x"), decimal("left_y"), profile.capture_origin[2]),
                        second_tray_origin=(decimal("right_x"), decimal("right_y"), profile.second_tray_origin[2]),
                        **changes)
    return candidate, (flag("envelopes"), flag("trajectories"))


def camera_status(profile, pose):
    from .overhead import camera_visibility

    corners = camera_visibility(profile, pose, profile.hybrid_frame.camera)
    visible = sum(corners.values())
    return f"Linea di vista geometrica dalla webcam · {visible}/4 angoli liberi nella posa attuale."


def show_panel(window):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
                                   QHBoxLayout, QLabel, QPushButton, QVBoxLayout)
    from ..hardware_panel import show_report

    active = values(window.session.sim.profile, window.hybrid_display)
    dialog = QDialog(window)
    dialog.setWindowTitle("Overhead Hybrid · Telaio metallico")
    layout = QVBoxLayout(dialog)
    warning = QLabel(EXPERIMENTAL)
    warning.setWordWrap(True)
    layout.addWidget(warning)
    sight = QLabel(camera_status(window.session.sim.profile, window.session.arm_pose))
    sight.setWordWrap(True)
    layout.addWidget(sight)
    form = QFormLayout()
    layout.addLayout(form)
    height = QComboBox()
    height.setObjectName("hybrid_height")
    for constraint in mount_heights():
        label = f"{constraint:g} mm".replace(".", ",")
        height.addItem(label + (" · nominale" if constraint == 567.5 else ""), constraint)
    height.setCurrentIndex(height.findData(active["height"]))
    form.addRow("Altezza piano di montaggio", height)
    numbers, flags = {}, {}
    for key, label in FIELDS:
        editor = QDoubleSpinBox()
        editor.setObjectName("hybrid_" + key)
        editor.setRange(-1500, 1500)
        editor.setDecimals(3)
        editor.setValue(active[key])
        numbers[key] = editor
        form.addRow(label + " (mm)", editor)
    for key, label in FLAGS:
        editor = QCheckBox(label)
        editor.setChecked(active[key])
        flags[key] = editor
        form.addRow(editor)
    documents = QComboBox()
    for key, (title, _) in DOCUMENTS.items():
        documents.addItem(title, key)
    form.addRow("Documenti P01", documents)
    status = QLabel()
    status.setWordWrap(True)
    layout.addWidget(status)

    def apply(reset=False):
        try:
            coordinates = {key: active[key] if editor.value() == round(active[key], editor.decimals())
                           else editor.value() for key, editor in numbers.items()}
            window.apply_hybrid_controls({"height": height.currentData(), **coordinates,
                                          **{key: editor.isChecked() for key, editor in flags.items()}}, reset=reset)
        except (ValueError, OSError, RuntimeError) as error:
            status.setText(str(error))
        else:
            dialog.accept()

    def open_document():
        key = documents.currentData()
        try:
            path = document_path(key)
            if path.suffix == ".md":
                show_report(dialog, str(path), DOCUMENTS[key][0])
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise ValueError(f"Nessun visualizzatore associato a {path.suffix}. File: {path}")
        except (OSError, ValueError) as error:
            status.setText(str(error))

    def show_simulator():
        window.tabs.setCurrentWidget(window.robot_page)
        dialog.accept()

    buttons = QHBoxLayout()
    layout.addLayout(buttons)
    for title, call in (("Applica", apply), ("Ripristina nominale", lambda: apply(True)),
                        ("Apri documento", open_document), ("Apri simulatore 3D", show_simulator)):
        button = QPushButton(title)
        button.clicked.connect(lambda _, callback=call: callback())
        buttons.addWidget(button)
    dialog.exec()
    dialog.deleteLater()
