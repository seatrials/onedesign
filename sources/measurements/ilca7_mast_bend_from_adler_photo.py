"""How far does an ILCA 7 mast bend when sailing upwind? Measured on a photograph.

Photo: sources/ilca7/commons_adler_2019_02.jpg, uncropped 4608 x 3456, Nikon L830 at 136 mm (765 mm equivalent, EXIF),
the boat almost exactly side on and about 60 m or more away, so the view is close to a parallel projection and the
mast's fore-and-aft shape can be read directly. Pixels are in the crop that starts at (1800, 950) of the photo; the
mast's front edge was read by eye at 4x, about 1 to 2 px each.

Bend = distance of the masthead aft of the straight line that continues the mast's direction at the deck, the same
definition as the model's controls.main.mast_bend. The scale is the mast's own length above the deck (5.805 m,
sources/ilca7/magnander_2022_msc.pdf, Table 5.8). The LOA (4.23 m) gives a second scale as a check.
"""
import numpy as np

FRONT = np.array([[644, 90], [679, 200], [726, 350], [770, 500], [812, 650], [847, 800], [879, 950], [902, 1100],
                  [927, 1250], [937, 1340], [948, 1420], [952, 1490]], float)      # x, y down
DECK_Y = 1512.0
TOP = (640.0, 82.0)
STERN, BOW = (152.0, 1525.0), (1277.0, 1530.0)
BOOM = (np.array([178.0, 1489.0]), np.array([925.0, 1385.0]))                      # aft end, gooseneck
# full-size mast loaded in the workshop: height above the deck, deflection (m), mean of five tests (Table 5.8)
BENCH = np.array([[0, 0], [1.25, 0.0160], [2.5, 0.0455], [4.153, 0.1201], [5.805, 0.2243]])


def bend(power=2.0):
    x, h = FRONT[:, 0], DECK_Y - FRONT[:, 1]
    H = DECK_Y - TOP[1]
    A = np.c_[np.ones_like(h), h / H, (h / H) ** power]
    c, *_ = np.linalg.lstsq(A, x, rcond=None)
    res = x - A @ c
    s = np.linspace(0, 1, 400)
    X, Y = A[:0], s * H
    X = c[0] + c[1] * s + c[2] * s**power
    arc = np.hypot(np.diff(X), np.diff(Y)).sum()
    scale = 5.805 / arc
    return dict(bend_m=-c[2] * scale, lean_at_deck_deg=float(np.degrees(np.arctan(-c[1] / H))), rms_px=float(res.std()),
                m_per_px=scale, m_per_px_from_loa=4.23 / np.hypot(BOW[0] - STERN[0], BOW[1] - STERN[1]))


if __name__ == "__main__":
    for p in (1.8, 2.0, 2.2):
        print("shape h^%.1f:" % p, {k: round(v, 4) for k, v in bend(p).items()})
    d = BOOM[1] - BOOM[0]
    print("boom droops aft by %.1f deg in the image" % np.degrees(np.arctan2(-d[1], d[0])))
    u = BENCH[1:, 0] / BENCH[-1, 0]
    print("bench curve as a fraction of the tip:", (BENCH[1:, 1] / BENCH[-1, 1]).round(3).tolist(), " u^2:", (u**2).round(3).tolist())
