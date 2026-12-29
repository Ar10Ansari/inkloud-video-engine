"""The world retyped: one glowing character per cell, chosen by brightness, with | / - \\ drawn along strong edges.
Font bitmaps and code are original. Lyrics stay as the clean picture, drawn sharp on top (TEXT = 1)."""
import numpy as np

DESC = "full-colour text characters on black, edges drawn with line characters"
SOURCE = "idea: https://github.com/nvneik3d/BlendSCII (GPL-3.0) and https://github.com/vickussya/ascii_shader_eevee (MIT); no code copied"
OFF = ("focus", "rays", "vignette", "grain")
TEXT = 1.

_ART = (   # 5 x 7, rows top to bottom; the first ten run from empty to full, then the four edge strokes
    "..... ..... ..... ..... ..... ..... .....",   # space
    "..... ..... ..... ..... ..... ..#.. .....",   # .
    "..... ..#.. ..... ..... ..... ..#.. .....",   # :
    "..... ..... ..... .###. ..... ..... .....",   # -
    "..... ..#.. ..#.. ##### ..#.. ..#.. .....",   # +
    "..... #.#.# .###. ##### .###. #.#.# .....",   # *
    "..... .###. #...# #...# #...# .###. .....",   # o
    ".#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.",   # #
    ".###. #...# #.### #.#.# #.### #.... .####",   # @
    "##### ##.## #.#.# ##### #.#.# ##.## #####",   # block
    "..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",   # |
    "....# ....# ...#. ..#.. .#... #.... #....",   # /
    "..... ..... ..... ##### ..... ..... .....",   # -
    "#.... #.... .#... ..#.. ...#. ....# ....#")   # backslash
RAMP = 10
FONT = np.array([[[q == "#" for q in row] for row in g.split()] for g in _ART], np.float32)
LUMA = np.array((.2126, .7152, .0722), np.float32)

def post(rgb, depth, meta, frame_index):
    H, W = rgb.shape[:2]; s = max(1, int(round(W / 540.))); cw, ch = 6 * s, 8 * s
    p = np.pad(rgb, ((0, -H % ch), (0, -W % cw), (0, 0)), mode="edge"); h, w = p.shape[0] // ch, p.shape[1] // cw
    mean = p.reshape(h, ch, w, cw, 3).mean((1, 3)); l = mean @ LUMA
    idx = np.clip((np.clip((l - .03) / .80, 0, 1) ** .8 * RAMP).astype(int), 0, RAMP - 1)
    q = np.pad(l, 1, mode="edge"); gx = (q[1:-1, 2:] - q[1:-1, :-2]) / 2; gy = (q[2:, 1:-1] - q[:-2, 1:-1]) / 2
    edge = np.hypot(gx, gy) > .11
    stroke = np.where(np.abs(gx) > 2 * np.abs(gy), 0, np.where(np.abs(gy) > 2 * np.abs(gx), 2, np.where(gx * gy > 0, 1, 3)))
    idx = np.where(edge, RAMP + stroke, idx)
    glyphs = np.zeros((len(FONT), ch, cw), np.float32); glyphs[:, :7 * s, :5 * s] = FONT.repeat(s, 1).repeat(s, 2)
    ink = glyphs[idx].transpose(0, 2, 1, 3).reshape(h * ch, w * cw)[:H, :W, None]
    top = np.maximum(mean.max(-1, keepdims=True), 1e-3)
    bright = mean / top * np.clip(top * 1.25 + .18, 0, 1)                      # same hue, lifted so it reads as lit phosphor
    bright = np.repeat(np.repeat(bright, ch, 0), cw, 1)[:H, :W]; back = np.repeat(np.repeat(mean * .16, ch, 0), cw, 1)[:H, :W]
    return (back * (1 - ink) + bright * ink).astype(np.float32)
