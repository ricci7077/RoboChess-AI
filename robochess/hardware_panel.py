"""Editor di banco, analisi in background e mappa interattiva."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
import sys
from threading import Event

import chess
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QGridLayout,
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
    QTextBrowser, QVBoxLayout, QWidget,
)

from .game import write_json
from .geometry import MotionProfile, Point
from .reachability import PIECES, SQUARE_SIZES, Survey, bench_dimensions, optimize_layout, reference_profile, survey

FIELD_LABELS = {
    "arm_origin": "Origine base XYZ (mm)", "arm_yaw_deg": "Orientamento base (°)",
    "a1": "Centro a1 XYZ (mm)", "yaw_deg": "Orientamento scacchiera (°)",
    "board_mm": "Lato tavola (mm)", "square_mm": "Casella (mm)",
    "board_thickness_mm": "Spessore tavola (mm)", "table_z": "Piano di lavoro Z (mm)",
    "file_rise_mm": "Inclinazione per colonna (mm)", "rank_rise_mm": "Inclinazione per riga (mm)",
    "heights": "Altezze dei sei tipi (mm)", "radii": "Raggi delle basi (mm)",
    "piece_masses_g": "Masse misurate dei sei tipi (g)",
    "grip_heights": "Quote di presa (mm)", "low": "Limiti XYZ minimi (mm)",
    "high": "Limiti XYZ massimi (mm)", "safe_z": "Altezza sicura Z (mm)",
    "speed_mm_s": "Limite velocità (mm/s)", "acceleration_mm_s2": "Limite accelerazione (mm/s²)",
    "clearance_mm": "Margine di collisione (mm)", "tool_radius_mm": "Raggio utensile (mm)",
    "capture_origin": "Origine deposito 1 XYZ (mm)", "second_tray_origin": "Origine deposito 2 XYZ (mm)",
    "tray_pitch_mm": "Passo dei vassoi (mm)", "tray_yaw_deg": "Orientamento vassoi (°)",
    "tray_columns": "Colonne per vassoio", "first_tray_capacity": "Posti del deposito 1",
    "second_tray_capacity": "Posti del deposito 2",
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


def map_style(status: str) -> str:
    return f"background:{COLORS[status]};color:#f1f5f9;padding:4px 6px"


class NumberField(QWidget):
    """Editori numerici, compresi vettori e coppie di limiti, senza JSON esposto."""
    def __init__(self,key,template,edited):
        super().__init__()
        self.key = key
        self.template = (0.,)*6 if key == "piece_masses_g" else template
        self.parts = []
        form = QGridLayout(self)
        form.setContentsMargins(0,0,0,0)
        if key == "arm.name":
            self.model = QComboBox()
            self.model.addItems(["RoArm-M3-S","Personalizzato"])
            self.model.currentIndexChanged.connect(edited)
            form.addWidget(self.model,0,0)
            return
        self.optional = QCheckBox("Attivo") if template is None or key == "piece_masses_g" else None
        if self.optional is not None:
            form.addWidget(self.optional,0,0)
            self.optional.toggled.connect(edited)
        template = self.template
        nested = isinstance(template,(tuple,list)) and isinstance(template[0],(tuple,list))
        self.groups = [len(pair) for pair in template] if nested else None
        values = [x for pair in template for x in pair] if nested else (
            list(template) if isinstance(template,(tuple,list)) else [template])
        for index,value in enumerate(values):
            if key in ("tray_columns","first_tray_capacity","second_tray_capacity"):
                field = QSpinBox()
                field.setRange(1 if key=="tray_columns" else 0,15 if key=="tray_columns" else 30)
            else:
                field = QDoubleSpinBox()
                field.setDecimals(4 if key=="arm.limits" else 2)
                field.setRange(-100000,100000)
                field.setSingleStep(.05 if key=="arm.limits" else 1.)
                if key == "piece_masses_g":
                    field.setMinimum(0)
                    field.setSpecialValueText("Da misurare")
            axis = "XYZ"[index] if len(values) == 3 else ""
            field.setAccessibleName(FIELD_LABELS[key]+f" {axis or index+1}")
            if len(values) > 1:
                field.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
                field.setMinimumWidth(83)
            field.editingFinished.connect(edited)
            self.parts.append(field)
            if nested:
                if index%2 == 0:
                    form.addWidget(QLabel(("Base","Spalla","Gomito","Polso","Rotazione","Pinza")[index//2]),
                                   index//2,0)
                form.addWidget(field,index//2,1+index%2)
            else:
                if len(values) == 6:
                    row = index//3*2 + (1 if self.optional is not None else 0)
                    form.addWidget(QLabel(PIECES[index].capitalize()),row,index%3)
                    form.addWidget(field,row+1,index%3)
                elif axis:
                    form.addWidget(QLabel(axis),0,index)
                    form.addWidget(field,1,index)
                else:
                    form.addWidget(field,0,index+bool(self.optional))
            if self.optional is not None:
                self.optional.toggled.connect(field.setEnabled)

    def set(self,value):
        if self.key == "arm.name":
            self.model.setCurrentText(value)
            return
        if self.optional is not None:
            self.optional.setChecked(value is not None)
            for field in self.parts:
                field.setEnabled(value is not None)
        values = [x for pair in value for x in pair] if self.groups else (
            value if isinstance(value,(tuple,list)) else [0.]*len(self.parts) if value is None else [value])
        for field,entry in zip(self.parts,values):
            field.setValue(entry)
        self.original = value

    def read(self):
        if self.key == "arm.name":
            return self.model.currentText()
        if self.optional is not None and not self.optional.isChecked():
            return None
        # Conserva quote ROS e valori importati a piena precisione finché non sono editati.
        values = [field.value() for field in self.parts]
        original = [x for pair in self.original for x in pair] if self.groups else (
            list(self.original) if isinstance(self.original,(list,tuple)) else [self.original])
        for index,(field,number) in enumerate(zip(self.parts,original)):
            if number is not None and (isinstance(field,QSpinBox) or round(number,field.decimals())==values[index]):
                if isinstance(field,QDoubleSpinBox) or values[index]==number:
                    values[index] = number
        if self.groups:
            return tuple(tuple(values[i:i+2]) for i in range(0,len(values),2))
        return tuple(values) if isinstance(self.template,(tuple,list)) else values[0]


class HardwarePanel(QWidget):
    def __init__(self, profile: MotionProfile, apply_profile: Callable[[MotionProfile],None],
                 show_path: Callable[[tuple[Point,...],MotionProfile],None],
                 occupancy: Callable[[],dict] = dict):
        super().__init__()
        self.apply_profile = apply_profile
        self.show_path = show_path
        self.occupancy = occupancy
        self.fields: dict[str,NumberField] = {}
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
        self.editor_profile = profile
        self.preset.currentIndexChanged.connect(self.select_profile)
        form_widget = QWidget()
        form_widget.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        form = QVBoxLayout(form_widget)
        defaults = asdict(profile)
        for key,label in FIELD_LABELS.items():
            template = defaults["arm"][key[4:]] if key.startswith("arm.") else defaults[key]
            if key == "table_z":
                template = None
            field = NumberField(key,template,self.invalidate_if_changed)
            self.fields[key] = field
            heading = QLabel(label)
            heading.setWordWrap(True)
            form.addWidget(heading)
            form.addWidget(field)
        explanation = QLabel("Le coordinate sono nell'ordine X, Y, Z. I due depositi condividono fino a 30 posti.")
        explanation.setWordWrap(True)
        form.addWidget(explanation)
        self.geometry_info = QLabel()
        self.geometry_info.setWordWrap(True)
        form.addWidget(self.geometry_info)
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
        self.mount_button = QPushButton("Ottimizza postazione")
        self.mount_button.clicked.connect(lambda: self.perform(lambda: self.analyse(mounts=True)))
        controls.addWidget(self.mount_button)
        self.cancel_button = QPushButton("Annulla")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(lambda: self.cancel.set())
        controls.addWidget(self.cancel_button)
        right.addLayout(controls)
        self.map_choice = QComboBox()
        self.map_choice.addItems(["Mappa delle 64 caselle","Mappa dei depositi"])
        right.addWidget(self.map_choice)
        self.maps = QStackedWidget()
        right.addWidget(self.maps)
        board_map = QWidget()
        map_layout = QGridLayout(board_map)
        self.cells = {}
        for sq in chess.SQUARES:
            name = chess.square_name(sq)
            button = QPushButton(name)
            button.setMinimumWidth(29)
            button.clicked.connect(lambda checked=False, site=name: self.inspect(site))
            self.cells[name] = button
            map_layout.addWidget(button, 7-chess.square_rank(sq), chess.square_file(sq))
        self.maps.addWidget(board_map)
        tray_map = QWidget()
        layout_tray = QGridLayout(tray_map)
        self.tray_cells = {}
        for index in range(30):
            name = f"C{index}"
            control = QPushButton(name)
            control.clicked.connect(lambda checked=False,site=name:self.inspect(site))
            self.tray_cells[name] = control
            layout_tray.addWidget(control,index//6,index%6)
        self.maps.addWidget(tray_map)
        self.map_choice.currentIndexChanged.connect(self.maps.setCurrentIndex)
        self.status = QLabel()
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        self.details = QTextBrowser()
        self.details.setOpenExternalLinks(False)
        self.details.setPlainText("Seleziona una casella dopo l’analisi per aprire i controlli e la traiettoria.")
        right.addWidget(self.details,1)
        self.comparison = QTextBrowser()
        self.comparison.setMaximumHeight(112)
        self.comparison.setVisible(False)
        right.addWidget(self.comparison)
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
        was_hybrid = self.editor_profile.hybrid_frame is not None
        self.editor_profile = profile
        values = asdict(profile)
        for key, field in self.fields.items():
            value = values["arm"][key[4:]] if key.startswith("arm.") else values[key]
            field.set(value)
        width,depth = bench_dimensions(profile)
        self.geometry_info.setText(
            f"Cornice per lato {((profile.board_mm-8*profile.square_mm)/2):.1f} mm · "
            f"Base–a1 {chess_distance(profile):.1f} mm · Ingombro {width:.0f} × {depth:.0f} mm."
        )
        if self.future is None:
            self.run_button.setEnabled(profile.hybrid_frame is None)
            self.mount_button.setEnabled(profile.hybrid_frame is None)
        self.invalidate_if_changed()
        if profile.hybrid_frame is not None:
            self.status.setText("Overhead Hybrid · controlli mirati nel rapporto P01.")
            self.details.setPlainText("Apri Configurazione e documenti per impostare la geometria e consultare le prove nominali.")
        elif was_hybrid and self.result is None:
            self.details.setPlainText("Seleziona una casella dopo l’analisi per aprire i controlli e la traiettoria.")

    def read(self) -> MotionProfile:
        arm = {}
        data = {"arm":arm, "configuration":self.editor_profile.configuration,
                "parking_xy":self.editor_profile.parking_xy,
                "support_width_mm":self.editor_profile.support_width_mm,
                "printed_frame":self.editor_profile.printed_frame,
                "hybrid_frame":self.editor_profile.hybrid_frame,
                "mount_correction":self.editor_profile.mount_correction}
        for key, field in self.fields.items():
            value = field.read()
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
        self.comparison.hide()
        for button in self.cells.values():
            button.setStyleSheet(map_style("gray"))
        if self.future is None:
            self.status.setText("Grigio · verifica da avviare.")
        self.refresh_deposits()

    def select_profile(self, index: int):
        if self.active.is_overhead:
            if index == 0:
                self.set_profile(self.active)
            return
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
            profile = MotionProfile.load(path)
            if profile.configuration != self.active.configuration:
                raise ValueError("Il file appartiene a una diversa configurazione robotica.")
            self.set_profile(profile)

    def save(self):
        profile = self.read()
        path,_ = QFileDialog.getSaveFileName(self, "Esporta profilo hardware", "banco.json", "JSON (*.json)")
        if path:
            profile.save(path)

    def analyse(self, *, mounts: bool = False):
        if self.future is not None or self.active.hybrid_frame is not None:
            return
        profile = self.read()
        self.cancel.clear()
        self.progress = 0,0
        self.run_button.setEnabled(False)
        self.mount_button.setEnabled(False)
        self.cancel_button.setEnabled(True)

        def run():
            initial = survey(profile,cancelled=self.cancel,progress=self.record_progress)
            ranked = optimize_layout(profile,self.cancel) if mounts else []
            chosen = ranked[0].profile if ranked else profile
            optimized = initial if chosen == profile else survey(chosen,cancelled=self.cancel,
                                                                  progress=self.record_progress)
            return profile,optimized,ranked,initial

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
            original,candidate,ranked,initial = future.result()
            if self.cancel.is_set():
                self.status.setText("Analisi di raggiungibilità annullata.")
                return
            if self.read() != original:
                self.status.setText("I parametri sono stati modificati durante l’analisi. Esegui una nuova verifica.")
                return
            def evidence(survey_result):
                return (sum(c.transfer for c in survey_result.cells),
                        sum(c.transfer and c.recoverable for c in survey_result.deposits),
                        sum(c.static==6 for c in survey_result.cells))
            result = candidate if evidence(candidate) >= evidence(initial) else initial
            self.set_profile(result.profile)
        except (ValueError,RuntimeError,OSError) as exc:
            self.status.setText(str(exc))
            return
        self.result = result
        self.selected = None
        self.export_button.setEnabled(True)
        for cell in result.cells:
            self.cells[cell.site].setStyleSheet(map_style(cell.status))
            self.cells[cell.site].setToolTip(f"{LABELS[cell.status]} · {cell.static}/6 pose statiche")
        count = {key:sum(cell.status==key for cell in result.cells) for key in COLORS}
        mounts = f" · {len(ranked)} montaggi valutati" if ranked else ""
        self.status.setText(f"{count['green']} verdi · {count['yellow']} gialle · {count['red']} rosse · "
                            f"{count['gray']} grigie{mounts}")
        self.refresh_deposits()
        if ranked:
            def text_for(label,result,color):
                board = sum(c.transfer for c in result.cells)
                depots = sum(c.transfer and c.recoverable for c in result.deposits)
                width,depth = bench_dimensions(result.profile)
                return (f"<p>{label} · {board}/64 caselle · {depots}/{len(result.deposits)} depositi · "
                        f"{width:.0f} × {depth:.0f} mm<br><span style='color:{color}'>"
                        + ("━" * (board//2) or "—") + "</span></p>")
            shown = "Variante" if result is not candidate else "Dopo"
            summary = "<p>Le prove integrali favoriscono il profilo iniziale.</p>" if result is not candidate else ""
            self.comparison.setHtml(text_for("Prima",initial,"#8696af")
                                    + text_for(shown,candidate,"#78c5ae") + summary)
            self.comparison.show()

    def refresh_deposits(self):
        stock = self.occupancy()
        results = {cell.site:cell for cell in self.result.deposits} if self.result else {}
        slots = self.active.deposit_sites
        # Il vassoio analizzato può appartenere a un profilo diverso da quello attivo.
        if self.result:
            slots = self.result.profile.deposit_sites
            if self.result.profile != self.active:
                stock = {}
        for site,button in self.tray_cells.items():
            button.setEnabled(site in slots)
            cell = results.get(site)
            piece = stock.get(site)
            state = f"Occupato · {piece.unicode_symbol()}" if piece else "Libero"
            button.setText(f"{site} {piece.unicode_symbol() if piece else '·'}")
            button.setStyleSheet(map_style(cell.status if cell else "gray"))
            button.setToolTip(state+(f" · {LABELS[cell.status]}" if cell else " · verifica da avviare"))

    def inspect(self, site: str):
        if self.result is None:
            return
        self.selected = (self.result.cells[chess.parse_square(site)] if site in chess.SQUARE_NAMES else
                         next((c for c in self.result.deposits if c.site==site),None))
        cell = self.selected
        if cell is None:
            return
        angles = ", ".join(f"{angle * 180/3.14159265359:.1f}°" for angle in cell.joints) if cell.joints else "assenti"
        tilt = f"{cell.tilt_deg:.1f}°" if cell.tilt_deg is not None else "—"
        margin = f"{cell.margin_deg:.1f}°" if cell.margin_deg is not None else "—"
        condition = f"{cell.conditioning:.2f}" if cell.conditioning is not None else "—"
        self.details.setPlainText(
            f"{cell.site} · {LABELS[cell.status]}\nXYZ {cell.xyz} mm\n"
            f"Pose statiche: {cell.static}/6 · Sequenza completa: {'sì' if cell.transfer else 'no'}\n"
            f"Giunti del re: {angles}\nInclinazione {tilt} · Margine articolare {margin} · Condizionamento {condition}\n"
            f"Robustezza statica ±5 mm: {'sì' if cell.robust else 'no'}\n\n" + "\n".join(cell.notes)
            + "".join(f"\n{label} · deposito {'sì' if put else 'no'} · recupero {'sì' if take else 'no'}"
                      for label,put,take in cell.deposit_checks)
            + f"\nSequenze recuperate dalla ricerca alternativa: {cell.rerouted}"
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
        filename = ("hardware/overhead/hybrid/VERIFICHE_MECCANICHE.md" if self.active.hybrid_frame is not None
                    else "docs/overhead/OVERHEAD_HARDWARE_COMPATIBILITY.md" if self.active.is_overhead
                    else "docs/robotica/HARDWARE_COMPATIBILITY.md")
        show_report(self,filename,"Rapporto di compatibilità hardware")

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
            document.document().setBaseUrl(QUrl.fromLocalFile(str(file)))
            document.setMarkdown(file.read_text(encoding="utf-8"))
            layout.addWidget(document)
            close = QPushButton("Chiudi")
            close.clicked.connect(dialog.accept)
            layout.addWidget(close)
            dialog.exec()
            dialog.deleteLater()
            return
    raise ValueError("Rapporto non presente nella distribuzione.")
