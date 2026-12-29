"""Comic book: punchy flat colour, violet shadows, a printed dot screen, heavy black outlines, a slightly off-register red plate,
characters on twos and speed lines at the big moments.
The dot screen is fixed to the page (screen), so surfaces slide under it when the camera moves, as on a printed panel."""
import numpy as np

DESC = "comic panel: violet shadows, halftone dots, heavy black lines, speed lines on the drops"
SOURCE = "https://github.com/kanaworksai-hue/mochitoon (GPL-3.0) and https://github.com/Daodan317081/reshade-shaders (BSD-3-Clause), ideas only; code written from scratch"
OFF = ("gi", "relief", "focus", "rays", "halo", "vignette", "grain", "tint")
TWOS = 2

def scene(ctx):
    im = ctx.ATLAS; a = np.empty(128 * 128 * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, name in enumerate(ctx.NAMES):   # calmer tiles, so the dots and lines are what one reads
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; k = .8 if name in ("win", "lamp") else .35
        mean = q.mean((0, 1)); q[:] = mean + (q - mean) * k
    im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
    ctx.sun.data.angle = 0.

def frame(ctx, t):
    ctx.sun.data.energy *= 1.4   # the film sets these again every frame
    ctx.rim.data.energy *= 1.3

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def ink(rgb, depth, far, s):
    from scipy.ndimage import gaussian_filter, minimum_filter
    w = max(1, int(round(2.6 * s)))
    soft = gaussian_filter(lum(rgb), 1.3 * s); gy, gx = np.gradient(soft)
    line = np.clip((np.hypot(gx, gy) * s - .042) * 22, 0, 1)
    if depth is not None:
        d = np.maximum(depth * far, .3); inv = 1. / d; p = np.pad(inv, w, mode="edge")
        bend = np.abs(p[w:-w, :-2 * w] + p[w:-w, 2 * w:] - 2 * inv) + np.abs(p[:-2 * w, w:-w] + p[2 * w:, w:-w] - 2 * inv)
        near = minimum_filter(d, 2 * w + 1)
        line = np.maximum(line, np.clip((bend * d - .06) * 10, 0, 1) * np.clip((95 - near) / 45, 0, 1))
    return gaussian_filter(line.astype(np.float32), .5 * s)

def speed_lines(a, meta, s):
    """white rays from the frame edge after a big moment. One pattern per moment, fading with it"""
    import style
    drop = float(meta.get("drop", 0.))
    if drop < .06: return a
    H, W = a.shape[:2]; y, x = np.mgrid[:H, :W].astype(np.float32); dx, dy = x - W / 2, y - H / 2
    ang = (np.arctan2(dy, dx) / (2 * np.pi) + .5) * 220; i = np.floor(ang).astype(np.int64)
    which = sum(1 for m in meta.get("moments", {}).values() if meta.get("t", 0.) >= m - 1e-3)
    pick = style.noise(61 + which, i); start = .60 + .35 * style.noise(91 + which, i)
    r = np.hypot(dx / (W / 2), dy / (H / 2)) / 1.414
    thin = 1 - np.abs(ang - i - .5) * 2
    k = np.clip((pick - .62) * 6, 0, 1) * np.clip((r - start) * 7, 0, 1) * np.clip(thin * 2 - .4, 0, 1) * min(1., drop * 1.3)
    return a * (1 - k[..., None]) + np.array((1.0, .97, .88), np.float32) * k[..., None]

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import median_filter, gaussian_filter
    H, W = rgb.shape[:2]; s = W / 1080
    k = max(3, int(round(5 * s)) | 1)
    flat = median_filter(rgb, size=(k, k, 1))
    l = np.maximum(lum(flat), 1e-3)
    steps = 4.; v = np.clip(l ** .85, 0, 1) * steps; base = np.floor(v); frac = np.clip((v - base - .5) * 6 + .5, 0, 1)
    q = (base + frac) / steps   # four tones with soft joins
    a = flat * np.clip(q / l, .7, 1.8)[..., None]
    g = lum(a)[..., None]; a = np.clip(g + (a - g) * 1.45, 0, 1)
    shadow = np.clip((.46 - q) / .28, 0, 1)[..., None]
    a = a * (1 - .55 * shadow) + np.array((.24, .12, .46), np.float32) * .55 * shadow
    # dot screen: the darker, the fatter the dot
    y, x = np.mgrid[:H, :W].astype(np.float32); cell = max(4., 11 * s); c, n = np.cos(.26), np.sin(.26)
    u, v_ = (x * c + y * n) / cell, (y * c - x * n) / cell
    dist = np.hypot(u - np.floor(u) - .5, v_ - np.floor(v_) - .5) * cell
    dark = np.clip((.66 - gaussian_filter(lum(flat), 3 * s)) / .6, 0, 1)
    radius = np.sqrt(dark) * cell * .52
    dot = np.clip(radius - dist + .5, 0, 1) * (dark > .03)
    a = a * (1 - .42 * dot)[..., None]
    shift = max(1, int(round(2.5 * s))); a[:, shift:, 0] = a[:, :-shift, 0].copy()   # the red plate sits a hair to the side
    line = ink(rgb, depth, meta.get("far", 118.), s)[..., None]
    a = a * (1 - .96 * line) + np.array((.03, .02, .05), np.float32) * .96 * line
    a = speed_lines(a, meta, s)
    return np.clip(a, 0, 1).astype(np.float32)
