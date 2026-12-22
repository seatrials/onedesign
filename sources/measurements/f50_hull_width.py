"""Width and spacing of the F50's hulls, from three near end-on photographs whose zoom is known.

Points on each hull's centreplane (the stem's lower corner, the board and the rudder where they leave the hull) fix the
cameras. The half width is then read at three stations:
  transom   the hull's visible edge beside the rudder, on all three photos;
  band      the front and back edges of the red band round the Japanese boat's bows, taken where they stand furthest from
            the centreplane. Two photos, one from each side, show it on both sides of both hulls: four views, from 8 to
            12 degrees off the bow, so its distance from the bow and the half width there come out separately.
The band is taken to be the same on both sides and both hulls, and the hull 0.95 as wide at its front edge as at its back
(0.90 to 1.00 changes little). Where the lowered boards leave the hull is fitted too. The scale is held by the published
hull.beam_platform (8.47 m, AC50): end-on, the hull's length and the lens fix it poorly.

Left out of the result: the Japanese boat's raised board, which leaves the hull along its curved part, and the American
photo, whose crop makes its zoom less sure and which has no band. Both are in the table below, to show what they do.

python sources/measurements/f50_hull_width.py
"""
import numpy as np
from scipy.optimize import least_squares

from onedesign import spec
from onedesign.render import Camera

SENSOR_MM = 35.9                       # Sony A7R III, long side; the photos were exported 3000 px wide
F = spec.load("f50")
LOA, BEAM = F.q("hull.loa"), F.q("hull.beam_platform")
KEEL = np.array(F.lines_raw["profile"]["keel_line"], float)
X_KEEL, Z_KEEL = (KEEL[:, 0] - 31.5) / 360.5 * LOA, (518 - KEEL[:, 1]) / 360.5 * LOA

# name -> (u, v) in the full-size photo. s, p: starboard, port hull; edge: the hull's outline at the transom; front,
# back: the red band's edges (only their u is used). side: which side of the boat the photo is taken from (1: port).
PHOTOS = {
    "usa_1": dict(lens=282, sigma=0.02, size=(3000, 1958), side=1, points={     # trimmed a little in height: zoom less sure
        "s_stem": (248, 1371), "s_board": (627, 1448), "s_rudder": (1006, 1431), "s_edge": (1068, 1340),
        "p_stem": (1857, 1341), "p_board": (2194, 1402), "p_rudder": (2466, 1380), "p_edge": (2519, 1289)}),
    "jpn_1": dict(lens=374, sigma=0.005, size=(3000, 2001), side=1, points={
        "s_stem": (657, 1589), "s_board": (850, 1605), "s_rudder": (1065, 1548), "s_edge": (1108, 1480),
        "p_stem": (1992, 1507), "p_board": (2143, 1523), "p_rudder": (2306, 1468), "p_edge": (2346, 1405),
        "s_front": (801, 1530), "s_back": (845, 1510), "p_front": (2114, 1450), "p_back": (2148, 1425)}),
    "jpn_2": dict(lens=266, sigma=0.005, size=(3000, 2001), side=-1, points={
        "s_stem": (771, 1362), "s_board_le": (567, 1369), "s_edge": (355, 1219),
        "p_stem": (2206, 1359), "p_board_le": (1956, 1360),
        "s_front": (627, 1290), "s_back": (585, 1270), "p_front": (2025, 1290), "p_back": (1969, 1265)}),
}
SHARED = ("centre", "rudder", "b_transom", "x_front", "b_front", "x_back", "b_back", "x_board", "y_board")
START = [3.95, F.q("rudder.x"), 0.22, 11.2, 0.25, 9.7, 0.26, F.q("board.x"), 0.0]
NS = len(SHARED)
HEIGHT = dict(edge=0.6, front=0.4, back=0.55)          # of the points read, above the hull's bottom


def keel(x):
    return float(np.interp(x, X_KEEL, Z_KEEL))


def camera(q, n):
    return Camera(np.array(q[:3]), q[3], q[4], q[5], float(np.exp(q[6])), *PHOTOS[n]["size"])


def predict(cam, side, name, S):
    c, xr, bt, xf, bf, xb, bb, xd, yd = S
    y0, what = (c if name[0] == "p" else -c), name[2:]
    if what in HEIGHT:
        x, b = dict(edge=(0.0, bt), front=(xf, bf), back=(xb, bb))[what]
        return cam.project([[x, y0 + side * b, keel(x) + HEIGHT[what]]])[0]
    x = {"stem": 14.95, "board": xd, "board_le": xd + F.q("board.chord") / 2, "rudder": xr}[what]
    if what.startswith("board"):
        y0 += yd if name[0] == "p" else -yd            # outboard of the hull's centreplane
    return cam.project([[x, y0, keel(x)]])[0]


def points_resid(q, n, pts, S):
    cam, r = camera(q, n), []
    for k, uv in pts.items():
        d = predict(cam, PHOTOS[n]["side"], k, S) - uv
        r += [d[0]] if k[2:] in HEIGHT else list(d)
    return np.array(r)


JPN = ("jpn_1", "jpn_2")
RAISED = "jpn_1:p_board"


