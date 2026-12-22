"""Height of the J/105's extended bowsprit end, from four photographs, each measured against the boat's own stem head.

j105_bowsprit_from_two_photos.py places the end where two sight lines cross, 0.14 m to port; the same lines put the stem
head 0.09 m to port of the centreline, so that is the cameras' error. Seen from above, moving the end back to the
centreline raises it. Here each photo's sight line is taken where it meets the boat's centreplane at the end's published
distance forward (rig.TPS), after removing the stem head's own miss. The bowsprit takes no part in placing a camera.
Two photos (Stockholm) have a known lens and about 6 mm per pixel; j105_spin has 23 mm per pixel and j105_downwind 41 mm.

python sources/measurements/j105_bowsprit_height.py
"""
import importlib.util
import math
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from onedesign import photomatch as pm, render as R

DRAWING = 1.19          # J/Boats' larger drawing (2020), the tube's axis at its end


def _two():
    s = importlib.util.spec_from_file_location("two", Path(__file__).with_name("j105_bowsprit_from_two_photos.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def height(cam, heel, P, tip, stem, own_stem=True):
    px = lambda q: cam.project(R.heel_points(np.array([q], float), heel))[0]
    off = px(P["stem_head"])[1] - stem[1] if own_stem else 0.0
    zs = np.linspace(0.6, 1.7, 111)
    v = np.array([px([P["bowsprit_tip"][0], 0.0, z])[1] for z in zs]) - off
    return float(np.interp(tip[1], v[::-1], zs[::-1]))


def result(names=("j105_spin", "j105_downwind")):
    """photo -> (height against the stem head, height by the camera alone), m above the DWL"""
    two = _two()
    P, cams = two.cameras()
    out = {}
    for n, (cam, heel, _) in cams.items():
        a = (cam, heel, P, two.SPRIT["tip"][n], two.CAMERA_POINTS[n]["stem_head"])
        out[f"stockholm_{n}"] = height(*a), height(*a, own_stem=False)
    items = yaml.safe_load((pm.OUT / "photos.yaml").read_text())
    for n in names:
        i = items[n]
        f = pm.REPO / i["file"]
        if not f.exists():          # not redistributable: only on the machine that has it
            continue
        P = pm.points(pm._build("j105", i["configuration"], i["trim"], False))
        lm = dict(i["landmarks"])
        tip = lm.pop("bowsprit_tip")
        g = dict(i["guess"], yaw=math.radians(i["guess"]["yaw"]), pitch=math.radians(i["guess"]["pitch"]))
        cam, heel, _ = R.solve_camera(P, lm, Image.open(f).size, g, fit_heel=True, heel0=0.0, horizon=i.get("horizon"), height=(2.0, 1.5))
        a = (cam, heel, P, tip, lm["stem_head"])
        out[n] = height(*a), height(*a, own_stem=False)
    return out


if __name__ == "__main__":
    r = result()
    for n, (z, z0) in r.items():
        print(f"{n:16s} z {z:.2f} m against the stem head, {z0:.2f} by the camera alone")
    boats = [np.mean([v[0] for n, v in r.items() if n.startswith("stockholm")])]       # two photos, one boat
    boats += [r["j105_spin"][0]] + ([np.mean(r["j105_downwind"])] if "j105_downwind" in r else []) + [DRAWING]
    print("one figure for each boat, and the drawing:", np.round(boats, 2).tolist(), f"mean {np.mean(boats):.2f}, spread {np.std(boats):.2f}")
