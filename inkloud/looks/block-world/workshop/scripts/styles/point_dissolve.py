"""Point-cloud dissolve. The mesh is made of separate squares (one per painted pixel on characters, flowers and lanterns,
one per block face on the ground), so they can really leave: before each change of place they turn into thin upright
colour slivers and drift up, and they fall back into place afterwards. post() adds rising dust, vertical light streaks and a glow on the ground.
An approximation of a point cloud: slivers of the real faces, not resampled points. Planets and lyrics stay whole."""
import numpy as np
import style

DESC = "blocks and characters break into rising colour slivers at each change of place, with dust and floor glow"
SOURCE = "https://github.com/dheeraj080/dissolve-fx (GPL-3.0-or-later; idea only, no code taken)"
OFF = ()
TEXT = 1.0
_base, _dirty = {}, set()

def _smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def _envelope(t, moments, names, before=1.1, after=1.0):
    """0..1: rises into a moment, falls away after it"""
    e = 0.
    for n in names:
        m = moments[n]
        v = _smooth((t - (m - before)) / before) if t < m else 1 - _smooth((t - m) / after)
        e = max(e, float(v))
    return e

def _targets(ctx):
    for seg in ("V", "G"):
        L = ctx.sets[seg]
        for i in (0, 1, 3):          # ground, flowers, lanterns (2 is clouds)
            yield seg, L[i], "flowers" if i == 1 else "set"
    for name, fig in ctx.figs.items():
        for joint, o in fig.o.items():
            yield ("G" if name == "girl" else "V"), o, joint
    yield "V", ctx.crate, "crate"

def scene(ctx):
    _base.clear(); _dirty.clear()
    for _, o, _k in _targets(ctx):
        P = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", P)
        _base[o.name] = P.reshape(-1, 4, 3)

