"""Boston Whaler 280 Outrage: an 8.5 m centre console with twin outboards.

The outline, cockpit, console and seats are traced from the builder's plan view; the sheer, stem and hardtop are read from
the builder's photograph, tied to the published bridge clearance (lines.yaml). No body plan is public, so the bottom is a
deep V at the published deadrise up to a hard chine whose width is an estimate. Nothing is fitted to the published weights:
the draft at each of them (derived.draft_loaded, draft_tested) checks the shape.

Frame: x forward of the swim platform's after edge (outboards excluded), y to port, z up from the waterline at which the
hull draws 0.56 m."""

from __future__ import annotations

import math

import numpy as np
import trimesh
from shapely.geometry import Polygon

from .. import hydrostatics as hs
from .. import spec as specmod
from ..boat import Boat
from ..geometry.hull import curve
from ..geometry.mesh import loft, tube, union

RHO_SEA = 1025.0


class Lines:
    """The traced lines, in the class frame, and the hull's sections."""

    def __init__(self, spec):
        P, S = spec.lines_raw["plan"], spec.lines_raw["profile"]
        c = P["calibration"]
        self.spec, self.P, self.S = spec, P, S
        self.length = self.loa = spec.q("hull.loa")
        self.k = self.loa / (c["x_bow_px"] - c["x_stern_px"])
        self.x0, self.y0 = c["x_stern_px"], c["centre_y_px"]
        o = np.array(P["outline"], float)
        hb = (o[:, 2] - o[:, 1]) / 2
        hb *= spec.q("hull.beam") / 2 / hb.max()             # the published beam (the tracing is within 0.5 % of it)
        self.half_breadth = curve(np.vstack([[0.0, hb[0] * 0.985], np.column_stack([self.x(o[:, 0]), hb]), [self.loa, 0.0]]))
        draft, stem = spec.q("hull.draft"), np.array(S["stem"], float)
        deck = np.array(S["deck"], float)
        # aft of the cockpit the gunwale steps down to the swim platform
        self.top = curve(np.vstack([[0, S["platform_z"]], [0.45, S["platform_z"]], [1.0, deck[0, 1] - 0.01], deck]))
        self.stem_head = deck[-1, 1]
        rail = np.array(S["rail"], float)
        self._rail = curve(np.vstack([[0, S["platform_z"] - 0.12], [0.5, S["platform_z"] - 0.10], rail, [self.loa, self.stem_head - 0.01]]))
        # the keel: straight and level at the published draft, then the stem
        self.keel = curve(np.vstack([[0, -draft], [3.0, -draft], [5.6, -draft], [6.35, -draft + 0.02], stem, [self.loa, self.stem_head - 0.02]]))
        self._chine, self._rise = curve(spec.q("hull.chine_breadth")), curve(spec.q("hull.chine_rise"))

    def x(self, px):
        return (np.asarray(px, float) - self.x0) * self.k

    def y(self, px):
        return (self.y0 - np.asarray(px, float)) * self.k

    def rail(self, x):
        return min(float(self._rail(x)), float(self.top(x)) - 0.005)

    def chine(self, x):
        """(half breadth, z) of the chine: at the published deadrise aft, climbing towards the bow."""
        q = self.spec.q
        B, zk, zr, u = max(float(self.half_breadth(x)), 0.0), float(self.keel(x)), self.rail(x), x / self.loa
        aft = -q("hull.draft") + float(self._chine(0)) * q("hull.beam") / 2 * math.tan(math.radians(q("hull.deadrise")))
        y = min(float(self._chine(u)) * q("hull.beam") / 2, 0.93 * B)
        return y, float(np.clip(aft + float(self._rise(u)), zk + 0.05 * (zr - zk), zk + 0.9 * (zr - zk)))

    def section(self, x):
        """Port half, keel to the top of the gunwale: (n, 2) of y, z. A straight V, then flaring topsides."""
        yc, zc = self.chine(x)
        B, zk, zr, zt = max(float(self.half_breadth(x)), 0.0), float(self.keel(x)), self.rail(x), float(self.top(x))
        bottom = np.linspace([0, zk], [yc, zc], 9)
        s = np.linspace(0, 1, 11)[1:]
        hollow = 0.10 * max(x / self.loa - 0.6, 0) / 0.4 * (B - yc)      # the bow's topsides are a little hollow
        side = np.column_stack([yc + (B - yc) * s - hollow * np.sin(np.pi * s), zc + (zr - zc) * s])
        cap = np.array([[max(B - 0.04, 0.0) if B > 0.08 else 0.6 * B, zt]])
        return np.vstack([bottom, side, cap])


