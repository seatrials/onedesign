"""Render each boat from the camera of a real photograph and set the two side by side.

The camera and the boat's heel are solved from landmarks picked in the photo (docs/renders/photos.yaml); the
render then shows the model as the photographer would have seen it, so differences in shape, proportion and rig
show directly. Run: python -m onedesign.photomatch [name ...]   (writes docs/renders/)
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import render as R
from .checks import jsonable

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "docs" / "renders"


def _build(boat_id, configuration, trim=None, crew=True):
    if boat_id == "j105":
        from .boats import j105 as B
    elif boat_id == "ilca7":
        from .boats import ilca7 as B
    else:
        from .boats import f50 as B
    return B.build(configuration, trim=trim, crew=crew)


def points(boat) -> dict:
    """The model's landmarks: the builder's points plus a few more that photos show."""
    P = {k: np.asarray(v, float) for k, v in boat.points.items()}
    sid = boat.spec.id
    if sid == "j105":
        L, m = boat.lines, boat.monohull
        tx, tz = L.transom[-1]
        hb = float(m.half_breadth(tx))
        P["transom_top_stbd"] = np.array([tx, -hb, tz])
        P["transom_top_port"] = np.array([tx, hb, tz])
        from . import hydrostatics as hs
        h = hs.at(boat.hull, 0.0, 1025.0)
        P["bow_wl"] = np.array([h["lwl_fwd"], 0, 0])
        x = P["mast_front_sheer"][0]
        hit = boat.hull.ray.intersects_location([[x, 0, 5.0]], [[0, 0, -1.0]])[0]
        P["mast_coachroof"] = np.array([x, 0, hit[:, 2].max()])
    elif sid == "ilca7":
        m = boat.monohull
        hb = float(m.half_breadth(0.02))
        z = float(m.top(0.0))
        P["transom_top_stbd"] = np.array([0.0, -hb, z])
        P["transom_top_port"] = np.array([0.0, hb, z])
        x = P["masthead"][0]
        mx = boat.spec.q("deck.mast_x")
        P["mast_deck"] = np.array([mx, 0, float(m.top(mx)) + boat.spec.q("hull.deck_camber")])
    return P


def mirror(meshes: dict, P: dict):
    """Port tack: the boat mirrored in its centreplane (and its port and starboard names swapped)."""
    out = {}
    for n, (m, k) in meshes.items():
        mm = m.copy()
        mm.vertices[:, 1] *= -1
        mm.invert()
        out[n] = (mm, k)
    Q = {}
    for n, p in P.items():
        q = p.copy(); q[1] *= -1
        n2 = n.replace("_port", "_TMP").replace("_starboard", "_port").replace("_stbd", "_port_s").replace("_TMP", "_starboard")
        n2 = n2.replace("_port_s", "_port") if n.endswith("_stbd") else n2
        if n.endswith("_port") and n.replace("_port", "_stbd") in P:
            n2 = n.replace("_port", "_stbd")
        Q[n2] = q
    return out, Q


def heel_mesh(m, heel):
    a = math.radians(heel)
    T = np.eye(4)
    T[:3, :3] = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
    return m.copy().apply_transform(T)


def _font(size):
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _with_vang(trim, sail, vang):
    trim = {k: (dict(v) if isinstance(v, dict) else v) for k, v in (trim or {}).items()}
    c = trim.get(sail)
    c = dict(c) if isinstance(c, dict) else {"sheet": list(c)} if c is not None else {}
    c["vang"] = float(vang)
    trim[sail] = c
    return trim


def match(name, item, spp=96, max_w=1100):
    tack = item.get("tack", "starboard")
    photo = Image.open(REPO / item["file"]).convert("RGB")
    W, H = photo.size
    lm = {k: v for k, v in item["landmarks"].items()}
    g = dict(item["guess"])
    g["yaw"], g["pitch"] = math.radians(g["yaw"]), math.radians(g["pitch"])
    trim = item.get("trim")
    vf = item.get("vang_fit")         # {sail: main, point: boom_end}: the vang set so the model's boom end lands on the photo's
    fitted = None
    chk = {}

    def solve(trim, tacks):
        boat = _build(item["boat"], item["configuration"], trim, item.get("crew", True))
        meshes = R.boat_meshes(boat, item.get("materials"), split_deck=True)
        P = points(boat)
        best = None
        for t in tacks:
            ms, PP = (mirror(meshes, P) if t == "port" else (meshes, P))
            cam, heel, info = R.solve_camera(PP, lm, (W, H), g, fit_heel=True, heel0=item.get("heel0", 0.0),
                                             horizon=item.get("horizon"), height=tuple(item.get("height", (2.0, 1.5))))
            if best is None or info["rms_px"] < best[3]["rms_px"]:
                best = (t, ms, PP, info, cam, heel)
        return boat, best

    boat, best = solve(trim, ["starboard", "port"] if tack == "either" else [tack])
    if vf:
        from scipy.optimize import minimize_scalar
        # the boom's direction, not its end: the model's boom end is put on the photo's boom line (from the
        # gooseneck, landmark main_tack, through the boom end picked in the photo); the photo boom's length is
        # left as a check on the model's
        target = np.array(vf["photo_px"], float)
        g0 = np.array(lm["main_tack"], float)
        ax = (target - g0) / np.linalg.norm(target - g0)

        def end_px(v, t, cam, heel):
            b = _build(item["boat"], item["configuration"], _with_vang(trim, vf.get("sail", "main"), v), item.get("crew", True))
            q = points(b)[vf.get("point", "boom_end")].copy()
            if t == "port":
                q[1] = -q[1]
            return cam.project(R.heel_points(np.array([q]), heel))[0]

        t0 = best[0]
        cache = {}

        def joint(v):
            # the camera solved again for each vang (a bent mast moves the masthead landmark, and heel and bend
            # trade off), scored by the landmarks and by the boom end's distance off the photo's boom line
            bt, bb = solve(_with_vang(trim, vf.get("sail", "main"), v), [t0])
            t, cam, heel, inf = bb[0], bb[4], bb[5], bb[3]
            d = end_px(v, t, cam, heel) - g0
            off = abs(float(d[0] * ax[1] - d[1] * ax[0]))
            cache[round(float(v), 4)] = (bt, bb, off)
            return inf["rms_px"] ** 2 * len(inf["names"]) + off ** 2

        r = minimize_scalar(joint, bounds=(-8.0, 10.0), method="bounded", options=dict(xatol=0.05))
        boat, best, off = cache.get(round(float(r.x), 4)) or (lambda bb: (bb[0], bb[1], 0.0))(solve(_with_vang(trim, vf.get("sail", "main"), r.x), [t0]))
        r.fun = off
        q = end_px(r.x, best[0], best[4], best[5])
        fitted = dict(vang_deg=round(float(r.x), 2), off_line_px=round(float(r.fun), 1), photo_px=vf["photo_px"],
                      model_px=q.round(1).tolist(),
                      boom_length_photo_over_model=round(float(np.linalg.norm(target - g0) / max(np.dot(q - g0, ax), 1e-6)), 3),
                      controls=getattr(boat, "controls", {}).get(vf.get("sail", "main")))
        chk["boom_end"] = dict(photo_px=vf["photo_px"], model_px=q.round(1).tolist(),
                               miss_px=round(float(np.linalg.norm(q - target)), 1))
    t, ms, PP, info, cam, heel = best
    # check points: picked in the photo but not used to place the camera; their misses measure the model
    for n, uv in (item.get("checks") or {}).items():
        q = cam.project(R.heel_points(np.array([PP[n]]), heel))[0]
        chk[n] = dict(photo_px=uv, model_px=q.round(1).tolist(), miss_px=round(float(np.linalg.norm(q - np.array(uv))), 1))
    scale = min(1.0, max_w / W)
    heeled = {n: (heel_mesh(m, heel), k) for n, (m, k) in ms.items()}
    mats = {**R.MATERIALS, **{k: dict(R.MATERIALS[v[0]], diffuse=v[1]) for k, v in item.get("colours", {}).items()}}
    img = R.render(heeled, cam, mats, sun=tuple(item.get("sun", (45, 120))), spp=spp, scale=scale,
                   **({"sea_colour": tuple(item["sea"])} if "sea" in item else {}))
    rimg = Image.fromarray(img)
    ph = photo.resize(rimg.size, Image.LANCZOS)

    # overlay: the render's outline (edges of its non-sky, non-sea pixels) drawn over the photo
    ov = ph.copy()
    sil = _silhouette({n: (_above(m), k) for n, (m, k) in heeled.items()}, cam, rimg.size)
    edges = sil.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 0 else 0)
    ov.paste(Image.new("RGB", rimg.size, (255, 0, 160)), (0, 0), edges.filter(ImageFilter.MaxFilter(3)))
    d = ImageDraw.Draw(ov)
    proj = cam.project(R.heel_points(np.array([PP[n] for n in info["names"]]), heel)) * scale
    allpts = [(n, lm[n]) for n in info["names"]] + [(n, c["photo_px"]) for n, c in chk.items()]
    proj = np.vstack([proj] + [np.array(c["model_px"]) * scale for c in chk.values()]) if chk else proj
    for (n, uv), q in zip(allpts, proj):
        u, v = np.array(uv) * scale
        r = max(4, int(6 * rimg.size[0] / 900))
        d.ellipse([u - r, v - r, u + r, v + r], outline=(0, 230, 90), width=2)
        d.line([q[0] - r, q[1], q[0] + r, q[1]], fill=(255, 0, 160), width=2)
        d.line([q[0], q[1] - r, q[0], q[1] + r], fill=(255, 0, 160), width=2)
    # the solved camera's horizon
    us = np.array([0.0, W])
    Rm, f0 = cam.R, cam.focal_px
    vs = H / 2 - f0 * (-(Rm[0, 2] * (us - W / 2) / f0 + Rm[2, 2]) / Rm[1, 2])
    d.line([(0, vs[0] * scale), (W * scale, vs[1] * scale)], fill=(0, 230, 90), width=1)

    # three panels: photo, render, overlay
    gap, lab = 12, 34
    w, h = rimg.size
    sheet = Image.new("RGB", (3 * w + 2 * gap, h + lab), "white")
    f = _font(max(15, int(w / 40)))
    for i, (im, txt) in enumerate([(ph, "photograph"), (rimg, "onedesign model, same camera"), (ov, "model outline over the photo")]):
        sheet.paste(im, (i * (w + gap), lab))
        ImageDraw.Draw(sheet).text((i * (w + gap) + 4, 6), txt, fill=(20, 30, 40), font=f)
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / f"{name}.jpg", quality=88)
    rimg.save(OUT / f"{name}_render.png")
    return dict(name=name, boat=item["boat"], configuration=item["configuration"], tack=t, heel_deg=round(float(heel), 1),
                camera=dict(position=cam.position.round(2).tolist(), yaw_deg=round(math.degrees(cam.yaw), 1),
                            pitch_deg=round(math.degrees(cam.pitch), 1), roll_deg=round(math.degrees(cam.roll), 1),
                            fov_x_deg=round(cam.fov_x, 2), distance_m=round(float(np.linalg.norm(cam.position - PP[info['names'][0]])), 1)),
                checks=chk, vang_fit=fitted, controls={k: _jsonable(v) for k, v in (getattr(boat, "controls", None) or {}).items()},
                metres_per_px=round(float(np.linalg.norm(cam.position - PP[info["names"][0]]) / cam.focal_px), 4),
                fit=dict(rms_px=round(info["rms_px"], 1), max_px=round(info["max_px"], 1), errors=info["errors"],
                         rms_pct_of_width=round(100 * info["rms_px"] / W, 2)),
                photo=dict(file=item["file"], source=item["source"], credit=item["credit"]), note=item.get("note"))


def _jsonable(v):
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return float(v) if isinstance(v, (np.floating, np.integer)) else v


def _above(m):
    """The part of a mesh above the sea (what a photo shows)."""
    if m.bounds[0, 2] >= 0:
        return m
    try:
        return m.slice_plane([0, 0, 0], [0, 0, 1], cap=False)
    except Exception:
        return m


def _silhouette(meshes, cam, size):
    """A mask of the model in the render's pixels (rasterised projected triangles)."""
    W, H = size
    s = W / cam.width
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    for m, _ in meshes.values():
        Xc = (m.vertices - cam.position) @ cam.R.T
        if (Xc[:, 2] <= 0.1).any():
            continue
        uv = cam.project(m.vertices) * s
        for f in m.faces:
            d.polygon([tuple(uv[i]) for i in f], fill=255)
    return mask


def main(argv=None):
    items = yaml.safe_load((OUT / "photos.yaml").read_text())
    names = (argv if argv else sys.argv[1:]) or list(items)
    results = {}
    rf = OUT / "matches.json"
    if rf.exists():
        results = json.loads(rf.read_text())
    for n in names:
        if not (REPO / items[n]["file"]).exists():
            print(f"{n}: skipped, {items[n]['file']} is not in this copy (it may not be redistributed; docs/PROVENANCE.md)")
            continue
        r = match(n, items[n])
        results[n] = r
        print(n, r["tack"], r["heel_deg"], r["fit"], r["camera"])
        rf.write_text(json.dumps(jsonable(results), indent=1))


if __name__ == "__main__":
    main()
