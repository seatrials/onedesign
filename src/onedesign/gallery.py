"""Overview renders for the README: each boat sailing with its crew, and each boat with its crew lifted off (the crew
are separate objects, printed and meshed on their own).

    python -m onedesign.gallery [j105 ilca7 f50 outrage280 hobie16]
        -> docs/gallery/<id>_sailing.png, <id>_parts.png, <id>_turntable.gif; docs/models/<id>_boat.stl, <id>_crew.stl
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from . import render as R
from .export import stamp

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "docs" / "gallery"

SHOTS = {
    # configuration, heel (deg, to leeward), camera azimuth from +x (deg, towards +y), camera height (m), fov (deg)
    "j105": dict(configuration="upwind", heel=12.0, az=-42.0, cam_z=3.5, fov=34.0, sun=(35.0, -120.0)),
    "ilca7": dict(configuration="upwind", heel=4.0, az=-48.0, cam_z=1.8, fov=34.0, sun=(40.0, -110.0)),
    "f50": dict(configuration="foiling_upwind", heel=0.0, az=-35.0, cam_z=7.0, fov=34.0, sun=(35.0, -120.0)),
    "outrage280": dict(configuration="underway", heel=0.0, az=38.0, cam_z=3.2, fov=34.0, sun=(35.0, 70.0), size=(1100, 700)),
    "hobie16": dict(configuration="upwind", heel=6.0, az=-48.0, cam_z=2.4, fov=34.0, sun=(40.0, -110.0)),
}


def _build(cid, configuration, crew=True):
    import importlib
    return importlib.import_module(f"onedesign.boats.{cid}").build(configuration, crew=crew)


def _camera(boat, az, cam_z, fov, W, H, lift=0.0, fill=0.86, dist=None):
    """A camera at azimuth `az` and height `cam_z`, aimed and zoomed so that the whole boat (solids, sails, crew,
    and `lift` m of room above the crew) fills `fill` of the frame."""
    pts = [m.vertices for m in boat.solids.values()] + [v.reshape(-1, 3) for v in boat.sails.values()]
    pts += [c.mesh.vertices + [0, 0, lift] for c in getattr(boat, "crew", {}).values()]
    P = np.vstack(pts)
    P = P[:: max(1, len(P) // 20000)]
    lo, hi = P.min(axis=0), P.max(axis=0)
    target = (lo + hi) / 2
    d = dist or 1.6 * float(np.linalg.norm(hi - lo))
    a = math.radians(az)
    pos = target + np.array([d * math.cos(a), d * math.sin(a), 0.0])
    pos[2] = cam_z
    f = W / 2 / math.tan(math.radians(fov) / 2)
    yaw, pitch = 0.0, 0.0
    for _ in range(3):
        v = target - pos
        yaw = math.atan2(v[1], v[0])
        pitch = math.atan2(v[2], math.hypot(v[0], v[1]))
        cam = R.Camera(pos, yaw, pitch, 0.0, f, W, H)
        uv = cam.project(P)
        (u0, v0), (u1, v1) = uv.min(axis=0), uv.max(axis=0)
        f *= fill * min(W / (u1 - u0), H / (v1 - v0))
        # re-aim at the point that projects to the middle of the boat's image
        cam = R.Camera(pos, yaw, pitch, 0.0, f, W, H)
        uv = cam.project(P)
        cu, cv = (uv.min(axis=0) + uv.max(axis=0)) / 2
        ray = np.array([(cu - W / 2) / f, -(cv - H / 2) / f, 1.0]) @ cam.R
        target = pos + ray / np.linalg.norm(ray) * np.linalg.norm(target - pos)
    return R.Camera(pos, yaw, pitch, 0.0, f, W, H)


def sailing(cid, W=1100, H=1400, spp=96):
    s = SHOTS[cid]
    boat = _build(cid, s["configuration"])
    if s["heel"]:
        boat = boat.heeled(s["heel"])
    cam = _camera(boat, s["az"], s["cam_z"], s["fov"], W, H)
    img = R.render(R.boat_meshes(boat, split_deck=True), cam, R.MATERIALS, sun=s["sun"], spp=spp)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(OUT / f"{cid}_sailing.png")
    return boat


def parts(cid, W=1100, H=1400, spp=64):
    """The boat with its crew lifted clear of it, in a contrasting colour, over a calm sea: what a printer or a
    mesher gets as separate files."""
    s = SHOTS[cid]
    boat = _build(cid, s["configuration"])
    lift = {"j105": 2.2, "ilca7": 1.4, "f50": 2.5, "outrage280": 2.6, "hobie16": 1.6}[cid]
    meshes = R.boat_meshes(boat, split_deck=True)
    for n, c in boat.crew.items():
        m = c.mesh.copy()
        m.apply_translation([0, 0, lift])
        meshes[f"crew_{n}"] = (m, "crew_orange")
    mats = dict(R.MATERIALS, crew_orange=dict(type="roughplastic", diffuse=[0.85, 0.32, 0.05], alpha=0.25))
    cam = _camera(boat, s["az"], s["cam_z"] + lift * 0.5, s["fov"], W, H, lift=lift)
    img = R.render(meshes, cam, mats, sun=s["sun"], spp=spp, sea_roughness=0.02)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(OUT / f"{cid}_parts.png")


def main(argv=None):
    ids = (argv if argv else sys.argv[1:]) or list(SHOTS)
    for cid in ids:
        size = dict(zip("WH", SHOTS[cid].get("size", ())))
        sailing(cid, **size)
        parts(cid, **size)
        models(cid)
        turntable(cid)
        print(cid, "done")


def turntable(cid, n=36, W=480, H=580, spp=40, fps=12):
    """An animated GIF orbiting the boat (crew aboard), for the README: docs/gallery/<id>_turntable.gif."""
    s = SHOTS[cid]
    boat = _build(cid, s["configuration"])
    if s["heel"]:
        boat = boat.heeled(s["heel"])
    meshes = R.boat_meshes(boat, split_deck=True)
    # one zoom for every frame: the widest of a few views
    cams = [_camera(boat, az, s["cam_z"], s["fov"], W, H, fill=0.9) for az in (-90, -45, 0, 45, 90, 135, 180)]
    f = min(c.focal_px for c in cams)
    c0 = _camera(boat, -90, s["cam_z"], s["fov"], W, H, fill=0.9)
    pts = np.vstack([m.vertices for m, _ in meshes.values()])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    target = (lo + hi) / 2
    target[2] = max(target[2] * 0.9, 1.0)
    d = float(np.linalg.norm(c0.position[:2] - target[:2]))
    frames = []
    for i in range(n):
        az = math.radians(s["az"] + 360.0 * i / n)
        pos = np.array([target[0] + d * math.cos(az), target[1] + d * math.sin(az), s["cam_z"]])
        v = target - pos
        cam = R.Camera(pos, math.atan2(v[1], v[0]), math.atan2(v[2], math.hypot(v[0], v[1])), 0.0, f, W, H)
        img = R.render(meshes, cam, R.MATERIALS, sun=s["sun"], spp=spp)
        frames.append(Image.fromarray(img).convert("P", palette=Image.ADAPTIVE, colors=255))
    OUT.mkdir(parents=True, exist_ok=True)
    frames[0].save(OUT / f"{cid}_turntable.gif", save_all=True, append_images=frames[1:], duration=int(1000 / fps),
                   loop=0, optimize=True)


def models(cid):
    """Binary STLs that GitHub shows in its 3D viewer: the boat (solids, sails thickened) and its crew, apart."""
    from .geometry.mesh import union
    s = SHOTS[cid]
    boat = _build(cid, s["configuration"])
    out = REPO / "docs" / "models"
    out.mkdir(parents=True, exist_ok=True)
    parts = list(boat.solids.values()) + [boat.sail_mesh(n, 0.02) for n in boat.sails]
    for name, m in (("boat", union(parts)), ("crew", union(list(boat.crew_meshes().values())))):
        m.export(out / f"{cid}_{name}.stl")
        stamp(out / f"{cid}_{name}.stl", boat)


if __name__ == "__main__":
    main()
