"""The 280 Outrage's shape from the two pictures in the builder's 2020 specification sheet: a plan view, to scale, and a
photograph of the boat running, taken from off her port quarter.

The plan is scaled by the published length; its beam then comes out within 0.5 % of the published one. Deck fittings seen in
both pictures (rod holders, cleats and hatch hinges, on both sides) place the photograph's camera relative to the boat, and
give the height of the sheer along her. The heights are then tied to the waterline by the published bridge clearance (the
top of the radar, 3.04 m). The rail, the stem and the hardtop are read by sight lines from that camera.

Points are pixels of the sheet's own images (pdfimages -j; the plan 869 x 341, the photograph 1322 x 699). The sheet may
not be redistributed; the points below are all the script needs.

python sources/measurements/outrage280_from_spec_sheet.py
"""
import numpy as np
from scipy.optimize import least_squares

LOA, BEAM, RADAR_TOP = 8.53, 2.84, 3.04
STERN, BOW, CENTRE = 89.5, 839.0, 167.8                  # plan: platform edge, stem, centreline
K = LOA / (BOW - STERN)                                  # m per plan pixel

# plan: [x, port edge y, starboard edge y] of the hull's outline
OUTLINE = [[96, 51.5, 285.5], [108, 48.5, 288.0], [150, 45.5, 290.5], [200, 43.5, 292.5], [300, 42.5, 293.5], [400, 42.5, 293.5],
           [500, 42.5, 293.0], [550, 43.0, 292.5], [600, 45.5, 290.5], [650, 51.5, 284.5], [700, 61.5, 275.0], [750, 79.5, 256.0], [775, 92.5, 243.5],
           [800, 113.5, 223.0], [820, 133.8, 202.0], [830, 147.0, 189.5], [836, 157.5, 178.5]]

# fittings on the gunwale and foredeck: plan pixel, photograph pixel
FITTINGS = {"port cleat amidships": ((459.5, 50), (622, 488)), "port pull-up": ((386, 55), (708, 493)),
            "port rod holder 1": ((347, 63), (754, 489)), "port rod holder 2": ((290, 64), (822, 495)),
            "port rod holder 3": ((234, 64), (888, 502)), "port oblong": ((213, 64), (912, 504)),
            "starboard rod holder 2": ((290, 272), (801, 378)), "starboard rod holder 3": ((234, 272), (866, 385)),
            "starboard oblong": ((213, 272), (890, 387)),
            "port bow holder": ((737, 103), (283, 440)), "starboard bow holder": ((737, 234), (280, 366)),
            "hinge aft": ((761, 135), (255, 420)), "hinge forward": ((779, 135), (233, 419)),
            "hatch latch": ((772, 196), (242, 385)), "stem head": ((839, 168), (158, 409))}
RADAR = (623, 243)                                       # centre of the top of the radar's dome, on the centreline
# read by sight line, once the camera is known (photograph pixels)
RAIL = [[163, 414], [200, 436], [250, 456], [300, 471], [350, 480], [400, 487], [500, 499], [600, 506], [700, 516], [800, 526], [900, 541],
        [950, 550]]                                      # the rub rail, on the hull's side
STEM = [[163, 416], [200, 453], [225, 482], [250, 504], [275, 522], [300, 537], [325, 551]]     # the stem's silhouette
HARDTOP = {"front": (530, 285), "aft": (808, 315), "near edge": (700, 351), "far edge": (690, 249)}
# single points: photograph pixel, and the y (m to port, from the plan) of the plane they lie in
POINTS = {"helmsman_eye": ((713, 360), 0.30), "windscreen_foot": ((560, 398), 0.30), "windscreen_top": ((600, 345), 0.50),
          "seat_back_top": ((785, 395), 0.40), "cowl_top": ((1090, 462), 0.373), "far_cowl_top": ((1085, 420), -0.39)}
SOLE_HATCH = ((240, 232), (858, 479))                    # a round hatch on the cockpit sole: plan, photograph
PLATFORM = (1048, 545)                                   # after corner of the platform's top, port
TRANSOM_TOP = (960, 548)                                 # where the rail turns down to the platform


def plan(p):
    """Metres: x forward of the platform's edge, y to port."""
    return np.array([(p[0] - STERN) * K, (CENTRE - p[1]) * K])


def half_breadth():
    o = np.array(OUTLINE, float)
    return np.column_stack([(o[:, 0] - STERN) * K, (o[:, 2] - o[:, 1]) / 2 * K])


