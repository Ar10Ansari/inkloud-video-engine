"""Two prints in one style. PRINT=auto (default): the village and the grove are a colour woodcut, space is a blueprint.
PRINT=woodcut or PRINT=blueprint holds one of them for the whole film.
Woodcut: carved line screen that thickens in shadow (wavy in the sky, slanted on solid things), three colour blocks printed a little
off register, black key lines, cream paper. Blueprint: white drafting lines on Prussian blue with a measuring grid.
Approximation: the carving follows the screen, not the form of each object. Changing PRINT needs only a new grade, not a new render."""
import os
from functools import lru_cache
import numpy as np

DESC = "colour woodcut on the ground, white-on-blue blueprint in space (PRINT=auto|woodcut|blueprint)"
SOURCE = "https://github.com/darkwave3d-rgb/Matita (GPL-3.0), idea only; code written from scratch"
OFF = ("gi", "relief", "focus", "rays", "halo", "glow", "grain", "tint", "vignette", "flash")
PRINTS = ("auto", "woodcut", "blueprint")

def chosen():
    p = os.environ.get("PRINT", "auto").strip().lower() or "auto"
    if p not in PRINTS: raise SystemExit(f"PRINT={p}: choose one of {', '.join(PRINTS)}")
    return p

def scene(ctx):
    chosen()   # a wrong name stops before any frame is rendered
    im = ctx.ATLAS; a = np.empty(128 * 128 * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, name in enumerate(ctx.NAMES):
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; k = .8 if name in ("win", "lamp") else .4
        mean = q.mean((0, 1)); q[:] = mean + (q - mean) * k
    im.pixels.foreach_set(a.ravel()); im.update(); im.pack()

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

def key_lines(rgb, depth, far, s, wide):
    from scipy.ndimage import gaussian_filter, minimum_filter
    w = max(1, int(round(wide * s)))
    soft = gaussian_filter(lum(rgb) ** .7, 1.4 * s); gy, gx = np.gradient(soft)
    line = np.clip((np.hypot(gx, gy) * s - .036) * 20, 0, 1)
    if depth is not None:
        d = np.maximum(depth * far, .3); inv = 1. / d; p = np.pad(inv, w, mode="edge")
        bend = np.abs(p[w:-w, :-2 * w] + p[w:-w, 2 * w:] - 2 * inv) + np.abs(p[:-2 * w, w:-w] + p[2 * w:, w:-w] - 2 * inv)
        near = minimum_filter(d, 2 * w + 1)
        line = np.maximum(line, np.clip((bend * d - .055) * 9, 0, 1) * np.clip((95 - near) / 45, 0, 1))
    return gaussian_filter(line.astype(np.float32), .5 * s)

def woodcut(rgb, depth, far, s):
    from scipy.ndimage import gaussian_filter
    H, W = rgb.shape[:2]; y, x = np.mgrid[:H, :W].astype(np.float32)
    calm = gaussian_filter(rgb, (3 * s, 3 * s, 0)); l = np.clip(lum(calm), 0, 1)
    paper = np.array((.935, .880, .750), np.float32) * (1 + .09 * (field(H, W, 40, 3, 0., 81) - .5) + .05 * (field(H, W, 3, 3, 0., 82) - .5))[..., None]
    # colour blocks: each pixel goes to the nearest of a few inks
    inks = np.array(((.93, .86, .71), (.78, .28, .16), (.90, .62, .24), (.36, .50, .32), (.24, .41, .60), (.57, .42, .57), (.20, .20, .31)), np.float32)
    g = lum(calm)[..., None]; vivid = np.clip(g + (calm - g) * 1.6, 0, 1); vivid = vivid * np.clip(.62 / np.maximum(g, .12), .8, 2.2)
    weight = np.stack([np.exp(-((vivid - c) ** 2).sum(-1) * 26) for c in inks], -1) + 1e-9
    colour = (weight / weight.sum(-1, keepdims=True)).astype(np.float32) @ inks
    off = max(1, int(round(3 * s))); colour = np.roll(colour, (off, -off), (0, 1)); colour[:off] = colour[off]; colour[:, -off:] = colour[:, -off - 1:-off]
    a = colour * (paper / paper.max())
    # carving
    dark = np.clip(1 - l ** .55, 0, 1)   # lifted: the night scenes must not print solid
    sky = gaussian_filter((depth > .995).astype(np.float32), 1.0 * s) if depth is not None else np.zeros((H, W), np.float32)
    period = max(5., 11 * s); wobble = (field(H, W, 55, 55, 0., 83) - .5) * 9 * s
    wave = np.sin(x / (38 * s) + np.sin(y / (90 * s)) * 2.2) * 6 * s
    bend = gaussian_filter(l, 9 * s) * 22 * s   # lines swell round light and shade
    def screen(v):
        u = v / period; tri = np.abs(u - np.floor(u) - .5) * 2
        return np.clip((np.clip(dark * 1.05 - .08, 0, .92) - tri) * period / 2 + .5, 0, 1)
    solid = screen(y * .819 + x * .574 + wobble + bend)
    air = screen(y + wave + wobble * .5)
    cut = solid * (1 - sky) + air * sky
    cut = np.maximum(cut, np.clip((dark - .86) * 12, 0, 1) * (field(H, W, 22, 3, -.6, 84) < .80))   # solid black with a few gouge marks left
    cut = cut * np.clip(.72 + .6 * field(H, W, 5, 5, 0., 85), 0, 1)   # uneven inking
    ink = np.array((.075, .070, .140), np.float32)
    a = a * (1 - cut[..., None]) + ink * cut[..., None]
    line = key_lines(rgb, depth, far, s, 1.9)[..., None]
    return a * (1 - .95 * line) + ink * .95 * line

def blueprint(rgb, depth, far, s):
    from scipy.ndimage import gaussian_filter
    H, W = rgb.shape[:2]; y, x = np.mgrid[:H, :W].astype(np.float32)
    l = np.clip(lum(gaussian_filter(rgb, (1.5 * s, 1.5 * s, 0))), 0, 1)
    ground = np.array((.045, .185, .420), np.float32) * (1 + .22 * (field(H, W, 260, 260, 0., 91) - .5) + .10 * (field(H, W, 3, 3, 0., 92) - .5))[..., None]
    a = ground + (l ** 1.6 * .30)[..., None] * np.array((.55, .75, .85), np.float32)
    def rule(step, width):
        dx = np.abs((x + step / 2) % step - step / 2); dy = np.abs((y + step / 2) % step - step / 2)
        return np.clip(width - np.minimum(dx, dy) + .5, 0, 1)
    small = max(8., 54 * s)
    grid = np.maximum(rule(small, .5 * s) * .10, rule(small * 5, 1.0 * s) * .20)
    a = a * (1 - grid[..., None]) + np.array((.70, .84, .95), np.float32) * grid[..., None]
    # section hatching on the bright masses, like cut material in a drawing
    u = (x + y) / max(5., 13 * s); hatch = np.clip(1.1 * s - np.abs(u - np.floor(u) - .5) * max(5., 13 * s) + .5, 0, 1) * np.clip((l - .5) * 4, 0, 1) * .35
    line = np.maximum(key_lines(rgb, depth, far, s, 1.3), hatch)
    line = (line * np.clip(.68 + .65 * field(H, W, 4, 4, 0., 93), 0, 1))[..., None]
    return a * (1 - line) + np.array((.90, .95, 1.0), np.float32) * line

def variant():
    p = chosen(); return "" if p == "auto" else p

def post(rgb, depth, meta, frame_index):
    s = rgb.shape[1] / 1080; p = chosen()
    if p == "auto": p = "blueprint" if meta.get("place") == "S" else "woodcut"
    out = (blueprint if p == "blueprint" else woodcut)(rgb, depth, meta.get("far", 118.), s)
    return np.clip(out, 0, 1).astype(np.float32)
