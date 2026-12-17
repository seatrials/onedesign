"""A monohull's canoe body from its lines: keel line, top line (sheer or transom), plan outline and a section
fullness that is fitted to the displacement.

Each station x has a section from the keel line z_k(x) up to the top z_t(x), its half breadth

    y(z) = B(x) * (1 - (1 - zeta) ** p) ** (1 / p) * (1 - flare * (1 - zeta)),   zeta = (z - z_k) / (z_t - z_k)

so the section is greatest at the top (the beam at the sheer) and flat across the keel: a straight V for
p = 1, an ellipse for p = 2 and fuller beyond, its topsides flaring out by `flare`. The deck closes it with a
crown.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import PchipInterpolator

from .mesh import loft


def curve(pts) -> PchipInterpolator:
    pts = np.asarray(pts, float)
    order = np.argsort(pts[:, 0])
    x, y = pts[order, 0], pts[order, 1]
    keep = np.concatenate([[True], np.diff(x) > 1e-9])
    return PchipInterpolator(x[keep], y[keep], extrapolate=True)


@dataclass
class MonohullLines:
    length: float              # x of the bow (the stern is at x = 0)
    keel: PchipInterpolator    # z of the keel line (centreline bottom, round the stem)
    top: PchipInterpolator     # z of the top of the section (sheer, or the transom face aft of the deck)
    half_breadth: PchipInterpolator  # B(x), the outline seen from above
    fullness: PchipInterpolator      # relative section exponent against x / length
    deck_from: float = 0.0     # x where the deck starts (aft of it the top is the transom face: no crown)
    deck_camber: float = 0.0
    flare: float = 0.0         # topside flare: the half breadth shrinks by this fraction from the top to the keel
    ends: float = 0.0          # extra fullness towards the ends: exponent x (1 + ends * (2 x / L - 1)^2)

    def exponent(self, x, k: float):
        u = np.asarray(x) / self.length
        return np.clip(k * self.fullness(u) * (1 + self.ends * (2 * u - 1) ** 2), 0.6, 12.0)

    def section(self, x: float, k: float, n: int):
        """Half-breadth y and height z of n points from the keel (first) to the top (last)."""
        zk, zt = float(self.keel(x)), float(self.top(x))
        B = max(float(self.half_breadth(x)), 0.0)
        p = float(self.exponent(x, k))
        # points clustered towards the keel and the top, where the section turns fastest
        zeta = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
        z = zk + zeta * (zt - zk)
        y = B * np.clip(1 - (1 - zeta) ** p, 0, 1) ** (1 / p) * (1 - self.flare * (1 - zeta))
        return y, z


def build_hull(lines: MonohullLines, k: float, nx: int = 140, nz: int = 22, ndeck: int = 10):
    """The canoe body and deck as one closed mesh."""
    s = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, nx))
    xs = 0.002 + s * (lines.length - 0.004)
    rings = []
    for x in xs:
        y, z = lines.section(x, k, nz)
        B, zt = y[-1], z[-1]
        crown = lines.deck_camber if x >= lines.deck_from else 0.0
        crown *= min(1.0, B / max(float(lines.half_breadth(lines.length * 0.55)), 1e-6))
        yd = np.linspace(B, -B, ndeck + 2)[1:-1]
        zd = zt + crown * (1 - (yd / max(B, 1e-9)) ** 2)
        # starboard (y < 0): top down to the keel; port: keel up to the top; deck: port across to starboard
        ring = np.concatenate([
            np.column_stack([np.full(nz, x), -y[::-1], z[::-1]]),
            np.column_stack([np.full(nz - 1, x), y[1:], z[1:]]),
            np.column_stack([np.full(ndeck, x), yd, zd]),
        ])
        rings.append(ring)
    return loft(np.array(rings))