def _hull(L: Lines, nx=150, ndeck=9):
    xs = 0.001 + (L.loa - 0.003) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, nx)))
    camber = L.spec.q("hull.deck_camber")
    rings = []
    for x in xs:
        s = L.section(x)
        b, zt = s[-1]
        yd = np.linspace(b, -b, ndeck + 2)[1:-1]
        zd = zt + camber * min(1.0, b) * (1 - (yd / max(b, 1e-9)) ** 2)
        ring = np.vstack([np.column_stack([-s[::-1, 0], s[::-1, 1]]), s[1:], np.column_stack([yd, zd])])
        rings.append(np.column_stack([np.full(len(ring), x), ring]))
    return loft(np.array(rings))


def _prism(outline, z0, z1):
    """An upright prism on a port-side outline [x, half breadth], mirrored."""
    o = np.asarray(outline, float)
    m = trimesh.creation.extrude_polygon(Polygon(np.vstack([o, (o * [1, -1])[::-1]])), z1 - z0)
    m.apply_translation([0, 0, z0])
    return m


def _rounded(x0, x1, hw, r=0.12, n=6):
    """Port half of a rounded rectangle, for _prism."""
    t = np.linspace(0, np.pi / 2, n)
    return np.vstack([np.column_stack([x0 + r - r * np.cos(t), hw - r + r * np.sin(t)]),
                      np.column_stack([x1 - r + r * np.sin(t), hw - r + r * np.cos(t)])])


def _hexa(lower, upper):
    """A convex solid between two port-side outlines [x, half breadth, z], mirrored."""
    p = np.vstack([np.asarray(lower, float), np.asarray(upper, float)])[:, [0, 1, 2]]
    return trimesh.convex.convex_hull(np.vstack([p, p * [1, -1, 1]]))


def _outboard(spec, L: Lines, y):
    """One engine: cowl, midsection, leg, plate, gearcase, skeg and the disc its propeller sweeps."""
    P, S, E = L.P["engine_cowls"], L.S, spec.q("engine.lower_unit")
    x0, x1 = L.x(P["x"])
    w, top, x = P["width"] * L.k / 2, S["cowl_top_z"], E["x"]
    rings = []
    for u, sx, sy in ((0.0, .50, .60), (0.15, .78, .84), (0.4, .97, 1), (0.7, 1, .98), (0.87, .93, .90), (0.96, .80, .78), (1.0, .60, .58)):
        t = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        c, s = np.cos(t), np.sin(t)
        rings.append(np.column_stack([(x0 + x1) / 2 + sx * (x1 - x0) / 2 * np.sign(c) * abs(c) ** 0.6,
                                      sy * w * np.sign(s) * abs(s) ** 0.6, np.full(28, 0.40 + u * (top - 0.40))]))
    cowl = loft(np.array(rings))
    tk, ch = E["leg_thickness"], E["leg_chord"]
    foil = lambda cx, c, t, z: np.column_stack([cx + c * np.array([.5, .32, 0, -.3, -.5, -.3, 0, .32]),
                                                t * np.array([0, .42, .5, .32, 0, -.32, -.5, -.42]), np.full(8, z)])
    leg = loft(np.array([foil(x + .05, ch * 1.25, tk * 2.4, .45), foil(x + .03, ch * 1.1, tk * 1.7, .0), foil(x, ch, tk, E["plate_z"]),
                         foil(x, ch * .9, tk, E["shaft_z"])]))
    plate = trimesh.creation.box([0.62, 0.26, 0.02])
    plate.apply_translation([x - .12, 0, E["plate_z"]])
    g = E["gearcase_length"]
    r = E["gearcase_diameter"] / 2
    s = np.linspace(0, 1, 11)
    gear = tube(np.column_stack([x + g * (.5 - s), 0 * s, np.full(11, E["shaft_z"])]), r * np.clip(np.sin(np.pi * (0.06 + 0.8 * s)) ** 0.6, .1, 1), n=16)
    skeg = loft(np.array([foil(x - .02, ch * .8, .03, E["shaft_z"]), foil(x - .10, ch * .4, .02, -spec.q("hull.draft_engines_down"))]))
    bracket = trimesh.creation.box([0.30, 0.24, 0.42])        # the clamp on the transom
    bracket.apply_translation([-0.02, 0, 0.27])
    out = union([cowl, leg, plate, gear, skeg, bracket])
    out.apply_translation([0, y, 0])
    hub = np.array([x - g * .5 + .05, y, E["shaft_z"]])
    return out, hub