def fit(names=JPN, drop=(RAISED,), jitter=0.0, rng=None, beam=BEAM, zoom=1.0, rudder_sigma=0.05, width=None, board=True, fair=0.95):
    """drop: point names left out, as 'jpn_1:s_front'. width: hold the half width at the band's back edge to width / 2."""
    pts = {n: {k: np.array(v, float) + (rng.normal(0, jitter, 2) if jitter else 0)
               for k, v in PHOTOS[n]["points"].items() if f"{n}:{k}" not in drop} for n in names}
    f0 = {n: PHOTOS[n]["lens"] / SENSOR_MM * 3000 for n in names}
    start = list(START)
    for n in names:
        best, u = None, [p[0] for p in pts[n].values()]
        d = 8.5 * f0[n] / (max(u) - min(u)) + 5
        for a in np.radians([9, 15]) * PHOTOS[n]["side"]:
            q = [7 + d * np.cos(a), d * np.sin(a), 3.0, a - np.pi * np.sign(a), 0.0, 0.0, np.log(f0[n])]
            s = least_squares(lambda q: np.r_[points_resid(q, n, pts[n], START), (q[6] - np.log(f0[n])) / 0.005 * 4], q,
                              x_scale="jac", max_nfev=60)
            if best is None or s.cost < best.cost:
                best = s
        start += list(best.x)

    def resid(p):
        S, r = p[:NS], []
        for i, n in enumerate(names):
            q = p[NS + 7 * i:NS + 7 + 7 * i]
            r += [points_resid(q, n, pts[n], S), [(q[6] - np.log(f0[n])) / (PHOTOS[n]["sigma"] * zoom) * 4]]
        r.append([(S[1] - F.q("rudder.x")) / rudder_sigma * 4])
        if not board:
            r.append([(S[7] - START[7]) / 0.01 * 4, S[8] / 0.005 * 4])
        if fair:                                                     # the half width at the front edge over that at the back
            r.append([(S[4] - fair * S[6]) / 0.002 * 4])
        if beam:
            r.append([(2 * (S[0] + S[6]) - beam) / 0.005 * 4])       # widest near the band's back edge
        if width:
            r.append([(S[6] - width / 2) / 0.001 * 4])
        return np.concatenate(r)
    s = least_squares(resid, start, x_scale="jac", max_nfev=80)
    out = dict(zip(SHARED, s.x[:NS]))
    out["rms"] = {n: float(np.sqrt((points_resid(s.x[NS + 7 * i:NS + 7 + 7 * i], n, pts[n], s.x[:NS])**2).mean()))
                  for i, n in enumerate(names)}
    out["cameras"] = {n: s.x[NS + 7 * i:NS + 7 + 7 * i] for i, n in enumerate(names)}
    out["cost"] = float(s.cost)
    return out


def result():
    """Hull widths (whole, m) at the transom and at the band's edges, and where those are (m from the transom)."""
    r = fit()
    return dict(transom=2 * r["b_transom"], front=(r["x_front"], 2 * r["b_front"]), back=(r["x_back"], 2 * r["b_back"]), fit=r)


if __name__ == "__main__":
    def show(t, r):
        print("%-34s width: transom %.2f, x %.1f: %.2f, x %.1f: %.2f | centre %.2f rudder %.2f board x %.2f out %.2f cost %.0f rms px %s" % (
            t, 2 * r["b_transom"], r["x_front"], 2 * r["b_front"], r["x_back"], 2 * r["b_back"], r["centre"], r["rudder"],
            r["x_board"], r["y_board"], r["cost"], {k: round(v, 1) for k, v in r["rms"].items()}))
    ALL = tuple(PHOTOS)
    show("result", fit())
    show("beam 8.60", fit(beam=8.6))
    show("beam 8.35", fit(beam=8.35))
    show("zoom freer", fit(zoom=4))
    show("rudder free", fit(rudder_sigma=5))
    show("front and back edge apart", fit(fair=None))
    for h, t in (("s", "starboard"), ("p", "port")):
        o = "ps"[h == "p"]
        show(f"band on the {t} hull only", fit(drop=[RAISED] + [f"{n}:{o}_{e}" for n in JPN for e in ("front", "back")]))
    show("no boards", fit(drop=[f"{n}:{h}_{b}" for n in JPN for h in "sp" for b in ("board", "board_le")]))
    show("with the raised board", fit(drop=()))
    show("with the American photo", fit(names=ALL))
    show("  and its zoom free", fit(names=ALL, zoom=20))
    for w in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        show("held to %.2f" % w, fit(width=w))
    for n, q in fit()["cameras"].items():
        print(n, "camera", np.round(q[:3], 1).tolist(), "bearing off the bow %.1f deg, roll %.1f deg" % (
            np.degrees(np.arctan2(q[1], q[0] - 7)), np.degrees(q[5])))
    rng = np.random.default_rng(0)
    p = np.array([[r[k] for k in SHARED] for r in (fit(jitter=2, rng=rng) for _ in range(30))])
    print("points moved by 2 px: spread of the widths %s m" % np.round(2 * p[:, [2, 4, 6]].std(0), 3))
