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
    cl = p.outline[1] + [0, ilca.spec.q("rig.mast_section")["bottom"]["od"] / 2 + 0.035]      # from the front of the luff sleeve
    assert math.hypot(p.luff - cl[0], cl[1]) == pytest.approx(m["leech"], abs=0.005)
    e = sails.edge_lengths(ilca.sails["main"])
    assert e["luff"] == pytest.approx(m["luff"], abs=0.01)
    foot = np.linalg.norm(ilca.sails["main"][0, -1] - ilca.sails["main"][0, 0])                  # straight, tack to clew
    assert foot + ilca.spec.q("rig.mast_section")["bottom"]["od"] / 2 + 0.035 == pytest.approx(m["foot"], abs=0.02)


def test_ilca_curve_is_in_the_luff(ilca):
    """The rule's widths, less the class diagram's small leech round, leave a luff round close to the diagram's own
    (0.155, 0.217, 0.160 m, measured on it and not given to the builder); the flown leech is nearly straight."""
    r = ilca.plans["main"].luff_round(np.array([0.25, 0.5, 0.75]))
    assert r == pytest.approx([0.155, 0.217, 0.160], abs=0.04)
    flat = ilca7.build("upwind", trim={"main": [0, 0]}, crew=False).sails["main"][:, -1]
    ch = flat[-1] - flat[0]
    out = np.linalg.norm(np.cross(flat - flat[0], ch), axis=1) / np.linalg.norm(ch)
    assert out.max() < 0.20


def test_vang_bends_mast_and_holds_boom():
    b = ilca7.build("upwind", trim={"main": {"sheet": [9, 19], "vang": 0.0}})
    c = b.controls["main"]
    assert c["natural_boom_angle"] > 0 and abs(c["boom_angle"]) < 0.05 and c["mast_bend"] > 0
    free = ilca7.build("upwind", trim={"main": [9, 19]})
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


# ------------------------------------------------------------------------- positions against the sources

def _cut(mesh, z):
    """The mesh's horizontal sections at height z: a list of (N, 3) loops."""
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    return [] if s is None else list(s.discrete)


def _near(loops, x):
    e = min(loops, key=lambda e: abs((e[:, 0].min() + e[:, 0].max()) / 2 - x))
    return e[:, 0].min(), e[:, 0].max(), (e[:, 1].min() + e[:, 1].max()) / 2


def test_ilca_rudder_follows_drawing(ilca):
    """The blade's leading edge lies on the traced one all the way down; chord and rake meet the class diagram."""
    li = ilca7.Lines(ilca.spec)
    le = li.m([[499.9, 727.8], [504.2, 740.2], [508.4, 750.8]])          # lines.yaml profile.rudder, below the head
    for x, z in le:
        te, fwd, _ = _near(_cut(ilca.hull, z), x)
        assert fwd == pytest.approx(x, abs=0.01), z
    a, b = (_near(_cut(ilca.hull, z), -0.2) for z in (-0.25, -0.40))
    rake = math.atan2(a[1] - b[1], 0.15)
    assert (a[1] - a[0]) * math.cos(rake) == pytest.approx(ilca.spec.q("rudder.chord"), abs=0.005)
    assert math.degrees(rake) >= 90 - ilca.spec.q("rudder.max_angle_to_head")      # at most 78 deg to the head
    aft = ilca.hull.vertices[ilca.hull.vertices[:, 2] < -0.45]
    assert aft[aft[:, 0] < 0][:, 0].min() == pytest.approx(-0.366, abs=0.03)        # traced tip's trailing corner


def test_ilca_daggerboard_to_rules(ilca):
    q = ilca.spec.q
    sw = math.radians(q("daggerboard.sweep"))
    a, b = (_near(_cut(ilca.hull, z), 2.0) for z in (-0.25, -0.65))
    assert (a[1] - a[0]) * math.cos(sw) == pytest.approx(q("daggerboard.chord"), abs=0.005)
    assert math.atan2(a[1] - b[1], 0.40) == pytest.approx(sw, abs=0.01)
    assert _near(_cut(ilca.hull, -q("hull.draft_canoe") - 0.01), 2.07)[1] >= q("daggerboard.x_leading_edge_at_hull") - 0.01
    depth = -q("hull.draft_canoe") - ilca.hull.vertices[:, 2].min()
    assert depth == pytest.approx(q("daggerboard.span_below_keel_line") * math.cos(sw), abs=0.005)


def test_ilca_upwind_rig_on_drawing(ilca):
    """Boom level and the sail's head over the drawing's (lines.yaml profile.sail head_luff), fore and aft."""
    assert abs(ilca.controls["main"]["boom_angle"]) < 0.1
    head = ilca7.Lines(ilca.spec).m([[219.0, 14.1]])[0]
    assert ilca.points["main_head"][0] == pytest.approx(head[0], abs=0.05)
    assert ilca.points["main_head"][2] == pytest.approx(head[1], abs=0.10)