def build(configuration: str = "underway", crew: bool | list = True, stations: int = 150, **_) -> Boat:
    """stations: how many sections the hull is lofted through; fewer give a lighter mesh for a simulator."""
    spec = specmod.load("outrage280")
    L = Lines(spec)
    P, S, F = L.P, L.S, spec.q("deck.furniture")
    sole = spec.q("deck.sole_height")
    m = lambda pts: np.column_stack([L.x(np.array(pts, float)[:, 0]), np.array(pts, float)[:, 1] * L.k])

    # hull: the outside, less the cockpit, the well ahead of the bow seat and the engines' well
    body = _hull(L, nx=stations)
    mw = P["motorwell"]
    well_z = -spec.q("hull.draft") + spec.q("hull.transom_height")
    xw = L.x(mw["x"][1])
    well = _prism([[-0.2, mw["half_breadth"] * L.k], [xw - .1, mw["half_breadth"] * L.k], [xw, mw["half_breadth"] * L.k - .1]], well_z, 3)
    cockpit, bow = m(P["cockpit"]), m(P["bow_seat"])
    bow_z = sole + F["bow_seat_height"]
    hull = trimesh.boolean.difference([body, _prism(cockpit, sole, 3), _prism(bow, bow_z, 3), well], engine="manifold")

    # console and windscreen, traced in plan; their profile from the photograph
    c0, c1 = L.x(P["console"]["x"])
    cw = P["console"]["half_breadth"] * L.k
    (wx, wz), (vx, vz) = S["windscreen"]["foot"], S["windscreen"]["top"]
    e = 0.02                                                 # furniture is let into the sole, not balanced on it
    console = _hexa([[c0 + .10, cw, sole - e], [c1, cw, sole - e]], [[c0, cw * .92, wz - .10], [c0 + .25, cw * .92, wz], [wx - .02, cw * .85, wz]])
    top = spec.q("hull.bridge_clearance")
    H = S["hardtop"]
    ht = F["hardtop_thickness"]
    under = top - ht
    t = F["windscreen_thickness"]
    screen = union([_hexa([[wx, cw * .80, wz - .03], [wx - t, cw * .80, wz - .03]], [[vx, cw * .74, under + .01], [vx - t, cw * .74, under + .01]])] +
                   [tube(np.array([[wx - .05, s * cw * .82, wz - .05], [vx - .02, s * cw * .80, under + .02]]), .03, n=10) for s in (1, -1)])
    # hardtop: a rounded plate, crowned, on two legs from the leaning post and the windscreen's frame
    n = 40
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    hx, hl, hb = (H["front_x"] + H["aft_x"]) / 2, (H["front_x"] - H["aft_x"]) / 2, H["half_breadth"]
    edge = np.column_stack([np.sign(np.cos(a)) * abs(np.cos(a)) ** .55 * hl, np.sign(np.sin(a)) * abs(np.sin(a)) ** .55 * hb])
    hardtop = loft(np.array([np.column_stack([hx + edge[:, 0] * f, edge[:, 1] * f, np.full(n, z)])
                             for f, z in ((.93, under), (1.0, under + .3 * ht), (.97, under + .6 * ht), (.75, top - .012), (.3, top))]))
    q0, q1 = L.x(P["leaning_post"]["x"])
    qw = P["leaning_post"]["half_breadth"] * L.k
    lp = sole + F["leaning_post_height"]
    post = _prism(_rounded(q0, q1 - .15, qw), sole - e, lp - .12)
    cushion = _prism(_rounded(q0 + .3, q1, qw * .95), lp - .14, lp)
    back = _hexa([[q0 + .30, qw * .92, lp - .02], [q0 + .45, qw * .92, lp - .02]], [[q0 + .22, qw * .85, S["seat_back_top_z"]], [q0 + .30, qw * .85, S["seat_back_top_z"]]])
    seat = union([post, cushion, back])
    r = F["leg_diameter"] / 2
    leg = {"aft": ([q0 + .25, qw - .06, lp - .2], [q0 + .45, qw - .02, under + .02]),
           "front": ([c0 + .10, cw * .86, wz - .25], [c0 + .10, cw * .95, under + .02])}  # port side, foot and head
    legs = [tube(np.array(ends) * [1, s, 1], r, n=10) for ends in leg.values() for s in (1, -1)]
    rd = spec.q("deck.radar")
    zr = spec.q("hull.bridge_clearance_radar")
    rx = S["radar_x"]
    dome = tube(np.array([[rx, 0, zr - rd["height"]], [rx, 0, zr - rd["height"] + .05], [rx, 0, zr - .05], [rx, 0, zr]]),
                np.array([.86, 1, .97, .72]) * rd["diameter"] / 2, n=24)
    foot = trimesh.creation.box([.35, .30, zr - rd["height"] - top + .08])
    foot.apply_translation([rx, 0, (zr - rd["height"] + top) / 2])
    lounge = m(P["seat_forward"])
    lz = sole + F["lounge_height"]
    lounge = union([_prism(np.vstack([[c1 - .02, lounge[0, 1]], lounge]), sole - e, lz),
                    _hexa([[c1 - .02, lounge[0, 1], lz - .02], [c1 + .28, lounge[0, 1], lz - .02]], [[c1 - .02, lounge[0, 1] * .95, sole + F["lounge_back"]], [c1 + .10, lounge[0, 1] * .95, sole + F["lounge_back"]]])])
    ey = L.y(P["engine_cowls"]["y"])
    ey = (ey[0] - ey[1]) / 2
    ep, hp = _outboard(spec, L, ey)
    es, hs_ = _outboard(spec, L, -ey)
    solids = dict(hull=hull, console=console, windscreen=screen, seat=seat, lounge=lounge, hardtop=union([hardtop] + legs),
                  radar=union([dome, foot]), engine_port=ep, engine_starboard=es)

    # numbers: the loaded boat afloat, and what the wind and water push on
    h = hs.at(body, 0.0, RHO_SEA)
    draft_at = lambda w: spec.q("hull.draft") + hs.waterline_for(body, spec.q(w), RHO_SEA)
    everything = trimesh.util.concatenate(list(solids.values()))
    area = lambda mesh, axis, up: _projected(mesh, axis, up)
    eye = S["helmsman_eye"]
    derived = dict(
        displacement=dict(value=h["displacement"], how="kg at the DWL (hull.draft), sea water, engines up"),
        draft_loaded=dict(value=draft_at("hull.weight_loaded"), how="m, the hull's draft at hull.weight_loaded; the published draft does not say its load"),
        draft_tested=dict(value=draft_at("hull.weight_tested"), how="m, the same at hull.weight_tested"),
        volume=dict(value=h["volume"], how="m3 below the DWL, engines up"),
        cg_x=dict(value=h["lcb"], how="m forward of the stern: over the centre of buoyancy, since she floats level"),
        gm=dict(value=h["kb_from_wl"] + h["bm"] - spec.q("balance.cg_height"), how="metacentric height, loaded, with balance.cg_height"),
        gm_long=dict(value=h["kb_from_wl"] + h["bm_long"] - spec.q("balance.cg_height"), how="the same, lengthwise"),
        waterplane_area=dict(value=h["waterplane_area"], how="m2 at the DWL"),
        waterline=dict(value=[h["lwl_aft"], h["lwl_fwd"], h["bwl"]], how="x of its ends, and its beam"),
        lateral_area_above=dict(value=area(everything, 1, True), how="m2, side silhouette above the DWL, engines included, no crew"),
        lateral_area_below=dict(value=area(everything, 1, False), how="m2, side silhouette below the DWL, engines down"),
        frontal_area_above=dict(value=area(everything, 0, True), how="m2, bow-on silhouette above the DWL"))
    points = dict(stem_head=np.array([L.loa, 0, L.stem_head]), transom_foot=np.array([0, 0, float(L.keel(0))]),
                  platform_port=np.array([0, float(L.half_breadth(0)), S["platform_z"]]), hardtop_top=np.array([hx, 0, top]),
                  radar_top=np.array([rx, 0, zr]), wheel=np.array([L.x(P["wheel"][0]), L.y(P["wheel"][1]), 1.35]),
                  helm_eye=np.array([eye[0], L.y(P["wheel"][1]), spec.q("helm.eye_height")]),
                  cg=np.array([h["lcb"], 0, spec.q("balance.cg_height")]), propeller_port=hp, propeller_starboard=hs_,
                  **{f"hardtop_leg_{n}_{e}": np.array(xyz, float) for n, ends in leg.items() for e, xyz in zip(("foot", "head"), ends)})
    boat = Boat(spec, configuration, solids, {}, points, derived)
    boat.monohull = L
    cfg = spec.configurations[configuration]
    entries = crew if isinstance(crew, list) else (cfg.get("crew") if crew else None)
    if entries:
        from ..geometry import crew as crewmod
        boat.crew = crewmod.layout(entries, lambda x: sole, L.half_breadth, list(solids.values()))
    return boat


def _projected(mesh, axis, above):
    """Area of the silhouette along x (0) or y (1), above or below the DWL."""
    from shapely.ops import unary_union
    part = mesh.slice_plane([0, 0, 0], [0, 0, 1 if above else -1], cap=False)
    keep = [i for i in range(3) if i != axis]
    tri = part.triangles[:, :, keep]
    polys = [Polygon(t) for t in tri]
    return float(unary_union([p.buffer(1e-4) for p in polys if p.area > 1e-9]).area)
