"""Tilt-shift miniature: one sharp band across the subject, soft above and below, bright toy colours, figures moving on twos.
An approximation in the finishing pass: the camera and lens are the film's own."""
import numpy as np
import style

DESC = "tabletop miniature: a narrow sharp band, toy colours, stop-motion figures"
SOURCE = "idea: https://github.com/ricperry/Blender-TiltShift-Camera (GPL-3.0); no code used"
OFF = ("focus", "vignette")   # this style does its own blur
TWOS = 2

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter
    H, W = rgb.shape[:2]; space = meta.get("place") == "S"; k = W / 1080
    y = (np.arange(H, dtype=np.float32) + .5)[:, None] / H
    amount = np.broadcast_to(np.clip((np.abs(y - .60) - .11) / .26, 0, 1), (H, W)).astype(np.float32).copy()   # 0 sharp .. 1 softest
    if depth is not None:
        d = depth * meta.get("far", 118.); f = meta.get("focus", 6.)
        away = np.clip((np.abs(d - f) - (2 + .35 * f)) / (8 + f), 0, 1)
        amount = np.maximum(amount, away * .7)
        amount = np.where((np.abs(d - f) < 1.2) & (depth < .995), amount * .25, amount).astype(np.float32)   # the figures stay crisp head to foot
        amount = np.where(depth >= .995, amount * .35, amount).astype(np.float32)   # sky only slightly soft
        amount = np.where(style.planet_mask(meta, depth, H, W), 0, amount).astype(np.float32)   # the planet carries the lyrics: keep it sharp
    if space: amount *= .3
    out = rgb.copy()
    levels = [rgb] + [np.stack([gaussian_filter(rgb[..., i], s * k, mode="nearest") for i in range(3)], -1) for s in (3.5, 9.)]
    a = amount * 2
    for i in (0, 1):
        w = np.clip(a - i, 0, 1)[..., None]
        out += (levels[i + 1] - levels[i]) * w
    lum = (out @ np.array([.2126, .7152, .0722], np.float32))[..., None]
    out = lum + (out - lum) * (1.12 if space else 1.34)
    out = np.clip(out, 0, 1); out += .22 * (out * out * (3 - 2 * out) - out)
    return out.astype(np.float32)
