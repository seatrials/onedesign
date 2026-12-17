"""Conversions between the onedesign frame and the frames other projects use.

onedesign:          x forward of the aftmost point of the hull, y to port, z up from the design waterline
fleet-wind-shadow:  x aft of the bow, y to port, z up from the (flat) sea
sailrl:             x forward of a reference point near the centre of gravity, y to port, z up from the waterline
"""

from __future__ import annotations

import numpy as np


def to_fleet_wind_shadow(points, loa: float, sea_z: float = 0.0):
    """onedesign -> fleet-wind-shadow (x aft of the bow at x = loa; z from a sea at height sea_z, e.g. the
    waterline of the loading condition the CFD uses)."""
    p = np.array(points, float, copy=True)
    p[..., 0] = loa - p[..., 0]
    p[..., 2] = p[..., 2] - sea_z
    return p


def from_fleet_wind_shadow(points, loa: float, sea_z: float = 0.0):
    p = np.array(points, float, copy=True)
    p[..., 0] = loa - p[..., 0]
    p[..., 2] = p[..., 2] + sea_z
    return p


def to_sailrl(points, x_ref: float, z_ref: float = 0.0):
    """onedesign -> sailrl (x forward of x_ref, e.g. the boat's LCG; z from the waterline at z_ref)."""
    p = np.array(points, float, copy=True)
    p[..., 0] -= x_ref
    p[..., 2] -= z_ref
    return p


def from_sailrl(points, x_ref: float, z_ref: float = 0.0):
    p = np.array(points, float, copy=True)
    p[..., 0] += x_ref
    p[..., 2] += z_ref
    return p
