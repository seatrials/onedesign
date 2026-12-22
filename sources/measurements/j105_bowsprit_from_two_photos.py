"""Where the J/105's bowsprit is, from two photographs with a known lens.

Photos: sources/j105/commons_stockholm_010.jpg and _011.jpg, uncropped, Canon EOS 450D at 95 mm (EXIF). Each camera is
solved from points that do not include the bowsprit; the bowsprit's tip and the point where its tube leaves the fairing
are then placed where the two sight lines pass closest. Pixels read by eye on enlarged crops, about 2 to 4 px each.

python sources/measurements/j105_bowsprit_from_two_photos.py
"""
import math

import numpy as np

from onedesign import photomatch as pm, render as R
from onedesign.boats import j105

FOCAL_PX, SIZE = 95 / 25.4 * 4876.712, (2848, 4272)
CAMERA_POINTS = {
    "010": {"masthead": (1199.5, 547), "transom_top_stbd": (492.5, 3089), "stem_head": (2232, 3203), "bow_wl": (2138, 3389)},
    "011": {"masthead": (1370, 616), "transom_top_stbd": (541, 3209), "stem_head": (2355, 3089), "bow_wl": (2263, 3273)},
}
SPRIT = {"tip": {"010": (2550, 3251), "011": (2685, 3097)},               # the tube's end, on its axis
         "tube leaves the fairing": {"010": (2157, 3230), "011": (2295, 3123)}}
GUESS = {"010": dict(position=[25, -75, 25], yaw=math.radians(105), pitch=math.radians(-12)),
         "011": dict(position=[8, -78, 25], yaw=math.radians(92), pitch=math.radians(-12))}


def cameras(points=CAMERA_POINTS):
    P = pm.points(j105.build("downwind_a2", crew=False))
    out = {}
    for n, px in points.items():
        out[n] = R.solve_camera(P, px, SIZE, dict(GUESS[n], focal_px=FOCAL_PX, focal_sigma=0.02), heel0=2.0, height=(25, 15))
    return P, out


def ray(cam, heel, uv):
    """Sight line through a pixel, in the boat's upright frame: a point and a unit direction."""
    d = np.array([(uv[0] - SIZE[0] / 2) / cam.focal_px, -(uv[1] - SIZE[1] / 2) / cam.focal_px, 1.0]) @ cam.R
    U = R.heel_points(np.eye(3), heel)                       # rows: the heeled axes; its transpose undoes the heel
    return U @ np.asarray(cam.position), U @ (d / np.linalg.norm(d))


def meet(rays):
    A, b = np.zeros((3, 3)), np.zeros(3)
    for p, d in rays:
        M = np.eye(3) - np.outer(d, d)
        A, b = A + M, b + M @ p
    x = np.linalg.solve(A, b)
    return x, max(float(np.linalg.norm((np.eye(3) - np.outer(d, d)) @ (x - p))) for p, d in rays)


def tip(points=CAMERA_POINTS, sprit=SPRIT["tip"]):
    P, cams = cameras(points)
    x, gap = meet([ray(*cams[n][:2], sprit[n]) for n in cams])
    return x, gap, P, cams


if __name__ == "__main__":
    x, gap, P, cams = tip()
    for n, (cam, heel, info) in cams.items():
        print(n, f"heel {heel:.1f}, focal/EXIF {cam.focal_px / FOCAL_PX:.3f}, camera {cam.position.round(1).tolist()}, px errors {info['errors']}")
        uv = cam.project(R.heel_points(P["bowsprit_tip"][None], heel))[0]
        print("   model's tip misses by", (uv - SPRIT["tip"][n]).round(0).tolist(), "px")
    print("tip from both sight lines:", x.round(2).tolist(), f"(they pass {2 * gap:.2f} m apart); model:", P["bowsprit_tip"].round(2).tolist())
    rng = np.random.default_rng(0)
    T = []
    for _ in range(25):
        j = {n: {k: tuple(np.array(v) + rng.normal(0, 3, 2)) for k, v in px.items()} for n, px in CAMERA_POINTS.items()}
        T.append(tip(j, {n: tuple(np.array(v) + rng.normal(0, 2, 2)) for n, v in SPRIT["tip"].items()})[0])
    print("spread with 3 px reading errors:", np.std(T, axis=0).round(2).tolist())
    f = SPRIT["tube leaves the fairing"]
    q, g = meet([ray(*cams[n][:2], f[n]) for n in cams])
    print("tube leaves the fairing at", q.round(2).tolist(), f"(sight lines {2 * g:.2f} m apart); deck edge there z",
          round(float(np.interp(q[0], [6.39, 10.51], [P["mast_front_sheer"][2], P["stem_head"][2]])), 2))
