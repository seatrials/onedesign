"""Hobie 16: two asymmetric hulls without boards, from the builder's side view and the 1971 plan and front view; the raised
frame and trampoline, kick-up rudders, a rotating mast, a fully battened main with its boom, and the jib on a bridle.

Frame: x forward of the transoms, y to port, z up from the waterline at 274.45 kg (the class's lightest boat and crew,
upright and level). Leeward is +y. No boards: the hulls themselves carry the side force, their outboard sides the flatter."""

from __future__ import annotations

import math

import numpy as np

from .. import hydrostatics as hs
from .. import spec as specmod
from ..boat import Boat
from ..geometry import sails
from ..geometry.foils import XC, fin
from ..geometry.hull import curve
from ..geometry.mesh import loft, tube, union
from ..geometry.rigging import wire


class Lines:
    """The drawings in metres: x forward of the transom, z up from the lowest point of the keel line."""

    def __init__(self, spec):
        self.li = li = spec.lines_raw
        self.S = S = li["side"]
        c = S["calibration"]
        self.c, self.loa = c, spec.q("hull.loa")
        self.k = self.loa / (c["x_bow_px"] - c["x_stern_px"])
        self.camber = spec.q("hull.deck_camber")
        L = self.loa
        tip = self.m(S["keel_line"])[-1]
        self.keel = curve(np.vstack([self.m(S["keel_line"]), [L, tip[1] + 0.02]]))
        self.gunwale = curve(np.vstack([[0.0, self.m(S["gunwale"])[0, 1]], self.m(S["gunwale"]), [L, tip[1] + 0.022]]))
        self.deck = curve(np.vstack([[0.0, self.m(S["deck_top"])[0, 1]], self.m(S["deck_top"])[1:], [L, self.m(S["deck_top"])[-1, 1] + 0.01]]))
        B = li["plan"]["breadth"]
        side = lambda i: np.array([[r[0], r[i]] for r in B if r[i] is not None])
        # the plan's first and last rows are a little inside the ends: run on to the transom, and to a 1 cm wide stem
        out, ins = side(1), side(2)
        aft, fwd = [(q[0] - q[1]) / 2 for q in ((out[0, 1], ins[0, 1]), (out[-1, 1], ins[-1, 1]))]
        self.out = curve(np.vstack([[0, 2 * out[0, 1] - out[1, 1]], out, [L, fwd + 0.005]]))
        self.ins = curve(np.vstack([[0, 2 * ins[0, 1] - ins[1, 1]], ins, [L, 0.005 - fwd]]))
        # the front view puts the keel outboard of the deck's middle; it must run back to it at the stem, and at the transom,
        # where the rudders hang on the middle. How it gets there is an estimate.
        self.keel_y = curve([[0, aft], [1.6, 0], [2.6, 0], [3.6, 0], [L, fwd]])
        f = np.array(li["front"]["section"])
        # the last reading is at 0.91 of the depth: close the bottom with a round of the same breadth
        t = np.linspace(f[-1, 0], 1, 9)[1:]
        r = np.sqrt(np.clip(1 - ((t - f[-1, 0]) / (1 - f[-1, 0])) ** 2, 0, 1))
        self.section = [curve(np.vstack([f[:, [0, j]], np.column_stack([t, f[-1, j] * r])])) for j in (1, 2)]

    def m(self, pts):
        p = np.asarray(pts, float)
        return np.stack([(p[..., 0] - self.c["x_stern_px"]) * self.k, (self.c["keel_px"] - p[..., 1]) * self.k], axis=-1)

    def ring(self, x, n=22, nd=9):
        """The port hull's section at x, y measured outboard (+) from the keel's place amidships: keel, up the outboard side and
        the lip, across the deck, down the inboard side."""
        zk, zg = float(self.keel(x)), float(self.gunwale(x))
        zg = max(zg, zk + 1e-3)
        o, i, k = float(self.out(x)), float(self.ins(x)), float(self.keel_y(x))
        t = 1 - (1 - np.linspace(0, 1, n)) ** 1.6                         # depth fractions, close together at the keel
        so, si = np.maximum(self.section[0](t), 0), np.maximum(self.section[1](t), 0)
        z = zg - t * (zg - zk)
        up_o = np.column_stack([k + (o - k) * so, z])[::-1]
        dn_i = np.column_stack([k - (i + k) * si, z])
        zt = max(float(self.deck(x)), zg + 1e-3)                         # top of the lip
        s = np.linspace(0, 1, nd + 2)[1:-1]
        deck = np.column_stack([o - (o + i) * s, zt + self.camber * (o + i) / 0.37 * 4 * s * (1 - s)])
        deck = np.vstack([[o, zt], deck, [-i, zt]])
        return np.vstack([up_o, deck, dn_i[:-1]])

    def hull(self, nx=120):
        """The port hull, keel line on y = 0."""
        u = np.linspace(0, 1, nx)
        xs = self.loa * (1 - (1 - u) ** 1.5)                              # stations close up towards the stem
        rings = [np.column_stack([np.full(len(r), x), r]) for x in xs for r in [self.ring(x)]]
        return loft(np.array(rings))


