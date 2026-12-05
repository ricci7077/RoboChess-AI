import csv
import io
from math import degrees

import pytest

from scripts.printed_joint_measurements import COLUMNS, fit_measurements


def test_joint_measurements_recover_independent_slopes_and_run_spread():
    rows = io.StringIO()
    writer = csv.writer(rows)
    writer.writerow(COLUMNS)
    for mode, run, slope in (("bending", "a", 2.e6), ("bending", "b", 4.e6), ("twisting", "a", 3.e5)):
        for angle in (.001, .002, .004):
            writer.writerow((mode, run, 125. + slope * angle, degrees(angle)))
    rows.seek(0)
    fits = fit_measurements(rows)
    assert fits["bending"]["median_nmm_rad"] == pytest.approx(3.e6)
    assert fits["bending"]["range_nmm_rad"] == pytest.approx([2.e6, 4.e6])
    assert fits["twisting"]["median_nmm_rad"] == pytest.approx(3.e5)
    assert fits["twisting"]["runs"][0]["moment_at_zero_nmm"] == pytest.approx(125.)
    assert fits["twisting"]["runs"][0]["rms_residual_nmm"] < 1.e-9


@pytest.mark.parametrize(("extra", "message"), [
    ("", "Mancano le misure per twisting"),
    ("twisting,a,1,1\ntwisting,a,2,1\n", "due rotazioni distinte"),
    ("twisting,a,2,1\ntwisting,a,1,2\n", "pendenza deve essere finita e positiva"),
    ("twisting,a,nan,1\n", "misure non valide"),
])
def test_joint_measurements_reject_unusable_input(extra, message):
    rows = io.StringIO(",".join(COLUMNS) + "\nbending,a,1,1\nbending,a,2,2\n" + extra)
    with pytest.raises(ValueError, match=message):
        fit_measurements(rows)
