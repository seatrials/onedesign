"""The Boston Whaler 280 Outrage: closed solids, the published dimensions, and the readings it is built from."""
import math

import numpy as np
import pytest

from onedesign import spec
from onedesign.boats import outrage280
from test_provenance import _script


@pytest.fixture(scope="module")
def boat():
    return outrage280.build()


@pytest.fixture(scope="module")
def readings():
    return _script("outrage280_from_spec_sheet").result()


def test_solids_are_closed(boat):
    for n, m in boat.solids.items():
        assert m.is_watertight and m.volume > 0, n


def test_published_dimensions(boat):
    q, h = boat.spec.q, boat.hull.bounds
    assert h[1, 0] - h[0, 0] == pytest.approx(q("hull.loa"), abs=0.01)
    assert h[1, 1] - h[0, 1] == pytest.approx(q("hull.beam"), abs=0.02)
    assert -h[0, 2] == pytest.approx(q("hull.draft"), abs=0.005)
    assert boat.solids["hardtop"].bounds[1, 2] == pytest.approx(q("hull.bridge_clearance"), abs=0.01)
    assert boat.solids["radar"].bounds[1, 2] == pytest.approx(q("hull.bridge_clearance_radar"), abs=0.01)
    for e in ("engine_port", "engine_starboard"):
        assert -boat.solids[e].bounds[0, 2] == pytest.approx(q("hull.draft_engines_down"), abs=0.01)
    y, z = boat.monohull.section(0.5)[4]
    assert math.degrees(math.atan2(z + q("hull.draft"), y)) == pytest.approx(q("hull.deadrise"), abs=0.1)


def test_draft_at_the_published_weights(boat):
    """Nothing is fitted to the weights, so this checks the hull. The sheet does not say at which load she draws 22 in: it
    must lie between the published loaded weight and that with the maximum load aboard."""
    d, q = {k: v["value"] for k, v in boat.derived.items()}, boat.spec.q
    assert q("hull.weight_loaded") < d["displacement"] < q("hull.weight_loaded") + q("hull.maximum_load")
    assert d["draft_tested"] == pytest.approx(q("hull.draft"), abs=0.03)
    assert 0.33 < d["cg_x"] / 8.53 < 0.42 and 0.6 < d["gm"] < 1.5


def test_side_areas_are_the_models(boat):
    for k in ("lateral_area_above", "lateral_area_below"):
        assert boat.derived[k]["value"] == pytest.approx(boat.spec.q(f"hull.{k}"), rel=0.02)


def test_readings_reproduce_the_lines(readings):
    S = spec.load("outrage280").lines_raw["profile"]
    assert readings["info"]["rms_px"] < 2.5
    assert np.allclose(readings["deck_height"], S["deck"], atol=0.006)
    assert np.allclose(readings["rail"][::-1][:, [0, 2]], S["rail"], atol=0.006)
    assert np.allclose(readings["stem"][::-1][:, [0, 2]], S["stem"], atol=0.006)
    P = readings["points"]
    assert P["helmsman_eye"][[0, 2]] == pytest.approx(S["helmsman_eye"], abs=0.01)
    assert P["windscreen_foot"][[0, 2]] == pytest.approx(S["windscreen"]["foot"], abs=0.01)
    assert P["windscreen_top"][[0, 2]] == pytest.approx(S["windscreen"]["top"], abs=0.01)
    assert P["seat_back_top"][2] == pytest.approx(S["seat_back_top_z"], abs=0.01)
    assert (P["cowl_top"][2] + P["far_cowl_top"][2]) / 2 == pytest.approx(S["cowl_top_z"], abs=0.02)
    assert readings["platform"][2] == pytest.approx(S["platform_z"], abs=0.01)


def test_independent_readings(readings):
    """Not used in the camera's solution: the plan's own beam, and the cockpit sole against the interior freeboard."""
    q = spec.load("outrage280").q
    assert 2 * readings["half_breadth"][:, 1].max() == pytest.approx(q("hull.beam"), rel=0.01)
    assert readings["sole"] == pytest.approx(q("deck.sole_height"), abs=0.1)
    assert readings["deck_height"][0, 1] - q("hull.interior_freeboard") == pytest.approx(q("deck.sole_height"), abs=0.01)


def test_helmsman_stands_on_the_sole(boat):
    c = boat.crew["helm"]
    assert c.mesh.is_watertight and c.mesh.bounds[0, 2] == pytest.approx(boat.spec.q("deck.sole_height"), abs=0.01)
    assert abs(c.joints["neck_top"][2] - boat.spec.q("helm.eye_height")) < 0.25
