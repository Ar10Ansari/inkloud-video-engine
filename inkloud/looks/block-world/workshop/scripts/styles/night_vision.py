"""An image intensifier: everything amplified into green, blooming lights, fixed sensor grain and a soft scope edge.
Own code. The scope is a tall rounded window rather than a round eyepiece, so wide lyrics are never cut."""
import numpy as np
import style

DESC = "green intensified night image with bloom, grain and a scope mask"
SOURCE = "idea: https://github.com/Izzy-net/night-vision-demo (MIT); no code copied"
OFF = ("rays", "tint", "vignette", "flash", "grain")
TEXT = 0.          # lyrics are redone below: pale letters on a dark surround

LUMA = np.array((.2126, .7152, .0722), np.float32)
STOPS = (0., .25, .6, .85, 1.)
RAMP = np.array(((.005, .035, .012), (.03, .20, .06), (.20, .66, .22), (.55, .93, .48), (.88, 1., .82)), np.float32)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter   # here: Blender's Python has no scipy
    H, W = rgb.shape[:2]; k = W / 1080.; drop = float(meta.get("drop", 0.))
    lum = rgb @ LUMA
    a = np.clip(lum, 0, 1) ** .62 * (.95 + .25 * drop)                     # the gain lifts the dark parts most
    a = a + gaussian_filter(np.clip(lum - .6, 0, 1), 9 * k) * (1.1 + .8 * drop)
    yy, xx = np.mgrid[:H, :W]; c = max(1, int(round(2 * k)))
    fixed = style.noise(41, yy // c, xx // c).astype(np.float32) - .5      # the tube's own speckle
    live = style.noise(42, yy // c, xx // c, frame_index // 3).astype(np.float32) - .5
    a = a + (fixed * .07 + live * .05) * (1.1 - np.clip(a, 0, 1))
    a = a * (.96 + .04 * np.cos(2 * np.pi * yy / max(3., 4 * k))).astype(np.float32)
    a = np.clip(a, 0, 1)
    out = np.stack([np.interp(a, STOPS, RAMP[:, i]) for i in range(3)], -1).astype(np.float32)
    u = np.abs(xx - (W - 1) / 2) / (W / 2); v = np.abs(yy - (H - 1) / 2) / (H / 2)
    r = (u ** 5 + v ** 5) ** .2                                             # rounded window
    out *= (1 - .96 * np.clip((r - .93) / .09, 0, 1))[..., None].astype(np.float32)
    mark = (((np.abs(u) < 1.5 / W * 2) & (v > .84) & (v < .91)) | ((v < 1.5 / H * 2) & (u > .82) & (u < .90)))   # aiming ticks
    out[mark] = (.45, .9, .4)
    t = meta.get("text")
    if t is not None:
        on = np.clip(t, 0, 1); letter = (on > .5) & (rgb.max(-1) > .85)   # not brightness: pink words are dim in luma
        out = out * (1 - .82 * on * ~letter)[..., None]
        out = np.where(letter[..., None], np.array((.90, 1., .85), np.float32), out)
    return out.astype(np.float32)
