"""Operazioni condivise dal pannello Qt e dalla vista locale."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime
import json
from math import degrees
from pathlib import Path

from .overhead import camera_visibility, printed_profile, tray_support_conflicts
from .printed_cad import CAD_DIR, export_project, layout_summary
from .printed_frame import KEY_RETAINED, Frame


def current_frame(window):
    return window.session.sim.profile.printed_frame or Frame()


def decode_frame(value):
    data = json.loads(value)
    if not isinstance(data,dict):
        raise ValueError("Il profilo stampato deve essere un oggetto JSON.")
    try:
        return Frame(**data)
    except TypeError as error:
        raise ValueError(f"Parametri della struttura non validi: {error}") from error


def structural_report(frame):
    from .printed_spaceframe import SpliceAtMountError, splice_study, study

    result = layout_summary(frame)
    result["spaceframe"] = study(frame)
    try:
        result["splice_sensitivity"] = splice_study(frame)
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
    sensitivity = json.loads(report)["splice_sensitivity"]
    title = (f"Sensibilità dei manicotti · {frame.architecture} · H {frame.height:g} mm · "
             f"scostamento X {frame.offset_x:g} mm, Y {frame.offset_y:g} mm").replace(".",",")
    if "unavailable" in sensitivity:
        rows = [sensitivity["unavailable"]]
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
    summary = "\n".join((title,*rows,"Studio numerico sperimentale. Montaggio sospeso da verificare."))
    return StructuralDisplay(summary,report)


EXPORT_FORMATS = {"genera":("stl","step","3mf"),"stl":("stl",),"step":("step",),
                  "3mf":("3mf",),"distinta":()}


def export_report(operation, frame, output=None):
    if output is None:
        output = Path(".local")/"printed-overhead"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    result = export_project(frame,output,EXPORT_FORMATS[operation])
    return f"Esportati in {output.resolve()}. Componenti stimati {result['parts']}."


def control(window, operation, frame, output=None):
    if window.session.sim.profile.configuration != "OVERHEAD":
        raise ValueError("Seleziona Overhead per configurare la struttura stampata.")
    if operation == "analizza":
        from ..session import Session

        virtual = Session(profile=printed_profile(frame))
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
        profile = printed_profile(frame)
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
    from PySide6.QtWidgets import (QComboBox,QDialog,QFileDialog,QGridLayout,QLabel,QPlainTextEdit,
                                   QPushButton,QVBoxLayout)

    dialog = QDialog(window)
    dialog.setWindowTitle("Overhead — Struttura 100% stampata in 3D")
    dialog.resize(850,660)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Parametri in millimetri · Modello sperimentale"))
    presets = QComboBox()
    presets.addItem("Profilo corrente",current_frame(window))
    presets.addItem("Riferimento · 575 mm",Frame())
    presets.addItem("Nervato sperimentale · 567,5 mm",Frame.ribbed_candidate())
    presets.addItem("Nervato con fermi · 567,5 mm",replace(Frame.ribbed_candidate(), joint=KEY_RETAINED))
    presets.addItem("Portale sperimentale · 567,5 mm",replace(Frame.ribbed_candidate(), architecture="Portale", tray_y=20.))
    presets.addItem("Reticolare sperimentale · 567,5 mm",Frame.lattice_candidate())
    presets.addItem("Nervato con vassoi rialzati · 75 mm",Frame.raised_tray_candidate())
    presets.addItem("Nervato con vassoi a due quote · 75/85 mm",Frame.stepped_tray_candidate())
    layout.addWidget(presets)
    params = QPlainTextEdit(json.dumps(asdict(presets.currentData()),ensure_ascii=False,indent=2))
    presets.currentIndexChanged.connect(
        lambda _:params.setPlainText(json.dumps(asdict(presets.currentData()),ensure_ascii=False,indent=2)))
    layout.addWidget(params,1)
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
            frame = decode_frame(params.toPlainText())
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
                message = control(window,name,frame)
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
