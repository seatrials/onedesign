"""Hydrostatics of a closed hull mesh in the class frame (z up from the DWL, upright)."""

from __future__ import annotations

import numpy as np
import trimesh
from scipy.optimize import brentq
from shapely.geometry import Polygon
from shapely.ops import unary_union


def below(mesh: trimesh.Trimesh, z: float) -> dict:
    """Volume and centre of the part of a closed mesh below the plane at height z."""
    part = mesh.slice_plane([0, 0, z], [0, 0, -1], cap=True)
    if part is None or part.is_empty:
        return dict(volume=0.0, centre=np.zeros(3))
    return dict(volume=float(part.volume), centre=np.asarray(part.center_mass))


def waterplane(mesh: trimesh.Trimesh, z: float):
    """The waterplane at height z as a shapely geometry in (x, y)."""
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None:
        return Polygon()
    polys = []
    for ent in sec.discrete:
        pts = np.asarray(ent)[:, :2]
        if len(pts) >= 3:
            p = Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
            polys.append(p)
    # nested rings (holes) are not expected in a waterplane; take the union of the outer rings
    return unary_union(polys)


def second_moments(poly) -> tuple[float, float, float]:
    """Area, I about the centreline (y = 0, transverse) and I about the centroid's x (longitudinal)."""
    geoms = getattr(poly, "geoms", [poly])
    A = Ixx = Sx = Iyy = 0.0
    for g in geoms:
        x, y = np.asarray(g.exterior.coords).T
        cr = x[:-1] * y[1:] - x[1:] * y[:-1]
        a = cr.sum() / 2
        sgn = np.sign(a)
        A += abs(a)
        Ixx += sgn * (cr * (y[:-1] ** 2 + y[:-1] * y[1:] + y[1:] ** 2)).sum() / 12
        Iyy += sgn * (cr * (x[:-1] ** 2 + x[:-1] * x[1:] + x[1:] ** 2)).sum() / 12
        Sx += sgn * (cr * (x[:-1] + x[1:])).sum() / 6
    xc = Sx / A if A else 0.0
    return A, abs(Ixx), abs(Iyy) - A * xc**2


def wetted_area(mesh: trimesh.Trimesh, z: float) -> float:
    part = mesh.slice_plane([0, 0, z], [0, 0, -1], cap=False)
    return float(part.area) if part is not None else 0.0


def waterline_for(mesh: trimesh.Trimesh, displacement_kg: float, rho: float) -> float:
    """The height of the waterline at which the mesh displaces the given mass (upright, level trim)."""
    target = displacement_kg / rho
    return brentq(lambda z: below(mesh, z)["volume"] - target, -1.5, 1.5, xtol=1e-5)


def at(mesh: trimesh.Trimesh, z: float, rho: float, hull_only: trimesh.Trimesh | None = None) -> dict:
    """Upright hydrostatics with the waterline at height z."""
    b = below(mesh, z)
    wp = waterplane(hull_only if hull_only is not None else mesh, z)
    A, It, Il = second_moments(wp)
    # waterline length and beam of the largest piece (the hull; a rudder may cut the plane on its own)
    main = max(getattr(wp, "geoms", [wp]), key=lambda g: g.area) if not wp.is_empty else wp
    xmin, ymin, xmax, ymax = main.bounds if not wp.is_empty else (0, 0, 0, 0)
    V = b["volume"]
    return dict(
        z=z, volume=V, displacement=V * rho, lcb=float(b["centre"][0]), kb_from_wl=float(b["centre"][2] - z),
        waterplane_area=A, immersion_kg_per_mm=A * rho / 1000, lwl=xmax - xmin, bwl=ymax - ymin,
        lwl_aft=xmin, lwl_fwd=xmax, bm=It / V if V else 0.0, bm_long=Il / V if V else 0.0,
        wetted_area=wetted_area(mesh, z), draft=z - float(mesh.bounds[0, 2]),
    )