def frame(ctx, t):
    e = .9 * _envelope(t, ctx.moments, ("CUT_G", "CUT_S"))
    cam = np.array(ctx.cam.matrix_world, np.float64)
    for k, (seg, o, kind) in enumerate(_targets(ctx)):
        if seg != ctx.seg: continue
        shed = kind in ("torso", "legL", "legR", "tail")     # a few pixels always lift off the bodies, never the faces
        if e < 1e-3 and not shed:
            # flowers are rewritten by the wind every frame, so leave them alone when it is on
            if o.name in _dirty and not (kind == "flowers" and "wind" in ctx.lk.ON):
                o.data.vertices.foreach_set("co", _base[o.name].ravel()); o.data.update()
            _dirty.discard(o.name); continue
        P = _base[o.name].astype(np.float64)
        if kind == "flowers" and "wind" in ctx.lk.ON:
            Q = np.empty(P.size, np.float32); o.data.vertices.foreach_get("co", Q); P = Q.reshape(P.shape).astype(np.float64)
        F = len(P); idx = np.arange(F); c = P.mean(1); q = P - c[:, None]
        inv = np.linalg.inv(np.array(o.matrix_world, np.float64))[:3, :3]
        up = inv @ np.array((0., 0., 1.)); up /= np.linalg.norm(up) + 1e-9
        right = inv @ cam[:3, 0]; right /= np.linalg.norm(right) + 1e-9
        n1, n2, n3 = style.noise(11, k, idx), style.noise(23, k, idx), style.noise(37, k, idx)
        h = c @ up; h = (h - h.min()) / (np.ptp(h) + 1e-9)
        amt = np.clip((e * 1.35 - (.65 * n1 + .35 * (1 - h))) / .35, 0, 1)      # the upper parts go first
        rise = amt ** 1.6 * (.5 + 2.6 * n2)
        if shed:
            u = (t * .33 + n2) % 1.0; loose = n3 < .035
            float_amt = np.where(loose, np.clip(u * 4, 0, 1) * np.clip((1 - u) * 2.5, 0, 1), 0.)
            rise = np.where(loose & (amt <= 0), u * (.5 + .9 * n1), rise); amt = np.maximum(amt, float_amt * .8)
        if not (amt > 0).any():
            o.data.vertices.foreach_set("co", P.astype(np.float32).ravel()); o.data.update(); _dirty.discard(o.name); continue
        half = np.linalg.norm(q, axis=2).mean(1) / np.sqrt(2.)        # half the edge of the square
        wide = half * (.34 - .22 * amt)
        tall = half * (.45 + 3.2 * amt * (1 - .6 * amt))
        sx = np.array((-1., 1., 1., -1.)); sy = np.array((-1., -1., 1., 1.))
        sliver = right[None, None] * (wide[:, None] * sx)[..., None] + up[None, None] * (tall[:, None] * sy)[..., None]
        m = _smooth(amt * 3)[:, None, None]
        new = c[:, None] + (up[None] * rise[:, None])[:, None] + q * (1 - m) + sliver * m
        new[amt <= 0] = P[amt <= 0]
        o.data.vertices.foreach_set("co", new.astype(np.float32).ravel()); o.data.update(); _dirty.add(o.name)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, maximum_filter
    H, W = rgb.shape[:2]; t, song = meta["t"], meta["song"]
    e = _envelope(t, meta["moments"], ("CUT_G", "CUT_S", "HIT", "BURST", "RING"), .7, 1.0)
    text = maximum_filter(meta["text"], size=max(3, int(W * .012)))
    free = (1 - text)[..., None].astype(np.float32)
    out = rgb.copy()
    # vertical colour streaks: bright pixels trail upward, at a quarter of the size
    s = rgb[::4, ::4]; lum = s @ np.array((.3, .59, .11), np.float32)
    src = s * np.clip((lum - .45) / .4, 0, 1)[..., None] * (1 - text[::4, ::4])[..., None]
    trail = np.zeros_like(src); run = np.zeros_like(src[0]); decay = .90 + .07 * e
    for y in range(src.shape[0] - 1, -1, -1):
        run = np.maximum(run * decay, src[y]); trail[y] = run
    trail = gaussian_filter(np.maximum(trail - src, 0), (0, .6, 0))
    comb = .35 + .65 * (style.noise(5, np.arange(src.shape[1])) > .55)
    trail = (trail * comb[None, :, None]).astype(np.float32)
    big = np.repeat(np.repeat(trail, 4, 0), 4, 1)[:H, :W]
    out += big * (.10 + .55 * e) * free
    # glow on the ground: near things low in the picture
    if depth is not None:
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        floor = np.clip((yy - .62) / .38, 0, 1) * np.clip(1 - depth * meta["far"] / 30., 0, 1)
        out += (floor * (.07 + .18 * e + .04 * meta["beat"]))[..., None] * np.array((.45, .75, 1.0), np.float32) * free
    # dust: one possible mote in each cell, rising at its own speed
    cell = max(8, int(round(W / 60))); yy, xx = np.mgrid[:H, :W]
    cx = xx // cell; speed = 18 + 40 * style.noise(7, cx)
    yr = yy + (song * speed * W / 1080).astype(np.float32); cy = np.floor(yr / cell).astype(np.int64)
    there = style.noise(8, cx, cy) < .05 + .22 * e
    ox = .2 + .6 * style.noise(9, cx, cy); oy = .2 + .6 * style.noise(10, cx, cy)
    dx = (xx / cell - cx - ox) * cell; dy = (yr / cell - cy - oy) * cell
    dot = np.clip(1 - np.hypot(dx, dy / (1 + 3 * e)) / (W * .0028), 0, 1) * there
    tint = np.where((style.noise(12, cx, cy) < .5)[..., None], np.array((.55, .85, 1.0), np.float32), np.array((1.0, .72, .90), np.float32))
    out += (dot * (.35 + .35 * e))[..., None].astype(np.float32) * tint * free
    return np.clip(out, 0, 1).astype(np.float32)
