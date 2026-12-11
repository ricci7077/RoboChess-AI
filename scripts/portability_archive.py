"""Archivio locale deduplicato del lavoro originale e delle evidenze storiche."""
from __future__ import annotations

from collections import Counter
import gzip
from hashlib import sha1, sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


CAD = {".step", ".stp", ".stl", ".dxf", ".3mf", ".svg", ".fcstd", ".scad", ".iges", ".obj"}
DATA = {".json", ".jsonl", ".csv", ".tsv", ".npz", ".npy", ".gz", ".log", ".txt",
        ".md", ".py", ".ps1", ".toml", ".xml", ".yaml", ".yml", ".inp", ".fem", ".vtk", ".vtu", ".msh", ".frd", ".dat"}
IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
VERSIONS = {".onnx", ".tflite", ".pt", ".pth", ".safetensors"}
DECIMAL = re.compile(r"[0-9a-f]{64}\Z")
RESERVED = re.compile(r"(?i)^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)")
SECRET = re.compile(
    rb"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:lip_[\w-]{18,}|gh[pousr]_[\w]{28,}|github_pat_[\w]{25,}"
    rb"|sk-(?:proj-)?[\w-]{24,}|AKIA[A-Z0-9]{16})\b|\bBearer\s+[\w.\-]{20,}|"
    rb"""(?im:(?:password|passwd|cookie|secret|access[_-]?token|api[_-]?key)["']?[ \t]*[:=][ \t]*["'][^"'\r\n]{5,}["'])"""
)
ORIGINAL_FAMILIES = re.compile(
    r"(?i)(?:^043-|^v42-|stepped|checkpoint|campaign|survey|overhead|printed|"
    r"lateral|^fem|sleeve|structur|^tilt-|^yaw-|^joint-|^additional-deposit|"
    r"vision-eval|vision-sequence|virtual-optical|synthetic|model-evaluation|"
    r"^vision-|dataset-040|^campioni$|^dataset-sintetic|^calibr|^teach$|^profiles?$|^robotics-|"
    r"^drawing-inspection|^park(?:ing)?-|^bishop-|^king-|^board-campaign|^deposit-)"
)
EXTERNAL_DIRS = {"voice", "stockfish", "public-evaluation", "printed-vendor", "lib3mf-wheel",
                 "litert-wheels", "uv-cache", "pip-cache", "install-cache", "portability-downloads"}
ENVIRONMENT_DIRS = {"runtimes", "runtime-deps", "training-deps", "vision-deps", "printed-cad", "printed-pdf",
                    "voice-verify-deps", "portable-build", "python", "install-temp", "litert-312", "litert-313",
                    "portability-python", "portability-install-temp"}
