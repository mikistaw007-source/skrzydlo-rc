import math, struct, gzip, sys, json
import numpy as np, shapely, pyarrow.parquet as pq
from shapely.geometry import box, Polygon, MultiPolygon, LineString, MultiLineString
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]
LON0, LAT0 = 18.64, 54.3725
KX = 111320 * math.cos(math.radians(LAT0)); KZ = 110574
HALF = 5300.0          # map covers x,z in [-HALF, HALF]
def xz(lon, lat): return (lon - LON0) * KX, -(lat - LAT0) * KZ
def proj(g): return shapely.transform(g, lambda c: np.column_stack(((c[:, 0] - LON0) * KX, -(c[:, 1] - LAT0) * KZ)))
CLIP = box(-HALF, -HALF, HALF, HALF)

# ---------------- terrain ----------------
Z = 14; NT = 2 ** Z
tiles = {}
def tile_px(lon, lat):
    x = (lon + 180) / 360 * NT * 256
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * NT * 256
    return x, y
def elev_at(lon, lat):
    px, py = tile_px(lon, lat)
    tx, ty = int(px // 256), int(py // 256)
    k = (tx, ty)
    if k not in tiles:
        im = np.asarray(Image.open(f'tiles/{Z}_{tx}_{ty}.png').convert('RGB')).astype(np.float64)
        tiles[k] = im[:, :, 0] * 256 + im[:, :, 1] + im[:, :, 2] / 256 - 32768
    a = tiles[k]
    fx, fy = px - tx * 256 - 0.5, py - ty * 256 - 0.5
    ix, iy = int(min(max(fx, 0), 254)), int(min(max(fy, 0), 254))
    u, v = min(max(fx - ix, 0), 1), min(max(fy - iy, 0), 1)
    return (a[iy, ix] * (1 - u) * (1 - v) + a[iy, ix + 1] * u * (1 - v) + a[iy + 1, ix] * (1 - u) * v + a[iy + 1, ix + 1] * u * v)
G = 257
H = np.zeros((G, G))
for j in range(G):
    for i in range(G):
        x = -HALF + 2 * HALF * i / (G - 1); z = -HALF + 2 * HALF * j / (G - 1)
        H[j, i] = elev_at(LON0 + x / KX, LAT0 - z / KZ)
print('terrain', H.min(), H.max())

# ---------------- ground texture ----------------
T = 4096
img = Image.new('RGB', (T, T), (172, 170, 150))
d = ImageDraw.Draw(img)
def P(x, z): return ((x + HALF) / (2 * HALF) * T, (z + HALF) / (2 * HALF) * T)
def polys(g):
    if g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    if hasattr(g, 'geoms'): return [p for q in g.geoms for p in polys(q)]
    return []
def fill(g, col):
    for p in polys(g):
        d.polygon([P(*c) for c in p.exterior.coords], fill=col)
        for r in p.interiors:
            if len(r.coords) > 3: d.polygon([P(*c) for c in r.coords], fill=None)
def load(fn):
    t = pq.read_table(fn).to_pandas()
    t['g'] = [proj(shapely.from_wkb(w)).intersection(CLIP) for w in t.geometry]
    return t
land = load('land.parquet'); lu = load('l.parquet'); wat = load('w.parquet'); rd = load('r.parquet')
LANDC = {'forest': (78, 104, 60), 'wood': (78, 104, 60), 'grass': (128, 150, 92), 'meadow': (132, 152, 92), 'scrub': (110, 130, 80),
         'sand': (214, 204, 168), 'beach': (222, 210, 170), 'wetland': (112, 136, 100), 'heath': (130, 140, 90), 'shrub': (110, 130, 80)}
for _, r in land.iterrows():
    c = LANDC.get(r['class']) or LANDC.get(r['subtype'])
    if c: fill(r.g, c)
LUC = {'residential': (168, 162, 148), 'developed': (160, 156, 146), 'park': (110, 146, 82), 'cemetery': (92, 122, 76), 'recreation': (122, 154, 90),
       'agriculture': (160, 162, 104), 'horticulture': (126, 144, 90), 'managed': (130, 150, 94), 'construction': (176, 160, 130),
       'education': (170, 164, 146), 'medical': (170, 164, 146), 'religious': (150, 150, 130), 'transportation': (150, 148, 144), 'military': (140, 140, 120),
       'protected': (90, 118, 70), 'pedestrian': (186, 178, 160)}
order = ['developed', 'residential', 'transportation', 'military', 'construction', 'education', 'medical', 'religious', 'agriculture', 'managed', 'horticulture', 'protected', 'cemetery', 'recreation', 'park', 'pedestrian']
for sub in order:
    for _, r in lu[lu.subtype == sub].iterrows():
        c = LUC[sub]
        if sub == 'managed' and r['class'] not in ('grass', 'village_green', 'greenfield', 'meadow', 'flowerbed', 'garden'):
            c = (128, 148, 94)
        if sub == 'recreation' and r['class'] in ('pitch', 'stadium', 'track'): c = (104, 150, 84)
        fill(r.g, c)
for _, r in land.iterrows():
    if r['class'] in ('forest', 'wood'): fill(r.g, LANDC['forest'])
WATER = (52, 92, 112)
wmask = Image.new('L', (T, T), 0); wd = ImageDraw.Draw(wmask)
for _, r in wat.iterrows():
    g = r.g
    if g.is_empty: continue
    if isinstance(g, (LineString, MultiLineString)) or g.geom_type in ('LineString', 'MultiLineString'):
        w = {'river': 30, 'canal': 14, 'stream': 4, 'ditch': 2, 'drain': 2}.get(r.subtype if r.subtype != 'canal' else r['class'], 3)
        if r['class'] in ('ditch', 'drain'): w = 2
        lines = [g] if g.geom_type == 'LineString' else list(g.geoms)
        for l in lines:
            pts = [P(*c) for c in l.coords]
            d.line(pts, fill=WATER, width=max(1, int(w / (2 * HALF) * T)))
        continue
    for p in polys(g):
        pts = [P(*c) for c in p.exterior.coords]
        d.polygon(pts, fill=WATER); wd.polygon(pts, fill=255)
        for ri in p.interiors:
            q = [P(*c) for c in ri.coords]
            d.polygon(q, fill=(150, 150, 130)); wd.polygon(q, fill=0)
RW = {'trunk': 18, 'primary': 15, 'secondary': 12, 'tertiary': 10, 'residential': 7, 'unclassified': 7, 'living_street': 6, 'service': 4,
      'pedestrian': 6, 'footway': 2, 'cycleway': 2.5, 'path': 1.8, 'track': 3, 'steps': 2}
RC = {'trunk': (90, 90, 92), 'primary': (96, 96, 98), 'secondary': (100, 100, 100), 'tertiary': (104, 104, 104)}
for cls in ['path', 'track', 'footway', 'cycleway', 'steps', 'service', 'pedestrian', 'living_street', 'residential', 'unclassified', 'tertiary', 'secondary', 'primary', 'trunk']:
    for _, r in rd[(rd.subtype == 'road') & (rd['class'] == cls)].iterrows():
        g = r.g
        if g.is_empty: continue
        col = RC.get(cls, (112, 110, 106))
        if cls in ('footway', 'path', 'track', 'cycleway', 'steps'): col = (176, 166, 142)
        if cls == 'pedestrian': col = (190, 178, 156)
        w = max(1, round(RW[cls] / (2 * HALF) * T))
        for l in ([g] if g.geom_type == 'LineString' else getattr(g, 'geoms', [])):
            if l.geom_type != 'LineString': continue
            d.line([P(*c) for c in l.coords], fill=col, width=w, joint='curve')
for _, r in rd[rd.subtype == 'rail'].iterrows():
    g = r.g
    for l in ([g] if g.geom_type == 'LineString' else getattr(g, 'geoms', [])):
        if l.geom_type != 'LineString': continue
        d.line([P(*c) for c in l.coords], fill=(84, 76, 70) if r['class'] != 'tram' else (118, 110, 100), width=2)

# ---------------- buildings ----------------
b = pq.read_table('b.parquet').to_pandas()
b['nm'] = b.names.apply(lambda n: n['primary'] if n is not None else None)
CLS = {'church': 1, 'cathedral': 1, 'chapel': 1, 'religious': 1, 'monastery': 1,
       'industrial': 2, 'warehouse': 2, 'hangar': 2, 'manufacture': 2, 'storage_tank': 2, 'silo': 2,
       'garage': 3, 'garages': 3, 'outbuilding': 3, 'shed': 3, 'carport': 3, 'roof': 3, 'allotment_house': 3, 'greenhouse': 3,
       'apartments': 4, 'residential': 4, 'dormitory': 4,
       'house': 5, 'detached': 5, 'semidetached_house': 5, 'terrace': 5, 'bungalow': 5,
       'office': 6, 'commercial': 6, 'retail': 6, 'hotel': 6, 'government': 6, 'civic': 6, 'public': 6, 'school': 6, 'university': 6, 'college': 6, 'hospital': 6, 'kindergarten': 6, 'train_station': 6, 'transportation': 6, 'stadium': 6, 'sports_hall': 6}
DEFH = {0: 9, 1: 18, 2: 10, 3: 3, 4: 15, 5: 7.5, 6: 13}
oldtown = box(*xz(18.6435, 54.3535), *xz(18.6620, 54.3455)) if False else None
ox0, oz0 = xz(18.6435, 54.3535); ox1, oz1 = xz(18.6600, 54.3455)
recs = []
for _, r in b.iterrows():
    g = proj(shapely.from_wkb(r.geometry))
    if not CLIP.contains(g.centroid): continue
    g = g.simplify(0.6, preserve_topology=True)
    if g.area < 12: continue
    c = CLS.get(r['class'], 0)
    if r['class'] is None and r.nm and ('Kości' in r.nm or 'Bazylika' in r.nm or 'Kaplica' in r.nm): c = 1
    cx, cz = g.centroid.x, g.centroid.y
    old = ox0 < cx < ox1 and oz0 < cz < oz1
    h = None
    if r.num_floors and not math.isnan(r.num_floors): h = r.num_floors * 3.1 + 1.5
    if r.height and not math.isnan(r.height) and r.height > 2.5:
        h = max(h or 0, r.height * 1.1)
    if h is None:
        h = DEFH[c]
        if old: h = 15
        if c == 0 and g.area < 40: h = 3.2
    if old and c in (0, 4, 5, 6): c = 7       # old-town tenement
    h = min(max(h, 2.5), 220)
    for p in polys(g):
        rings = [list(p.exterior.coords)[:-1]] + [list(ri.coords)[:-1] for ri in p.interiors if Polygon(ri).area > 20]
        if len(rings[0]) < 3: continue
        recs.append((h, c, rings))
print('buildings', len(recs))
# binary: header, heights u16 (dm), class u8, then int16 stream of rings (units 0.2 m)
hs = np.array([round(h * 10) for h, c, r in recs], np.uint16)
cs = np.array([c for h, c, r in recs], np.uint8)
stream = []
for h, c, rings in recs:
    stream.append(len(rings))
    for ring in rings:
        stream.append(len(ring))
        for x, z in ring: stream += [int(round(x * 5)), int(round(z * 5))]
st = np.array(stream, np.int16)
assert np.abs(np.array(stream)).max() < 32767
Hq = np.round((np.maximum(H, -10) + 10) * 10).astype(np.uint16)
# water mask on terrain grid
wm = np.asarray(wmask.resize((G, G), Image.BILINEAR)) > 100
hdr = struct.pack('<6I', len(recs), len(st), G, int(HALF), 0, 0)
pad = lambda a: a.tobytes() + b'\0' * ((-len(a.tobytes())) % 4)
blob = hdr + pad(Hq) + pad(wm.astype(np.uint8)) + pad(hs) + pad(cs) + pad(st)
open(OUT + '/gdansk.dat', 'wb').write(gzip.compress(blob, 9))
# soften texture a bit, save
img = img.filter(ImageFilter.GaussianBlur(0.6))
img.save(OUT + '/teren.jpg', quality=80, optimize=True)
img.resize((512, 512), Image.LANCZOS).save(OUT + '/mapa.jpg', quality=80)
print('raw', len(blob))
