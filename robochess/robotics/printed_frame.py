"""Parametri e ingombri della struttura sperimentale, in millimetri."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import ceil, isfinite


@dataclass(frozen=True)
class Printer:
    volume: tuple[int, int, int]
    margin: float = 6.
    nozzle: float = .4
    temperature_limit: int | None = None
    enclosure: str = "da verificare"
    materials: tuple[str, ...] = ()

    def flat_rotation(self, sizes):
        x,y,z = sizes
        width,depth,height = (n - 2*self.margin for n in self.volume)
        if not z<=height:
            return None
        if x<=width and y<=depth:
            return 0
        if y<=width and x<=depth:
            return 90
        return None

    def fits_flat(self, sizes):
        return self.flat_rotation(sizes) is not None


PRINTERS = {
    "Voron 350": Printer((350, 350, 250), enclosure="configurazione effettiva da verificare"),
    "Creality K2": Printer((260, 260, 260), temperature_limit=300, enclosure="chiusa",
                           materials=("PLA", "PETG", "ABS", "ASA")),
    "Flashforge AD5X": Printer((220, 220, 220), temperature_limit=300, enclosure="aperta di serie",
                              materials=("PLA", "PETG")),
    "Bambu Lab A1 Mini": Printer((180, 180, 180), temperature_limit=300, enclosure="aperta",
                                 materials=("PLA", "PETG")),
}

MATERIAL_DENSITY = {"PLA": 1.24, "PLA+": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07,
                    "PA": 1.14, "PA-CF": 1.22, "PC": 1.20}
PRINTED_PRESET = "Quattro montanti"
KEY_STANDARD = "Chiavetta"
KEY_RETAINED = "Chiavetta con fermo"
TRAY_BASE_BELOW_SEAT = 5.
TRAY_PLATE_WIDTH = 39.
TRAY_PLATE_LENGTH = 195.
TRAY_PLATE_THICKNESS = 7.
TRAY_STAND_WIDTH = 32.
TRAY_STAND_LENGTH = 26.
TRAY_STAND_SPACING = 58.5


@dataclass(frozen=True)
class Frame:
    height: float = 575.
    width: float = 760.
    depth: float = 720.
    segment: float = 235.
    section: float = 76.
    wall: float = 7.
    ribbed: bool = False
    pocketed_nodes: bool = False
    board_thickness: float = 18.
    architecture: str = PRINTED_PRESET
    fit: float = .25
    offset_x: float = 0.
    offset_y: float = 0.
    camera_x: float = 250.
    camera_y: float = -300.
    camera_z: float = 675.
    tray_distance: float = 40.
    tray_z: float = 0.
    tray_y: float = 150.
    printer: str = "Voron 350"
    material: str = "ASA"
    nozzle: float = .4
    printer_x: float | None = None
    printer_y: float | None = None
    printer_z: float | None = None
    bed_margin: float = 6.
    max_nozzle_c: float | None = None
    actual_enclosure: str | None = None
    supported_materials: tuple[str, ...] | None = None
    joint: str = KEY_STANDARD
    outer_tray_z: float | None = None
    arm_yaw_deg: float = 0.

    def __post_init__(self):
        if type(self.arm_yaw_deg) not in (int,float) or not isfinite(self.arm_yaw_deg):
            raise ValueError("Imbardata del robot non valida.")
        limits = {"height":(250,650), "width":(650,800), "depth":(650,800),
                  "segment":(160,300), "section":(64,95), "wall":(3.5,12),
                  "board_thickness":(5,50), "fit":(.1,.65), "offset_x":(-30,30),
                  "offset_y":(-30,30), "camera_x":(-600,1100), "camera_y":(-800,1100),
                  "camera_z":(250,1200), "tray_distance":(20,60), "tray_z":(0,125), "tray_y":(0,385),
                  "outer_tray_z":(0,125),
                  "nozzle":(.25,1.2), "printer_x":(155,500), "printer_y":(155,500),
                  "printer_z":(100,500), "bed_margin":(0,20), "max_nozzle_c":(180,450)}
        for key, (lo, hi) in limits.items():
            value = getattr(self,key)
            if key in ("printer_x","printer_y","printer_z","max_nozzle_c","outer_tray_z") and value is None:
                continue
            if type(value) not in (int,float) or not isfinite(value) or not lo <= value <= hi:
                raise ValueError(f"Parametro della struttura fuori intervallo: {key}.")
        if self.outer_tray_z is not None and not 0 < self.tray_z <= self.outer_tray_z:
            raise ValueError("Il rialzo esterno richiede vassoi rialzati e una quota almeno pari a quella interna.")
        if self.actual_enclosure is not None and self.actual_enclosure not in ("aperta","chiusa","riscaldata"):
            raise ValueError("Camera di stampa non riconosciuta.")
        if self.supported_materials is not None:
            materials = self.supported_materials
            if not isinstance(materials,(tuple,list)) or any(v not in MATERIAL_DENSITY for v in materials):
                raise ValueError("Elenco dei materiali supportati non valido.")
            object.__setattr__(self,"supported_materials",tuple(materials))
        if type(self.ribbed) is not bool or type(self.pocketed_nodes) is not bool or self.wall < 5 and not self.ribbed:
            raise ValueError("Una parete inferiore a 5 mm richiede la variante nervata.")
        if self.architecture not in (PRINTED_PRESET, "Portale", "Reticolare"):
            raise ValueError("Architettura della struttura sconosciuta.")
        if self.joint not in (KEY_STANDARD, KEY_RETAINED):
            raise ValueError("Giunzione della struttura sconosciuta.")
        if self.printer not in PRINTERS or self.material not in MATERIAL_DENSITY:
            raise ValueError("Stampante o materiale sconosciuto.")

    @classmethod
    def ribbed_candidate(cls):
        return cls(height=567.5,camera_z=667.5,section=94.,wall=3.5,
                   ribbed=True,pocketed_nodes=True)

    @classmethod
    def lattice_candidate(cls):
        return replace(cls.ribbed_candidate(), architecture="Reticolare", camera_y=-250.)

    @classmethod
    def raised_tray_candidate(cls):
        return replace(cls.ribbed_candidate(), tray_distance=20., tray_z=75., tray_y=172.)

    @classmethod
    def stepped_tray_candidate(cls):
        return replace(cls.raised_tray_candidate(), outer_tray_z=85.)

    @property
    def sleeve_bore(self):
        return self.section - 2*(max(self.wall,7.) if self.ribbed else self.wall)

    @property
    def camera(self):
        return self.camera_x, self.camera_y, self.camera_z

    @property
    def printer_settings(self):
        nominal = PRINTERS[self.printer]
        xyz=tuple(n if v is None else v for v,n in zip((self.printer_x,self.printer_y,self.printer_z),nominal.volume))
        return Printer(xyz,self.bed_margin,self.nozzle,self.max_nozzle_c or nominal.temperature_limit,
                       self.actual_enclosure or nominal.enclosure,
                       nominal.materials if self.supported_materials is None else self.supported_materials)


@dataclass(frozen=True)
class Run:
    label: str
    axis: int
    start: tuple[float, float, float]
    end: tuple[float, float, float]

    @property
    def length(self):
        return self.end[self.axis]-self.start[self.axis]


def axes(frame):
    section = frame.section
    x = (250-(frame.width-section)/2, 250+(frame.width-section)/2)
    y = (250-(frame.depth-section)/2, 250+(frame.depth-section)/2)
    top = frame.height+section/2
    return x, y, top


def runs(frame):
    x, y, top = axes(frame)
    s = frame.section/2
    bottom = -frame.board_thickness
    locations = (250.,) if frame.architecture == "Portale" else y
    members = [Run("montante",2,(a,b,bottom),(a,b,top-s)) for a in x for b in locations]
    if frame.architecture != "Portale":
        members += [Run("traversa laterale",1,(a,low,top),(a,high,top)) for a in x
                    for low,high in ((y[0]+s,250.-s),(250.+s,y[1]-s))]
        for b in y:
            members.append(Run("traversa periferica",0,(x[0]+s,b,top),(x[1]-s,b,top)))
    members.append(Run("traversa centrale",0,(x[0]+s,250.,top),(x[1]-s,250.,top)))
    return tuple(members)


def modules(frame, run):
    count = ceil(run.length/frame.segment)
    lengths = [run.length/count]*count
    if frame.ribbed and run.axis==2 and count>1:
        stock = min(200.,frame.segment)
        last = run.length-(count-1)*stock
        if 100. <= last <= frame.segment:
            lengths = [stock]*(count-1)+[last]
    cursor = run.start[run.axis]
    for length in lengths:
        center = list(run.start)
        center[run.axis] = cursor + length/2
        yield tuple(center),length
        cursor += length


def nodes(frame):
    x, y, top = axes(frame)
    if frame.architecture == "Portale":
        return ((x[0],250.,top),(x[1],250.,top))
    return tuple((a,b,top) for a in x for b in (*y,250.))


def foot_centers(frame):
    x, y, _ = axes(frame)
    rows = (250.,) if frame.architecture == "Portale" else y
    return tuple((u, v, -frame.board_thickness - 2.5) for u in x for v in rows)


def along(center, axis, offset):
    return tuple(value + (offset if i == axis else 0) for i, value in enumerate(center))


def splice_centers(frame):
    return [(along(mid, run.axis, length/2), run.axis) for run in runs(frame)
            for mid, length in tuple(modules(frame, run))[:-1]]


def node_directions(frame, center):
    x, y, _ = axes(frame)
    primary = (0, 1 if center[0] == x[0] else -1)
    if frame.architecture == "Portale":
        return primary, (2, -1)
    if center[1] == 250:
        return primary, (1, 1), (1, -1)
    return primary, (1, 1 if center[1] == y[0] else -1), (2, -1)


def locking_sites(frame):
    sites = [(along(center, axis, offset), axis) for center, axis in splice_centers(frame)
             for offset in (-18., 18.)]
    sites += [(along(center, axis, sign*(frame.section/2 + 18)), axis) for center in nodes(frame)
              for axis, sign in node_directions(frame, center)]
    sites += [(along(center, 2, 20.5), 2) for center in foot_centers(frame)]
    return tuple(sites)


def bounds(frame):
    """Volumi conservativi, condivisi da CAD, vista e preflight."""
    s = frame.section/2
    boxes = []
    for run in runs(frame):
        for center,length in modules(frame,run):
            half = [s,s,s]
            half[run.axis] = length/2
            boxes.append((tuple(a-b for a,b in zip(center,half)),tuple(a+b for a,b in zip(center,half))))
    boxes.extend((tuple(v-s for v in center),tuple(v+s for v in center)) for center in nodes(frame))
    a = s+4
    boxes.extend(((u-a,v-a,z-2.5),(u+a,v+a,z+2.5)) for u,v,z in foot_centers(frame))
    if frame.architecture == "Reticolare":
        from .printed_braces import brace_layout

        boxes.extend(box for brace in brace_layout(frame) for box in brace.bounds())
    if frame.joint == KEY_RETAINED:
        for center, axis in locking_sites(frame):
            reach = s + 9
            half = (reach, 8., 8.5) if axis == 2 else (8.5, 8.5, reach)
            boxes.append((tuple(v-h for v,h in zip(center,half)), tuple(v+h for v,h in zip(center,half))))
    return tuple(boxes)


def architecture_screen(frame):
    """Confronto di topologia e conteggi modulari, senza classifiche di resistenza."""
    from .printed_braces import brace_layout
    result = []
    for kind in ("Portale", PRINTED_PRESET, "Reticolare"):
        candidate = replace(frame, architecture=kind)
        segments = [ceil(run.length/frame.segment) for run in runs(candidate)]
        diagonals = brace_layout(candidate) if kind == "Reticolare" else ()
        result.append({"architecture":kind,"posts":2 if kind=="Portale" else 4,
                       "modules":sum(segments),"splices":sum(n-1 for n in segments),
                       "nodes":len(nodes(candidate)),
                       "diagonal_modules":sum(brace.count for brace in diagonals)})
    return result
