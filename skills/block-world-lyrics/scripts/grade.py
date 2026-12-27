"""Bloom, glow streaks, light lens bend, vignette, impact flash. Usage: python grade.py <in> <out>   (folders)"""
import json, os, sys, numpy as np
from PIL import Image, ImageFilter
from multiprocessing import Pool
FLASH = [(21.0, .55, 9, (226, 170, 235)), (31.78, .95, 10, (255, 226, 180)), (37.18, .85, 15, (255, 232, 200))]  # time, strength, decay, colour; times follow film.py, retime together
SPACE = 28.0   # when the film reaches space (stronger glow)
try: DUR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'audio', 'reel.json'))).get('dur', 40.0)
except OSError: DUR = 40.0
_g = {}
def grid(W, H):
    if (W, H) not in _g:
        y, x = np.mgrid[:H, :W].astype(np.float32); nx, ny = (x - W / 2) / (H / 2), (y - H / 2) / (H / 2); r2 = nx * nx + ny * ny; _g[W, H] = r2
    return _g[W, H]
def grade(a, b):
    if os.path.exists(b): return
    src = Image.open(a).convert("RGB"); W, H = src.size; t = int(os.path.basename(a)[1:5]) / 30; r2 = grid(W, H)
    small = src.resize((W // 4, H // 4), Image.BOX); s = np.asarray(small, np.float32); hot = Image.fromarray((s * np.clip((s.max(2, keepdims=True) - 178) / 77, 0, 1)).astype(np.uint8))
    im = np.asarray(src, np.float32); space = min(1, max(0, t - SPACE)); glow = 0
    for rad, k in ((W * .0022, .34), (W * .008, .30), (W * .028, .24 + .22 * space)): glow = glow + np.asarray(hot.filter(ImageFilter.GaussianBlur(rad)).resize((W, H), Image.BICUBIC), np.float32) * k
    im = 255 - (255 - im) * (255 - np.clip(glow, 0, 255)) / 255
    x = im / 255; x = x + .10 * (x * x * (3 - 2 * x) - x); l = x.mean(2, keepdims=True); im = (l + (x - l) * 1.06) * 255    # a little contrast and colour
    im *= (1 - .30 * np.clip(r2 - .35, 0, 1))[..., None]
    for t0, k, d, c in FLASH:
        if t >= t0 - .035: q = k * np.exp(-max(0, t - t0) * d); im = im + (np.array(c, np.float32) - im) * q if q > .01 else im
    if t > DUR - .4: im = im * max(0, 1 - (t - DUR + .4) / .35)
    im += np.random.default_rng(int(t * 30)).normal(0, 1.1, (H, W, 1)).astype(np.float32)
    Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).save(b, compress_level=1)
if __name__ == "__main__":
    a, b = sys.argv[1:3]; os.makedirs(b, exist_ok=True); L = sorted(f for f in os.listdir(a) if f.endswith(".png"))
    with Pool(6) as p: p.starmap(grade, [(os.path.join(a, f), os.path.join(b, f)) for f in L], chunksize=4)