def _shift(mesh, *d):
    return mesh.copy().apply_translation(d)


def _rudder(spec, L: Lines):
    """The blade, down: the drawing's outline, the rule's largest thickness."""
    p = L.m(L.S["rudder"])
    tip = int(np.argmin(p[:, 1]))
    te, le = p[: tip + 1][::-1], np.vstack([p[tip:], [p[-1, 0], p[0, 1]]])
    T = spec.q("rudder.thickness")
    z0 = p[tip, 1]
    x_te, x_le = curve(te[:, ::-1]), curve(le[np.r_[True, np.diff(le[:, 1]) > 0]][:, ::-1])
    half = lambda t: 5 * t * (0.2969 * np.sqrt(XC) - 0.1260 * XC - 0.3516 * XC**2 + 0.2843 * XC**3 - 0.1036 * XC**4)
    secs = []
    for z in z0 + (p[0, 1] - z0) * np.linspace(0.004, 1, 24) ** 1.4:
        a, f = float(x_te(z)), float(x_le(z))
        th = np.interp(z - z0, [0, T["near_tip_at"], T["near_tip_at"] + T["taper"]], [T["near_tip"] * 0.5, T["near_tip"], T["top"]])
        chord = max(f - a, 0.02)
        secs.append(((f + a) / 2 + chord / 2, z, chord, half(min(th, 0.5 * chord))))
    return fin(secs)


def _hulls(spec, L, cy):
    """Both hulls with their rudder blades, z from the keel. Each hull is the other's mirror image."""
    port = L.hull()
    y_r = cy + (float(L.out(0.0)) - float(L.ins(0.0))) / 2                 # the blades hang on the transoms' middles
    blade = _rudder(spec, L)
    port = _shift(port, 0, cy, 0)
    stbd = port.copy()
    stbd.apply_transform(np.diag([1.0, -1.0, 1.0, 1.0]))
    if stbd.volume < 0:
        stbd.invert()
    return port, stbd, [_shift(blade, 0, s * y_r, 0) for s in (1, -1)], y_r


_CACHE = {}


def waterline(spec, L, cy):
    """Height of the design waterline above the keel: where hulls and rudder blades displace hull.displacement_design."""
    if "z" not in _CACHE:
        port, stbd, blades, _ = _hulls(spec, L, cy)
        whole = union([port, stbd] + blades)
        _CACHE["z"] = hs.waterline_for(whole, spec.q("hull.displacement_design"), spec.q("hull.water_density"))
    return _CACHE["z"]


def _frame(spec, L, cy, z_k):
    """Crossbars, side bars, corner castings, pylons and the dolphin striker; the trampoline; tillers and their crossbar."""
    F = L.S["frame"]
    d, ys = spec.q("frame.bar_diameter"), spec.q("frame.side_y")
    zt, zb = (float(L.m([0, F[k]])[1]) for k in ("top", "bottom"))
    z = (zt + zb) / 2 - z_k
    xf, xa = (spec.q("frame.crossbar_x")[k] for k in ("front", "aft"))
    parts = [tube(np.array([[x, -ys, z], [x, 0, z], [x, ys, z]]), d / 2, n=16) for x in (xf, xa)]
    parts += [tube(np.array([[xa, s * ys, z], [xf, s * ys, z]]), d / 2, n=16, heading=[0, 1, 0]) for s in (1, -1)]
    pw = spec.q("frame.pylon_width")
    for x in (xf, xa):
        for s in (1, -1):
            parts.append(tube(np.array([[x - 0.07, s * ys, z], [x + 0.07, s * ys, z]]), (zt - zb) / 2, n=16, heading=[0, 1, 0]))
            parts.append(tube(np.array([[x, s * cy, float(L.gunwale(x)) - z_k - 0.05], [x, s * cy, z]]), None, n=14, ellipse=[pw[0] / 2, pw[1] / 2]))
    # dolphin striker: the rod from corner to corner under the front crossbar, and its post under the mast
    zd = z - spec.q("frame.dolphin_striker_drop")
    parts.append(tube(np.array([[xf, -ys + 0.05, z - 0.01], [xf, 0, zd], [xf, ys - 0.05, z - 0.01]]), 0.006, n=8, heading=[1, 0, 0]))
    parts.append(tube(np.array([[xf, 0, zd - 0.005], [xf, 0, z]]), 0.012, n=10))
    frame = union(parts)
    t = spec.q("frame.trampoline_thickness")
    x0, x1, yt = xa, xf, ys
    zc = z + d / 2 - 0.028
    box = np.array([[[x, y, zc + h] for y, h in ((-yt, -t / 2), (yt, -t / 2), (yt, t / 2), (-yt, t / 2))] for x in (x0, x1)])
    return frame, loft(box), dict(z=z, front_x=xf, aft_x=xa)


