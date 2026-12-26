"""The Hobie 16's shape from two of the builder's own drawings.

1. The side view on page 1 of Hobie Cat Europe's assembly manual (rev. 12/2015). It is vector art, so the points below are
   its own coordinates (pdftocairo -svg; page points, y down, bow to the right), not a tracing. Only the hull's length sets
   its scale. Everything else then checks it: the mast, the sails' edges and all eight battens.
2. The front view and plan of the 1971 brochure (page 4), the only public drawings found that show the hulls' breadth and
   section. Points are pixels of the scanned page (pdfimages; 1275 x 1647). This drawing's axes do NOT share a scale (its length
   over beam is 8 % off the published one), so each axis is scaled on its own published dimension, and its heights are used
   only as fractions of the hull's depth.

Neither document says it may be redistributed; the points below are all the script needs.

python sources/measurements/hobie16_from_drawings.py
"""
import math

import numpy as np

LOA, BEAM = 16 * 0.3048 + 7 * 0.0254, 7 * 0.3048 + 11 * 0.0254           # 16 ft 7 in, 7 ft 11 in

# ------------------------------------------------------------------ 1. side view, page points [x, y]
STERN, BOW, KEEL = 153.0, 459.4, 708.4                                    # transom, tip of the bow, lowest point of the keel line
KEEL_LINE = [[153.0, 686.8], [170.8, 692.0], [190.8, 696.5], [215.0, 700.0], [239.8, 702.9], [275.0, 706.2], [317.3, 708.4],
             [337.9, 708.4], [358.9, 707.5], [383.1, 706.5], [401.8, 704.9], [420.2, 701.7], [435.0, 697.8], [444.1, 694.9],
             [449.6, 690.7], [453.4, 685.8], [456.0, 679.1], [458.3, 670.7]]
# underside of the lip round the deck
GUNWALE = [[155.3, 673.3], [251.4, 679.4], [306.0, 679.7], [361.1, 679.1], [409.9, 676.8], [441.5, 673.3], [458.3, 670.7]]
DECK_TOP = [[154.3, 671.0], [192.4, 673.3], [218.0, 675.9], [297.9, 677.1], [339.9, 676.8], [402.2, 674.6], [429.8, 672.2],
            [455.4, 667.1]]                                               # top of the lip, with the bumps at the pylons left out
RUDDER = [[139.2, 678.4], [137.9, 700.7], [139.5, 720.0], [143.0, 725.5], [147.2, 724.9], [150.8, 715.9], [152.4, 697.8],
          [149.5, 683.3], [145.0, 679.1]]
MAST = {"foot": [334.2, 658.5], "top": [299.0, 165.3], "fore": [[333.1, 579.0], [324.0, 458.7]], "aft": [[326.9, 579.0], [317.9, 458.7]]}
MAIN = [[329.2, 623.0], [167.0, 614.9], [168.7, 568.8], [171.8, 519.8], [176.1, 475.0], [181.6, 427.7], [189.8, 379.5], [195.8, 354.2],
        [203.2, 329.2], [212.6, 305.1], [222.1, 278.0], [238.0, 246.2], [247.9, 224.2], [272.4, 192.8], [291.4, 172.2], [296.5, 172.2]]
BATTENS = [[[325.3, 583.5], [166.9, 570.7]], [[322.3, 533.5], [169.2, 521.6]], [[318.8, 487.7], [173.0, 476.3]], [[316.5, 445.7], [179.2, 430.6]],
           [[312.6, 399.5], [186.3, 381.9]], [[308.5, 346.9], [199.2, 331.6]], [[305.0, 296.7], [217.6, 280.9]], [[301.1, 237.5], [244.4, 226.7]]]
JIB = [[436.8, 623.1], [337.8, 636.0], [334.5, 584.0], [331.2, 530.0], [327.2, 482.5], [323.3, 434.0], [322.1, 418.0], [329.5, 358.7],
       [330.0, 360.3]]                                                    # tack, clew, up the leech, head
JIB_BATTENS = [[[334.0, 583.6], [423.1, 591.3]], [[331.5, 530.0], [401.5, 536.5]], [[326.6, 482.3], [381.5, 488.1]], [[322.5, 433.9], [359.5, 437.7]]]
BOOM = [[329.2, 626.0], [163.7, 618.4]]
FORESTAY = [[316.3, 326.4], [437.9, 623.2]]                               # hounds, bridle's crown
BOW_TANG = [457.0, 667.8]
SHROUD = [[316.6, 329.0], [299.4, 673.6]]                                 # hounds, chainplate
FRAME = {"top": 658.6, "bottom": 664.2, "front_pylon": [328.4, 333.0], "aft_pylon": [205.9, 209.4]}
TILLER = [[200.5, 650.4], [178.5, 663.9], [141.4, 668.4]]

