import sys, math, gzip, numpy as np, shapely, pyarrow.parquet as pq
from shapely.geometry import box
from shapely.strtree import STRtree
LON0, LAT0 = 18.64, 54.3725
KX = 111320 * math.cos(math.radians(LAT0)); KZ = 110574; HALF=5300
proj=lambda g: shapely.transform(g, lambda c: np.column_stack(((c[:,0]-LON0)*KX, -(c[:,1]-LAT0)*KZ)))
CLIP=box(-HALF,-HALF,HALF,HALF)
rng=np.random.default_rng(7)
pts=[]
def scatter(g, dens, cap=None):
    g=g.intersection(CLIP)
    if g.is_empty or g.area<50: return
    n=int(g.area/dens)
    if cap: n=min(n,cap)
    if n<1: return
    minx,minz,maxx,maxz=g.bounds
    shapely.prepare(g)
    k=0; tries=0
    while k<n and tries<n*6:
        m=max(64,(n-k)*3)
        xs=rng.uniform(minx,maxx,m); zs=rng.uniform(minz,maxz,m); tries+=m
        ok=shapely.contains_xy(g,xs,zs)
        for x,z in zip(xs[ok],zs[ok]):
            if k>=n: break
            pts.append((x,z)); k+=1
land=pq.read_table('land.parquet').to_pandas()
for _,r in land.iterrows():
    g=proj(shapely.from_wkb(r.geometry))
    if r['class'] in ('wood','forest'): scatter(g,90)
    elif r['class']=='tree':
        if CLIP.contains(g): pts.append((g.x,g.y))
    elif r['class']=='tree_row':
        g=g.intersection(CLIP)
        for l in ([g] if g.geom_type=='LineString' else getattr(g,'geoms',[])):
            if l.geom_type!='LineString': continue
            for d in np.arange(0,l.length,9): p=l.interpolate(d); pts.append((p.x,p.y))
lu=pq.read_table('l.parquet').to_pandas()
for _,r in lu.iterrows():
    if r.subtype in ('park','cemetery'): scatter(proj(shapely.from_wkb(r.geometry)),260)
    elif r.subtype=='protected': scatter(proj(shapely.from_wkb(r.geometry)),400)
P=np.array(pts)
# remove trees inside buildings
b=pq.read_table('b.parquet').to_pandas()
bg=[proj(shapely.from_wkb(w)) for w in b.geometry]
tree=STRtree(bg)
inside=np.zeros(len(P),bool)
pi,bi=tree.query(shapely.points(P),predicate='intersects')
inside[pi]=True
P=P[~inside]
print('trees',len(P))
if len(P)>90000: P=P[rng.choice(len(P),90000,replace=False)]
a=np.round(P*5).astype(np.int16)
open(sys.argv[1]+'/drzewa.dat','wb').write(gzip.compress(a.tobytes(),9))
