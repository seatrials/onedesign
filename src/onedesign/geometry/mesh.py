"""Small mesh-building helpers: lofts of closed rings, open grids, thickened shells, unions."""

from __future__ import annotations

import numpy as np
import trimesh


def loft(rings: np.ndarray, cap_start: bool = True, cap_end: bool = True) -> trimesh.Trimesh:
    """A closed surface through a stack of closed rings, shape (n_rings, n_pts, 3), all rings ordered the same
    way. The ends are closed with a fan to each end ring's centroid."""
    rings = np.asarray(rings, float)
    n, m, _ = rings.shape
    verts = [rings.reshape(-1, 3)]
    faces = []
    idx = np.arange(n * m).reshape(n, m)
    for i in range(n - 1):
        a, b = idx[i], idx[i + 1]
        a1, b1 = np.roll(a, -1), np.roll(b, -1)
        faces.append(np.column_stack([a, a1, b1]))
        faces.append(np.column_stack([a, b1, b]))
    k = n * m
    if cap_start:
        verts.append(rings[0].mean(axis=0)[None])
        a = idx[0]
        faces.append(np.column_stack([np.full(m, k), np.roll(a, -1), a]))
        k += 1
    if cap_end:
        verts.append(rings[-1].mean(axis=0)[None])
        b = idx[-1]
        faces.append(np.column_stack([np.full(m, k), b, np.roll(b, -1)]))
    mesh = trimesh.Trimesh(np.vstack(verts), np.vstack(faces), process=True)
    mesh.merge_vertices()
    trimesh.repair.fix_normals(mesh)
    return mesh


def grid(points: np.ndarray) -> trimesh.Trimesh:
    """An open surface through a grid of points, shape (nu, nv, 3)."""
    p = np.asarray(points, float)
    nu, nv, _ = p.shape
    idx = np.arange(nu * nv).reshape(nu, nv)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
    faces = np.vstack([np.column_stack([a, b, c]), np.column_stack([a, c, d])])
    return trimesh.Trimesh(p.reshape(-1, 3), faces, process=False)


def thicken(points: np.ndarray, thickness: float) -> trimesh.Trimesh:
    """A closed shell of the given thickness around an open grid surface (nu, nv, 3): offsets both ways along the
    surface normal and closes the edges. For CFD meshers and printers, which need closed solids."""
    p = np.asarray(points, float).copy()
    # a row that has shrunk to a point (a sail's head) would loft into a collapsed ring: open it to a sliver
    for i, j in ((0, 1), (-1, -2)):
        if np.ptp(p[i], axis=0).max() < 1e-6:
            c = p[i].mean(axis=0)
            p[i] = c + 0.03 * (p[j] - p[j].mean(axis=0))
    du = np.gradient(p, axis=0)
    dv = np.gradient(p, axis=1)
    n = np.cross(du, dv)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
    top, bot = p + 0.5 * thickness * n, p - 0.5 * thickness * n
    nu, nv, _ = p.shape
    # walk the boundary of the grid once, then build rings: each column of the grid (fixed u) is one ring
    rings = []
    for i in range(nu):
        rings.append(np.vstack([top[i], bot[i][::-1]]))
    return loft(np.array(rings))


def union(meshes: list[trimesh.Trimesh]) -> trimesh.Trimesh:
    meshes = [m for m in meshes if m is not None and len(m.faces)]
    out = trimesh.boolean.union(meshes, engine="manifold")
    return out


def tube(path: np.ndarray, radius, n: int = 20, ellipse=None, heading=None) -> trimesh.Trimesh:
    """A closed tube along a polyline. radius: scalar or per-point; ellipse: (a, b) half-axes per point, a along
    `heading` (a unit vector perpendicular to the path, e.g. fore-and-aft for a mast)."""
    path = np.asarray(path, float)
    k = len(path)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.array([1.0, 0, 0]) if heading is None else np.asarray(heading, float)
    rings = []
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    for i in range(k):
        u = ref - np.dot(ref, t[i]) * t[i]
        if np.linalg.norm(u) < 1e-6:
            u = np.array([0, 0, 1.0]) - t[i][2] * t[i]
        u /= np.linalg.norm(u)
        v = np.cross(t[i], u)
        if ellipse is not None:
            a, b = np.broadcast_to(np.asarray(ellipse, float), (k, 2))[i]
        else:
            a = b = np.broadcast_to(np.asarray(radius, float), (k,))[i]
        rings.append(path[i] + np.outer(a * np.cos(th), u) + np.outer(b * np.sin(th), v))
    return loft(np.array(rings))