# ------------------------------------------------------------------ 2. the 1971 brochure
P_BOW, P_STERN, P_CENTRE = 582.5, 840.3, 648.8                            # plan: rows of the bow and transom, column of the centreline
# plan: [row, left hull's outer edge, its inner edge; right hull's inner edge, its outer edge]; None: hidden by the frame
PLAN = [[586, 589.58, 593.18, 701.59, 705.67], [593, 588.57, 594.44, 700.51, 707.07], [601, 587.35, 595.64, 699.33, 708.45], [608, 586.43, 596.67, 698.41, 709.51],
        [615, 585.57, 597.71, 697.61, 710.36], [622, 584.81, 598.48, 696.98, 711.28], [630, 584.23, 599.34, 696.39, 711.98], [637, 583.58, 599.82, 695.73, 712.64],
        [644, 583.23, 600.42, 695.48, 713.26], [652, 582.77, 600.81, 695.15, 713.63], [659, 582.56, 601.26, 694.86, 714.12], [666, 582.43, 601.49, 694.64, 714.42],
        [673, 582.26, 601.70, 694.55, 714.60], [695, 582.04, None, None, 715.36], [710, 582.07, None, None, 715.60], [724, 582.35, None, None, 715.60],
        [739, 582.73, None, None, 715.52], [753, 583.36, None, None, 715.28], [768, 583.99, None, None, 714.70], [782, 584.79, None, None, 714.23],
        [797, 586.00, 600.62, 698.38, 713.50], [804, 586.45, 600.32, 698.76, 713.12], [811, 586.98, 599.65, 699.40, 712.59], [819, 587.63, 599.20, 700.11, 712.06],
        [826, 588.31, 598.64, 700.62, 711.59], [833, 588.85, 598.19, 701.42, 711.07]]
P_FRAME = {"front": 684.0, "aft": 787.0, "side": [591.6, 707.3], "shroud": 731.4}     # rows of the crossbars, columns of the side bars
# front view, a hull at each row from the deck's edge down: [row, left outer, left keel, left inner, right inner, right keel, right outer]
FRONT = [[460, 582.31, 591.90, 602.07, 695.50, 705.54, 714.31], [462, 583.37, 591.68, 601.67, 696.00, 705.58, 713.99], [464, 583.64, 591.61, 600.67, 696.61, 705.60, 713.48],
         [466, 584.29, 591.58, 600.23, 697.05, 705.64, 713.03], [468, 584.68, 591.54, 599.52, 697.66, 705.68, 712.53], [470, 585.50, 591.46, 598.72, 698.36, 705.73, 711.98],
         [472, 586.06, 591.41, 597.95, 699.16, 705.72, 711.43], [474, 586.72, 591.30, 596.96, 699.99, 705.95, 710.76], [476, 587.21, 591.13, 595.98, 701.09, 705.89, 710.23],
         [477, 588.35, 591.13, 595.32, 701.62, 705.95, 710.04]]
F_KEEL = 478.6                                                            # row of the bottom of the hulls

# published or taped figures used only as checks (inches)
TAPED_BATTENS_IN = [104.5, 101, 95, 89.5, 81, 70, 57.5, 40]


def side(p):
    """Metres: x forward of the transom, z up from the lowest point of the keel line."""
    p = np.asarray(p, float)
    k = LOA / (BOW - STERN)
    return np.stack([(p[..., 0] - STERN) * k, (KEEL - p[..., 1]) * k], axis=-1)


def plan():
    """[x, outboard half breadth, inboard half breadth] of a hull's deck edge from its keel line, mean of both hulls, and the
    keel line's distance from the boat's centreline. The keel is where the front view shows it."""
    a = np.array(PLAN, float)
    ky = BEAM / (max(np.nanmax(a[:, 4]) - P_CENTRE, 0) + P_CENTRE - np.nanmin(a[:, 1]))
    f = np.array(FRONT, float)
    ky_f = BEAM / (f[0, 6] - f[0, 1])
    keel = (f[-1, 5] - f[-1, 2]) / 2 * ky_f
    x = (P_STERN - a[:, 0]) / (P_STERN - P_BOW) * LOA
    out = np.nanmean([(P_CENTRE - a[:, 1]) * ky, (a[:, 4] - P_CENTRE) * ky], axis=0) - keel
    with np.errstate(all="ignore"):
        ins = np.array([np.nanmean(r) if np.isfinite(r).any() else np.nan
                        for r in np.column_stack([(P_CENTRE - a[:, 2]) * ky, (a[:, 3] - P_CENTRE) * ky])])
    return np.column_stack([x, out, keel - ins])[::-1], keel