def _tillers(spec, L, y_r, z_k):
    p = L.m(L.S["tiller"])
    p[:, 1] -= z_k
    half = spec.q("rudder.tiller_bar_length") / 2
    parts = []
    for s in (1, -1):
        y = [half, (half + y_r) / 2, y_r, y_r]
        # along the drawn tiller to the rudder's head, then down to the blade's top
        P = np.array([[*p[0], y[0]], [*p[1], y[1]], [*p[2], y[2]], [-0.18, L.m(L.S["rudder"])[0, 1] - z_k - 0.05, y[3]]])
        parts.append(tube(np.column_stack([P[:, 0], s * P[:, 2], P[:, 1]]), 0.016, n=10, heading=[0, 1, 0]))
    parts.append(tube(np.array([[p[0, 0], -half, p[0, 1]], [p[0, 0], half, p[0, 1]]]), 0.014, n=10))
    return union(parts), np.array([p[0, 0], 0.0, p[0, 1]])


def _sail_plan(pts):
    """A drawn sail (tack, clew, up the leech, aft head point, head) as a flat planform."""
    tack, head = pts[0], pts[-1]
    luff = float(np.linalg.norm(head - tack))
    u = (head - tack) / luff
    v = np.array([-u[1], u[0]]) if -u[1] < 0 else np.array([u[1], -u[0]])     # aft
    uv = np.column_stack([(pts - tack) @ u, (pts - tack) @ v])
    return luff, sails.planform_from_leech(luff, uv[1], uv[2:-1])


