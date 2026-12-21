"""ILCA 7 (Laser): hull from the Wikimedia side view and the class deck diagram, sections fitted to the scanned
hull's displacement, foils and spars from the class rules, the MKII sail from the class maxima.

Frame: x forward of the transom foot, y to port, z up from the waterline at 160 kg (boat 80 + sailor 80, fresh
water; the scanned hull's condition, hull.volume_design)."""

from __future__ import annotations

import math

import numpy as np
import yaml
from scipy.optimize import brentq

from .. import spec as specmod
from ..boat import Boat
from ..geometry import sails
from ..geometry.foils import fin
from ..geometry.hull import MonohullLines, build_hull, curve
from ..geometry.mesh import tube, union

RHO_FRESH = 1000.0


def naca_half_widths(t_over_c, chord, xc=None):
    from ..geometry.foils import XC
    x = XC if xc is None else xc
    return 5 * t_over_c * chord * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)


class Lines:
    """The traced lines in the class frame."""

    def __init__(self, spec):
        li = spec.lines_raw
        P = li["profile"]
        c = P["calibration"]
        self.k = spec.q("hull.loa") / (c["x_stern_px"] - c["x_bow_px"])
        self.c = c
        self.dwl_px = c["keel_bottom_px"] - spec.q("hull.draft_canoe") / self.k
        self.P, self.D = P, li["deck"]
        keel = self.m(P["keel_line"])
        # lines.yaml: the drawing's bottom is too flat aft (its transom foot would be 25 mm under water against a
        # dry transom, day_2017). Lift the bottom aft of its lowest point linearly so the transom foot is at z = 0.
        x_low = (c["x_stern_px"] - 254.4) * self.k
        lift = np.where(keel[:, 0] < x_low, (1 - keel[:, 0] / x_low) * (0 - keel[0, 1]), 0.0)
        keel[:, 1] += np.maximum(lift, 0)
        self.keel = keel
        self.sheer = self.m(P["sheer"])
        self.loa = spec.q("hull.loa")

    def m(self, pts):
        p = np.asarray(pts, float)
        return np.column_stack([(self.c["x_stern_px"] - p[:, 0]) * self.k, (self.dwl_px - p[:, 1]) * self.k])

    def half_breadth(self, spec):
        D = self.D["calibration"]
        kl = spec.q("hull.loa") / (D["stern_px"] - D["bow_px"])
        kb = spec.q("hull.beam") / D["beam_px"]
        hb = np.asarray(self.D["half_breadth"], float)
        return np.column_stack([(D["stern_px"] - hb[:, 0]) * kl, hb[:, 1] * kb])

    def monohull(self, spec) -> MonohullLines:
        # the keel line ends at the stem head; the top is the sheer
        stem = self.keel[-1]
        keel = np.vstack([self.keel[:-1], [self.loa, stem[1]]])
        hb = self.half_breadth(spec)
        hb = np.vstack([hb[hb[:, 0] < self.loa - 1e-3], [self.loa, 0.0]])
        return MonohullLines(self.loa, curve(keel), curve(np.vstack([self.sheer, [self.loa, stem[1] + 1e-3]])), curve(hb),
                             curve(spec.q("hull.section_fullness")), deck_camber=spec.q("hull.deck_camber"))


def _blade(x_le, z_tip, z_top, chord, thickness, sweep, radius):
    """A class foil blade, from horizontal sections: parallel edges, a flat bottom with a sharp trailing corner and the
    lower leading corner rounded (rules p. 34). x_le(z) is the leading edge; chord is square to the edges, as the
    rules measure it, so a horizontal section is chord / cos(sweep) long."""
    c = chord / math.cos(sweep)
    zs = np.r_[z_tip + radius * (1 - np.cos(np.linspace(0, math.pi / 2, 7))), np.linspace(z_tip + radius, z_top, 9)[1:]]
    secs = []
    for z in zs:
        h = min((z - z_tip) / radius, 1.0)
        cut = radius * (1 - math.sqrt(max(1 - (1 - h) ** 2, 0.0)))       # how far the rounding sets the edge back
        cc = c - cut
        secs.append((float(x_le(z)) - cut, z, cc, naca_half_widths(thickness / c, cc)))
    return fin(secs)


