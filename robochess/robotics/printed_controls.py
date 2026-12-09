"""Operazioni condivise dal pannello Qt e dalla vista locale."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime
import json
from math import degrees
from pathlib import Path

from .overhead import camera_visibility, printed_profile, tray_support_conflicts
from .printed_cad import CAD_DIR, export_project, layout_summary
from .printed_frame import KEY_RETAINED, KEY_STANDARD, MATERIAL_DENSITY, PRINTERS, PRINTED_PRESET, Frame
from .printed_mount import MountCorrection


@dataclass(frozen=True)
class PrintedSettings:
    frame: Frame
    correction: MountCorrection | None = None

    def values(self):
        return {**asdict(self.frame), **asdict(self.correction or MountCorrection())}

    def to_json(self):
        data = asdict(self.frame)
        if self.correction is not None:
            data["mount_correction"] = asdict(self.correction)
        return json.dumps(data, ensure_ascii=False, indent=2)


def current_settings(window):
    profile = window.session.sim.profile
    return PrintedSettings(profile.printed_frame or Frame(), profile.mount_correction)


@dataclass(frozen=True)
class FrameField:
    key: str
    label: str
    choices: tuple[tuple[str,str], ...] = ()

    def suggestion(self, values):
        value = values[self.key]
        if value is None:
            return "Preset stampante"
        if self.key == "supported_materials":
            return ", ".join(value) or "Elenco vuoto"
        if self.choices:
            token = str(value).lower() if isinstance(value,bool) else str(value)
            return dict(self.choices)[token]
        return f"{value:g}".replace(".",",")


def named_choices(values):
    return tuple((value,value) for value in values)


MOUNT_FIELDS = (
    FrameField("tilt_deg", "Inclinazione della base (°)"),
    FrameField("axis_azimuth_deg", "Direzione dell’asse da +X verso +Y (°)"),
    FrameField("height_offset_mm", "Correzione verticale della base (mm)"),
    FrameField("grip_lift_mm", "Rialzo di presa sperimentale (mm)"),
)
MOUNT_KEYS = {field.key for field in MOUNT_FIELDS}
PRINTER_OVERRIDE_KEYS = {"printer_x", "printer_y", "printer_z", "max_nozzle_c", "actual_enclosure", "supported_materials"}
FRAME_FIELD_GROUPS = (
    ("Telaio", (
        FrameField("architecture","Montanti e architettura",(
            (PRINTED_PRESET,"Quattro montanti"),("Portale","Portale · due montanti"),
            ("Reticolare","Reticolare · quattro montanti"),
        )),
        FrameField("ribbed","Profilo dei moduli e della traversa",(("false","Scatolato"),("true","Nervato"))),
        FrameField("joint","Giunzione",named_choices((KEY_STANDARD,KEY_RETAINED))),
        FrameField("height","Altezza dal piano di gioco (mm)"),
        FrameField("width","Larghezza (mm)"),
        FrameField("depth","Profondità (mm)"),
        FrameField("segment","Lunghezza massima del modulo (mm)"),
        FrameField("section","Lato della sezione (mm)"),
        FrameField("wall","Spessore della parete (mm)"),
    )),
    ("Posizioni", (
        FrameField("offset_x","Robot X rispetto al centro (mm)"),
        FrameField("offset_y","Robot Y rispetto al centro (mm)"),
        FrameField("arm_yaw_deg","Imbardata del robot (°)"),
        FrameField("camera_x","Webcam X (mm)"),
        FrameField("camera_y","Webcam Y (mm)"),
        FrameField("camera_z","Webcam Z (mm)"),
        FrameField("tray_distance","Distanza dei depositi dal bordo (mm)"),
        FrameField("tray_y","Posizione Y dei depositi (mm)"),
        FrameField("tray_z","Quota dei depositi (mm)"),
    )),
    ("Base virtuale", MOUNT_FIELDS),
    ("Stampa", (
        FrameField("printer","Stampante",named_choices(PRINTERS)),
        FrameField("material","Materiale",named_choices(MATERIAL_DENSITY)),
        FrameField("nozzle","Diametro dell’ugello (mm)"),
        FrameField("bed_margin","Margine sul piatto (mm)"),
        FrameField("printer_x","Volume utile X (mm)"),
        FrameField("printer_y","Volume utile Y (mm)"),
        FrameField("printer_z","Volume utile Z (mm)"),
        FrameField("max_nozzle_c","Limite temperatura dell’ugello (°C)"),
        FrameField("actual_enclosure","Camera di stampa",(
            ("auto","Ripristina preset"),("aperta","Aperta"),("chiusa","Chiusa"),("riscaldata","Riscaldata"),
        )),
        FrameField("supported_materials","Materiali dichiarati, separati da virgola"),
    )),
)
FRAME_FIELDS = {field.key:field for _,fields in FRAME_FIELD_GROUPS for field in fields}


def decode_settings(value, overrides=None):
    data = json.loads(value)
    if not isinstance(data,dict):
        raise ValueError("Il profilo stampato deve essere un oggetto JSON.")
    mount = data.pop("mount_correction", None)
    if mount is not None and not isinstance(mount, dict):
        raise ValueError("La correzione della base deve essere un oggetto JSON.")
    mount = mount or {}
    for key,raw in (overrides or {}).items():
        field = FRAME_FIELDS[key]
        token = raw.strip()
        if not token:
            continue
        if key in PRINTER_OVERRIDE_KEYS and token.lower() == "auto":
            data[key] = None
            continue
        if key == "supported_materials":
            data[key] = tuple(item.strip().upper() for item in token.split(","))
            continue
        if field.choices:
            if token not in dict(field.choices):
                raise ValueError(f"Opzione non valida per {field.label}.")
            data[key] = (token=="true") if key=="ribbed" else token
        else:
            try:
                target = mount if key in MOUNT_KEYS else data
                target[key] = float(token.replace(",","."))
            except ValueError as error:
                raise ValueError(f"Inserisci un numero per {field.label}.") from error
    try:
        correction = MountCorrection(**mount)
        return PrintedSettings(Frame(**data), correction if correction != MountCorrection() else None)
    except TypeError as error:
        raise ValueError(f"Parametri della struttura non validi: {error}") from error


def structural_report(frame):
    from .printed_spaceframe import SpliceAtMountError, splice_study, study

    result = layout_summary(frame)
    result["spaceframe"] = study(frame,member_actions=True)
    try:
        result["splice_sensitivity"] = splice_study(frame,member_actions=True)
    except SpliceAtMountError as error:
        result["splice_sensitivity"] = {"unavailable":str(error)}
    return json.dumps(result,ensure_ascii=False,indent=2)


@dataclass(frozen=True)
class StructuralDisplay:
    summary: str
    data: str

    def __str__(self):
        return f"{self.summary}\n\nDati del rapporto (JSON)\n{self.data}"


def structural_display(frame):
    report = structural_report(frame)
    data = json.loads(report)
    sensitivity = data["splice_sensitivity"]
    title = (f"Sensibilità dei manicotti · {frame.architecture} · H {frame.height:g} mm · "
             f"scostamento X {frame.offset_x:g} mm, Y {frame.offset_y:g} mm").replace(".",",")
    if "unavailable" in sensitivity:
        rows = [sensitivity["unavailable"]]
        architecture = next(item for item in data["spaceframe"]["architectures"]
                            if item["architecture"]==frame.architecture)
        action_service = architecture["samples"][-1]
        action_label = "rotazioni continue"
    else:
        reference = f"{sensitivity['reference_nmm_rad']/1e6:.2f}".replace(".",",")
        rows = [f"{len(sensitivity['splice_centers_mm'])} giunzioni CAD · Riferimento ipotetico {reference} MN·mm/rad."]
        for scenario in sensitivity["scenarios"]:
            sample = scenario["samples"][-1]
            service = sample["service"]
            stiffness = scenario["stiffness_ratio"]
            label = "Rotazioni continue" if stiffness is None else f"{stiffness:g} × rigidezza di riferimento"
            frequency = service["modal"][0]["frequencies_hz"][0]
            twist = degrees(sample["unit_torsion"]["mount_rotation_rad"][2])
            rows.append((f"{label} · freccia {abs(service['mount_delta_mm'][2]):.3f} mm · "
                         f"primo modo {frequency:.2f} Hz · rotazione Z {twist:.5f}° per 1 N·m").replace(".",","))
        nominal = next(item for item in sensitivity["scenarios"] if item["stiffness_ratio"]==1.)
        action_service = nominal["samples"][-1]["service"]
        action_label = "manicotti alla rigidezza di riferimento"
    families = {"posts":"montanti","crossbeams":"traverse","braces":"controventi"}
    family, peak = max(action_service["member_action_peaks"].items(),key=lambda item:item[1]["bending_nmm"]["value"])
    bending = peak["bending_nmm"]
    coordinates = " · ".join(f"{axis} {value:.1f}".replace(".",",") for axis,value in zip("XYZ",bending["end_mm"]))
    value = f"{bending['value']/1000.:.3f}".replace(".",",")
    rows.append(f"Flessione nominale massima in servizio · {value} N·m · {families[family]} · {coordinates} mm ({action_label})")
    summary = "\n".join((title,*rows,"Studio numerico sperimentale. Montaggio sospeso da verificare."))
    return StructuralDisplay(summary,report)


EXPORT_FORMATS = {"genera":("stl","step","3mf"),"stl":("stl",),"step":("step",),
                  "3mf":("3mf",),"distinta":()}


def export_report(operation, frame, output=None):
    if output is None:
        output = Path(".local")/"printed-overhead"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    result = export_project(frame,output,EXPORT_FORMATS[operation])
    return f"Esportati in {output.resolve()}. Componenti stimati {result['parts']}."


def control(window, operation, settings, output=None):
    if window.session.sim.profile.configuration != "OVERHEAD":
        raise ValueError("Seleziona Overhead per configurare la struttura stampata.")
    frame = settings.frame
    if operation == "analizza":
        from ..session import Session

        virtual = Session(profile=replace(printed_profile(frame), mount_correction=settings.correction))
        visibility = camera_visibility(virtual.sim.profile,virtual.arm_pose,frame.camera)
        summary = layout_summary(frame)
        clashes = tray_support_conflicts(virtual.sim.profile)
        return (f"Ingombro {summary['dimensions_mm']} mm. Parcheggio libero. "
                f"Piastre dei vassoi a contatto con il telaio {len(clashes)}/6. "
                f"Centri agli angoli visibili {sum(visibility.values())}/4. {summary['status']}.")
    if operation == "struttura":
        return str(structural_display(frame))
    if operation in ("applica","altezza","raggiungibilita","collisioni"):
        if window.hardware.future is not None or window.calibrating_robot or window.physical or window.autonomy:
            raise ValueError("Termina l'analisi, la calibrazione o la partita assistita prima di applicare.")
        profile = replace(printed_profile(frame), mount_correction=settings.correction)
        window.apply_profile(profile)
        if operation != "applica":
            window.hardware.analyse(mounts=operation=="altezza")
            return "Analisi avviata."
        clashes = tray_support_conflicts(profile)
        message = "Profilo del telaio stampato applicato al simulatore."
        if clashes:
            message += f" Interferenze fra telaio e {len(clashes)} piastre. Verifica tray_y e tray_distance."
        return message
    if operation in EXPORT_FORMATS:
        return export_report(operation,frame,output)
    if operation == "apri":
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        folder = CAD_DIR if CAD_DIR.exists() else Path(".local")/"printed-overhead"
        folder.mkdir(parents=True,exist_ok=True)
        path = folder.resolve()
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            raise RuntimeError(f"Apertura della cartella non riuscita. Percorso {path}.")
        return str(path)
    raise ValueError("Operazione non riconosciuta.")


OPERATIONS = {
    "analizza":"Analizza configurazione", "applica":"Applica al simulatore",
    "altezza":"Ottimizza altezza", "raggiungibilita":"Verifica raggiungibilità",
    "collisioni":"Verifica collisioni", "struttura":"Analizza struttura",
    "genera":"Genera CAD", "stl":"Esporta STL","step":"Esporta STEP",
    "3mf":"Esporta 3MF","distinta":"Genera distinta dei componenti","apri":"Apri cartella del progetto",
}


def show_panel(window):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (QComboBox,QDialog,QFileDialog,QFormLayout,QGridLayout,QLabel,QLineEdit,
                                   QPlainTextEdit,QPushButton,QTabWidget,QVBoxLayout,QWidget)

    dialog = QDialog(window)
    dialog.setWindowTitle("Overhead — Struttura 100% stampata in 3D")
    dialog.resize(850,660)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("I campi vuoti usano il profilo selezionato. Modello sperimentale."))
    presets = QComboBox()
    presets.addItem("Profilo corrente",current_settings(window))
    presets.addItem("Riferimento · 575 mm",Frame())
    presets.addItem("Nervato sperimentale · 567,5 mm",Frame.ribbed_candidate())
    presets.addItem("Nervato con fermi · 567,5 mm",replace(Frame.ribbed_candidate(), joint=KEY_RETAINED))
    presets.addItem("Portale sperimentale · 567,5 mm",replace(Frame.ribbed_candidate(), architecture="Portale", tray_y=20.))
    presets.addItem("Reticolare sperimentale · 567,5 mm",Frame.lattice_candidate())
    presets.addItem("Nervato con vassoi rialzati · 75 mm",Frame.raised_tray_candidate())
    presets.addItem("Nervato con vassoi a due quote · 75/85 mm",Frame.stepped_tray_candidate())
    layout.addWidget(presets)
    tabs = QTabWidget()
    layout.addWidget(tabs,1)
    inputs = {}
    for title,fields in FRAME_FIELD_GROUPS:
        tab = QWidget()
        form = QFormLayout(tab)
        for field in fields:
            if field.choices:
                editor = QComboBox()
                editor.addItem("Dal profilo", "")
                for token,label in field.choices:
                    editor.addItem(label,token)
            else:
                editor = QLineEdit()
            editor.setObjectName(field.key)
            form.addRow(field.label,editor)
            inputs[field.key] = editor
        tabs.addTab(tab,title)
    params = QPlainTextEdit()
    tabs.addTab(params,"Profilo JSON")

    def refresh_hints():
        try:
            values = decode_settings(params.toPlainText()).values()
        except ValueError:
            return
        for key,editor in inputs.items():
            suggestion = FRAME_FIELDS[key].suggestion(values)
            if isinstance(editor,QComboBox):
                editor.setItemText(0,f"Dal profilo · {suggestion}")
            else:
                editor.setPlaceholderText(suggestion)

    def select_preset():
        for editor in inputs.values():
            if isinstance(editor,QComboBox):
                editor.setCurrentIndex(0)
            else:
                editor.clear()
        selected = presets.currentData()
        settings = PrintedSettings(selected) if isinstance(selected, Frame) else selected
        params.setPlainText(settings.to_json())

    params.textChanged.connect(refresh_hints)
    presets.currentIndexChanged.connect(select_preset)
    select_preset()
    buttons = QGridLayout()
    layout.addLayout(buttons)
    result = QPlainTextEdit()
    result.setReadOnly(True)
    result.setMinimumHeight(140)
    layout.addWidget(result,1)

    job = None
    timer = QTimer(dialog)
    timer.setInterval(50)

    def update_status():
        nonlocal job
        if job is None or not job.done():
            return
        timer.stop()
        try:
            message = job.result()
        except (ValueError,OSError,RuntimeError) as error:
            message = str(error)
        job = None
        result.setPlainText(str(message))

    timer.timeout.connect(update_status)

    def invoke(name):
        nonlocal job
        if job is not None:
            return
        try:
            overrides = {key:editor.currentData() if isinstance(editor,QComboBox) else editor.text()
                         for key,editor in inputs.items()}
            settings = decode_settings(params.toPlainText(),overrides)
            frame = settings.frame
            if name=="struttura" or name in EXPORT_FORMATS:
                if window.session.sim.profile.configuration!="OVERHEAD":
                    raise ValueError("Seleziona Overhead per configurare la struttura stampata.")
                if name=="struttura":
                    job = window.executor.submit(structural_display,frame)
                    message = "Analisi strutturale in corso."
                else:
                    target = QFileDialog.getExistingDirectory(dialog,"Cartella per il progetto stampato")
                    if not target:
                        return
                    job = window.executor.submit(export_report,name,frame,Path(target))
                    message = "Esportazione in corso."
                timer.start()
            else:
                message = control(window,name,settings)
        except (ValueError,OSError,RuntimeError) as error:
            message = str(error)
        result.setPlainText(message)

    for i,(action,label) in enumerate(OPERATIONS.items()):
        button = QPushButton(label)
        button.clicked.connect(lambda _,name=action:invoke(name))
        buttons.addWidget(button,i//3,i%3)
    dialog.exec()
    timer.stop()
    if job is not None:
        job.cancel()
    dialog.deleteLater()
