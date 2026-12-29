"""Datamosh at the big moments: the last picture before the moment stays, and blocks of it are dragged along by the
motion of the new shot while the new picture breaks through piece by piece. An imitation, not a broken video stream:
motion is measured once, by block matching on the first frames after the moment, then carried on. Between moments a
mild compression look remains, and a few blocks stick on strong beats. Frames missing from the folder mean no effect."""
import math
import numpy as np
import style

DESC = "at each big moment the old picture smears along with the new shot's motion, in square blocks"
SOURCE = "https://github.com/rjmoggach/python-moshion (MIT per its README; idea only, written from scratch)"
TEXT = 1.0
LENGTH = 27        # frames one smear lasts
_music = None
_cache = {}

def _cut_frame(moment):
    global _music
    if _music is None: _music = style.Music()
    return int(math.ceil(_music.CK.song(moment) * 30 - .05))

def _luma_small(a, k):
    h, w = a.shape[0] // k, a.shape[1] // k
    return (a[:h * k, :w * k] @ np.array((.3, .59, .11), np.float32)).reshape(h, k, w, k).mean((1, 3))

def _motion(new, old, block=8, reach=6):
    """(by, bx) of shifts (dy, dx) so that new(y, x) is about old(y + dy, x + dx), per block"""
    h, w = new.shape; by, bx = h // block, w // block
    best = np.full((by, bx), np.inf); V = np.zeros((by, bx, 2), np.float32)
    pad = np.pad(old, reach, mode="edge")
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            moved = pad[reach + dy:reach + dy + h, reach + dx:reach + dx + w]
            err = np.abs(new - moved)[:by * block, :bx * block].reshape(by, block, bx, block).mean((1, 3))
            err = err + .0015 * (abs(dy) + abs(dx))            # flat areas stay put
            better = err < best; best = np.where(better, err, best); V[better] = (dy, dx)
    return V

def _spread(a, B, H, W):
    return np.repeat(np.repeat(a, B, 0), B, 1)[:H, :W]

def _compress(rgb, B):
    """colour held over small squares, brightness left sharp: the look of a starved stream"""
    H, W = rgb.shape[:2]; c = max(2, B // 4)
    lum = (rgb @ np.array((.3, .59, .11), np.float32))[..., None]
    chroma = _spread((rgb - lum)[c // 2::c, c // 2::c], c, H, W)
    if chroma.shape[:2] != (H, W):
        chroma = np.pad(chroma, ((0, H - chroma.shape[0]), (0, W - chroma.shape[1]), (0, 0)), mode="edge")
    return np.clip(lum + chroma, 0, 1).astype(np.float32)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import maximum_filter, median_filter
    H, W = rgb.shape[:2]; f = int(meta["f"]); look = meta["look_back"]
    B = max(8, int(round(W / 34)))                 # macroblock
    gy, gx = H // B + 1, W // B + 1
    cols, rows = np.arange(gx)[None, :], np.arange(gy)[:, None]
    out = _compress(rgb, B)
    active = None
    for name, m in meta["moments"].items():
        cut = _cut_frame(m); e = f - cut
        if 0 <= e < LENGTH and (active is None or e < active[0]): active = (e, cut)
    if active:
        e, cut = active
        old = look(e + 1)
        if old is not None:
            old = old[0]; told = meta["look_back_text"](e + 1)    # the old shot's lyrics must not be dragged along
            V = np.zeros((gy, gx, 2), np.float32)
            base = min(3, e)
            if base > 0:
                key = (cut, base, H, W)
                if key not in _cache:
                    a, b = look(e) if e else None, look(e - base)
                    if a is not None and b is not None:
                        k = max(1, int(round(W / 270)))
                        v = _motion(_luma_small(b[0], k), _luma_small(a[0], k), block=max(2, B // k))
                        v = median_filter(v, size=(3, 3, 1)) * k / base       # full-size pixels a frame
                        if len(_cache) > 8: _cache.clear()
                        _cache[key] = v
                if key in _cache:
                    v = _cache[key]; h_, w_ = min(gy, v.shape[0]), min(gx, v.shape[1])
                    V[:h_, :w_] = v[:h_, :w_]
            # a slow sag, so still shots smear too
            V[..., 0] -= (.15 + .85 * style.noise(301, cols, rows, cut)) * B * .09
            off = np.clip(V * e * 1.5, -.22 * W, .22 * W)
            off = (np.round(off / 2) * 2).astype(np.int64)
            yy, xx = np.mgrid[:H, :W]
            sy = np.clip(yy + _spread(off[..., 0], B, H, W), 0, H - 1)
            sx = np.clip(xx + _spread(off[..., 1], B, H, W), 0, W - 1)
            dragged = old[sy, sx]
            progress = (e / LENGTH) ** 1.6
            through = style.noise(302, cols, rows, cut) * .92 + .04 < progress
            keep = _spread((~through).astype(np.float32), B, H, W)[..., None]
            prev = look(1) if e >= 1 else None
            if prev is not None and e > 1:
                dragged = dragged + (rgb - prev[0]) * .5      # what changes in the new shot shows as a ghost
            if told is not None:
                told = maximum_filter(told, size=max(3, int(W * .006)))
                dragged = np.where(told[sy, sx][..., None] > .5, rgb, dragged)
            out = out * (1 - keep) + _compress(np.clip(dragged, 0, 1), B) * keep
    elif meta["beat"] > .8:
        prev = look(3)
        if prev is not None:
            tick = int(np.floor(meta["phase"]))
            stuck = _spread((style.noise(303, cols // 3, rows, tick) < .07).astype(np.float32), B, H, W)[..., None]
            told = meta["look_back_text"](3)
            if told is not None: stuck = stuck * (maximum_filter(told, size=max(3, int(W * .006))) < .5)[..., None]
            out = out * (1 - stuck) + _compress(prev[0], B) * stuck
    text = maximum_filter(meta["text"], size=max(3, int(W * .05)))[..., None]     # a calm margin round today's lyrics
    return np.clip(out * (1 - text) + rgb * text, 0, 1).astype(np.float32)
