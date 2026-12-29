"""The picture drawn in eight fixed colours on a coarse grid with ordered dither; each place has its own set.
Palettes and code are original. Ordered (not error-diffusion) dither keeps the pattern still on screen."""
import numpy as np

DESC = "eight colours per place, big pixels, ordered dither"
SOURCE = "idea: https://github.com/hbldh/hitherdither (MIT); no code copied"
OFF = ("focus", "rays", "glow", "vignette", "grain", "flash")
TEXT = 0.          # lyrics are drawn here: lightest colour of the set on its darkest

PALETTES = dict(   # dark to light
    V=("140c24", "3b1f4a", "73315c", "3f6b45", "b8515a", "8d86c9", "eb9a5c", "ffefc4"),    # dusk village
    G=("0b0b22", "25225a", "43418f", "2f5d5a", "a3478d", "7d8fd8", "f08fc0", "fbeaff"),    # night grove
    S=("03040c", "14204a", "24589c", "3f9a7a", "7a2418", "d8561f", "ffb04d", "fff4d6"))    # space and fire
BAYER = (np.array(((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)), np.float32) + .5) / 16 - .5
LUMA = np.array((.2126, .7152, .0722), np.float32)
WEIGHT = np.array((.55, .75, .45), np.float32)   # square roots of how much each channel counts in "nearest"

def post(rgb, depth, meta, frame_index):
    H, W = rgb.shape[:2]; c = max(2, int(round(W / 216.)))
    P = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in PALETTES.get(meta.get("place"), PALETTES["V"])], np.float32) / 255
    p = np.pad(rgb, ((0, -H % c), (0, -W % c), (0, 0)), mode="edge"); h, w = p.shape[0] // c, p.shape[1] // c
    small = p.reshape(h, c, w, c, 3).mean((1, 3))
    small = np.clip((small - .5) * 1.1 + .52 + np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None] * .17, 0, 1)
    d = (((small[:, :, None] - P[None, None]) * WEIGHT) ** 2).sum(-1)
    out = np.repeat(np.repeat(P[d.argmin(-1)], c, 0), c, 1)[:H, :W]
    t = meta.get("text")
    if t is not None:
        on = t > .5; letter = on & (rgb.max(-1) > .85)   # not brightness: pink words are dim in luma
        out = np.where((on & ~letter)[..., None], P[0], out); out = np.where(letter[..., None], P[-1], out)
    return out.astype(np.float32)
