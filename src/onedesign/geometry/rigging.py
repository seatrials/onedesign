"""Helpers for rigging: wires, rods and lines as polylines with a diameter (Boat.rigging)."""

from __future__ import annotations

import numpy as np


def wire(*pts, d: float, kind: str = "wire", basis: str = "", material: str | None = None, sag: float = 0.0, n: int = 2):
    """A straight (or, with sag > 0, gently sagging) wire through the given points."""
    P = np.asarray(pts, float)
    if sag and len(P) == 2:
        t = np.linspace(0, 1, max(n, 9))[:, None]
        P = P[0] + t * (P[1] - P[0]) - np.array([0, 0, sag]) * 4 * t * (1 - t)
    return dict(path=P, d=float(d), kind=kind, basis=basis,
                material=material or ("line" if kind in ("line", "sheet", "lifeline_line") else "wire"))


def polyline_length(path) -> float:
    P = np.asarray(path, float)
    return float(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))
