"""Luff and leech rounds of the MKI and MKII sails, read off the class sail diagrams (handbook pp. 35 and 36).

Edges were read by eye, in pixels of sources/ilca7/ilca_rules_diagram_mk1_sail_p35.png and ..._mk2_sail_p36.png. The
diagrams are not to scale: each is scaled by its luff, and the drawn widths are checked against the class maxima.
"""
import numpy as np
from PIL import Image
S="sources/ilca7/"
def edges(f,y0,y1,x0,x1,mirror):
    a=np.asarray(Image.open(S+f).convert("L")); L=[];E=[]
    for y in range(y0,y1,4):
        xs=np.flatnonzero(a[y]<110); xs=xs[(xs>x0)&(xs<x1)]
        r=[q for q in np.split(xs,np.flatnonzero(np.diff(xs)>1)+1) if len(q)>=4]
        if len(r)<2: continue
        c=[(q[0],q[-1]) for q in r]
        yield y,c
def nearest(p,poly):
    a,b=poly[:-1],poly[1:]; d=b-a; t=np.clip(((p-a)*d).sum(1)/(d*d).sum(1),0,1); return np.linalg.norm(p-(a+t[:,None]*d),axis=1).min()
def run(name,luff,leech,dims):
    luff,leech=np.array(luff,float),np.array(leech,float)      # tack->head, clew->head(aft corner); outer edges
    k=dims["luff"]/np.linalg.norm(luff[-1]-luff[0])
    print(name,"m/px from luff %.5f, foot %.5f, leech %.5f"%(k,dims["foot"]/np.linalg.norm(leech[0]-luff[0]),dims["leech"]/np.linalg.norm(luff[-1]-leech[0])))
    u=(luff[-1]-luff[0]); H=np.linalg.norm(u); u/=H
    n=np.array([-u[1],u[0]]); n*=np.sign((leech[0]-luff[0])@n)
    for f in(.1,.25,.4,.5,.6,.75,.9):
        s=(luff-luff[0])@u/H; v=-(luff-luff[0])@n*k; print("  luff round at %.2f: %.3f"%(f,np.interp(f,s,v)),end="")
    print()
    c=leech[-1]-leech[0]; C=np.linalg.norm(c); c/=C; m=np.array([-c[1],c[0]]); m*=-np.sign((luff[0]-leech[0])@m)
    s=(leech-leech[0])@c/C; v=(leech-leech[0])@m*k
    print("  leech round at 1/4,1/2,3/4:",np.interp([.25,.5,.75],s,v).round(3),"head width %.3f"%(np.linalg.norm(leech[-1]-luff[-1])*k))
    for f,q in((.25,"q"),(.5,"h"),(.75,"t")):
        p=np.array([np.interp(f,s,leech[:,0]),np.interp(f,s,leech[:,1])]); print("  width at",f,"drawn %.3f rule %.3f"%(nearest(p,luff)*k,dims[q]))
run("MKI",[(187,1160),(179,1100),(172,1040),(164,980),(158,913),(156,860),(154,800),(151,740),(149,682),(150,640),(154,580),(158,520),(161,462),(167,400),(172,350),(177,300),(183,252)],
    [(684,1152),(661,1100),(637,1040),(611,980),(583,913),(558,860),(530,800),(502,740),(475,682),(451,640),(419,580),(386,520),(355,462),(313,400),(278,350),(244,300),(211,252)],dict(luff=5.13,foot=2.74,leech=5.57,q=2.33,h=1.72,t=.965))
run("MKII",[(853,1150),(849,1100),(853,1040),(855,980),(856,920),(855,860),(852,800),(847,740),(842,682),(837,640),(829,580),(819,520),(807,456),(803,430),(792,380),(779,330),(766,280),(754,232)],
    [(379,1152),(391,1100),(412,1040),(433,980),(454,920),(475,860),(495,800),(515,740),(536,682),(552,640),(575,580),(598,520),(623,456),(636,430),(660,380),(685,330),(710,280),(738,232)],dict(luff=5.12,foot=2.75,leech=5.555,q=2.345,h=1.76,t=.99))
