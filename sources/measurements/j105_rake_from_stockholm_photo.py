"""Which mast rake does a photograph with a known lens support? (J/105)

Photo: sources/j105/commons_stockholm_010.jpg, uncropped, Canon EOS 450D at 95 mm (EXIF), 4876.7 px per inch at the
sensor (EXIF focal plane resolution), so the focal length is 95 / 25.4 * 4876.7 = 18240 px. The camera (position,
direction) and the boat's heel are solved from LANDMARKS at each rake; CHECKS are not used in the solution.
Pixels were read by eye on enlarged crops, about 2 to 4 px each. Run: python sources/measurements/<this file>
"""
import math
import sys

import numpy as np

from onedesign import photomatch as pm, render as R, spec as specmod
from onedesign.boats import j105

FOCAL_PX = 95 / 25.4 * 4876.712
SIZE = (2848, 4272)
LANDMARKS = {"masthead": [1199.5, 547], "transom_top_stbd": [492.5, 3089], "stem_head": [2232, 3203],
             "bow_wl": [2138, 3389], "bowsprit_tip": [2550, 3251]}
CHECKS = {"spinnaker_halyard": [1258, 842], "boom_end": [651, 2886]}
load = specmod.load


def solve(rake, sheet=(30.0, 40.0), drop=()):
    def patched(cid):
        s = load(cid)
        s.quantities["rig.mast_rake"].value = rake
        return s
    specmod.load = patched
    try:
        b = j105.build("downwind_a2", crew=False, trim={"main": {"sheet": list(sheet), "vang": 0.0}})
    finally:
        specmod.load = load
    P = pm.points(b)
    lm = {k: v for k, v in LANDMARKS.items() if k not in drop}
    g = dict(position=[25, -75, 25], yaw=math.radians(105), pitch=math.radians(-12), focal_px=FOCAL_PX, focal_sigma=0.02)
    cam, heel, info = R.solve_camera(P, lm, SIZE, g, heel0=2.0, height=(25, 15))
    miss = {n: (cam.project(R.heel_points(np.array([P[n]]), heel))[0] - np.array(uv)).round(0).tolist() for n, uv in CHECKS.items()}
    return cam, heel, info, miss


if __name__ == "__main__":
    for rake in (2.0, 2.5, 3.0, 3.4, 4.0, 4.5):
        cam, heel, info, miss = solve(rake)
        d = float(np.linalg.norm(cam.position))
        print(f"rake {rake}: rms {info['rms_px']:.1f} px, heel {heel:.1f}, focal/EXIF {cam.focal_px / FOCAL_PX:.3f}, "
              f"camera {cam.position.round(1).tolist()}, {1000 * d / cam.focal_px:.1f} mm/px, errors {info['errors']}, checks {miss}")
