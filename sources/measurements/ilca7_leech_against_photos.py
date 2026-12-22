"""How far the model's leech lies outside the real one, in photo pixels (positive: outside).

The leech was picked by eye on the two photographs; the camera is solved from docs/renders/photos.yaml. This is what
showed that the class widths belong mostly in the luff curve (2026-12-21).
Run from the repository root: python sources/measurements/ilca7_leech_against_photos.py ilca7_beam|ilca7_upwind [vang]
"""
import sys,math,yaml,numpy as np
from PIL import Image
from onedesign import render as R, photomatch as p
name=sys.argv[1]; it=yaml.safe_load(open("docs/renders/photos.yaml"))[name]
pick={"ilca7_beam":(230,190,[(317,200),(275,300),(217,450),(162,600),(112,750),(60,900)]),
      "ilca7_upwind":(230,80,[(247,150),(288,250),(352,450),(399,650),(432,800),(452,900)])}[name]
pts=np.array([(x+pick[0],y+pick[1]) for x,y in pick[2]],float)
trim=it["trim"]
if len(sys.argv)>2: trim={"main":dict(trim["main"],vang=float(sys.argv[2]))}
b=p._build("ilca7","upwind",trim,False); P=p.points(b); W,H=Image.open(it["file"]).size
g=dict(it["guess"]); g["yaw"],g["pitch"]=math.radians(g["yaw"]),math.radians(g["pitch"])
cam,heel,info=R.solve_camera(P,it["landmarks"],(W,H),g,fit_heel=True,heel0=it.get("heel0",0.0),horizon=it.get("horizon"),height=tuple(it.get("height",(2.0,1.5))))
q=cam.project(R.heel_points(b.sails["main"][:,-1],heel)); o=np.argsort(q[:,1])
mx=np.interp(pts[:,1],q[o,1],q[o,0]); sgn=-1 if name=="ilca7_beam" else 1
print(name,"rms %.1f"%info["rms_px"],"model leech outside the photo's, px:",(sgn*(mx-pts[:,0])).round(0).tolist())
