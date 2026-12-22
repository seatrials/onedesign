"""Mast bend and boom droop of an ILCA 7 in light air, from a photograph with a known lens.

Photo: sources/ilca7/commons_laser_1_e5900.jpg, Nikon E5900 at 19.1 mm (EXIF), sensor 7.18 mm over 2592 px. It has been
cropped (1836 x 2238 of 1944 x 2592) and where is not recorded, so the zoom may shift by 5%. Port tack, seen from the port
quarter. The camera comes from the hull and the mast's foot; the bend is taken as fore and aft, height squared.

python sources/measurements/ilca7_bend_from_laser_1_photo.py
"""
import numpy as np
from scipy.optimize import least_squares

from onedesign import photomatch as pm, spec
from onedesign.boats import ilca7
from onedesign.render import Camera

SIZE, FOCAL = (1836, 2238), 19.1 / 7.18 * 2592
HULL = {"stem_head": (558, 1762), "transom_top_port": (1456, 1914), "transom_top_stbd": (1586, 1906), "mast_deck": (829, 1800)}
MAST = np.array([[1188, 296], [1176, 320], [1153, 380], [1133, 440], [1036, 720], [1013, 800], [984, 900], [962, 980],
                 [901, 1260], [893, 1300], [876, 1400], [861, 1500], [852, 1560], [842, 1620]], float)    # front edge
GOOSENECK, BOOM_END = (852, 1646), (1576, 1777)
H = 5.805                                  # mast above the deck, magnander_2022 Table 5.8


def fit(focal=FOCAL, sigma=0.05, jitter=0, rng=None, sag=0.0):
    P = pm.points(ilca7.build("upwind", crew=False))
    X = np.array([P[k] for k in HULL])
    uv, mast = np.array(list(HULL.values()), float), MAST.copy()
    if jitter:
        uv, mast[:, 0] = uv + rng.normal(0, jitter, uv.shape), mast[:, 0] + rng.normal(0, jitter, len(mast))
    s = np.linspace(0, 1, 60)

    def curve(rake, B):
        return P["mast_deck"] + np.c_[-np.tan(rake) * s * H - B * s**2, -sag * s**2, s * H]

    def cam(p):
        return Camera(p[:3], p[3], p[4], p[5], np.exp(p[6]), *SIZE)

    def resid(p):
        q = cam(p).project(curve(p[7], p[8]))[::-1]
        m = np.interp(mast[:, 1], q[:, 1], q[:, 0]) - 7 - mast[:, 0]              # 7 px: axis to front edge
        top = q[0, 1] - 296
        return np.r_[(cam(p).project(X) - uv).ravel(), m, top, (p[6] - np.log(focal)) / sigma * 4, (p[7] - RAKE) / np.radians(1) * 4]
    best = None
    for a in np.radians([95, 110, 125, 140]):
        d = 4 / 900 * focal
        s0 = np.r_[2 + d * np.cos(a), d * np.sin(a), 2, a - np.pi, 0.05, 0, np.log(focal), RAKE, 0.3]
        r = least_squares(resid, s0, x_scale="jac", max_nfev=200)
        best = r if best is None or r.cost < best.cost else best
    return best, cam(best.x), P, resid(best.x)


def boom(c, length=2.70):
    """Droop below the boat's own horizontal and swing off the centreline, from the boom's two ends."""
    P = pm.points(ilca7.build("upwind", crew=False))
    g = np.array([P["mast_deck"][0] - 0.06, 0, P["boom_end"][2]])
    f = lambda q: np.r_[c.project(g + [0, 0, q[0]])[0] - GOOSENECK, c.project(
        g + [0, 0, q[0]] + length * np.array([-np.cos(q[1]) * np.cos(q[2]), -np.sin(q[1]) * np.cos(q[2]), -np.sin(q[2])]))[0] - BOOM_END]
    r = least_squares(f, [0, 0.2, 0.05])
    return np.degrees(r.x[2]), np.degrees(r.x[1]), np.sqrt((r.fun**2).mean())


RAKE = np.radians(spec.load("ilca7").q("rig.mast_rake"))

if __name__ == "__main__":
    r, c, P, e = fit()
    print("hull points off by px", e[:8].round(1).tolist(), "\nmast px", e[8:22].round(1).tolist())
    print("camera", c.position.round(1).tolist(), "zoom/EXIF %.3f, rake %.1f deg, bend %.2f m" % (c.focal_px / FOCAL, np.degrees(r.x[7]), r.x[8]))
    print("boom droop %.1f deg, swing %.1f deg (rms %.1f px)" % boom(c))
    for z in (0.95, 1.05):
        r, c, _, e = fit(focal=FOCAL * z, sigma=0.002)
        print("zoom x %.2f: bend %.2f m, droop %.1f, rms %.1f px" % (z, r.x[8], boom(c)[0], np.sqrt((e[:22]**2).mean())))
    for g in (0.1, 0.2):
        r, c, _, e = fit(sag=g)
        print("if the masthead also sags %.1f m to leeward: bend %.2f m, rms %.1f px" % (g, r.x[8], np.sqrt((e[:22]**2).mean())))
    rng = np.random.default_rng(0)
    B = [(lambda q: (q[0].x[8], *boom(q[1])[:2]))(fit(jitter=3, rng=rng)) for _ in range(8)]
    print("spread with 3 px reading errors: bend %.2f m, droop %.1f, swing %.1f deg" % tuple(np.std(B, axis=0)))
