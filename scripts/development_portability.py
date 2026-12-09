"""Ripristino Windows e verifica delle evidenze, senza avviare campagne."""
from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.util import find_spec
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, mkdtemp
from zipfile import ZipFile

from scripts.portability_archive import build_archive, checked_path, install_new, reparse, verify_archive
from scripts.portable_windows import Downloads, matches


ROOT = Path(__file__).resolve().parents[1]
PRINTED = Path("hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports")
FINGERPRINT = PRINTED / "known_mount_compound_recovery_partial_baseline.json"
CHECKPOINTS = PRINTED / "checkpoints/known_mount_compound_recovery"
ENGINE = ".local/stockfish/stockfish/stockfish-windows-x86-64-universal.exe"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def configuration(root: Path):
    catalog = read(root / "RESOURCE_MANIFEST.json")
    portable = read(root / catalog["locked_assets"])
    archives = portable["archives"] + catalog["extra_archives"]
    packages = read(root / catalog["python_lock"])
    return catalog, portable["files"], archives, packages


def checkpoint_status(root: Path) -> tuple[int, list[str]]:
    fingerprint = read(root / FINGERPRINT)
    if len(fingerprint["files"]) != fingerprint["checkpoint_files"]:
        raise ValueError("Conteggio dei checkpoint incoerente con il riepilogo.")
    for filename, field in (("synthetic_motion_profile_58_250.json", "profile_sha256"),
                            ("fixed_joint_compound_routes.json", "source_replay_sha256")):
        if sha256((root / PRINTED / filename).read_bytes()).hexdigest() != fingerprint[field]:
            raise ValueError(f"Un input dei checkpoint ha contenuto diverso: {filename}")
    for name, digest in fingerprint["files"].items():
        if Path(name).name != name or not re.fullmatch(r"[A-Za-z0-9_-]+\.json", name):
            raise ValueError("Nome di checkpoint inatteso.")
        raw = (root / CHECKPOINTS / name).read_bytes()
        checkpoint = json.loads(raw)
        if (sha256(raw).hexdigest() != digest or checkpoint["fingerprint"] != fingerprint["fingerprint"]
                or not isinstance(checkpoint["result"], dict)):
            raise ValueError(f"Checkpoint incompatibile: {name}")
    return len(fingerprint["files"]), fingerprint["missing_checkpoints"]


def targets(root: Path) -> list[dict]:
    _, models, archives, _ = configuration(root)
    return models + [item for archive in archives for item in archive["members"]]


def verify(root: Path, backup: Path | None, smoke: bool) -> None:
    count, missing = checkpoint_status(root)
    print(f"Overhead Printed: {count} checkpoint verificati, {len(missing)} casi storici mancanti.")
    replays = read(root / PRINTED / "fixed_joint_compound_routes.json")
    structure = read(root / PRINTED.parent / "structural_analysis/unit_moment_screen.json")
    if not replays["routes"] or not structure:
        raise ValueError("Mancano i rigiocati o i risultati strutturali di riferimento.")
    print(f"Letti {len(replays['routes'])} casi di rigioco e il rapporto strutturale, senza solutori.")
    if backup is not None:
        index = verify_archive(backup)
        print(f"Backup verificato: {len(index['files'])} percorsi, commit {index['commit']}.")
    artifacts = targets(root)
    absent = [item["target"] for item in artifacts if not matches(
        checked_path(root, ".local/" + item["target"]), item)]
    print(f"Risorse esterne locali conformi: {len(artifacts) - len(absent)}/{len(artifacts)}.")
    for name in absent:
        print(f"  Da ripristinare: {name}")
    if smoke:
        run_smoke(root)
    if absent and smoke:
        raise ValueError("Il controllo completo richiede il ripristino delle risorse elencate.")


