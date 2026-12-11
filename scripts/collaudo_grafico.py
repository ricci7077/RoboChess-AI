"""Collaudo grafico: schermate di pagine e finestre con controlli automatici.

Ogni scala (`QT_SCALE_FACTOR`) gira in un processo separato con Qt offscreen e i
caratteri di Windows, senza mostrare finestre sullo schermo. Per ogni dimensione
della finestra si visitano le pagine con partite e fotogrammi sintetici; i temi si
provano a 1366 × 768. Schermate e rilievi vanno in `.local/collaudo/grafica/`.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SIZES = ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440), (0, 0))
SCALES = ("1", "1.25", "1.5", "2")


def child(scale: str, output: Path, themes: bool, quick: bool):
    sys.path.insert(0, str(ROOT / "tests"))
    sys.path.insert(0, str(ROOT))
    import chess
    from PySide6.QtWidgets import QApplication

    from collaudo_grafica_support import board_findings, english_findings, layout_findings
    from collaudo_support import application, build_window, guarded
    from robochess.design import THEMES
    from robochess.game import Game
    from robochess.session import Session
    from robochess.views import BOARD_THEMES
    from scripts.capture_desktop_ui import show_sample
    from test_online import account, open_game

    app = application()
    app.setStyle("Fusion")
    screen = app.primaryScreen()
    report = {"scale": scale, "screen": [screen.geometry().width(), screen.geometry().height(),
                                         screen.devicePixelRatio()], "screens": [], "dialogs": [], "board": []}
    sizes = ((1280, 720), (1366, 768), (0, 0)) if quick else SIZES
    for theme in (BOARD_THEMES if themes else ("Legno",)):
        report["board"] += [str(finding) for finding in board_findings(theme)]
    folder = output / f"scala-{scale}"
    folder.mkdir(parents=True, exist_ok=True)
    (ROOT / ".local").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="collaudo-grafico-", dir=ROOT / ".local") as scratch, guarded() as guard:
        window, transport = build_window(Path(scratch))
        local = chess.Board()
        for move in ("e4", "e5", "Nf3", "Nc6", "Bb5", "a6"):
            local.push_san(move)
        window.replace(Session(Game(local, settings={"clock": 600}), digital=True))
        account(window.online.controller, transport)
        window.replace(Session())
        show_sample(window)
        window.replace(Session(Game(local.copy(), settings={"clock": 600})))

        def shoot(name, page, size_label):
            window.tabs.setCurrentWidget(page)
            QApplication.processEvents()
            # Le letture dell'archivio arrivano in modo asincrono: si attende che il suo thread abbia finito e che
            # i risultati e il ricalcolo dell'impaginazione siano stati elaborati, così si misura lo stato stabile.
            window.archive.service.submit(lambda store: None).result(10)
            for _ in range(8):
                QApplication.sendPostedEvents()
                QApplication.processEvents()
            picture = window.grab()
            path = folder / size_label / f"{name}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            picture.save(str(path))
            findings = [str(f) for f in layout_findings(window)] + [str(f) for f in english_findings(window)]
            report["screens"].append({"size": size_label, "page": name, "file": str(path.relative_to(output)),
                                      "pixels": [picture.width(), picture.height()], "findings": findings})

        def pages():
            names = []
            for index in range(window.tabs.count()):
                page = window.tabs.widget(index)
                if window.tabs.isTabEnabled(index):
                    names.append((f"{index:02d}-{window.tabs.tabText(index)}", page))
            return names

        for width, height in sizes:
            if width:
                ratio = window.devicePixelRatio()
                for _ in range(2):
                    window.resize(round(width / ratio), round(height / ratio))
                    QApplication.processEvents()
                label = f"{width}x{height}"
            else:
                window.resize(window.minimumSize())
                QApplication.processEvents()
                label = f"minima-{window.width()}x{window.height()}"
            for name, page in pages():
                shoot(name, page, label)
            # Partita locale: the three views, Concentrazione and the compact menu with the 3D preview.
            for mode in ("expanded", "classic"):
                window.set_play_view(mode)
                QApplication.processEvents()
                shoot(f"partita-vista-{mode}", window.play_page, label)
            window.set_play_view("robot")
            window.tabs.setCurrentWidget(window.play_page)
            window.toggle_focus_mode()
            QApplication.processEvents()
            shoot("partita-concentrazione", window.play_page, label)
            window.toggle_focus_mode()
            window.toggle_sidebar()
            QApplication.processEvents()
            shoot("partita-menu-compresso", window.play_page, label)
            window.toggle_sidebar()
            open_game(window.online.controller, transport, "c2c4 e7e5 g1f3", black=True) \
                if not window.online.controller.game else None
            shoot("online-partita", window.online, label)
            window.tabs.setCurrentWidget(window.online)
            window.online.match_details.setCurrentWidget(window.online.bench_tab)
            QApplication.processEvents()
            shoot("online-banco-3d", window.online, label)
            window.online.match_details.setCurrentIndex(1)

        if themes:
            window.resize(1366, 768)
            QApplication.processEvents()
            for theme in THEMES:
                window.appearance.setCurrentText(theme)
                for name, page in pages():
                    shoot(name, page, f"tema-{theme.replace(' · ', '-').replace(' ', '-')}")
                window.set_play_view("expanded")
                shoot("partita-vista-expanded", window.play_page, f"tema-{theme.replace(' · ', '-').replace(' ', '-')}")
                window.set_play_view("robot")
            window.appearance.setCurrentIndex(0)

        def capture_dialog(dialog):
            dialog.show()
            QApplication.processEvents()
            title = dialog.windowTitle() or type(dialog).__name__
            path = folder / "finestre" / f"{len(report['dialogs']):02d}-{title.replace('/', '-')[:40]}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            dialog.grab().save(str(path))
            report["dialogs"].append({"title": title, "file": str(path.relative_to(output)),
                                      "size": [dialog.width(), dialog.height()],
                                      "findings": [str(f) for f in layout_findings(dialog)]
                                      + [str(f) for f in english_findings(dialog)]})

        guard.on_dialog = capture_dialog
        window.open_help()
        window.action(window.calibrate)
        window.action(window.show_robot_comparison)
        window.action(window.show_test_report)
        window.optics.run(window.optics.configure_source)
        window.optics.run(window.optics.configure_virtual)
        window.action(window.show_printed_frame)
        window.action(window.show_hybrid_frame)
        guard.on_dialog = None
        for opener, attribute in ((window.open_teach, "teach_dialog"),
                                  (window.open_guided_calibration, "guided_dialog"),
                                  (window.open_robot_diagnostics, "diagnostics_dialog")):
            opener()
            capture_dialog(getattr(window, attribute))
            getattr(window, attribute).close()
        window.close()
        QApplication.processEvents()
        report["problems"] = guard.problems()
    (folder / "rilievi.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "collaudo" / "grafica")
    parser.add_argument("--scales", nargs="*", default=list(SCALES))
    parser.add_argument("--quick", action="store_true", help="Solo 1280 × 720, 1366 × 768 e dimensione minima.")
    parser.add_argument("--child", help=argparse.SUPPRESS)
    parser.add_argument("--themes", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        child(args.child, args.output, args.themes, args.quick)
        return
    args.output.mkdir(parents=True, exist_ok=True)
    # Schermo virtuale da 2560 × 1440 a 96 DPI; il percorso è relativo perché ':' separa le opzioni Qt.
    screen = args.output / "schermo-offscreen.json"
    screen.write_text(json.dumps({"screens": [{"name": "collaudo", "x": 0, "y": 0, "width": 2560, "height": 1440,
                                               "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}), encoding="utf-8")
    relative = os.path.relpath(screen, ROOT).replace("\\", "/")
    summary = {}
    for scale in args.scales:
        environment = dict(os.environ, QT_QPA_PLATFORM=f"offscreen:configfile={relative}", QT_SCALE_FACTOR=scale,
                           QT_QPA_FONTDIR=os.environ.get("QT_QPA_FONTDIR", r"C:\Windows\Fonts"))
        command = [sys.executable, "-m", "scripts.collaudo_grafico", "--child", scale, "--output", str(args.output)]
        if scale == "1" and not args.quick:
            command.append("--themes")
        if args.quick:
            command.append("--quick")
        completed = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
        report_path = args.output / f"scala-{scale}" / "rilievi.json"
        if completed.returncode != 0 or not report_path.is_file():
            summary[scale] = {"esito": f"uscita {completed.returncode}", "errore": completed.stderr[-2000:]}
            continue
        report = json.loads(report_path.read_text(encoding="utf-8"))
        kinds = Counter(f.split(" · ")[0] for item in report["screens"] + report["dialogs"] for f in item["findings"])
        summary[scale] = {"schermo": report["screen"], "schermate": len(report["screens"]),
                          "finestre": len(report["dialogs"]), "rilievi": dict(kinds), "scacchiera": report["board"],
                          "problemi": report["problems"], "uscita": completed.returncode}
    (args.output / "riepilogo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
