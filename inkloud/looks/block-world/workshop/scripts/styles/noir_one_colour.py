"""Hard black and white with only red left in colour: the scarves, the heart, the red words and the lava.
One hard key light (Blender side) and a contrast curve with a hue window (post). Own code."""
import numpy as np

DESC = "hard black and white, red alone kept in colour"
SOURCE = "idea: https://github.com/prod80/prod80-ReShade-Repository colour isolation (MIT); no code copied"
OFF = ("tint", "flash")
TEXT = 0.          # lyrics are redone below: white, or red where they were red

RED = .0           # hue kept, in turns
FULL, FADE = .040, .075   # fully kept within FULL of it, gone by FADE

def frame(ctx, t):
    h, m, z = ctx.sky()
    ctx.set_sky(h * .6, m * .55, z * .45, ctx.STAR.default_value, ctx.AMB.default_value * .5)
    ctx.sun.data.energy *= 1.7      # one hard key; dress() sets these afresh every frame
    ctx.fill.data.energy *= .15
    ctx.rim.data.energy *= 1.3

def post(rgb, depth, meta, frame_index):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hi = rgb.max(-1); d = hi - rgb.min(-1); safe = np.maximum(d, 1e-6)
    hue = np.where(hi == r, ((g - b) / safe) % 6, np.where(hi == g, (b - r) / safe + 2, (r - g) / safe + 4)) / 6
    away = np.abs((hue - RED + .5) % 1 - .5); sat = d / np.maximum(hi, 1e-6)
    keep = np.clip((FADE - away) / (FADE - FULL), 0, 1) * np.clip((sat - .52) / .18, 0, 1) * np.clip((hi - .14) / .14, 0, 1)
    grey = .5 * r + .4 * g + .1 * b                          # a red-filter mix: skin light, skies dark
    hard = np.clip((grey - .42) * 1.4 + .44, 0, 1); grey = .4 * hard + .6 * hard * hard * (3 - 2 * hard)
    red = np.clip(rgb * np.array((1.08, .80, .80), np.float32), 0, 1)
    out = grey[..., None] * (1 - keep[..., None]) + red * keep[..., None]
    t = meta.get("text")
    if t is not None:
        on = np.clip(t, 0, 1); letter = (on > .5) & (hi > .85)   # higher than the planet's sea and land beside the letters
        word = rgb * keep[..., None] + (1 - keep[..., None]) * np.clip(hi * 1.05, 0, 1)[..., None]
        out = out * (1 - .75 * on * ~letter)[..., None]; out = np.where(letter[..., None], word, out)
    return np.clip(out, 0, 1).astype(np.float32)
