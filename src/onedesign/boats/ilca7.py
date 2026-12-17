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


def _daggerboard(spec):
    c, t = spec.q("daggerboard.chord"), spec.q("daggerboard.max_thickness")
    span = spec.q("daggerboard.span_below_keel_line")
    sw = math.radians(spec.q("daggerboard.sweep"))
    x0 = spec.q("daggerboard.x_leading_edge_at_hull")
    depth = span * math.cos(sw)
    secs = []
    for f in np.r_[np.linspace(1.0, 0.86, 4), np.linspace(0.8, -0.25, 6)]:
        z = -0.10 - depth * f
        cc = c * (np.sqrt(max(1 - ((f - 0.86) / 0.14) ** 2, 0.08)) if f > 0.86 else 1.0)
        x_le = x0 - math.tan(sw) * (depth * f) - (c - cc) * 0.5
        secs.append((x_le, z, cc, naca_half_widths(t / c, cc)))
    return fin(secs)


def _rudder(spec, L: Lines):
    c, t = spec.q("rudder.chord"), spec.q("rudder.max_thickness")
    tip = -spec.q("rudder.tip_depth")
    pts = L.m(L.P["rudder"])
    le = pts[-8:]                                   # the leading edge, tip up to the head (drawing)
    le = le[np.argsort(le[:, 1])]
    secs = []
    for z in np.linspace(tip + 0.03, 0.12, 8):
        x_le = float(np.interp(z, le[:, 1], le[:, 0]))
        cc = c if z > tip + 0.06 else c * 0.75
        # the blade's chord runs aft (towards -x) of its leading edge
        secs.append((x_le, z, cc, naca_half_widths(t / c, cc)))
    return fin(secs)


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
        u = max(arc - spec.q("rig.mast_step_depth"), 0.0) / (length - spec.q("rig.mast_step_depth"))
        return base + arc * up + bend * u**2 * aft

    m = spec.q("sails.main")
    luff, foot, leech = m["luff"], m["foot"], m["leech"]
    head = np.array([luff, 0.0])

    def plan_for(straight):
        clew = sails.clew_from_triangle(luff, foot, straight, 0.0)
        mid = sails.leech_point(clew, head, m["half_width"])
        q1 = sails.leech_point(clew, mid, m["quarter_width"], between=(clew, mid))
        q3 = sails.leech_point(mid, head, m["three_quarter_width"], between=(mid, head))
        return sails.planform_from_leech(luff, clew, np.array([q1, mid, q3, head]))

    # ERS (which the class rules' terms follow): leech length is the straight head point to clew point distance
    plan = plan_for(leech)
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
