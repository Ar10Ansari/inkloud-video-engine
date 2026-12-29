"""Hand-painted finish. PAINT=oil (default) | watercolour | crayon chooses the medium; the Blender frames are the same for all three,
so one set of rendered frames can be graded in any of them (move or delete the graded folder first).
All brush and paper patterns are fixed to the screen: they never crawl between frames, but they do not stick to surfaces either."""
import os
from functools import lru_cache
import numpy as np

DESC = "painted blocks: oil dabs, watercolour washes or wax crayon (PAINT=oil|watercolour|crayon)"
SOURCE = "https://github.com/yoch/pykuwahara (GPL-3.0), idea of the Kuwahara paint filter only; code written from scratch"
OFF = ("relief", "focus", "grain")
MEDIA = ("oil", "watercolour", "crayon")

def medium():
    m = os.environ.get("PAINT", "oil").strip().lower() or "oil"
    if m == "watercolor": m = "watercolour"
    if m not in MEDIA: raise SystemExit(f"PAINT={m}: choose one of {', '.join(MEDIA)}")
    return m

def variant():
    m = medium(); return "" if m == "oil" else m

def scene(ctx):
    medium()   # a wrong name stops before any frame is rendered

def vn(u, v, seed):
    """smooth value noise 0..1 at float coordinates, the same every run"""
    import style
    i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64); a, b = (u - i).astype(np.float32), (v - j).astype(np.float32)
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    top = style.noise(seed, i, j) * (1 - a) + style.noise(seed, i + 1, j) * a
    bot = style.noise(seed, i, j + 1) * (1 - a) + style.noise(seed, i + 1, j + 1) * a
    return top * (1 - b) + bot * b

@lru_cache(maxsize=24)
def field(H, W, long, short, angle, seed):
    """noise stretched into strokes: `long` px along `angle`, `short` px across, on a 1080-wide picture"""
    s = W / 1080; y, x = np.mgrid[:H, :W].astype(np.float32); c, n = np.cos(angle), np.sin(angle)
    return vn((x * c + y * n) / max(1., long * s), (y * c - x * n) / max(1., short * s), seed).astype(np.float32)

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def dabs(rgb, r):
    """soft Kuwahara: each pixel takes mostly the calmest of the four squares around it, which leaves flat dabs with firm edges"""
    from scipy.ndimage import uniform_filter
    H, W = rgb.shape[:2]; h = max(1, r // 2); size = 2 * h + 1
    p = np.pad(rgb, ((h, h), (h, h), (0, 0)), mode="edge"); l = lum(p)
    mean = uniform_filter(p, (size, size, 1), mode="nearest"); ml = uniform_filter(l, size, mode="nearest"); var = np.maximum(0, uniform_filter(l * l, size, mode="nearest") - ml * ml)
    out = np.zeros_like(rgb); tot = np.zeros((H, W, 1), np.float32)
    for dy in (0, 2 * h):
        for dx in (0, 2 * h):
            w = (1. / (var[dy:dy + H, dx:dx + W] + 6e-4) ** 2).astype(np.float32)[..., None]
            out += mean[dy:dy + H, dx:dx + W] * w; tot += w
    return out / tot

def warp(rgb, amp, cell, seed):
    """ragged brush edges: every pixel is picked up a little way off"""
    from scipy.ndimage import map_coordinates
    H, W = rgb.shape[:2]; s = W / 1080; y, x = np.mgrid[:H, :W].astype(np.float32)
    dx = (field(H, W, cell, cell, 0., seed) - .5) * 2 * amp * s; dy = (field(H, W, cell, cell, 0., seed + 1) - .5) * 2 * amp * s
    return np.stack([map_coordinates(rgb[..., c], [y + dy, x + dx], order=1, mode="nearest") for c in range(3)], -1)

def saturate(a, k): l = lum(a)[..., None]; return l + (a - l) * k

def oil(rgb, s):
    a = dabs(warp(rgb, 5.0, 11, 11), max(2, int(round(9 * s))))
    H, W = a.shape[:2]
    one, two = field(H, W, 34, 5, .55, 21), field(H, W, 34, 5, -.75, 22)
    pick = np.clip((field(H, W, 130, 130, 0., 23) - .5) * 5 + .5, 0, 1); bristle = one * pick + two * (1 - pick)
    k = max(1, int(round(2 * s))); ridge = bristle - np.roll(bristle, (k, k), (0, 1))   # thick paint catches light from one side
    a = saturate(a, 1.18) * (1 + .13 * (bristle - .5) + .22 * ridge)[..., None]
    weave = field(H, W, 3, 3, 0., 24)
    return a + (.035 * (weave - .5))[..., None]

def watercolour(rgb, s):
    from scipy.ndimage import gaussian_filter
    a = dabs(warp(rgb, 7.0, 22, 31), max(2, int(round(11 * s))))
    H, W = a.shape[:2]; a = gaussian_filter(a, (1.4 * s, 1.4 * s, 0))
    l = lum(a); rim = np.clip(np.abs(l - gaussian_filter(l, 4 * s)) * 5, 0, 1)   # pigment dries darker at the edge of a wash
    paper = np.array((.965, .945, .895), np.float32)
    pigment = np.maximum(0, paper - saturate(a, 1.12)) * .86
    bloom, grain = field(H, W, 70, 70, 0., 32), field(H, W, 3, 3, 0., 33)
    density = 1 + .42 * (bloom - .5) + .38 * (grain - .5) + .45 * rim
    return paper - pigment * density[..., None] + (.03 * (field(H, W, 8, 8, 0., 34) - .5))[..., None]

def crayon(rgb, s):
    from scipy.ndimage import gaussian_filter
    a = dabs(warp(rgb, 3.0, 7, 41), max(2, int(round(5 * s))))
    H, W = a.shape[:2]; a = saturate(a, 1.3); l = lum(a)
    stroke = field(H, W, 46, 4, -.8, 42) * .6 + field(H, W, 30, 4, -1.05, 43) * .4; tooth = field(H, W, 3, 3, 0., 44)
    cover = np.clip(.80 + 1.5 * (stroke - .5) + 1.0 * (tooth - .5) + .25 * (.5 - l), .12, 1)[..., None]   # hard pressure where it is dark
    paper = np.array((.955, .93, .875), np.float32)
    out = paper * (1 - cover) + a * cover
    soft = gaussian_filter(l, 1.2 * s); gy, gx = np.gradient(soft)
    line = np.clip((np.hypot(gx, gy) * s - .035) * 14, 0, 1) * np.clip(tooth * 1.6, 0, 1)
    return out * (1 - .6 * line)[..., None]

def post(rgb, depth, meta, frame_index):
    s = rgb.shape[1] / 1080
    out = dict(oil=oil, watercolour=watercolour, crayon=crayon)[medium()](rgb, s)
    return np.clip(out, 0, 1).astype(np.float32)
