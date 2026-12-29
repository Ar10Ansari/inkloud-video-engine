"""Rainy neon night: dark blue sky, glowing picture signs, pink and cyan lamps, glossy wet ground, falling rain and smeared reflections.
The reflections are glossy highlights plus a downward smear of bright pixels in the finishing pass, not true mirror reflections."""
import numpy as np
import style

DESC = "rainy night: neon signs, wet glossy ground, pink and cyan light, rain"
SOURCE = "idea: https://github.com/billpwchan/neon-zenith (MIT code, assets separately); no code or assets used"
OFF = ("rays",)
NEON = ("ff2fa0", "28e6ff", "b45cff", "ffb020", "3dff9a")
# x, y of the front face, bottom z, pixels wide, pixels high, colour. Signs hang on house fronts or stand on poles
SIGNS = dict(V=[(6.8, 7.42, 1.2, 7, 12, 0), (11.2, 7.42, 2.0, 9, 7, 1), (-10.2, 12.42, 1.1, 8, 10, 1), (9.2, 20.42, 1.3, 10, 7, 2),
                (-7.0, 24.42, 1.6, 9, 12, 0), (6.4, 31.42, 1.2, 10, 8, 3), (-3.9, 14.0, 2.4, 7, 14, 4), (4.7, 19.0, 2.6, 7, 14, 1)],
             G=[(-10.8, 8.42, 1.1, 8, 10, 0), (11.6, 13.42, 1.1, 8, 10, 1), (8.6, -15.58, 1.0, 9, 8, 2), (-6.2, 6.0, 2.0, 6, 12, 4), (6.4, 9.0, 2.2, 6, 12, 0)])
_BUILT = {}

def _ramp(t, a, b):
    k = min(1., max(0., (t - a) / (b - a))); return k * k * (3 - 2 * k)
def _wet(place, t): return 1 - _ramp(t, 19.1, 20.35) if place == "V" else 1 - _ramp(t, 26.5, 27.4) if place == "G" else 0.

def _cube(ctx, c, size): return ctx.vx.CUBE * np.array(size) + np.array(c)

