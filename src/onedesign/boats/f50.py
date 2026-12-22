"""SailGP F50: two hulls traced from the Commons side view (plan and sections estimated), cross beams and bowsprit
(estimated positions), the 24 m wing traced from the same drawing in two elements with the flap deflected, the jib
from its traced dimensions, L-foil boards and T-rudders with published depths.

Frame: x forward of the transoms, y to port (the boat's centreline at y = 0), z up from the sea. Foiling, the hull
bottoms ride at configuration["ride_height"] above it; leeward is +y (port), so the port board is down."""

from __future__ import annotations

import math

import numpy as np

from .. import spec as specmod
from ..boat import Boat
from ..geometry import sails
from ..geometry.hull import MonohullLines, build_hull, curve
from ..geometry.mesh import loft, tube, union


def _foil_loop(chord, t_over_c, n=40):
    t = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n // 2 + 1))
    hw = 5 * t_over_c * chord * (0.2969 * np.sqrt(t) - 0.1260 * t - 0.3516 * t**2 + 0.2843 * t**3 - 0.1036 * t**4)
    x = t * chord
    return np.vstack([np.column_stack([x[::-1], hw[::-1]]), np.column_stack([x[1:-1], -hw[1:-1]])])


def _strut(top, bottom, chord, t_over_c, heading=(1.0, 0, 0)):
    """A straight foil from top to bottom, leading edge at the given points, chord running aft (-x)."""
    loop = _foil_loop(chord, t_over_c)
    rings = []
    for p in (bottom, top):
        rings.append(np.column_stack([p[0] - loop[:, 0], p[1] + loop[:, 1], np.full(len(loop), p[2])]))
    return loft(np.array(rings))


def _span_foil(y0, y1, x_le, z, chord, t_over_c):
    """A horizontal foil spanning y0..y1 at height z (an L-foil's wing, an elevator)."""
    loop = _foil_loop(chord, t_over_c)
    rings = [np.column_stack([x_le - loop[:, 0], np.full(len(loop), y), z + loop[:, 1]]) for y in (y0, y1)]
    return loft(np.array(rings))


def _hull(spec, li, ride):
    P = li["profile"]
    c = P["calibration"]
    k = spec.q("hull.loa") / (c["x_bow_px"] - c["x_stern_px"])

    def m(pts):
        p = np.asarray(pts, float)
        return np.column_stack([(p[:, 0] - c["x_stern_px"]) * k, (c["hull_bottom_px"] - p[:, 1]) * k + ride])

    L = spec.q("hull.loa")
    keel, sheer = m(P["keel_line"]), m(P["sheer"])
    hb = np.asarray(spec.q("hull.half_breadth"), float)
    hb = np.column_stack([hb[:, 0] * L, hb[:, 1] * spec.q("hull.width") / 2])
    lines = MonohullLines(L, curve(keel), curve(sheer), curve(hb), curve([[0, 3.0], [0.7, 3.0], [1.0, 1.6]]),
                          deck_camber=spec.q("hull.section_shape")["deck_camber"])
    return build_hull(lines, 1.0, nx=110, nz=18), lines


def _wing(spec, li, step_x, foot_z, trim, flap, n=26):
    """The wing's two elements, each a stack of symmetric sections; the main element is turned by trim(s) about
    its leading edge... (the mast axis), the flap a further flap(s) about the hinge, both towards leeward (+y)."""
    R = li["rig"]
    rc = R["calibration"]
    kz = spec.q("wing.heights")["w24"] / (rc["wing_foot_px"] - rc["wing_tip_px"])
    kx = 0.04853   # chordwise scale that gives the traced planform the AC50's 106.5 m2 (lines.yaml)
    lx, ly = rc["le_foot_px"]
    W = R["wing"]

    def line(name):
        p = np.asarray(W[name], float)
        z = foot_z + (ly - p[:, 1]) * kz
        x = step_x + (p[:, 0] - lx) * kx
        o = np.argsort(z)
        return z[o], x[o]

    zl, xl = line("leading_edge")
    zt, xt = line("trailing_edge")
    zh, xh = line("element_split")
    tc = spec.q("wing.section_t_over_c")
    # sections evenly up the span, with one at each joint between flaps, where the flap's twist may change
    zs = np.linspace(foot_z + 0.02, foot_z + spec.q("wing.heights")["w24"] - 0.02, n)
    for h in spec.q("wing.flap_joints"):
        zs[np.argmin(np.abs(zs - foot_z - h))] = foot_z + h
    gap = 0.03
    mains, flaps = [], []
    for z in zs:
        s = (z - foot_z) / spec.q("wing.heights")["w24"]
        xle, xte, xhi = np.interp(z, zl, xl), np.interp(z, zt, xt), np.interp(z, zh, xh)
        a, f = math.radians(trim(s)), math.radians(flap(s))
        cm, cf = xle - xhi, xhi - xte - gap
        lm = _foil_loop(cm, tc["main"], 36)
        lf = _foil_loop(cf, tc["flap"], 36)
        # element frame: chord along -x from the leading edge; rotate about the mast (main LE) by a to leeward
        def turn(px, py, ang, ox, oy):
            # (px, py) in the boat's x, y; rotate about (ox, oy) so that the trailing edge swings to +y
            dx, dy = px - ox, py - oy
            return ox + dx * math.cos(ang) + dy * math.sin(ang), oy - dx * math.sin(ang) + dy * math.cos(ang)
        mx, my = xle - lm[:, 0], lm[:, 1]
        mx, my = turn(mx, my, a, xle, 0.0)
        hx, hy = turn(xhi, 0.0, a, xle, 0.0)
        fx, fy = hx - gap * math.cos(a) - lf[:, 0], hy + lf[:, 1]
        fx, fy = turn(fx, fy, a + f, hx, hy)
        mains.append(np.column_stack([mx, my, np.full(len(mx), z)]))
        flaps.append(np.column_stack([fx, fy, np.full(len(fx), z)]))
    return loft(np.array(mains)), loft(np.array(flaps)), dict(le_foot=np.array([xl[0], 0, zl[0]]), tip=np.array([xl[-1], 0, zl[-1]]))


