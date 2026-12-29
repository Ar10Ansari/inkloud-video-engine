"""1990s television anime: flat cel colour with blue shadows, thin plum lines, characters on twos, a soft diffusion filter,
lifted blacks and colour that bleeds a little sideways, as from an old master tape. The film's own grain stays on."""
import numpy as np

DESC = "90s anime cel: flat colour, blue shadows, thin lines, soft bloom, characters on twos"
SOURCE = "https://github.com/taro8/blender-90s-anime-shader (GPL-3.0, author asks for credit), idea only; code written from scratch"
OFF = ("gi", "relief", "rays")
TWOS = 2

def scene(ctx):
    im = ctx.ATLAS; a = np.empty(128 * 128 * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, name in enumerate(ctx.NAMES):   # painted-background flatness: only a trace of the block texture stays
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; k = .75 if name in ("win", "lamp") else .25
        mean = q.mean((0, 1)); q[:] = mean + (q - mean) * k
    im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
    ctx.sun.data.angle = 0.

def frame(ctx, t):
    ctx.sun.data.energy *= 1.25   # the film sets these again every frame
    for l in ctx.cast: l.data.energy *= 1.2

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import median_filter, gaussian_filter, gaussian_filter1d, minimum_filter
    H, W = rgb.shape[:2]; s = W / 1080
    k = max(3, int(round(5 * s)) | 1)
    flat = median_filter(rgb, size=(k, k, 1))
    l = np.maximum(lum(flat), 1e-3); broad = gaussian_filter(l, 1.5 * s)
    def step(at, w=.035): q = np.clip((broad - at + w) / (2 * w), 0, 1); return q * q * (3 - 2 * q)
    mid, lit = step(.24), step(.55)
    level = .15 + .25 * mid + .36 * lit   # three cel tones
    tone = level * .72 + broad * .28
    a = flat * np.clip(tone / np.maximum(broad, .04), .65, 1.7)[..., None]
    g = lum(a)[..., None]; a = g + (a - g) * 1.12
    shade = (1 - mid)[..., None]; half = (mid * (1 - lit))[..., None]; top = lit[..., None]
    a = a * (1 + shade * (np.array((.80, .86, 1.20), np.float32) - 1) + half * (np.array((.93, .95, 1.08), np.float32) - 1) + top * (np.array((1.06, 1.01, .93), np.float32) - 1))
    a = a + shade * np.array((.0, .008, .045), np.float32)
    if depth is not None:
        w = max(1, int(round(1.0 * s))); d = np.maximum(depth * meta.get("far", 118.), .3); inv = 1. / d; p = np.pad(inv, w, mode="edge")
        bend = np.abs(p[w:-w, :-2 * w] + p[w:-w, 2 * w:] - 2 * inv) + np.abs(p[:-2 * w, w:-w] + p[2 * w:, w:-w] - 2 * inv)
        line = np.clip((bend * d - .06) * 10, 0, 1) * np.clip((80 - minimum_filter(d, 2 * w + 1)) / 40, 0, 1)
    else: line = np.zeros((H, W), np.float32)
    soft = gaussian_filter(lum(flat), 1.0 * s); gy, gx = np.gradient(soft)
    line = np.maximum(line, np.clip((np.hypot(gx, gy) * s - .07) * 14, 0, 1) * .6)
    line = gaussian_filter(line.astype(np.float32), .5 * s)[..., None]
    a = a * (1 - .85 * line) + np.array((.20, .09, .16), np.float32) * .85 * line
    a = np.clip(a, 0, 1).astype(np.float32)
    # diffusion filter: bright things glow softly over their surroundings
    glow = gaussian_filter(np.clip(a - .58, 0, 1) * 2.0, (10 * s, 10 * s, 0))
    a = 1 - (1 - a) * (1 - np.clip(glow * np.array((1.0, .90, .92), np.float32) * .8, 0, 1))
    a = a * .78 + gaussian_filter(a, (1.3 * s, 1.3 * s, 0)) * .22
    y = lum(a)[..., None]; a = y + gaussian_filter1d(a - y, 2.6 * s, axis=1)   # tape colour bleeds sideways
    a = a * .91 + np.array((.045, .040, .075), np.float32)
    return np.clip(a, 0, 1).astype(np.float32)
