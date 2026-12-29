"""A pop-up paper book: each place lies flat and springs up in a wave as the camera arrives, figures hinge upright,
and the cuts turn like pages. An approximation: the voxel sets are squashed and raised, not truly folded paper."""
import math
import numpy as np

DESC = "pop-up paper book: matte card colours, sets spring up in a wave, pages turn at the cuts"
SOURCE = "idea: https://github.com/giaBaoJS/folio-popup-book (MIT), staging only; written from scratch"
OFF = ("relief", "wind", "spring")   # card does not sway; the pop-up moves the vertices itself
TEXT = 1.0

FLAT = .035   # a folded page keeps a sliver of height, so the faces do not all fight for one plane
TURN = 14     # frames a page takes to turn
_rest = {}    # set name -> [(object, its vertices standing up)]
_music = []


def spring(u):
    """0 -> 1 with one small overshoot"""
    u = np.clip(u, 0, 1) - 1
    return 1 + 2.70158 * u ** 3 + 1.70158 * u ** 2


def delay(key, x, y):
    """seconds after the place opens until this spot starts to rise: near first, then outwards"""
    return .08 + np.clip(y, 0, 70) * .017 if key == "V" else .20 + np.minimum(np.hypot(x, y), 60) * .021


def scene(ctx):
    a = np.empty(128 * 128 * 4, np.float32); ctx.ATLAS.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, k in enumerate(ctx.NAMES):   # coloured card: nearly one tone, a little milky
        if k in ("win", "lamp"): continue
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; q[:] = (q.mean((0, 1)) * .8 + q * .2) * .86 + .12
    ctx.ATLAS.pixels.foreach_set(a.ravel()); ctx.ATLAS.update(); ctx.ATLAS.pack()
    for m in (ctx.BLOCK, ctx.LIT):
        p = ctx.principled(m); p.inputs["Roughness"].default_value = 1.; p.inputs["Specular IOR Level"].default_value = .05

    def cut(n, src):
        """the pale core of the card shows along the top edge of every wall; fibres in 1/32 flecks"""
        tc = n.n.new("ShaderNodeTexCoord"); p, nor = tc.outputs["Object"], tc.outputs["Normal"]
        s = n.n.new("ShaderNodeSeparateXYZ"); n.put(s.inputs[0], p); sn = n.n.new("ShaderNodeSeparateXYZ"); n.put(sn.inputs[0], nor)
        side = n.math("SUBTRACT", 1., n.math("ABSOLUTE", sn.outputs[2]), clamp=True)
        near = n.smooth(n.n.new("ShaderNodeCameraData").outputs["View Distance"], 45., 14.)
        # the height here is the squashed one while a page is opening; the lines settle with the set
        k = n.math("MULTIPLY", n.math("MULTIPLY", n.smooth(n.math("FRACT", s.outputs[2]), .90, .95), side), near)
        t = n.n.new("ShaderNodeTexWhiteNoise"); n.put(t.inputs["Vector"], n.vec("SNAP", n.vec("SUBTRACT", p, n.vec("SCALE", nor, scale=.01)), (1 / 32,) * 3))
        c = n.vec("SCALE", src, scale=n.math("ADD", .95, n.math("MULTIPLY", t.outputs["Value"], .09)))
        return n.mix(n.math("MULTIPLY", k, .75), c, n.color((.80, .72, .56)))
    ctx.filter_colour(ctx.BLOCK, cut)

    _rest.clear()
    for key, L in ctx.sets.items():
        _rest[key] = []
        for o in L:
            if o.data.materials[0] == ctx.GLOW: continue   # clouds hang where they are
            P = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", P); _rest[key].append((o, P.reshape(-1, 3).copy()))


def opened(ctx, key, t):
    return t - (0. if key == "V" else ctx.film["CUT_G"])