def _flap_angle(spec, angles):
    """The flap's angle at a fraction s of the span: [foot, tip], or one angle for each control arm (at the foot,
    at each joint and at the tip), changing evenly between them."""
    at = np.r_[0.0, np.asarray(spec.q("wing.flap_joints")) / spec.q("wing.heights")["w24"], 1.0]
    if len(angles) == 2:
        at = at[[0, -1]]
    if len(angles) != len(at):
        raise ValueError(f"trim.flap: give 2 angles (foot, tip) or {len(at)} (one for each control arm), not {len(angles)}")
    return lambda s: float(np.interp(s, at, angles))


def build(configuration: str = "foiling_upwind", trim: dict | None = None, crew: bool | list = True) -> Boat:
    spec = specmod.load("f50")
    li = spec.lines_raw
    cfg = spec.configurations[configuration]
    ride = cfg.get("ride_height", -cfg.get("draft", 0.3))
    hull1, lines = _hull(spec, li, ride)
    cy = spec.q("hull.centre_y")
    parts = []
    for side in (1, -1):
        parts.append(hull1.copy().apply_translation([0, side * cy, 0]))
    # cross beams (estimated): elliptical, between the hull centrelines, just under the sheer
    for nm in ("front_beam", "aft_beam"):
        x0, ch = spec.q(f"platform.{nm}_x"), spec.q(f"platform.{nm}_chord")
        z = float(lines.top(x0 + ch / 2)) - 0.15
        parts.append(tube(np.array([[x0 + ch / 2, -cy, z], [x0 + ch / 2, 0, z], [x0 + ch / 2, cy, z]]), None, n=16,
                          ellipse=[[ch / 2, 0.14]] * 3, heading=[1, 0, 0]))
    bs = spec.q("platform.bowsprit")
    zb = float(lines.top(bs["from_x"])) + bs["z_above_sheer"]
    # the sprit starts inside the front beam, so the platform is one body
    xb = spec.q("platform.front_beam_x") + spec.q("platform.front_beam_chord") / 2
    parts.append(tube(np.array([[xb, 0, float(lines.top(xb)) - 0.15], [(bs["from_x"] + bs["tip_x"]) / 2, 0, zb], [bs["tip_x"], 0, zb]]), 0.07, n=12))
    # appendages: leeward (+y, port) board down, windward raised; T-rudders on both hulls. board.x and rudder.x are the
    # struts' mid-chords. A board leaves the hull on its centreplane (board.y_exit) and is canted out to its elbow,
    # which sits board.elbow_outboard beyond the hull's outer side; raising it slides it up along that line.
    bx, bc, bd = spec.q("board.x"), spec.q("board.chord"), spec.q("board.depth_below_hull")
    span = spec.q("board.tip_span")
    y_exit = cy + spec.q("board.y_exit")
    y_elbow = cy + spec.q("hull.width") / 2 + spec.q("board.elbow_outboard")
    cant = (y_elbow - y_exit) / bd                       # metres outboard per metre down
    b_le = bx + bc / 2
    for side in (1, -1):
        down = side > 0 or cfg.get("boards") == "both down"
        z_elbow = ride - (bd if down else 0.3)
        at = lambda z: np.array([b_le, side * (y_exit + cant * (ride - z)), z])
        parts.append(_strut(at(z_elbow + bd + 0.6), at(z_elbow), bc, 0.12))
        ye = at(z_elbow)[1]
        parts.append(_span_foil(ye, ye - side * span, b_le, z_elbow + 0.02, bc * 0.9, 0.12))
        rcd, rd = spec.q("rudder.chord"), spec.q("rudder.depth_below_hull")
        r_le = spec.q("rudder.x") + rcd / 2
        parts.append(_strut(np.array([r_le, side * cy, ride + 0.4]), np.array([r_le, side * cy, ride - rd]), rcd, 0.12))
        es = spec.q("rudder.elevator_span")
        parts.append(_span_foil(side * cy - es / 2, side * cy + es / 2, r_le + 0.05, ride - rd + 0.03, 0.36, 0.12))
    platform = union(parts)

    step_x = spec.q("wing.step_x")
    foot_z = float(lines.top(step_x)) + spec.q("wing.foot_above_sheer")
    trims = {**cfg["trim"], **(trim or {})}
    tw, tf = trims["wing"], trims["flap"]
    w_main, w_flap, wp = _wing(spec, li, step_x, foot_z, lambda s: tw[0] + (tw[1] - tw[0]) * s, _flap_angle(spec, tf))

    J = spec.q("jib.dims_24")
    tack = np.array([step_x + J["tack_ahead_of_wing_le"], 0, zb + 0.05])
    head_z = foot_z + J["head_above_wing_foot"]
    luff_len = J["luff"]
    dz = head_z - tack[2]
    head = np.array([tack[0] - math.sqrt(max(luff_len**2 - dz**2, 0)), 0, head_z])
    u = (head - tack) / np.linalg.norm(head - tack)
    clew_uv = sails.clew_from_triangle(luff_len, J["foot"], J.get("leech") or _jib_leech(spec, li), 0.05)
    plan = sails.planform_from_leech(luff_len, clew_uv, np.array([[luff_len, 0.05]]))
    jc = sails.Controls.of(trims["jib"])      # sheet; cunningham here is the jib halyard (luff) tension; no vang
    kc, pc = spec.q("jib.camber")
    jib, _ = sails.flown(lambda arc, bend: tack + arc * u, 0.0, luff_len, plan, kc, pc,
                         sails.Controls(sheet=jc.sheet, cunningham=jc.cunningham, outhaul=jc.outhaul), ns=26)

    from ..geometry.rigging import wire
    rs = spec.q("rig.standing")
    # the forestay runs on above the jib head to the wing's leading edge (the hounds); the shrouds meet it there
    a0, a1 = tack[[0, 2]], head[[0, 2]]
    b0_, b1_ = wp["le_foot"][[0, 2]], wp["tip"][[0, 2]]
    M = np.column_stack([a1 - a0, -(b1_ - b0_)])
    ta, tb = np.linalg.solve(M, b0_ - a0)
    hounds = wp["le_foot"] + tb * (wp["tip"] - wp["le_foot"])
    att = hounds + np.array([-0.4, 0, 0])
    rigging = dict(forestay=wire(tack, hounds, d=rs["forestay_diameter"], kind="forestay"))
    xs_ = step_x - rs["shroud_x_aft_of_step"]
    for side, nm in ((1, "port"), (-1, "stbd")):
        rigging[f"shroud_{nm}"] = wire([xs_, side * cy, float(lines.top(xs_))], att + [0, side * 0.12, 0], d=rs["shroud_diameter"], kind="shroud")

    heel = cfg.get("heel", 0.0)
    boat = Boat(spec, configuration, dict(hull=platform, wing=w_main, flap=w_flap), dict(jib=jib),
                dict(wing_foot=wp["le_foot"], wing_tip=wp["tip"], jib_tack=tack, jib_head=head, hounds=hounds,
                     bow_port=np.array([spec.q("hull.loa"), cy, float(lines.top(spec.q("hull.loa") - 1e-3))]),
                     bow_starboard=np.array([spec.q("hull.loa"), -cy, float(lines.top(spec.q("hull.loa") - 1e-3))]),
                     transom_port=np.array([0, cy, float(lines.top(0.0))]), transom_starboard=np.array([0, -cy, float(lines.top(0.0))])),
                dict(ride_height=dict(value=ride, how="configuration")))
    boat.plans = dict(jib=plan)
    boat.rigging = rigging
    entries = crew if isinstance(crew, list) else (cfg.get("crew") if crew else None)
    if entries:
        from ..geometry import crew as crewmod
        boat.crew = crewmod.layout(entries, lines.top, lines.half_breadth, [platform, w_main, w_flap], centre_y=cy,
                                   one_piece=True)
    if heel:
        boat = boat.heeled(heel)   # rotation about x: windward (starboard, -y) hull lifts
        boat.plans = dict(jib=plan)
    return boat


def _jib_leech(spec, li):
    """The traced jib's leech length, scaled like its luff (lines.yaml rig.jib)."""
    J = li["rig"]["jib"]
    p = np.asarray(J["leech"], float)
    luff_px = math.dist(J["head"], J["tack"])
    leech_px = float(np.sum(np.hypot(*np.diff(p, axis=0).T))) + math.dist(J["head"], p[0])
    return spec.q("jib.dims_24")["luff"] * leech_px / luff_px
