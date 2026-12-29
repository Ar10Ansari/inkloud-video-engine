"""Falling code rain over the block world. The picture turns into a dim green version of itself and columns of small
glyphs run down it, brighter where the blocks underneath are bright or near, with block outlines taken from the depth.
The glyphs are random dot patterns made here (no font). Everything is fixed to the column and the song time."""
import numpy as np
import style

DESC = "green falling glyphs with the block world showing through them"
SOURCE = "https://github.com/Rezmason/matrix (MIT; visual idea only, no code, fonts or images taken)"
OFF = ("vignette",)
TEXT = 1.0
N_GLYPHS = 64

def _atlas(cell):
    """N_GLYPHS random 5 x 7 dot shapes, scaled to cell x cell with a gap round each"""
    bits = (style.noise(101, np.arange(N_GLYPHS)[:, None, None], np.arange(7)[None, :, None], np.arange(5)[None, None, :]) < .46).astype(np.float32)
    bits[:, :, 2] = np.maximum(bits[:, :, 2], (style.noise(102, np.arange(N_GLYPHS)[:, None], np.arange(7)[None, :]) < .35))   # a loose spine, so they read as signs
    u = (np.arange(cell) + .5) / cell
    ix = np.floor((u - .12) / .76 * 5).astype(int); iy = np.floor((u - .05) / .90 * 7).astype(int)
    okx = (ix >= 0) & (ix < 5); oky = (iy >= 0) & (iy < 7)
    A = bits[:, np.clip(iy, 0, 6)][:, :, np.clip(ix, 0, 4)]
    return A * (oky[:, None] & okx[None, :])[None]

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import maximum_filter, gaussian_filter
    H, W = rgb.shape[:2]; song = float(meta["song"])
    cell = max(7, int(round(W / 60)))
    rows, cols = H // cell + 1, W // cell + 1
    cx = np.arange(cols)[None, :]; cy = np.arange(rows)[:, None]
    # two streams per column
    bright = np.zeros((rows, cols), np.float32); head = np.zeros((rows, cols), np.float32)
    for s in range(2):
        speed = 6 + 14 * style.noise(110 + s, cx)                    # cells a second
        tail = 8 + 22 * style.noise(120 + s, cx)
        period = rows + tail + 6 + 20 * style.noise(130 + s, cx)
        pos = (song * speed + style.noise(140 + s, cx) * period) % period
        d = pos - cy                                                  # how far behind the head
        v = np.where((d >= 0) & (d < tail), np.clip(1 - d / tail, 0, 1) ** 1.5, 0.)
        bright = np.maximum(bright, v.astype(np.float32))
        head = np.maximum(head, ((d >= 0) & (d < 1)).astype(np.float32))
    rate = 1.0 + 5.0 * style.noise(150, cx, cy)
    step = np.floor(song * rate + 40 * style.noise(151, cx, cy)).astype(np.int64)
    which = (style.noise(152, cx, cy, step) * N_GLYPHS).astype(int) % N_GLYPHS
    A = _atlas(cell)
    glyph = A[which].transpose(0, 2, 1, 3).reshape(rows * cell, cols * cell)[:H, :W]
    up = lambda a: np.repeat(np.repeat(a, cell, 0), cell, 1)[:H, :W]
    B, Hd = up(bright), up(head)
    lum = (rgb @ np.array((.3, .59, .11), np.float32)).astype(np.float32)
    near = 0.; edge = np.zeros((H, W), np.float32)
    if depth is not None:
        d = depth * meta["far"]
        near = np.clip(1 - d / 60., 0, 1)
        gy = np.abs(d - np.roll(d, max(1, W // 540), 0)); gx = np.abs(d - np.roll(d, max(1, W // 540), 1))
        edge = np.clip((np.maximum(gx, gy) / (d + 1.) - .03) * 9, 0, 1) * (depth < .995)
        edge[:2] = 0; edge[:, :2] = 0
    under = np.clip(lum * 1.15, 0, 1) ** 1.25
    green = np.array((.10, 1.0, .36), np.float32)
    out = under[..., None] * np.array((.10, .52, .22), np.float32) + rgb * .10
    out = out + (edge * (.22 + .10 * meta["beat"]))[..., None] * green
    shine = glyph * B * np.clip(.30 + .85 * under + .35 * near, 0, 1.25) * (.85 + .35 * meta["drop"])
    out = out + shine[..., None] * green
    out = out + (glyph * Hd * .75)[..., None] * np.array((.70, 1.0, .80), np.float32)
    out = out + gaussian_filter((shine * .9).astype(np.float32), W * .004)[..., None] * green * .5
    # calm, darker ground behind the lyrics
    text = maximum_filter(meta["text"], size=max(3, int(W * .022)))
    text = np.clip(gaussian_filter(text.astype(np.float32), W * .006), 0, 1)[..., None]
    calm = rgb * .25 + under[..., None] * np.array((.02, .14, .06), np.float32)
    out = out * (1 - text) + calm * text
    return np.clip(out, 0, 1).astype(np.float32)