PRUNE = {".git", ".venv", "__pycache__", "site-packages", "node_modules", ".pytest_cache"}


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args])


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def safe_relative(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (path.as_posix() != name or path.is_absolute() or len(path.parts) < 2 or path.parts[0] != ".local"
            or any(part in {"..", ".git"} or part.endswith((".", " ")) or RESERVED.match(part)
                   or any(ord(char) < 32 or char in '<>:"\\|?*' for char in part) for part in path.parts)):
        raise ValueError(f"Percorso non ammesso nell’archivio: {name!r}")
    return path


def classification(name: str, external_targets: set[str]) -> tuple[str, str]:
    path = PurePosixPath(name)
    parts = path.parts
    family = parts[1].lower() if len(parts) > 2 else ""
    filename = path.name.lower()
    suffix = path.suffix.lower()
    if (any(re.search(r"(?i)^(?:tokens?|cookies?|credentials?|passwords?|secrets?)(?:[._-]|$)", part)
            for part in parts) or any(part.lower() in {"foto", "video", "recordings", "captures", "fermi-immagine"}
                                       for part in parts)
            or filename.startswith((".env", "online-recovery", "last-optics", "partita", "settings"))
            or suffix in {".pem", ".key", ".pfx", ".p12", ".pgn", ".mp4", ".avi", ".mov", ".wav", ".mkv"}):
        return "F", "riservato o acquisizione privata da valutare separatamente"
    if family == "archive":
        # Archivio partite 0.4.8: partite, profili e backup personali, mai inclusi in pacchetti condivisi.
        return "F", "archivio personale delle partite e relativi backup"
    if family in {"archive-dev", "archive-demo", "archive-bench"}:
        return "E", "archivio sintetico di prova, rigenerabile"
    if (name.casefold() in external_targets or family in EXTERNAL_DIRS
            or filename.startswith(("voice-vosk-", "cpython-", "stockfish-")) or suffix == ".whl"):
        return "C", "sorgente esterna o cache di download"
    if family in ENVIRONMENT_DIRS:
        return "D", "ambiente installabile"
    if (any(part in PRUNE for part in parts) or family.startswith(("pytest", "backup-", "baseline", "dist", "ui-",
            "online04", "voice045", "coach-preview", "quality-", "simplified-", "camera-menu-regression",
            "portability-clean", "portability-test"))
            or suffix in {".pyc", ".pyo", ".lock", ".tmp", ".bak", ".dll", ".exe"}):
        return "E", "prova, pacchetto, copia di sicurezza o file rigenerabile"
    if family == "history" and len(parts) >= 4:
        return classification(PurePosixPath(".local", *parts[3:]).as_posix(), external_targets)
    original = ORIGINAL_FAMILIES.search(family or filename)
    if suffix in CAD and original:
        return "B", "CAD o tavola originale"
    if suffix in VERSIONS and family == "model-evaluation":
        return "B", "pesi locali da conservare finché la ricostruzione esatta non è verificata"
    if suffix in IMAGES and original and re.search(r"synthetic|dataset-040|campioni|drawing-inspection", family):
        return "B", "immagine di una serie sintetica o di un elaborato tecnico"
    if suffix in DATA and original:
        return "B", "dato, sorgente o risultato originale"
    return "F", "provenienza o valore da verificare prima di archiviare"


def verify_archive(path: Path, restore_to: Path | None = None, verify_commit: bool = True) -> dict:
    with ZipFile(path) as archive:
        entries = archive.namelist()
        if len(entries) != len(set(entries)):
            raise ValueError("L’archivio contiene voci ripetute.")
        index = json.loads(archive.read("manifest.json"))
        if index.get("schema") != 1 or not re.fullmatch(r"[a-f0-9]{40,64}", index["commit"]):
            raise ValueError("Manifesto non riconosciuto.")
        targets = set()
        objects = {}
        for row in index["files"]:
            name, digest, size = row["path"], row["sha256"], row["bytes"]
            safe_relative(name)
            if name.casefold() in targets or not DECIMAL.fullmatch(digest) or type(size) is not int or size < 0:
                raise ValueError("Il manifesto contiene una destinazione o un hash non valido.")
            targets.add(name.casefold())
            if objects.setdefault(digest, size) != size:
                raise ValueError("Dimensione incoerente nel manifesto.")
        if set(entries) != {"manifest.json", *(f"objects/{digest}" for digest in objects)}:
            raise ValueError("Le voci dell’archivio non corrispondono al manifesto.")
        for digest, size in objects.items():
            member = f"objects/{digest}"
            if archive.getinfo(member).file_size != size:
                raise ValueError(f"Dimensione errata per {member}.")
            with archive.open(member) as source:
                checksum = sha256()
                for block in iter(lambda: source.read(1 << 20), b""):
                    checksum.update(block)
            if checksum.hexdigest() != digest:
                raise ValueError(f"SHA256 errato per {member}.")
        if restore_to is not None:
            if verify_commit and subprocess.run(
                ["git", "-C", str(restore_to), "merge-base", "--is-ancestor", index["commit"], "HEAD"]
            ).returncode:
                raise ValueError("Usa il commit del manifesto o un suo discendente.")
            paths = []
            for row in index["files"]:
                target = checked_path(restore_to, row["path"])
                if target.exists():
                    if not target.is_file() or file_hash(target) != row["sha256"]:
                        raise ValueError(f"File esistente diverso: {row['path']}")
                else:
                    paths.append((row, target))
            for row, target in paths:
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = None
                try:
                    with NamedTemporaryFile(dir=target.parent, delete=False) as copy:
                        temporary = Path(copy.name)
                        with archive.open("objects/" + row["sha256"]) as content:
                            for block in iter(lambda: content.read(1 << 20), b""):
                                copy.write(block)
                    install_new(temporary, target)
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)
        return index


def checked_path(root: Path, name: str) -> Path:
    target = root.joinpath(*safe_relative(name).parts)
    for candidate in (target, *target.parents):
        if candidate == root:
            break
        if reparse(candidate):
            raise ValueError(f"Collegamento non ammesso nel ripristino: {name}")
    return target


def reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def install_new(temporary: Path, target: Path) -> None:
    if os.name == "nt":
        # Su Windows rename fallisce se il nome di destinazione esiste già.
        temporary.rename(target)
    else:
        os.link(temporary, target)


def file_hash(path: Path) -> str:
    from hashlib import file_digest

    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def inventory(root: Path):
    for base, directories, files in os.walk(root / ".local"):
        folder = Path(base)
        for name in list(directories):
            path = folder / name
            rel = path.relative_to(root).as_posix()
            if (name in PRUNE or reparse(path) or len(path.relative_to(root).parts) == 2
                    and classification(rel + "/indice", set())[0] in {"C", "D", "E"}):
                directories.remove(name)
                yield rel + "/", None
        for name in files:
            path = folder / name
            if not reparse(path):
                yield path.relative_to(root).as_posix(), path