def _daggerboard(spec):
    sw = math.radians(spec.q("daggerboard.sweep"))
    x0, keel = spec.q("daggerboard.x_leading_edge_at_hull"), -spec.q("hull.draft_canoe")
    depth = spec.q("daggerboard.span_below_keel_line") * math.cos(sw)
    return _blade(lambda z: x0 - math.tan(sw) * (keel - z), keel - depth, keel + 0.20, spec.q("daggerboard.chord"),
                  spec.q("daggerboard.max_thickness"), sw, spec.q("daggerboard.tip_radius"))


def rudder_leading_edge(L: Lines):
    """The traced leading edge (x, z), from where the tip's rounding ends up to the head: the last ten points of
    lines.yaml profile.rudder (its order: head, trailing edge down, tip, leading edge up)."""
    return L.m(L.P["rudder"][-10:])


def _rudder(spec, L: Lines):
    le = rudder_leading_edge(L)
    sweep = math.atan2(le[2, 0] - le[0, 0], le[2, 1] - le[0, 1])          # of the blade below the head

    def x_le(z):
        if z < le[0, 1]:                                                  # straight on to the (rounded) tip
            return le[0, 0] - math.tan(sweep) * (le[0, 1] - z)
        return np.interp(z, le[:, 1], le[:, 0])
    return _blade(x_le, -spec.q("rudder.tip_depth"), 0.12, spec.q("rudder.chord"), spec.q("rudder.max_thickness"),
                  sweep, spec.q("rudder.tip_radius"))


def _fit(spec, lines, extra):
    from .. import hydrostatics as hs
    target = spec.q("hull.volume_design")

    def vol(k):
        return hs.below(union([build_hull(lines, k, nx=90, nz=18)] + extra), 0.0)["volume"] - target
    return brentq(vol, 0.3, 6.0, xtol=1e-3)


_K = {}