def run_smoke(root: Path) -> None:
    import chess
    import cv2
    import numpy
    import onnxruntime
    import serial
    import sounddevice
    import vosk
    from ai_edge_litert.interpreter import Interpreter
    from PySide6.QtWidgets import QApplication

    from robochess.gui import MainWindow
    from robochess.geometry import MotionProfile
    from robochess.robotics.hybrid import CONFIGURATIONS
    from robochess.teach import TeachingProfile, fingerprint

    reply = subprocess.run([str(root / ENGINE)], input="uci\nquit\n", text=True, capture_output=True,
                           timeout=15, check=True).stdout
    if "Stockfish 19" not in reply or "uciok" not in reply:
        raise ValueError("Handshake Stockfish 19 non riuscito.")
    models = root / ".local/model-evaluation"
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    classifier = onnxruntime.InferenceSession(
        str(models / "chessq-lite-v6/cq-vit-s-644-v6-seed1-onnx-int8-r1.onnx"),
        sess_options=options, providers=["CPUExecutionProvider"])
    lite = Interpreter(model_path=str(models / "chesscam-mobile/chessq-chesscam-mnv4m-320-v2-fp16.tflite"),
                       num_threads=2)
    lite.allocate_tensors()
    vosk.SetLogLevel(-1)
    voice = vosk.Model(str(root / ".local/voice/vosk-model-small-it-0.22"))
    if not classifier.get_inputs() or not lite.get_input_details() or voice is None:
        raise ValueError("Modelli locali non caricabili.")
    print("Caricati ChessQ Lite V6 in CPU, ChessCam LiteRT e Vosk italiano.")
    app = QApplication([])
    window = MainWindow(verify_engine=False)
    try:
        window.show()
        app.processEvents()
        configured = [window.simulator_configuration.itemData(i)
                      for i in range(window.simulator_configuration.count())]
        if configured != [key for key, _ in CONFIGURATIONS] or len(configured) != 4:
            raise ValueError("Configurazioni robotiche incomplete.")
        print(f"Qt, Stockfish 19 e quattro configurazioni disponibili. OpenCV {cv2.__version__}, "
              f"NumPy {numpy.__version__}, ONNX Runtime {onnxruntime.__version__}.")
        print("Importati Python-chess, PySerial, LiteRT, Vosk e sounddevice.")
        if find_spec("cadquery") is not None:
            # Le librerie native del CAD condividono nomi di DLL con Qt.
            subprocess.run([sys.executable, "-I", "-c",
                            "import cadquery,lib3mf; print('CadQuery', cadquery.__version__, 'e Lib3MF disponibili')"],
                           cwd=root, check=True, timeout=30)
        preferences = checked_path(root, ".local/restauro/settings.portabili.json")
        restored = read(preferences).get("robot_profiles", {}) if preferences.is_file() else {}
        profiles = {key: MotionProfile.from_mapping(value) for key, value in restored.items()}
        for key, profile in profiles.items():
            fixture = TeachingProfile(key, fingerprint(profile))
            TeachingProfile.parse(json.dumps(fixture.mapping()), profile)
        print(f"Profili robotici bonificati letti: {len(profiles)}. Verificato il formato Teach virtuale "
              "dei profili disponibili con bozze vuote.")
    finally:
        window.close()
        app.processEvents()


