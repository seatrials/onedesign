"""J/105 mast rake, J and headstay length, read off J/Boats' larger drawing.

Drawing: page 55 of sources/j105/jboats_world_sailing_2020.pdf (1132 x 1557 px; not redistributed). Mast faces are the
ink positions along single rows; both faces are used only below the tapered top. Scale: LOA 10.51 m over the
drawn hull, transom foot (x 32.5) to stem head (x 974.5). Pixels, x right and y down.
"""
import math

SCALE = 10.51 / (974.5 - 32.5)
FRONT = {400: 553.6, 500: 559.5, 560: 563.0, 640: 568.0, 980: 588.0, 1040: 592.0, 1100: 595.4, 1140: 598.0, 1200: 601.5, 1240: 604.0}
AFT = {400: 538.6, 500: 544.6, 560: 548.0, 640: 553.0, 980: 573.4, 1040: 577.5, 1100: 579.9, 1140: 583.0, 1200: 586.5, 1240: 589.0}
PIN = (542.5, 189.9)            # headstay pin at the mast tang
STEM = (974.5, 1268.2)          # stem line meets the sheer line
SHEER_AT_MAST_Y = 1280.0


def line(face):
    n = len(face); ym = sum(face) / n; xm = sum(face.values()) / n
    k = sum((y - ym) * (x - xm) for y, x in face.items()) / sum((y - ym) ** 2 for y in face)
    return k, xm - k * ym


def result():
    (kf, cf), (ka, _) = line(FRONT), line(AFT)
    return dict(rake_front_deg=math.degrees(math.atan(kf)), rake_aft_deg=math.degrees(math.atan(ka)),
                J_m=(STEM[0] - (kf * SHEER_AT_MAST_Y + cf)) * SCALE,
                headstay_pin_to_stem_m=math.dist(PIN, STEM) * SCALE)


if __name__ == "__main__":
    print({k: round(v, 3) for k, v in result().items()})
