"""Isometric look: the village and grove seen from 45 degrees round and 35 degrees up through a long lens, with flat pastel colour.
Not a true orthographic projection (the lyrics and planets need a perspective camera). It eases back to the film's camera
for the climb into the sky and for space. The planet and lyrics keep the film's place on screen, brought in front of the ground."""
import numpy as np

DESC = "angled bird's-eye diorama view with flat pastel colour"
SOURCE = "idea: https://github.com/Aerolab/silicon-baires (0BSD); no code or font used"
OFF = ("rays", "focus", "vignette")
ZOOM, DIST, NEAR = 2.4, 46., .07

def _ramp(t, a, b):
    k = min(1., max(0., (t - a) / (b - a))); return k * k * (3 - 2 * k)

def _weight(seg, t):
    if seg == "V": return 1 - _ramp(t, 18.7, 20.0)
    if seg == "G": return _ramp(t, 21.9, 22.9) * (1 - _ramp(t, 25.5, 26.4))
    return 0.

def pose(ctx, t, seg):
    g = ctx.film; cd = ctx.cd
    if g["F45"]: g["frame45"](t)   # the lens starts from the film's own value every time
    else: cd.lens = 30
    w = _weight(seg, t)
    if w <= 0: return
    V, T = ctx.vx.V, ctx.vx.T
    C0 = ctx.cam.matrix_world.copy()
    az, el = np.radians(45.), np.radians(35.264)
    target = V(g["V0"]) + V((0, 6.4, 3.2)) if seg == "V" else V(g["G0"]) + V((0, 0, 2.6))
    eye = target + V((-np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el))) * DIST
    e0 = C0.translation.copy(); look0 = e0 + (C0.to_3x3() @ V((0, 0, -1))) * (target - e0).length   # blend eye and aim point, so the subject stays in frame
    C1 = g["aim"](e0.lerp(eye, w), look0.lerp(target, w))
    lens0 = cd.lens; cd.lens = lens0 * (1 + (ZOOM - 1) * w)
    ctx.cam.matrix_world = C1
    # sky things: same place on screen, but close to the lens so the ground cannot swallow them
    s = 1 + (NEAR - 1) * min(1., w * 4); across = s * lens0 / cd.lens
    Ci = C0.inverted(); front = V((0, -1.06, 0)); centre = V((0, 0, 0))
    def bring(o, anchor):   # uniform scale about one point of the object: a sheared matrix cannot be stored on an object
        L = Ci @ o.matrix_world; a = L @ anchor; b = V((a.x * across, a.y * across, a.z * s))
        o.matrix_world = C1 @ T(b) @ ctx.vx.SC(across) @ T(-a) @ L
    host = "B" if seg == "V" else "A"; P = g[host]
    for o in (P.o, P.halo): bring(o, centre)
    for q in ctx.cards:
        if q.host in (host, "cam"):
            for c in (q.cu, q.bk): bring(c.o, front if q.host == host else centre)

def frame(ctx, t):
    w = _weight(ctx.seg, t)
    if w <= 0: return
    ctx.fog_distance.default_value = ctx.fog_distance.default_value * (1 + 3 * w)   # the far camera would otherwise sit in fog
    ctx.sun.data.energy *= 1 + .15 * w

def post(rgb, depth, meta, frame_index):
    w = _weight(meta.get("place", "S"), meta["t"])
    lum = (rgb @ np.array([.2126, .7152, .0722], np.float32))[..., None]
    out = lum + (rgb - lum) * (1 - .10 * w)
    out = out + w * (.09 * np.clip(1 - out * 2, 0, 1) * np.array([.7, .8, 1.], np.float32))   # lifted, cool shadows
    out = out + w * .10 * (out * (1 - out))
    return np.clip(out, 0, 1).astype(np.float32)
