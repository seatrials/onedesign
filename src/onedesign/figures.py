"""Figures for review: the model over the drawings it was traced from, its sections, and renders."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from PIL import Image  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def _faces_2d(mesh, ax_i, ax_j):
    v = mesh.vertices[:, [ax_i, ax_j]]
    return v[mesh.faces]


def _drawing(block: dict, ax, private=False):
    """The background: the lines traced from the drawing (lines.yaml), in grey; or, for a private copy, the drawing
    itself if it is on this machine. J/Boats' drawings may not be redistributed (sources/MANIFEST.md), and the figures
    in docs/ are public, so private=True is only for files outside the repository (out/)."""
    f = REPO / block["image"]
    if private and f.exists():
        img = np.asarray(Image.open(f).convert("RGB"))
        ax.imshow(img, extent=[0, img.shape[1], img.shape[0], 0])
        return img.shape[1], img.shape[0], "drawing"
    W, H = block.get("size_px", (665, 338))
    ax.set_facecolor("white")

    def walk(v):
        if isinstance(v, list) and len(v) and isinstance(v[0], (list, tuple)) and len(v[0]) == 2:
            P = np.asarray(v, float)
            ax.plot(P[:, 0], P[:, 1], color="0.35", lw=1.0) if len(P) > 1 else ax.plot(*P[0], "o", color="0.35", ms=3)
        elif isinstance(v, list) and len(v) == 2 and all(isinstance(t, (int, float)) for t in v):
            ax.plot(*v, "o", color="0.35", ms=3)
        elif isinstance(v, dict):
            for vv in v.values():
                walk(vv)
    for k, v in block.items():
        if k in ("half_breadth", "coachroof") and "centreline_px" in block["calibration"]:   # a plan: from the centreline
            P, c = np.asarray(v, float), block["calibration"]["centreline_px"]
            for side in (1, -1):
                ax.plot(P[:, 0], c + side * P[:, 1], color="0.35", lw=1.0)
        elif k not in ("image", "calibration", "size_px"):
            walk(v)
    return W, H, "traced lines"


def profile_overlay(boat, path, title=None, private=False):
    """The model's side view (filled, red) over the profile drawing, in the drawing's pixels."""
    L = boat.lines
    D = L.prof
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=130)
    W, H, bg = _drawing(boat.spec.lines_raw["profile"], ax, private)
    for name, m in boat.solids.items():
        f = _faces_2d(m, 0, 2)
        f = np.stack([D.px(f[..., 0]), D.py(f[..., 1])], axis=-1)
        ax.add_collection(PolyCollection(f, facecolor=(0.85, 0.1, 0.1, 0.06), edgecolor="none"))
    for name, pts in boat.sails.items():
        for edge in (pts[:, 0], pts[:, -1], pts[0], pts[-1]):
            ax.plot(D.px(edge[:, 0]), D.py(edge[:, 2]), color="tab:blue", lw=0.9)
    ax.axhline(D.py(0.0), color="tab:green", lw=0.8, ls="--")
    ax.text(5, D.py(0.0) + 8, "DWL (model)", color="tab:green", fontsize=8)
    ax.set_xlim(0, W)
    ax.set_ylim(H, min(0, D.py(boat.points["masthead"][2]) - 10))
    ax.set_title(title or f"{boat.spec.name}: model (red fill, blue sail edges) over the J/Boats profile drawing"
                 + ("" if bg == "drawing" else " (grey: the lines traced from it)"))
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plan_overlay(boat, path, private=False):
    """The model's outline from above (red) over the deck drawing."""
    L = boat.lines
    cal = boat.spec.lines_raw["deck"]["calibration"]
    fig, ax = plt.subplots(figsize=(13, 7), dpi=130)
    W, H, bg = _drawing(boat.spec.lines_raw["deck"], ax, private)
    hull = boat.hull
    above = hull.slice_plane([0, 0, 0.3], [0, 0, 1], cap=False)
    f = above.vertices[above.faces][..., :2]
    px = cal["x_stern_px"] + f[..., 0] / L.loa * (cal["x_bow_px"] - cal["x_stern_px"])
    py = cal["centreline_px"] - f[..., 1] * L.plan_scale
    ax.add_collection(PolyCollection(np.stack([px, py], -1), facecolor=(0.85, 0.1, 0.1, 0.05), edgecolor="none"))
    xs = np.linspace(0, L.loa, 400)
    hb = boat.monohull.half_breadth(xs)
    ax.plot(cal["x_stern_px"] + xs / L.loa * (cal["x_bow_px"] - cal["x_stern_px"]), cal["centreline_px"] - hb * L.plan_scale, "r", lw=0.8)
    ax.plot(cal["x_stern_px"] + xs / L.loa * (cal["x_bow_px"] - cal["x_stern_px"]), cal["centreline_px"] + hb * L.plan_scale, "r", lw=0.8)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_axis_off()
    ax.set_title(f"{boat.spec.name}: model outline (red) over the J/Boats deck drawing"
                 + ("" if bg == "drawing" else " (grey: the lines traced from it)"))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def body_plan(boat, path, n=11):
    """Sections at n stations (aft half left, forward half right), with the DWL and the lightship waterline."""
    lines, k = boat.monohull, boat.section_scale
    fig, ax = plt.subplots(figsize=(9, 6), dpi=130)
    xs = np.linspace(0.05, 0.98, n) * lines.length
    for x in xs:
        y, z = lines.section(x, k, 60)
        side = -1 if x < lines.length / 2 else 1
        ax.plot(side * y, z, color="k", lw=0.8)
    ax.axhline(0, color="tab:blue", lw=0.8, label="DWL (3515 kg)")
    zl = boat.derived.get("_lightship_z")
    if zl is not None:
        ax.axhline(zl, color="tab:orange", lw=0.8, ls="--", label="ORC lightship (3891 kg)")
    ax.set_aspect("equal")
    ax.set_xlabel("y (m): aft stations left, forward right")
    ax.set_ylabel("z (m)")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_title(f"{boat.spec.name}: canoe-body sections (fitted superellipse family; not the builder's lines)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def render(boat, path, elev=18, azim=-60, title=None):
    """A shaded perspective view."""
    fig = plt.figure(figsize=(9, 9), dpi=130)
    ax = fig.add_subplot(111, projection="3d")
    light = np.array([0.4, -0.5, 0.75])
    light /= np.linalg.norm(light)

    def add(mesh, colour, alpha=1.0):
        tri = mesh.vertices[mesh.faces]
        n = mesh.face_normals
        shade = 0.35 + 0.65 * np.abs(n @ light)
        c = np.clip(np.outer(shade, colour), 0, 1)
        ax.add_collection3d(Poly3DCollection(tri, facecolors=np.c_[c, np.full(len(c), alpha)], edgecolors="none"))

    add(boat.hull, [0.92, 0.92, 0.9])
    for name in ("mast", "boom", "bowsprit"):
        if name in boat.solids:
            add(boat.solids[name], [0.3, 0.3, 0.32])
    for name in boat.sails:
        add(boat.sail_mesh(name), [0.95, 0.95, 0.92] if name != "spinnaker" else [0.9, 0.25, 0.2], 0.95)
    # water plane
    xx, yy = np.meshgrid([-2, 14], [-5, 5])
    ax.plot_surface(xx, yy, np.zeros_like(xx), color=(0.4, 0.6, 0.85), alpha=0.25)
    ax.set_xlim(-1, 13); ax.set_ylim(-7, 7); ax.set_zlim(-2.5, 16)
    ax.set_box_aspect((14, 14, 18.5))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title or f"{boat.spec.name}, {boat.configuration}")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
