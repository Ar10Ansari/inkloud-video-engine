"""Plasticine on twos: lumpy shapes, finger marks in the surface, a small boil and lamp flicker in the finish."""
import numpy as np
import style

DESC = "plasticine stop-motion: lumpy shapes, finger marks, held on twos with boil and light flicker"
SOURCE = "idea: https://github.com/angrypenguinpng/blender-claymation-skill and https://github.com/xIBBAx/clayvoyant (both MIT); written from scratch"
OFF = ("relief", "wind", "spring")   # relief prints the block tiles back into the clay; wind and springs move smoothly
TWOS = 2
TEXT = 1.0


def lump(P, amp, freq):
    """push points by a smooth wobble that depends only on where they are, so shared corners stay together"""
    x, y, z = (P * freq).T
    d = np.stack([np.sin(1.3 * y + 2.1 * z + 1.7) + np.sin(2.7 * x - 1.9 * y + .4),
                  np.sin(1.9 * z + 1.4 * x + 4.2) + np.sin(2.3 * y - 2.9 * z + 2.0),
                  np.sin(1.6 * x + 2.4 * y + 3.1) + np.sin(3.1 * z - 1.2 * x + 5.3)], 1)
    return (P + d * (amp / 2)).astype(np.float32)


def knead(o, amp, freq):
    me = o.data; P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", P)
    me.vertices.foreach_set("co", lump(P.reshape(-1, 3), amp, freq).ravel()); me.update()


def clay(ctx, m, grain, height):
    """soft dents plus patches of fingerprint rings, fixed to the object; the rings fade out before they could shimmer"""
    n = ctx.nodes(m); p = ctx.principled(m); co = n.n.new("ShaderNodeTexCoord").outputs["Object"]
    no = n.n.new("ShaderNodeTexNoise"); n.put(no.inputs["Vector"], co); no.inputs["Scale"].default_value = grain; no.inputs["Detail"].default_value = 2.
    vo = n.n.new("ShaderNodeTexVoronoi"); n.put(vo.inputs["Vector"], co); vo.inputs["Scale"].default_value = grain * .7
    d = vo.outputs["Distance"]
    near = n.smooth(n.n.new("ShaderNodeCameraData").outputs["View Distance"], 7., 2.5)
    rings = n.math("MULTIPLY", n.math("SINE", n.math("MULTIPLY", d, 55.)), n.math("MULTIPLY", n.smooth(d, .42, .18), near))
    h = n.math("ADD", no.outputs[0], n.math("MULTIPLY", rings, .05))
    b = n.n.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .7; b.inputs["Distance"].default_value = height; n.put(b.inputs["Height"], h)
    n.put(p.inputs["Normal"], b.outputs["Normal"])
    p.inputs["Roughness"].default_value = .62; p.inputs["Specular IOR Level"].default_value = .32


def scene(ctx):
    ctx.render.use_motion_blur = False   # a stop-motion frame is a still photograph
    a = np.empty(128 * 128 * 4, np.float32); ctx.ATLAS.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, k in enumerate(ctx.NAMES):   # one colour of clay per block, a trace of the old paint left
        if k in ("win", "lamp"): continue
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; q[:] = q.mean((0, 1)) * .85 + q * .15
    ctx.ATLAS.pixels.foreach_set(a.ravel()); ctx.ATLAS.update(); ctx.ATLAS.pack()
    clay(ctx, ctx.BLOCK, 2.2, .09); clay(ctx, ctx.LIT, 7., .025)
    for L in ctx.sets.values():
        for o in L:
            if o.data.materials[0] != ctx.GLOW: knead(o, .085, 1.35)   # clouds stay as they are
    for f in ctx.figs.values():
        for o in f.o.values(): knead(o, .012, 7.)
    knead(ctx.crate, .014, 7.)


def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import map_coordinates
    H, W = rgb.shape[:2]; step = frame_index // 2
    cell = max(8, W // 18); g = meta["rng"]("boil", step).random((2, H // cell + 3, W // cell + 3)).astype(np.float32) * 2 - 1
    y, x = np.mgrid[:H, :W].astype(np.float32)
    amp = np.float32(1.3 * W / 1080)
    if depth is not None: amp = amp * ((depth < .995) & ~style.planet_mask(meta, depth, H, W))   # sky and planets carry the lyrics: they hold still
    dy, dx = (map_coordinates(g[i], [y / cell, x / cell], order=3, mode="nearest").astype(np.float32) * amp for i in (0, 1))
    out = np.stack([map_coordinates(rgb[..., i], [y + dy, x + dx], order=1, mode="nearest") for i in range(3)], -1).astype(np.float32)
    flick = 1 + .025 * float(meta["rng"]("flicker", step).uniform(-1, 1))
    l = out.mean(-1, keepdims=True)
    out = (l + (out - l) * 1.06) * np.array([1.015, 1.0, .975], np.float32) * np.float32(flick)
    return np.clip(out, 0, 1).astype(np.float32)