def install_member(source, root: Path, asset: dict) -> None:
    target = checked_path(root, ".local/" + asset["target"])
    if target.exists():
        source.close()
        if not matches(target, asset):
            raise ValueError(f"Risorsa già presente con contenuto diverso: {asset['target']}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with source, NamedTemporaryFile(dir=target.parent, delete=False) as copy:
            temporary = Path(copy.name)
            shutil.copyfileobj(source, copy)
        if not matches(temporary, asset):
            raise ValueError(f"SHA256 o dimensione inattesa: {asset['target']}")
        install_new(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class DevelopmentDownloads(Downloads):
    """Conserva i download verificati senza rinominare grandi archivi su Windows."""

    def get(self, asset: dict) -> Path:
        name, digest = asset["file"], asset["sha256"]
        if Path(name).name != name or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Nome o digest di un download non valido.")
        store = self.directory / digest
        candidates = [self.directory / name, *store.glob(f"*/{name}")]
        if self.asset_cache is not None:
            candidates.append(self.asset_cache / name)
            candidates.extend((self.asset_cache / digest).glob(f"*/{name}"))
        for path in candidates:
            if matches(path, asset):
                return path
        if self.offline:
            raise ValueError(f"File verificato non disponibile senza connessione: {name}")
        store.mkdir(parents=True, exist_ok=True)
        path = Path(mkdtemp(dir=store)) / name
        print(f"Scarico {name}...", flush=True)
        subprocess.run([str(self.curl), "-fsSL", "--retry", "2", "--connect-timeout", "15",
                        "--max-time", "300", "--proto", "=https", "--proto-redir", "=https",
                        "--output", str(path), asset["url"]], check=True)
        if not matches(path, asset):
            raise ValueError(f"SHA256 o dimensione inattesa per {name}.")
        return path


def resource_downloads(root: Path, asset_cache: Path | None, offline: bool) -> DevelopmentDownloads:
    directory = checked_path(root, ".local/portability-downloads")
    directory.mkdir(parents=True, exist_ok=True)
    return DevelopmentDownloads(directory, asset_cache, offline)


def restore(root: Path, backup: Path | None, asset_cache: Path | None, offline: bool, cad: bool) -> None:
    catalog, files, archives, packages = configuration(root)
    expected = catalog["python"]["version"]
    if (platform.system(), platform.machine().upper(), platform.python_version()) != ("Windows", "AMD64", expected):
        raise ValueError(f"Serve CPython {expected} Windows x64 per il manifesto verificato.")
    if not (root / "Avvia RoboChess.cmd").is_file():
        raise ValueError("Manca il launcher del repository.")
    if backup is not None:
        index = verify_archive(backup, restore_to=root)
        print(f"Ripristinati o già presenti {len(index['files'])} percorsi del backup.")
    downloads = resource_downloads(root, asset_cache, offline)
    for asset in files:
        target = checked_path(root, ".local/" + asset["target"])
        if not matches(target, asset):
            if target.exists():
                raise ValueError(f"Conservato il file esistente diverso: {asset['target']}")
            install_member(downloads.get(asset).open("rb"), root, asset)
    for asset in archives:
        pending = [member for member in asset["members"]
                   if not matches(checked_path(root, ".local/" + member["target"]), member)]
        if pending:
            with ZipFile(downloads.get(asset)) as archive:
                for member in pending:
                    install_member(archive.open(member["entry"]), root, member)

    venv = root / ".venv"
    python = venv / "Scripts/python.exe"
    if reparse(venv) or reparse(python):
        raise ValueError("Usa un ambiente virtuale interno al checkout.")
    if not python.is_file():
        if venv.exists():
            raise ValueError("La directory .venv esiste e non contiene un interprete Windows valido.")
        subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)], cwd=root, check=True)
    actual = subprocess.check_output(
        [str(python), "-I", "-c", "import platform; print(platform.python_version(), platform.machine().upper())"],
        text=True).strip()
    if actual != f"{expected} AMD64":
        raise ValueError("L’ambiente virtuale presente usa una versione o architettura diversa.")
    profiles = {"core", "dev", "vision", "vision-mobile", "voice"}
    if cad:
        profiles.add("cad")
    bootstrap = [item for item in packages if "build" in item["profiles"]]
    required = [item for item in packages if profiles.intersection(item["profiles"])]
    temporary = checked_path(root, ".local/portability-install-temp")
    temporary.mkdir(exist_ok=True)
    env = os.environ | {"TEMP": str(temporary), "TMP": str(temporary)}
    pip = [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-cache-dir"]
    install = [*pip, "install", "--no-index", "--no-deps", "--no-build-isolation"]
    for group in (bootstrap, required):
        installed = json.loads(subprocess.check_output([
            str(python), "-I", "-c",
            "import importlib.metadata as m,json,re; "
            "print(json.dumps({re.sub(r'[-_.]+','-',name).lower():d.version "
            "for d in m.distributions() if (name:=d.metadata.get('Name'))}))",
        ], cwd=root, env=env, text=True))
        archives = [str(downloads.get(item)) for item in group if installed.get(item["name"]) != item["version"]]
        if archives:
            subprocess.run([*install, *archives], cwd=root, env=env, check=True)
    # Il launcher avvia direttamente i sorgenti dalla radice del checkout.
    subprocess.run([*pip, "check"], cwd=root, env=env, check=True)
    verify(root, None, False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    setup = commands.add_parser("restore")
    setup.add_argument("--asset-cache", type=Path)
    setup.add_argument("--backup", type=Path)
    setup.add_argument("--offline", action="store_true")
    setup.add_argument("--cad", action="store_true")
    check = commands.add_parser("verify")
    check.add_argument("--backup", type=Path)
    check.add_argument("--smoke", action="store_true")
    save = commands.add_parser("backup")
    save.add_argument("destination", type=Path)
    save.add_argument("--legacy", type=Path)
    save.add_argument("--previous", type=Path)
    opts = parser.parse_args()
    try:
        if opts.action == "restore":
            restore(ROOT, opts.backup, opts.asset_cache, opts.offline, opts.cad)
        elif opts.action == "verify":
            verify(ROOT, opts.backup, opts.smoke)
        else:
            catalog, _, _, _ = configuration(ROOT)
            external = {(".local/" + asset["target"]).casefold()
                        for asset in targets(ROOT) + catalog.get("optional_verified_files", [])}
            result = build_archive(ROOT, opts.destination, external, opts.legacy, opts.previous)
            print(f"{len(result['files'])} percorsi, backup verificato sul commit {result['commit']}.")
        return 0
    except subprocess.CalledProcessError as error:
        print(f"Operazione interrotta. Il processo locale è terminato con codice {error.returncode}.", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Operazione interrotta. {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
