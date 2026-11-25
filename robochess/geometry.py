"""Geometria del banco virtuale. Lunghezze in mm, tempi in s, angoli in gradi."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import json
from math import atan2, cos, degrees, dist, hypot, isfinite, radians, sin
from pathlib import Path
from tempfile import NamedTemporaryFile

import chess

Point = tuple[float, float, float]


class MotionError(ValueError):
    """Errore recuperabile della postazione robotica."""


def number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def point(values: object) -> Point:
    if not isinstance(values, (list, tuple)) or len(values) != 3 or not all(map(number, values)):
        raise MotionError("Coordinate XYZ non valide.")
    return (float(values[0]), float(values[1]), float(values[2]))


@dataclass(frozen=True)
class MotionProfile:
    """Profilo sintetico, indipendente da misure o cinematica Waveshare."""

    square_mm: float = 36.0
    board_mm: float = 310.0
    a1: Point = (18.0, 18.0, 0.0)
    yaw_deg: float = 0.0
    file_rise_mm: float = 0.0
    rank_rise_mm: float = 0.0
    low: Point = (-80.0, -450.0, -10.0)
    high: Point = (650.0, 540.0, 230.0)
    safe_z: float = 155.0
    speed_mm_s: float = 220.0
    acceleration_mm_s2: float = 750.0
    clearance_mm: float = 3.0
    tool_radius_mm: float = 9.0
    # Ordine python-chess: pedone, cavallo, alfiere, torre, donna, re.
    heights: tuple[float, ...] = (40.0, 49.0, 55.0, 46.0, 64.0, 70.0)
    radii: tuple[float, ...] = (11.0, 13.0, 13.0, 13.0, 14.0, 15.0)
    grip_heights: tuple[float, ...] = (19.0, 26.0, 27.0, 22.0, 32.0, 35.0)
    capture_origin: Point = (18.0, 325.0, 0.0)
    reserve_origin: Point = (18.0, -60.0, 0.0)
    tray_pitch_mm: float = 36.0
    reserve_per_type: int = 8
    arm_origin: Point = (-29., 145., -55.)

    def __post_init__(self) -> None:
        for name in ("a1", "low", "high", "capture_origin", "reserve_origin", "arm_origin"):
            object.__setattr__(self, name, point(getattr(self, name)))
        for name in ("heights", "radii", "grip_heights"):
            values = getattr(self, name)
            if not isinstance(values, (list, tuple)) or len(values) != 6 or not all(
                number(v) and v > 0 for v in values
            ):
                raise MotionError(f"Geometria dei pezzi non valida: {name}.")
            object.__setattr__(self, name, tuple(values))
        for name in ("square_mm", "board_mm", "speed_mm_s", "acceleration_mm_s2",
                     "clearance_mm", "tool_radius_mm", "tray_pitch_mm"):
            value = getattr(self, name)
            if not number(value) or value <= 0:
                raise MotionError(f"Parametro positivo richiesto: {name}.")
        if not all(number(v) for v in (self.safe_z, self.yaw_deg, self.file_rise_mm, self.rank_rise_mm)):
            raise MotionError("Posa del piano o quota di sicurezza non valida.")
        if self.board_mm < 8 * self.square_mm:
            raise MotionError("La tavola deve contenere tutte le caselle.")
        if any(lo >= hi for lo, hi in zip(self.low, self.high)):
            raise MotionError("Limiti dello spazio di lavoro non validi.")
        if any(grip >= height for grip, height in zip(self.grip_heights, self.heights)):
            raise MotionError("La quota di presa deve essere interna al pezzo.")
        if type(self.reserve_per_type) is not int or not 0 <= self.reserve_per_type <= 8:
            raise MotionError("La riserva per tipo deve essere compresa tra 0 e 8.")
        locations = [self.square_xyz(sq) for sq in chess.SQUARES]
        locations += [self.site_xyz(f"C{i}") for i in range(48)]
        locations += [self.site_xyz(f"R{i}") for i in range(self.reserve_per_type * 8)]
        reach = max(max(self.radii), self.tool_radius_mm)
        spacing = 2 * reach + self.clearance_mm
        for i, loc in enumerate(locations):
            self.check_bounds(loc)
            for j in range(2):
                if loc[j] - reach < self.low[j] or loc[j] + reach > self.high[j]:
                    raise MotionError("Ingombro di una postazione fuori dallo spazio di lavoro.")
            if any(dist(loc[:2], prev[:2]) < spacing for prev in locations[:i]):
                raise MotionError("Caselle o depositi troppo vicini per la pinza e i pezzi.")
        highest = max(loc[2] for loc in locations) + max(self.heights)
        above_grip = max(h - g for h, g in zip(self.heights, self.grip_heights))
        if not highest + max(self.grip_heights) + self.clearance_mm <= self.safe_z <= self.high[2] - above_grip:
            raise MotionError("Quota di sicurezza insufficiente o fuori limite per un pezzo in presa.")

    @classmethod
    def load(cls, path: Path | str) -> MotionProfile:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            return cls(**data)
        except (TypeError, ValueError, OSError) as exc:
            raise MotionError(f"Profilo non leggibile: {exc}") from exc

    def save(self, path: Path | str) -> None:
        target = Path(path)
        with NamedTemporaryFile("w", dir=target.parent, encoding="utf-8", delete=False) as tmp:
            temp = Path(tmp.name)
            try:
                json.dump(asdict(self), tmp, indent=2, allow_nan=False)
            except BaseException:
                tmp.close()
                temp.unlink(missing_ok=True)
                raise
        try:
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)

    def calibrated(self, a1: Point, h1: Point, a8: Point, tolerance_mm: float = 2.0) -> MotionProfile:
        """Calibrazione da tre centri misurati. Controlla scala, ortogonalità e orientamento."""
        a1, h1, a8 = map(point, (a1, h1, a8))
        if not number(tolerance_mm) or tolerance_mm <= 0:
            raise MotionError("Tolleranza di calibrazione non valida.")
        dx, dy = h1[0] - a1[0], h1[1] - a1[1]
        span = hypot(dx, dy)
        predicted_a8 = (a1[0] - dy, a1[1] + dx)
        if span <= tolerance_mm or dist(predicted_a8, a8[:2]) > tolerance_mm:
            raise MotionError("I centri misurati non descrivono una griglia quadrata orientata.")
        return replace(self, square_mm=span / 7, yaw_deg=degrees(atan2(dy, dx)), a1=a1,
                       file_rise_mm=(h1[2] - a1[2]) / 7, rank_rise_mm=(a8[2] - a1[2]) / 7)

    def check_bounds(self, xyz: Point) -> None:
        if not all(lo <= v <= hi for v, lo, hi in zip(point(xyz), self.low, self.high)):
            raise MotionError("Destinazione fuori dallo spazio di lavoro.")

    def square_xyz(self, square: int) -> Point:
        if type(square) is not int or not 0 <= square < 64:
            raise MotionError("Casella non valida.")
        col, row = chess.square_file(square), chess.square_rank(square)
        angle = radians(self.yaw_deg)
        return (self.a1[0] + self.square_mm * (col * cos(angle) - row * sin(angle)),
                self.a1[1] + self.square_mm * (col * sin(angle) + row * cos(angle)),
                self.a1[2] + col * self.file_rise_mm + row * self.rank_rise_mm)

    def site_xyz(self, site: str) -> Point:
        if site in chess.SQUARE_NAMES:
            return self.square_xyz(chess.parse_square(site))
        is_reserve = site.startswith("R")
        if not site.startswith(("C", "R")) or not site[1:].isdigit():
            raise MotionError("Postazione sconosciuta.")
        index = int(site[1:])
        if index >= (self.reserve_per_type * 8 if is_reserve else 48):
            raise MotionError("Postazione fuori deposito.")
        origin = self.reserve_origin if is_reserve else self.capture_origin
        cols = 8
        direction = -1 if is_reserve else 1
        return (origin[0] + index % cols * self.tray_pitch_mm,
                origin[1] + direction * (index // cols) * self.tray_pitch_mm, origin[2])

    def surface_z(self, xyz: Point) -> float:
        """Altezza locale del supporto, inclusi i vassoi anche quando sono vuoti."""
        return max(self.supports(xyz), default=min(self.a1[2], self.reserve_origin[2], self.capture_origin[2]))

    def supports(self, xyz: Point, margin_mm: float = 0.) -> list[float]:
        angle = radians(self.yaw_deg)
        dx, dy = xyz[0] - self.a1[0], xyz[1] - self.a1[1]
        col = (dx * cos(angle) + dy * sin(angle)) / self.square_mm
        row = (-dx * sin(angle) + dy * cos(angle)) / self.square_mm
        margin = ((self.board_mm + 2 * margin_mm) / self.square_mm - 7) / 2
        surfaces = []
        if -margin <= col <= 7 + margin and -margin <= row <= 7 + margin:
            surfaces.append(self.a1[2] + col * self.file_rise_mm + row * self.rank_rise_mm)
        pitch = self.tray_pitch_mm
        for origin, columns, rows, direction in (
            (self.capture_origin, 8, 6, 1), (self.reserve_origin, 8, self.reserve_per_type, -1),
        ):
            col = (xyz[0] - origin[0]) / pitch
            row = direction * (xyz[1] - origin[1]) / pitch
            pad = .5 + margin_mm / pitch
            if rows and -pad <= col <= columns - 1 + pad and -pad <= row <= rows - 1 + pad:
                surfaces.append(origin[2])
        return surfaces
