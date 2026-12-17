"""The J/105's checks against its sources."""

from __future__ import annotations

import math

import numpy as np

from .. import hydrostatics as hs
from ..checks import Check
from ..geometry import sails as sl
from . import j105 as J

LEAD = 11340.0  # kg/m3


def alt(spec, name, source):
    """A quantity's alternative value from a given source."""
    for a in spec[name].alternatives:
        if a.get("source") == source:
            return a["value"]
    raise KeyError(f"{name} has no alternative from {source}")


def run(boat_up, boat_down=None) -> tuple[list[Check], dict]:
    spec = boat_up.spec
    q = spec.q
    L = boat_up.lines
    hull = boat_up.hull
    C: list[Check] = []
    stats = {}

    # ------------------------------------------------------------------ hull, construction
    lo, hi = hull.bounds
    C.append(Check("hull.loa", "length overall (hull)", hi[0] - lo[0], q("hull.loa"), "m", "construction", "jboats_specs", 0.005))
    C.append(Check("hull.beam", "greatest beam", hi[1] - lo[1], q("hull.beam"), "m", "construction", "jboats_specs", 0.01))
    dwl = hs.at(hull, 0.0, J.RHO_SEA)
    stats["dwl"] = dwl
    C.append(Check("hull.draft", "draft at the DWL", dwl["draft"], q("hull.draft"), "m", "construction", "jboats_specs", 0.005))
    C.append(Check("hull.displacement_design", "displacement at the DWL", dwl["displacement"], q("hull.displacement_design"),
                   "kg", "fitted", "jboats_specs", 0.005))

    # ------------------------------------------------------------------ hull, independent
    C.append(Check("hull.lwl", "waterline length at the DWL", dwl["lwl"], q("hull.lwl"), "m", "check", "jboats_specs", 0.03))
    dl = (q("hull.displacement_design") / 1016.05) / (0.01 * dwl["lwl"] / 0.3048) ** 3
    C.append(Check("hull.dl", "displacement / length ratio (long tons, ft)", dl, 135, "", "check", "jboats_specs", 0.10,
                   "with the model's LWL"))
    light = J.lightship_gm(spec, hull)
    stats["lightship"] = light
    C.append(Check("hull.draft_lightship", "draft at the ORC lightship displacement (3891 kg)", light["draft"],
                   alt(spec, "hull.draft", "orc_od_2026"), "m", "check", "orc_od_2026", 0.02))
    C.append(Check("hull.wetted_area_lightship", "wetted area, lightship", light["wetted_area"], q("hull.wetted_area_lightship"),
                   "m2", "check", "orc_od_2026", 0.05))
    C.append(Check("hull.immersion_lightship", "immersion, lightship", light["immersion_kg_per_mm"], q("hull.immersion_lightship"),
                   "kg/mm", "check", "orc_od_2026", 0.05))
    C.append(Check("hull.gm_lightship", "GM, lightship (RM x 57.3 / displacement)", light["gm"], J.orc_gm(spec), "m",
                   "fitted", "orc_od_2026", 0.01))
    # ORC freeboards at its stations (measured from the bow of its 10.570 m LOA, lightship flotation)
    x_bow_orc = q("hull.loa")
    for name, station, fb in (("forward", 0.966, 1.096), ("aft", 10.056, 0.763)):
        x = x_bow_orc - station
        model_fb = float(boat_up.monohull.top(x)) - light["z"]
        C.append(Check(f"hull.freeboard_{name}", f"freeboard {name} ({station} m aft of the bow), lightship", model_fb, fb, "m",
                       "fitted", "orc_od_2026", 0.01, "the traced sheer is brought to these (hull.sheer_correction); ORC's stations taken from our bow"))
    # the drawing's own sea line: what it would weigh there
    zs = L.sea_line_z
    sea = hs.at(hull, zs, J.RHO_SEA)
    C.append(Check("drawing.sea_line", "displacement at the profile drawing's own waterline", sea["displacement"], None, "kg",
                   "info", "jboats_drawings", note=f"{zs * 1000:.0f} mm above the DWL"))
    # keel volume against the lead ballast
    fin, blb = boat_up.appendages["fin"], boat_up.appendages["bulb"]
    zroot = float(L.keel["leading_edge"][0, 1])
    keel_vol = float(hs.below(fin, zroot)["volume"] + blb.volume)
    C.append(Check("keel.lead", "keel (fin below the hull and bulb) volume x lead density", keel_vol * LEAD,
                   [q("hull.ballast"), None], "kg", "check", "jboats_specs", note="the keel must hold the 1542 kg of lead"))

    # ------------------------------------------------------------------ rig
    P = boat_up.points
    mf = L.mast["front"][np.argsort(L.mast["front"][:, 1])]
    mast_front_drawn = float(np.interp(P["mast_front_sheer"][2], mf[:, 1], mf[:, 0], left=None))
    if P["mast_front_sheer"][2] < mf[0, 1]:  # below the traced line: extend it along its own slope
        slope = (mf[-1, 0] - mf[0, 0]) / (mf[-1, 1] - mf[0, 1])
        mast_front_drawn = float(mf[0, 0] + (P["mast_front_sheer"][2] - mf[0, 1]) * slope)
    C.append(Check("rig.J_drawing", "J measured on the profile drawing", P["stem_head"][0] - mast_front_drawn, q("rig.J"), "m",
                   "check", "jboats_specs", 0.02, "the model places the mast by the published J"))
    C.append(Check("rig.BAS_drawing", "boom above the sheer on the profile drawing", float(L.boom["gooseneck"][1])
                   - P["mast_front_sheer"][2], q("rig.BAS"), "m", "check", "orc_od_2026", 0.05))
    C.append(Check("rig.sprit_drawing", "bowsprit end forward of the mast on the drawing", float(L.sprit["tip"][0]) - P["mast_front_sheer"][0],
                   q("rig.TPS"), "m", "check", "orc_od_2026", 0.03, "the model places it by TPS"))
    frac = q("rig.I") / (P["masthead"][2] - P["mast_front_sheer"][2])
    C.append(Check("rig.fraction", "forestay height / masthead height above the sheer", frac, [0.80, 0.92], "", "check",
                   "jboats_specs", note="a fractional rig"))
    C.append(Check("rig.sa100", "100 % sail area, I J / 2 + P E / 2", q("rig.I") * q("rig.J") / 2 + q("rig.P") * q("rig.E") / 2,
                   53.60, "m2", "check", "jboats_specs", 0.01))

    # ------------------------------------------------------------------ sails
    pm = boat_up.plans["main"]
    m = q("sails.main")
    C.append(Check("sails.main.area", "mainsail area (flat)", pm.area, 34.05, "m2", "check", "orc_od_2026", 0.03,
                   "from the class maxima; ORC measured"))
    cl = pm.outline[1]
    C.append(Check("sails.main.leech", "mainsail leech, head point to clew point (ERS)", float(np.hypot(pm.luff - cl[0], cl[1])),
                   [None, m["leech"] + 1e-6], "m", "check", "class_rules_2026", note=f"rule 6.4.2; {pm.leech_length:.2f} m along the roached leech"))
    pj = boat_up.plans["jib"]
    j = q("sails.jib")
    C.append(Check("sails.jib.area", "jib area (flat)", pj.area, 25.34, "m2", "check", "orc_od_2026", 0.03))
    clew = pj.outline[1]
    C.append(Check("sails.jib.lp", "jib LP (clew to the luff)", float(clew[1]), 4.14, "m", "check", "orc_od_2026", 0.02))
    # hollow leech: the half-leech point lies inside the straight line clew - aft head point
    head = np.array([j["luff"], j["top_width"]])
    mid = pj.outline[len(pj.outline) // 2]
    line_v = clew[1] + (head[1] - clew[1]) * (mid[0] - clew[0]) / (head[0] - clew[0])
    C.append(Check("sails.jib.hollow", "jib leech hollow at mid height (inside the straight leech)", float(line_v - mid[1]),
                   [0.0, None], "m", "check", "class_rules_2026", note="rule 6.5.5"))
    if boat_down is not None and "spinnaker" in boat_down.plans:
        sp = q("sails.spinnaker")
        slu, sle, sf, shw = sp["luff"], sp["leech"], sp["foot"], sp["half_width"]
        sa = (slu + sle) * 0.25 * sf + (shw - 0.5 * sf) * (sle + slu) / 3
        C.append(Check("sails.spinnaker.class_area", "spinnaker area by the class formula", sa, [None, 89.0 * 1.0015], "m2", "check",
                       "class_rules_2026", note="rule 6.6.2 (ORC rates 89.10)"))
        pts = boat_down.sails["spinnaker"]
        e = sl.edge_lengths(pts)
        C.append(Check("sails.spinnaker.leech_3d", "spinnaker leech as built (3D)", e["leech"], sle, "m", "construction", "orc_od_2026", 0.01))
        mid = pts.shape[0] // 2
        C.append(Check("sails.spinnaker.half_width_3d", "spinnaker half width as built (across the cloth at mid height, as measured flat)",
                       float(np.sum(np.linalg.norm(np.diff(pts[mid], axis=0), axis=1))), shw, "m", "fitted", "orc_od_2026", 0.01,
                       f"straight across in flight: {float(np.linalg.norm(pts[mid, -1] - pts[mid, 0])):.2f} m"))
        C.append(Check("sails.spinnaker.foot_3d", "spinnaker foot as built (3D)", e["foot"], sf, "m", "construction", "orc_od_2026", 0.01))
        C.append(Check("sails.spinnaker.luff_3d", "spinnaker luff as built (3D)", e["luff"], slu, "m", "construction", "orc_od_2026", 0.01))
        C.append(Check("sails.spinnaker.surface", "spinnaker surface area as built", sl.surface_area(pts), 89.10, "m2", "fitted",
                       "orc_od_2026", 0.005, "ORC's rated area taken as the cloth's"))
    for name in ("main", "jib"):
        if name in boat_up.sails:
            e = sl.edge_lengths(boat_up.sails[name])
            C.append(Check(f"sails.{name}.luff_3d", f"{name} luff as built (3D)", e["luff"], q(f"sails.{name}")["luff"], "m",
                           "construction", "class_rules_2026", 0.005))
    return C, stats


# fleet-wind-shadow (windshadow/classes.py and solvers/openfoam/details.py at commit fd0aa45) and sailrl
# (sailrl/boats/cfd_geometry.py and j105.py at commit 3792a37): their J/105, against this one.
def old_comparison(boat_up, boat_down, stats):
    q = boat_up.spec.q
    P = boat_up.points
    sheer = P["mast_front_sheer"][2]
    sprit = P["bowsprit_tip"][0] - P["stem_head"][0]
    sp = q("sails.spinnaker")
    return [
        ("transom", "reverse, raked 33 deg (drawing)", "near-plumb, 1.51 m wide (j105_hull v2)", "fleet-wind-shadow's"),
        ("displacement used for the boat", "3515 kg design (hull fit); 3891 kg lightship (ORC, class minimum 3890)", "3515 kg", "3891 kg"),
        ("GM", f"{stats['lightship']['gm']:.2f} m (ORC RM, fitted)", "1.1 m (estimate: generic keelboat)", "1.521 m"),
        ("underwater hull, keel, rudder", "modelled: canoe body fitted to 3515 kg, keel from drawing, rudder from class offsets",
         "not modelled (the CFD domain starts at the sea)", "lumped coefficients"),
        ("sheer at the mast above the DWL", f"{sheer:.2f} m", "1.00 m (estimate)", "1.00 m"),
        ("boom (main tack) above the sheer", f"{q('rig.BAS'):.3f} m (ORC BAS; drawing 1.54)", "1.00 m (estimate)", "1.00 m"),
        ("masthead above the DWL", f"{P['masthead'][2]:.2f} m", "14.65 m", "14.65 m"),
        ("mast section", "0.164 x 0.101 m, tapered (ORC)", "round, radius 0.06 m", "round, radius 0.06 m"),
        ("jib foot / area", f"{q('sails.jib')['foot']:.2f} m / {boat_up.plans['jib'].area:.1f} m2 (class max; ORC 25.34)", "3.90 m / 22.84 m2", "3.90 m / 22.84 m2"),
        ("main area", f"{boat_up.plans['main'].area:.1f} m2 (class max; ORC 34.05)", "32.65 m2", "32.65 m2"),
        ("spinnaker luff / leech / foot / half width", f"{sp['luff']} / {sp['leech']} / {sp['foot']} / {sp['half_width']} m (ORC class sample)",
         "14.49 / 11.90 / 7.01 / 7.01 m (2001 class limits)", "fleet-wind-shadow's"),
        ("spinnaker class area", "89.1 m2 (limit 89, since 2003)", "74.5 m2 (limit 77, 2001 rules)", "74.5 m2"),
        ("bowsprit beyond the stem", f"{sprit:.2f} m (ORC TPS - J)", "1.55 m (generic sprit scaled)", "1.55 m"),
    ]
