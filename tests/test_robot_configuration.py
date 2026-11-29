from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
import json
import re
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import chess
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.gui import MainWindow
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


def test_loopback_web_and_qt_share_configuration(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(preferences=tmp_path / "settings.json", verify_engine=False)
    window.robot_web = RobotWebView(window, window.switch_robot_configuration)
    web = window.robot_web
    with ThreadPoolExecutor(max_workers=1) as pool:
        def fetch(request):
            def read():
                try:
                    with urlopen(request, timeout=6) as response:
                        return response.status, response.read().decode()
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
            form = urlencode({"operation":"applica", "frame":json.dumps({"height":562.5}), "token":token}).encode()
            code, page = fetch(Request(web.url,form,headers={"Origin":web.url.rstrip("/")}))
            assert code == 200 and "Profilo del telaio stampato applicato" in page
            assert window.session.sim.profile.printed_frame.height == 562.5
            form = urlencode({"operation": "struttura", "frame": "{}", "token": token}).encode()
            code, page = fetch(Request(web.url, form, headers={"Origin": web.url.rstrip("/")}))
            assert code == 200 and "rigid_joints" in page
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
            window.switch_robot_configuration("DESKTOP")
            assert "Attiva: DESKTOP" in fetch(web.url)[1]
        finally:
            window.close()
