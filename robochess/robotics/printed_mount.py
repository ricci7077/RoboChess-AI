"""Rigid virtual correction of a printed Overhead robot mount."""
from dataclasses import dataclass
from math import cos, isfinite, radians, sin


@dataclass(frozen=True)
class MountCorrection:
    tilt_deg: float = 0.
    axis_azimuth_deg: float = 0.
    height_offset_mm: float = 0.
    grip_lift_mm: float = 0.

    def __post_init__(self):
        if (not all(type(v) in (float, int) and isfinite(v)
                    for v in (self.tilt_deg, self.axis_azimuth_deg, self.height_offset_mm, self.grip_lift_mm))
                or not 0. <= self.tilt_deg < 90. or self.grip_lift_mm < 0.):
            raise ValueError("Correzione virtuale della base Overhead non valida.")

    def transforms(self, origin):
        """Return the nominal-to-world point mapping and its inverse."""
        ox, oy, oz = origin
        c, s = cos(radians(self.axis_azimuth_deg)), sin(radians(self.axis_azimuth_deg))
        ct, st = cos(radians(self.tilt_deg)), sin(radians(self.tilt_deg))
        shifted_z = oz + self.height_offset_mm

        def rotate(point, z_before, z_after, sine):
            x, y, z = point
            x, y, z = x - ox, y - oy, z - z_before
            parallel = c*x + s*y
            normal = -s*x + c*y
            rotated = ct*normal - sine*z
            return ox+c*parallel-s*rotated, oy+s*parallel+c*rotated, z_after+sine*normal+ct*z

        return (lambda point: rotate(point, oz, shifted_z, st),
                lambda point: rotate(point, shifted_z, oz, -st))
