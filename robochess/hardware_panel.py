"""Editor di banco, analisi in background e mappa interattiva."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path
import sys
from threading import Event

import chess
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QScrollArea, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from .game import write_json
from .geometry import MotionProfile, Point
from .reachability import SQUARE_SIZES, Survey, rank_mounts, reference_profile, survey

FIELD_LABELS = {
    "arm_origin": "Origine base XYZ (mm)", "arm_yaw_deg": "Orientamento base (°)",
    "a1": "Centro a1 XYZ (mm)", "yaw_deg": "Orientamento scacchiera (°)",
    "board_mm": "Lato tavola (mm)", "square_mm": "Casella (mm)",
    "board_thickness_mm": "Spessore tavola (mm)", "table_z": "Piano di lavoro Z (mm o null)",
    "file_rise_mm": "Inclinazione per colonna (mm)", "rank_rise_mm": "Inclinazione per riga (mm)",
    "heights": "Altezze dei sei tipi (mm)", "radii": "Raggi delle basi (mm)",
    "grip_heights": "Quote di presa (mm)", "low": "Limiti XYZ minimi (mm)",
    "high": "Limiti XYZ massimi (mm)", "safe_z": "Altezza sicura Z (mm)",
    "speed_mm_s": "Limite velocità (mm/s)", "acceleration_mm_s2": "Limite accelerazione (mm/s²)",
    "clearance_mm": "Margine di collisione (mm)", "tool_radius_mm": "Raggio utensile (mm)",
    "capture_origin": "Origine catture XYZ (mm)", "reserve_origin": "Origine riserve XYZ (mm)",
    "tray_pitch_mm": "Passo dei vassoi (mm)", "reserve_per_type": "Riserve per tipo e colore",
    "position_tolerance_mm": "Tolleranza posizione (mm)", "grip_tilt_deg": "Inclinazione massima di presa (°)",
    "arm.name": "Modello (RoArm-M3-S o Personalizzato)", "arm.base_height": "Altezza riferimento base (mm)",
    "arm.shoulder_offset": "Offset spalla (mm)", "arm.upper": "Braccio e offset (mm)",
    "arm.forearm": "Avambraccio (mm)", "arm.wrist": "Polso e offset (mm)", "arm.tcp": "Distanza TCP (mm)",
    "arm.limits": "Limiti dei sei giunti (rad)",
    "arm.link_radii": "Raggi dei cinque ingombri (mm)", "arm.jaw_open_mm": "Apertura massima (mm)",
    "arm.jaw_closed_mm": "Apertura minima (mm)", "arm.jaw_length_mm": "Lunghezza dita (mm)",
    "arm.jaw_thickness_mm": "Spessore dita (mm)",
}
COLORS = {"green": "#28664e", "yellow": "#82632e", "red": "#7f4148", "gray": "#344153"}
LABELS = {"green":"Verde", "yellow":"Giallo", "red":"Rosso", "gray":"Grigio"}


class HardwarePanel(QWidget):
    def __init__(self, profile: MotionProfile, apply_profile: Callable[[MotionProfile],None],
                 show_path: Callable[[tuple[Point,...],MotionProfile],None]):
        super().__init__()
        self.apply_profile = apply_profile
        self.show_path = show_path
        self.fields: dict[str,QLineEdit] = {}
        self.result: Survey | None = None
        self.future: Future | None = None
        self.cancel = Event()
        self.progress = (0, 0)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="compatibility")
        self.poller = QTimer(self)
        self.poller.setInterval(120)
        self.poller.timeout.connect(self.poll)
        layout = QVBoxLayout(self)
        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        editor = QWidget()
        left = QVBoxLayout(editor)
        self.preset = QComboBox()
        self.preset.addItems(["Profilo attivo", "Dal Negro A · 31,25 mm", "Dal Negro B · 36 mm"] +
                             [f"Riferimento · {size:g} mm" for size in SQUARE_SIZES])
        left.addWidget(self.preset)
        self.active = profile
        self.preset.currentIndexChanged.connect(self.select_profile)
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for key,label in FIELD_LABELS.items():
            field = QLineEdit()
            field.setAccessibleName(label)
            field.setMinimumWidth(128)
            field.editingFinished.connect(self.invalidate_if_changed)
            self.fields[key] = field
            form.addRow(label,field)
        explanation = QLabel("Vettori in formato [x, y, z]. Ordine dei pezzi: pedone, cavallo, alfiere, torre, donna, re.")
        explanation.setWordWrap(True)
        form.addRow(explanation)
        self.geometry_info = QLabel()
        self.geometry_info.setWordWrap(True)
        form.addRow(self.geometry_info)
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setWidget(form_widget)
        left.addWidget(scroller)
        edit_controls = QHBoxLayout()
        for name, callback in (("Carica…",self.load),("Esporta…",self.save),("Applica alla partita",self.apply)):
            button = QPushButton(name)
            button.clicked.connect(lambda checked=False, fn=callback: self.perform(fn))
            edit_controls.addWidget(button)
        left.addLayout(edit_controls)
        splitter.addWidget(editor)

        analysis = QWidget()
        right = QVBoxLayout(analysis)
        controls = QHBoxLayout()
        self.run_button = QPushButton("Analizza 64 caselle")
        self.run_button.clicked.connect(lambda: self.perform(self.analyse))
        controls.addWidget(self.run_button)
        self.mount_button = QPushButton("Confronta le basi")
        self.mount_button.clicked.connect(lambda: self.perform(lambda: self.analyse(mounts=True)))
        controls.addWidget(self.mount_button)
        self.cancel_button = QPushButton("Annulla")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(lambda: self.cancel.set())
        controls.addWidget(self.cancel_button)
        right.addLayout(controls)
        map_layout = QGridLayout()
        self.cells = {}
        for sq in chess.SQUARES:
            name = chess.square_name(sq)
            button = QPushButton(name)
            button.setMinimumWidth(29)
            button.clicked.connect(lambda checked=False, site=name: self.inspect(site))
            self.cells[name] = button
            map_layout.addWidget(button, 7-chess.square_rank(sq), chess.square_file(sq))
        right.addLayout(map_layout)
        self.status = QLabel()
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        self.details = QTextBrowser()
        self.details.setOpenExternalLinks(False)
        self.details.setPlainText("Seleziona una casella dopo l’analisi per aprire i controlli e la traiettoria.")
        right.addWidget(self.details,1)
        actions = QHBoxLayout()
        self.path_button = QPushButton("Mostra nel simulatore")
        self.path_button.clicked.connect(self.preview)
        self.path_button.setEnabled(False)
        actions.addWidget(self.path_button)
        self.export_button = QPushButton("Esporta risultato…")
        self.export_button.clicked.connect(lambda: self.perform(self.export))
        self.export_button.setEnabled(False)
        actions.addWidget(self.export_button)
        report_button = QPushButton("Rapporto acquisto")
        report_button.clicked.connect(lambda: self.perform(self.report))
        actions.addWidget(report_button)
        right.addLayout(actions)
        splitter.addWidget(analysis)
        splitter.setSizes([415,620])
        self.selected = None
        self.set_profile(profile)

    def set_profile(self, profile: MotionProfile) -> None:
        values = asdict(profile)
        for key, field in self.fields.items():
            value = values["arm"][key[4:]] if key.startswith("arm.") else values[key]
            field.setText(value if key == "arm.name" else json.dumps(value))
            field.setCursorPosition(0)
        self.geometry_info.setText(
            f"Cornice per lato {((profile.board_mm-8*profile.square_mm)/2):.1f} mm · "
            f"Base–a1 {chess_distance(profile):.1f} mm in pianta."
        )
        self.invalidate_if_changed()

    def read(self) -> MotionProfile:
        arm = {}
        data = {"arm":arm}
        for key, field in self.fields.items():
            try:
                value = field.text().strip() if key=="arm.name" else json.loads(field.text().replace("−","-"))
            except ValueError as exc:
                raise ValueError(f"Valore non leggibile in «{FIELD_LABELS[key]}».") from exc
            if key.startswith("arm."):
                arm[key[4:]] = value
            else:
                data[key] = value
        return MotionProfile(**data)

    def invalidate_if_changed(self):
        if self.result is not None:
            try:
                if self.read() == self.result.profile:
                    return
            except ValueError:
                pass
        self.result = self.selected = None
        self.path_button.setEnabled(False)
        self.export_button.setEnabled(False)
        for button in self.cells.values():
            button.setStyleSheet(f"background:{COLORS['gray']}")
        if self.future is None:
            self.status.setText("Grigio · verifica da avviare.")

    def select_profile(self, index: int):
        if index < 3:
            chosen = (self.active, reference_profile(31.25,"A"), reference_profile(36.,"B"))[index]
        else:
            chosen = reference_profile(SQUARE_SIZES[index-3])
        self.set_profile(chosen)

    def perform(self, callback):
        try:
            callback()
        except (ValueError, OSError, RuntimeError) as exc:
            self.status.setText(str(exc))

    def apply(self):
        chosen = self.read()
        self.apply_profile(chosen)
        self.active = chosen
        self.status.setText("Profilo applicato al banco simulato.")

    def load(self):
        path,_ = QFileDialog.getOpenFileName(self, "Apri profilo hardware", "", "JSON (*.json)")
        if path:
            self.set_profile(MotionProfile.load(path))

    def save(self):
        profile = self.read()
        path,_ = QFileDialog.getSaveFileName(self, "Esporta profilo hardware", "banco.json", "JSON (*.json)")
        if path:
            profile.save(path)

    def analyse(self, *, mounts: bool = False):
        if self.future is not None:
            return
        profile = self.read()
        self.cancel.clear()
        self.progress = 0,0
        self.run_button.setEnabled(False)
        self.mount_button.setEnabled(False)
        self.cancel_button.setEnabled(True)

        def run():
            ranked = rank_mounts(profile,self.cancel) if mounts else []
            chosen = ranked[0][2] if ranked else profile
            return profile, survey(chosen,cancelled=self.cancel,progress=self.record_progress), ranked

        self.future = self.executor.submit(run)
        self.poller.start()
        self.status.setText("Confronto dei montaggi…" if mounts else "Analisi in corso…")

    def record_progress(self, step: int, total: int) -> None:
        self.progress = step,total

    def poll(self):
        if self.future is None:
            return
        if not self.future.done():
            done, total = self.progress
            if total:
                self.status.setText(f"Analisi in corso · {done}/{total} siti.")
            return
        future,self.future = self.future,None
        self.poller.stop()
        self.run_button.setEnabled(True)
        self.mount_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        try:
            original, result, ranked = future.result()
            if self.cancel.is_set():
                self.status.setText("Analisi di raggiungibilità annullata.")
                return
            if self.read() != original:
                self.status.setText("I parametri sono stati modificati durante l’analisi. Esegui una nuova verifica.")
                return
            self.set_profile(result.profile)
        except (ValueError,RuntimeError,OSError) as exc:
            self.status.setText(str(exc))
            return
        self.result = result
        self.selected = None
        self.export_button.setEnabled(True)
        for cell in result.cells:
            self.cells[cell.site].setStyleSheet(f"background:{COLORS[cell.status]}")
            self.cells[cell.site].setToolTip(f"{LABELS[cell.status]} · {cell.static}/6 pose statiche")
        count = {key:sum(cell.status==key for cell in result.cells) for key in COLORS}
        mounts = " · Montaggio selezionato tra 6 candidati" if ranked else ""
        self.status.setText(f"{count['green']} verdi · {count['yellow']} gialle · {count['red']} rosse · "
                            f"{count['gray']} grigie{mounts}")

    def inspect(self, site: str):
        if self.result is None:
            return
        self.selected = self.result.cells[chess.parse_square(site)]
        cell = self.selected
        angles = ", ".join(f"{angle * 180/3.14159265359:.1f}°" for angle in cell.joints) if cell.joints else "assenti"
        tilt = f"{cell.tilt_deg:.1f}°" if cell.tilt_deg is not None else "—"
        margin = f"{cell.margin_deg:.1f}°" if cell.margin_deg is not None else "—"
        condition = f"{cell.conditioning:.2f}" if cell.conditioning is not None else "—"
        self.details.setPlainText(
            f"{cell.site} · {LABELS[cell.status]}\nXYZ {cell.xyz} mm\n"
            f"Pose statiche: {cell.static}/6 · Sequenza completa: {'sì' if cell.transfer else 'no'}\n"
            f"Giunti del re: {angles}\nInclinazione {tilt} · Margine articolare {margin} · Condizionamento {condition}\n"
            f"Robustezza statica ±5 mm: {'sì' if cell.robust else 'no'}\n\n" + "\n".join(cell.notes)
            + ("\n\nWaypoint XYZ (mm)\n"+"\n".join(str(tuple(round(v,1) for v in p)) for p in cell.path)
               if cell.path else ""))
        self.path_button.setEnabled(bool(cell.path))

    def preview(self):
        if self.selected is not None and self.result is not None:
            self.perform(lambda:self.show_path(self.selected.path,self.result.profile))

    def export(self):
        if self.result is None:
            return
        path,_ = QFileDialog.getSaveFileName(self, "Esporta l’analisi", "raggiungibilita.json", "JSON (*.json)")
        if path:
            write_json(Path(path),asdict(self.result))

    def report(self):
        show_report(self,"HARDWARE_COMPATIBILITY.md","Rapporto di compatibilità hardware")

    def shutdown(self):
        self.cancel.set()
        self.poller.stop()
        self.executor.shutdown(wait=False,cancel_futures=True)


def chess_distance(profile: MotionProfile) -> float:
    from math import dist
    return dist(profile.a1[:2],profile.arm_origin[:2])


def show_report(parent: QWidget, filename: str, title: str) -> None:
    for root in (Path.cwd(),Path(__file__).resolve().parents[1],Path(sys.prefix)/"share"/"robochess-ai"):
        file = root/filename
        if file.is_file():
            dialog = QDialog(parent)
            dialog.setWindowTitle(title)
            dialog.resize(900,620)
            layout = QVBoxLayout(dialog)
            document = QTextBrowser()
            document.setOpenExternalLinks(True)
            document.setMarkdown(file.read_text(encoding="utf-8"))
            layout.addWidget(document)
            close = QPushButton("Chiudi")
            close.clicked.connect(dialog.accept)
            layout.addWidget(close)
            dialog.exec()
            return
    raise ValueError("Rapporto non presente nella distribuzione.")
