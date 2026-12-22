"""ILCA 7 lines.yaml entries (keel line, sheer, deck crown, transom, board, rudder) sampled from the same SVG.
Run: python sources/measurements/tracing/ilca7_svg_lines.py
"""
from pathlib import Path
exec((Path(__file__).parent / 'ilca7_svg_hull.py').read_text().split('allx =')[0])
import numpy as np, re
def samp(arr, xs):
    arr = arr[np.argsort(arr[:,0])]
    return [[float(x), round(float(np.interp(x, arr[:,0], arr[:,1])),1)] for x in xs]
def fmt(pts): return '[' + ','.join('[%.1f,%.1f]'%(a,b) for a,b in pts) + ']'
# keel line: bow tip of hull (13.88) along stem to bottom to transom bottom (in drawing x decreasing = forward)
stem_pts = [stem[i] for i in (0,20,40,60,80,100,130,160,199)]
bot = samp(bottom, [50,60,80,100,125,150,175,200,225,254.4,275,300,325,350,375,400,425,450,475,492.77])
keel = [[p[0],p[1]] for p in stem_pts] + bot
print('keel_line', fmt(sorted(keel, key=lambda p:-p[0])))
sh = samp(sheer, [491.67,475,450,425,400,375,350,325,300,275,250,225,200,175,150,125,100,75,50,30,13.88])
print('sheer', fmt(sh))
deck = np.vstack([d2,d3,d4]); 
dk = samp(np.vstack([d1[-60:], d2]), [10.63,12,15,20,30,50,75,100,125,150,175,200,225,241.18]) + [[247.8,677.1],[251.82,679.5]] + samp(d4,[275,300,350,400,450,491.67])
print('deck_crown', fmt(dk))
print('transom', fmt([[492.77,707.18],[493.0,703.0],[492.4,697.0],[491.67,688.39]]))
cb1 = cub((236.74275,715.87767),(236.74275,715.87767),(255.41549,778.87756),(260.62,783.15066))
cb2 = cub((260.62,783.15066),(266.56802,788.03422),(295.70858,785.0406),(295.70858,785.0406))
cb3 = cub((295.70858,785.0406),(297.03204,781.07021),(276.64444,715.87767),(276.64444,715.87767))
cb = np.vstack([cb1[::25],cb2[::40],cb3[::25],cb3[-1:]])
print('centreboard', fmt(cb))
r1=[(496.33482,680.49498),(512.12286,680.49498),(514.86861,677.74924),(514.86861,681.86785)]
segs=[r1,[(514.86861,681.86785),(514.86861,685.98647),(516.58835,692.81672),(519.67367,698.34233)],
[(519.67367,698.34233),(521.80062,702.15156),(535.95962,759.00493),(534.58674,761.75068)],
[(534.58674,761.75068),(533.21387,764.49642),(514.86861,760.80806),(511.43643,756.68944)],
[(511.43643,756.68944),(508.00424,752.57082),(494.96195,716.68759),(495.64838,709.13679)],
[(495.64838,709.13679),(496.33482,701.58599),(497.02126,681.86785),(496.33482,680.49498)]]
rp=np.vstack([cub(*s)[::40] for s in segs]+[np.array([[496.33,680.49]])])
print('rudder', fmt(rp))
print(fmt(samp(d2,[10.63,13,16,20,30,50,75,100,125,148.1,150])))
s=0.008771651547855022; xs=492.805; yl=715.927
zd = lambda y: (yl-y)*s-0.1022
print('deck z at mast', zd(np.interp(148.1,d2[:,0],d2[:,1])), 'x', (xs-148.1)*s)
print('gooseneck y 609.7 z', zd(609.7), 'head z', zd(14.05), 'tack z', zd(590.99), 'clew z', zd(608.99))
for nm,(x,y) in {'tack':(144.85,590.99),'head_luff':(219.0,14.05),'head_leech':(229.65,16.71),'clew':(463.8,608.99),'boom_aft':(470.5,612.0),'cb_le_top':(236.74,715.88),'cb_te_top':(276.64,715.88),'cb_tip':(275.6,785.9),'rudder_tip':(534.6,761.8)}.items():
    print(nm, 'x=%.3f z=%.3f'%((xs-x)*s, zd(y)))
import math
L=math.dist((144.85,590.99),(219.0,14.05))*s; F=math.dist((144.85,590.99),(463.8,608.99))*s; Le=math.dist((229.65,16.71),(463.8,608.99))*s
print('luff foot leech', L,F,Le)
