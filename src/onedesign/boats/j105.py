"""The J/105, built from src/onedesign/data/j105 (class.yaml and lines.yaml).

Sources by part:
  canoe body    keel line, sheer, reverse transom: the J/Boats profile; outline: the J/Boats deck plan; section
                fullness: fitted so that the boat displaces the published 3515 kg at the published 1.98 m draft
  keel          planform and bulb profile: the profile drawing; fin section: the class shoal keel offsets'
                section (estimate: the standard keel's offsets are not published); bulb width: estimate
  rudder        the class official rudder offsets, placed by the profile drawing
  rig           mast placed by J (published) and raked as drawn; section from the ORC certificate; boom height
                BAS (ORC); bowsprit end at TPS (ORC), its height and the tube's line from photos
  sails         main and jib: class rule maxima (= the ORC class sample's measurements); spinnaker: the ORC
                class sample's; cambers and trims: estimates
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from .. import spec as specmod
from ..boat import Boat
from ..geometry import foils, sails
from ..geometry.hull import MonohullLines, build_hull, curve
from ..geometry.mesh import loft, tube, union

RHO_SEA = 1025.0  # kg/m3 (the builder's displacement is taken in sea water)

# Class official rudder offsets (J/Boats 2002-05-14), mm. Sections 1..6, 280 mm apart down from the top of
# the trailing edge; chords; minimum half widths at the chord stations XC (foils.XC; the table starts at .0125)
RUDDER_CHORDS = [730, 700, 640, 550, 430, 300]
RUDDER_HALF_WIDTHS = np.array([
    [15.0, 13.2, 11.4, 9.6, 7.8, 6.0], [20.5, 18.1, 15.7, 13.3, 10.9, 8.5], [28.1, 24.8, 21.5, 18.2, 14.9, 11.6],
    [33.2, 29.3, 25.4, 21.5, 17.6, 13.7], [37.2, 32.8, 28.4, 24.0, 19.6, 15.2], [42.3, 37.3, 32.3, 27.3, 22.3, 17.3],
    [45.6, 40.2, 34.8, 29.4, 24.0, 18.6], [47.3, 41.7, 36.1, 30.5, 24.9, 19.3], [47.5, 41.9, 36.3, 30.7, 25.1, 19.5],
    [45.9, 40.5, 35.1, 29.7, 24.3, 18.9], [41.7, 36.8, 31.9, 27.0, 22.1, 17.2], [35.8, 31.6, 27.4, 23.2, 19.0, 14.8],
    [28.9, 25.5, 22.1, 18.7, 15.3, 11.9], [20.5, 18.1, 15.7, 13.3, 10.9, 8.5], [11.2, 9.9, 8.6, 7.3, 6.0, 4.7],
    [1.5, 1.5, 1.5, 1.5, 1.5, 1.5]]).T  # (6 sections, 16 stations)
RUDDER_SPACING, RUDDER_SWEEP = 0.280, 16.7  # m, deg (leading edge, straight)
# Class shoal keel offsets, fin section 1 (chord 1320 mm), mm
SHOAL_FIN_HALF_WIDTHS = [20.1, 27.9, 37.9, 44.8, 49.9, 57.0, 61.2, 63.4, 64.0, 61.9, 56.5, 48.6, 39.1, 27.9, 14.7, 2.5]
SHOAL_FIN_CHORD = 1320.0


def _with_nose(hw):
    return np.r_[0.0, hw]


class J105Lines:
    """The traced lines in metres."""

    def __init__(self, spec):
        P = spec.lines_raw["profile"]
        cal = P["calibration"]
        s = (cal["x_bow_px"] - cal["x_stern_px"]) / spec.q("hull.loa")
        z_dwl_px = cal["keel_bottom_px"] - spec.q("hull.draft") * s
        self.prof = specmod.Drawing(spec, "profile", z_px_dwl=z_dwl_px)
        D = spec.lines_raw["deck"]
        dc = D["calibration"]
        self.loa = spec.q("hull.loa")
        self.beam = spec.q("hull.beam")
        hb = np.asarray(D["half_breadth"], float)
        self.plan_x = lambda px: (np.asarray(px, float) - dc["x_stern_px"]) / (dc["x_bow_px"] - dc["x_stern_px"]) * self.loa
        self.plan_scale = dc["beam_px"] / self.beam
        self.half_breadth = np.column_stack([self.plan_x(hb[:, 0]), hb[:, 1] / self.plan_scale])
        self.keel_line = self.prof.xz(P["keel_line"])
        self.sheer = self.prof.xz(P["sheer"])
        self.transom = self.prof.xz(P["transom"])
        # the sheer brought to ORC's measured freeboards (hull.sheer_correction)
        sc = np.asarray(spec.q("hull.sheer_correction"), float)
        xs_c, dz_c = self.loa - sc[:, 0], sc[:, 1]
        o = np.argsort(xs_c)
        self.sheer_dz = lambda x: np.interp(x, xs_c[o], dz_c[o])
        self.sheer[:, 1] += self.sheer_dz(self.sheer[:, 0])
        self.transom[1, 1] += float(self.sheer_dz(self.transom[1, 0]))
        self.keel = {k: self.prof.xz(v) for k, v in P["keel"].items()}
        self.rudder = {k: self.prof.xz(v) for k, v in P["rudder"].items()}
        self.mast = {k: self.prof.xz(v) for k, v in P["mast"].items()}
        self.boom = {k: self.prof.xz([v])[0] for k, v in P["boom"].items()}
        self.sprit = {k: self.prof.xz([v])[0] for k, v in P["bowsprit"].items()}
        cr = P["coachroof"]
        self.coachroof_aft = float(self.prof.x(cr["aft_face_x"]))
        self.coachroof_crown = self.prof.xz(cr["crown"])
        self.coachroof_side_top = float(self.prof.z(cr["side_top"]))
        cp = np.asarray(D["coachroof"], float)
        self.coachroof_plan = np.column_stack([self.plan_x(cp[:, 0]), cp[:, 1] / self.plan_scale])
        self.sea_line_z = float(self.prof.z(cal["sea_line_px"]))

    def monohull(self, spec) -> MonohullLines:
        x_deck = float(self.transom[1, 0])
        sheer = curve(np.vstack([[[0.0, self.sheer[0, 1]]], self.sheer]))
        tr = self.transom

        def top(x):
            x = np.asarray(x, float)
            zt = tr[0, 1] + (tr[1, 1] - tr[0, 1]) * np.clip(x / tr[1, 0], 0, 1)
            return np.where(x < x_deck, np.minimum(zt, sheer(x)), sheer(x))

        class _Top:
            def __call__(self, x):
                return top(x)

        full = np.asarray(spec.q("hull.section_fullness"), float)
        return MonohullLines(
            length=self.loa, keel=curve(self.keel_line), top=_Top(), half_breadth=curve(self.half_breadth),
            fullness=curve(full), deck_from=x_deck, deck_camber=spec.q("hull.deck_camber"))


def _keel(L: J105Lines, spec):
    le, te = L.keel["leading_edge"], L.keel["trailing_edge"]
    z_root, z_tip = le[0, 1], le[1, 1]
    tc = spec.q("keel.section_t_over_c")
    hw_norm = _with_nose(SHOAL_FIN_HALF_WIDTHS)

    def at(z):
        f = (z - z_tip) / (z_root - z_tip)
        x_le = le[1, 0] + f * (le[0, 0] - le[1, 0])
        x_te = te[1, 0] + f * (te[0, 0] - te[1, 0])
        return x_le, x_le - x_te

    secs = []
    for z in np.r_[np.linspace(z_tip, z_root, 8), z_root + 0.30]:
        x_le, c = at(min(z, z_root))
        secs.append((x_le, z, c, foils.scaled_half_widths(hw_norm, SHOAL_FIN_CHORD, c, tc)))
    fin = foils.fin(secs)

    bb, bt = L.keel["bulb_bottom"], L.keel["bulb_top"]
    from ..geometry.hull import curve as _c
    zbot = _c(bb)
    top_aft = _c(bt)
    x_aft, x_fwd = bb[:, 0].min(), bb[:, 0].max()
    x_te_tip = te[1, 0]

    def ztop(x):
        return float(top_aft(x)) if x < x_te_tip else z_tip

    blb = foils.bulb(x_aft, x_fwd, ztop, lambda x: float(zbot(x)), spec.q("keel.bulb_half_width"))
    return fin, blb


def _rudder(spec):
    x_te_top, z_top = spec.q("rudder.te_top")
    x_le1 = x_te_top + RUDDER_CHORDS[0] / 1000
    tan_sw = math.tan(math.radians(RUDDER_SWEEP))
    secs = []
    for i in reversed(range(6)):
        z = z_top - i * RUDDER_SPACING
        x_le = x_le1 - i * RUDDER_SPACING * tan_sw
        secs.append((x_le, z, RUDDER_CHORDS[i] / 1000, _with_nose(RUDDER_HALF_WIDTHS[i]) / 1000))
    # carried up into the hull, as section 1
    secs.append((x_le1, z_top + 0.30, RUDDER_CHORDS[0] / 1000, _with_nose(RUDDER_HALF_WIDTHS[0]) / 1000))
    return foils.fin(secs)


def _coachroof(L: J105Lines, lines: MonohullLines):
    crown = curve(L.coachroof_crown)
    plan = curve(L.coachroof_plan)
    x0, x1 = L.coachroof_aft, float(L.coachroof_crown[-1, 0])
    side_drop = float(L.coachroof_crown[0, 1]) - L.coachroof_side_top
    rings = []
    th = np.linspace(-1, 1, 15)
    for x in np.linspace(x0, x1, 30):
        w = float(plan(min(x, L.coachroof_plan[-1, 0]))) * (1.0 if x <= L.coachroof_plan[-1, 0] else
                                                             max(0.3, 1 - (x - L.coachroof_plan[-1, 0]) / (x1 - L.coachroof_plan[-1, 0]) * 0.5))
        zc = float(crown(x))
        z_bot = float(lines.top(x)) - 0.25
        top = np.column_stack([np.full(15, x), -w * th, zc - side_drop * th**2])
        ring = np.vstack([[[x, w, z_bot]], top[::-1][::-1], [[x, -w, z_bot]]])
        rings.append(ring)
    return loft(np.array(rings))


class Rig:
    """Reference points of the rig (frame metres)."""

    def __init__(self, L: J105Lines, lines: MonohullLines, spec):
        self.rake = math.radians(spec.q("rig.mast_rake"))
        self.x_forestay = L.loa                                   # forestay at the stem head
        self.x_mast_front_sheer = self.x_forestay - spec.q("rig.J")
        self.z_sheer_mast = float(lines.top(self.x_mast_front_sheer))
        ms = spec.q("rig.mast_section")
        self.chord, self.width = ms["chord"], ms["width"]
        self.z_tack = self.z_sheer_mast + spec.q("rig.BAS")
        self.z_hounds = self.z_sheer_mast + spec.q("rig.I")
        self.z_spin_halyard = self.z_sheer_mast + spec.q("rig.ISP")
        self.z_head = self.z_tack + spec.q("rig.P") * math.cos(self.rake)
        self.z_top = self.z_head + 0.15
        self.ms = ms

    bend = 0.0   # aft bend of the masthead (m) from the vang and backstay; the bend grows as height squared

    def bent(self, z, bend=None):
        b = self.bend if bend is None else bend
        u = np.clip((np.asarray(z, float) - self.z_sheer_mast) / (self.z_top - self.z_sheer_mast), 0, None)
        return b * u**2

    def front(self, z, bend=None):
        return self.x_mast_front_sheer - (z - self.z_sheer_mast) * math.tan(self.rake) - self.bent(z, bend)

    def aft(self, z, bend=None):
        return self.front(z, bend) - self.chord

    def mast_solid(self):
        zs = np.linspace(-0.2, self.z_top, 40)
        taper_from = self.z_top - self.ms["taper_length"]
        f = np.clip((zs - taper_from) / self.ms["taper_length"], 0, 1)
        a = 0.5 * (self.chord + f * (self.ms["chord_top"] - self.chord))
        b = 0.5 * (self.width + f * (self.ms["width_top"] - self.width))
        path = np.column_stack([self.front(zs) - a, np.zeros_like(zs), zs])
        return tube(path, None, n=16, ellipse=np.column_stack([a, b]), heading=[1, 0, 0])


def _sail_main(spec, rig: Rig, trim, cambers, ns=30):
    """trim: a [foot, head] sheet trim or a dict of sail controls (sails.Controls). Sets rig.bend when the vang
    holds the boom down."""
    c = sails.Controls.of(trim)
    m = spec.q("sails.main")
    luff, foot, leech, hw, tw, top = m["luff"], m["foot"], m["leech"], m["half_width"], m["three_quarter_width"], m["top_width"]
    head = np.array([luff, top])

    def plan_for(straight):
        clew = sails.clew_from_triangle(luff, foot, straight, 0.0)   # ERS: leech from the head point (on the luff)
        mid = sails.leech_point(clew, head, hw)
        q = sails.leech_point(mid, head, tw, between=(mid, head))
        return sails.planform_from_leech(luff, clew, np.array([mid, q, head]))

    # ERS (whose terms the class rules use): leech length is the straight distance from the head point to the
    # clew point, not the length along the roached leech
    plan = plan_for(leech)
    cr = math.cos(rig.rake)

    def mast_point(arc, bend):
        z = rig.z_tack + arc * cr
        return np.array([rig.aft(z, bend) - 0.01, 0.0, z])

    k, p = cambers
    pts, info = sails.flown(mast_point, 0.0, luff, plan, k, p, c, ns=ns, max_bend=0.45)
    rig.bend = info["mast_bend"]
    rig.main_controls = dict(info, **c.__dict__)
    return pts, plan


def _forestay(rig: Rig, lines: MonohullLines):
    z0 = float(lines.top(rig.x_forestay - 0.02)) + 0.05
    return np.array([rig.x_forestay, 0, z0]), np.array([rig.front(rig.z_hounds), 0, rig.z_hounds])


def _sail_jib(spec, rig: Rig, lines, trim, cambers, ns=30, drum=0.30):
    j = spec.q("sails.jib")
    luff, foot, leech, hw, top = j["luff"], j["foot"], j["leech"], j["half_width"], j["top_width"]
    clew = sails.clew_from_triangle(luff, foot, leech, top)
    head = np.array([luff, top])
    mid = sails.leech_point(clew, head, hw)
    plan = sails.planform_from_leech(luff, clew, np.array([mid, head]))
    a, b = _forestay(rig, lines)
    u = (b - a) / np.linalg.norm(b - a)
    tack = a + drum * u
    luff_pts = tack + np.outer(np.linspace(0, luff, ns), u)
    k, p = cambers
    pts = sails.surface(luff_pts, plan, lambda s: k, lambda s: p, lambda s: math.radians(trim[0] + (trim[1] - trim[0]) * s))
    return pts, plan


def _arc(a, b, length, bow_dir, n):
    """A circular arc of the given length from a to b, bowing towards bow_dir."""
    c = np.linalg.norm(b - a)
    if length <= c * 1.0001:
        return a + np.outer(np.linspace(0, 1, n), b - a)
    th = brentq(lambda t: c * t / np.sin(t) - length, 1e-6, np.pi - 1e-6)  # half angle: length = c * th / sin th
    R = c / (2 * np.sin(th))
    u = (b - a) / c
    w = bow_dir - np.dot(bow_dir, u) * u
    w /= np.linalg.norm(w)
    centre = 0.5 * (a + b) - w * R * np.cos(th)
    angs = np.linspace(-th, th, n)
    return centre + np.outer(R * np.sin(angs), u) + np.outer(R * np.cos(angs), w)


def _spin_plan(luff, foot, mid_width, alpha, g):
    """The asymmetric's sections: arc widths through the foot (its edge length), mid_width at half height and
    10 cm at the head; their angle to the luff turns from alpha at the foot by g at the head."""
    w = sails.PchipInterpolator([0, 0.5, 1], [foot, mid_width, 0.10])  # 10 cm across the head patch (estimate)
    s = np.linspace(0, 1, 200)
    b = alpha + g * s
    outline = np.vstack([[0, 0], np.column_stack([s * luff + w(s) * np.cos(b), w(s) * np.sin(b)]), [luff, 0], [0, 0]])
    return sails.Planform(luff, w, lambda s: alpha + g * np.asarray(s), 0.0, 0.0, outline)


def _sail_spinnaker(spec, rig: Rig, sprit_tip, trim, cambers, ns=34, nt=24, tack_line=0.30):
    """The asymmetric spinnaker in 3D, a doubly curved patch holding all of ORC's measurements of the class sample:
    each edge (luff, leech, foot) is a circular arc of its measured length; the foot's chord leaves the tack at the
    sheet angle trim[0] (deg off the centreline), and its length and rise and the cloth's belly (to leeward-forward)
    are fitted so that the width across the cloth at half height is the measured SHW (taken laid flat) and the
    area the rated one, with the clew as near level with the tack as the leech allows. trim[1]
    turns the upper leech's bow to leeward (twist). The belly's shape (a sine in each direction) is an ESTIMATE."""
    sp = spec.q("sails.spinnaker")
    slu, sle, sf, shw = sp["luff"], sp["leech"], sp["foot"], sp["half_width"]
    area = spec["sails.spinnaker"].value.get("area", 89.10)
    head = np.array([rig.front(rig.z_spin_halyard) + 0.05, 0, rig.z_spin_halyard])
    tack = sprit_tip + np.array([0, 0, tack_line])
    lee = math.radians(25.0)
    luff = _arc(tack, head, slu, np.array([math.cos(lee), math.sin(lee), 0.0]), ns)   # bows forward and to leeward
    rise = None
    if isinstance(trim, dict):          # {sheet: [foot, head], clew_rise: deg}
        rise = trim.get("clew_rise")
        trim = trim["sheet"]
    phi, tw = math.radians(trim[0]), math.radians(trim[1] - trim[0])
    def fdir(el):     # the foot's chord: aft and out to leeward at the sheet angle, rising el rad
        return np.array([-math.cos(phi) * math.cos(el), math.sin(phi) * math.cos(el), math.sin(el)])

    def by_length(c, n):
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        return np.column_stack([np.interp(np.linspace(0, d[-1], n), d, c[:, j]) for j in range(3)])

    def edges(cf, el):
        clew = tack + cf * fdir(el)
        # foot bows down and forward of its chord; leech bows away from the luff and to leeward (more up high)
        foot = _arc(tack, clew, sf, np.array([0.3, 0.2, -1.0]), nt)
        away = 0.5 * (clew + head) - 0.5 * (tack + head)
        away = away / np.linalg.norm(away)
        side = np.array([0.0, 1.0, 0.0])
        bowd = math.cos(tw) * away + math.sin(tw) * side
        leech = _arc(clew, head, sle, bowd, ns)
        return clew, foot, by_length(leech, ns)

    L = by_length(luff, ns)
    sv = np.linspace(0, 1, ns)[:, None, None]
    tv = np.linspace(0, 1, nt)[None, :, None]
    shape = np.sin(np.pi * tv) * np.sin(np.pi * sv) ** 0.7

    def surf(cf, el, A):
        clew, foot, R = edges(cf, el)
        F = by_length(foot, nt)
        base = (1 - tv) * L[:, None] + tv * R[:, None] + (1 - sv) * (F[None] - ((1 - tv) * tack + tv * clew))
        # belly along the local normal, to leeward and forward
        nrm = np.cross(np.gradient(base, axis=0), np.gradient(base, axis=1))
        nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-12)
        sgn = np.sign(nrm[..., 1:2] + 0.3 * nrm[..., 0:1])
        nrm = nrm * np.where(sgn == 0, 1, sgn)
        return base + A * shape * nrm

    def mid_width(pts):        # across the cloth at half height (as SHW is measured, laid flat)
        m = pts[ns // 2]
        return float(np.sum(np.linalg.norm(np.diff(m, axis=0), axis=1)))

    from scipy.optimize import least_squares
    def resid(x):
        cf, el, A = x
        clew = tack + cf * fdir(el)
        over = max(0.0, np.linalg.norm(head - clew) / (0.995 * sle) - 1)     # the leech's chord must be shorter than it
        p = surf(cf, el, A)
        pull = 0.02 * el if rise is None else 0.5 * (el - math.radians(rise))   # the clew as low as the leech allows, or as trimmed
        return [mid_width(p) / shw - 1, sails.surface_area(p) / area - 1, 10 * over, pull]

    sol = least_squares(resid, [0.8 * sf, 0.3, 1.0], bounds=([0.2 * sf, -0.3, 0.0], [0.9999 * sf, 1.2, 8.0]),
                        xtol=1e-12, ftol=1e-12, diff_step=1e-4)
    cf, el, A = sol.x
    pts = surf(cf, el, A)
    plan = sails.Planform(slu, lambda s: np.zeros_like(np.asarray(s, float)), lambda s: 0.0 * np.asarray(s), sle, area,
                          np.zeros((1, 2)))
    plan.leech_length = sails.edge_lengths(pts)["leech"]
    plan.area = sails.surface_area(pts)
    plan.belly, plan.clew_chord, plan.mid_width, plan.fit_residuals = A, cf, mid_width(pts), sol.fun.tolist()
    plan.clew_rise_deg = math.degrees(el)
    return pts, plan


def _rigging(spec, L: "J105Lines", lines: MonohullLines, rig: Rig, fs, points) -> dict:
    """Standing rigging (rig.standing, rig.forestay_diameter) and lifelines (deck.lifelines)."""
    from ..geometry.rigging import wire
    st, ll = spec.q("rig.standing"), spec.q("deck.lifelines")
    out = {}
    out["forestay"] = wire(fs[0], fs[1], d=spec.q("rig.forestay_diameter"), kind="forestay", basis="ORC FSD")
    x_tr, z_tr = float(L.transom[1, 0]), float(L.transom[1, 1])
    out["backstay"] = wire(points["masthead"], [x_tr + 0.05, 0, z_tr + 0.02], d=st["backstay_diameter"], kind="backstay")
    xm = rig.x_mast_front_sheer - rig.chord / 2
    xc = xm - st["chainplate_aft_of_mast"]
    zc = float(lines.top(xc))
    sw = math.radians(st["spreader_sweep"])
    I = spec.q("rig.I")
    for side, name in ((1, "port"), (-1, "stbd")):
        yc = side * (float(lines.half_breadth(xc)) - st["chainplate_inboard"])
        cp = np.array([xc, yc, zc])
        roots, tips = [], []
        for h, ln in zip(st["spreader_heights"], st["spreader_lengths"]):
            z = rig.z_sheer_mast + h * I
            root = np.array([rig.front(z) - rig.chord / 2, side * rig.width / 2, z])
            tip = np.array([root[0] - ln * math.sin(sw), side * ln * math.cos(sw), z])
            roots.append(root); tips.append(tip)
            out[f"spreader{len(roots)}_{name}"] = wire(root, tip, d=0.03, kind="spreader", material="fitting")
        hounds = np.array([rig.front(rig.z_hounds) - rig.chord / 2, side * rig.width / 2, rig.z_hounds - 0.15])
        out[f"cap_{name}"] = wire(cp, tips[0], tips[1], hounds, d=st["cap_diameter"], kind="cap shroud")
        out[f"d1_{name}"] = wire(cp, roots[0], d=st["diagonal_diameter"], kind="lower diagonal")
        out[f"d2_{name}"] = wire(tips[0], roots[1], d=st["diagonal_diameter"], kind="intermediate diagonal")
        # lifelines: stanchions along the deck edge between the pulpit and the pushpit
        x0, x1 = ll["pushpit_from_stern"] + 0.35, L.loa - ll["pulpit_from_bow"] - 0.9
        xs = np.linspace(x0, x1, ll["stanchions_per_side"])
        bases = [np.array([x, side * (float(lines.half_breadth(x)) - ll["inboard"]), float(lines.top(x))]) for x in xs]
        for i, bpt in enumerate(bases):
            out[f"stanchion{i}_{name}"] = wire(bpt, bpt + [0, 0, ll["stanchion_height"]], d=ll["stanchion_diameter"],
                                               kind="stanchion", material="fitting")
        xb, xs_ = L.loa - ll["pulpit_from_bow"], ll["pushpit_from_stern"]
        pul = np.array([xb, side * max(float(lines.half_breadth(xb)) - ll["inboard"], 0.12), float(lines.top(xb))])
        push = np.array([xs_, side * (float(lines.half_breadth(xs_)) - ll["inboard"] - 0.05), float(lines.top(xs_))])
        out[f"pulpit_leg_{name}"] = wire(pul, pul + [0, 0, ll["stanchion_height"] + 0.05], d=ll["stanchion_diameter"],
                                         kind="pulpit", material="fitting")
        out[f"pushpit_leg_{name}"] = wire(push, push + [0, 0, ll["stanchion_height"] + 0.05], d=ll["stanchion_diameter"],
                                          kind="pushpit", material="fitting")
        for j, h in enumerate(ll["lifelines"]):
            path = [pul + [0, 0, h]] + [b_ + [0, 0, h] for b_ in bases[::-1]] + [push + [0, 0, h]]
            out[f"lifeline{j}_{name}"] = wire(*path, d=ll["lifeline_diameter"], kind="lifeline")
        out[f"pushpit_rail_{name}"] = wire(push + [0, 0, ll["stanchion_height"] + 0.05], [push[0], 0, push[2] + ll["stanchion_height"] + 0.05],
                                           d=ll["stanchion_diameter"], kind="pushpit", material="fitting")
    for nm in ("pulpit_rail",):
        a = out["pulpit_leg_port"]["path"][-1]; b = out["pulpit_leg_stbd"]["path"][-1]
        out[nm] = wire(a, [L.loa - 0.05, 0, a[2] - 0.05], b, d=ll["stanchion_diameter"], kind="pulpit", material="fitting")
    return out


RHO_ORC = 1027.0  # the ORC certificate's flotation (SG 1.0270)
_FIT_CACHE: dict = {}


def lightship_gm(spec, hull) -> dict:
    """GM at the ORC lightship condition: the measured displacement and VCG, in the certificate's water."""
    from .. import hydrostatics as hs
    disp = spec.q("hull.displacement_lightship")
    z = hs.waterline_for(hull, disp, RHO_ORC)
    r = hs.at(hull, z, RHO_ORC)
    zg = z + spec.q("hull.vcg_lightship")
    r["gm"] = (z + r["kb_from_wl"]) + r["bm"] - zg
    return r


