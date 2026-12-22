"""The J/105 builds, is watertight, and still meets its sources."""

import numpy as np
import pytest

from onedesign import frames, spec
from onedesign.boats import j105, j105_checks


@pytest.fixture(scope="module")
def boats():
    return j105.build("upwind"), j105.build("downwind_a2")


@pytest.fixture(scope="module")
def checks(boats):
    C, stats = j105_checks.run(*boats)
    return {c.id: c for c in C}, stats


def test_every_class_loads():
    for cid in spec.available():
        s = spec.load(cid)
        assert s.quantities, cid


def test_solids_are_watertight(boats):
    for b in boats:
        for name, m in b.meshes(0.01).items():
            assert m.is_volume, (b.configuration, name)


def test_construction_and_fits_hold(checks):
    C, _ = checks
    for c in C.values():
        if c.role in ("construction", "fitted"):
            assert c.ok, (c.id, c.model, c.reference)


# Independent checks that pass today; a change that breaks one must be looked at, not the list edited.
PASSING = ["hull.lwl", "hull.dl", "hull.draft_lightship", "hull.wetted_area_lightship", "keel.lead", "rig.J_drawing",
           "rig.BAS_drawing", "rig.sprit_drawing", "rig.fraction", "rig.sa100", "sails.main.area", "sails.main.leech",
           "sails.jib.area", "sails.jib.lp", "sails.jib.hollow", "sails.spinnaker.class_area"]


@pytest.mark.parametrize("cid", PASSING)
def test_independent_checks(checks, cid):
    C, _ = checks
    assert C[cid].ok, (cid, C[cid].model, C[cid].reference)


def test_frames_round_trip():
    p = np.array([[1.0, 0.5, 2.0], [9.0, -1.0, -1.5]])
    assert np.allclose(frames.from_fleet_wind_shadow(frames.to_fleet_wind_shadow(p, 10.51, 0.02), 10.51, 0.02), p)
    assert np.allclose(frames.from_sailrl(frames.to_sailrl(p, 4.9), 4.9), p)


def test_bowsprit_leaves_the_starboard_topsides(boats):
    import trimesh
    b = next(v for v in boats if "bowsprit" in v.solids)
    sprit, hull = b.solids["bowsprit"], b.solids["hull"]
    assert b.points["bowsprit_tip"] == pytest.approx([12.29, 0.0, 1.15], abs=0.03)
    inside = trimesh.boolean.intersection([sprit, hull])
    assert sprit.is_watertight and inside.volume > 0
    assert 10.0 < inside.bounds[1, 0] < 10.4                                            # clear of the hull before the stem
    ex = b.spec.q("rig.bowsprit_axis")["exit"]
    assert ex[1] < -0.1 and ex[2] < float(b.monohull.top(ex[0])) - 0.054                # to starboard, under the deck edge


def test_mast_parallel_to_drawing(boats):
    """The mast's faces lean as drawn: both keep the same distance from the traced ones, within the pixel (17 mm)."""
    b = boats[0]
    for face, side in (("front", 1), ("aft", 0)):
        d = []
        for x, z in b.lines.mast[face]:
            v = b.solids["mast"].section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).vertices[:, 0]
            d.append((v.max() if side else v.min()) - x)
        assert np.ptp(d) < 0.035, (face, d)
        assert abs(np.mean(d)) < 0.08
