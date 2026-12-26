"""The model against the photograph on the cover of the 1971 brochure: a Hobie 16 reaching, seen from her windward side, the
near hull lifted almost clear of the water.

The camera (held level by the far shore) and the boat's heel and pitch are solved from the hull's ends and its painted outline
(OUTLINE, the edge of the yellow paint, read by colour). No camera can bend the outline, so what is left over is the difference in shape.

Only the hull is checked. By an owner's record (largiader.com/hobie/history) the mast tang changed about 1977, the rake in 1982
and the pylons in 1994; this boat's frame sits about 7 cm lower over her deck than the modern drawing's.

The photograph may not be redistributed; the points below are all the script needs.

python sources/measurements/hobie16_hull_against_1971_photo.py [--rescan] [--figure out/hobie16_1971.png]
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from onedesign.boats import hobie16
from onedesign.render import Camera

FILE = Path(__file__).resolve().parents[1] / "hobie16" / "hobie16_brochure_1971_p1.jpg"
SIZE = (1275, 1648)
# the painted side of the near hull, with its lip: [column, top edge, bottom edge], pixels
OUTLINE = [[110, 1280, 1353], [150, 1289, 1375], [190, 1297, 1387], [230, 1304, 1397], [270, 1311, 1405], [310, 1317, 1412], [390, 1327, 1422], [470, 1333, 1430], [510, 1337, 1434], [550, 1340, 1436], 
           [590, 1342, 1438], [630, 1344, 1440], [670, 1346, 1440], [710, 1348, 1440], [750, 1350, 1437], [790, 1351, 1437], [870, 1354, 1431], [910, 1354, 1430], [950, 1355, 1426], [1030, 1356, 1410]]
# other points: name -> pixel
POINTS = {"bow": (74, 1273), "lip_aft": (1043, 1356), "transom_foot": (1044, 1407)}
SHORE = [[25, 1182], [1235, 1175]]                       # the far shore, taken as the horizon: the camera's roll and pitch


def rescan():
    from PIL import Image
    a = np.asarray(Image.open(FILE).convert("RGB")).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    paint = (r > 170) & (g > 110) & (b < 110) & (r - b > 110)
    out = []
    for c in range(110, 1040, 40):
        if c in (350, 430, 830, 990):                    # a pylon's foot or a glint breaks the edge
            continue
        rows = np.where(paint[1255:1450, c - 1:c + 2].sum(axis=1) >= 2)[0] + 1255
        runs = np.split(rows, np.where(np.diff(rows) > 4)[0] + 1)
        k = max(runs, key=len)
        out.append([c, int(k[0]), int(k[-1]) + 1])
    return out


def model(boat):
    """Points in the boat's frame, mirrored to port tack: the near hull is the windward one, at +y."""
    L, zk, cy = boat.lines, boat.derived["draft"]["value"], boat.spec.q("hull.centre_y")
    x = np.linspace(0, L.loa - 0.02, 160)
    keel = np.column_stack([x, cy + L.keel_y(x), L.keel(x) - zk])
    edge = np.column_stack([x, cy + L.out(x), L.deck(x) - zk])
    pts = dict(bow=boat.points["bow_port"], lip_aft=edge[0], transom_foot=keel[0])
    return pts, keel, edge


def solve(boat):
    pts, keel, edge = model(boat)
    names = list(POINTS)
    X, uv = np.array([pts[n] for n in names]), np.array([POINTS[n] for n in names], float)
    O = np.array(OUTLINE, float)
    W, H = SIZE

    def put(p, X):
        h, t = p[5], p[6]                                # heel (+ lowers +y), pitch (+ lifts the bow)
        Rx = np.array([[1, 0, 0], [0, math.cos(h), math.sin(h)], [0, -math.sin(h), math.cos(h)]])
        Ry = np.array([[math.cos(t), 0, -math.sin(t)], [0, 1, 0], [math.sin(t), 0, math.cos(t)]])
        return np.atleast_2d(X) @ (Ry @ Rx).T

    roll = math.atan2(-(SHORE[1][1] - SHORE[0][1]), SHORE[1][0] - SHORE[0][0])

    def cam(p):
        # the camera's pitch puts the horizon where the shore is
        f = math.exp(p[4])
        return Camera(np.array(p[:3]), p[3], -math.atan((H / 2 - np.mean([s[1] for s in SHORE])) / f), roll, f, W, H)

    def edges(p):
        c = cam(p)
        out = []
        for curve, col in ((edge, 1), (keel, 2)):
            q = c.project(put(p, curve))
            o = np.argsort(q[:, 0])
            out.append(np.interp(O[:, 0], q[o, 0], q[o, 1]) - O[:, col])
        return np.array(out)

    def miss(p):
        # weak priors: a lens and an eye height for a photograph from a small boat nearby, and a boat not far from upright
        return np.r_[(cam(p).project(put(p, X)) - uv).ravel(), edges(p).ravel(), (p[4] - math.log(4000)) / 0.5, (p[2] - 1.5) / 0.5,
                     (p[5] + 0.12) / 0.1]

    best = None
    for x0 in (-8.0, -3.0, 2.5, 8.0):
        for h0 in (-0.2, 0.1):
            yaw = math.atan2(-20.0, 2.5 - x0)
            s = least_squares(miss, [x0, 20.0, 1.5, yaw, math.log(4000), h0, 0.05], x_scale=[5, 5, 1, 0.2, 0.3, 0.1, 0.05], max_nfev=400)
            if best is None or s.cost < best.cost:
                best = s
    p, c = best.x, cam(best.x)
    e = c.project(put(p, X)) - uv
    ed = edges(p)
    scale = 968 / 5.055
    return dict(points={n: v.round(1).tolist() for n, v in zip(names, e)}, rms_px=float(np.sqrt((e**2).sum(axis=1).mean())),
                outline_px=ed, outline_rms_m=np.sqrt((ed**2).mean(axis=1)) / scale, heel=math.degrees(p[5]), pitch=math.degrees(p[6]),
                position=p[:3], focal=math.exp(p[4]),
                hull_px=[c.project(put(p, q)) for q in (edge, keel)])


if __name__ == "__main__":
    if "--rescan" in sys.argv:
        OUTLINE[:] = rescan()
        print("OUTLINE =", OUTLINE)
    r = solve(hobie16.build("upwind", crew=False))
    print("ends of the hull, px:", r["points"])
    print("top of the lip and keel line, model below (+) or above the photograph's:", (r["outline_rms_m"] * 1000).round(0), "mm rms")
    for name, e in zip(("lip ", "keel"), r["outline_px"]):
        print("   ", name, "bow to stern, mm", (e / (968 / 5.055) * 1000).round(0).astype(int).tolist())
    print(f"heel {r['heel']:.1f}, pitch {r['pitch']:.1f} deg; camera {np.round(r['position'], 1)} m, focal length {r['focal']:.0f} px")
    if "--figure" in sys.argv:
        from PIL import Image, ImageDraw
        im = Image.open(FILE).convert("RGB").resize((2550, 3296))
        d = ImageDraw.Draw(im)
        for q in r["hull_px"]:
            d.line([tuple(2 * v) for v in q], fill=(255, 0, 160), width=3)
        im.crop((80, 2300, 2300, 3000)).save(sys.argv[sys.argv.index("--figure") + 1])