def _signs(ctx, key, off):
    P, col, em, own = [], [], [], []; lin = ctx.vx.lin; px = 1 / 8
    for n, (x, y, z, w, h, ci) in enumerate(SIGNS[key]):
        g = ctx.rng("sign", key, n); half = g.random((h, (w + 1) // 2)) < .42; art = np.concatenate([half, half[:, ::-1][:, w % 2:]], 1)   # mirrored abstract picture, no words
        def box(c, s, colour, glow):
            P.append(_cube(ctx, c, s)); col.extend([lin(colour)] * 6); em.extend([glow] * 6); own.extend([n] * 6)
        for i in range(w):
            for j in range(h):
                edge = i in (0, w - 1) or j in (0, h - 1); inner = 1 < i < w - 2 and 1 < j < h - 2 and art[j, i]
                lit = edge or inner
                box((x + (i - w / 2 + .5) * px, y, z + (j + .5) * px), (px, .08, px), NEON[ci] if edge else NEON[(ci + 2) % 5] if inner else "0a0814", 1.5 if lit else .2)
        if y == int(y): box((x, y + .09, z / 2), (.12, .12, z), "15121f", .3)   # free-standing: give it a pole
    o = ctx.vx.quads("neon" + key, np.concatenate(P), ctx.GLOW, col=np.array(col), em=np.array(em))
    o.matrix_world = ctx.vx.T(off); o.visible_shadow = False
    _BUILT[key] = (o, np.array(em, np.float32), np.array(own))
    ctx.sets[key].append(o)

def _wet_ground(ctx):
    n = ctx.nodes(ctx.BLOCK); p = ctx.principled(ctx.BLOCK); inp = p.inputs["Roughness"]
    src = inp.links[0].from_socket if inp.is_linked else inp.default_value
    geo = n.n.new("ShaderNodeNewGeometry"); sep = n.n.new("ShaderNodeSeparateXYZ"); n.l.new(geo.outputs["True Normal"], sep.inputs[0])
    up = n.math("MAXIMUM", sep.outputs[2], 0)
    n.l.new(n.math("MULTIPLY", src, n.math("SUBTRACT", 1, n.math("MULTIPLY", up, .78))), inp)
    p.inputs["Specular IOR Level"].default_value = .8

def scene(ctx):
    _wet_ground(ctx)
    _signs(ctx, "V", ctx.film["V0"]); _signs(ctx, "G", ctx.film["G0"])

def frame(ctx, t):
    if ctx.seg == "S": return
    k = _wet(ctx.seg, t); lin = ctx.vx.lin
    night = [lin(c) for c in ("4a1d5e", "151a45", "05061a")]
    sky = [a * (1 - k) + q * k for a, q in zip(ctx.sky(), night)]
    ctx.set_sky(*sky, ctx.STAR.default_value * (1 - k), ctx.AMB.default_value)
    fog = lin("24204a") * k + sky[0] * (1 - k)
    ctx.fog_colour.default_value = (*fog, 1); ctx.fog_distance.default_value = 70
    ctx.sun.data.energy = .9; ctx.sun.data.color = tuple(lin("7f9cff"))
    ctx.rim.data.color = tuple(lin("ff3fb0")); ctx.fill.data.color = tuple(lin("7fe4ff"))
    lamps = ctx.village_lamps if ctx.seg == "V" else ctx.grove_lamps
    for i, l in enumerate(lamps): l.data.color = tuple(lin(("ff4fb4", "35d8ff", "ffb457")[i % 3]))
    o, em, own = _BUILT["V" if ctx.seg == "V" else "G"]
    pulse = 1 + .25 * ctx.beat(t, 5)
    buzz = style.noise(7, own, int(t * 12)) > .012   # a tube drops out now and then
    ctx.vx.recolor(o, "em", em * pulse * np.where(buzz, 1., .45))

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, zoom
    k = _wet(meta.get("place", "V"), meta["t"]); H, W = rgb.shape[:2]
    lum = rgb @ np.array([.2126, .7152, .0722], np.float32)
    out = rgb + np.clip(1 - lum * 2.2, 0, 1)[..., None] * np.array([-.008, .004, .030], np.float32)
    small = (rgb * np.clip((lum - .55) / .45, 0, 1)[..., None])[::4, ::4]; h, w = small.shape[:2]
    glow = np.stack([gaussian_filter(small[..., i], w * .012) for i in range(3)], -1)
    smear = np.zeros_like(small)
    for i in range(1, 15):   # bright things run downwards, as on a wet road
        d = int(i * h * .012) + 1
        if d < h: smear[d:] += small[:h - d] * (.86 ** i)
    smear = np.stack([gaussian_filter(smear[..., i], (h * .006, w * .002)) for i in range(3)], -1) * .22
    rows = (np.arange(h) // 2)
    ripple = .55 + .45 * style.noise(3, rows, int(meta["song"] * 8))
    smear *= ripple[:, None, None].astype(np.float32)
    up = lambda a: zoom(a, (H / h, W / w, 1), order=1)[:H, :W]
    add = up(glow.astype(np.float32)) * .5
    if depth is not None and k > 0:
        yy = (np.arange(H, dtype=np.float32) / H)[:, None]
        ground = np.clip((yy - .52) / .14, 0, 1) * (depth < .995)
        add = add + up(smear.astype(np.float32)) * (ground * k)[..., None]
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(add, 0, 1))
    if k > 0:
        x = np.arange(W, dtype=np.float32)[None, :]; y = np.arange(H, dtype=np.float32)[:, None]; s = meta["song"]; px = W / 1080
        for n, (dist, cell, length, speed, strength) in enumerate(((3., 26., 190., 2500., .30), (10., 17., 110., 1700., .22), (26., 11., 60., 1100., .15))):
            u = (x + .16 * y) / (cell * px); col = np.floor(u).astype(np.int64); across = u - col
            v = (y - s * speed * px) / (length * 3 * px) + style.noise(11 + n, col); seg = np.floor(v).astype(np.int64); along = v - seg
            drop = (style.noise(21 + n, col, seg) < .5) & (along < .34) & (np.abs(across - .5) < 1.1 / cell)
            a = drop * np.clip(along / .34, 0, 1) * strength * k
            if depth is not None: a = a * (depth * meta.get("far", 118.) > dist)
            out = out + (np.array([.66, .78, 1.], np.float32) - out) * a[..., None].astype(np.float32)
    return out.astype(np.float32)
