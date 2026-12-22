"""F50: rudder position through the solved San Francisco camera, and the draft at which the hulls carry the boat.

Struts picked at 2018 px (near) and 2091 px (far) just under the hulls, the near transom at 2050 px. Result: 0.60 and
0.61 m; the Sassnitz photo gives 0.65 m (near rudder 1003 px, transom 1035 px, 49.1 px/m). rudder.x is their mean.
The draft printed is measured from the draft the model is built with. Run from the repository root.
"""
import json,math,inspect,numpy as np,yaml
from scipy.optimize import brentq
from onedesign import render as R, photomatch as p, hydrostatics as hs
from onedesign.boats import f50
it=yaml.safe_load(open("docs/renders/photos.yaml"))["f50_sf2023"]
b=p._build("f50",it["configuration"],it.get("trim"),False); q=b.spec.q
P=p.points(b); ms,PP=p.mirror(R.boat_meshes(b,None,split_deck=True),P)
from PIL import Image
W,H=Image.open(it["file"]).size
g=dict(it["guess"]); g["yaw"],g["pitch"]=math.radians(g["yaw"]),math.radians(g["pitch"])
cam,heel,info=R.solve_camera(PP,it["landmarks"],(W,H),g,fit_heel=True,heel0=it.get("heel0",0.0),horizon=it.get("horizon"),height=tuple(it.get("height",(2.0,1.5))))
print("rms",info["rms_px"],"heel",heel); ride=b.spec.configurations[it["configuration"]]["ride_height"]
cy=q("hull.centre_y")
pr=lambda x,y,z: cam.project(R.heel_points(np.array([[x,y,z]]),heel))[0]
for side in(1,-1):
    print("hull y",side*cy,"transom",pr(0,side*cy,ride+.5).round(1),"stem",pr(15,side*cy,ride+.3).round(1),"rudder .65",pr(.65,side*cy,ride-.3).round(1),"rudder .16",pr(.16,side*cy,ride-.3).round(1))
# picked mid-chords just under the hulls: near hull strut, far hull strut
near=min((1,-1),key=lambda s:np.linalg.norm(np.array(cam.position)-np.array([5,s*cy,0])) if hasattr(cam,"position") else s)
for nm,side,px,tr in(("near",near,2018,2050),("far",-near,2091,None)):
    f=lambda x:pr(x,side*cy,ride-.3)[0]-px
    x=brentq(f,-3,5); print(nm,"rudder x from camera %.3f"%x, "from own transom %.3f"%(x-brentq(lambda x:pr(x,side*cy,ride+.4)[0]-tr,-3,5)) if tr else "")
b=f50.build("hullborne",crew=False); h=b.solids["hull"]; M=2400+6*80.5
def disp(z): 
    r=hs.at(h,z,1025); return r["displacement"]
z=brentq(lambda z:disp(z)-M,-.1,.2); r=hs.at(h,z,1025)
print("mass",M,"draft",b.spec.configurations["hullborne"]["draft"]-z,"now displaces",disp(0)); print({k:v for k,v in r.items() if np.isscalar(v)})