def build(configuration: str = "upwind", trim: dict | None = None, crew: bool | list = True) -> Boat:
    spec = specmod.load("ilca7")
    L = Lines(spec)
    lines = L.monohull(spec)
    board, rud = _daggerboard(spec), _rudder(spec, L)
    if "k" not in _K:
        _K["k"] = _fit(spec, lines, [board, rud])
    k = _K["k"]
    hull = union([build_hull(lines, k), board, rud])

    # rig: mast heel below the deck, raked; gooseneck and sail luff from the rules
    mx = spec.q("deck.mast_x")
    deck_z = float(lines.top(mx)) + spec.q("hull.deck_camber")
    heel = deck_z - spec.q("rig.mast_step_depth")
    rake = math.radians(spec.q("rig.mast_rake"))
    up = np.array([-math.sin(rake), 0, math.cos(rake)])
    base = np.array([mx, 0, heel])
    length = spec.q("rig.mast_length")
    sec = spec.q("rig.mast_section")
    aft = np.array([-math.cos(rake), 0, -math.sin(rake)])

    def mast_at(arc, bend):
        """Point on the mast's centreline `arc` m up from the heel; the top section bends aft (the vang bends an
        ILCA's unstayed mast, the top most), as height squared above the deck."""
        Lm = length - spec.q("rig.mast_step_depth")
        u = max(arc - spec.q("rig.mast_step_depth"), 0.0) / Lm
        # the bend does not stretch the mast: the height along it drops by the arc the sideways offset takes up
        # (integral of (d offset / ds)^2 / 2 for offset = bend u^2)
        return base + (arc - 2.0 / 3.0 * bend**2 * u**3 / Lm) * up + bend * u**2 * aft

    m = spec.q("sails.main")
    luff, foot, leech = m["luff"], m["foot"], m["leech"]
    head = np.array([luff, 0.0])

    # ERS (which the class rules' terms follow): leech length is the straight head point to clew point distance, the
    # head point being the front corner of the luff sleeve. The leech is nearly straight, with the class diagram's
    # small round; the luff's round is what the rule's widths then leave (they run from the leech to the nearest
    # point of the luff). All are measured from the front of the sleeve, round the mast; the sail itself starts at
    # the mast's aft side.
    shape = spec.q("sails.main_shape")
    clew = sails.clew_from_triangle(luff, foot, leech, 0.0)
    aft_head = head + [0, shape["head_width"]]
    along = (aft_head - clew) / np.linalg.norm(aft_head - clew)
    out = np.array([-along[1], along[0]]) if along[0] > 0 else np.array([along[1], -along[0]])
    lp = np.array([clew + f * (aft_head - clew) + r * out for f, r in zip((0.25, 0.5, 0.75), shape["leech_round"])])
    luff_round = sails.luff_round_for(luff, lp, (m["quarter_width"], m["half_width"], m["three_quarter_width"]))
    sleeve = np.array([0, sec["bottom"]["od"] / 2 + 0.035])
    plan = sails.planform_from_leech(luff, clew - sleeve, np.vstack([lp, aft_head]) - sleeve, luff_round)
    plan.foot_round = m["half_foot_to_head"] - float(np.linalg.norm(head - clew / 2))
    tack_arc = spec.q("rig.gooseneck_height_on_mast") + 0.05
    ns = 30
    cfg = spec.configurations[configuration]
    ctl = sails.Controls.of({**cfg["trim"], **(trim or {})}["main"])
    kc, pc = spec.q("sails.cambers")["main"]
    main, minfo = sails.flown(mast_at, tack_arc, luff, plan, kc, pc, ctl, ns=ns, max_bend=0.8, offset=(-0.035, 0, 0))
    tack = main[0, 0] - np.array([-0.035, 0, 0])
    luff_pts = main[:, 0]
    zs = np.linspace(0, length, 24)
    r = np.where(zs < spec.q("rig.mast_bottom_section_length_max"), sec["bottom"]["od"] / 2, sec["top"]["od"] / 2)
    mast = tube(np.array([mast_at(a, minfo["mast_bend"]) for a in zs]), r, n=14)
    fd = main[0, -1] - main[0, 0]
    fd /= np.linalg.norm(fd)
    bd = spec.q("rig.boom_diameter")
    b0 = tack - 0.03 * fd - np.array([0, 0, bd / 2])
    boom = tube(np.vstack([b0, b0 + fd * spec.q("rig.boom_length_max") / 2, b0 + fd * spec.q("rig.boom_length_max")]), bd / 2, n=12)

    points = dict(stem_head=np.array([L.loa, 0, float(lines.top(L.loa - 1e-3))]),
                  transom_top=np.array([0, 0, float(lines.top(0.0))]), transom_foot=np.array([0, 0, float(lines.keel(0.0))]),
                  masthead=mast_at(length, minfo["mast_bend"]), main_tack=tack, main_head=luff_pts[-1], clew=main[0, -1], boom_end=b0 + fd * spec.q("rig.boom_length_max"))
    boat = Boat(spec, configuration, dict(hull=hull, mast=mast, boom=boom), dict(main=main), points,
                dict(section_scale=dict(value=k, how=f"sections scaled so the hull with its foils displaces hull.volume_design "
                                                    f"({spec.q('hull.volume_design')} m3) at the waterline")))
    boat.plans = dict(main=plan)
    boat.monohull = lines
    boat.controls = dict(main=dict(minfo, **ctl.__dict__))
    from ..geometry.rigging import wire
    rr = spec.q("rig.running")
    bl = spec.q("rig.boom_length_max")
    on_boom = lambda d: b0 + fd * d
    deck_at = lambda x: float(lines.top(x)) + spec.q("hull.deck_camber")
    vm = mast_at(spec.q("rig.mast_step_depth") + rr["vang_mast_height"], 0.0)
    tx = rr["traveller_x"]
    tz = float(lines.top(tx))
    hy = rr["traveller_half_span"]
    tblock = np.array([tx + 0.05, 0.0, tz + rr["traveller_block_height"]])
    boom_end = on_boom(bl - 0.08)
    rat = np.array([rr["ratchet_x"], 0.0, float(lines.keel(rr["ratchet_x"])) + 0.30 + rr["ratchet_height"]])
    boat.rigging = dict(
        vang=wire(vm, on_boom(rr["vang_boom_from_mast"]), d=rr["vang_bundle_diameter"], kind="vang", material="line"),
        traveller=wire([tx, hy, tz], tblock, [tx, -hy, tz], d=rr["sheet_diameter"], kind="traveller", material="line"),
        mainsheet=wire(tblock, boom_end, on_boom(rr["sheet_block_on_boom"]), rat, d=rr["sheet_diameter"], kind="sheet",
                       material="line"),
    )
    entries = crew if isinstance(crew, list) else (cfg.get("crew") if crew else None)
    if entries:
        from ..geometry import crew as crewmod
        boat.crew = crewmod.layout(entries, lambda x: lines.top(x) + spec.q("hull.deck_camber") * 0.3, lines.half_breadth,
                                   [hull, mast, boom])
    return boat
