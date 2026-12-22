"""Heights of the joints between the flap segments of the F50's 24 m wing, from two photographs.

Photos: sources/f50/commons_sf2023_3491.jpg and _3188.jpg (May 2023), beam on from far away (230 mm lens), so heights along
the wing are read in proportion between its foot and tip. Rows (y, down) read by eye on enlarged crops, about 5 px each.

python sources/measurements/f50_wing_joints.py
"""
SPAN = 24.0
ROWS = {"3491": dict(tip=246, joints=[903, 1567, 2238], foot=3045), "3188": dict(tip=430, joints=[945, 1465, 1998], foot=2640)}


def heights():
    return {n: sorted(SPAN * (r["foot"] - j) / (r["foot"] - r["tip"]) for j in r["joints"]) for n, r in ROWS.items()}


if __name__ == "__main__":
    for n, h in heights().items():
        print(n, [round(x, 2) for x in h], "m above the foot:", len(h) + 1, "flaps")
