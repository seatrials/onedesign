"""Sails as cambered surfaces built from their measured (flat) dimensions.

A sail is a stack of sections from its foot (s = 0) to its head (s = 1), s being the fraction of the luff's
length. Section s starts on the luff at L(s) and is an arc whose length is the sail's flat width there, w(s)
(what a measurer's girth measures), at the angle beta(s) to the luff that the flat sail has. Flown, the arc
takes a camber (depth / chord) kappa(s) at a position pos(s), so its chord is shorter than w(s), and the
section is turned about the luff by the trim phi(s) towards leeward.

Leeward is +y (port): the sails are drawn on starboard tack. `mirror_y` flips a boat to port tack.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
import math


def camber_line(t, pos):
    """NACA four-digit mean line, scaled to a maximum of 1 at t = pos."""
    t = np.asarray(t, float)
    return np.where(t < pos, (2 * pos * t - t**2) / pos**2, ((1 - 2 * pos) + 2 * pos * t - t**2) / (1 - pos) ** 2)


def arc_factor(kappa):
    """Length of a camber line over its chord, for the mean line above (close to 1 + 8/3 kappa^2)."""
    t = np.linspace(0, 1, 401)
    y = kappa * camber_line(t, 0.45)
    return float(np.sum(np.hypot(np.diff(t), np.diff(y))))


def _rotate(v, axis, ang):
    axis = axis / np.linalg.norm(axis)
    return v * np.cos(ang) + np.cross(axis, v) * np.sin(ang) + axis * np.dot(axis, v) * (1 - np.cos(ang))


@dataclass
class Planform:
    """A flat sail: its sections' widths and angles to the luff against s, the luff's length."""
    luff: float
    width: callable          # w(s), m
    beta: callable           # angle between the luff (tack to head) and the section, rad
    leech_length: float = 0.0
    area: float = 0.0
    outline: np.ndarray = field(default=None, repr=False)  # flat outline (u along the luff, v aft), for figures
    leech: callable = None       # leech point (u, v) at s, from the straight luff chord
    foot_round: float = 0.0      # how far the flat foot hangs below the straight tack to clew line, m
    luff_round: callable = None  # how far the flat luff lies forward of its chord at s, m (None: the luff is cut straight)

    def on_mast(self, along, sag, camber):
        """This sail set on a mast whose groove, at each s = 0..1 evenly spaced, is `along` m up the tack-head chord
        and `sag` m forward of it. The leech stays where it is from the chord; the sections reach forward to the
        mast. The cloth the luff round holds beyond the mast's own curve goes into the camber: a section's arc is
        what its chord and camber(s) need, or the cloth's flat width where that is less."""
        ss = np.linspace(0, 1, len(along))
        lu, lv = self.leech(ss)
        chord, beta = np.hypot(lu - along, lv + sag), np.arctan2(lv + sag, lu - along)
        # (the foot's round is spare cloth too, for the lowest sections: a tenth of the luff, an estimate)
        cloth = np.hypot(lu - ss * self.luff, lv + self.luff_round(ss)) + self.foot_round * np.clip(1 - ss / 0.1, 0, 1)
        arc = np.minimum([c * arc_factor(camber(s)) for c, s in zip(chord, ss)], cloth)
        return Planform(self.luff, lambda s: np.interp(s, ss, arc), lambda s: np.interp(s, ss, beta),
                        self.leech_length, self.area, self.outline, self.leech, self.foot_round, self.luff_round)


def planform_from_leech(luff, clew_uv, leech_uv, luff_round=None):
    """A flat sail from its luff length and its leech: a curve from the clew to the aft head point, given as
    points (u, v) in the sail's plane (u along the luff from the tack, v aft of it). Section s joins the luff
    point at s * luff to the leech point a fraction s of the leech's length up from the clew. luff_round(s): the
    flat luff's curve forward of its chord; widths are then from the chord, the area and outline from the curve."""
    pts = np.vstack([clew_uv, leech_uv])
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    # a smooth leech through the given points, parametrised by length
    fu, fv = PchipInterpolator(seg, pts[:, 0]), PchipInterpolator(seg, pts[:, 1])
    tt = np.linspace(0, seg[-1], 400)
    dense = np.column_stack([fu(tt), fv(tt)])
    length = float(np.sum(np.hypot(*np.diff(dense, axis=0).T)))
    s_len = np.r_[0, np.cumsum(np.hypot(*np.diff(dense, axis=0).T))] / length
    lu, lv = PchipInterpolator(s_len, dense[:, 0]), PchipInterpolator(s_len, dense[:, 1])

    def width(s):
        return np.hypot(lu(s) - np.asarray(s) * luff, lv(s))

    def beta(s):
        return np.arctan2(lv(s), lu(s) - np.asarray(s) * luff)

    front = np.zeros((0, 2))
    if luff_round is not None:
        sf = np.linspace(1, 0, 60)[1:-1]
        front = np.column_stack([sf * luff, -luff_round(sf)])
    outline = np.vstack([[0, 0], dense, [luff, 0], front, [0, 0]])
    x, y = outline[:, 0], outline[:, 1]
    area = 0.5 * abs(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1]))
    return Planform(luff, width, beta, length, area, outline, lambda s: (lu(s), lv(s)), 0.0, luff_round)


