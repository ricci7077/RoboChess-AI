from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from gzip import decompress
from html import unescape
import os
import json
import re
from threading import Event
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.gui import MainWindow
from robochess.reachability import LayoutRank, Survey, layout_candidates
from robochess.robotics.web import RobotWebView


def test_independent_profiles_persist_and_protect_switch(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = tmp_path / "settings.json"
    window = MainWindow(preferences=settings, verify_engine=False)
    try:
        desktop = window.session.sim.profile
        window.switch_robot_configuration("OVERHEAD")
        p = replace(window.session.sim.profile, arm_origin=(250., 250., 610.))
        window.apply_profile(p)
        assert window.hardware.read() == p
        with pytest.raises(ValueError, match="selettore"):
            window.apply_profile(desktop)
        window.calibrating_robot = True
        with pytest.raises(ValueError, match="calibrazione"):
            window.switch_robot_configuration("DESKTOP")
        window.calibrating_robot = False
        window.switch_robot_configuration("DESKTOP")
        assert window.session.sim.profile == desktop
        window.session.human_color = None
        window.session.start_robot(chess.Move.from_uci("e2e4"))
        with pytest.raises(ValueError, match="movimento"):
            window.switch_robot_configuration("OVERHEAD")
        window.session.stop()
        window.session.recover()
        window.switch_robot_configuration("OVERHEAD")
    finally:
        window.close()
    reopened = MainWindow(preferences=settings, verify_engine=False)
    try:
        assert reopened.hardware.read() == p
        assert reopened.robot_configuration.currentData() == "OVERHEAD"
    finally:
        reopened.close()


@pytest.mark.parametrize(("button_name","pending"),[
    ("Analizza struttura","Analisi strutturale in corso."),
    ("Esporta STL","Esportazione in corso."),
])
def test_printed_desktop_reports_work_while_the_dialog_is_live(tmp_path,monkeypatch,button_name,pending):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog,QFileDialog,QPlainTextEdit,QPushButton
    from robochess.robotics import printed_controls

    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path/"settings.json",verify_engine=False)
    window.switch_robot_configuration("OVERHEAD")
    release = Event()
    states = []
    exports = []

    structural_display = printed_controls.structural_display

    def structure(frame):
        if not release.wait(5):
            raise RuntimeError("Il pannello non ha elaborato gli eventi.")
        return structural_display(frame)

    def export(frame,output,formats):
        if not release.wait(5):
            raise RuntimeError("Il pannello non ha elaborato gli eventi.")
        exports.append((output,formats))
        return {"parts":1}

    monkeypatch.setattr(printed_controls,"structural_display",structure)
    monkeypatch.setattr(printed_controls,"export_project",export)
    monkeypatch.setattr(QFileDialog,"getExistingDirectory",lambda *args:str(tmp_path))

    def exercise():
        dialog = window.findChild(QDialog)
        button = next(b for b in dialog.findChildren(QPushButton) if b.text()==button_name)
        result = next(e for e in dialog.findChildren(QPlainTextEdit) if e.isReadOnly())
        button.click()
        states.append(result.toPlainText())
        deadline = monotonic()+25

        def collect():
            message = result.toPlainText()
            if message!=pending or monotonic()>=deadline:
                states.append(message)
                dialog.accept()
            else:
                QTimer.singleShot(50,collect)

        QTimer.singleShot(0,release.set)
        QTimer.singleShot(50,collect)

    try:
        QTimer.singleShot(0,exercise)
        window.show_printed_frame()
        assert states[0]==pending
        if button_name=="Analizza struttura":
            summary, data = states[1].split("Dati del rapporto (JSON)\n",1)
            assert "Sensibilità dei manicotti" in summary and "0,1 ×" in summary
            assert "primo modo" in summary and "rotazione Z" in summary
            assert "Flessione nominale massima in servizio" in summary
            report = json.loads(data)
            assert len(report["splice_sensitivity"]["scenarios"]) == 4
            actions = report["splice_sensitivity"]["scenarios"][2]["samples"][-1]["service"]["member_action_peaks"]
            assert actions["crossbeams"]["bending_nmm"]["value"] > 0.
            assert report["spaceframe"]["rigid_joints"]
        else:
            assert "Componenti stimati 1." in states[1]
            assert exports==[(tmp_path,("stl",))]
    finally:
        release.set()
        window.close()