def build(configuration: str = "upwind", trim: dict | None = None, crew: bool | list = True) -> Boat:
    spec = specmod.load("hobie16")
    L = Lines(spec)
    cy = spec.q("hull.centre_y")
    z_k = waterline(spec, L, cy)
    port, stbd, blades, y_r = _hulls(spec, L, cy)
    hull = _shift(union([port, stbd] + blades), 0, 0, -z_k)
    frame, tramp, fr = _frame(spec, L, cy, z_k)
    tillers, tiller_mid = _tillers(spec, L, y_r, z_k)
    S = L.S
    at = lambda p, y=0.0: np.insert(L.m(p) - [0, z_k], 1, y)

    cfg = spec.configurations[configuration]
    trims = {**cfg["trim"], **(trim or {})}
    # the mast turns on its foot, its fore edge to windward (-y)
    foot, rake = at(S["mast_foot"]), math.radians(spec.q("rig.mast_rake"))
    up = np.array([-math.sin(rake), 0, math.cos(rake)])
    turn = math.radians(trims["mast_rotation"])
    fore = np.array([math.cos(turn), -math.sin(turn), 0.0])
    fore -= (fore @ up) * up
    fore /= np.linalg.norm(fore)
    chord, wide = spec.q("rig.mast_section")
    length = spec.q("rig.mast_length")
    # its foot stands in a casting on the front crossbar
    mast = tube(np.array([foot + a * up for a in np.linspace(0, length, 12)]), None, n=20, ellipse=[chord / 2, wide / 2], heading=fore)
    step = tube(np.array([[fr["front_x"], 0, fr["z"]], foot + 0.03 * up]), 0.022, n=12)
    frame = union([frame, step])

    pm, pj = L.m(S["main"]) - [0, z_k], L.m(S["jib"]) - [0, z_k]
    luff, plan = _sail_plan(pm)
    tack = np.insert(pm[0], 1, 0.0)
    kc, pc = spec.q("sails.cambers")["main"]
    arc0 = float((tack - foot) @ up)
    main, minfo = sails.flown(lambda a, bend: foot + a * up, arc0, luff, plan, kc, pc, sails.Controls.of(trims["main"]), ns=34,
                              offset=-(chord / 2) * fore)
    jl, jplan = _sail_plan(pj)
    jt, jh = np.insert(pj[0], 1, 0.0), np.insert(pj[-1], 1, 0.0)
    ju = (jh - jt) / np.linalg.norm(jh - jt)
    kc, pc = spec.q("sails.cambers")["jib"]
    jib, _ = sails.flown(lambda a, bend: jt + a * ju, 0.0, jl, jplan, kc, pc, sails.Controls.of(trims["jib"]), ns=28)

    # the boom hangs just under the foot of the main
    fd = main[0, -1] - main[0, 0]
    fd /= np.linalg.norm(fd)
    hi, bw = spec.q("rig.boom_section")
    under = np.array([0, 0, -(hi / 2 + 0.012)])
    b0 = main[0, 0] + under + 0.01 * fd
    b1 = b0 + fd * spec.q("rig.boom_length")
    boom = tube(np.array([b0, (b0 + b1) / 2, b1]), None, n=16, ellipse=[hi / 2, bw / 2], heading=[0, 0, 1])

    hounds, crownp = at(S["forestay"][0]), at(S["forestay"][1])
    bow = at(S["bow_tang"])
    y_bow = cy + (float(L.out(bow[0])) - float(L.ins(bow[0]))) / 2
    plate = at(S["chainplate"])
    y_plate = cy + float(L.out(plate[0]))
    d = spec.q("rig.wire_diameter")
    rig = dict(forestay=wire(hounds, crownp, d=d["forestay"], kind="forestay"))
    for s, nm in ((1, "port"), (-1, "stbd")):
        rig[f"shroud_{nm}"] = wire(hounds, [plate[0], s * y_plate, plate[2]], d=d["shroud"], kind="shroud")
        rig[f"bridle_{nm}"] = wire(crownp, [bow[0], s * y_bow, bow[2]], d=d["bridle"], kind="forestay")
    # mainsheet: from the boom above the aft crossbar down to its traveller; jib sheet to the track on the front crossbar
    car = np.array([fr["aft_x"], 0.0, fr["z"] + 0.05])
    sb = b0 + fd * float(np.clip((b0[0] - fr["aft_x"]) / max(-fd[0], 0.3), 0.5, spec.q("rig.boom_length") - 0.15))
    car[1] = float(np.clip(sb[1], -0.8, 0.8))
    rig["mainsheet"] = wire(sb, car, d=0.03, kind="sheet", material="line", basis="six parts, drawn as one")
    jc = jib[0, -1]
    rig["jib_sheet"] = wire(jc, [fr["front_x"], float(np.clip(jc[1], -0.9, 0.9)), fr["z"] + 0.05], d=0.02, kind="sheet", material="line")

    points = dict(hounds=hounds, mast_foot=foot, masthead=foot + length * up, main_tack=main[0, 0], main_head=main[-1, 0], main_clew=main[0, -1],
                  jib_tack=jt, jib_head=jh, jib_clew=jc, boom_end=b1, bow_port=np.array([L.loa, y_bow, float(L.deck(L.loa)) - z_k]),
                  bow_starboard=np.array([L.loa, -y_bow, float(L.deck(L.loa)) - z_k]),
                  transom_port=np.array([0, y_r, float(L.deck(0.0)) - z_k]), transom_starboard=np.array([0, -y_r, float(L.deck(0.0)) - z_k]),
                  front_crossbar=np.array([fr["front_x"], 0, fr["z"]]), aft_crossbar=np.array([fr["aft_x"], 0, fr["z"]]),
                  rudder_tip=np.array([float(L.m(S["rudder"])[3, 0]), y_r, float(L.m(S["rudder"])[:, 1].min()) - z_k]))
    boat = Boat(spec, configuration, dict(hull=hull, frame=frame, trampoline=tramp, tillers=tillers, mast=mast, boom=boom),
                dict(main=main, jib=jib), points,
                dict(draft=dict(value=z_k, how="hull bottoms below the waterline at hull.displacement_design, hulls level")))
    boat.plans = dict(main=plan, jib=jplan)
    boat.controls = dict(main=minfo)
    boat.lines = L
    boat.rigging = rig

    entries = crew if isinstance(crew, list) else (cfg.get("crew") if crew else None)
    if entries:
        from ..geometry import crew as crewmod
        ys, A = spec.q("frame.side_y"), spec.q("crew.trapeze_ankles")
        placed = []
        for e in entries:
            e = dict(e)
            if e.pop("ankles", None):
                e["ankles"] = [-(ys + A["outboard"]), fr["z"] + A["z"]]
            if e.pop("seat_on_frame", None):
                e["seat"] = [-ys, fr["z"] + spec.q("frame.bar_diameter") / 2]
            placed.append(e)
        boat.crew = crewmod.layout(placed, lambda x: float(L.deck(x)) - z_k, L.out, [hull, frame, tramp, tillers, mast, boom], centre_y=cy)
        # each sailor on the wire hangs from the hounds by a hook at the front of the harness
        for n, c in boat.crew.items():
            if c.pose == "trapeze":
                hip, sh = c.joints["hip_c"], c.joints["shoulder_c"]
                hook = hip + 0.12 * (sh - hip) / np.linalg.norm(sh - hip) + np.array([0, 0.05, 0.14])
                rig[f"trapeze_{n}"] = wire(hounds, hook, d=d["trapeze"], kind="trapeze")
        if "helm" in boat.crew:
            rig["tiller_extension"] = wire(tiller_mid, boat.crew["helm"].joints["hand_right"], d=0.02, kind="tiller", material="spar")
    return boat