def build_archive(root: Path, destination: Path, external_targets: set[str], legacy: Path | None = None,
                  previous: Path | None = None) -> dict:
    for path in (destination, destination.with_suffix(".sha256"), destination.with_suffix(".inventory.json")):
        if path.exists():
            raise FileExistsError(path.name)
    versioned = {file_hash(root / name) for name in git(root, "ls-files", "-z").decode("utf-8").split("\0")
                 if name and (root / name).is_file() and not reparse(root / name)}
    object_format = git(root, "rev-parse", "--show-object-format").decode().strip()
    git_digest = sha1 if object_format == "sha1" else sha256
    reachable = {row.split(b" ", 1)[0].decode("ascii") for row in git(root, "rev-list", "--objects", "HEAD").splitlines()}
    manifest = {"schema": 1, "commit": git(root, "rev-parse", "HEAD").decode().strip(), "files": []}
    seen_paths = {}
    seen_objects = set()
    counts = Counter()
    audit = []
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
        scratch = Path(temporary.name)
    try:
        with ZipFile(scratch, "w", ZIP_DEFLATED, compresslevel=3) as archive:
            def keep(name, data, reason, source):
                counts["candidati B"] += 1
                scan = data
                if data.startswith(b"\x1f\x8b") and name.lower().endswith(".gz"):
                    try:
                        with gzip.GzipFile(fileobj=BytesIO(data)) as decoded:
                            scan = decoded.read((128 << 20) + 1)
                    except (OSError, EOFError):
                        scan = None
                if scan is None or len(scan) > (128 << 20) or SECRET.search(scan):
                    counts["F"] += 1
                    audit.append(("F", source, name, "possibile segreto, revisione locale"))
                    return
                digest = sha256(data).hexdigest()
                git_object = git_digest(f"blob {len(data)}\0".encode() + data).hexdigest()
                if digest in versioned or git_object in reachable:
                    counts["A"] += 1
                    reason = f"contenuto identico nel blob Git {git_object}" if git_object in reachable else "contenuto identico nel checkout Git"
                    audit.append(("A", source, name, reason))
                    return
                safe_relative(name)
                if name.casefold() in seen_paths:
                    if seen_paths[name.casefold()] == digest:
                        counts["E"] += 1
                        return
                    historical = f".local/history/{source}/{name.removeprefix('.local/')}"
                    name = historical
                    index = 1
                    while name.casefold() in seen_paths:
                        if seen_paths[name.casefold()] == digest:
                            counts["E"] += 1
                            return
                        name = f"{historical}.{index}"
                        index += 1
                seen_paths[name.casefold()] = digest
                if digest not in seen_objects:
                    archive.writestr("objects/" + digest, data)
                    seen_objects.add(digest)
                manifest["files"].append({"path": name, "sha256": digest, "bytes": len(data),
                                          "reason": reason, "source": source})
                counts["B"] += 1

            def examine(name, source, read):
                if name.endswith("/"):
                    code, reason = classification(name + "indice", external_targets)
                else:
                    code, reason = classification(name, external_targets)
                if code == "B" and read is not None:
                    try:
                        safe_relative(name)
                    except ValueError:
                        audit.append(("F", source, name, "percorso incompatibile con Windows"))
                        counts["F"] += 1
                    else:
                        keep(name, read(), reason, source)
                else:
                    counts[code] += 1
                    if code == "F":
                        audit.append((code, source, name, reason))

            for name, file in inventory(root):
                examine(name, "corrente", file.read_bytes if file is not None else None)
            if previous is not None:
                with ZipFile(previous) as old:
                    name = "restauro/settings.portabili.json"
                    if name in old.namelist():
                        keep(".local/restauro/settings.portabili.json", old.read(name),
                             "quattro profili e preferenze bonificate del backup precedente", "backup-precedente")
            if legacy is not None:
                with ZipFile(legacy) as old:
                    for member in old.infolist():
                        if not member.is_dir() and member.filename.startswith(".local/"):
                            examine(member.filename, "migrazione", lambda entry=member: old.read(entry))
            manifest["counts"] = dict(counts)
            archive.writestr("manifest.json", json_bytes(manifest))
        verify_archive(scratch)
        install_new(scratch, destination)
    finally:
        scratch.unlink(missing_ok=True)
    destination.with_suffix(".sha256").write_text(f"{file_hash(destination)}  {destination.name}\n", encoding="utf-8")
    destination.with_suffix(".inventory.json").write_bytes(json_bytes({"counts": counts, "review": audit}))
    return manifest