def test_overhead_desktop_named_fields_apply_one_validated_profile(tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox,QDialog,QLineEdit,QPlainTextEdit,QPushButton,QTabWidget

    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path/"settings.json",verify_engine=False)
    window.switch_robot_configuration("OVERHEAD")
    states = []

    def fill_dialog():
        dialog = window.findChild(QDialog)
        tabs = dialog.findChild(QTabWidget)
        states.append(tuple(tabs.tabText(i) for i in range(tabs.count())))
        json_editor = next(e for e in dialog.findChildren(QPlainTextEdit) if not e.isReadOnly())
        json_editor.setPlainText('{"height":560,"board_thickness":22}')
        height = tabs.findChild(QLineEdit,"height")
        states.append(height.placeholderText())
        height.setText("562,5")
        tabs.findChild(QLineEdit,"offset_x").setText("-5,25")
        tabs.findChild(QLineEdit,"offset_y").setText("0,25")
        tabs.findChild(QLineEdit,"arm_yaw_deg").setText("-0,25")
        tabs.findChild(QLineEdit,"tilt_deg").setText("0,1")
        tabs.findChild(QLineEdit,"axis_azimuth_deg").setText("45")
        tabs.findChild(QLineEdit,"height_offset_mm").setText("-0,5")
        tabs.findChild(QLineEdit,"grip_lift_mm").setText("0,5")
        tabs.findChild(QLineEdit,"camera_y").setText("-310")
        tabs.findChild(QLineEdit,"tray_distance").setText("42")
        printer = tabs.findChild(QComboBox,"printer")
        printer.setCurrentIndex(printer.findData("Creality K2"))
        tabs.findChild(QLineEdit,"printer_z").setText("245")
        tabs.findChild(QLineEdit,"max_nozzle_c").setText("285")
        tabs.findChild(QLineEdit,"supported_materials").setText("petg, asa")
        enclosure = tabs.findChild(QComboBox,"actual_enclosure")
        enclosure.setCurrentIndex(enclosure.findData("chiusa"))
        button = next(b for b in dialog.findChildren(QPushButton) if b.text()=="Applica al simulatore")
        button.click()
        states.append(next(e.toPlainText() for e in dialog.findChildren(QPlainTextEdit) if e.isReadOnly()))
        dialog.accept()

    try:
        QTimer.singleShot(0,fill_dialog)
        window.show_printed_frame()
        assert states[:2] == [("Telaio","Posizioni","Base virtuale","Stampa","Profilo JSON"),"560"]
        assert "Profilo del telaio stampato applicato" in states[-1]
        simulation = window.session.sim.profile
        frame = simulation.printed_frame
        assert (frame.height,frame.camera_y,frame.tray_distance,frame.printer) == (562.5,-310,42,"Creality K2")
        assert simulation.arm_origin[:2] == (244.75,250.25)
        assert simulation.arm_yaw_deg == frame.arm_yaw_deg == -.25
        assert simulation.board_thickness_mm == 22
        assert simulation.mount_correction is not None
        assert (simulation.mount_correction.tilt_deg, simulation.mount_correction.axis_azimuth_deg,
                simulation.mount_correction.height_offset_mm, simulation.mount_correction.grip_lift_mm) == (.1, 45., -.5, .5)
        assert window.hardware.read().mount_correction == simulation.mount_correction
        assert frame.printer_settings.volume == (260, 260, 245.)
        assert frame.printer_settings.temperature_limit == 285.
        assert frame.printer_settings.enclosure == "chiusa"
        assert frame.printer_settings.materials == ("PETG", "ASA")
    finally:
        window.close()


