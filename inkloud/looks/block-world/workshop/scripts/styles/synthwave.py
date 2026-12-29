"""Synthwave: purple ground with a glowing block grid, a gradient sunset with a striped sun, and far towers that jump with the music."""
import numpy as np

DESC = "neon grid ground, striped sunset sun, towers that move to the beat"
SOURCE = "idea: https://github.com/CristianQiu/Unity-AudioSpectrum-Synthwave (MIT code); no code, music or font used"
OFF = ("rays",)
_S = {}

def _ramp(t, a, b):
    k = min(1., max(0., (t - a) / (b - a))); return k * k * (3 - 2 * k)
def _day(place, t): return 1 - _ramp(t, 19.1, 20.35) if place == "V" else 1 - _ramp(t, 26.5, 27.4) if place == "G" else 0.

def _grid(ctx):
    m = ctx.BLOCK; n = ctx.nodes(m)
    ctx.filter_colour(m, lambda n, src: n.mix(.6, src, n.vec("MULTIPLY", src, (.55, .22, 1.0))))
    out = next(q for q in m.node_tree.nodes if q.type == "OUTPUT_MATERIAL"); body = out.inputs[0].links[0].from_socket
    geo = n.n.new("ShaderNodeNewGeometry")
    P = n.n.new("ShaderNodeSeparateXYZ"); n.l.new(geo.outputs["Position"], P.inputs[0])
    N = n.n.new("ShaderNodeSeparateXYZ"); n.l.new(geo.outputs["True Normal"], N.inputs[0])
    def line(i):   # 1 near a block edge (edges sit at half numbers)
        return n.math("LESS_THAN", n.math("ABSOLUTE", n.math("SUBTRACT", n.math("FRACT", P.outputs[i]), .5)), .03)
    lines = n.math("MAXIMUM", line(0), line(1))
    top = n.math("GREATER_THAN", N.outputs[2], .5)
    dist = n.n.new("ShaderNodeCameraData").outputs["View Distance"]
    fade = n.math("EXPONENT", n.math("MULTIPLY", dist, -1 / 34))
    K = n.value(1.)
    strength = n.math("MULTIPLY", n.math("MULTIPLY", n.math("MULTIPLY", lines, top), fade), K)
    colour = n.mix(n.smooth(dist, 6, 30), n.color((1.0, .03, .45)), n.color((.02, .65, 1.0)))
    add = n.n.new("ShaderNodeAddShader"); n.l.new(body, add.inputs[0]); n.l.new(n.emit(colour, strength), add.inputs[1]); n.l.new(add.outputs[0], out.inputs[0])
    _S["grid"] = K

def _sun(ctx, key, off):
    """a striped disc far behind the hills; nearer things and the planet cover it"""
    P, col = [], []; lin = ctx.vx.lin; R, cz, y, z = 27., 40., 240., -27.
    top, low = lin("ffe14a"), lin("ff1f8f")
    while z < R:
        k = (z + R) / (2 * R); step = 2.6; gap = step * max(0., .55 - k) if k < .55 else 0.
        a, b = z + gap, min(R, z + step); zm = (a + b) / 2
        if b > a and abs(zm) < R:
            x = float(np.sqrt(R * R - zm * zm))
            P.append([(-x, y, cz + a), (x, y, cz + a), (x, y, cz + b), (-x, y, cz + b)]); col.append(low + (top - low) * k)
        z += step
    o = ctx.vx.quads("retrosun" + key, np.array(P), ctx.GLOW, col=np.array(col), em=np.ones(len(P)))
    o.matrix_world = ctx.vx.T(off); o.visible_shadow = False; ctx.sets[key].append(o)
    return o, len(P)

def _towers(ctx, key, off):
    g = ctx.rng("towers", key); n = 26
    x = np.linspace(-38, 38, n) + g.uniform(-.8, .8, n); y = g.uniform(56, 74, n); w = g.uniform(1.6, 2.8, n)
    base = g.uniform(8, 12, n) + 5 * np.clip((np.abs(x) - 16) / 20, 0, 1)   # low in the middle, so they stay under the planet
    body, caps = ctx.vx.Cubes("towers" + key, n), ctx.vx.Cubes("towercaps" + key, n)
    for c in (body, caps): c.o.matrix_world = ctx.vx.T(off); ctx.sets[key].append(c.o)
    return body, caps, x, y, w, base, g.uniform(0, 6.28, n)

def scene(ctx):
    _grid(ctx)
    for key, off in (("V", ctx.film["V0"]), ("G", ctx.film["G0"])):
        _S["sun" + key] = _sun(ctx, key, off); _S["tw" + key] = _towers(ctx, key, off)

def frame(ctx, t):
    _S["grid"].default_value = 1.3 + 1.6 * ctx.beat(t, 5)
    if ctx.seg == "S": return
    k = _day(ctx.seg, t); lin = ctx.vx.lin
    dusk = [lin(c) for c in ("ff3c86", "6a1e8c", "0d0730")]
    sky = [a * (1 - k) + q * k for a, q in zip(ctx.sky(), dusk)]
    ctx.set_sky(*sky, ctx.STAR.default_value, ctx.AMB.default_value)
    ctx.fog_colour.default_value = (*(lin("3a1258") * k + sky[0] * (1 - k)), 1); ctx.fog_distance.default_value = 85
    ctx.sun.data.color = tuple(lin("ff6fd0")); ctx.sun.data.energy *= .75
    ctx.rim.data.color = tuple(lin("22e0ff")); ctx.fill.data.color = tuple(lin("c79bff"))
    key = "V" if ctx.seg == "V" else "G"
    sun, faces = _S["sun" + key]
    sun.hide_render = k <= .01
    ctx.vx.recolor(sun, "em", np.full(faces, 1.05 * k))
    body, caps, x, y, w, base, ph = _S["tw" + key]; n = len(x)
    h = base * (.72 + .22 * ctx.energy(t) + .28 * ctx.beat(t, 5) * (.5 + .5 * np.sin(ph + np.floor(ctx.phase(t)) * 2.4)))
    body.set(np.stack([x, y, h / 2], 1), np.stack([w, w, h], 1), np.tile(lin("1a0b3a"), (n, 1)), 1.)
    cap = np.where((np.arange(n) % 2 == 0)[:, None], lin("ff2fa0"), lin("22e0ff"))
    caps.set(np.stack([x, y, h + .2], 1), np.stack([w * 1.05, w * 1.05, np.full(n, .4)], 1), cap, .5 + .9 * k)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, zoom
    H, W = rgb.shape[:2]; lum = rgb @ np.array([.2126, .7152, .0722], np.float32)
    out = rgb + np.clip(1 - lum * 2.4, 0, 1)[..., None] * np.array([.014, -.008, .040], np.float32)
    mx, mn = rgb.max(-1), rgb.min(-1)
    small = (rgb * (np.clip((mx - .6) / .4, 0, 1) * np.clip((mx - mn) * 1.8, 0, 1))[..., None])[::4, ::4]   # only saturated light blooms, so pale lettering keeps its edges
    glow = np.stack([gaussian_filter(small[..., i], W * .004) for i in range(3)], -1)
    glow = zoom(glow, (H / glow.shape[0], W / glow.shape[1], 1), order=1)[:H, :W]
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(glow * (.7 + .25 * meta["beat"]), 0, 1))
    return out.astype(np.float32)
