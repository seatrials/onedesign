"""Every source file is recorded, and every number says where it comes from."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from onedesign import provenance

M = Path(__file__).resolve().parents[1] / "sources" / "measurements"


def _script(name):
    s = importlib.util.spec_from_file_location(name, M / f"{name}.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_every_source_and_number_is_accounted_for():
    assert provenance.problems() == []


def test_provenance_page_is_current():
    p = provenance.REPO / "docs" / "PROVENANCE.md"
    old = p.read_text()
    try:
        assert provenance.write().read_text() == old, "run python -m onedesign.provenance"
    finally:
        p.write_text(old)


def test_mast_rake_reading():
    from onedesign import spec
    r = _script("j105_drawing_rake").result()
    rake = spec.load("j105").q("rig.mast_rake")
    assert r["rake_front_deg"] == pytest.approx(rake, abs=0.1) and r["rake_aft_deg"] == pytest.approx(rake, abs=0.1)
    assert r["J_m"] == pytest.approx(4.12, abs=0.03)


def test_mast_bends_with_height_squared():
    m = _script("ilca7_mast_bend_from_adler_photo")
    u, d = m.BENCH[:, 0] / m.BENCH[-1, 0], m.BENCH[:, 1] / m.BENCH[-1, 1]
    assert abs(d - u**2).max() < 0.03                       # the bench test against the model's curve
    assert 0.65 < m.bend()["bend_m"] < 0.85                 # measured under sail


def test_new_photo_readings():
    joints = _script("f50_wing_joints").heights()
    for a, b in zip(*joints.values()):
        assert a == pytest.approx(b, abs=0.15)              # two boats, two photos
    x, gap, _, _ = _script("j105_bowsprit_from_two_photos").tip()
    assert x[2] == pytest.approx(1.04, abs=0.05) and gap < 0.06
    from onedesign import spec
    z = [v[0] for v in _script("j105_bowsprit_height").result(names=("j105_spin",)).values()]
    assert min(z) < spec.load("j105").q("rig.bowsprit_axis")["tip_z"] < max(z) and max(z) - min(z) < 0.2
    for h in joints.values():
        assert spec.load("f50").q("wing.flap_joints") == pytest.approx(h, abs=0.1)
    f50, r = spec.load("f50"), _script("f50_hull_width").result()
    width, plan = f50.q("hull.width"), np.array(f50.q("hull.half_breadth"))
    assert width == pytest.approx(r["back"][1], abs=0.06)
    for x, w in ((0.0, r["transom"]), r["front"], r["back"]):           # the model's hull where it was measured
        assert width * np.interp(x / f50.q("hull.loa"), plan[:, 0], plan[:, 1]) == pytest.approx(w, abs=0.06)
    assert f50.q("hull.centre_y") == pytest.approx((f50.q("hull.beam_platform") - width) / 2)


def test_whaler_speeds_are_as_printed():
    from onedesign import spec
    b = spec.load("outrage280")
    rpm, speed = zip(*b.q("performance.speed_at_rpm"))
    knots = (2.3, 4.7, 6.8, 7.8, 9.9, 13.4, 17.4, 21.8, 25.5, 31.0, 35.9, 40.5, 45.0, 48.2, 49.6)     # as printed
    assert list(speed) == pytest.approx([k * 0.51444 for k in knots], abs=0.006) and list(rpm) == sorted(rpm)
