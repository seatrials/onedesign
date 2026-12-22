"""What a sail is made of, for pictures: panel seams, battens and draft stripes laid on the built sails, and the joints
between a wing's segments. Render-only: thin ribbons a few millimetres off the cloth, never in the STLs, prints or
CFD solids.

Each line is a path in the sail's own coordinates (s, t): s from foot to head along the edges, t from luff (0) to
leech (1). Where they come from is in each class.yaml, quantity sails.structure; the ILCA's are traced from the class's
MKII sail diagram (lines.yaml, sail_panels).
"""

from __future__ import annotations

import numpy as np
import trimesh
from scipy.interpolate import RegularGridInterpolator

WIDTH = dict(seam=0.0032, batten=0.0075, stripe=0.0045)      # of the sail's luff length; wide enough to see
MATERIAL = dict(seam="seam", batten="batten", stripe="stripe")


def _at(edge, s):
    """Points at fractions s of a polyline's length."""
    e = np.asarray(edge, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]
    return np.column_stack([np.interp(np.asarray(s) * d[-1], d, e[:, k]) for k in range(e.shape[1])])


def to_sail(path, luff, leech, n=1201):
    """Drawing points -> (s, t), given the drawing's luff and leech (foot to head): the section luff(s) - leech(s)
    each point lies on, and how far along it."""
    ss = np.linspace(0, 1, n)
    a, b = _at(luff, ss), _at(leech, ss)
    out = []
    for p in np.asarray(path, float):
        d = b - a
        t = ((p - a) * d).sum(axis=1) / (d * d).sum(axis=1)
        off = np.abs(d[:, 0] * (p - a)[:, 1] - d[:, 1] * (p - a)[:, 0]) / np.linalg.norm(d, axis=1)
        i = int(np.argmin(off + 1e3 * np.clip(np.abs(t - 0.5) - 0.55, 0, None)))
        out.append([ss[i], np.clip(t[i], 0, 1)])
    return np.array(out)


def lines(boat) -> dict:
    """sail name -> [(kind, (n, 2) path in (s, t)), ...]"""
    if "sails.structure" not in boat.spec.quantities:
        return {}
    out = {}
    for sail, st in boat.spec.q("sails.structure").items():
        if sail not in boat.sails:
            continue
        got = []
        if st.get("traced"):
            D = boat.spec.lines_raw[st["traced"]]
            for kind in ("seam", "batten"):
                got += [(kind, to_sail(p, D["luff"], D["leech"])) for p in D.get(kind + "s", [])]
        for kind in WIDTH:
            got += [(kind, np.asarray(p, float)) for p in st.get(kind + "s", [])]
        out[sail] = got
    return out


def _ribbon(P, N, width, off):
    """A flat strip along points P, `width` wide in the surface with normals N, on both of its sides."""
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    B = np.cross(N, T)
    B /= np.linalg.norm(B, axis=1, keepdims=True)
    n = len(P)
    V, F = [], []
    for k, sd in enumerate((1, -1)):
        V += [P + sd * off * N + width / 2 * B, P + sd * off * N - width / 2 * B]
        i = np.arange(n - 1) + 2 * n * k
        F += [np.column_stack([i, i + 1, i + n]), np.column_stack([i + 1, i + n + 1, i + n])]
    return trimesh.Trimesh(np.vstack(V), np.vstack(F), process=False)


def _on_sail(grid, path, width, off):
    ns, nt = grid.shape[:2]
    f = RegularGridInterpolator((np.linspace(0, 1, ns), np.linspace(0, 1, nt)), grid)
    q = np.clip(_at(path, np.linspace(0, 1, 60)), 0.001, 0.999)
    e = 0.004
    ds = f(np.clip(q + [e, 0], 0, 1)) - f(np.clip(q - [e, 0], 0, 1))
    dt = f(np.clip(q + [0, e], 0, 1)) - f(np.clip(q - [0, e], 0, 1))
    N = np.cross(ds, dt)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return _ribbon(f(q), N, width, off)


def _band(solid, origin, normal, width, off):
    """A band round a solid where a plane cuts it."""
    cut = solid.section(plane_origin=origin, plane_normal=normal)
    got = []
    for loop in ([] if cut is None else cut.discrete):
        T = np.gradient(loop, axis=0)
        keep = np.linalg.norm(T, axis=1) > 1e-9
        loop, T = loop[keep], T[keep]
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        N = np.cross(T, normal)
        N *= np.sign(((loop - loop.mean(axis=0)) * N).sum()) or 1.0
        lo, hi = loop + off * N - width / 2 * np.asarray(normal), loop + off * N + width / 2 * np.asarray(normal)
        n = len(loop)
        i = np.arange(n - 1)
        got.append(trimesh.Trimesh(np.vstack([lo, hi]), np.vstack([np.column_stack([i, i + 1, i + n]),
                                                                   np.column_stack([i + 1, i + n + 1, i + n])]), process=False))
    return got


def meshes(boat) -> dict:
    """name -> (mesh, material) of every line, ready to add to a render."""
    out = {}
    for sail, got in lines(boat).items():
        g = np.asarray(boat.sails[sail], float)
        size = float(np.linalg.norm(np.diff(g[:, 0], axis=0), axis=1).sum())
        for kind in WIDTH:
            m = [_on_sail(g, p, WIDTH[kind] * size, 0.0008 * size) for k, p in got if k == kind]
            if m:
                out[f"{kind}s_{sail}"] = (trimesh.util.concatenate(m), MATERIAL[kind])
    if "wing.structure" in boat.spec.quantities and "wing" in boat.solids:
        w = boat.spec.q("wing.structure")
        a = np.radians(-boat.heel) if getattr(boat, "heel", 0) else 0.0
        up = np.array([0, -np.sin(a), np.cos(a)])
        foot = np.asarray(boat.points["wing_foot"], float)
        for kind, hs in (("seam", w["ribs"]), ("batten", boat.spec.q("wing.flap_joints"))):
            m = [b for h in hs for part in ("wing", "flap") for b in _band(boat.solids[part], foot + h * up, up,
                                                                           0.03 if kind == "seam" else 0.07, 0.012)]
            out[f"{kind}s_wing"] = (trimesh.util.concatenate(m), MATERIAL[kind])
    return out
