"""The Hobie 16: closed solids, the published dimensions, and the checks it was not fitted to."""
import numpy as np
import pytest

from onedesign import hydrostatics as hs
from onedesign import spec
from onedesign.boats import hobie16
from onedesign.geometry.rigging import polyline_length
from onedesign.geometry.sails import edge_lengths, surface_area
from test_provenance import _script


@pytest.fixture(scope="module", params=["upwind", "downwind"])
def boat(request):
    return hobie16.build(request.param)


@pytest.fixture(scope="module")
def up():
    return hobie16.build("upwind", crew=False)


@pytest.fixture(scope="module")
def drawn():
    return _script("hobie16_from_drawings").result()


def test_solids_are_closed(boat):
    for n, m in {**boat.solids, **boat.crew_meshes()}.items():
        assert m.is_watertight and m.volume > 0, n


def test_published_dimensions(up):
    q, b = up.spec.q, up.hull.bounds
    assert b[1, 0] == pytest.approx(q("hull.loa"), abs=0.005)                  # the rudders hang aft of x = 0
    assert b[1, 1] - b[0, 1] == pytest.approx(q("hull.beam"), abs=0.015)
    assert np.linalg.norm(up.points["masthead"] - up.points["mast_foot"]) == pytest.approx(q("rig.mast_length"), abs=1e-6)
    assert up.plans["main"].area == pytest.approx(q("sails.main_area"), rel=0.01)
    assert up.plans["jib"].area == pytest.approx(q("sails.jib_area"), rel=0.01)


def test_floats_where_published(up):
    """Nothing is fitted to the draft, so this checks the hulls."""
    q = up.spec.q
    assert up.derived["draft"]["value"] == pytest.approx(q("hull.draft"), abs=0.02)
    h = hs.at(up.hull, 0.0, q("hull.water_density"))
    assert h["displacement"] == pytest.approx(q("hull.displacement_design"), rel=1e-3)
    assert h["lwl"] == pytest.approx(q("hull.lwl"), abs=0.2)
    assert h["draft"] == pytest.approx(q("hull.draft_rudders_down"), abs=0.08)


def test_hulls_are_asymmetric_and_mirrored(up):
    port, stbd = sorted(up.hull.split(), key=lambda m: -m.volume)[:2]
    assert port.volume == pytest.approx(stbd.volume, rel=1e-3)
    assert port.center_mass[1] == pytest.approx(-stbd.center_mass[1], abs=1e-3)
    L = up.lines
    for x in (1.5, 2.5, 3.5):
        assert float(L.ins(x)) > float(L.out(x)) + 0.03                         # fuller inboard, flatter outboard


def test_sails_keep_their_size(boat):
    for n in ("main", "jib"):
        e, w = edge_lengths(boat.sails[n]), boat.spec.q(f"sails.{n}")
        assert e["luff"] == pytest.approx(w["luff"], abs=0.02) and e["foot"] == pytest.approx(w["foot"], abs=0.03)
        assert surface_area(boat.sails[n]) == pytest.approx(boat.plans[n].area, rel=0.04)


def test_rigging(up):
    q = up.spec.q
    for n, wire, slack in (("shroud_port", "rig.shroud_length", 0.15), ("bridle_port", "rig.bridle_length", 0.20)):
        assert 0 < polyline_length(up.rigging[n]["path"]) - q(wire) < slack     # the wire and its adjuster


def test_crew(boat):
    q, c = boat.spec.q, boat.crew
    assert len(c) == q("crew.count") and sum(m.mass for m in c.values()) == pytest.approx(q("crew.min_weight"), abs=0.05)
    assert all(m.centre[1] < -0.8 for m in c.values())                          # to windward
    assert all(m.mesh.bounds[0, 2] > 0.3 for m in c.values())                   # clear of the water, and not through the trampoline
    if boat.configuration == "upwind":
        assert all(m.centre[1] < -q("hull.beam") / 2 - 0.7 for m in c.values()) and "trapeze_helm" in boat.rigging


def test_readings_reproduce_the_lines(drawn):
    li, q = spec.load("hobie16").lines_raw, spec.load("hobie16").q
    P = np.array([[np.nan if v is None else v for v in r] for r in li["plan"]["breadth"]], float)
    assert np.allclose(drawn["plan"], P, atol=6e-4, equal_nan=True)
    assert np.allclose(drawn["section"], li["front"]["section"], atol=6e-4)
    assert drawn["keel_y"] == pytest.approx(q("hull.centre_y"), abs=0.002)
    assert drawn["mast_rake"] == pytest.approx(q("rig.mast_rake"), abs=0.1)
    assert drawn["boom_length"] == pytest.approx(q("rig.boom_length"), abs=0.01)
    for k, v in q("frame.crossbar_x").items():
        assert drawn["frame"][f"{k}_x"] == pytest.approx(v, abs=0.002)
    for s in ("main", "jib"):
        for k, v in q(f"sails.{s}").items():
            assert drawn[s][k] == pytest.approx(v, abs=0.002)


def test_the_drawing_is_to_scale(drawn):
    """Only the hull's length sets its scale."""
    q = spec.load("hobie16").q
    assert drawn["mast_length"] == pytest.approx(q("rig.mast_length"), rel=0.012)
    assert drawn["battens"] == pytest.approx(q("sails.battens"), abs=0.07)
    ends = drawn["gunwale"][-1, 1] + drawn["gunwale"][0, 1]
    assert ends == pytest.approx(q("hull.floor_to_bow") + q("hull.floor_to_stern"), abs=0.02)


def test_hull_against_a_photograph(up):
    r = _script("hobie16_hull_against_1971_photo").solve(up)
    assert r["outline_rms_m"].max() < 0.015
