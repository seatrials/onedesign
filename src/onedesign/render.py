"""Physically based renders of a built boat (Mitsuba 3, CPU), on a reflective sea under a procedural sky and sun,
seen from a camera that can be solved from landmarks picked in a photograph.

    pip install mitsuba   (the 'render' extra)
"""

from __future__ import annotations

import math
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

# ----------------------------------------------------------------------------------------------- camera


def _rot(yaw, pitch, roll):
    """World -> camera rotation. Camera axes: x right, y up, z forward (into the scene). yaw about world z from
    +x, pitch up from the horizon, roll about the view axis."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    f = np.array([cp * cy, cp * sy, sp])
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    cr, sr = math.cos(roll), math.sin(roll)
    r, u = cr * r + sr * u, -sr * r + cr * u
    return np.vstack([r, u, f])


@dataclass
class Camera:
    position: np.ndarray
    yaw: float
    pitch: float
    roll: float
    focal_px: float
    width: int
    height: int

    @property
    def R(self):
        return _rot(self.yaw, self.pitch, self.roll)

    def project(self, X):
        Xc = (np.atleast_2d(X) - self.position) @ self.R.T
        u = self.width / 2 + self.focal_px * Xc[:, 0] / Xc[:, 2]
        v = self.height / 2 - self.focal_px * Xc[:, 1] / Xc[:, 2]
        return np.column_stack([u, v])

    @property
    def fov_x(self):
        return math.degrees(2 * math.atan(self.width / 2 / self.focal_px))


def heel_points(X, heel_deg):
    """Heel about the x axis: positive lowers +y (port, leeward on starboard tack)."""
    a = math.radians(heel_deg)
    R = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    return np.atleast_2d(X) @ R.T


def solve_camera(points3d: dict, pixels: dict, size, guess: dict, fit_heel=True, heel0=0.0, height=(2.0, 1.5),
                 heel_sigma=8.0, horizon=None):
    """Camera (and the boat's heel) from landmarks: points3d name -> frame metres, pixels name -> (u, v)."""
    names = [n for n in pixels if n in points3d]
    X = np.array([points3d[n] for n in names], float)
    uv = np.array([pixels[n] for n in names], float)
    W, H = size

    def unpack(p):
        cam = Camera(p[0:3], p[3], p[4], p[5], math.exp(p[6]), W, H)
        return cam, (p[7] if fit_heel else heel0)

    hz = np.asarray(horizon or [], float).reshape(-1, 2)

    def horizon_v(cam, u):
        """Image row of the (sea-level, distant) horizon at column u."""
        Rm, f = cam.R, cam.focal_px
        a = (u - W / 2) / f
        b = -(Rm[0, 2] * a + Rm[2, 2]) / Rm[1, 2]
        return H / 2 - f * b

    def resid(p):
        cam, h = unpack(p)
        r = (cam.project(heel_points(X, h)) - uv).ravel() / W
        if len(hz):
            r = np.r_[r, (horizon_v(cam, hz[:, 0]) - hz[:, 1]) / W * 2]
        # weak priors: a photographer's eye height above the sea, and a heel near the starting guess
        # (one sigma weighs as much as about 5 px of landmark error)
        w = 5.0 / W
        pri = [(cam.position[2] - height[0]) / height[1] * w, (p[6] - math.log(guess["focal_px"])) / guess.get("focal_sigma", 0.35) * w]
        if fit_heel:
            pri.append((h - heel0) / heel_sigma * w)
        return np.r_[r, pri]

    p0 = np.r_[guess["position"], guess["yaw"], guess["pitch"], guess.get("roll", 0.0), math.log(guess["focal_px"]),
               [heel0] if fit_heel else []]
    sol = least_squares(resid, p0, x_scale="jac", max_nfev=4000)
    cam, h = unpack(sol.x)
    err = np.linalg.norm(cam.project(heel_points(X, h)) - uv, axis=1)
    hz_err = (horizon_v(cam, hz[:, 0]) - hz[:, 1]).round(1).tolist() if len(hz) else []
    return cam, h, dict(horizon_px=hz_err, names=names, rms_px=float(np.sqrt(np.mean(err**2))), max_px=float(err.max()),
                        errors=dict(zip(names, err.round(1).tolist())))


# ----------------------------------------------------------------------------------------------- sky


def sky_bitmap(sun_elev_deg, sun_azim_deg, w=512, h=256, turbidity=0.25):
    """An equirectangular sky (no sun disk; the sun is a separate directional light): deep blue at the zenith,
    paler and brighter at the horizon and towards the sun, a grey-blue ground below the horizon."""
    import mitsuba as mi
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    phi = 2 * np.pi * u[None, :]           # Mitsuba envmap: u = phi / 2pi, v = theta / pi, y up in its own frame
    theta = np.pi * v[:, None]
    d = np.stack([np.sin(theta) * np.cos(phi), np.cos(theta) * np.ones_like(phi), np.sin(theta) * np.sin(phi)], -1)
    el = np.arcsin(np.clip(d[..., 1], -1, 1))
    zen = np.array([0.10, 0.26, 0.62])
    hor = np.array([0.55, 0.70, 0.86])
    t = np.clip(1 - el / (np.pi / 2), 0, 1)[..., None] ** 3
    sky = zen * (1 - t) + hor * t
    s = np.array([math.cos(math.radians(sun_elev_deg)) * math.cos(math.radians(sun_azim_deg)),
                  math.sin(math.radians(sun_elev_deg)),
                  math.cos(math.radians(sun_elev_deg)) * math.sin(math.radians(sun_azim_deg))])
    glow = np.clip(d @ s, 0, 1)[..., None] ** 8 * (0.6 + turbidity)
    sky = sky + glow * np.array([1.0, 0.95, 0.85])
    ground = np.array([0.25, 0.30, 0.33])
    img = np.where(el[..., None] > 0, sky, ground) * 1.1
    return mi.Bitmap(img.astype(np.float32))


# ----------------------------------------------------------------------------------------------- scene

MATERIALS = {
    "hull": dict(type="roughplastic", diffuse=[0.86, 0.86, 0.84], alpha=0.08),
    "hull_dark": dict(type="roughplastic", diffuse=[0.06, 0.065, 0.07], alpha=0.12),
    "spar": dict(type="roughplastic", diffuse=[0.08, 0.08, 0.09], alpha=0.25),
    "sail": dict(type="diffuse", diffuse=[0.82, 0.82, 0.78], twosided=True),
    "wing": dict(type="roughplastic", diffuse=[0.80, 0.80, 0.80], alpha=0.2),
    "kite": dict(type="diffuse", diffuse=[0.75, 0.12, 0.45], twosided=True),
    "deck": dict(type="roughplastic", diffuse=[0.82, 0.82, 0.80], alpha=0.25),
    "topsides": dict(type="roughplastic", diffuse=[0.86, 0.86, 0.84], alpha=0.06),
    "glass": dict(type="roughplastic", diffuse=[0.10, 0.14, 0.15], alpha=0.03),
    "wire": dict(type="roughconductor", material="Cr", alpha=0.25),
    "line": dict(type="diffuse", diffuse=[0.55, 0.55, 0.5]),
    "fitting": dict(type="roughconductor", material="Al", alpha=0.2),
    "seam": dict(type="diffuse", diffuse=[0.42, 0.44, 0.47], twosided=True),
    "batten": dict(type="diffuse", diffuse=[0.22, 0.24, 0.28], twosided=True),
    "stripe": dict(type="diffuse", diffuse=[0.05, 0.08, 0.20], twosided=True),
    "crew": dict(type="roughplastic", diffuse=[0.05, 0.06, 0.09], alpha=0.3),          # dark sailing kit
    "crew_light": dict(type="roughplastic", diffuse=[0.55, 0.57, 0.6], alpha=0.3),
}


PARTS = {"hull": "hull", "wing": "wing", "flap": "wing", "console": "hull", "seat": "deck", "lounge": "deck", "hardtop": "hull", "radar": "hull",
         "windscreen": "glass", "engine_port": "hull_dark", "engine_starboard": "hull_dark",
         "frame": "fitting", "trampoline": "hull_dark", "tillers": "fitting"}      # any other solid is a spar


def wave_normalmap(path, n=1024, seed=3):
    """A tileable normal map of short-crested wind waves (sum of sines on the tile's lattice), for the sea."""
    import mitsuba as mi
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    h = np.zeros((n, n))
    for _ in range(220):
        kx, ky = rng.integers(-40, 41, 2)
        if kx == 0 and ky == 0:
            continue
        k = math.hypot(kx, ky)
        a = rng.normal() / k ** 1.6 * (1.0 if kx > 0 else 0.35)   # mostly running one way
        h += a * np.sin(2 * np.pi * (kx * x + ky * y) + rng.uniform(0, 2 * np.pi))
    gy, gx = np.gradient(h, 1.0 / n)
    s = 0.006
    nrm = np.dstack([-gx * s, -gy * s, np.ones_like(h)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    mi.Bitmap(((nrm * 0.5 + 0.5)).astype(np.float32)).write(str(path))
    return path


def _bsdf(m):
    if m["type"] == "diffuse":
        b = {"type": "diffuse", "reflectance": {"type": "rgb", "value": m["diffuse"]}}
    elif m["type"] == "roughconductor":
        b = {"type": "roughconductor", "material": m.get("material", "Al"), "distribution": "ggx", "alpha": m["alpha"]}
    else:
        b = {"type": "roughplastic", "distribution": "ggx", "alpha": m["alpha"], "int_ior": 1.5,
             "diffuse_reflectance": {"type": "rgb", "value": m["diffuse"]}}
    return {"type": "twosided", "material": b} if m.get("twosided") else b


def render(meshes: dict, cam: Camera, materials: dict, sun=(40.0, 135.0), spp=64, scale=1.0, sea=True,
           sea_colour=(0.01, 0.07, 0.10), sea_roughness=0.10):
    """meshes: name -> (trimesh, material key). sun: (elevation, azimuth from +x towards +y) in degrees."""
    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    W, H = int(cam.width * scale), int(cam.height * scale)
    tmp = Path(tempfile.mkdtemp(prefix="onedesign_render_"))
    scene = {"type": "scene", "integrator": {"type": "path", "max_depth": 8}}
    R = cam.R
    f = R[2]; up = R[1]
    o = cam.position
    scene["sensor"] = {"type": "perspective", "fov_axis": "x", "fov": cam.fov_x,
                       "to_world": mi.ScalarTransform4f().look_at(origin=list(map(float, o)), target=list(map(float, o + f)), up=list(map(float, up))),
                       "film": {"type": "hdrfilm", "width": W, "height": H, "rfilter": {"type": "gaussian"}},
                       "sampler": {"type": "independent", "sample_count": spp}}
    el, az = sun
    # envmap's own frame is y up: turn it so that its y is world z
    to_world = mi.ScalarTransform4f().rotate([1, 0, 0], 90)
    scene["sky"] = {"type": "envmap", "bitmap": sky_bitmap(el, -az), "to_world": to_world, "scale": 1.0}
    sd = np.array([math.cos(math.radians(el)) * math.cos(math.radians(az)), math.cos(math.radians(el)) * math.sin(math.radians(az)),
                   math.sin(math.radians(el))])
    scene["sun"] = {"type": "directional", "direction": list(map(float, -sd)), "irradiance": {"type": "rgb", "value": [3.2, 3.0, 2.7]}}
    if sea:
        nm = wave_normalmap(tmp / "waves.exr")
        tiles = 3000 * 2 / 23.0     # a 23 m tile of waves
        water = {"type": "roughplastic", "distribution": "beckmann", "alpha": sea_roughness, "int_ior": 1.333,
                 "diffuse_reflectance": {"type": "rgb", "value": list(sea_colour)}}
        scene["sea"] = {"type": "rectangle", "to_world": mi.ScalarTransform4f().scale([3000, 3000, 1]),
                        "bsdf": {"type": "normalmap", "normalmap": {"type": "bitmap", "filename": str(nm), "raw": True,
                                                                    "to_uv": mi.ScalarTransform4f().scale([tiles, tiles, 1])},
                                 "bsdf": water}}
    for name, (mesh, mkey) in meshes.items():
        p = tmp / f"{name}.ply"
        mesh.export(p)
        scene[name] = {"type": "ply", "filename": str(p), "bsdf": _bsdf(materials[mkey]),
                       "face_normals": mkey in ("sail", "kite", "deck", "topsides")}
    sc = mi.load_dict(scene)
    img = np.array(mi.render(sc))
    # filmic-ish tone map and gamma
    img = img / (1 + img * 0.35)
    img = np.clip(img * 1.25, 0, 1) ** (1 / 2.2)
    return (img * 255).astype(np.uint8)


def boat_meshes(boat, kinds: dict | None = None, split_deck: bool = False, structure: bool = True):
    """name -> (mesh, material) for a built boat; kinds overrides the material per part. structure: draw the sails' seams,
    battens and stripes, and the wing's joints (sailstructure)."""
    kinds = kinds or {}
    out = {}
    for n, m in boat.solids.items():
        k = kinds.get(n, PARTS.get(n, "spar"))
        if n == "hull" and split_deck:
            # deck: faces looking up; topsides and bottom: the rest (each can take its own colour)
            up = m.face_normals[:, 2] > 0.55
            out["deck"] = (m.submesh([np.where(up)[0]], append=True), "deck")
            out["topsides"] = (m.submesh([np.where(~up)[0]], append=True), "topsides")
        else:
            out[n] = (m, k)
    for n in boat.sails:
        out[f"sail_{n}"] = (boat.sail_mesh(n), kinds.get(n, "kite" if n == "spinnaker" else "sail"))
    if structure:
        from . import sailstructure
        out.update(sailstructure.meshes(boat))
    rig = getattr(boat, "rigging", {}) or {}
    for n, m in boat.rigging_meshes().items() if rig else []:
        out[f"rig_{n}"] = (m, kinds.get(n, rig[n].get("material", "wire")))
    for n, c in (getattr(boat, "crew", {}) or {}).items():
        out[f"crew_{n}"] = (c.mesh, kinds.get("crew", "crew"))
    return out