class Camera:
    def __init__(self, v):                               # position, look angles, log focal length (px)
        self.c, (yaw, pitch, roll), self.f = v[:3], v[3:6], np.exp(v[6])
        fwd = np.array([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), np.sin(pitch)])
        right = np.array([np.sin(yaw), -np.cos(yaw), 0.0])
        up = np.cross(right, fwd)
        self.r, self.u = np.cos(roll) * right + np.sin(roll) * up, np.cos(roll) * up - np.sin(roll) * right
        self.d = fwd

    def px(self, p):
        q = np.asarray(p, float) - self.c
        w = q @ self.d
        return np.stack([661 + self.f * (q @ self.r) / w, 349.5 - self.f * (q @ self.u) / w], -1)

    def ray(self, p):
        v = self.d + (p[0] - 661) / self.f * self.r + (349.5 - p[1]) / self.f * self.u
        return v / np.linalg.norm(v)

    def on_plane(self, p, axis, value):
        v = self.ray(p)
        return self.c + v * (value - self.c[axis]) / v[axis]


KNOTS = np.array([1.2, 4.0, 6.0, 7.4, 8.53])            # the deck's height is a curve through these stations


def solve(drop=()):
    from scipy.interpolate import PchipInterpolator
    names = [n for n in FITTINGS if n not in drop]
    XY = np.array([plan(FITTINGS[n][0]) for n in names])
    UV = np.array([FITTINGS[n][1] for n in names], float)

    def unpack(v):
        return Camera(v[:7]), PchipInterpolator(KNOTS, v[7:12]), v[12]

    def res(v):
        cam, z, xr = unpack(v)
        e = (cam.px(np.column_stack([XY, z(XY[:, 0])])) - UV).ravel()
        e = np.r_[e, cam.px(np.array([xr, 0, RADAR_TOP])) - RADAR]
        # two weak conditions: a sheer without kinks (its slope changes by about 0.05 between stations), and the lens,
        # which so distant a view hardly shows
        bend = np.diff(np.diff(v[7:12]) / np.diff(KNOTS))
        return np.r_[e, bend / 0.05, 0.05 * (v[6] - np.log(3000.0))]
    best = None
    for f in (1500.0, 3000.0, 6000.0):
        d = f / 105.0                                    # about 105 px/m
        v0 = np.r_[4.0, d * 0.98, 2.0 + 0.2 * d, -np.pi / 2, -0.2, 0, np.log(f), 1.0, 1.1, 1.2, 1.35, 1.45, 5.0]
        s = least_squares(res, v0, x_scale=np.r_[1, 5, 1, .1, .1, .1, .3, np.ones(6)], max_nfev=4000)
        if best is None or s.cost < best.cost:
            best = s
    cam, z, xr = unpack(best.x)
    r = res(best.x)[:2 * len(names)].reshape(-1, 2)
    return cam, z, dict(rms_px=float(np.sqrt((r**2).sum(1).mean())), miss=dict(zip(names, np.linalg.norm(r, axis=1).round(1))), radar_x=float(xr))


def on_side(cam, p, hb):
    """Where a sight line meets the hull's port side, y = half_breadth(x): (x, y, z)."""
    from scipy.interpolate import PchipInterpolator
    B = PchipInterpolator(hb[:, 0], hb[:, 1], extrapolate=True)
    v, y = cam.ray(p), 1.3
    for _ in range(100):
        q = cam.c + v * (y - cam.c[1]) / v[1]
        y = 0.5 * y + 0.5 * float(np.clip(B(np.clip(q[0], 0, LOA)), 0, 1.5))
    return q


def result(drop=()):
    cam, z, info = solve(drop)
    hb = np.vstack([half_breadth(), [LOA, 0.0]])
    top = {k: cam.on_plane(p, 1, 0.0) for k, p in HARDTOP.items() if k in ("front", "aft")}
    ztop = 2.60
    edges = {k: cam.on_plane(HARDTOP[k], 2, ztop - dz) for k, dz in (("near edge", 0.12), ("far edge", 0.0))}
    at = {k: cam.on_plane(p, 1, y) for k, (p, y) in POINTS.items()}
    sole = cam.on_plane(SOLE_HATCH[1], 1, plan(SOLE_HATCH[0])[1])[2]
    return dict(points=at, sole=sole, camera=cam, info=info, half_breadth=hb, deck_height=np.column_stack([KNOTS, z(KNOTS)]),
                rail=np.array([on_side(cam, p, hb) for p in RAIL]), stem=np.array([cam.on_plane(p, 1, 0.0) for p in STEM]),
                hardtop=top | edges, platform=cam.on_plane(PLATFORM, 1, 1.2), transom_top=on_side(cam, TRANSOM_TOP, hb))


if __name__ == "__main__":
    np.set_printoptions(precision=3, suppress=True)
    r = result()
    c = r["camera"]
    print("beam from the plan", round(2 * r["half_breadth"][:, 1].max(), 3), "published", BEAM)
    print("camera", c.c, "focal px", round(c.f), "fit rms", round(r["info"]["rms_px"], 2), "px;", r["info"]["miss"], "radar x", round(r["info"]["radar_x"], 2))
    for k in ("half_breadth", "deck_height", "rail", "stem", "hardtop", "platform", "transom_top", "points", "sole"):
        print(k, r[k], sep="\n")
