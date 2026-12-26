"""A local page that lays each model over the drawings it was traced from, and its renders over the photographs.

The drawings are third-party files kept out of the public repository (sources/MANIFEST.md), so the page is written to
out/drawings/index.html (ignored by git) and points at them in sources/. Run: python -m onedesign.drawings
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import numpy as np
import shapely
import yaml
from PIL import Image
from shapely.geometry import MultiPolygon, Polygon

from .boats import f50, hobie16, ilca7, j105

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "out" / "drawings"


def _silhouette(mesh, i, j, step=1):
    """Outline of the mesh projected onto axes (i, j), as a shapely geometry."""
    t = mesh.vertices[mesh.faces][:, :, [i, j]][::step]
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    t = t[area > 1e-10]
    return shapely.union_all(shapely.polygons(t)).buffer(0)


def _path(geom, f):
    """SVG path data of a shapely geometry, mapped by f: (N, 2) model -> (N, 2) pixels."""
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    d = []
    for p in polys:
        if p.is_empty or not isinstance(p, Polygon):
            continue
        for ring in [p.exterior, *p.interiors]:
            q = f(np.asarray(ring.coords))
            d.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in q) + "Z")
    return "".join(d)


def _line(pts, f, close=False):
    q = f(np.asarray(pts))
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in q) + ("Z" if close else "")


def _sail_outline(s):
    return np.vstack([s[0], s[:, -1], s[-1][::-1], s[:, 0][::-1]])


def _layers(boat, i, j, f, sails=True, solids=None):
    """SVG layers of the boat seen along the remaining axis, mapped into drawing pixels by f."""
    hull, spars, crew, sail = [], [], [], []
    for name, m in boat.solids.items():
        if solids is not None and name not in solids:
            continue
        (hull if name == "hull" else spars).append(_path(_silhouette(m, i, j), f))
    for m in boat.crew_meshes().values():
        crew.append(_path(_silhouette(m, i, j), f))
    if sails:
        for s in boat.sails.values():
            sail.append(_line(_sail_outline(s)[:, [i, j]], f, close=True))
    return dict(hull="".join(hull), spars="".join(spars), crew="".join(crew), sails="".join(sail))


TRACED = "traced from this drawing"


def _cross(shape, at, axis):
    """Where the line x = at (axis 0) or z = at (axis 1) crosses a silhouette: [(low, high), ...] along the other axis."""
    from shapely.geometry import LineString
    x0, z0, x1, z1 = shape.bounds
    ln = LineString([(at, z0 - 1), (at, z1 + 1)] if axis == 0 else [(x0 - 1, at), (x1 + 1, at)])
    got = shape.intersection(ln)
    k = 1 if axis == 0 else 0
    return [(min(c[k] for c in g.coords), max(c[k] for c in g.coords)) for g in getattr(got, "geoms", [got])
            if not g.is_empty and g.geom_type == "LineString"]


def _offsets(pts, model, side):
    """Signed model-minus-drawing offsets (m) at each drawn point (x, z in the model's frame).

    side fwd / aft: the model edge facing that way, at the same height (+ = the model is further forward);
    side top / mid / bottom: at the same x (+ = the model is higher). model: a silhouette, a polyline (N, 2), or z(x).
    Points level with nothing in the model are left out (and counted by the caller)."""
    out = []
    for x, z in np.asarray(pts, float):
        horizontal = side in ("fwd", "aft")
        if callable(model):
            out.append(float(model(x)) - z)
        elif isinstance(model, np.ndarray):
            o = np.argsort(model[:, 1])
            if model[o[0], 1] <= z <= model[o[-1], 1]:
                out.append(float(np.interp(z, model[o, 1], model[o, 0])) - x)
        else:
            hits = _cross(model, z if horizontal else x, 1 if horizontal else 0)
            if hits:
                lo, hi = min(h[0] for h in hits), max(h[1] for h in hits)
                e = {"fwd": hi, "top": hi, "aft": lo, "bottom": lo, "mid": (lo + hi) / 2}[side]
                out.append(e - (x if horizontal else z))
    return np.array(out)


def _row(part, pts, model, side, basis, why=""):
    d = _offsets(pts, model, side)
    words = ("forward", "aft") if side in ("fwd", "aft") else ("higher", "lower")
    return dict(part=part, d=d, n=len(pts), words=words, basis=basis, why=why)


def _point(part, model_xz, drawn_xz, basis, why=""):
    """A point has two offsets: fore and aft, and in height."""
    dx, dz = np.asarray(model_xz, float) - np.asarray(drawn_xz, float)
    return [dict(part=f"{part}, fore and aft", d=np.array([dx]), n=1, words=("forward", "aft"), basis=basis, why=why),
            dict(part=f"{part}, height", d=np.array([dz]), n=1, words=("higher", "lower"), basis=basis, why="")]


def _size(path):
    p = REPO / path
    if not p.exists():             # not redistributable: the size recorded with the lines traced from it
        from . import spec as specmod
        return next(b["size_px"] for i in ("j105", "ilca7", "f50", "hobie16") for b in specmod.load(i).lines_raw.values()
                    if isinstance(b, dict) and b.get("image") == path)
    if p.suffix == ".svg":
        import re
        t = p.read_text()[:2000]
        return float(re.search(r'width="([\d.]+)', t).group(1)), float(re.search(r'height="([\d.]+)', t).group(1))
    return Image.open(p).size


def _centred(boat_mod, configuration, sails):
    """The boat with every sail sheeted to the centreline (a side view or a drawing shows them flat), its other
    controls (vang, cunningham, outhaul) as the configuration sets them."""
    spec = boat_mod.build(configuration, crew=False).spec
    trim = {}
    for name in sails:
        t = spec.configurations[configuration]["trim"].get(name)
        trim[name] = {**t, "sheet": [0.0, 0.0]} if isinstance(t, dict) else [0.0, 0.0]
    return boat_mod.build(configuration, trim=trim)


def _comp(out, boat, title, image, layers, note, rows):
    out.append(dict(boat=boat, title=title, image=image, layers=layers, note=note, rows=rows))


def _j105(out):
    b = _centred(j105, "upwind", ["main", "jib"])
    L, D, q = b.lines, b.lines.prof, b.spec.q
    raw = b.spec.lines_raw
    P = raw["profile"]
    f = lambda v: np.column_stack([D.px(v[:, 0]), D.py(v[:, 1])])
    lay = _layers(b, 0, 2, f)
    lay["extra"] = _line([[0, 0], [L.loa, 0]], f)
    xz = lambda pts: np.asarray(D.xz(pts))
    fin, rud = (_silhouette(b.appendages[n], 0, 2) for n in ("fin", "rudder"))
    mast, boom = (_silhouette(b.solids[n], 0, 2) for n in ("mast", "boom"))
    rows = [
        _row("bottom of the hull", xz([p for p in P["keel_line"] if p[0] < 530]), b.monohull.keel, "bottom", TRACED),
        _row("sheer", xz(P["sheer"])[:-1], b.monohull.top, "top", "ORC's measured freeboards",
             "lowered about 0.1 m from the drawing to meet the ORC certificate (hull.sheer_correction)"),
        _row("keel, leading edge", xz(P["keel"]["leading_edge"]) + [0, 0.005], fin, "fwd", TRACED),
        _row("keel, trailing edge", xz(P["keel"]["trailing_edge"]) + [0, 0.005], fin, "aft", TRACED),
        _row("rudder, leading edge", xz(P["rudder"]["leading_edge"]) + [0, 0.02], rud, "fwd", "class rudder offsets"),
        _row("rudder, trailing edge", xz(P["rudder"]["trailing_edge"]) + [0, 0.02], rud, "aft", "class rudder offsets"),
        _row("mast, front face", xz(P["mast"]["front"]), mast, "fwd", "published J, ORC mast section; rake from this drawing",
             "parallel to the drawn mast; the drawing has it 4.06 m from the stem, J/Boats publish 4.12 and ORC 4.13"),
        _row("mast, aft face", xz(P["mast"]["aft"]), mast, "aft", "published J, ORC mast section; rake from this drawing"),
        *_point("bowsprit tip, extended", b.points["bowsprit_tip"][[0, 2]], xz([P["bowsprit"]["tip"]])[0], "ORC rig dimensions",
                "not shown in the figure: the model's sprit is retracted upwind"),
    ]
    rows[-1].update(basis="photographs and the larger drawing", why="photographs of three boats and J/Boats' larger drawing all put it 0.1 to 0.2 m below this one")
    _comp(out, "J/105", "Profile over the J/Boats profile drawing", P["image"], lay,
          "Scaled from LOA. Sails sheeted to the centreline. The image stops just above the boom, so it says nothing "
          "about the upper rig. The dashed line is the model's design waterline.", rows)
    cal = raw["deck"]["calibration"]
    f = lambda v: np.column_stack([cal["x_stern_px"] + v[:, 0] / L.loa * (cal["x_bow_px"] - cal["x_stern_px"]),
                                   cal["centreline_px"] - v[:, 1] * L.plan_scale])
    hb = np.asarray(raw["deck"]["half_breadth"], float)
    pts = np.column_stack([(hb[:, 0] - cal["x_stern_px"]) / (cal["x_bow_px"] - cal["x_stern_px"]) * L.loa, hb[:, 1] / L.plan_scale])
    row = _row("deck edge, half breadth", pts[2:-1], _silhouette(b.hull, 0, 1), "top", TRACED)
    row["words"] = ("wider", "narrower")
    _comp(out, "J/105", "Plan over the J/Boats deck drawing", raw["deck"]["image"],
          _layers(b, 0, 1, f, sails=False, solids=["hull"]), "The hull seen from above.", [row])


def _ilca7(out):
    b = _centred(ilca7, "upwind", ["main"])
    li, q = ilca7.Lines(b.spec), b.spec.q
    raw = b.spec.lines_raw
    P = raw["profile"]
    f = lambda v: np.column_stack([li.c["x_stern_px"] - v[:, 0] / li.k, li.dwl_px - v[:, 1] / li.k])
    lay = _layers(b, 0, 2, f)
    lay["extra"] = _line([[0, 0], [li.loa, 0]], f)
    board, rud = _silhouette(ilca7._daggerboard(b.spec), 0, 2), _silhouette(ilca7._rudder(b.spec, li), 0, 2)
    mast, boom = (_silhouette(b.solids[n], 0, 2) for n in ("mast", "boom"))
    luff = b.sails["main"][:, 0][:, [0, 2]]
    R, S = P["rudder"], P["sail"]
    # the drawn luff: the cubic of the SVG's sail path, tack to head
    t = np.linspace(0.05, 0.95, 19)[:, None]
    B = np.array([S["tack"], [161.8, 220.6], S["head_luff"], S["head_luff"]], float)
    drawn_luff = li.m((1 - t) ** 3 * B[0] + 3 * (1 - t) ** 2 * t * B[1] + 3 * (1 - t) * t ** 2 * B[2] + t ** 3 * B[3])
    # and its leech, a cubic too (same path)
    B = np.array([S["head_leech"], [269.6, 61.9], [450.7, 429.5], S["clew"]], float)
    drawn_leech = li.m((1 - t) ** 3 * B[0] + 3 * (1 - t) ** 2 * t * B[1] + 3 * (1 - t) * t ** 2 * B[2] + t ** 3 * B[3])
    leech = b.sails["main"][:, -1][:, [0, 2]]
    boom_px = np.linspace(P["boom"]["gooseneck"], P["boom"]["aft_end"], 7)[1:-1]
    db = P["daggerboard"]
    rows = [
        _row("bottom of the hull", li.m(P["keel_line"])[:-8], b.monohull.keel, "bottom", TRACED,
             "lifted towards the transom so that it clears the water, as published for the hull (day_2017)"),
        _row("sheer", li.m(P["sheer"]), b.monohull.top, "top", TRACED),
        _row("daggerboard, leading edge", li.m(db[1:8]), board, "fwd", "position from this drawing; chord, length from the class rules"),
        _row("daggerboard, trailing edge", li.m(db[-6:-1]), board, "aft", "position from this drawing; chord, length from the class rules"),
        dict(part="daggerboard, lowest point", d=np.array([board.bounds[1] - li.m(db)[:, 1].min()]), n=1, words=("higher", "lower"),
             basis="class rules", why="0.815 m along its trailing edge below the keel line; the drawing's board is shorter"),
        _row("rudder, leading edge", li.m(R[-10:-5]), rud, "fwd", TRACED),
        _row("rudder, trailing edge", li.m(R[10:15]), rud, "aft", "chord from the class rules (203 mm)",
             "the drawn blade tapers; the class blade has parallel edges"),
        _row("mast, front face (below the sail)", li.m(P["mast"]["front"]), mast, "fwd", "class tube size; place and rake from this drawing"),
        _row("mast, aft face (below the sail)", li.m(P["mast"]["aft"]), mast, "aft", "class tube size; place and rake from this drawing"),
        _row("sail's luff", drawn_luff, luff, "fwd", "class luff length; bend set by the level boom",
             "the drawn luff is the front of the sleeve round the mast; the model's sail starts behind the mast's centre (67 mm aft)"),
        _row("sail's leech", drawn_leech, leech, "aft", "class sail diagram (MKII)",
             "this drawing's leech is fuller than the class diagram's"),
        *_point("sail's head", luff[-1], li.m([S["head_luff"]])[0], "class luff length; bend set by the level boom"),
        *_point("sail's clew", b.points["clew"][[0, 2]], li.m([S["clew"]])[0], "class foot and leech lengths, from the front of the luff sleeve"),
        _row("boom, centre height", li.m(boom_px), boom, "mid", "class gooseneck height; set level"),
    ]
    _comp(out, "ILCA 7", "Profile over the Wikimedia Commons Laser drawing", P["image"], lay,
          "Bow to the left. Sail sheeted to the centreline, with the vang holding the boom level as drawn. The drawing "
          "is an illustration, not a class document. Its leech is much fuller than the class sail diagrams show and than "
          "either photograph below; the model's nearly straight leech follows the class diagrams.", rows)
    c = raw["deck"]["calibration"]
    kl, kb = q("hull.loa") / (c["stern_px"] - c["bow_px"]), q("hull.beam") / c["beam_px"]
    f = lambda v: np.column_stack([c["centreline_px"] - v[:, 1] / kb, c["stern_px"] - v[:, 0] / kl])
    hb = np.asarray(raw["deck"]["half_breadth"], float)
    pts = np.column_stack([(c["stern_px"] - hb[:, 0]) * kl, hb[:, 1] * kb])
    row = _row("deck edge, half breadth", pts[2:-1], _silhouette(b.hull, 0, 1), "top", TRACED)
    row["words"] = ("wider", "narrower")
    _comp(out, "ILCA 7", "Plan over the class hull measurement diagram (handbook p. 33)", raw["deck"]["image"],
          _layers(b, 0, 1, f, sails=False, solids=["hull"]),
          "Bow up. The class diagram is not drawn to one scale: lengthwise it is scaled from LOA, athwartships from "
          "the beam.", [row])


def _f50(out):
    b = _centred(f50, "hullborne", ["jib", "wing", "flap"])
    raw, q = b.spec.lines_raw, b.spec.q
    cfg = b.spec.configurations["hullborne"]
    ride = cfg.get("ride_height", -cfg.get("draft", 0.3))
    P, c = raw["profile"], raw["profile"]["calibration"]
    k = q("hull.loa") / (c["x_bow_px"] - c["x_stern_px"])
    f = lambda v: np.column_stack([c["x_stern_px"] + v[:, 0] / k, c["hull_bottom_px"] - (v[:, 1] - ride) / k])
    inv = lambda p: np.column_stack([(np.asarray(p, float)[:, 0] - c["x_stern_px"]) * k,
                                     (c["hull_bottom_px"] - np.asarray(p, float)[:, 1]) * k + ride])
    lay = _layers(b, 0, 2, f)
    lay["extra"] = _line([[0, 0], [q("hull.loa"), 0]], f)
    side = _silhouette(b.solids["hull"], 0, 2)
    foil = lambda x0, x1: side.intersection(shapely.box(x0, -9, x1, ride - 0.05))
    board, rud = foil(7, 9), foil(-1, 1.3)
    lines = f50._hull(b.spec, raw, ride)[1]
    below = lambda pts, n=4: np.linspace(0.35, 1, n)[:, None] * (inv(pts)[1] - inv(pts)[0]) + inv(pts)[0]   # the drawn stub, clear of the hull
    r_why = "two photographs put the rudder 0.60 to 0.65 m forward of the transom, this drawing 0.16 m; the model follows the photographs"
    rows = [
        _row("bottom of the hull", inv(P["keel_line"])[:-4], lines.keel, "bottom", TRACED),
        _row("sheer", inv(P["sheer"])[:-3], lines.top, "top", TRACED),
        _row("board, leading edge", below(P["board"]["leading_edge"]), board, "fwd", "mid-chord and chord from this drawing"),
        _row("board, trailing edge", below(P["board"]["trailing_edge"]), board, "aft", "mid-chord and chord from this drawing",
             "the drawn board tapers, the model's does not"),
        _row("rudder, leading edge", below(P["rudder"]["leading_edge"]), rud, "fwd", "two photographs", r_why),
        _row("rudder, trailing edge", below(P["rudder"]["trailing_edge"]), rud, "aft", "two photographs", r_why),
        dict(part="board, lowest point", d=np.array([board.bounds[1] - inv(P["board"]["leading_edge"])[:, 1].min()]), n=1,
             words=("higher", "lower"), basis="published immersion", why="the drawing shows short stubs"),
        dict(part="rudder, lowest point", d=np.array([rud.bounds[1] - inv(P["rudder"]["leading_edge"])[:, 1].min()]), n=1,
             words=("higher", "lower"), basis="published immersion", why="the drawing shows short stubs"),
    ]
    _comp(out, "F50", "Side view over the Wikimedia Commons F50 drawing, at the hull's scale", P["image"], lay,
          "Hull-borne, both boards down. The drawing is unofficial, and its hull and wing are not at one scale: at the "
          "hull's scale its wing is 19.5 m tall, so the model's 24 m wing runs off the top. The jib was measured on a "
          "photograph and is smaller than the drawn one.", rows)
    R = raw["rig"]["calibration"]
    kz = q("wing.heights")["w24"] / (R["wing_foot_px"] - R["wing_tip_px"])
    kx = 0.04853
    xf, _, zf = b.points["wing_foot"]
    lx, ly = R["le_foot_px"]
    f = lambda v: np.column_stack([lx + (v[:, 0] - xf) / kx, ly - (v[:, 1] - zf) / kz])
    inv2 = lambda p: np.column_stack([xf + (np.asarray(p, float)[:, 0] - lx) * kx, zf + (ly - np.asarray(p, float)[:, 1]) * kz])
    lay = _layers(b, 0, 2, f, solids=["wing", "flap"], sails=False)
    lay["crew"] = ""
    W = raw["rig"]["wing"]
    wing = shapely.union_all([_silhouette(b.solids[n], 0, 2) for n in ("wing", "flap")])
    rows = [_row("wing, leading edge", inv2(W["leading_edge"])[1:-1], wing, "fwd", TRACED),
            _row("wing, trailing edge", inv2(W["trailing_edge"])[1:-1], wing, "aft", TRACED)]
    _comp(out, "F50", "Wing over the same drawing, at the rig's scale", raw["rig"]["image"], lay,
          "Scaled in height from the 24 m span, and in chord so that its area is the AC50 wing's 106.5 m² (SailGP "
          "publishes no wing area). The model's wing is this tracing, so a match here checks the build, not the shape.",
          rows)


def _hobie16(out):
    b = _centred(hobie16, "upwind", ["main", "jib"])
    L, q, S = b.lines, b.spec.q, b.spec.lines_raw["side"]
    c, z_k = L.c, b.derived["draft"]["value"]
    f = lambda v: np.column_stack([c["x_stern_px"] + v[:, 0] / L.k, c["keel_px"] - (v[:, 1] + z_k) / L.k])
    inv = lambda p: L.m(p) - [0, z_k]
    lay = _layers(b, 0, 2, f)
    lay["extra"] = _line([[0, 0], [L.loa, 0]], f)
    hull, boom = _silhouette(b.solids["hull"], 0, 2), _silhouette(b.solids["boom"], 0, 2)
    blade = hull.intersection(shapely.box(-1, -9, -0.001, 9))
    main, jib = (Polygon(_sail_outline(b.sails[n])[:, [0, 2]]).buffer(0) for n in ("main", "jib"))
    rud = inv(S["rudder"])
    rows = [
        _row("bottom of the hull", inv(S["keel_line"])[1:-1], hull, "bottom", TRACED),
        _row("deck, top of the lip", inv(S["deck_top"])[1:], hull, "top", TRACED),
        _row("rudder, after edge", rud[:3], blade, "aft", TRACED),
        _row("rudder, fore edge", rud[-5:], blade, "fwd", TRACED),
        _row("main, leech", inv(S["main"])[2:-2], main, "aft", "flat outline from this drawing, flown with camber",
             "camber draws the leech forward and the drawing shows the sail flat"),
        _row("jib, leech", inv(S["jib"])[2:-3], jib, "aft", "flat outline from this drawing, flown with camber"),
        *_point("masthead", b.points["masthead"][[0, 2]], inv([[299.0, 165.3]])[0], "published mast length",
                "the drawing's mast is 8.16 m to the top of its sheave, the published one 8.08 m"),
        *_point("boom end", b.points["boom_end"][[0, 2]], inv([S["boom"][1]])[0], "boom length from this drawing, hung from the flown main"),
    ]
    _comp(out, "Hobie 16", "Side view over the drawing in Hobie Cat Europe's manual", S["image"], lay,
          "Scaled from the hull's length alone. Sails sheeted to the centreline.", rows)
    P = b.spec.lines_raw["plan"]
    k = P["calibration"]
    kx = (k["y_stern_px"] - k["y_bow_px"]) / L.loa
    px = [np.asarray(P[n], float) for n in ("left_outer", "left_inner", "right_inner", "right_outer")]
    ky = (px[3][:, 0].max() - px[0][:, 0].min()) / q("hull.beam")
    mid = lambda row: k["centre_x_px"] + k["tilt"] * (row - k["centre_y_px"])           # the scan leans by half a degree
    f = lambda v: np.column_stack([mid(k["y_stern_px"] - v[:, 0] * kx) - v[:, 1] * ky, k["y_stern_px"] - v[:, 0] * kx])
    inv = lambda p: np.column_stack([(k["y_stern_px"] - p[:, 1]) / kx, (mid(p[:, 1]) - p[:, 0]) / ky])
    both = _silhouette(b.solids["hull"], 0, 1)
    port, stbd = both.intersection(shapely.box(0, 0, 9, 9)), both.intersection(shapely.box(0, -9, 9, 0))
    rows = [_row("left hull, outboard edge", inv(px[0]), port, "top", TRACED), _row("left hull, inboard edge", inv(px[1]), port, "bottom", TRACED),
            _row("right hull, inboard edge", inv(px[2]), stbd, "top", TRACED), _row("right hull, outboard edge", inv(px[3]), stbd, "bottom", TRACED)]
    for r in rows:
        r.update(words=("to port", "to starboard"), why="the model has the mean of the two hulls, which the drawing does not make quite alike")
    _comp(out, "Hobie 16", "Plan over the 1971 brochure", P["image"], _layers(b, 0, 1, f, sails=False, solids=["hull", "frame"]),
          "Bow up. The drawing's length and beam are not at one scale: each axis is scaled on its own published dimension.", rows)


def comparisons():
    out = []
    _j105(out)
    _ilca7(out)
    _f50(out)
    _hobie16(out)
    return out


def photos():
    items = yaml.safe_load((REPO / "docs/renders/photos.yaml").read_text())
    match = json.loads((REPO / "docs/renders/matches.json").read_text())
    out = []
    for key, it in items.items():
        src, ren = REPO / it["file"], REPO / f"docs/renders/{key}_render.png"
        if not (src.exists() and ren.exists()):
            continue
        m = match.get(key, {})
        rms = m.get("fit", {}).get("rms_px")
        out.append(dict(key=key, photo=it["file"], render=f"docs/renders/{key}_render.png", size=Image.open(src).size,
                        title=it.get("title", key), note=it.get("note", it.get("notes", "")), credit=it.get("credit", ""),
                        rms=rms))
    return out


REFS = [
    ("J/105", "sources/j105/rudder_offsets.pdf", "Class rudder offsets (PDF)"),
    ("J/105", "sources/j105/shoal_keel_offsets.pdf", "Class shoal keel offsets (PDF)"),
    ("J/105", "sources/j105/j105_class_rules_2026.pdf", "Class rules 2026 (PDF)"),
    ("ILCA 7", "sources/ilca7/ilca_rules_diagram_spars_foils_p34.png", "Class diagram: spars and foils (p. 34)"),
    ("ILCA 7", "sources/ilca7/ilca_rules_diagram_mk1_sail_p35.png", "Class diagram: MKI sail (p. 35)"),
    ("ILCA 7", "sources/ilca7/ilca_rules_diagram_mk2_sail_p36.png", "Class diagram: MKII sail (p. 36)"),
    ("ILCA 7", "sources/ilca7/ilca_measurement_bylaw-42.png", "Measurement bylaw (p. 42)"),
    ("ILCA 7", "sources/ilca7/ilca_measurement_bylaw-43.png", "Measurement bylaw (p. 43)"),
    ("F50", "sources/f50/sailgp_f50_page_render.png", "SailGP's F50 render"),
    ("Hobie 16", "sources/hobie16/ihca_class_rules_2025.pdf", "Class rules 2025 (PDF)"),
    ("Hobie 16", "sources/hobie16/hobie16_brochure_1971.pdf", "1971 brochure (PDF)"),
]


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f7f7f2,#10161a);--ink:light-dark(#18232a,#e4ebee);--soft:light-dark(#5c6b72,#9aabb3);
--rule:light-dark(#dcdfd6,#2a3a42);--panel:light-dark(#fff,#162026);--hull:#d1342b;--spar:#7a2a8c;--crew:#e8891c;--sail:#1f6fd1;--dwl:#1a9a5a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
header{padding:20px 4vw 8px}h1{margin:0 0 4px;font-size:24px}header p{margin:0;color:var(--soft);max-width:70ch}
nav{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--rule);padding:8px 4vw;display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}
nav a{color:inherit;text-decoration:none;font-size:13px;padding:2px 8px;border-radius:12px;background:var(--panel);border:1px solid var(--rule)}
.ctl{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;font-size:13px;margin-left:auto}
.ctl label{display:flex;gap:4px;align-items:center;white-space:nowrap}.ctl input[type=range]{width:110px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px}
main{padding:12px 4vw 40px}h2{margin:28px 0 8px;font-size:19px;border-bottom:1px solid var(--rule);padding-bottom:4px}
.card{background:var(--panel);border:1px solid var(--rule);border-radius:8px;padding:12px;margin:12px 0}
.card h3{margin:0 0 4px;font-size:15px}.card p{margin:0 0 8px;color:var(--soft);font-size:13px;max-width:90ch}
.fig{position:relative;background:#fff;border-radius:4px;overflow:hidden}
svg{display:block;width:100%;height:auto;max-height:80vh}
.hull{fill:var(--hull);fill-opacity:.35;stroke:var(--hull);stroke-width:1.2;vector-effect:non-scaling-stroke}
.spars{fill:var(--spar);fill-opacity:.35;stroke:var(--spar);stroke-width:1.2;vector-effect:non-scaling-stroke}
.crew{fill:var(--crew);fill-opacity:.6;stroke:var(--crew);stroke-width:1;vector-effect:non-scaling-stroke}
.sails{fill:var(--sail);fill-opacity:.06;stroke:var(--sail);stroke-width:1.4;vector-effect:non-scaling-stroke}
.extra{fill:none;stroke:var(--dwl);stroke-width:1.2;stroke-dasharray:6 4;vector-effect:non-scaling-stroke}
body.nohull .hull,body.nospars .spars,body.nocrew .crew,body.nosails .sails,body.noextra .extra{display:none}
.photo{position:relative}.photo img{display:block;width:100%;height:auto}.photo img.r{position:absolute;inset:0;opacity:.5}
.row{display:flex;gap:12px;align-items:center;font-size:13px;margin:6px 0}.row input{flex:1;max-width:400px}
.refs{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.refs a{display:block;color:inherit;text-decoration:none;font-size:13px}.refs img{width:100%;height:180px;object-fit:contain;background:#fff;border:1px solid var(--rule);border-radius:4px}
.pdf{height:180px;display:flex;align-items:center;justify-content:center;background:var(--panel);border:1px dashed var(--rule);border-radius:4px;font-size:28px}
.missing{opacity:.5}
details{margin:0 0 8px;font-size:13px}summary{cursor:pointer;color:var(--soft)}
details{overflow-x:auto}table.res{border-collapse:collapse;margin:6px 0;font-size:12.5px}table.res td,table.res th{border-bottom:1px solid var(--rule);padding:2px 10px 2px 0;text-align:left}
table.res td:nth-child(2),table.res td:nth-child(3){text-align:right;font-variant-numeric:tabular-nums}tr.big td:nth-child(3){color:#c0392b;font-weight:600}tr.same{color:var(--soft)}
"""


def _embed(path, max_w=1600):
    """The file as a data URI (so the page works on its own, wherever it is opened); a missing file gives its path."""
    import base64
    import io
    f = REPO / path
    if not f.exists():
        return "../../" + path
    if f.suffix == ".svg":
        return "data:image/svg+xml;base64," + base64.b64encode(f.read_bytes()).decode()
    im = Image.open(f)
    if f.suffix == ".png" and im.width <= max_w:
        return "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    if f.suffix == ".png":
        im.save(buf, "PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    im.convert("RGB").save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _table(c):
    def say(v, words):
        mm = round(v * 1000)
        return "0" if mm == 0 else f"{abs(mm)} mm {words[0] if mm > 0 else words[1]}"
    h = ["<table class=res><tr><th>part</th><th>model against drawing, mean</th><th>largest</th>"
         "<th>where the model's comes from</th><th>note</th></tr>"]
    for r in c["rows"]:
        d = r["d"]
        big = d[np.argmax(np.abs(d))]
        missed = f" ({r['n'] - len(d)} of {r['n']} drawn points have no model beside them)" if len(d) < r["n"] else ""
        cls = "same" if r["basis"] == TRACED else "big" if abs(big) > 0.06 else ""
        h.append(f"<tr class='{cls}'><td>{html.escape(r['part'])}</td><td>{say(d.mean(), r['words']) if len(d) > 1 else ''}</td>"
                 f"<td>{say(big, r['words'])}</td><td>{html.escape(r['basis'])}</td><td>{html.escape(r['why'] + missed)}</td></tr>")
    return ("<details open><summary>Offsets, part by part (grey: traced from this drawing, so a match only checks the build)"
            "</summary>" + "".join(h) + "</table></details>")


def page():
    OUT.mkdir(parents=True, exist_ok=True)
    rel = lambda p: _embed(p) if not p.endswith(".pdf") else (REPO / p).as_uri()
    comps, phs = comparisons(), photos()
    boats = list(dict.fromkeys(c["boat"] for c in comps))
    h = ["<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>",
         "<title>Models against their drawings and photographs</title><style>", CSS, "</style></head><body>",
         "<header><h1>Models against their drawings and photographs</h1><p>Each model laid over the drawings of its class, "
         "and each render laid over the photograph its camera was solved from. Local only: the "
         "drawings are third-party files that stay out of the public repository.</p></header>",
         "<nav>" + "".join(f"<a href='#{b.replace('/', '').replace(' ', '')}'>{b}</a>" for b in boats)
         + "<a href='#photos'>Photographs</a><a href='#refs'>Reference sheets</a><div class=ctl>"
         "<label><input type=checkbox data-l=hull checked><span class=sw style='background:var(--hull)'></span>hull &amp; foils</label>"
         "<label><input type=checkbox data-l=spars checked><span class=sw style='background:var(--spar)'></span>spars</label>"
         "<label><input type=checkbox data-l=sails checked><span class=sw style='background:var(--sail)'></span>sails</label>"
         "<label><input type=checkbox data-l=crew checked><span class=sw style='background:var(--crew)'></span>crew</label>"
         "<label><input type=checkbox data-l=extra checked><span class=sw style='background:var(--dwl)'></span>DWL</label>"
         "<label>drawing <input type=range id=dop min=0 max=1 step=.05 value=1></label>"
         "<label>model <input type=range id=mop min=0 max=1 step=.05 value=1></label></div></nav><main>"]
    cur = None
    for c in comps:
        if c["boat"] != cur:
            cur = c["boat"]
            h.append(f"<h2 id='{cur.replace('/', '').replace(' ', '')}'>{cur}</h2>")
        W, H = _size(c["image"])
        have = (REPO / c["image"]).exists()
        L = c["layers"]
        g = "".join(f"<path class={k} d='{v}'/>" for k, v in L.items() if v)
        h.append(f"<div class=card><h3>{html.escape(c['title'])}</h3><p>{html.escape(c['note'])}"
                 + ("" if have else f" <b>Drawing not in this checkout ({c['image']}); see sources/MANIFEST.md.</b>")
                 + "</p>" + _table(c) + f"<div class=fig><svg viewBox='0 0 {W} {H}'><image class=drw href='{rel(c['image'])}' width='{W}' "
                 f"height='{H}'/><g class=mdl>{g}</g></svg></div></div>")
    h.append("<h2 id=photos>Photographs</h2><p style='color:var(--soft);font-size:13px'>Slide to fade from the "
             "photograph to the render made with the camera solved from it (landmark fit, rms in pixels).</p>")
    for p in phs:
        h.append(f"<div class=card><h3>{html.escape(p['key'])}"
                 + (f" <span style='font-weight:400;color:var(--soft)'>camera fit rms {p['rms']:.1f} px</span>" if p["rms"] else "")
                 + f"</h3><p>{html.escape(str(p['note']))}</p><div class=row>photo<input type=range class=fade min=0 max=1 "
                 f"step=.02 value=.5>render</div><div class=photo><img src='{rel(p['photo'])}'><img class=r "
                 f"src='{rel(p['render'])}'></div><p style='margin-top:6px'>{html.escape(str(p['credit']))}</p></div>")
    h.append("<h2 id=refs>Reference sheets</h2><p style='color:var(--soft);font-size:13px'>Other drawings and "
             "documents the models take numbers from (not overlaid: dimensioned diagrams, not to scale).</p><div class=refs>")
    for boat, path, label in REFS:
        have = (REPO / path).exists()
        thumb = f"<img src='{rel(path)}'>" if path.endswith(".png") else "<div class=pdf>PDF</div>"
        h.append(f"<a class='{'' if have else 'missing'}' href='{rel(path)}' target=_blank>{thumb}<b>{boat}</b> {html.escape(label)}"
                 + ("" if have else " (not in this checkout)") + "</a>")
    h.append("</div></main><script>"
             "document.querySelectorAll('[data-l]').forEach(c=>c.onchange=()=>document.body.classList.toggle('no'+c.dataset.l,!c.checked));"
             "dop.oninput=()=>document.querySelectorAll('.drw').forEach(e=>e.style.opacity=dop.value);"
             "mop.oninput=()=>document.querySelectorAll('.mdl').forEach(e=>e.style.opacity=mop.value);"
             "document.querySelectorAll('.fade').forEach(s=>{const r=s.closest('.card').querySelector('img.r');"
             "s.oninput=()=>r.style.opacity=s.value});"
             "</script></body></html>")
    f = OUT / "index.html"
    f.write_text("".join(h))
    return f


PUBLIC = {"sources/ilca7/wikimedia_laser_dinghy.svg", "sources/f50/commons_F50_Catamaran.png"}   # may be redistributed


def _mpl(d):
    """SVG path data (absolute M, L, C, Z) as a matplotlib path."""
    import re
    from matplotlib.path import Path as MP
    tk = re.findall(r"[MLCZz]|-?\d+\.?\d*(?:e-?\d+)?", d)
    V, C, i, cmd, start = [], [], 0, "M", None
    while i < len(tk):
        if tk[i] in "MLCZz":
            cmd = tk[i]
            i += 1
            if cmd in "Zz":
                V.append(start)
                C.append(MP.CLOSEPOLY)
                continue
        for _ in range(3 if cmd == "C" else 1):
            V.append((float(tk[i]), float(tk[i + 1])))
            C.append({"M": MP.MOVETO, "L": MP.LINETO, "C": MP.CURVE4}[cmd])
            i += 2
        if cmd == "M":
            start, cmd = V[-1], "L"
    return MP(V, C)


def export_public(out=REPO / "docs" / "drawings"):
    """Every overlay as a PNG for the repository. A drawing that may not be redistributed is replaced by the lines
    traced from it (lines.yaml)."""
    import re
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from . import spec as specmod
    out.mkdir(parents=True, exist_ok=True)
    ids = {"J/105": "j105", "ILCA 7": "ilca7", "F50": "f50", "Hobie 16": "hobie16"}
    colour = dict(hull="#d1342b", spars="#7a2a8c", crew="#e8891c", sails="#1f6fd1", extra="#1a9a5a")
    done, seen = [], {}
    for c in comparisons():
        cid = ids[c["boat"]]
        seen[cid] = seen.get(cid, 0) + 1
        raw = specmod.load(cid).lines_raw
        fig, ax = plt.subplots(figsize=(11, 8), dpi=130)
        f = REPO / c["image"]
        if c["image"] in PUBLIC and f.suffix == ".svg":
            for d in re.findall(r'\sd="([^"]+)"', f.read_text()):
                ax.add_patch(PathPatch(_mpl(d), fill=False, ec="k", lw=1.0))
        elif c["image"] in PUBLIC:
            im = np.asarray(Image.open(f).convert("RGB"))
            ax.imshow(im, extent=[0, im.shape[1], im.shape[0], 0])
        else:
            def walk(v):
                if isinstance(v, dict):
                    for k, w in v.items():
                        if k not in ("calibration", "image", "size_px"):
                            walk(w)
                elif isinstance(v, list) and v and isinstance(v[0], list) and len(v[0]) == 2 and len(v) > 1:
                    q = np.asarray(v, float)
                    ax.plot(q[:, 0], q[:, 1], color="k", lw=1.0)
            block = next(b for b in raw.values() if isinstance(b, dict) and b.get("image") == c["image"])
            if "half_breadth" in block:           # a plan: distances from the centreline, along x (J/105) or up the page
                hb, cl = np.asarray(block["half_breadth"], float), block["calibration"]["centreline_px"]
                for sd in (1, -1):
                    ax.plot(*((hb[:, 0], cl + sd * hb[:, 1]) if cid == "j105" else (cl + sd * hb[:, 1], hb[:, 0])), color="k", lw=1.0)
            else:
                walk(block)
        for k, d in c["layers"].items():
            if d:
                p = _mpl(d)
                a = dict(extra=0.0, sails=0.06).get(k, 0.30)
                ax.add_patch(PathPatch(p, fc=colour[k], ec="none", alpha=a))
                ax.add_patch(PathPatch(p, fill=False, ec=colour[k], lw=1.0, ls="--" if k == "extra" else "-"))
        ax.set_aspect("equal")
        ax.autoscale_view()
        if not ax.yaxis_inverted():
            ax.invert_yaxis()
        ax.set_axis_off()
        ax.set_title(f"{c['boat']}: {c['title'][0].lower()}{c['title'][1:]}" + ("" if c["image"] in PUBLIC else
                     "\n(black: lines traced from it; the drawing itself may not be redistributed)"), fontsize=10)
        fig.savefig(out / f"{cid}_{seen[cid]}.png", bbox_inches="tight")
        plt.close(fig)
        done.append(out / f"{cid}_{seen[cid]}.png")
    return done


if __name__ == "__main__":
    print(page())
    print(*export_public(), sep="\n")
