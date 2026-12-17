"""The ILCA 7 and F50 builders: closed parts, sails to their measurements, sail controls and rigging."""

import math

import numpy as np
import pytest

from onedesign.boats import f50, ilca7
from onedesign.geometry import sails


@pytest.fixture(scope="module")
def ilca():
    return ilca7.build("upwind")


@pytest.fixture(scope="module")
def f():
    return f50.build("foiling_upwind")


def test_ilca_solids_closed(ilca):
    assert all(m.is_watertight for m in ilca.solids.values())


def test_ilca_volume_fitted(ilca):
    from onedesign import hydrostatics as hs
    assert hs.below(ilca.hull, 0.0)["volume"] == pytest.approx(ilca.spec.q("hull.volume_design"), rel=0.005)


def test_ilca_main_ers(ilca):
    """Luff and foot as built; the leech, head point to clew point (ERS), at its maximum."""
    m = ilca.spec.q("sails.main")
    p = ilca.plans["main"]
    cl = p.outline[1]
    assert math.hypot(p.luff - cl[0], cl[1]) == pytest.approx(m["leech"], abs=0.005)
    e = sails.edge_lengths(ilca.sails["main"])
    assert e["luff"] == pytest.approx(m["luff"], abs=0.01)
    assert e["foot"] == pytest.approx(m["foot"], abs=0.02)


def test_vang_bends_mast_and_holds_boom():
    b = ilca7.build("upwind", trim={"main": {"sheet": [9, 19], "vang": 0.0}})
    c = b.controls["main"]
    assert c["natural_boom_angle"] > 0 and abs(c["boom_angle"]) < 0.05 and c["mast_bend"] > 0
    free = ilca7.build("upwind")
    assert free.controls["main"]["mast_bend"] == 0.0
    assert b.points["masthead"][0] < free.points["masthead"][0]          # bent aft


def test_ilca_rigging(ilca):
    assert {"vang", "mainsheet", "traveller"} <= set(ilca.rigging)
    assert all(m.is_watertight for m in ilca.rigging_meshes().values())


def test_f50_solids_closed(f):
    assert all(m.is_watertight for m in f.solids.values())


def test_f50_jib_photo_measured(f):
    J = f.spec.q("jib.dims_24")
    e = sails.edge_lengths(f.sails["jib"])
    assert e["luff"] == pytest.approx(J["luff"], abs=0.02)
    assert e["foot"] == pytest.approx(J["foot"], rel=0.03)
    assert f.points["jib_head"][2] - f.points["wing_foot"][2] == pytest.approx(J["head_above_wing_foot"], abs=0.15)


def test_f50_rigging_to_hounds(f):
    fs = f.rigging["forestay"]["path"]
    assert np.allclose(fs[-1], f.points["hounds"], atol=1e-6)
    for side in ("port", "stbd"):
        assert np.allclose(f.rigging[f"shroud_{side}"]["path"][-1][[0, 2]], (f.points["hounds"] + [-0.4, 0, 0])[[0, 2]], atol=0.01)   # 2 deg of heel tilts the 0.12 m side offset


def test_heeled_carries_rigging(f):
    h = f.heeled(10.0)
    assert set(h.rigging) == set(f.rigging)
    assert not np.allclose(h.rigging["forestay"]["path"], f.rigging["forestay"]["path"])


# ------------------------------------------------------------------------------------------------ crew

import pytest


@pytest.mark.parametrize("mod,cfg,n", [("j105", "upwind", 5), ("ilca7", "upwind", 1), ("f50", "foiling_upwind", 6)])
def test_crew_separate_watertight_and_weighed(mod, cfg, n, tmp_path):
    import importlib
    import trimesh
    from onedesign import export
    from onedesign.geometry.crew import BODY_DENSITY, summary
    from onedesign.geometry.mesh import union
    B = importlib.import_module(f"onedesign.boats.{mod}")
    boat = B.build(cfg)
    assert len(boat.crew) == n
    solid = union(list(boat.solids.values()))
    for c in boat.crew.values():
        assert c.mesh.is_watertight
        assert c.mesh.volume <= c.mass / BODY_DENSITY * 1.02          # cut, never grown
        inter = trimesh.boolean.intersection([c.mesh, solid], engine="manifold")
        assert inter.volume < 1e-5                                   # no overlap with the boat
    s = summary(boat.crew)
    assert s["centre_of_mass"][1] < 0                               # crew to windward (-y) on starboard tack
    # never in the boat's own files; the print gets them as a second file
    info = export.cfd(boat, tmp_path / "cfd", sail_thickness=0.02)
    assert (tmp_path / "cfd" / "crew.stl").exists() and not any(p.startswith("crew") for p in info["parts"])
    pinfo = export.printable(boat, tmp_path / "print")
    assert pinfo["crew_file"].endswith("_crew.stl") and pinfo["watertight"]
    assert not B.build(cfg, crew=False).crew


def test_crew_follows_heel():
    from onedesign.boats import ilca7
    b = ilca7.build("upwind")
    h = b.heeled(10)
    c0, c1 = b.crew["sailor"].centre, h.crew["sailor"].centre
    assert c1[2] > c0[2]          # windward (-y) side rises when heeled to leeward
