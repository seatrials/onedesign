"""Width and spacing of the F50's hulls, from three near end-on photographs whose zoom is known.

Points on each hull's centreplane (the stem's lower corner, the board and the rudder where they leave the hull) fix the
camera; the hull's visible edge near the transom then gives the half width there. End-on, a longer boat and a boat turned
further look nearly alike, so hull.loa and the lens fix the scale poorly: the fit is made with and without the published
hull.beam_platform (8.47 m, AC50).

python sources/measurements/f50_hull_width.py
"""
import numpy as np
from scipy.optimize import least_squares

from onedesign import spec
from onedesign.render import Camera

SENSOR_MM = 35.9                       # Sony A7R III, long side; the photos were exported 3000 px wide
F = spec.load("f50")
LOA = F.q("hull.loa")
KEEL = np.array(F.lines_raw["profile"]["keel_line"], float)
X_KEEL, Z_KEEL = (KEEL[:, 0] - 31.5) / 360.5 * LOA, (518 - KEEL[:, 1]) / 360.5 * LOA
HB = np.array(F.q("hull.half_breadth"))

# name -> (u, v) in the full-size photo. s, p: starboard, port hull; edge: the hull's outline near the transom.
PHOTOS = {
    "usa_1": dict(lens=282, sigma=0.02, size=(3000, 1958), side=1, points={     # trimmed a little in height: zoom less sure
        "s_stem": (248, 1371), "s_board": (627, 1448), "s_rudder": (1006, 1431), "s_edge": (1068, 1340),
        "p_stem": (1857, 1341), "p_board": (2194, 1402), "p_rudder": (2466, 1380), "p_edge": (2519, 1289)}),
    "jpn_1": dict(lens=374, sigma=0.005, size=(3000, 2001), side=1, points={
        "s_stem": (657, 1589), "s_board": (850, 1605), "s_rudder": (1065, 1548), "s_edge": (1108, 1480),
        "p_stem": (1992, 1507), "p_board": (2143, 1523), "p_rudder": (2306, 1468), "p_edge": (2346, 1405)}),
    "jpn_2": dict(lens=266, sigma=0.005, size=(3000, 2001), side=-1, points={
        "s_stem": (771, 1362), "s_board_le": (567, 1369), "s_edge": (355, 1219),
        "p_stem": (2206, 1359), "p_board_le": (1956, 1360)}),
}
X_AFT = np.linspace(0, 6, 61)


def predict(cam, side, name, c, w, x_rudder):
    y0, what = (c if name[0] == "p" else -c), name[2:]
    if what == "edge":                                 # the outline: the extreme point of the after hull on that side
        b, z = w / 2 * np.interp(X_AFT / LOA, HB[:, 0], HB[:, 1]), np.interp(X_AFT, X_KEEL, Z_KEEL) + 0.6
        uv = cam.project(np.c_[np.r_[X_AFT, X_AFT], np.r_[y0 + b, y0 - b], np.r_[z, z]])
        return uv[np.argmax(side * uv[:, 0])]
    x = {"stem": 14.95, "board": F.q("board.x"), "board_le": F.q("board.x") + F.q("board.chord") / 2, "rudder": x_rudder}[what]
    return cam.project([[x, y0, np.interp(x, X_KEEL, Z_KEEL)]])[0]