def test_loopback_web_and_qt_share_configuration(tmp_path,monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    web = window.robot_web
    with ThreadPoolExecutor(max_workers=1) as pool:
        def fetch(request):
            def read():
                try:
                    with urlopen(request, timeout=6) as response:
                        payload = response.read()
                        if response.headers.get("Content-Encoding")=="gzip":
                            payload = decompress(payload)
                        return response.status, payload.decode()
                except HTTPError as error:
                    return error.code, error.read().decode()
            future = pool.submit(read)
            until = monotonic() + 7
            while not future.done() and monotonic() < until:
                app.processEvents()
                sleep(.005)
            return future.result(timeout=1)

        try:
            code, page = fetch(web.url)
            assert code == 200 and "Attiva: DESKTOP" in page
            token = re.search(r'name="token" value="([^"]+)"', page)[1]
            body = urlencode({"mode":"OVERHEAD", "token":token}).encode()
            assert fetch(Request(web.url, body, headers={"Origin":"https://example.invalid"}))[0] == 403
            code, page = fetch(Request(web.url, body, headers={"Origin":web.url.rstrip("/")}))
            assert code == 200 and "Attiva: OVERHEAD" in page
            assert window.robot_configuration.currentData() == "OVERHEAD"
            assert "Struttura 100% stampata" in page
            assert 'name="offset_x"' in page and 'name="arm_yaw_deg"' in page and "Profilo JSON" in page
            assert "Base virtuale" in page and 'name="grip_lift_mm"' in page and 'name="supported_materials"' in page
            form = urlencode({"operation":"applica","frame":'{"height":560,"fit":0.33}',
                              "height":"562,5","offset_x":"0,25","offset_y":"-0,25",
                              "arm_yaw_deg":"0,25","tilt_deg":"0,1","axis_azimuth_deg":"45",
                              "height_offset_mm":"-0,5","grip_lift_mm":"0,5","printer_z":"240",
                              "actual_enclosure":"aperta","supported_materials":"PETG","token":token}).encode()
            code, page = fetch(Request(web.url,form,headers={"Origin":web.url.rstrip("/")}))
            assert code == 200 and "Profilo del telaio stampato applicato" in page
            frame = window.session.sim.profile.printed_frame
            assert (frame.height,frame.fit) == (562.5,.33)
            assert window.session.sim.profile.arm_yaw_deg == frame.arm_yaw_deg == .25
            assert window.session.sim.profile.arm_origin[:2] == (250.25,249.75)
            applied = window.session.sim.profile.mount_correction
            assert (applied.tilt_deg, applied.axis_azimuth_deg, applied.height_offset_mm, applied.grip_lift_mm) == (
                .1, 45., -.5, .5
            )
            assert window.hardware.read().mount_correction == applied
            assert frame.printer_settings.volume == (350, 350, 240.)
            assert frame.printer_settings.enclosure == "aperta"
            assert frame.printer_settings.materials == ("PETG",)
            assert 'placeholder="0,5"' in page
            calibration = window.session.sim.profile.mount_correction
            invalid_lift = urlencode({"operation":"applica","frame":"{}","grip_lift_mm":"2,1","token":token}).encode()
            code, _ = fetch(Request(web.url,invalid_lift,headers={"Origin":web.url.rstrip("/")}))
            assert code == 409 and window.session.sim.profile.mount_correction == calibration
            invalid = urlencode({"operation":"applica","frame":"{}","height":"480",
                                 "offset_x":"31","token":token}).encode()
            code, _ = fetch(Request(web.url,invalid,headers={"Origin":web.url.rstrip("/")}))
            assert code == 409 and window.session.sim.profile.printed_frame == frame
            from robochess.robotics.printed_controls import structural_display

            release_analysis = Event()

            def gated_report(frame):
                if not release_analysis.wait(12):
                    raise RuntimeError("Il server locale non risponde durante l'analisi.")
                return structural_display(frame)

            monkeypatch.setattr("robochess.robotics.web.structural_display",gated_report)
            form = urlencode({"operation":"struttura","frame":"{}","offset_x":"5,0",
                              "offset_y":"-5","token":token}).encode()
            try:
                code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
                assert code == 200 and "Analisi strutturale in corso" in page
                code, page = fetch(web.url)
                assert code == 200 and "Analisi strutturale in corso" in page
            finally:
                release_analysis.set()
            until = monotonic() + 30
            while "Scarica dati del rapporto" not in page and monotonic() < until:
                sleep(.05)
                code, page = fetch(web.url)
                assert code == 200
            assert "Sensibilità dei manicotti" in page and "0,1 ×" in page
            assert "Flessione nominale massima in servizio" in page
            draft = json.loads(unescape(re.search(r'<textarea[^>]+>(.*?)</textarea>',page,re.S)[1]))
            assert (draft["offset_x"],draft["offset_y"]) == (5,-5)
            assert window.session.sim.profile.printed_frame == frame
            path = re.search(r'href="(/\?rapporto=[^"]+)">Scarica dati del rapporto',page)[1]
            report_request = Request(web.url.rstrip("/")+path,headers={"Accept-Encoding":"gzip"})
            code, payload = fetch(report_request)
            assert code == 200
            report = json.loads(payload)
            assert len(report["splice_sensitivity"]["scenarios"]) == 4
            assert report["splice_sensitivity"]["mount_offset_xy_mm"] == [5,-5]
            service = report["splice_sensitivity"]["scenarios"][0]["samples"][-1]["service"]
            assert service["mount_load_point_mm"][:2] == [255,245]
            assert service["member_action_peaks"]["posts"]["bending_nmm"]["value"] > 0.
            assert report["spaceframe"]["rigid_joints"] and report["spaceframe"]["unit_moment_scenario"]
            assert fetch(web.url+"?rapporto=errato")[0] == 404
            form = urlencode({"operation":"struttura","frame":'{"segment":300,"width":740}',
                              "token":token}).encode()
            code, page = fetch(Request(web.url,form,headers={"Origin":web.url.rstrip("/")}))
            assert code == 200 and "Analisi strutturale in corso" in page
            until = monotonic()+30
            while "staffa centrale coincide" not in page and monotonic()<until:
                sleep(.05)
                code,page = fetch(web.url)
                assert code == 200
            assert "staffa centrale coincide" in page
            assert "Flessione nominale massima in servizio" in page and "(rotazioni continue)" in page
            code, payload = fetch(report_request)
            assert code==200 and json.loads(payload)["spaceframe"]["rigid_joints"]
            form = urlencode({"operation": "applica", "frame": "{}", "architecture": "Portale",
                              "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and window.session.sim.profile.printed_frame.architecture == "Portale"
            assert "Interferenze fra telaio e 6 piastre" in page
            form = urlencode({"operation": "analizza", "frame": '{"tray_y":20}',
                              "architecture": "Portale", "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and "a contatto con il telaio 0/6" in page
            form = urlencode({"operation": "applica", "frame": '{"tray_y":20}', "architecture": "Portale",
                              "joint": "Chiavetta con fermo", "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and window.session.sim.profile.printed_frame.joint == "Chiavetta con fermo"
            form = urlencode({"operation": "applica", "frame": "{}", "architecture": "Reticolare",
                              "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and window.session.sim.profile.printed_frame.architecture == "Reticolare"
            mixed = {"tray_z":75,"outer_tray_z":85,"tray_distance":20,"tray_y":172}
            form = urlencode({"operation": "applica", "frame": json.dumps(mixed),
                              "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200
            profile = window.session.sim.profile
            assert profile.printed_frame.outer_tray_z == 85.
            assert tuple(profile.site_xyz(site)[2] for site in ("C0","C5","C10")) == (75.,75.,85.)

            finish_analysis = Event()

            def survey(frame_profile,**kwargs):
                assert finish_analysis.wait(6)
                return Survey(frame_profile,(),(),())

            optimized = next(candidate for candidate in layout_candidates(profile)
                             if candidate.printed_frame.height == 567.5)
            monkeypatch.setattr("robochess.hardware_panel.survey",survey)
            monkeypatch.setattr("robochess.hardware_panel.optimize_layout",
                                lambda *_: [LayoutRank(optimized,0,0,0,0.,0.,(768.,728.))])
            form = urlencode({"operation": "altezza", "frame": json.dumps(mixed),
                              "token": token}).encode()
            try:
                code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
                assert code == 200 and "Confronto dei montaggi" in page
                future = window.hardware.future
            finally:
                finish_analysis.set()
            future.result(timeout=2)
            window.hardware.poll()
            code, page = fetch(web.url)
            assert code == 200 and "altezza del telaio 567.5 mm" in page
            assert "Sequenze complete su 0/0 caselle" in page
            assert window.session.sim.profile.printed_frame.height == 575.
            proposed = unescape(re.search(r'<textarea[^>]+>(.*?)</textarea>',page,re.S)[1])
            form = urlencode({"operation": "applica", "frame": proposed, "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and window.session.sim.profile.printed_frame.height == 567.5
            window.switch_robot_configuration("DESKTOP")
            page = fetch(web.url)[1]
            assert "Attiva: DESKTOP" in page
            assert "Sensibilità dei manicotti" not in page
            assert fetch(report_request)[0] == 404
        finally:
            window.close()
