"""ILCA 7 half breadths read off the class hull diagram by scanning its rows for the outline (centreline 1144.5 px).
Run: python sources/measurements/tracing/ilca7_deck_plan.py sources/ilca7/ilca_rules_diagram_hull_p33.png
"""
import sys, numpy as np
from PIL import Image
im = np.asarray(Image.open(sys.argv[1]).convert('L')) < 128
cx = 1144.5
def runs(row, off):
    d = np.flatnonzero(np.diff(np.r_[0, row.astype(int), 0]))
    return [(a+off, b+off) for a, b in zip(d[::2], d[1::2])]
ys = [568,572,576,580,590,600,620,640,670,700,740,780,830,880,940,1000,1060,1120,1200,1260,1320,1400,1440,1480,1540,1600,1660,1720,1780,1840,1900,1940,1960,1980,1990,1996]
out=[]
for y in ys:
    R = [r for r in runs(im[y,1145:1435],1145) if r[1]-r[0] >= 5]
    L = [r for r in runs(im[y,860:1144],860) if r[1]-r[0] >= 5 and r[0] > 930 - 0*y]
    rr = R[-1] if R else None
    hr = (rr[0]+rr[1]-1)/2 - cx if rr else None
    ll = None
    for r in L:
        if r[1] <= 1135: ll = r; break
    hl = cx - (ll[0]+ll[1]-1)/2 if ll else None
    print(y, rr, hr, ll, hl)