def orc_gm(spec) -> float:
    return spec.q("hull.rm_per_degree") * (180 / math.pi) / spec.q("hull.displacement_lightship")


def fit_sections(spec, lines: MonohullLines, solid):
    """Two section parameters (scale k and topside flare) such that the boat displaces the design displacement
    at the DWL and has the ORC certificate's lightship GM. (Fitting the ORC immersion as well drove the end
    fullness to its bound and the wetted area 3 % off: the section family has no more freedom, so immersion
    and wetted area are left as checks.) Returns (k, flare, residuals)."""
    from scipy.optimize import least_squares
    from .. import hydrostatics as hs
    target_v = spec.q("hull.displacement_design") / RHO_SEA
    target_gm = orc_gm(spec)

    def resid(p):
        kk, lines.flare = p
        s = solid(kk)
        v = hs.below(s, 0.0)["volume"]
        return [v / target_v - 1, lightship_gm(spec, s)["gm"] / target_gm - 1]

    sol = least_squares(resid, [1.4, 0.2], bounds=([0.5, 0.0], [8.0, 0.45]), diff_step=1e-3, xtol=1e-8, ftol=1e-10)
    kk, lines.flare = sol.x
    return float(kk), float(lines.flare), [float(x) for x in sol.fun]


def build(configuration: str = "upwind", k: float | None = None, fit: bool = True, trim: dict | None = None,
          crew: bool | list = True) -> Boat:
    """trim: per-sail [foot, head] angles replacing the configuration's (e.g. to match a photograph); crew: place
    the configuration's crew (Boat.crew, kept apart from the solids)."""
    from .. import hydrostatics as hs

    spec = specmod.load("j105")
    L = J105Lines(spec)
    lines = L.monohull(spec)
    fin, blb = _keel(L, spec)
    rud = _rudder(spec)
    roof = _coachroof(L, lines)

    def solid(kk):
        return union([build_hull(lines, kk), roof, fin, blb, rud])

    derived = {}
    if k is None and fit:
        key = (str(spec.raw), str(spec.lines_raw))
        if key not in _FIT_CACHE:
            _FIT_CACHE[key] = fit_sections(spec, lines, solid)
        k, flare, res = _FIT_CACHE[key]
        lines.flare = flare
        how = (f"fitted together so that the boat displaces hull.displacement_design ({spec.q('hull.displacement_design')} kg, "
               f"sea water {RHO_SEA} kg/m3) at the DWL and, at the ORC lightship condition, has the certificate's GM "
               f"(RM per degree x 57.3 / displacement, with its measured VCG); residuals {['%.1e' % r for r in res]}")
        derived["section_scale"] = dict(value=k, how=how)
        derived["topside_flare"] = dict(value=flare, how=how)
    elif k is None:
        k = 1.0
    hull = solid(k)

    rig = Rig(L, lines, spec)
    cfg = spec.configurations[configuration]
    cam = spec.q("sails.cambers")
    trims = {**cfg["trim"], **(trim or {})}

    sails_out, plans = {}, {}
    if "main" in cfg["sails"]:
        sails_out["main"], plans["main"] = _sail_main(spec, rig, trims["main"], cam["main"])
    if "jib" in cfg["sails"]:
        sails_out["jib"], plans["jib"] = _sail_jib(spec, rig, lines, trims["jib"], cam["jib"])

    mast = rig.mast_solid()        # after the main: the vang may have bent it
    # boom along the main's foot
    tack = sails_out["main"][0, 0] if "main" in sails_out else np.array([rig.aft(rig.z_tack), 0, rig.z_tack])
    foot_dir = (sails_out["main"][0, -1] - sails_out["main"][0, 0]) if "main" in sails_out else np.array([-1.0, 0, 0])
    foot_dir /= np.linalg.norm(foot_dir)
    bd = spec.q("rig.boom_depth")
    boom_path = np.array([tack - 0.05 * foot_dir, tack + (spec.q("rig.E") + 0.2) * foot_dir]) - np.array([0, 0, bd / 2])
    boom = tube(np.vstack([boom_path[0], 0.5 * (boom_path[0] + boom_path[1]), boom_path[1]]), None, n=12,
                ellipse=[[bd / 2, 0.04]] * 3, heading=[0, 0, 1])

    x_mf = rig.x_mast_front_sheer
    ax = spec.q("rig.bowsprit_axis")
    sprit_tip = np.array([x_mf + spec.q("rig.TPS"), ax["tip_y"], ax["tip_z"]])
    solids = {"hull": hull, "mast": mast, "boom": boom}
    if "spinnaker" in cfg["sails"]:
        sails_out["spinnaker"], plans["spinnaker"] = _sail_spinnaker(spec, rig, sprit_tip, trims["spinnaker"], cam["spinnaker"])
        # out of the starboard topsides; carried on aft inside the bow so that it overlaps the hull
        sprit_exit = np.array(ax["exit"], float)
        sprit_root = sprit_exit + (sprit_exit - sprit_tip) * 1.2 / (sprit_tip[0] - sprit_exit[0])
        solids["bowsprit"] = tube(np.vstack([sprit_root, 0.5 * (sprit_root + sprit_tip), sprit_tip]),
                                  spec.q("rig.bowsprit_diameter") / 2, n=12)

    fs = _forestay(rig, lines)
    points = dict(
        stem_head=np.array([L.loa, 0, float(lines.top(L.loa - 1e-3))]),
        transom_foot=np.array([0, 0, float(L.transom[0, 1])]),
        mast_front_sheer=np.array([x_mf, 0, rig.z_sheer_mast]),
        main_tack=tack, main_head=sails_out["main"][-1, 0] if "main" in sails_out else np.array([rig.aft(rig.z_head), 0, rig.z_head]),
        boom_end=boom_path[1] + np.array([0, 0, bd / 2]),
        hounds=fs[1], forestay_foot=fs[0],
        spinnaker_halyard=np.array([rig.front(rig.z_spin_halyard), 0, rig.z_spin_halyard]),
        bowsprit_tip=sprit_tip, masthead=np.array([rig.front(rig.z_top), 0, rig.z_top]),
        **({"spinnaker_clew": sails_out["spinnaker"][0, -1]} if "spinnaker" in sails_out else {}),
    )
    boat = Boat(spec, configuration, solids, sails_out, points, derived)
    boat.rigging = _rigging(spec, L, lines, rig, fs, points)
    entries = crew if isinstance(crew, list) else (cfg.get("crew") if crew else None)
    if entries:
        from ..geometry import crew as crewmod
        boat.crew = crewmod.layout(entries, lines.top, lines.half_breadth, list(solids.values()))
    boat.plans = plans
    boat.lines = L
    boat.monohull = lines
    boat.section_scale = k
    boat.appendages = dict(fin=fin, bulb=blb, rudder=rud)
    boat.controls = dict(main=getattr(rig, "main_controls", None))
    return boat