def section():
    """The hull's section amidships: [depth below the deck's edge / depth of the keel, outboard, inboard breadth / that at
    the deck's edge], mean of both hulls."""
    f = np.array(FRONT, float)
    t = (f[:, 0] - f[0, 0]) / (F_KEEL - f[0, 0])
    kl, kr = f[-1, 2], f[-1, 5]
    o, i = (kl - f[:, 1] + f[:, 6] - kr) / 2, (f[:, 3] - kl + kr - f[:, 4]) / 2
    return np.column_stack([t, o / o[0], i / i[0]])


def _d(a, b):
    return float(np.linalg.norm(np.asarray(a) - b))


def _area(P):
    x, y = P.T
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def result():
    m, j, b = side(MAIN), side(JIB), side(BOOM)
    foot, top = side(MAST["foot"]), side(MAST["top"])
    d = top - foot
    fore, aft = side(MAST["fore"]), side(MAST["aft"])
    n = np.array([d[1], -d[0]]) / np.linalg.norm(d)
    P, keel = plan()
    r = dict(keel_line=side(KEEL_LINE), gunwale=side(GUNWALE), deck_top=side(DECK_TOP), rudder=side(RUDDER), plan=P, keel_y=keel, section=section(),
             mast_foot=foot, mast_length=float(np.linalg.norm(d)), mast_rake=math.degrees(math.atan2(-d[0], d[1])),
             mast_chord=float(np.mean((fore - aft) @ n)),
             main=dict(luff=_d(m[0], m[-1]), foot=_d(m[0], m[1]), leech=_d(m[1], m[-2]), head=_d(m[-2], m[-1]), area=_area(m), tack=m[0], points=m),
             battens=[_d(*side(q)) for q in BATTENS], boom_length=_d(*b), boom=b,
             jib=dict(luff=_d(j[0], j[-1]), foot=_d(j[0], j[1]), leech=_d(j[1], j[-1]), area=_area(j), triangle=_area(j[[0, 1, -1]]), points=j),
             hounds=side(FORESTAY[0]), bridle_crown=side(FORESTAY[1]), bow_tang=side(BOW_TANG), chainplate=side(SHROUD[1]),
             frame=dict(top=float(side([0, FRAME["top"]])[1]), bottom=float(side([0, FRAME["bottom"]])[1]),
                        front_x=float(side([np.mean(FRAME["front_pylon"]), 0])[0]), aft_x=float(side([np.mean(FRAME["aft_pylon"]), 0])[0]),
                        side_y=float(np.diff(P_FRAME["side"])[0] / 2 * BEAM / (715.6 - 582.04))),
             frame_1971=[(P_STERN - P_FRAME[k]) / (P_STERN - P_BOW) * LOA for k in ("front", "aft", "shroud")])
    y = BEAM / 2 - 0.02
    r["shroud_length"] = math.hypot(_d(r["hounds"], r["chainplate"]), y)
    r["bridle_length"] = math.hypot(_d(r["bridle_crown"], r["bow_tang"]), keel)
    return r


if __name__ == "__main__":
    r = result()
    for k in ("keel_line", "gunwale", "deck_top", "rudder", "plan", "section"):
        print(k, np.round(r[k], 3).tolist())
    print(f"keels {2 * r['keel_y']:.3f} m apart (2.16 m to their outer edges on one owner's boat)")
    print(f"mast {r['mast_length']:.2f} m (published 8.08), rake {r['mast_rake']:.2f} deg, fore and aft {r['mast_chord']*1000:.0f} mm; boom {r['boom_length']:.2f} m")
    print("main", {k: round(v, 3) for k, v in r["main"].items() if k not in ("points", "tack")}, "(published area 13.77, P 7.45)")
    print("battens, in", [round(v / 0.0254, 1) for v in r["battens"]], "taped", TAPED_BATTENS_IN)
    print("jib", {k: round(v, 3) for k, v in r["jib"].items() if k != "points"}, "(taped luff 4.66, foot 1.66, leech 4.52; published area 5.12)")
    print("frame", r["frame"], "1971 plan: front, aft bar, shroud x", np.round(r["frame_1971"], 2))
    print("hounds", r["hounds"], "bridle crown", r["bridle_crown"], "bow tang", r["bow_tang"], "chainplate", r["chainplate"], "mast foot", r["mast_foot"])
    print(f"shroud {r['shroud_length']:.2f} m (published 5.75), bridle {r['bridle_length']:.2f} m (published 1.16, without its adjusters)")
