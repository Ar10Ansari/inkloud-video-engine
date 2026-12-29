"""Red-cyan 3D made from one picture and its depth: each eye's view is the frame shifted sideways by an amount that
depends on distance. An approximation: there is no second render, so what one eye would see round the edge of a
block is stretched from its neighbours. Lyrics sit flat on the screen plane, muted in colour so both eyes read them."""
import numpy as np

DESC = "red-cyan 3D: near blocks come forward and the sky falls back (needs red-cyan glasses)"
SOURCE = "https://github.com/mrdoob/three.js AnaglyphEffect (MIT; idea only, own colour mix, no code or matrices taken)"
TEXT = 0.0          # the lyrics are put back here

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter
    H, W = rgb.shape[:2]
    mask = meta["text"]
    lum = (rgb @ np.array((.3, .59, .11), np.float32))[..., None].astype(np.float32)
    shift = np.zeros((H, W), np.float32)
    if depth is not None:
        d = np.where(depth > .995, 1e4, depth * meta["far"]).astype(np.float32)
        conv = max(3.0, float(meta.get("focus", 8.0)))        # what the lens is on sits on the screen
        p = np.clip(1 - conv / np.maximum(d, .5), -.9, 1.0)   # below 0: in front of the screen
        p = minimum_filter(p, size=max(3, int(W * .008)))     # near things take their outline with them
        p = gaussian_filter(p, W * .003)
        shift = (p * W * .012).astype(np.float32)             # whole separation, at most about 1% of the width
    wide = maximum_filter(mask, size=max(3, int(W * .02)))
    flat = np.clip(gaussian_filter(wide.astype(np.float32), W * .006), 0, 1)
    shift *= 1 - flat
    x = np.arange(W, dtype=np.float32)[None, :]; rows = np.arange(H)[:, None]
    def eye(sign):
        sx = np.clip(x + sign * shift / 2, 0, W - 1)
        a = np.floor(sx).astype(np.int32); b = np.minimum(a + 1, W - 1); f = (sx - a)[..., None]
        v = rgb[rows, a] * (1 - f) + rgb[rows, b] * f
        ghost = (np.maximum(mask[rows, a], mask[rows, b]) > .05) & (mask < .05)     # never copy a letter elsewhere
        return np.where(ghost[..., None], rgb, v)
    left, right = eye(1.0), eye(-1.0)
    out = np.empty_like(rgb)
    out[..., 0] = .10 * left[..., 0] + .65 * left[..., 1] + .25 * left[..., 2]      # little pure red, so reds do not strobe between eyes
    out[..., 0] = np.clip(out[..., 0], 0, 1) ** .9
    out[..., 1:] = right[..., 1:]
    text = rgb * .45 + lum * .55
    k = np.clip(mask, 0, 1)[..., None]
    return np.clip(out * (1 - k) + text * k, 0, 1).astype(np.float32)
