"""Appendages from offset tables: foil sections stacked into a fin, and a bulb."""

from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

from .mesh import loft

# The class offsets' chord stations (fraction of the chord from the leading edge)
XC = np.array([0, .0125, .025, .05, .075, .10, .15, .20, .25, .30, .40, .50, .60, .70, .80, .90, 1.00])


def section_loop(chord: float, half_widths, n: int = 48, xc=XC):
    """A closed foil section (x from the leading edge aft, y to port), from half widths (metres) at chord
    fractions xc (half_widths[0], at xc = 0, is 0). Points run round the section: trailing edge, upper side
    forward, lower side aft. The nose is interpolated in sqrt(xc), which keeps it round."""
    hw = np.asarray(half_widths, float)
    t = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n // 2 + 1))
    f = PchipInterpolator(np.sqrt(xc), hw)
    y = f(np.sqrt(t))
    x = t * chord
    upper = np.column_stack([x[::-1], y[::-1]])          # TE -> LE on the port side
    lower = np.column_stack([x[1:-1], -y[1:-1]])          # LE -> TE on the starboard side
    return np.vstack([upper, lower])


def fin(sections, n: int = 48):
    """A fin from horizontal sections, each (x_le, z, chord, half_widths): leading edge at x_le, chord running
    aft (towards -x). Listed from the tip up; the first and last are capped flat."""
    rings = []
    for x_le, z, chord, hw in sections:
        loop = section_loop(chord, hw, n)
        rings.append(np.column_stack([x_le - loop[:, 0], loop[:, 1], np.full(len(loop), z)]))
    return loft(np.array(rings))


def scaled_half_widths(table_half_widths_mm, table_chord_mm, chord, t_over_c=None):
    """A table section scaled to another chord (keeping its thickness ratio, or setting it to t_over_c)."""
    hw = np.asarray(table_half_widths_mm, float) / table_chord_mm
    if t_over_c is not None:
        hw *= (t_over_c / 2) / hw.max()
    return hw * chord


def bulb(x_aft, x_fwd, z_top, z_bottom, half_width_max, n: int = 40, m: int = 28, above=0.5):
    """A bulb between x_aft and x_fwd. z_top(x) and z_bottom(x) give its top and bottom on the centreplane;
    its sections are ellipses (wider than deep where the depth allows) whose half width grows with the square
    root of the local depth up to half_width_max."""
    xs = x_aft + (x_fwd - x_aft) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n)))
    depth = np.array([max(z_top(x) - z_bottom(x), 1e-4) for x in xs])
    dmax = depth.max()
    th = np.linspace(0, 2 * np.pi, m, endpoint=False)
    rings = []
    for x, d in zip(xs, depth):
        b = half_width_max * np.sqrt(d / dmax)
        zc = float(z_top(x))
        # lower half: the bulb's own depth; upper half: a short fairing into the fin (inside it on the centreline)
        a_z = np.where(np.sin(th) < 0, d, above * d)
        rings.append(np.column_stack([np.full(m, x), b * np.cos(th), zc + a_z * np.sin(th)]))
    return loft(np.array(rings))