def _to_curve(p, curve):
    """Shortest distance from a point to a polyline."""
    a, b = curve[:-1], curve[1:]
    d = b - a
    t = np.clip(((p - a) * d).sum(axis=1) / (d * d).sum(axis=1), 0, 1)
    return float(np.linalg.norm(p - (a + t[:, None] * d), axis=1).min())


def luff_round_for(luff, leech_uv, widths, at=(0.25, 0.5, 0.75)):
    """The luff curve a sail must have for each leech point to lie its measured width from the nearest point of the
    luff: a function of s, zero at the tack and the head."""
    from scipy.optimize import fsolve
    ss = np.linspace(0, 1, 401)

    def curve(r):
        return PchipInterpolator(np.r_[0, at, 1], np.r_[0, r, 0])

    def miss(r):
        c = np.column_stack([ss * luff, -curve(r)(ss)])
        return [_to_curve(np.asarray(p, float), c) - w for p, w in zip(leech_uv, widths)]
    return curve(fsolve(miss, np.full(len(at), 0.1)))


def leech_point(clew, aft_head, width_to_luff, between=None):
    """The leech point that is width_to_luff from the luff (the v axis) and, along a straight leech, as far from
    the clew as from the aft head point (between = (a, b) uses those two points instead)."""
    a, b = (np.asarray(clew, float), np.asarray(aft_head, float)) if between is None else map(np.asarray, between)
    v = width_to_luff
    u = (b[0] ** 2 + (b[1] - v) ** 2 - a[0] ** 2 - (v - a[1]) ** 2) / (2 * (b[0] - a[0]))
    return np.array([u, v])


def clew_from_triangle(luff, foot, leech_to_head, head_offset=0.0):
    """The clew (u, v) of a sail whose foot is `foot` long and whose leech (clew to aft head point, the aft head
    point being head_offset aft of the head) is leech_to_head long."""
    def f(alpha):
        c = np.array([foot * np.cos(alpha), foot * np.sin(alpha)])
        return np.hypot(luff - c[0], head_offset - c[1]) - leech_to_head
    alpha = brentq(f, 0.05, np.pi - 0.05)
    return np.array([foot * np.cos(alpha), foot * np.sin(alpha)])


def surface(luff_pts, plan: Planform, camber, camber_pos, trim, nchord: int = 24, leeward=+1, reference="tangent"):
    """The flown sail: points (ns, nchord, 3). luff_pts: (ns, 3) along the luff from tack to head, evenly
    spaced in its length. camber, camber_pos, trim: callables of s (trim in rad, the turn about the luff).
    reference: sections keep their flat angle to the luff's chord (tack to head, as the cloth fixes them: a bent
    mast swings the whole sail with its head), or to the luff's local tangent ("tangent"). The same for a
    straight luff."""
    L = np.asarray(luff_pts, float)
    ns = len(L)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    s = seg / seg[-1]
    if reference == "chord":
        ch = (L[-1] - L[0]) / np.linalg.norm(L[-1] - L[0])
        tang = np.tile(ch, (ns, 1))
    else:
        tang = np.gradient(L, seg, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    tau = np.linspace(0, 1, nchord)
    out = np.zeros((ns, nchord, 3))
    for i in range(ns):
        t = tang[i]
        aft = np.array([-1.0, 0, 0]) - np.dot([-1.0, 0, 0], t) * t
        aft /= np.linalg.norm(aft)
        b = float(plan.beta(s[i]))
        d0 = np.cos(b) * t + np.sin(b) * aft
        d = _rotate(d0, t, -leeward * float(trim(s[i])))   # turned so that the chord swings to +y (leeward)
        n = np.cross(t, d)
        n /= max(np.linalg.norm(n), 1e-12)
        if n[1] * leeward < 0:
            n = -n
        k, p = float(camber(s[i])), float(camber_pos(s[i]))
        w = float(plan.width(s[i]))
        c = w / arc_factor(k) if w > 0 else 0.0
        out[i] = L[i] + np.outer(tau * c, d) + np.outer(c * k * camber_line(tau, p), n)
    return out


def edge_lengths(pts):
    """Luff, leech and foot lengths of a sail surface (along its edges)."""
    def length(p):
        return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    return dict(luff=length(pts[:, 0]), leech=length(pts[:, -1]), foot=length(pts[0]))


def surface_area(pts):
    a = pts[:-1, :-1]; b = pts[1:, :-1]; c = pts[1:, 1:]; d = pts[:-1, 1:]
    return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=2).sum()
                 + 0.5 * np.linalg.norm(np.cross(c - a, d - a), axis=2).sum())


