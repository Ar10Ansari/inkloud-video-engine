"""Sketchbook: graphite hatching and doubled, slightly wobbling ink outlines on cream paper, with a faint colour wash.
Darker things get more hatching directions. Hatching and paper are fixed to the screen, so they do not boil or crawl.
The impact flash, glow and vignette are off, because coloured light does not belong on paper; the lyrics keep their own colours."""
from functools import lru_cache
import numpy as np

DESC = "pencil and ink on paper: cross-hatched shadows, sketchy outlines, faint colour wash"
SOURCE = "https://github.com/heitorrapela/xdog (MIT) and https://github.com/kanaworksai-hue/senga-sketch (GPL-3.0), ideas only; code written from scratch"
OFF = ("gi", "relief", "focus", "rays", "halo", "glow", "grain", "tint", "vignette", "flash")

def vn(u, v, seed):
    import style
    i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64); a, b = (u - i).astype(np.float32), (v - j).astype(np.float32)
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    top = style.noise(seed, i, j) * (1 - a) + style.noise(seed, i + 1, j) * a
    bot = style.noise(seed, i, j + 1) * (1 - a) + style.noise(seed, i + 1, j + 1) * a
    return top * (1 - b) + bot * b

@lru_cache(maxsize=16)
def field(H, W, long, short, angle, seed):
    s = W / 1080; y, x = np.mgrid[:H, :W].astype(np.float32); c, n = np.cos(angle), np.sin(angle)
    return vn((x * c + y * n) / max(1., long * s), (y * c - x * n) / max(1., short * s), seed).astype(np.float32)

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def outline(rgb, depth, far, s):
    from scipy.ndimage import gaussian_filter, minimum_filter
    w = max(1, int(round(1.3 * s)))
    l = lum(rgb) ** .6   # lifts the night scenes, so their edges are found too
    fine, wide = gaussian_filter(l, 1.3 * s), gaussian_filter(l, 2.6 * s)
    gy, gx = np.gradient(fine)
    line = np.clip((np.hypot(gx, gy) * s - .032) * 20, 0, 1) * .8 + np.clip((wide - fine - .012) * 14, 0, 1) * .4
    if depth is not None:
        d = np.maximum(depth * far, .3); inv = 1. / d; p = np.pad(inv, w, mode="edge")
        bend = np.abs(p[w:-w, :-2 * w] + p[w:-w, 2 * w:] - 2 * inv) + np.abs(p[:-2 * w, w:-w] + p[2 * w:, w:-w] - 2 * inv)
        near = minimum_filter(d, 2 * w + 1)
        line = np.maximum(line, np.clip((bend * d - .05) * 9, 0, 1) * np.clip((95 - near) / 45, 0, 1))
    return np.clip(line, 0, 1).astype(np.float32)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, map_coordinates
    H, W = rgb.shape[:2]; s = W / 1080; y, x = np.mgrid[:H, :W].astype(np.float32)
    jx = (field(H, W, 26, 26, 0., 71) - .5) * 5 * s; jy = (field(H, W, 26, 26, 0., 72) - .5) * 5 * s
    soft = gaussian_filter(lum(rgb), 1.8 * s)
    dark = np.clip(1 - np.clip(soft, 0, 1) ** .6, 0, .82)   # capped: black sky stays hatching, never a solid slab
    period = max(4., 9 * s); hatch = np.zeros((H, W), np.float32)
    for angle, start, seed in ((.78, .14, 73), (-.70, .40, 74), (.16, .62, 75)):
        u = ((x + jx * .6) * np.cos(angle) + (y + jy * .6) * np.sin(angle)) / period
        dist = np.abs(u - np.floor(u) - .5) * period
        amount = np.clip((dark - start) / .28, 0, 1)
        width = period * (.07 + .17 * amount)
        press = .55 + .9 * field(H, W, 60, 7, angle - 1.5708, seed)   # strokes start and fade
        hatch = 1 - (1 - hatch) * (1 - np.clip(width - dist + .5, 0, 1) * np.clip(amount * 2, 0, 1) * np.clip(press, 0, 1) * .8)
    line = outline(rgb, depth, meta.get("far", 118.), s)
    one = map_coordinates(line, [y + jy, x + jx], order=1, mode="nearest")
    two = map_coordinates(line, [y - jx * 1.3, x + jy * 1.3], order=1, mode="nearest")
    line = np.maximum(one, two * .45)   # a second, lighter pass of the pen
    grain = field(H, W, 3, 3, 0., 76)
    paper = np.array((.955, .930, .870), np.float32) * (1 + .07 * (grain - .5) + .05 * (field(H, W, 90, 90, 0., 77) - .5))[..., None]
    wash = gaussian_filter(rgb, (5 * s, 5 * s, 0)); wash = wash - lum(wash)[..., None]
    a = np.clip(paper + wash * .38 - (.16 * dark)[..., None], 0, 1)
    lead = np.clip(hatch * (.6 + .8 * grain), 0, 1)[..., None]
    a = a * (1 - lead) + np.array((.22, .22, .26), np.float32) * lead
    pen = np.clip(line * .95, 0, 1)[..., None]
    a = a * (1 - pen) + np.array((.09, .08, .11), np.float32) * pen
    return np.clip(a, 0, 1).astype(np.float32)
