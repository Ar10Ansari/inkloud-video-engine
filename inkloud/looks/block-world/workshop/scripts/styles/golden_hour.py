"""Golden hour: a low orange sun with long shadows, warm horizon, blue shadows, hazy distance and a soft bloom."""
import numpy as np
import style

DESC = "low warm sun, long shadows, sky-blue shade, hazy distance and soft bloom"
SOURCE = "idea: shader-pack golden hour, https://github.com/zombye/spectrum (MIT), https://github.com/HaringPro/Revelation (Apache-2.0); no code used"

def _ramp(t, a, b):
    k = min(1., max(0., (t - a) / (b - a))); return k * k * (3 - 2 * k)
def _day(place, t):
    """1 while there is a sky over the set, 0 once it has turned into space"""
    return 1 - _ramp(t, 19.1, 20.35) if place == "V" else 1 - _ramp(t, 26.5, 27.4) if place == "G" else 0.

def frame(ctx, t):
    k = _day(ctx.seg, t)
    if ctx.seg == "S": return
    lin = ctx.vx.lin
    gold = [lin(c) for c in ("ffb566", "d99a9a", "5b79b8")]
    sky = [a * (1 - k) + g * k for a, g in zip(ctx.sky(), gold)]
    ctx.set_sky(*sky, ctx.STAR.default_value * (1 - .8 * k), ctx.AMB.default_value)
    fog = sky[0] * .7 + sky[1] * .3
    ctx.fog_colour.default_value = (*fog, 1); ctx.fog_distance.default_value = 95
    s = ctx.sun.data; s.energy = 3.8 if ctx.seg == "V" else 3.0; s.color = tuple(lin("ff9d4a"))
    ctx.rim.data.color = tuple(lin("ffc27a")); ctx.fill.data.color = tuple(lin("a9bfff"))

def pose(ctx, t, seg):
    if seg == "S": return
    aim = ctx.film["aim"]   # about 19 degrees above the ground, from the left: long shadows across the path
    ctx.sun.matrix_world = aim((-10, -3, 3.6), (0, 0, 0))

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, zoom
    day = _day(meta.get("place", "V"), meta["t"]); H, W = rgb.shape[:2]
    lum = rgb @ np.array([.2126, .7152, .0722], np.float32); out = rgb.copy()
    if depth is not None and day > 0:   # haze: only on solid things, never on sky or planet
        h = np.clip((depth * meta.get("far", 118.) - 14) / 80, 0, 1) * ((depth < .995) & ~style.planet_mask(meta, depth, H, W)) * .38 * day
        out += (np.array([1., .70, .46], np.float32) - out) * h[..., None].astype(np.float32)
    shade = np.clip(1 - lum * 2.6, 0, 1)[..., None]; light = np.clip(lum * 1.7 - .55, 0, 1)[..., None]
    out += (shade * np.array([-.012, .000, .035], np.float32) + light * np.array([.050, .016, -.040], np.float32)) * (.35 + .65 * day)
    small = (rgb * np.clip((lum - .66) / .34, 0, 1)[..., None])[::4, ::4]
    glow = np.stack([gaussian_filter(small[..., i], W * .006) for i in range(3)], -1)
    glow = zoom(glow, (H / glow.shape[0], W / glow.shape[1], 1), order=1)[:H, :W] * np.array([1., .78, .5], np.float32)
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(glow * .55, 0, 1))
    return out.astype(np.float32)