# ----------------------------------------------------------------------------------------- sail controls
#
# How the controls a crew pulls change a flown mainsail (or jib). The boom vang (kicker) holds the boom down: the
# cloth fixes the clew's place relative to the luff's chord (tack to head), so the boom can only come down if the
# mast bends and the head moves aft. Given the boom angle the vang holds, the builder finds that bend. The
# cunningham (or jib halyard) and the outhaul are applied as rules of thumb, ESTIMATES pending sail-scan data:
#   cunningham c (0 off .. 1 hard on): luff tension; the tack and gooseneck stay put. Draft moves forward by
#       0.06 c of the chord; camber x (1 - 0.10 c); the head opens (twists off) by 3 c deg.
#   outhaul o (0 .. 1): camber x (1 - 0.35 o) at the foot, fading to no change at half height.
#   mast bend: the bend takes up the luff round, camber falls by 0.5 x the local bend over the local chord.

@dataclass
class Controls:
    sheet: tuple = (0.0, 0.0)       # trim of the foot and of the head (deg off the centreline)
    vang: float | None = None       # boom angle the vang holds, deg above horizontal (None: as the cloth hangs, mast straight)
    cunningham: float = 0.0
    outhaul: float = 0.0

    @classmethod
    def of(cls, d, default_sheet=(0.0, 0.0)):
        if isinstance(d, Controls):
            return d
        if isinstance(d, (list, tuple)):          # a plain [foot, head] trim
            return cls(sheet=tuple(d))
        d = dict(d or {})
        return cls(sheet=tuple(d.get("sheet", default_sheet)), vang=d.get("vang"),
                   cunningham=float(d.get("cunningham", 0.0)), outhaul=float(d.get("outhaul", 0.0)))


def flown(mast_point, tack_arc, luff, plan, camber, camber_pos, controls: Controls, ns=30, nchord=24,
          max_bend=None, offset=(0.0, 0.0, 0.0)):
    """A sail set on a mast that may bend. mast_point(arc, bend) -> the point on the mast's luff groove `arc`
    metres up from its heel when its top has bent `bend` metres aft. The luff runs from tack_arc (lowered by the
    cunningham) for `luff` metres. If controls.vang is set, the bend is solved so the boom (the sail's foot) sits
    at that angle; returns the surface and what was solved."""
    c = controls
    arcs = tack_arc + np.linspace(0, luff, ns)
    k0, p0 = float(camber), float(camber_pos)
    trim = lambda s: math.radians(c.sheet[0] + (c.sheet[1] - c.sheet[0]) * s + 3.0 * c.cunningham * s)

    def make(bend):
        L = np.array([mast_point(a, bend) for a in arcs]) + np.asarray(offset)
        # chordwise extent for the bend's flattening
        straight = np.array([mast_point(a, 0.0) for a in arcs])
        dev = np.linalg.norm(L - np.asarray(offset) - straight, axis=1)
        widths = np.maximum(plan.width(np.linspace(0, 1, ns)), 0.05)
        ss = np.linspace(0, 1, ns)
        flat = np.interp
        def cam(s):
            out = k0 * (1 - 0.10 * c.cunningham) * (1 - 0.35 * c.outhaul * max(0.0, 1 - s / 0.5))
            return max(out - 0.5 * flat(s, ss, dev) / flat(s, ss, widths), 0.02)
        pos = lambda s: max(p0 - 0.06 * c.cunningham, 0.25)
        if plan.luff_round is not None:
            ch = (L[-1] - L[0]) / np.linalg.norm(L[-1] - L[0])
            fwd = np.array([1.0, 0, 0]) - ch[0] * ch
            fwd /= np.linalg.norm(fwd)
            return surface(L, plan.on_mast((L - L[0]) @ ch, (L - L[0]) @ fwd, cam), cam, pos, trim, nchord=nchord, reference="chord")
        return surface(L, plan, cam, pos, trim, nchord=nchord, reference="chord")

    def boom_angle(pts):
        d = pts[0, -1] - pts[0, 0]
        return math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))

    bend = 0.0
    if c.vang is not None:
        hi = max_bend if max_bend is not None else 0.25 * luff
        f = lambda b: boom_angle(make(b)) - c.vang
        if f(0.0) <= 0:
            bend = 0.0          # the cloth already lets the boom down this far; the vang just holds it
        elif f(hi) > 0:
            bend = hi
        else:
            bend = brentq(f, 0.0, hi, xtol=1e-4)
    pts = make(bend)
    return pts, dict(mast_bend=round(float(bend), 3), boom_angle=round(boom_angle(pts), 2),
                     natural_boom_angle=round(boom_angle(make(0.0)), 2))
