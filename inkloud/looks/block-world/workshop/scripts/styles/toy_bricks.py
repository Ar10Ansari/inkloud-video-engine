"""Plastic construction bricks: studs on every open top, thin dark gaps between bricks, solid glossy colours."""
import math
import numpy as np

DESC = "glossy plastic toy bricks: studs on open tops, thin gaps, solid colours"
SOURCE = "idea: https://github.com/TobyLobster/ImportLDraw (GPL-2.0, used for the idea of plastic, gaps and studs only); written from scratch"
OFF = ("relief", "wind", "spring")   # printed grain, swaying stems and swinging cloth are not plastic

SIDES = 8
_heads = []   # (stud, head) pairs


def stud(radius, height):
    """one stud as (11, 4, 3): eight walls and an octagon lid, base at z 0"""
    a = (np.arange(SIDES) + .5) * 2 * math.pi / SIDES
    lo = np.stack([np.cos(a) * radius, np.sin(a) * radius, np.zeros(SIDES)], 1); hi = lo + (0, 0, height)
    walls = [[lo[i], lo[(i + 1) % SIDES], hi[(i + 1) % SIDES], hi[i]] for i in range(SIDES)]
    lid = [[hi[i] for i in q] for q in ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7))]
    return np.array(walls + lid)


def studs(ctx, key):
    vx = ctx.vx; g, off = ctx.grids[key]; a = g.a
    top = (a > 0) & (np.roll(a, -1, 2) == 0); top[0] = top[-1] = False; top[:, 0] = top[:, -1] = False; top[:, :, 0] = top[:, :, -1] = False
    I = np.argwhere(top)
    x, y = I[:, 0] - 1 + g.o[0], I[:, 1] - 1 + g.o[1]
    I = I[(np.abs(x) <= 42) & (y <= 64)] if key == "V" else I[np.hypot(x, y) <= 48]   # farther out a stud is smaller than a pixel
    names = [ctx.NAMES[i] for i in a[tuple(I.T)] - 1]
    tid = np.array([ctx.NAMES.index(vx.SIDES.get(k, (k,))[0]) for k in names]); em = np.array([vx.GLOWT.get(k, 0.) for k in names])
    base = np.stack([I[:, 0] - 1 + g.o[0], I[:, 1] - 1 + g.o[1], I[:, 2] + g.o[2]], 1).astype(float)
    S = stud(.29, .17); n, F = len(I), len(S)
    P = (base[:, None, None] + S[None]).reshape(-1, 4, 3)
    r, c = np.divmod(tid, 8); uv = np.repeat(np.stack([(c + .5) / 8, (r + .5) / 8], 1), F * 4, 0).reshape(-1, 4, 2)
    ao = np.ones((F, 4)); ao[:SIDES, :2] = .72   # a little shade where the stud meets the brick
    o = vx.quads("studs" + key, P, ctx.BLOCK, uv, ao=np.tile(ao, (n, 1)), em=np.repeat(em, F))
    o.matrix_world = vx.T(off); ctx.sets[key].append(o)


def head_stud(ctx, name, fig):
    head = fig.o["head"]; me = head.data
    P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", P); P = P.reshape(-1, 4, 3)
    C = np.empty(len(P) * 3, np.float32); me.attributes["col"].data.foreach_get("vector", C); C = C.reshape(-1, 3)
    z = float(P[..., 2].max()); col = C[P[..., 2].min(1) > z - 1e-4].mean(0)
    S = stud(2.4 / 16, 1.5 / 16) + (0, 0, z)
    o = ctx.vx.quads("headstud_" + name, S, ctx.LIT, col=np.tile(col, (len(S), 1)), em=np.full(len(S), .04))
    o.parent = head; _heads.append((o, head))
    cast = ctx.vx.bpy.data.collections.get("cast")   # the rim light that touches only the characters
    if cast: cast.objects.link(o)


def gaps(ctx):
    """a dark seam on the block grid: x and y seams sit at half numbers, z seams at whole ones"""
    def fn(n, src):
        tc = n.n.new("ShaderNodeTexCoord")
        d = n.vec("ABSOLUTE", n.vec("SUBTRACT", n.vec("FRACTION", n.vec("ADD", tc.outputs["Object"], (.5, .5, 0))), (.5, .5, .5)))   # .5 on a seam
        across = n.vec("SUBTRACT", (1, 1, 1), n.vec("ABSOLUTE", tc.outputs["Normal"]))
        s = n.n.new("ShaderNodeSeparateXYZ"); n.put(s.inputs[0], n.vec("MULTIPLY", d, across))
        edge = n.math("MAXIMUM", s.outputs[0], n.math("MAXIMUM", s.outputs[1], s.outputs[2]))
        near = n.smooth(n.n.new("ShaderNodeCameraData").outputs["View Distance"], 55., 18.)
        k = n.math("MULTIPLY", n.smooth(edge, .462, .485), near)
        return n.vec("SCALE", src, scale=n.math("SUBTRACT", 1., n.math("MULTIPLY", k, .62)))
    ctx.filter_colour(ctx.BLOCK, fn)


def scene(ctx):
    _heads.clear()
    a = np.empty(128 * 128 * 4, np.float32); ctx.ATLAS.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, k in enumerate(ctx.NAMES):   # moulded plastic: one solid colour per part, a bit richer
        if k in ("win", "lamp"): continue
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; m = q.mean((0, 1)); q[:] = np.clip(m.mean() + (m - m.mean()) * 1.22, 0, 1)
    ctx.ATLAS.pixels.foreach_set(a.ravel()); ctx.ATLAS.update(); ctx.ATLAS.pack()
    for m, rough in ((ctx.BLOCK, .24), (ctx.LIT, .28)):
        p = ctx.principled(m); p.inputs["Roughness"].default_value = rough; p.inputs["Specular IOR Level"].default_value = .5
    gaps(ctx)
    studs(ctx, "V"); studs(ctx, "G")
    for name, fig in ctx.figs.items(): head_stud(ctx, name, fig)


def frame(ctx, t):
    for o, head in _heads: o.hide_render = head.hide_render
