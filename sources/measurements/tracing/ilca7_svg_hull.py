"""ILCA 7 hull outline from the paths of sources/ilca7/wikimedia_laser_dinghy.svg (control points copied from the
file), scaled by the LOA; prints depths and waterline lengths for trial drafts. First step of ilca7/lines.yaml.
"""
import numpy as np
def cub(p0,p1,p2,p3,n=200):
    t=np.linspace(0,1,n)[:,None]; p0,p1,p2,p3=map(np.array,(p0,p1,p2,p3))
    return (1-t)**3*p0+3*(1-t)**2*t*p1+3*(1-t)*t**2*p2+t**3*p3
# outer hull subpath 1
sheer = cub((491.67021,688.38984),(491.67021,688.38984),(84.910445,683.94828),(13.88192,673.64643))
stem = cub((13.88192,673.64643),(13.88192,673.64643),(39.62757,701.18431),(46.74359,704.97054))
bottom = cub((46.74359,704.97054),(61.15225,712.62932),(271.63748,724.07968),(492.76532,707.17655))
tr1 = cub((492.76532,707.17655),(492.76532,707.17655),(486.79334,707.45398),(492.55691,707.01063))
tr2 = cub((492.55691,707.01063),(493.44362,703.02046),(491.67021,688.38984),(491.67021,688.38984))
# deck subpath 2
d1 = cub((491.00518,688.83319),(191.07748,684.39967),(6.643,678.19274),(10.63317,672.42917))
d2 = cub((10.63317,672.42917),(14.62334,666.66559),(234.52599,674.64592),(241.17627,674.64592))
d3 = cub((241.17627,674.64592),(247.82655,674.64592),(243.83638,679.52279),(251.81672,679.52279))
d4 = cub((251.81672,679.52279),(259.79706,679.52279),(486.34998,685.28637),(491.67021,685.28637))
allx = np.concatenate([a[:,0] for a in (sheer,stem,bottom,tr1,tr2,d1,d2,d3,d4)])
print('x range', allx.min(), allx.max())
i=bottom[:,1].argmax(); print('lowest bottom', bottom[i])
print('transom bottom', bottom[-1], 'tr2 max x', tr2[:,0].max())
xs=allx.min(); xa=allx.max(); s=4.23/(xa-xs); print('m/unit', s)
ylow=bottom[:,1].max()
for T in (0.094,0.1022,0.12):
    yw=ylow - T/s
    # waterline intersections with stem+bottom
    pts=np.vstack([stem,bottom])
    above = pts[:,1] > yw
    xi = pts[above,0]
    print(T, 'yw',yw, 'LWL m', (xi.max()-xi.min())*s, 'from', xi.min(), xi.max())
# depth amidships
for xq in (50,100,150,200,250,300,350,400,450,490):
    yb=np.interp(xq, bottom[:,0], bottom[:,1]); ys=np.interp(xq, sheer[::-1,0], sheer[::-1,1])
    yd=np.interp(xq, np.r_[d2[:,0],d3[:,0],d4[:,0]], np.r_[d2[:,1],d3[:,1],d4[:,1]])
    print(xq, 'x_fwd_m %.3f'%((xa-xq)*s), 'sheer above bottom m %.3f'%((yb-ys)*s), 'deckline above sheer %.3f'%((ys-yd)*s), 'bottom above lowest %.3f'%((ylow-yb)*s))
print('---')
pts=np.vstack([stem,bottom])
for T in (0.05,0.06,0.07,0.075,0.08,0.09):
    yw=ylow-T/s; xi=pts[pts[:,1]>yw,0]; print(T, 'LWL %.3f'%((xi.max()-xi.min())*s))