def fit(names=tuple(PHOTOS), jitter=0.0, rng=None, rudder_sigma=0.05, beam=None, width=None, start=None, zoom=1.0):
    pts = {n: {k: np.array(v, float) + (rng.normal(0, jitter, 2) if jitter else 0)
               for k, v in PHOTOS[n]["points"].items()} for n in names}
    f0 = {n: PHOTOS[n]["lens"] / SENSOR_MM * 3000 for n in names}
    given, start = start, [3.8, 0.9, F.q("rudder.x")]
    for n in names if given is None else ():
        best = None                                    # start: the direction that best explains the points, by scan
        u = [p[0] for p in pts[n].values()]
        d = 8.5 * f0[n] / (max(u) - min(u)) + 5
        for a in np.radians([8, 16, 26]) * PHOTOS[n]["side"]:
            q = [7 + d * np.cos(a), d * np.sin(a), 3.0, a - np.pi * np.sign(a), 0.0, 0.0, np.log(f0[n])]
            s = least_squares(lambda q: one(q, n, pts[n], f0[n], start[:3]), q, x_scale="jac", max_nfev=60)
            if best is None or s.cost < best.cost:
                best = s
        start += list(best.x)

    def resid(p):
        r = [one(p[3 + 7 * i:10 + 7 * i], n, pts[n], f0[n], p[:3], zoom) for i, n in enumerate(names)]
        r.append([(p[2] - F.q("rudder.x")) / rudder_sigma * 4])
        if beam:
            r.append([(2 * p[0] + p[1] - beam) / 0.005 * 4])
        if width:
            r.append([(p[1] - width) / 0.002 * 4])
        return np.concatenate(r)
    s = least_squares(resid, start if given is None else given, x_scale="jac", max_nfev=80)
    return s.x[:3], s, resid


def camera(q, n):
    return Camera(np.array(q[:3]), q[3], q[4], q[5], float(np.exp(q[6])), *PHOTOS[n]["size"])


def one(q, n, pts, f0, shared, zoom=1.0):
    cam, r = camera(q, n), []
    for k, uv in pts.items():
        d = predict(cam, PHOTOS[n]["side"], k, *shared) - uv
        r += [d[0]] if k.endswith("edge") else list(d)
    return np.r_[r, (q[6] - np.log(f0)) / (PHOTOS[n]["sigma"] * zoom) * 4]


def rms(sol, names=tuple(PHOTOS)):
    """Over the photo points only, px, for each photo."""
    out = {}
    for i, n in enumerate(names):
        q = sol.x[3 + 7 * i:10 + 7 * i]
        e = one(q, n, PHOTOS[n]["points"], np.exp(q[6]), sol.x[:3])[:-1]
        out[n] = float(np.sqrt((e**2).mean()))
    return out


def result():
    """Hull width with the published beam."""
    p, s, _ = fit(beam=F.q("hull.beam_platform"))
    return dict(centre_y=p[0], width=p[1], solution=s)


if __name__ == "__main__":
    r = result()
    x0, B = r["solution"].x, F.q("hull.beam_platform")
    show = lambda t, s: print("%-34s centre %.3f width %.3f beam %.3f rudder %.2f  rms px %s  zoom %s" % (
        t, *s.x[:2], 2 * s.x[0] + s.x[1], s.x[2], {k: round(v, 1) for k, v in rms(s).items()},
        [round(float(np.exp(s.x[9 + 7 * i]) * SENSOR_MM / 3000)) for i in range(3)]))
    show("published beam", r["solution"])
    show("beam free", fit(start=x0)[1])
    show("published beam, zoom free", fit(start=x0, beam=B, zoom=20)[1])
    show("published beam, rudder free", fit(start=x0, beam=B, rudder_sigma=5)[1])
    for w in (0.6, 0.75, 0.9, 1.05):
        show("published beam, width %.2f" % w, fit(start=x0, beam=B, width=w)[1])
    for i, n in enumerate(PHOTOS):
        q = x0[3 + 7 * i:10 + 7 * i]
        cam = camera(q, n)
        depth = float((np.array([7.0, 0, 1]) - cam.position) @ cam.R[2])
        print(n, "camera", np.round(q[:3], 1).tolist(), "bearing off the bow %.1f deg, depth %.0f m, roll %.1f deg" % (
            np.degrees(np.arctan2(q[1], q[0] - 7)), depth, np.degrees(q[5])))
    rng = np.random.default_rng(0)
    p = np.array([fit(jitter=4, rng=rng, beam=B, start=x0)[0] for _ in range(10)])
    print("points moved by 4 px: spread of width %.3f m" % p[:, 1].std())
