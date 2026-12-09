"""Guided calibration of the virtual bench, independent of stored teaching poses."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from math import degrees, dist, sqrt
from pathlib import Path
from time import time_ns

import chess
import numpy as np

from .game import write_json
from .geometry import MotionError, MotionProfile, Point, point
from .kinematics import JointPose
from .teach import REFERENCES, TeachController, checked_pose

TITLE = "Calibrazione guidata intelligente"
STEPS = ("Configurazione robotica", "Dimensioni della scacchiera", "Geometria della postazione",
         "Quattro riferimenti agli angoli", "Riferimenti centrali", "Stima del piano e degli assi",
         "Posizioni candidate della scacchiera", "Correzioni delle caselle",
         "Calibrazione dei depositi", "Home e parcheggio", "Salvataggio del profilo", "Rapporto finale")
CORNERS = ("a1", "h1", "a8", "h8")
CENTERS = ("d4", "e5")
REFERENCE_HEIGHT_MM = 35.
FIT_TOLERANCE_MM = 2.
MAX_FILE_BYTES = 1_000_000


def grid(site: str) -> tuple[int, int]:
    square = chess.parse_square(site)
    return chess.square_file(square), chess.square_rank(square)


def reference_sites(corners, centers):
    corners, centers = tuple(corners), tuple(centers)
    if len(corners) != 4 or not 2 <= len(centers) <= 16 or len(set(corners + centers)) != len(corners + centers):
        raise MotionError("Servono quattro riferimenti periferici e almeno due centrali, tutti distinti.")
    if any(site not in chess.SQUARE_NAMES for site in corners + centers):
        raise MotionError("Usa nomi di caselle come a1 e d4.")
    locations = tuple(map(grid, corners))
    if (any(col not in (0, 1, 6, 7) or row not in (0, 1, 6, 7) for col, row in locations)
            or len({(col < 2, row < 2) for col, row in locations}) != 4):
        raise MotionError("Scegli una casella nel quadrante 2×2 di ciascun angolo.")
    if any(not (2 <= col <= 5 and 2 <= row <= 5) for col, row in map(grid, centers)):
        raise MotionError("Scegli riferimenti centrali fra le colonne c–f e le righe 3–6.")
    return corners, centers


@dataclass(frozen=True)
class Measurement:
    tcp_mm: Point
    joints_rad: JointPose


@dataclass(frozen=True)
class BoardFit:
    board: MotionProfile
    residuals_mm: dict[str, float]
    rms_mm: float
    max_mm: float

    def mapping(self):
        board = self.board
        return dict(a1_mm=board.a1, square_mm=board.square_mm, yaw_deg=board.yaw_deg,
                    file_rise_mm=board.file_rise_mm, rank_rise_mm=board.rank_rise_mm,
                    residuals_mm=self.residuals_mm, rms_mm=self.rms_mm, max_mm=self.max_mm)


def estimate_board(profile: MotionProfile, references: dict[str, Measurement]) -> BoardFit:
    if len(references) < 6:
        raise MotionError("Acquisisci tutti gli angoli e almeno due riferimenti centrali.")
    xy_matrix, xy, z_matrix, z = [], [], [], []
    for site, sample in references.items():
        file, rank = grid(site)
        x, y, height = sample.tcp_mm
        xy_matrix.extend(((1, 0, file, -rank), (0, 1, rank, file)))
        xy.extend((x, y))
        z_matrix.append((1, file, rank))
        z.append(height - REFERENCE_HEIGHT_MM)
    horizontal, _, xy_rank, _ = np.linalg.lstsq(xy_matrix, xy, rcond=None)
    vertical, _, z_rank, _ = np.linalg.lstsq(z_matrix, z, rcond=None)
    if xy_rank != 4 or z_rank != 3:
        raise MotionError("I riferimenti non determinano un piano e due assi indipendenti.")
    x, y, a, b = map(float, horizontal)
    # Numerical noise in a flat estimate must not place the board underside below its table.
    z0, dz_file, dz_rank = (round(float(value), 10) for value in vertical)
    if abs(sqrt(a*a+b*b) - profile.square_mm) > FIT_TOLERANCE_MM:
        raise MotionError("La scala stimata è incompatibile con le dimensioni della scacchiera confermate.")
    if a*np.cos(np.deg2rad(profile.yaw_deg)) + b*np.sin(np.deg2rad(profile.yaw_deg)) <= 0:
        raise MotionError("L'orientamento dei riferimenti è incompatibile con il banco attivo.")
    board = profile.calibrated((x, y, z0), (x+7*a, y+7*b, z0+7*dz_file),
                               (x-7*b, y+7*a, z0+7*dz_rank))
    residuals = {site: dist(board.site_xyz(site), (*sample.tcp_mm[:2], sample.tcp_mm[2]-REFERENCE_HEIGHT_MM))
                 for site, sample in references.items()}
    maximum = max(residuals.values())
    if maximum > FIT_TOLERANCE_MM:
        sites = ", ".join(site for site in references if residuals[site] > FIT_TOLERANCE_MM)
        raise MotionError(f"Riferimenti incompatibili con il piano stimato · {sites} oltre {FIT_TOLERANCE_MM:g} mm.")
    return BoardFit(board, residuals, sqrt(sum(value**2 for value in residuals.values()) / len(residuals)), maximum)


@dataclass
class Draft:
    step: int | None = None
    site: str = "a1"
    corners: tuple[str, ...] = CORNERS
    centers: tuple[str, ...] = CENTERS
    dimensions: bool = False
    geometry: bool = False
    recorded: dict[str, Measurement] = field(default_factory=dict)
    corrected: dict[str, Measurement] = field(default_factory=dict)
    checks: dict[str, str] = field(default_factory=dict)
    fit: BoardFit | None = None
    saved: bool = False


class GuidedCalibration:
    """Wizard state shared by Qt and HTTP, bound to Teach's current geometry."""

    def __init__(self, directory: Path, teach: TeachController, connect_emulator):
        self.directory = directory
        self.teach = teach
        self.connect_emulator = connect_emulator
        self.drafts: dict[str, Draft] = {}

    @property
    def profile(self):
        return self.teach.profile

    @property
    def draft(self):
        return self.drafts.setdefault(self.teach.signature, Draft())

    @property
    def folder(self):
        return self.directory / self.profile.configuration.lower() / self.teach.signature

    @property
    def sites(self):
        return (*chess.SQUARE_NAMES, *self.profile.deposit_sites, *REFERENCES)

    def step_sites(self):
        draft = self.draft
        return {3: draft.corners, 4: draft.centers, 6: chess.SQUARE_NAMES, 7: chess.SQUARE_NAMES,
                8: self.profile.deposit_sites, 9: tuple(REFERENCES)}.get(draft.step, ())

    def nominal(self, site: str, *, fitted: bool = True) -> Point:
        if site in REFERENCES:
            return self.profile.home_xyz
        fit = self.draft.fit
        profile = fit.board if fitted and fit and site in chess.SQUARE_NAMES else self.profile
        x, y, z = profile.site_xyz(site)
        return x, y, z + REFERENCE_HEIGHT_MM

    def target(self, site: str) -> Point:
        draft = self.draft
        if draft.step in (3, 4):
            return self.nominal(site, fitted=False)
        sample = draft.corrected.get(site) or draft.recorded.get(site)
        return sample.tcp_mm if sample else self.nominal(site)

    def select_stage_site(self):
        allowed = self.step_sites()
        if allowed:
            self.draft.site = next((site for site in allowed if site not in self.draft.recorded), allowed[0])

    def references(self):
        return {site: self.draft.recorded[site] for site in self.draft.corners + self.draft.centers
                if site in self.draft.recorded}

    def acknowledge(self):
        if self.draft.step == 1:
            self.draft.dimensions = True
        elif self.draft.step == 2:
            self.draft.geometry = True
        else:
            raise MotionError("La conferma è disponibile nei passaggi delle dimensioni e della geometria.")

    def next_step(self):
        draft = self.draft
        step = draft.step
        if step == 1 and not draft.dimensions or step == 2 and not draft.geometry:
            raise MotionError("Conferma i dati del passaggio prima di proseguire.")
        if step in (3, 4):
            missing = [site for site in self.step_sites() if site not in draft.recorded]
            if missing:
                raise MotionError("Riferimenti mancanti · " + ", ".join(missing))
        if step == 5 and draft.fit is None:
            raise MotionError("Stima il piano prima di generare le posizioni candidate.")
        if step == 10 and not draft.saved:
            raise MotionError("Salva il profilo prima di aprire il rapporto finale.")
        draft.step = min(step+1, len(STEPS)-1)
        self.select_stage_site()

    def capture(self, *, correction: bool, confirmed: bool):
        draft = self.draft
        if draft.step not in (3, 4, 7, 8, 9) or draft.site not in self.step_sites():
            raise MotionError("Seleziona un riferimento nel passaggio di acquisizione o correzione.")
        if correction and draft.step in (3, 4):
            raise MotionError("Registra il riferimento. Le correzioni individuali seguono la stima.")
        chosen = draft.corrected if correction or draft.step == 7 else draft.recorded
        site = draft.site
        if site in chosen and not confirmed:
            raise MotionError("Conferma la sostituzione della posa salvata nel passaggio.")
        pose = self.teach.read_emulated_pose()
        expected = self.nominal(site, fitted=draft.step not in (3, 4))
        spacing = self.profile.square_mm if site in chess.SQUARE_NAMES else self.profile.tray_pitch_mm
        if site not in REFERENCES and (dist(pose.tcp[:2], expected[:2]) > .45*spacing
                                       or abs(pose.tcp[2]-expected[2]) > REFERENCE_HEIGHT_MM/2):
            raise MotionError("Il feedback è troppo distante dal punto selezionato. Controlla casella e quota.")
        chosen[site] = Measurement(pose.tcp, pose.joints)
        draft.checks.pop(site, None)
        draft.saved = False
        if draft.step in (3, 4):
            draft.fit = None
            draft.checks.clear()
            remaining = [item for item in self.step_sites() if item not in draft.recorded]
            if remaining:
                draft.site = remaining[0]
        return f"{site} · {'correzione virtuale salvata' if chosen is draft.corrected else 'riferimento emulato registrato'}."

    def rows(self):
        draft = self.draft
        for site in self.sites:
            sample = draft.corrected.get(site) or draft.recorded.get(site)
            source = ("corretta" if site in draft.corrected else "registrata" if sample
                      else "calcolata" if site not in chess.SQUARE_NAMES or draft.fit else "mancante")
            tcp = sample.tcp_mm if sample else self.nominal(site) if source != "mancante" else None
            surface = (*tcp[:2], tcp[2]-REFERENCE_HEIGHT_MM) if tcp is not None and site not in REFERENCES else None
            yield dict(site=site, source=source, tcp_mm=tcp, surface_mm=surface,
                       check=draft.checks.get(site), joints_rad=sample.joints_rad if sample else None)

    def report(self, rows):
        draft = self.draft
        fit = draft.fit
        return dict(
            registered=sum(row["source"] in ("registrata", "corretta") for row in rows),
            verified=sum(row["check"] == "" for row in rows),
            missing=[row["site"] for row in rows if row["source"] == "mancante" or
                     (row["site"] in (*draft.corners, *draft.centers, *REFERENCES)
                      and row["source"] == "calcolata")],
            unchecked=[row["site"] for row in rows if row["source"] != "mancante" and row["check"] is None],
            unrecorded_deposits=[site for site in self.profile.deposit_sites
                                if site not in draft.recorded and site not in draft.corrected],
            invalid={row["site"]: row["check"] for row in rows if row["check"]},
            precision=dict(
                geometric_delta_mm=(max(dist(self.profile.square_xyz(sq), fit.board.square_xyz(sq))
                                        for sq in chess.SQUARES) if fit else None),
                calibration_residual_rms_mm=fit.rms_mm if fit else None,
                emulated_target_delta_mm={row["site"]: dist(row["tcp_mm"], self.nominal(row["site"]))
                                          for row in rows if row["joints_rad"] is not None},
                physical_position_error_mm=None, robot_repeatability_mm=None, gripper_error_mm=None,
                physical_calibration_error_mm=None))

    def mapping(self, *, calibrated=False):
        draft = self.draft
        rows = list(self.rows())
        return dict(version=1, configuration=self.profile.configuration, scene_signature=self.teach.signature,
                    source="virtual", physical_calibrated=False, reference_height_mm=REFERENCE_HEIGHT_MM,
                    saved_profile=calibrated,
                    step=draft.step, site=draft.site, corners=draft.corners, centers=draft.centers,
                    dimensions=draft.dimensions, geometry=draft.geometry,
                    recorded={site: asdict(value) for site, value in draft.recorded.items()},
                    corrected={site: asdict(value) for site, value in draft.corrected.items()},
                    checks=draft.checks, fit=draft.fit.mapping() if draft.fit else None, positions=rows,
                    report=self.report(rows))

    def snapshot(self):
        draft = self.draft
        rows = list(self.rows())
        return dict(configuration=self.profile.configuration, signature=self.teach.signature, step=draft.step,
                    site=draft.site, allowed=self.step_sites(),
                    target=self.target(draft.site) if draft.site in self.step_sites() else None,
                    dimensions=draft.dimensions, geometry=draft.geometry,
                    board_mm=self.profile.board_mm, square_mm=self.profile.square_mm,
                    board_origin=self.profile.a1, robot_origin=self.profile.arm_origin,
                    yaw_deg=self.profile.yaw_deg, safe_z=self.profile.safe_z,
                    first=self.profile.first_tray_capacity, deposit_count=len(self.profile.deposit_sites),
                    corners=draft.corners, centers=draft.centers, rows=rows, report=self.report(rows),
                    fit=draft.fit.mapping() if draft.fit else None, saved=draft.saved,
                    busy=self.teach.robot.busy, mm=self.teach.mm, deg=self.teach.deg)

    def save(self, *, final: bool):
        if final and self.draft.fit is None:
            raise MotionError("Stima il piano prima di salvare il profilo.")
        self.folder.mkdir(parents=True, exist_ok=True)
        filename = f"profilo-{time_ns()}.json" if final else "progresso.json"
        write_json(self.folder / filename, self.mapping(calibrated=final or self.draft.saved))
        if final:
            self.draft.saved = True
        return "Profilo virtuale salvato come nuova revisione." if final else "Progresso salvato."

    def resume(self, *, confirmed=False):
        sources = list(self.folder.glob("profilo-*.json"))
        progress = self.folder / "progresso.json"
        if progress.is_file():
            sources.append(progress)
        if not sources:
            raise MotionError("Nessun progresso salvato per questa geometria. Le revisioni precedenti sono conservate.")
        path = max(sources, key=lambda source: source.stat().st_mtime_ns)
        with path.open(encoding="utf-8") as stream:
            raw = stream.read(MAX_FILE_BYTES+1)
        if len(raw) > MAX_FILE_BYTES:
            raise MotionError("Profilo di calibrazione troppo grande.")
        try:
            data = json.loads(raw)
            if (data["version"] != 1 or data["source"] != "virtual" or data["physical_calibrated"] is not False
                    or data["configuration"] != self.profile.configuration
                    or data["scene_signature"] != self.teach.signature):
                raise MotionError("Profilo virtuale incompatibile con questa geometria.")
            if type(data["step"]) is not int or data["step"] not in range(len(STEPS)) or data["site"] not in self.sites:
                raise ValueError
            corners, centers = reference_sites(data["corners"], data["centers"])
            draft = Draft(data["step"], data["site"], corners, centers, data["dimensions"] is True,
                          data["geometry"] is True)
            robot = self.teach.robot
            for name in ("recorded", "corrected"):
                samples = getattr(draft, name)
                for site, measurement in data[name].items():
                    if site not in self.sites:
                        raise ValueError
                    pose = checked_pose(robot.model, self.profile, measurement["joints_rad"], robot.clear)
                    if dist(pose.tcp, point(measurement["tcp_mm"])) > .001:
                        raise MotionError("Coordinate e angoli incompatibili nel profilo salvato.")
                    samples[site] = Measurement(pose.tcp, pose.joints)
            if data["fit"] is not None:
                refs = {site: draft.recorded[site] for site in corners+centers}
                draft.fit = estimate_board(self.profile, refs)
            for site, outcome in data["checks"].items():
                if site not in self.sites or not isinstance(outcome, str):
                    raise ValueError
                draft.checks[site] = outcome
            draft.saved = data["saved_profile"] is True and draft.fit is not None
        except MotionError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as error:
            raise MotionError("Progresso di calibrazione JSON non valido.") from error
        current = self.draft
        if not confirmed and any(
                any(getattr(draft, name).get(site) != value for site, value in getattr(current, name).items())
                for name in ("recorded", "corrected")):
            raise MotionError("Conferma la sostituzione delle pose della sessione prima di riprendere.")
        self.drafts[self.teach.signature] = draft
        if self.step_sites() and draft.site not in self.step_sites():
            self.select_stage_site()
        return "Calibrazione virtuale ripresa."

    def dispatch(self, action, fields):
        draft = self.draft
        robot = self.teach.robot
        if action == "stop":
            return self.teach.dispatch(action, {})
        if robot.busy:
            raise MotionError("Attendi il completamento del movimento virtuale oppure arrestalo.")
        if action in ("start", "resume"):
            self.connect_emulator()
            if action == "resume":
                return self.resume(confirmed=fields.get("replace") == "1")
            if draft.step is None:
                draft.step = 0
            return "Calibrazione virtuale avviata."
        if draft.step is None:
            raise MotionError("Inizia o riprendi la calibrazione.")
        if action == "next":
            self.next_step()
        elif action == "previous":
            draft.step = max(0, draft.step-1)
            self.select_stage_site()
        elif action == "confirm":
            self.acknowledge()
            return f"{STEPS[draft.step]} · dati confermati."
        elif action == "references":
            if draft.step not in (2, 3, 4):
                raise MotionError("Imposta i riferimenti durante la verifica della geometria o l'acquisizione.")
            corners, centers = reference_sites(fields.get("corners", " ".join(draft.corners)).lower().replace(",", " ").split(),
                                               fields.get("centers", " ".join(draft.centers)).lower().replace(",", " ").split())
            if (corners, centers) != (draft.corners, draft.centers):
                draft.corners, draft.centers = corners, centers
                draft.fit = None
                draft.checks.clear()
                draft.saved = False
                self.select_stage_site()
        elif action == "select":
            site = fields.get("site")
            if site not in self.step_sites():
                raise MotionError("Postazione non disponibile in questo passaggio.")
            draft.site = site
        elif action == "fit":
            if draft.step != 5:
                raise MotionError("La stima si esegue nel passaggio del piano.")
            refs = self.references()
            if len(refs) != len(draft.corners) + len(draft.centers):
                raise MotionError("Registra tutti i riferimenti selezionati prima della stima.")
            draft.fit = estimate_board(self.profile, refs)
            draft.checks.clear()
            draft.saved = False
            return f"Stimate 64 posizioni candidate · residuo RMS {draft.fit.rms_mm:.2f} mm."
        elif action == "read":
            pose = self.teach.read_emulated_pose()
            xyz = " / ".join(f"{value:.2f}" for value in pose.tcp)
            joints = " / ".join(f"{degrees(angle):.1f}°" for angle in pose.joints)
            return f"Feedback emulato XYZ · {xyz} mm. Articolazioni · {joints}."
        elif action in ("record", "correct", "move", "static", "verify"):
            site = fields.get("site", draft.site)
            if site not in self.step_sites():
                raise MotionError("Seleziona una postazione valida per questo passaggio.")
            draft.site = site
            if action in ("record", "correct"):
                return self.capture(correction=action == "correct", confirmed=fields.get("replace") == "1")
            target = self.target(site)
            if action == "static":
                try:
                    robot.set_static_pose(target)
                except MotionError as error:
                    draft.checks[site] = f"Posa statica · {error}"
                    draft.saved = False
                    raise
                return f"{site} · posa statica preparata. Verificati i limiti e gli ingombri della posa."
            targets = robot.approach_targets(target)
            if action == "move":
                try:
                    robot.cartesian(*targets)
                except MotionError as error:
                    draft.checks[site] = str(error)
                    draft.saved = False
                    raise
                return f"{site} · avvicinamento virtuale avviato."
            if draft.step not in (6, 7, 8, 9):
                raise MotionError("La verifica individuale del percorso segue la generazione delle posizioni candidate.")
            if dist(robot.arm_pose.tcp, target) < .01:
                raise MotionError("Sposta il braccio prima di verificare un percorso verso questa posa.")
            try:
                robot.plan_cartesian(*targets)
            except MotionError as error:
                draft.checks[site] = str(error)
                draft.saved = False
                raise
            draft.checks[site] = ""
            draft.saved = False
            return f"{site} · traiettoria individuale verificata virtualmente dalla posa corrente."
        elif action.startswith(("xyz:", "joint:")) or action in ("open", "close"):
            return self.teach.dispatch(action, {key: fields[key] for key in ("mm", "deg") if key in fields},
                                       routed_jog=True)
        elif action in ("save-progress", "save-profile"):
            if action == "save-profile" and draft.step < 10:
                raise MotionError("Raggiungi il passaggio di salvataggio del profilo.")
            return self.save(final=action == "save-profile")
        else:
            raise MotionError("Operazione di calibrazione sconosciuta.")
        return STEPS[draft.step]
