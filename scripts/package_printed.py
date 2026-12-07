"""Pack the Overhead CAD variants with reports and regenerators."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


REPOSITORY = Path(__file__).resolve().parents[1]
CAD = Path("hardware/overhead/full_3d_printed")


def deliver(output: Path) -> int:
    paths = [path for path in (REPOSITORY / CAD).rglob("*") if path.is_file() and path.name != ".gitattributes"]
    paths.extend((REPOSITORY / "docs/overhead").glob("*.md"))
    scripts = ("printed_overhead.py", "check_printed_exports.py", "compare_printed_frames.py",
               "printed_joint_coupon.py", "printed_joint_measurements.py", "printed_camera_coupon.py", "printed_plate_layout.py",
               "printed_plate_3mf.py", "printed_plate_stl.py", "printed_slicing_trace.py", "printed_cad_weight.py",
               "check_printed_plates_orca.py", "check_printed_mount_error.py", "check_printed_mount_yaw.py",
               "check_printed_yaw_routes.py", "check_printed_yaw_recovery.py", "check_printed_mount_tilt.py",
               "check_printed_mount_compound.py", "check_printed_compound_routes.py",
               "check_printed_compound_recovery.py", "check_printed_tilt_routes.py",
               "check_printed_tilt_recovery.py", "printed_net_sections.py", "printed_sleeve_elastic.py",
               "package_printed.py", "verify_robotics.py")
    paths.extend(REPOSITORY / "scripts" / script for script in scripts)
    paths.extend((REPOSITORY / "robochess/robotics").glob("printed_*.py"))
    paths.append(REPOSITORY / "robochess/robotics/raised_recovery.py")
    paths.append(REPOSITORY / "robochess/robotics/compound_route.py")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=7) as archive:
        manifest = []
        for path in sorted(paths):
            name = path.relative_to(REPOSITORY).as_posix()
            data = path.read_bytes()
            archive.writestr(name, data)
            manifest.append(f"{sha256(data).hexdigest()}  {name}")
        archive.writestr("SHA256SUMS.txt", "\n".join(manifest) + "\n")
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("File non valido nell'archivio.")
        for row in archive.read("SHA256SUMS.txt").decode().splitlines():
            expected, name = row.split("  ", 1)
            if sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError(f"Hash errato per {name}")
    output.with_suffix(output.suffix + ".sha256").write_text(
        f"{sha256(output.read_bytes()).hexdigest()}  {output.name}\n", encoding="ascii")
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(deliver(args.output), "file verificati.")


if __name__ == "__main__":
    main()