def frame(ctx, t):
    key = ctx.seg
    if not _rest.get(key): return
    since = opened(ctx, key, t)
    for o, R in _rest[key]:
        P = R.copy(); P[:, 2] *= (FLAT + (1 - FLAT) * spring((since - delay(key, R[:, 0], R[:, 1])) / .6)).astype(np.float32)
        o.data.vertices.foreach_set("co", P.ravel()); o.data.update()
    if key in ctx.halos:   # no glow hanging in the air above a lantern that has not stood up yet
        off = ctx.grids[key][1]
        for o in ctx.halos[key][0]:
            at = o["at"]
            if since < float(delay(key, at[0] - off[0], at[1] - off[1])) + .45: o.hide_render = True


def pose(ctx, t, seg):
    """the people lie back on the page and hinge upright (the singer in the first scene stands from the start)"""
    if seg not in ("V", "G"): return
    vx = ctx.vx; who = (("miner", .45), ("farmer", .60)) if seg == "V" else (("girl", .85),)
    for name, wait in who:
        s = float(spring((opened(ctx, seg, t) - wait) / .6))
        if s >= .999 and s <= 1.001: continue
        fig = ctx.figs[name]; legs = [fig.o[j].matrix_world.translation for j in ("legL", "legR")]
        foot = (legs[0] + legs[1]) / 2; foot.z = 0
        H = vx.T(foot) @ vx.RX(math.radians(85) * (1 - s)) @ vx.T(-foot)
        for o in fig.o.values(): o.matrix_world = H @ o.matrix_world


def paper(rgb, H, W):
    """the printed page: warm lift, grain that stays put on the screen"""
    import style
    y, x = np.mgrid[:H, :W]; cell = max(1, W // 540)
    g = (style.noise(71, x // cell, y // cell) - .5) * .07 + (style.noise(72, x // (cell * 7), y // cell) - .5) * .025
    out = rgb * np.array([.955, .935, .885], np.float32) + np.array([.045, .040, .030], np.float32)
    return out * (1 + g)[..., None].astype(np.float32)


def turn(new, old, p):
    """the old page lifts from the right and travels left; p 0..1. Behind the fold lies the next page"""
    H, W = new.shape[:2]; fold = W * (1 - p) ** 1.0; flap = .22 * W * math.sin(math.pi * p)
    x = np.arange(W, dtype=np.float32)[None, :, None]
    shade = 1 - .35 * np.clip(1 - (x - fold) / (.09 * W), 0, 1) * (x >= fold)   # the lifted page shades the one below
    out = np.where(x < fold, old, new * shade)
    u = np.clip((fold - x) / max(flap, 1.), 0, 1)
    back = np.array([.93, .89, .79], np.float32) * (.74 + .26 * np.sin(u * math.pi * .85 + .15))
    return np.where((x < fold) & (x > fold - flap), back, out).astype(np.float32)


def post(rgb, depth, meta, frame_index):
    import style
    if not _music: _music.append(style.Music())
    H, W = rgb.shape[:2]; out = paper(rgb, H, W)
    for name in ("CUT_G", "CUT_S"):
        first = math.ceil(_music[0].CK.song(meta["moments"][name] - .001) * meta["fps"])   # the first frame of the new place
        k = frame_index - first
        if 0 <= k < TURN:
            was = meta["look_back"](k + 1)
            if was is not None:
                p = (k + 1) / (TURN + 1); p = p * p * (3 - 2 * p)
                out = turn(out, paper(was[0], H, W), p)
    x = np.arange(W, dtype=np.float32) / W; y = np.arange(H, dtype=np.float32) / H
    gutter = 1 - .11 * np.exp(-((x - .5) / .035) ** 2) + .035 * np.exp(-((x - .465) / .02) ** 2)   # the spine of the spread
    out = out * gutter[None, :, None].astype(np.float32)
    m = .022   # the page's margin
    edge = np.minimum(np.minimum(x, 1 - x)[None, :] * W, np.minimum(y, 1 - y)[:, None] * H)
    k = np.clip(m * W - edge + .5, 0, 1)[..., None].astype(np.float32)
    line = np.clip(1 - np.abs(edge - m * W - 2 * W / 1080) / (2 * W / 1080), 0, 1)[..., None].astype(np.float32)
    out = out * (1 - .35 * line)
    return np.clip(out * (1 - k) + np.array([.93, .89, .79], np.float32) * k, 0, 1).astype(np.float32)
