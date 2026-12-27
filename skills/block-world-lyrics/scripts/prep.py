"""Makes data/glyphs.json (serif pixel font), data/land.npy and data/coast.npy (block Earth). Run: python scripts/prep.py
Needs WORLD_ATLAS_JSON = path to countries-110m.json (npm package world-atlas; data from Natural Earth).
BLOCKWORLD_FONT = a serif bold .ttf (default georgiab.ttf, installed with Windows)."""
import json, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.makedirs(ROOT + "/data", exist_ok=True)
f = ImageFont.truetype(os.environ.get("BLOCKWORLD_FONT", "georgiab.ttf"), 19)   # capitals come out about 13 pixels tall
G = {}
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ'":
    im = Image.new("L", (40, 40)); ImageDraw.Draw(im).text((8, 8), ch, font=f, fill=255)
    G[ch] = np.asarray(im) > 118
base = max(np.where(G["H"].any(1))[0]); top = min(np.where(G["H"].any(1))[0])
out = {}
for ch, a in G.items():
    c = np.where(a.any(0))[0]; b = a[top - 1:base + 2, c[0]:c[-1] + 1]
    out[ch] = ["".join("#" if v else "." for v in r) for r in b]
json.dump(out, open(ROOT + "/data/glyphs.json", "w"))
for w in ("ABC", "XYZ"):   # print a few glyphs to check them by eye
    for r in range(len(out["G"])): print("  ".join(out[c][r] for c in w))
# Natural Earth 110m (public domain), as packaged by world-atlas
J = json.load(open(os.environ["WORLD_ATLAS_JSON"]))
sc, tr = J["transform"]["scale"], J["transform"]["translate"]
arcs = [np.cumsum(np.array(a), 0) * sc + tr for a in J["arcs"]]
im = Image.new("L", (1440, 720)); d = ImageDraw.Draw(im)
for g in J["objects"]["countries"]["geometries"]:
    polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"] if g["type"] == "MultiPolygon" else []
    for p in polys:
        pts = np.concatenate([arcs[i] if i >= 0 else arcs[~i][::-1] for i in p[0]])
        if np.ptp(pts[:, 0]) > 350 and pts[:, 1].mean() > -60:   # crosses the date line
            pts[:, 0] = np.where(pts[:, 0] < 0, pts[:, 0] + 360, pts[:, 0])
        d.polygon([((x + 180) * 4, (90 - y) * 4) for x, y in pts], fill=255)
land = np.asarray(im) > 0
land[-60:] = True
np.save(ROOT + "/data/land.npy", land)
coast = nd.distance_transform_edt(~land); np.save(ROOT + "/data/coast.npy", coast.astype(np.float32))
Image.fromarray((land * 255).astype(np.uint8)).resize((720, 360)).save(ROOT + "/data/land.png")
