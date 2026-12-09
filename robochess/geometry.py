"""Geometria del banco virtuale. Lunghezze in mm, tempi in s, angoli in gradi."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from functools import cached_property
import json
from math import atan2, cos, degrees, dist, hypot, isfinite, pi, radians, sin
from pathlib import Path
from tempfile import NamedTemporaryFile

import chess

from .robotics.printed_frame import Frame
from .robotics.printed_mount import MountCorrection
from .robotics.hybrid import HYBRID, LATERAL, PRINTED, HybridFrame, configuration_id, phase1

Point = tuple[float, float, float]


class MotionError(ValueError):
    """Errore recuperabile della postazione robotica."""

    def __init__(self, message: str, *, target: Point | None = None):
        super().__init__(message)
        self.target = target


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


ROS_LIMITS = ((-pi, pi), (-pi/2, pi/2), (-1., 2.95), (-pi/2, pi/2), (-pi, pi), (0., 1.5))


@dataclass(frozen=True)
class ArmGeometry:
    name: str = "RoArm-M3-S"
    # Riferimento ROS, millimetri. Due coppie sono altezza e offset radiale.
    base_height: float = 70.1
    shoulder_offset: float = 51.959
    upper: tuple[float, float] = (236.815, 30.002)
    forearm: float = 144.586
    wrist: tuple[float, float] = (53.653, 15.147)
    tcp: float = 115.428
    limits: tuple[tuple[float, float], ...] = ROS_LIMITS
    link_radii: tuple[float, ...] = (10., 22., 14., 12., 12.)
    jaw_open_mm: float = 40.
    jaw_closed_mm: float = 16.
    jaw_length_mm: float = 28.
    jaw_thickness_mm: float = 4.

    def __post_init__(self) -> None:
        if self.name not in ("RoArm-M3-S", "Personalizzato"):
            raise MotionError("Catena articolare sconosciuta.")
        for key, size in (("upper", 2), ("wrist", 2), ("link_radii", 5)):
            values = getattr(self, key)
            if not isinstance(values, (list, tuple)) or len(values) != size or not all(number(v) for v in values):
                raise MotionError(f"Geometria articolare non valida: {key}.")
            object.__setattr__(self, key, tuple(values))
        if not isinstance(self.limits, (list, tuple)) or len(self.limits) != 6 or not all(
            isinstance(pair, (list, tuple)) and len(pair) == 2
            and all(number(v) for v in pair) and lo <= pair[0] < pair[1] <= hi
            for pair, (lo, hi) in zip(self.limits, ROS_LIMITS)
        ):
            raise MotionError("Limiti articolari esterni al modello cinematico.")
        object.__setattr__(self, "limits", tuple(tuple(pair) for pair in self.limits))
        for value in (self.base_height, self.shoulder_offset, self.forearm, self.tcp,
                      self.jaw_open_mm, self.jaw_closed_mm, self.jaw_thickness_mm,
                      self.jaw_length_mm, self.upper[0], self.wrist[0], *self.link_radii):
            if not number(value) or not 0 < value <= 1000:
                raise MotionError("Le dimensioni del braccio devono essere positive e finite.")
        if self.jaw_closed_mm >= self.jaw_open_mm or self.jaw_length_mm >= self.tcp:
            raise MotionError("La geometria delle dita della pinza è incoerente.")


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
    second_tray_origin: Point = (18.0, -60.0, 0.0)
    tray_pitch_mm: float = 36.0
    tray_columns: int = 5
    first_tray_capacity: int = 15
    second_tray_capacity: int = 15
    tray_yaw_deg: float = 0.
    arm_origin: Point = (-29., 145., -55.)
    arm_yaw_deg: float = 0.
    arm: ArmGeometry = field(default_factory=ArmGeometry)
    board_thickness_mm: float = 18.
    table_z: float | None = None
    position_tolerance_mm: float = 2.
    grip_tilt_deg: float = 15.
    configuration: str = "DESKTOP"
    parking_xy: tuple[float, float] | None = None
    support_width_mm: float = 40.
    piece_masses_g: tuple[float, ...] | None = None
    printed_frame: Frame | None = None
    mount_correction: MountCorrection | None = None
    hybrid_frame: HybridFrame | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "configuration", configuration_id(self.configuration))
        if isinstance(self.hybrid_frame, dict):
            object.__setattr__(self, "hybrid_frame", HybridFrame(**self.hybrid_frame))
        if self.configuration == HYBRID:
            if not isinstance(self.hybrid_frame, HybridFrame):
                raise MotionError("La configurazione Hybrid richiede il telaio P01.")
        elif self.hybrid_frame is not None:
            raise MotionError("Il telaio Hybrid richiede una configurazione Hybrid.")
        if isinstance(self.printed_frame, dict):
            data = dict(self.printed_frame)
            data.setdefault("arm_yaw_deg", self.arm_yaw_deg)
            object.__setattr__(self, "printed_frame", Frame(**data))
        if self.printed_frame is not None and (not isinstance(self.printed_frame,Frame)
                                              or self.configuration != "OVERHEAD"):
            raise MotionError("La struttura stampata richiede un profilo Overhead.")
        if isinstance(self.mount_correction, dict):
            try:
                object.__setattr__(self, "mount_correction", MountCorrection(**self.mount_correction))
            except (TypeError, ValueError) as error:
                raise MotionError("Correzione virtuale della base Overhead non valida.") from error
        if self.mount_correction is not None and (not isinstance(self.mount_correction, MountCorrection)
                                                  or self.printed_frame is None):
            raise MotionError("La correzione della base richiede una struttura Overhead stampata.")
        if self.configuration not in ("DESKTOP", LATERAL, PRINTED, HYBRID):
            raise MotionError("Configurazione robotica sconosciuta.")
        if self.is_overhead and self.parking_xy is None:
            raise MotionError("Il profilo Overhead richiede un parcheggio esplicito.")
        if not number(self.support_width_mm) or self.support_width_mm <= 0:
            raise MotionError("Involucro della struttura non valido.")
        if self.piece_masses_g is not None:
            masses = self.piece_masses_g
            if not isinstance(masses, (tuple, list)) or len(masses) != 6 or not all(number(m) and m > 0 for m in masses):
                raise MotionError("Servono sei masse positive in grammi.")
            object.__setattr__(self, "piece_masses_g", tuple(masses))
        if self.parking_xy is not None:
            parked = point((*self.parking_xy, self.safe_z))
            self.check_bounds(parked)
            object.__setattr__(self, "parking_xy", parked[:2])
        if isinstance(self.arm, dict):
            object.__setattr__(self, "arm", ArmGeometry(**self.arm))
        if not isinstance(self.arm, ArmGeometry):
            raise MotionError("Profilo del braccio non valido.")
        for name in ("a1", "low", "high", "capture_origin", "second_tray_origin", "arm_origin"):
            object.__setattr__(self, name, point(getattr(self, name)))
        if self.hybrid_frame is not None:
            reference = phase1()["profile"]
            if (self.arm_origin != (*reference["arm_origin"][:2], self.hybrid_frame.height - 1.)
                    or self.board_mm != reference["board_mm"]
                    or self.board_thickness_mm != reference["board_thickness_mm"]
                    or self.tray_pitch_mm != reference["tray_pitch_mm"] or self.tray_yaw_deg != reference["tray_yaw_deg"]
                    or (self.capture_origin[2], self.second_tray_origin[2]) !=
                    (reference["capture_origin"][2], reference["second_tray_origin"][2])):
                raise MotionError("Base, tavola e depositi devono rispettare le quote del telaio Hybrid P01.")
        if self.printed_frame is not None:
            f = self.printed_frame
            if (self.arm_origin != (250.+f.offset_x,250.+f.offset_y,f.height-1.)
                    or self.board_thickness_mm != f.board_thickness or self.arm_yaw_deg != f.arm_yaw_deg):
                raise MotionError("Correggi altezza, base, imbardata o spessore dal configuratore della struttura stampata.")
        for name in ("heights", "radii", "grip_heights"):
            values = getattr(self, name)
            if not isinstance(values, (list, tuple)) or len(values) != 6 or not all(
                number(v) and v > 0 for v in values
            ):
                raise MotionError(f"Geometria dei pezzi non valida: {name}.")
            object.__setattr__(self, name, tuple(values))
        for name in ("square_mm", "board_mm", "speed_mm_s", "acceleration_mm_s2",
                     "clearance_mm", "tool_radius_mm", "tray_pitch_mm", "board_thickness_mm",
                     "position_tolerance_mm"):
            value = getattr(self, name)
            if not number(value) or value <= 0:
                raise MotionError(f"Parametro positivo richiesto: {name}.")
        if not all(number(v) for v in (self.safe_z, self.yaw_deg, self.file_rise_mm, self.rank_rise_mm,
                                       self.arm_yaw_deg, self.grip_tilt_deg, self.tray_yaw_deg)):
            raise MotionError("Posa del piano o quota di sicurezza non valida.")
        if (not 0 < self.grip_tilt_deg <= 60 or self.position_tolerance_mm > self.square_mm / 4
                or self.table_z is not None and not number(self.table_z)):
            raise MotionError("Tolleranza di presa o quota del piano di lavoro non valida.")
        if self.board_mm < 8 * self.square_mm:
            raise MotionError("La tavola deve contenere tutte le caselle.")
        if any(lo >= hi for lo, hi in zip(self.low, self.high)):
            raise MotionError("Limiti dello spazio di lavoro non validi.")
        if any(grip >= height for grip, height in zip(self.grip_heights, self.heights)):
            raise MotionError("La quota di presa deve essere interna al pezzo.")
        if (type(self.tray_columns) is not int or not 1 <= self.tray_columns <= 15
                or any(type(count) is not int or not 0 <= count <= 30
                       for count in (self.first_tray_capacity,self.second_tray_capacity))
                or self.first_tray_capacity + self.second_tray_capacity > 30):
            raise MotionError("Disposizione dei depositi non valida. Sono ammessi fino a 30 posti complessivi.")
        if (self.two_level_trays
                and (self.tray_columns, self.first_tray_capacity, self.second_tray_capacity) != (5, 15, 15)):
            raise MotionError("I vassoi a due quote richiedono tre piastre da cinque sedi per lato.")
        locations = [self.square_xyz(sq) for sq in chess.SQUARES]
        locations += [self.site_xyz(site) for site in self.deposit_sites]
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
        margin = (self.board_mm / self.square_mm - 7)/2
        board_bottom = self.a1[2] + min(-margin*self.file_rise_mm,(7+margin)*self.file_rise_mm)
        board_bottom += min(-margin*self.rank_rise_mm,(7+margin)*self.rank_rise_mm) - self.board_thickness_mm
        if self.table_z is not None and self.table_z > min([board_bottom,*(origin[2] for origin in self.deposit_origins)]):
            raise MotionError("Il piano di lavoro interseca la tavola o un vassoio.")
        above_grip = max(h - g for h, g in zip(self.heights, self.grip_heights))
        if self.mount_correction is not None:
            lift = self.mount_correction.grip_lift_mm
            if lift > self.position_tolerance_mm or lift >= min(h-g for h,g in zip(self.heights,self.grip_heights)):
                raise MotionError("La compensazione della presa supera la tolleranza o l'altezza del pezzo.")
        if not highest + max(self.grip_heights) + self.clearance_mm <= self.safe_z <= self.high[2] - above_grip:
            raise MotionError("Quota di sicurezza insufficiente o fuori limite per un pezzo in presa.")
        if self.hybrid_frame is not None:
            from .robotics.hybrid import validate_layout

            validate_layout(self)

    @classmethod
    def load(cls, path: Path | str) -> MotionProfile:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            return cls.from_mapping(data)
        except (TypeError, ValueError, OSError) as exc:
            raise MotionError(f"Profilo non leggibile: {exc}") from exc

    @classmethod
    def from_mapping(cls, data: dict) -> MotionProfile:
        data = dict(data)
        if "reserve_per_type" in data:
            legacy = data.pop("reserve_per_type")
            if type(legacy) is not int or not 0 <= legacy <= 8:
                raise MotionError("Profilo 0.2 con numero di riserve non valido.")
        if "reserve_origin" in data:
            data.setdefault("second_tray_origin",data.pop("reserve_origin"))
        frame = data.get("printed_frame")
        if isinstance(frame,dict) and "arm_yaw_deg" in frame:
            data.setdefault("arm_yaw_deg",frame["arm_yaw_deg"])
        return cls(**data)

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

    @property
    def home_xyz(self) -> Point:
        return (*(self.parking_xy or self.a1[:2]), self.safe_z)

    @property
    def is_overhead(self) -> bool:
        return self.configuration in (PRINTED, HYBRID)

    @property
    def outer_tray_z(self) -> float | None:
        if self.hybrid_frame is not None:
            return phase1()["outer_tray_z"]
        return self.printed_frame.outer_tray_z if self.printed_frame is not None else None

    @property
    def two_level_trays(self) -> bool:
        return self.outer_tray_z is not None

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
        if site not in self.deposit_sites:
            raise MotionError("Postazione sconosciuta.")
        index = int(site[1:])
        second = index >= self.first_tray_capacity
        origin = self.second_tray_origin if second else self.capture_origin
        local = index-self.first_tray_capacity if second else index
        row = local//self.tray_columns
        x, y, z = self.tray_xyz(origin,local%self.tray_columns,row,-1 if second else 1)
        if row == 2 and self.outer_tray_z is not None:
            z = self.outer_tray_z
        return x, y, z

    def grip_target(self, site: str, piece_type: chess.PieceType) -> Point:
        x, y, z = self.site_xyz(site)
        lift = self.mount_correction.grip_lift_mm if self.mount_correction is not None else 0.
        return x, y, z + self.grip_heights[piece_type - 1] + lift

    @property
    def deposit_sites(self) -> tuple[str,...]:
        return tuple(f"C{i}" for i in range(self.first_tray_capacity+self.second_tray_capacity))

    def deposit_sites_for_color(self, color: chess.Color) -> tuple[str, ...]:
        sites = self.deposit_sites
        if self.configuration != LATERAL:
            return sites
        return sites[:self.first_tray_capacity] if color == chess.WHITE else sites[self.first_tray_capacity:]

    @cached_property
    def trays(self) -> tuple[tuple[Point,int,int,int,int],...]:
        """Origine XYZ, primo indice, numero di posti, colonne e segno dell'asse fila."""
        sections = tuple((origin,start,count,min(count,self.tray_columns),sign) for origin,start,count,sign in (
            (self.capture_origin,0,self.first_tray_capacity,1),
            (self.second_tray_origin,self.first_tray_capacity,self.second_tray_capacity,-1),
        ) if count)
        if not self.two_level_trays:
            return sections
        return tuple((self.site_xyz(f"C{start+row*columns}"),start+row*columns,columns,columns,sign)
                     for _,start,_,columns,sign in sections for row in range(3))

    @property
    def deposit_origins(self) -> tuple[Point,...]:
        return tuple(tray[0] for tray in self.trays)

    def tray_xyz(self, origin: Point, col: float, row: float, sign: int) -> Point:
        angle = radians(self.tray_yaw_deg)
        x,y = col*self.tray_pitch_mm,row*sign*self.tray_pitch_mm
        return (origin[0]+x*cos(angle)-y*sin(angle),origin[1]+x*sin(angle)+y*cos(angle),origin[2])

    def surface_z(self, xyz: Point) -> float:
        """Altezza locale del supporto, inclusi i vassoi anche quando sono vuoti."""
        return max(self.supports(xyz), default=min([self.a1[2],*(origin[2] for origin in self.deposit_origins)]))

    def supports(self, xyz: Point, margin_mm: float = 0.) -> list[float]:
        angle = radians(self.yaw_deg)
        dx, dy = xyz[0] - self.a1[0], xyz[1] - self.a1[1]
        col = (dx * cos(angle) + dy * sin(angle)) / self.square_mm
        row = (-dx * sin(angle) + dy * cos(angle)) / self.square_mm
        margin = ((self.board_mm + 2 * margin_mm) / self.square_mm - 7) / 2
        surfaces = [self.table_z] if self.table_z is not None else []
        if -margin <= col <= 7 + margin and -margin <= row <= 7 + margin:
            surfaces.append(self.a1[2] + col * self.file_rise_mm + row * self.rank_rise_mm)
        pitch = self.tray_pitch_mm
        angle = radians(self.tray_yaw_deg)
        c,s = cos(angle),sin(angle)
        for origin, _, count, columns, direction in self.trays:
            x,y = xyz[0]-origin[0],xyz[1]-origin[1]
            col = (c*x+s*y)/pitch
            row = direction*(-s*x+c*y)/pitch
            rows = (count+columns-1)//columns
            pad = .5 + margin_mm / pitch
            if rows and -pad <= col <= columns - 1 + pad and -pad <= row <= rows - 1 + pad:
                floor = origin[2]
                if self.hybrid_frame is not None:
                    pocket = max(0, min(columns - 1, round(col)))
                    # The P01 plates have Ø32 mm wells with a 2 mm lip.
                    if hypot((col-pocket)*pitch, row*pitch) + margin_mm > 16.:
                        floor += 2.
                surfaces.append(floor)
        return surfaces