@pytest.mark.parametrize("cfg", ["foiling_upwind", "hullborne"])
def test_f50_foils_where_sourced(cfg):
    """Struts' mid-chords at board.x and rudder.x, chords and depths as sourced, elbows outboard of the hulls."""
    b = f50.build(cfg, crew=False)
    h, q = b.solids["hull"], b.spec.q
    c = b.spec.configurations[cfg]
    if c["heel"]:
        T = b.heeled(-c["heel"]).solids["hull"]
        h = T
    ride = c.get("ride_height", -c.get("draft", 0.0))
    port = [e for e in _cut(h, ride - 1.0) if e[:, 1].mean() > 0]
    te, le, y = _near(port, 7.9)
    assert (te + le) / 2 == pytest.approx(q("board.x"), abs=0.01)
    assert le - te == pytest.approx(q("board.chord"), abs=0.01)
    y_elbow = q("hull.beam_platform") / 2 + q("board.elbow_outboard")
    yx = q("hull.centre_y") + q("board.y_exit")
    assert y == pytest.approx(yx + (y_elbow - yx) / q("board.depth_below_hull"), abs=0.02)
    te, le, y = _near(port, 0.62)
    assert (te + le) / 2 == pytest.approx(q("rudder.x"), abs=0.01)
    assert le - te == pytest.approx(q("rudder.chord"), abs=0.01)
    assert y == pytest.approx(q("hull.centre_y"), abs=0.01)
    low = h.vertices[(h.vertices[:, 0] > 7) & (h.vertices[:, 1] > 0)]
    assert ride - low[:, 2].min() == pytest.approx(q("board.depth_below_hull"), abs=0.03)
    aft = h.vertices[h.vertices[:, 0] < 1.2]
    assert ride - aft[:, 2].min() == pytest.approx(q("rudder.depth_below_hull"), abs=0.03)


def test_f50_floats_at_its_weight():
    """Hull-borne, the platform displaces the boat and the six crew it carries."""
    from onedesign import hydrostatics as hs
    b = f50.build("hullborne")
    m = b.spec.q("hull.weight_sailing") + sum(c.mass for c in b.crew.values())
    assert hs.at(b.solids["hull"], 0.0, 1025)["displacement"] == pytest.approx(m, rel=0.01)
    assert b.spec.configurations["hullborne"]["draft"] == b.spec.q("hull.draft_hullborne")


@pytest.mark.parametrize("cid", ["ilca7", "f50"])
def test_sail_structure_is_for_renders_only(cid):
    from onedesign import render, sailstructure
    b = {"ilca7": ilca7, "f50": f50}[cid].build(crew=False)
    extra = sailstructure.meshes(b)
    assert extra and set(extra) <= set(render.boat_meshes(b)) and not set(extra) & set(b.meshes())
    for got in sailstructure.lines(b).values():
        for _, p in got:
            assert p.min() >= 0 and p.max() <= 1


@pytest.mark.parametrize("cfg", ["foiling_upwind", "foiling_downwind", "hullborne"])
def test_f50_platform_is_one_body(cfg):
    assert f50.build(cfg, crew=False).solids["hull"].body_count == 1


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


def test_f50_crew_fit_in_the_hull():
    """Nobody's legs come through the hull's side, and no two of the crew overlap."""
    import itertools
    import trimesh
    b = f50.build("hullborne")
    crew, cy = b.crew, b.spec.q("hull.centre_y")
    deck = b.points["transom_starboard"][2]
    for n, c in crew.items():
        assert c.mesh.is_watertight and c.mesh.body_count == 1, n
        low = c.mesh.vertices[c.mesh.vertices[:, 2] < deck - 0.15]
        assert not len(low) or abs(low[:, 1] + cy).max() < b.spec.q("hull.width") / 2 + 0.03, n
    for (n, c), (k, d) in itertools.combinations(crew.items(), 2):
        assert trimesh.boolean.intersection([c.mesh, d.mesh], engine="manifold").volume < 1e-4, (n, k)


def test_crew_follows_heel():
    from onedesign.boats import ilca7
    b = ilca7.build("upwind")
    h = b.heeled(10)
    c0, c1 = b.crew["sailor"].centre, h.crew["sailor"].centre
    assert c1[2] > c0[2]          # windward (-y) side rises when heeled to leeward


def test_f50_wing_has_four_flaps():
    """Five control arms, four flaps: the flap's angle breaks at the joints and nowhere else."""
    kw = dict(crew=False)
    spec = f50.build("foiling_upwind", **kw).spec
    joints = spec.q("wing.flap_joints")
    assert len(joints) + 1 == spec.q("wing.flap_segments") == 4
    even = f50.build("foiling_upwind", trim=dict(flap=[16.0, 10.0]), **kw)
    span = spec.q("wing.heights")["w24"]
    five = f50.build("foiling_upwind", trim=dict(flap=[16.0] + [16.0 - 6.0 * h / span for h in joints] + [10.0]), **kw)
    assert np.allclose(even.solids["flap"].vertices, five.solids["flap"].vertices, atol=1e-6)   # five in line = two
    bent = f50.build("foiling_upwind", trim=dict(flap=[16.0, 16.0, 16.0, 16.0, 0.0]), **kw)
    flat = f50.build("foiling_upwind", trim=dict(flap=[16.0, 16.0]), **kw)
    a = np.radians(-even.heel) if getattr(even, "heel", 0) else 0.0
    up = np.array([0, -np.sin(a), np.cos(a)])
    d = np.linalg.norm(bent.solids["flap"].vertices - flat.solids["flap"].vertices, axis=1)
    h = (flat.solids["flap"].vertices - flat.points["wing_foot"]) @ up
    assert d[h < joints[-1] + 0.01].max() < 1e-6 < d[h > joints[-1] + 1.0].max()                # only the top flap moved
    assert bent.solids["flap"].is_watertight
    with pytest.raises(ValueError):
        f50.build("foiling_upwind", trim=dict(flap=[1.0, 2.0, 3.0]), **kw)


def test_ilca7_hiking_reach():
    """The limit is Day's (2017) rule for the 1.829 m, 80 kg sailor; the drawn posture is inside it."""
    b = ilca7.build("upwind")
    reach = b.spec.q("crew.hiking_reach_max")
    assert abs(reach - 0.95 * 0.55 * 1.829) < 0.01
    (sailor,) = b.crew.values()
    assert 0.8 * reach < -sailor.centre[1] < reach
