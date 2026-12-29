"""Pixel-sort glitch in numpy. In some upright strips, runs of pixels inside a brightness window are sorted dark to
light, so they melt into streaks. Small between beats, large on the story's big moments. The strips are chosen once a
beat and the choice does not flicker. Lyrics break every run, so no lyric pixel is ever moved."""
import numpy as np
import style

DESC = "parts of the picture melt into sorted streaks on the beat, heavily at the big moments"
SOURCE = "https://github.com/satyarth/pixelsort (MIT; idea only, written from scratch)"
TEXT = 1.0

def _sort_columns(img, lum, free, length, offset):
    """sort each column inside runs of `free` pixels no longer than `length`; other pixels stay"""
    h, w = lum.shape
    y = np.arange(h)[:, None] + offset[None, :]
    start = np.ones((h, w), bool)
    start[1:] = ~free[1:] | ~free[:-1] | ((y[1:] // length) != (y[:-1] // length))
    run = np.cumsum(start, axis=0)
    order = np.argsort(run * 2.0 + np.clip(lum, 0, 1), axis=0, kind="stable")
    return np.take_along_axis(img, order[..., None], axis=0)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import maximum_filter
    H, W = rgb.shape[:2]
    k = max(1, int(round(W / 360)))                 # streak pixels as chunky as the world's
    h, w = H // k, W // k
    small = rgb[:h * k, :w * k].reshape(h, k, w, k, 3).mean((1, 3)).astype(np.float32)
    text = maximum_filter(meta["text"], size=max(3, int(W * .014)))
    tsmall = text[:h * k, :w * k].reshape(h, k, w, k).max((1, 3))
    lum = small @ np.array((.3, .59, .11), np.float32)
    drop = float(meta["drop"]); beat = min(1.0, float(meta["beat"]))
    amount = min(1.0, drop + .30 * beat + .10)
    tick = int(np.floor(meta["phase"]))
    strip = np.arange(w) // max(1, w // 72)
    active = style.noise(3, strip, tick) < .10 + .55 * amount
    lo = .30 - .20 * amount + .10 * style.noise(4, strip, tick)
    hi = .72 + .24 * amount
    free = active[None, :] & (lum > lo[None, :]) & (lum < hi) & (tsmall < .05)
    length = max(4, int(h * (.28 if meta["since_drop"] < .9 else .07)))   # stepped: a length that decays with the beat moves every run edge every frame
    offset = (style.noise(6, strip, tick) * length).astype(np.int64)
    done = _sort_columns(small, lum, free, length, offset)
    big = np.repeat(np.repeat(done, k, 0), k, 1)
    on = np.repeat(np.repeat(free, k, 0), k, 1)
    out = rgb.copy()
    part = out[:h * k, :w * k]
    part[on & (text[:h * k, :w * k] < .05)] = big[on & (text[:h * k, :w * k] < .05)]
    return out
