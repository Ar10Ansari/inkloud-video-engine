"""A worn tape played on a curved tube: smeared colour, line jitter, a tracking band, scanlines, phosphor stripes.
All in post(), written from scratch in numpy/scipy. An approximation: no real composite-signal encode and decode."""
import numpy as np
import style

DESC = "worn VHS tape on a curved CRT: colour bleed, jitter, tracking band, scanlines"
SOURCE = "idea: https://github.com/ntsc-rs/ntsc-rs (MIT/ISC/Apache-2.0, GUI GPL-3.0); CRT look: https://github.com/DeadlyRedCube/Cathode-Retro (BSL-1.0/MIT); no code copied"
OFF = ("focus", "grain", "vignette")
TEXT = 0.          # the lyrics are put back below, before the tube bends the picture, so they never double
BEND = .016        # barrel strength at the corners (per axis)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import map_coordinates, uniform_filter1d   # here: Blender's Python has no scipy
    H, W = rgb.shape[:2]; k = W / 1080.; f = frame_index; drop = float(meta.get("drop", 0.))
    Y = rgb @ np.array((.299, .587, .114), np.float32); U, V = rgb[..., 2] - Y, rgb[..., 0] - Y
    wide = max(3, int(13 * k)) | 1; lag = int(round(5 * k))
    U = np.roll(uniform_filter1d(U, wide, axis=1, mode="nearest"), lag, 1); V = np.roll(uniform_filter1d(V, wide, axis=1, mode="nearest"), lag, 1)
    soft = uniform_filter1d(Y, max(1, int(3 * k)) | 1, axis=1, mode="nearest")
    Y = soft + .25 * (soft - uniform_filter1d(soft, wide, axis=1, mode="nearest")) + .07 * np.roll(soft, int(14 * k), 1) - .03   # ringing and a faint ghost
    # tape noise: short horizontal dashes on a fixed grid that steps down slowly, so it crawls instead of boiling
    yy, xx = np.mgrid[:H, :W]; cell = max(1, int(round(3 * k)))
    Y = Y + (style.noise(71, (yy + f // 3 * cell) // cell, xx // (cell * 4)).astype(np.float32) - .5) * .05
    out = np.stack([Y + V, Y - .509 * V - .194 * U, Y + U], -1)
    t = meta.get("text")
    if t is not None:
        m = np.clip(t, 0, 1)[..., None]; out = out * (1 - m) + rgb * m
    # where each output pixel is read from: tube curve, then per-line jitter
    cx, cy = (W - 1) / 2., (H - 1) / 2.; u = (xx - cx) / cx; v = (yy - cy) / cy; grow = 1. / (1. + BEND * .7)
    sx = u * (1 + BEND * v * v) * (1 + BEND * .5 * u * u) * grow; sy = v * (1 + BEND * u * u) * (1 + BEND * .5 * v * v) * grow
    line = np.arange(H, dtype=np.float32) / k
    jit = (.7 * np.sin(line * .045 + f * .21) + .4 * np.sin(line * .31 - f * .13)) * k * (1 + 4 * drop)
    band = (f % 210) / 210.; bd = (np.arange(H) / H - (1.15 - 1.3 * band)) / .012   # the tracking band climbs once in 7 s
    hit = np.exp(-bd * bd).astype(np.float32); jit = jit + hit * np.sin(line * .9 + f) * 4 * k
    foot = np.clip((np.arange(H) / H - .972) / .028, 0, 1); jit = jit + foot * 30 * k     # head-switching skew at the bottom
    X = sx * cx + cx + jit[:, None]; Yc = sy * cy + cy
    out = np.stack([map_coordinates(out[..., c].astype(np.float32), [Yc, X], order=1, mode="constant", cval=0.) for c in range(3)], -1)
    out += (hit[:, None] * style.noise(72, yy // cell, xx // (cell * 6), f // 4) * .14)[..., None]
    # the tube: scanlines and vertical phosphor stripes, both gentler over the lyrics
    pitch = max(3., 4 * k); scan = .90 + .10 * np.cos(2 * np.pi * yy / pitch)
    stripe = max(1, int(round(k))); mask = np.array(((1.07, .95, .95), (.95, 1.07, .95), (.95, .95, 1.07)), np.float32)[(xx // stripe) % 3]
    tube = scan[..., None] * mask * 1.07
    if t is not None: tube = 1 + (tube - 1) * (1 - .6 * np.clip(t, 0, 1))[..., None]
    edge = np.clip((1 - np.abs(sx)) * cx / (6 * k), 0, 1) * np.clip((1 - np.abs(sy)) * cy / (6 * k), 0, 1)
    out = out * tube * ((1 - .16 * np.clip(u * u + v * v - .4, 0, 1)) * edge)[..., None]
    return np.clip(out, 0, 1).astype(np.float32)
