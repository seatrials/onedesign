"""Photo pixels back-projected onto a horizontal plane of the model through a solved camera (docs/renders/matches.json).
Used to place the crew from the photographs.
"""

import json, math, sys
import numpy as np
from scipy.optimize import least_squares
from PIL import Image
import yaml
from onedesign import render as R
from pathlib import Path
REPO = str(Path(__file__).resolve().parents[3]) + '/'
M = json.load(open(REPO + "docs/renders/matches.json"))
Y = yaml.safe_load(open(REPO + "docs/renders/photos.yaml"))

def cam_for(name):
    m = M[name]; c = m["camera"]
    W, H = Image.open(REPO + Y[name]["file"]).size
    f = W / 2 / math.tan(math.radians(c["fov_x_deg"]) / 2)
    cam = R.Camera(np.array(c["position"]), math.radians(c["yaw_deg"]), math.radians(c["pitch_deg"]), math.radians(c["roll_deg"]), f, W, H)
    return cam, m["heel_deg"], m["tack"]

def bp(name, uv, z):
    cam, heel, tack = cam_for(name)
    s = -1 if tack == "port" else 1
    def r(p):
        X = np.array([[p[0], s * p[1], z]])
        return cam.project(R.heel_points(X, heel))[0] - uv
    sol = least_squares(r, [5.0, 0.0])
    return sol.x, float(np.abs(sol.fun).max())

def fwd(name, X):
    cam, heel, tack = cam_for(name)
    X = np.array(X, float).copy(); 
    if tack == "port": X[1] *= -1
    return cam.project(R.heel_points(X[None], heel))[0]
