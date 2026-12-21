"""Data for the side-by-side comparison page (docs/comparison/): outlines in metres and the key figures, each with
its kind and source. Run: python -m onedesign.compare  (writes docs/comparison/data.json)

The J/105 is drawn from the built model; the ILCA 7 and F50 from their traced drawings and class
quantities, converted to the class frame (x forward of the transom, z up from the waterline)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import yaml
from shapely.geometry import Polygon
from shapely.ops import unary_union

from . import spec as specmod
from .checks import jsonable

REPO = Path(__file__).resolve().parents[2]


def _poly(p):
    return [[round(float(x), 3), round(float(z), 3)] for x, z in p]


def _item(kind, pts, label=None, closed=True, part=None):
    return dict(kind=kind, pts=_poly(pts), label=label, closed=closed, part=part)


def _q(s, name, value=None, unit=None, label=None, note=None):
    q = s[name]
    return dict(label=label or name, value=q.value if value is None else value, unit=unit if unit is not None else q.unit,
                kind=q.kind, source=q.source, note=note)


def _outline_xz(mesh):
    tri = mesh.vertices[mesh.faces][:, :, [0, 2]]
    polys = [Polygon(t) for t in tri if Polygon(t).area > 1e-9]
    u = unary_union(polys).buffer(0.002).buffer(-0.002)
    g = max(u.geoms, key=lambda a: a.area) if hasattr(u, "geoms") else u
    return np.array(g.simplify(0.01).exterior.coords)


def _sail_outline(pts):
    p = np.concatenate([pts[:, 0], pts[-1], pts[::-1, -1], pts[0, ::-1]])
    return p[:, [0, 2]]


def j105():
    from .boats import j105 as B
    s = specmod.load("j105")
    up, dn = B.build("upwind"), B.build("downwind_a2")
    prof = [_item("model", _outline_xz(up.hull), "hull, keel, rudder", part="hull"),
            _item("model", _outline_xz(up.solids["mast"]), part="spar"),
            _item("model", _outline_xz(up.solids["boom"]), part="spar"),
            _item("model", _outline_xz(dn.solids["bowsprit"]), part="spar"),
            _item("model", _sail_outline(up.sails["main"]), "main", part="sail"),
            _item("model", _sail_outline(up.sails["jib"]), "jib", part="sail"),
            _item("model", _sail_outline(dn.sails["spinnaker"]), "A2 spinnaker", part="kite")]
    L = up.monohull
    xs = np.linspace(0, L.length, 120)
    hb = L.half_breadth(xs)
    plan = [_item("model", np.c_[np.r_[xs, xs[::-1]], np.r_[hb, -hb[::-1]]], "deck edge", part="hull")]
    mh = up.points["masthead"][2]
    figs = [
        _q(s, "hull.loa", label="length overall"),
        _q(s, "hull.lwl", label="waterline length"),
        _q(s, "hull.beam", label="beam"),
        _q(s, "hull.draft", label="draft"),
        _q(s, "hull.displacement_lightship", label="weight sailing (boat, no crew)", note="ORC measured; J/Boats quotes 3515 kg"),
        _q(s, "crew.max_weight", label="crew (maximum)"),
        dict(label="upwind sail area", value=53.6, unit="m2", kind="published", source="jboats_specs", note="main + 100 % foretriangle (ORC measured main 34.05 + jib 25.34)"),
        dict(label="downwind sail area", value=89.1, unit="m2", kind="certificate", source="orc_od_2026", note="asymmetric spinnaker"),
        dict(label="rig top above the water", value=round(float(mh), 2), unit="m", kind="model", source="class_rules_2026", note="masthead, from ORC and class rig dimensions"),
        _q(s, "hull.ballast", label="ballast"),
        _q(s, "hull.rm_per_degree", label="righting moment per degree"),
    ]
    return dict(id="j105", name="J/105", s=s, profile=prof, plan=plan, figures=figs, waterline=0.0,
                built=True, note="Drawn from the built model: hull fitted to 3515 kg and ORC's GM; sails from the class maxima.")


def _lines(cid):
    return yaml.safe_load((REPO / "src/onedesign/data" / cid / "lines.yaml").read_text())


def ilca7():
    s = specmod.load("ilca7")
    li = _lines("ilca7")
    P = li["profile"]
    c = P["calibration"]
    k = s.q("hull.loa") / (c["x_stern_px"] - c["x_bow_px"])
    dwl_px = c["keel_bottom_px"] - s.q("hull.draft_canoe") / k

    def m(pts):
        p = np.asarray(pts, float)
        return np.c_[(c["x_stern_px"] - p[:, 0]) * k, (dwl_px - p[:, 1]) * k]

    hull = np.r_[m(P["keel_line"]), m(P["sheer"])[::-1], m(P["transom"])[::-1]]
    deck = m(P["deck_crown"])
    prof = [_item("drawing", hull, "hull", part="hull"),
            _item("drawing", np.r_[deck, m(P["sheer"])], closed=True, part="hull"),
            _item("drawing", m(P["daggerboard"]), "daggerboard", part="hull"),
            _item("drawing", m(P["rudder"]), "rudder", part="hull")]
    # rig, from the class rules: mast heel below the deck, gooseneck 0.945 up the mast, sail luff 5.12 from the tack
    mx = s.q("deck.mast_x")
    deck_z = float(m([[c["x_stern_px"] - mx / k, 671.9]])[0, 1])  # deck at the mast (lines.yaml mast centre)
    heel = deck_z - s.q("rig.mast_step_depth")
    rake = np.radians(s.q("rig.mast_rake"))
    up_ = np.array([-np.sin(rake), np.cos(rake)])
    base = np.array([mx, heel])
    top = base + up_ * (s.q("rig.masthead_z") - heel) / np.cos(rake)
    prof.append(_item("estimate", [base, top], "mast (heel depth estimated)", closed=False, part="spar"))
    sail = s.q("sails.main")
    tack = base + up_ * s.q("rig.gooseneck_height_on_mast") + np.array([0, 0.05])
    head = tack + up_ * sail["luff"]
    a, b, d = sail["foot"], sail["leech"], sail["luff"]
    ang = np.arccos((a * a + d * d - b * b) / (2 * a * d))
    rot = lambda v, t: np.array([v[0] * np.cos(t) - v[1] * np.sin(t), v[0] * np.sin(t) + v[1] * np.cos(t)])
    clew = tack + rot(up_, ang) * a
    # the leech's small round, a quadratic through its middle (class diagram); the rest of the class widths is luff round
    mid_l = (tack + head) / 2
    chord = head - clew
    nrm = np.array([chord[1], -chord[0]]) / np.linalg.norm(chord)
    nrm *= np.sign(np.dot(nrm, (clew + head) / 2 - mid_l))
    roach = s.q("sails.main_shape")["leech_round"][1]
    t = np.linspace(0, 1, 30)[:, None]
    ctrl = (clew + head) / 2 + nrm * 2 * roach
    leech = (1 - t) ** 2 * clew + 2 * (1 - t) * t * ctrl + t ** 2 * head
    prof.append(_item("rule", np.r_[[tack], leech, [tack]], "MKII sail (class maxima)", part="sail"))
    boom_end = tack + rot(up_, np.radians(88)) * s.q("rig.boom_length_max")
    prof.append(_item("rule", [tack, boom_end], closed=False, part="spar"))
    D = li["deck"]["calibration"]
    kl = s.q("hull.loa") / (D["stern_px"] - D["bow_px"])
    kb = s.q("hull.beam") / D["beam_px"]
    hb = np.asarray(li["deck"]["half_breadth"], float)
    x, y = (D["stern_px"] - hb[:, 0]) * kl, hb[:, 1] * kb
    plan = [_item("drawing", np.c_[np.r_[x, x[::-1]], np.r_[y, -y[::-1]]], "deck edge", part="hull")]
    figs = [
        _q(s, "hull.loa", label="length overall"),
        _q(s, "hull.lwl", label="waterline length"),
        _q(s, "hull.beam", label="beam"),
        dict(label="draft", value=0.785, unit="m", kind="rule",
             source="ilca_rules_diagrams", note="board down: about 0.78 m below the keel line at 17 deg sweep (canoe body 0.102 m)"),
        _q(s, "boat.weight_rigged", label="weight sailing (boat, no crew)"),
        _q(s, "crew.sailor_weight", label="crew (typical, one sailor)", note="one sailor, typically 75-85 kg; no class limit"),
        _q(s, "sails.main_area", label="upwind sail area"),
        dict(label="downwind sail area", value=7.06, unit="m2", kind="published", source="ilca_handbook_2024", note="the same single sail"),
        _q(s, "rig.masthead_z", label="rig top above the water", note="from an estimated mast-step depth"),
        dict(label="ballast", value=0, unit="kg", kind="published", source="ilca_handbook_2024", note="none: the sailor hikes"),
        dict(label="righting moment per degree", value=None, unit="", kind="estimate", source=None, note="crew-weight dependent; not published"),
    ]
    return dict(id="ilca7", name="ILCA 7", s=s, profile=prof, plan=plan, figures=figs, waterline=0.0, built=False,
                note="Drawn from the traced Wikimedia side view (hull, foils) and the class rules (spars, MKII sail); "
                     "plan from the class deck diagram. Not drawn from the built model.")


def f50():
    s = specmod.load("f50")
    li = _lines("f50")
    P, R = li["profile"], li["rig"]
    c = P["calibration"]
    k = s.q("hull.loa") / (c["x_bow_px"] - c["x_stern_px"])
    ride = float(np.mean(s.q("flight.ride_height")))

    def m(pts):
        p = np.asarray(pts, float)
        return np.c_[(p[:, 0] - c["x_stern_px"]) * k, (c["hull_bottom_px"] - p[:, 1]) * k + ride]

    hull = np.r_[m(P["keel_line"]), m(P["sheer"])[::-1]]
    prof = [_item("drawing", hull, "hull", part="hull")]
    # appendages, published depths below the hull bottom; board.x and rudder.x are mid-chords
    bx, bc, bd = s.q("board.x"), s.q("board.chord"), s.q("board.depth_below_hull")
    prof.append(_item("published", [[bx - bc / 2, ride], [bx + bc / 2, ride], [bx + bc / 2, ride - bd], [bx - bc / 2, ride - bd]], "board", part="hull"))
    rx, rc, rd = s.q("rudder.x"), s.q("rudder.chord"), s.q("rudder.depth_below_hull")
    prof.append(_item("published", [[rx - rc / 2, ride], [rx + rc / 2, ride], [rx + rc / 2, ride - rd], [rx - rc / 2, ride - rd]], "rudder", part="hull"))
    # wing: traced planform, placed by the (estimated) step position and foot height
    rc_ = R["calibration"]
    kz = s.q("wing.heights")["w24"] / (rc_["wing_foot_px"] - rc_["wing_tip_px"])
    kx = 0.04853
    sx = s.q("wing.step_x")
    sheer_z = float(np.interp(sx, *m(P["sheer"]).T))
    foot_z = sheer_z + s.q("wing.foot_above_sheer")
    lx, ly = rc_["le_foot_px"]

    def w(pts):
        p = np.asarray(pts, float)
        return np.c_[sx + (p[:, 0] - lx) * kx, foot_z + (ly - p[:, 1]) * kz]

    W = R["wing"]
    wing = np.r_[w(W["leading_edge"])[::-1], w(W["trailing_edge"])]
    prof.append(_item("drawing", wing, "24 m wing", part="sail"))
    prof.append(_item("drawing", w(W["element_split"]), closed=False, part="seam"))
    J = s.q("jib.dims_24")
    tack = np.array([sx + J["tack_ahead_of_wing_le"], sheer_z + 0.3])
    head_z = foot_z + J["head_above_wing_foot"]
    head = np.array([tack[0] - np.sqrt(J["luff"] ** 2 - (head_z - tack[1]) ** 2), head_z])
    clew = tack - np.array([J["foot"], 0.0])
    prof.append(_item("drawing", [tack, head, clew], "jib", part="sail"))
    prof.append(_item("estimate", [[s.q("platform.bowsprit")["from_x"], sheer_z + 0.3], [s.q("platform.bowsprit")["tip_x"], sheer_z + 0.3]],
                      closed=False, part="spar"))
    # plan: two hulls, estimated width and shape, on the published platform beam
    L, cy, hw = s.q("hull.loa"), s.q("hull.centre_y"), s.q("hull.width") / 2
    tab = np.asarray(s.q("hull.half_breadth"), float)
    xs = np.linspace(0, 1, 60)
    h = np.interp(xs, tab[:, 0], tab[:, 1]) * hw
    plan = []
    for side in (1, -1):
        plan.append(_item("estimate", np.c_[np.r_[xs, xs[::-1]] * L, side * cy + np.r_[h, -h[::-1]]], "hull" if side > 0 else None, part="hull"))
    for nm in ("front_beam", "aft_beam"):
        x0, ch = s.q(f"platform.{nm}_x"), s.q(f"platform.{nm}_chord")
        plan.append(_item("estimate", [[x0, -cy], [x0 + ch, -cy], [x0 + ch, cy], [x0, cy]], part="spar"))
    bs = s.q("platform.bowsprit")
    plan.append(_item("estimate", [[bs["from_x"], 0], [bs["tip_x"], 0]], closed=False, part="spar"))
    figs = [
        _q(s, "hull.loa", label="length overall"),
        dict(label="waterline length", value=None, unit="m", kind="estimate", source=None, note="none when foiling; hull-borne not published"),
        _q(s, "hull.beam_overall", label="beam", note="including foils; platform 8.47 m"),
        dict(label="draft", value=round(bd - ride, 2), unit="m", kind="published", source="rockwool_flight_2023",
             note="foiling: board 1.90 m below a hull riding 1.1-1.24 m up; hull-borne 2.4 m (AC50)"),
        _q(s, "hull.weight_sailing", label="weight sailing (boat, no crew)"),
        _q(s, "crew.max_weight", label="crew (maximum)", note="5-6 sailors"),
        dict(label="upwind sail area", value=round(106.5 + s.q("jib.area_24"), 1), unit="m2", kind="estimate", source=None,
             note=f"24 m wing 106.5 (the AC50's, Seahorse) + jib {s.q('jib.area_24')} (measured on a photograph)"),
        dict(label="downwind sail area", value=round(106.5 + s.q("jib.area_24"), 1), unit="m2", kind="estimate", source=None, note="the same; no spinnaker"),
        dict(label="rig top above the water", value=round(foot_z + 24, 2), unit="m", kind="estimate", source="sailgp_f50_page",
             note="24 m wing on a foot placed by estimate, foiling at 1.17 m"),
        dict(label="ballast", value=0, unit="kg", kind="published", source="wikipedia_f50", note="none"),
        dict(label="righting moment per degree", value=None, unit="", kind="estimate", source=None, note="not published"),
    ]
    return dict(id="f50", name="SailGP F50", s=s, profile=prof, plan=plan, figures=figs, waterline=0.0, built=False,
                note=f"Foiling at {ride:.2f} m. Hull and wing traced from an unofficial Wikimedia sketch (hull and rig "
                     "calibrated separately); board and rudder depths published; plan shape estimated. Not drawn from the built model.")


def fws():
    """The earlier fleet-wind-shadow numbers the new data corrects (from each class's NOTES.md and the J/105 report)."""
    return {
        "j105": [["transom", "near-plumb", "reverse, raked 33 deg"], ["GM", "1.1 m", "1.52 m"],
                 ["boom above the deck", "1.00 m", "1.55 m"], ["masthead above the DWL", "14.65 m", "15.36 m"],
                 ["jib foot", "3.90 m", "4.45 m"], ["spinnaker class area", "74.5 m2 (2001 rules)", "89.1 m2"],
                 ["bowsprit beyond the stem", "1.55 m", "1.78 m"], ["keel and rudder", "not modelled", "modelled"]],
        "ilca7": [["mast length", "6.46 m", "6.16 m (overlap deducted)"], ["boom gooseneck above the water", "1.28 m", "about 0.87 m"],
                  ["masthead above the water", "6.40 m", "about 6.08 m"], ["canoe body depth", "0.16 m", "0.10 m (scanned hull)"],
                  ["sail leech", "5.81 m (no roach)", "5.555 m with roach"], ["daggerboard slot", "1.98-2.30 m aft of the bow", "1.82-2.13 m"]],
        "f50": [["ride height", "1.5 m", "1.10-1.24 m"], ["hull depth", "1.5 m", "1.25 m"],
                ["wing aft of the bows", "6.0 m", "7.4 m"], ["boards aft of the bows", "5.7 m", "7.1 m"],
                ["board below the sea, foiling", "2.6 m", "about 0.7 m"], ["jib tack", "1.5 m ahead of the bows", "about 1.4 m aft"],
                ["jib head above the wing foot", "about 17 m", "about 11 m"], ["wing area", "100 m2", "106.5 m2 (AC50)"]],
    }


def collect():
    boats = [j105(), ilca7(), f50()]
    old = fws()
    out = []
    for b in boats:
        s = b.pop("s")
        kinds = {}
        for q in s.quantities.values():
            kinds[q.kind] = kinds.get(q.kind, 0) + 1
        quantities = [dict(name=q.name, value=q.value, unit=q.unit, kind=q.kind, source=q.source,
                           note=" ".join((q.note or "").split())[:260]) for q in s.quantities.values()]
        sources = {k: dict(title=v.get("title"), url=v.get("url")) for k, v in s.sources.items()}
        out.append(dict(b, designer=s.raw.get("designer"), rig=s.raw.get("rig"), builder=s.raw.get("builder"),
                        kinds=kinds, quantities=quantities, sources=sources, fws=old[b["id"]]))
    return out


def main():
    data = collect()
    d = REPO / "docs" / "comparison"
    d.mkdir(parents=True, exist_ok=True)
    js = json.dumps(jsonable(data), separators=(",", ":"))
    (d / "data.json").write_text(js)
    page = (d / "template.html").read_text().replace("/*DATA*/", js.replace("</", "<\\/"))
    (d / "index.html").write_text(page)
    print(d / "index.html", len(page))


if __name__ == "__main__":
    main()
