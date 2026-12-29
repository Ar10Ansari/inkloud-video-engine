"""Block-world engine for Blender: voxel grids, breakable block Earths, block characters, block lettering, cube particles.
Everything is drawn in code; no game assets. Used by film.py."""
import clock
import bpy, json, math, os
import numpy as np
from mathutils import Vector as V, Matrix as M

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
T = M.Translation
def RX(a): return M.Rotation(a, 4, "X")
def RY(a): return M.Rotation(a, 4, "Y")
def RZ(a): return M.Rotation(a, 4, "Z")
def SC(x, y=None, z=None): return M.Diagonal((x, x if y is None else y, x if z is None else z, 1))
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)
def ramp(t, a, b): return smooth((t - a) / (b - a))
def lerp(a, b, k): return a + (b - a) * k
def keys(ks, t, ease=smooth):
    """ks: [(time, value or tuple)]"""
    if t <= ks[0][0]: return ks[0][1]
    for (a, p), (b, q) in zip(ks, ks[1:]):
        if t <= b:
            k = ease((t - a) / (b - a))
            return tuple(lerp(x, y, k) for x, y in zip(p, q)) if isinstance(p, tuple) else lerp(p, q, k)
    return ks[-1][1]
def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255
def lin(c):
    c = rgb(c) if isinstance(c, str) else np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((np.clip(c, 0, 9) + .055) / 1.055) ** 2.4)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rng = np.random.default_rng(11)

# ---------------------------------------------------------------- nodes
class Nodes:
    def __init__(s, tree): s.t = tree; s.n = tree.nodes; s.l = tree.links
    def put(s, inp, v):
        if isinstance(v, bpy.types.NodeSocket): s.l.new(v, inp)
        elif v is not None:
            try: inp.default_value = v
            except Exception: inp.default_value = (*v, 1)
    def math(s, op, a, b=None, c=None, clamp=False):
        n = s.n.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is not None: s.put(n.inputs[i], v)
        return n.outputs[0]
    def vec(s, op, a, b=None, scale=None):
        n = s.n.new("ShaderNodeVectorMath"); n.operation = op; s.put(n.inputs[0], a)
        if b is not None: s.put(n.inputs[1], b)
        if scale is not None: s.put(n.inputs["Scale"], scale)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else "Vector"]
    def attr(s, name, out="Fac"):
        n = s.n.new("ShaderNodeAttribute"); n.attribute_name = name; return n.outputs[out]
    def value(s, v=0.): n = s.n.new("ShaderNodeValue"); n.outputs[0].default_value = v; return n.outputs[0]
    def color(s, v=(0, 0, 0)): n = s.n.new("ShaderNodeRGB"); n.outputs[0].default_value = (*v, 1); return n.outputs[0]
    def smooth(s, x, a, b):
        n = s.n.new("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"
        for i, v in enumerate((x, a, b)): s.put(n.inputs[i], v)
        return n.outputs[0]
    def ramp(s, x, stops):
        n = s.n.new("ShaderNodeValToRGB"); s.put(n.inputs[0], x); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*lin(c), 1)
        return n.outputs[0]
    def mix(s, k, a, b):
        n = s.n.new("ShaderNodeMix"); n.data_type = "RGBA"; s.put(n.inputs[0], k); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def emit(s, c, k=1.): n = s.n.new("ShaderNodeEmission"); s.put(n.inputs[0], c); s.put(n.inputs[1], k); return n.outputs[0]
    def out(s, sh, world=False): s.l.new(sh, s.n.new("ShaderNodeOutputWorld" if world else "ShaderNodeOutputMaterial").inputs[0])

def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); return m, Nodes(m.node_tree)

# one sky recipe used by the world and by the planets' haze
SKY = bpy.data.node_groups.new("sky", "ShaderNodeTree")
SKY.interface.new_socket("Dir", in_out="INPUT", socket_type="NodeSocketVector")
SKY.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
_s = Nodes(SKY); _gi, _go = SKY.nodes.new("NodeGroupInput"), SKY.nodes.new("NodeGroupOutput")
_sp = SKY.nodes.new("ShaderNodeSeparateXYZ"); SKY.links.new(_gi.outputs[0], _sp.inputs[0])
SKYC = [_s.color() for _ in range(3)]
SKY.links.new(_s.mix(_s.smooth(_sp.outputs[2], .16, .85), _s.mix(_s.smooth(_sp.outputs[2], -.06, .30), SKYC[0], SKYC[1]), SKYC[2]), _go.inputs[0])
def sky_node(n, d): g = n.n.new("ShaderNodeGroup"); g.node_tree = SKY; n.put(g.inputs[0], d); return g.outputs[0]
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True; world.node_tree.nodes.clear()
_w = Nodes(world.node_tree); _tc = _w.n.new("ShaderNodeTexCoord").outputs["Generated"]
STAR, AMB = _w.value(), _w.value(1)
_vr = _w.n.new("ShaderNodeVectorRotate"); _vr.rotation_type = "X_AXIS"; _w.put(_vr.inputs["Vector"], _tc); STARROT = _vr.inputs["Angle"]   # keeps the stars still when the film changes place
def _stars(cells, thr):
    q = _w.n.new("ShaderNodeVectorMath"); q.operation = "SNAP"; _w.put(q.inputs[0], _vr.outputs[0]); q.inputs[1].default_value = (1 / cells,) * 3
    wn = _w.n.new("ShaderNodeTexWhiteNoise"); _w.put(wn.inputs[0], q.outputs[0])
    return _w.math("MULTIPLY", _w.smooth(wn.outputs[0], thr, 1), 1.6)
_st = _w.math("MULTIPLY", _w.math("ADD", _stars(330, .9986), _stars(210, .9994)), STAR)
_lp = _w.n.new("ShaderNodeLightPath").outputs["Is Camera Ray"]
_bg = _w.n.new("ShaderNodeBackground"); _w.put(_bg.inputs[0], _w.vec("ADD", sky_node(_w, _tc), _w.vec("SCALE", (.85, .92, 1), scale=_st)))
_w.put(_bg.inputs[1], _w.mix(_lp, AMB, (1, 1, 1))); _w.out(_bg.outputs[0], True)
def set_sky(h, m, z, stars, amb):
    for s, c in zip(SKYC, (h, m, z)): s.default_value = (*c, 1)
    STAR.default_value = stars; AMB.default_value = amb

# ---------------------------------------------------------------- quads -> mesh
def quads(name, P, material, uv=None, **attrs):
    """P: (F,4,3). attrs: per-face arrays, (F,), (F,3) or (F,4) per corner as ao"""
    F = len(P); me = bpy.data.meshes.new(name)
    me.vertices.add(F * 4); me.vertices.foreach_set("co", P.astype(np.float32).ravel())
    me.loops.add(F * 4); me.loops.foreach_set("vertex_index", np.arange(F * 4, dtype=np.int32))
    me.polygons.add(F); me.polygons.foreach_set("loop_start", np.arange(0, F * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    if uv is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    for k, a in attrs.items():
        a = np.asarray(a, np.float32)
        if a.ndim == 1: me.attributes.new(k, "FLOAT", "FACE").data.foreach_set("value", a)
        elif a.shape[1] == 3: me.attributes.new(k, "FLOAT_VECTOR", "FACE").data.foreach_set("vector", a.ravel())
        else: me.attributes.new(k, "FLOAT", "CORNER").data.foreach_set("value", a.ravel())
    me.materials.append(material)
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); return o
def move(o, P): o.data.vertices.foreach_set("co", P.astype(np.float32).ravel()); o.data.update()
def recolor(o, name, a):
    d = o.data.attributes[name].data; d.foreach_set("vector" if a.ndim == 2 else "value", a.astype(np.float32).ravel())

CUBE = np.array([[(1,-1,-1),(1,1,-1),(1,1,1),(1,-1,1)], [(-1,1,-1),(-1,-1,-1),(-1,-1,1),(-1,1,1)], [(1,1,-1),(-1,1,-1),(-1,1,1),(1,1,1)],
                 [(-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1)], [(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)], [(-1,1,-1),(1,1,-1),(1,-1,-1),(-1,-1,-1)]], float) / 2
NORM = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]

# coloured cubes: glow (letters, embers) or lit (characters)
GLOW, _g = mat("glow"); _g.out(_g.emit(_g.attr("col", "Vector"), _g.attr("em")))
LIT, _l = mat("lit"); _b = _l.n.new("ShaderNodeBsdfPrincipled"); _b.inputs["Roughness"].default_value = .85; _b.inputs["Specular IOR Level"].default_value = .15
_l.put(_b.inputs["Base Color"], _l.attr("col", "Vector")); _l.put(_b.inputs["Emission Color"], _l.attr("col", "Vector")); _l.put(_b.inputs["Emission Strength"], _l.attr("em")); _l.out(_b.outputs[0])

class Cubes:
    """N loose cubes, updated every frame"""
    def __init__(s, name, n, material=GLOW):
        s.n = n; s.o = quads(name, np.zeros((n * 6, 4, 3)), material, col=np.ones((n * 6, 3)), em=np.ones(n * 6))
        s.o.visible_shadow = material is not GLOW
        a = rng.normal(size=(n, 3)); s.ax = a / np.linalg.norm(a, axis=1)[:, None]
    def set(s, pos, size, col=None, em=None, spin=None):
        c = CUBE[None] * np.asarray(size, float).reshape(-1, 1, 1, *((1,) if np.ndim(size) < 2 else (3,)))
        if spin is not None:
            k = s.ax[:, None, None]; a = np.asarray(spin).reshape(-1, 1, 1, 1); c = np.broadcast_to(c, (s.n, 6, 4, 3))
            c = c * np.cos(a) + np.cross(np.broadcast_to(k, c.shape), c) * np.sin(a) + k * (c * k).sum(-1, keepdims=True) * (1 - np.cos(a))
        move(s.o, np.broadcast_to(np.asarray(pos, float)[:, None, None] + c, (s.n, 6, 4, 3)))
        if col is not None: recolor(s.o, "col", np.repeat(np.broadcast_to(col, (s.n, 3)), 6, 0))
        if em is not None: recolor(s.o, "em", np.repeat(np.broadcast_to(em, s.n), 6))

# ---------------------------------------------------------------- textures (16 x 16, one atlas)
def hexnoise(c, a=.06, chunky=False):
    n = rng.normal(0, a, (16, 16, 1)); 
    if chunky: n = n * .5 + np.repeat(np.repeat(rng.normal(0, a, (8, 8, 1)), 2, 0), 2, 1)
    return np.clip(rgb(c) * (1 + n * 1.6) + n * .25, 0, 1)
def speck(t, c, p): t = t.copy(); m = rng.random((16, 16)) < p; t[m] = rgb(c) * (1 + rng.normal(0, .05, (m.sum(), 1))); return np.clip(t, 0, 1)
def planks(c):
    t = hexnoise(c, .035); t *= 1 + .06 * np.sin(np.arange(16) * .9 + rng.random((16, 1)) * 2)[..., None]
    t[3::4] *= .62; t[0::4] *= 1.08
    for i, r in enumerate(range(0, 16, 4)): t[r:r + 3, (5 + i * 6) % 16] *= .66
    return np.clip(t, 0, 1)
def bark(c): t = hexnoise(c, .05); return np.clip(t * (1 - .35 * (rng.random((1, 16, 1)) < .35)) * (1 + .1 * np.sin(np.arange(16))[None, :, None]), 0, 1)
def cobble(c):
    t = hexnoise(c, .05, True); y, x = np.mgrid[:16, :16]; p = rng.random((9, 2)) * 16
    d = np.sort([np.hypot((x - a + 8) % 16 - 8, (y - b + 8) % 16 - 8) for a, b in p], 0); t[(d[1] - d[0]) < 1.1] *= .55; return t
def leaves(c, c2): t = hexnoise(c, .10, True); m = rng.random((16, 16)); t[m < .2] *= .45; t = np.where(m[..., None] > .84, rgb(c2), t); return np.clip(t, 0, 1)
def side(top, low): t = low.copy(); d = rng.integers(2, 6, 16); t[np.arange(16)[:, None] < d] = top[np.arange(16)[:, None] < d]; return t
def pane(glow):
    t = planks("5a3d22"); g = np.clip(rgb(glow) * (1 + rng.normal(0, .06, (16, 16, 1))), 0, 1); m = np.zeros((16, 16), bool); m[2:14, 2:14] = True; m[7:9] = False; m[:, 7:9] = False
    t[m] = g[m]; return t
def hay(): t = hexnoise("d29a2a", .10); t[:, ::3] *= .82; t[4:6] = rgb("9c3f22"); t[11:13] = rgb("9c3f22"); return np.clip(t, 0, 1)
_gr, _dk, _di = hexnoise("5d8f3c", .09, True), hexnoise("2f5a40", .10, True), speck(hexnoise("7a5236", .07, True), "5d3c27", .12)
TILES = dict(grass=_gr, gside=side(_gr, _di), dirt=_di, dgrass=_dk, dside=side(_dk, _di), petal=speck(_dk, "f39ac4", .42), path=speck(hexnoise("a98757", .06, True), "8c6d44", .2),
    plank=planks("b48a50"), dplank=planks("6b4526"), log=bark("5a4028"), clog=bark("4a2c33"), cobble=cobble("8a8a90"), stone=hexnoise("77747f", .05, True), snow=hexnoise("e9ecfa", .025),
    sside=side(hexnoise("e9ecfa", .025), hexnoise("77747f", .05, True)), oak=leaves("3f6b2c", "6f9a3c"), dark=leaves("26472f", "3b6a3e"), cherry=leaves("e884b6", "ffc6df"), cherry2=leaves("cc5f9e", "f7a6cd"),
    hay=hay(), win=pane("ffc765"), lamp=np.clip(hexnoise("ffd98c", .10), 0, 1), wool=hexnoise("d8d2e2", .03), farm=speck(hexnoise("4c3020", .06, True), "2e1c12", .3), wheat=leaves("d8b33f", "f3dc7a"), water=hexnoise("3f6fd6", .04, True))
NAMES = list(TILES); GLOWT = {"win": 1.5, "lamp": 1.6}
_at = np.zeros((128, 128, 4), np.float32); _at[..., 3] = 1
for i, k in enumerate(NAMES): r, c = divmod(i, 8); _at[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3] = TILES[k][::-1]
ATLAS = bpy.data.images.new("atlas", 128, 128); ATLAS.pixels.foreach_set(_at.ravel()); ATLAS.pack()
BLOCK, _n = mat("block"); _tx = _n.n.new("ShaderNodeTexImage"); _tx.image = ATLAS; _tx.interpolation = "Closest"
_c = _n.vec("SCALE", _tx.outputs[0], scale=_n.attr("ao")); _b = _n.n.new("ShaderNodeBsdfPrincipled"); _b.inputs["Roughness"].default_value = .95; _b.inputs["Specular IOR Level"].default_value = .1
_n.put(_b.inputs["Base Color"], _c); _n.put(_b.inputs["Emission Color"], _tx.outputs[0]); LAMPK = _n.value(1.); _n.put(_b.inputs["Emission Strength"], _n.math("MULTIPLY", _n.attr("em"), LAMPK))
FOGC, FOGD = _n.color(), _n.value(120.)
_dist = _n.n.new("ShaderNodeCameraData").outputs["View Distance"]; _f = _n.math("SUBTRACT", 1, _n.math("EXPONENT", _n.math("DIVIDE", _n.math("MULTIPLY", _dist, -1), FOGD)))
_mx = _n.n.new("ShaderNodeMixShader"); _n.put(_mx.inputs[0], _n.math("MULTIPLY", _f, _n.math("SUBTRACT", 1, _n.math("MULTIPLY", _n.attr("em"), .12, clamp=True)))); _n.l.new(_b.outputs[0], _mx.inputs[1]); _n.l.new(_n.emit(FOGC), _mx.inputs[2]); _n.out(_mx.outputs[0])
SIDES = dict(grass=("grass", "gside", "dirt"), dgrass=("dgrass", "dside", "dirt"), petal=("petal", "dside", "dirt"), snow=("snow", "sside", "stone"), path=("path", "dirt", "dirt"), farm=("farm", "dirt", "dirt"))

class Grid:
    """block grid; g.set / g.box then g.build()"""
    def __init__(s, size, origin): s.a = np.zeros([n + 2 for n in size], np.uint8); s.o = np.array(origin)
    def idx(s, x, y, z): return x - s.o[0] + 1, y - s.o[1] + 1, z - s.o[2] + 1
    def set(s, x, y, z, k, over=True):
        i = s.idx(x, y, z)
        if all(0 < q < n - 1 for q, n in zip(i, s.a.shape)) and (over or not s.a[i]): s.a[i] = NAMES.index(k) + 1 if k else 0
    def box(s, x0, y0, z0, x1, y1, z1, k, over=True):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1): s.set(x, y, z, k, over)
    def build(s, name, M0=None):
        a = s.a; Ps, Uv, Ao, Em = [], [], [], []
        solid = a > 0; tid = np.array([[0] * 3] + [[NAMES.index(q) for q in SIDES.get(k, (k,) * 3)] for k in NAMES]); em = np.array([0.] + [GLOWT.get(k, 0) for k in NAMES])
        for f, n in enumerate(NORM):
            nb = np.roll(solid, [-q for q in n], (0, 1, 2)); m = solid & ~nb; m[0] = m[-1] = False; m[:, 0] = m[:, -1] = False; m[:, :, 0] = m[:, :, -1] = False
            I = np.argwhere(m)
            if f == 5: I = I[I[:, 2] > 1]
            ids = a[tuple(I.T)]; Ps.append((I - 1 + s.o)[:, None] + CUBE[f] + (0, 0, .5)); Em.append(em[ids])
            t = tid[ids][:, 0 if f == 4 else 2 if f == 5 else 1]; r, c = np.divmod(t, 8)
            Uv.append(np.stack([np.stack([(c + u) / 8, (r + v) / 8], -1) for u, v in ((.003, .003), (.997, .003), (.997, .997), (.003, .997))], 1))
            ao = np.zeros((len(I), 4)); ax = [i for i in range(3) if not n[i]]
            for q in range(4):  # corner shade from the three neighbours in front of the face
                s1, s2 = np.zeros(3, int), np.zeros(3, int); s1[ax[0]] = np.sign(CUBE[f][q][ax[0]]); s2[ax[1]] = np.sign(CUBE[f][q][ax[1]])
                b = I + n; ao[:, q] = sum(solid[tuple(np.clip(b + d, 0, np.array(a.shape) - 1).T)].astype(float) for d in (s1, s2, s1 + s2))
            Ao.append(1 - .2 * ao)
        o = quads(name, np.concatenate(Ps), BLOCK, np.concatenate(Uv), ao=np.concatenate(Ao), em=np.concatenate(Em))
        if M0: o.matrix_world = M0
        return o

# ---------------------------------------------------------------- the block Earth
def noise3(p, f, seed=0):
    r = np.random.default_rng(seed); o = 0
    for i in range(4):
        k = r.normal(size=(5, 3)) * f * 1.9 ** i; o = o + (np.sin(p @ k.T + r.random(5) * 6.3).sum(-1)) / 5 / 1.7 ** i
    return o
PMAT = {}
def planet_material(name):
    m, n = mat(name); geo = n.n.new("ShaderNodeNewGeometry"); P, Nn, I = geo.outputs["Position"], geo.outputs["True Normal"], geo.outputs["Incoming"]
    oi = n.n.new("ShaderNodeObjectInfo").outputs["Location"]
    def tri(v=(0, 0, 0)):
        c = n.n.new("ShaderNodeCombineXYZ"); c.inputs[0].default_value, c.inputs[1].default_value, c.inputs[2].default_value = v; return c
    S, O = tri((1, 0, 0)), tri(); u = {k: n.value(v) for k, v in dict(haze=0, crack=-1, heat=-1, pulse=1, bright=1, dim=0, reach=50).items()}
    rad = n.vec("NORMALIZE", n.vec("SUBTRACT", P, oi)); L = n.vec("DOT_PRODUCT", rad, S.outputs[0]); lit = n.smooth(L, -.12, .38)
    ndl = n.math("MAXIMUM", n.vec("DOT_PRODUCT", Nn, S.outputs[0]), 0)
    day = n.math("MULTIPLY", lit, n.math("ADD", .5, n.math("MULTIPLY", ndl, .85)))
    k = n.math("MULTIPLY", n.math("ADD", day, .035), u["bright"])
    k = n.math("MULTIPLY", k, n.math("SUBTRACT", 1, n.math("MULTIPLY", u["dim"], .45)))
    c = n.vec("SCALE", n.attr("col", "Vector"), scale=k)
    night = n.math("SUBTRACT", 1, n.math("MULTIPLY", lit, .85)); cty = n.math("MULTIPLY", n.math("MULTIPLY", n.attr("city"), night), u["pulse"])
    c = n.vec("ADD", c, n.vec("SCALE", (1.0, .62, .25), scale=n.math("MULTIPLY", cty, 1.5)))
    fr = n.math("POWER", n.math("SUBTRACT", 1, n.math("ABSOLUTE", n.vec("DOT_PRODUCT", rad, I))), 3.2)
    c = n.vec("ADD", c, n.vec("SCALE", (.22, .48, 1.0), scale=n.math("MULTIPLY", fr, n.math("ADD", .22, lit))))
    d = n.math("ADD", n.vec("DISTANCE", P, O.outputs[0]), n.math("MULTIPLY", n.attr("rnd"), 7))
    front = n.smooth(d, u["crack"], n.math("SUBTRACT", u["crack"], 9)); f2 = n.smooth(d, u["heat"], n.math("SUBTRACT", u["heat"], 12))
    hot = n.math("MAXIMUM", n.math("MULTIPLY", n.attr("edge"), front), n.math("MAXIMUM", n.math("MULTIPLY", n.attr("inner"), .95), f2))
    fall = n.math("SUBTRACT", 1.12, n.math("DIVIDE", d, u["reach"])); hv = n.math("MULTIPLY", hot, n.math("MULTIPLY", n.math("MAXIMUM", fall, .12), n.math("ADD", n.math("ADD", .50, n.math("MULTIPLY", n.attr("lump"), .75)), n.math("MULTIPLY", n.attr("rnd"), .34))), clamp=True)
    lava = n.ramp(hv, [(0, "000000"), (.22, "3a0b06"), (.45, "c5310a"), (.68, "ff7a1c"), (.88, "ffc061"), (1, "fff2cf")])
    c = n.mix(n.math("MULTIPLY", hot, 1.4, clamp=True), c, n.vec("SCALE", lava, scale=1.7))
    hz = sky_node(n, n.vec("SCALE", I, scale=-1)); c = n.vec("ADD", n.vec("SCALE", c, scale=n.math("SUBTRACT", 1, n.math("MULTIPLY", u["haze"], .3))), n.vec("SCALE", hz, scale=u["haze"]))
    n.out(n.emit(c)); u["S"], u["O"] = S, O; return m, u

class Planet:
    def __init__(s, name, N=96, spin=0., tilt=0., pink=False, seed=1, chunks=150):
        r = np.random.default_rng(seed); land, coast = np.load(ROOT + "/data/land.npy"), np.load(ROOT + "/data/coast.npy")
        g = np.tan((np.linspace(0, 1, N + 1) - .5) * math.pi / 2); X, Y = np.meshgrid(g, g, indexing="ij")
        seeds = r.normal(size=(chunks, 3)); seeds /= np.linalg.norm(seeds, axis=1)[:, None]
        Ps, A = [], {k: [] for k in ("col", "city", "edge", "inner", "rnd", "lump", "ch")}
        Q = np.array((RX(tilt) @ RZ(spin)).to_3x3())
        for ax in range(3):
            for sg in (1, -1):
                D = np.zeros((N + 1, N + 1, 3)); D[..., ax] = sg; D[..., (ax + 1) % 3] = X * sg; D[..., (ax + 2) % 3] = Y; D /= np.linalg.norm(D, axis=-1)[..., None]
                c = D[:-1, :-1] + D[1:, 1:]; c /= np.linalg.norm(c, axis=-1)[..., None]
                geo = c @ Q   # position on the real globe
                lat, lon = np.degrees(np.arcsin(np.clip(geo[..., 2], -1, 1))), np.degrees(np.arctan2(geo[..., 1], geo[..., 0]))
                iy, ix = np.clip(((90 - lat) * 4).astype(int), 0, 719), ((lon + 180) * 4).astype(int) % 1440
                ln = land[iy, ix]; n1, n2 = noise3(geo, 5, seed), noise3(geo, 14, seed + 9); rn = r.random((N, N))
                al = np.abs(lat); col = np.zeros((N, N, 3)); h = np.zeros((N, N))
                col[:] = rgb("1c4f9c"); col[coast[iy, ix] < 14] = rgb("2f79c4"); col[~ln & (n1 > .55)] = rgb("173f86")
                def on(m, c1, c2, hh): m = m & ln; col[m] = np.where((rn[m] < .35)[:, None], rgb(c1), rgb(c2)); h[m] = hh
                on(ln, "4f8f3f", "5fa048", 1); on(n2 > .35, "2f6b35", "39793b", 2)
                on((al > 14) & (al < 33) & (n1 > -.35), "d9bd7c", "cda866", 1)
                if pink: on((n1 + .5 * n2 > .25), "ee8fc0", "d96fae", 2)
                on(n1 + n2 > .95, "8c8a94", "a5a3ad", 3); on(n1 + n2 > 1.2, "eef1fb", "dfe4f4", 4); on(al + 9 * n2 > 62, "eef1fb", "dfe4f4", 2)
                ice = ~ln & (al > 74); col[ice] = rgb("dbe6f7")
                city = (ln & (al < 60) & (noise3(geo, 9, seed + 3) + .35 * noise3(geo, 40, 5) > .32) & (rn > .55)).astype(float) * (.4 + .6 * r.random((N, N)))
                ch = np.argmax((c + r.normal(0, .012, c.shape)) @ seeds.T, -1); H = 1 + h * .0085
                col = lin(np.clip(col * (1 + r.normal(0, .06, (N, N, 1))), 0, 1))
                quad = [D[:-1, :-1], D[1:, :-1], D[1:, 1:], D[:-1, 1:]]
                diff = np.zeros((N, N), bool); sides = []
                for a, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                    pad = lambda q, v: np.pad(q, 1, constant_values=v)[1 + dx:N + 1 + dx, 1 + dy:N + 1 + dy]
                    hn, cn = pad(H, 0.), pad(ch, -1); bd = hn == 0; e = (cn != ch); diff |= e & ~bd
                    sides.append((a, np.where(bd, 1 - .01, hn), e | bd))
                def add(m, p, **k):
                    Ps.append(p[m]); n_ = int(m.sum())
                    for q in A: v = k.get(q, 0.); A[q].append(np.broadcast_to(v[m] if isinstance(v, np.ndarray) and v.shape[:2] == (N, N) else np.asarray(v, float), (n_, 3) if q == "col" else (n_,)))
                full = np.ones((N, N), bool); edge = diff.astype(float); fl = lambda p: p if True else p
                lump = np.clip(.5 * noise3(c, 9, 77), -.6, .6); add(full, np.stack([q * H[..., None] for q in quad], 2), col=col, city=city, edge=edge, rnd=rn, lump=lump, ch=ch)
                for a, hn, e in sides:
                    p, q = quad[a], quad[(a + 1) % 4]; w = lambda lo, hi: np.stack([p * lo[..., None], q * lo[..., None], q * hi[..., None], p * hi[..., None]], 2)
                    add(hn < H - 1e-4, w(hn, H), col=col * .72, city=city * .7, edge=edge, rnd=rn, lump=lump, ch=ch)
                    for lo, hi in ((.74, .83), (.83, .92), (.92, None)): add(e, w(np.full((N, N), lo), np.minimum(hn, H) if hi is None else np.full((N, N), hi)), col=lin("3a2620"), inner=1. if hi else .8, rnd=r.random((N, N)), lump=np.clip(.5 * noise3(c * (lo + .1), 9, 77), -.6, .6), ch=ch)
                add(full, np.stack([q * .74 for q in quad[::-1]], 2), col=lin("3a1a10"), inner=1., rnd=rn, lump=lump, ch=ch)
        s.P = np.concatenate(Ps).astype(np.float32); s.A = {k: np.concatenate(v) for k, v in A.items()}
        s.m, s.u = planet_material(name); s.ch = s.A.pop("ch").astype(int); s.seeds = seeds; s.o = quads(name, s.P, s.m, **s.A); s.o.visible_shadow = False; s.moved = False
        a = r.normal(size=(chunks, 3)); s.axis = a / np.linalg.norm(a, axis=1)[:, None]; s.rr = r.random((chunks, 3))
        # soft air glow behind the disc
        hm, n = mat(name + "halo"); tc = n.n.new("ShaderNodeTexCoord").outputs["Object"]; d = n.vec("LENGTH", tc); s.halo_k = n.value(1.); s.halo_c = n.color((.25, .5, 1))
        g = n.math("POWER", n.math("SUBTRACT", 1, n.smooth(d, .90, 1.22)), 2.2); ad = n.n.new("ShaderNodeAddShader"); n.l.new(n.n.new("ShaderNodeBsdfTransparent").outputs[0], ad.inputs[0]); n.l.new(n.emit(s.halo_c, n.math("MULTIPLY", g, s.halo_k)), ad.inputs[1]); n.out(ad.outputs[0])
        hm.surface_render_method = "BLENDED"; s.halo = quads(name + "halo", np.array([[(-1.3, 0, -1.3), (1.3, 0, -1.3), (1.3, 0, 1.3), (-1.3, 0, 1.3)]]), hm); s.halo.visible_shadow = False
    def rest(s):
        if s.moved: move(s.o, s.P); s.moved = False
    def shatter(s, off, ang):
        """off (chunks,3) shift and ang (chunks,) spin of every piece, in planet units"""
        c = s.seeds * .87; k = s.axis[s.ch][:, None]; a = ang[s.ch][:, None, None]; p = s.P - c[s.ch][:, None]
        p = p * np.cos(a) + np.cross(np.broadcast_to(k, p.shape), p) * np.sin(a) + k * (p * k).sum(-1, keepdims=True) * (1 - np.cos(a))
        move(s.o, p + (c + off)[s.ch][:, None]); s.moved = True

# ---------------------------------------------------------------- lettering
GLYPH = json.load(open(ROOT + "/data/glyphs.json")); CREAM, CORAL, ICE, ROSE = "fff0cf", "ff6a3a", "7fd0ff", "ff5d7d"
class Card:
    """lines: list of rows; row = (size, [(word, time, colour), ...]). Pixels fly in and lock on the word's time; the card scatters at t_out."""
    def __init__(s, host, t_out, rows, width=.72, y=0., gap=5, seed=0, curve=True, fly=1.):
        r = np.random.default_rng(seed + 5); s.host, s.t_out, s.curve = host, t_out, curve; X, Z, S, TI, C = [], [], [], [], []; wmax = 0; z = 0; L = []
        for size, words in rows:
            x = 0; row = []
            for wi, (w, t, col) in enumerate(words):
                clock.same_word(w, t)
                if wi: x += 6
                x0 = x; pts = []
                for ch in w:
                    g = GLYPH[ch]
                    pts += [(x + c, len(g) - i, q) for i, l in enumerate(g) for c, q in enumerate(l) if q == "#"]; x += len(g[0]) + 2
                row += [(a, b, t, col, (a - x0) / max(1, x - x0)) for a, b, _ in pts]
            x -= 2; L.append((size, x, row)); wmax = max(wmax, x * size)
        tot = sum(15 * q[0] for q in L) + gap * (len(L) - 1); top = tot / 2
        for size, x, row in L:
            for a, b, t, col, fr in row:
                X.append((a + .5 - x / 2) * size); Z.append(top - (15 - b) * size); S.append(size); TI.append(t - .15 + .13 * fr); C.append(lin(col))
            top -= 15 * size + gap
        s.k = width / wmax * 2 if width else 1; k = s.k
        s.x, s.z, s.s, s.t0, s.c = np.array(X) * k, np.array(Z) * k + y, np.array(S) * k, np.array(TI), np.array(C); n = len(X); s.first = s.t0.min()
        s.rnd = r.random((n, 4)); s.dirn = r.normal(size=(n, 3)) * fly; s.cu = Cubes("card", n); s.bk = Cubes("cardback", n)
        fc = np.repeat(s.c, 6, 0); front = np.tile(np.arange(6) == 3, n); fc[~front] *= np.array([.42, .27, .16]); recolor(s.cu.o, "col", fc); recolor(s.cu.o, "em", np.where(front, 1.05, .8)); s.front = front
        recolor(s.bk.o, "col", np.tile([.006, .004, .012], (n * 6, 1)))
    def update(s, t, beat=0.):
        on = s.first - .3 < t < s.t_out + .55
        for c in (s.cu, s.bk): c.o.hide_render = not on
        if not on: return
        p = np.clip((t - s.t0 + .10) / .24, 0, 1); e = 1 - (1 - p) ** 3; q = np.clip((t - s.t_out - .15 * s.rnd[:, 0]) / .4, 0, 1)
        off = s.dirn * ((1 - e) * .16)[:, None] + (s.dirn * .30 + np.array([.35, -.25, .3])) * (q ** 1.6)[:, None]; off[:, 1] = -abs(off[:, 1])
        x, z = s.x + off[:, 0], s.z + off[:, 2]; y = -np.sqrt(np.clip(1.06 ** 2 - x * x - z * z, .05, 9)) if s.curve else np.zeros(len(x)); y = y + off[:, 1]
        k = np.clip(p * 2.2, 0, 1) * (1 - q) * (1 + .10 * np.sin(p * math.pi)); sz = s.s * k
        s.cu.set(np.stack([x, y, z], 1), np.stack([sz * .99, sz * 1.5 + 0 * sz, sz * .99], 1), spin=(1 - e) * 5 * s.rnd[:, 1] + q * 6 * s.rnd[:, 2])
        steep = np.maximum(1, 1.3 * np.sqrt(x * x + z * z) / np.maximum(.2, abs(y))) if s.curve else 1   # keeps the outline behind the letters near the planet edge
        s.bk.set(np.stack([x, y + s.s * .95 * steep, z - s.s * .12], 1), np.stack([sz * 2.3, sz * .3, sz * 2.3], 1) * (p >= 1)[:, None] * (q == 0)[:, None])
        recolor(s.cu.o, "em", np.where(s.front, 1.02 + .22 * beat + np.repeat((1 - np.clip((t - s.t0 - .12) / .3, 0, 1)) * (p > .6), 6) * .9, .8))
    def place(s, m): s.cu.o.matrix_world = m; s.bk.o.matrix_world = m

# ---------------------------------------------------------------- characters: boxes painted pixel by pixel, 16 px = 1 block
def mottle(hx, amt=.085):
    """one painted pixel: brightness jumps in four steps, like a 16 x 16 block texture"""
    k = 1 + amt * (rng.integers(-2, 2) + .5) / 1.5; return np.clip(rgb(hx) * k + amt * .10 * (k - 1), 0, 1)
class PixBox:
    """boxes (size and centre in blocks) painted on the same 1/16-block grid as the world"""
    def __init__(s): s.P, s.C, s.E = [], [], []
    def add(s, size, c, paint, em=.04, amt=.10):
        for f in range(6):
            q = CUBE[f] * np.array(size) + np.array(c); a, b = (1, 2) if f < 2 else (0, 2) if f < 4 else (0, 1); w, h = max(1, round(size[a] * 16)), max(1, round(size[b] * 16))
            for u in range(w):
                for v in range(h):
                    s.P.append([q[0] + (q[1] - q[0]) * x + (q[3] - q[0]) * y for x, y in ((u / w, v / h), ((u + 1) / w, v / h), ((u + 1) / w, (v + 1) / h), (u / w, (v + 1) / h))])
                    r = paint(f, u, h - 1 - v, w, h) if callable(paint) else paint; s.C.append(lin(mottle(r, amt))); s.E.append(em)
    def build(s, name, off=(0, 0, 0)): o = quads(name, np.array(s.P), LIT, col=np.array(s.C), em=np.array(s.E)); o.matrix_world = T(off); return o
class Figure:
    J = dict(head=(0, 0, 24), torso=(0, 0, 12), armL=(-6, 0, 22), armR=(6, 0, 22), legL=(-2, 0, 12), legR=(2, 0, 12), tail=(2.4, -2.9, 23.1), hair=(0, 3.6, 8.3))
    def __init__(s, parts, scale=1.0):
        """parts: (joint, size px, centre px from joint, paint(face,u,v,w,h)->hex or (hex, glow)). faces +x -x +y -y(front) +z -z"""
        s.o, s.sc, s.face = {}, scale, None; B = {}
        for j, size, c, paint in parts: 
            for f in range(6):
                q = CUBE[f] * np.array(size) + np.array(c); w, h = (size[1], size[2]) if f < 2 else (size[0], size[2]) if f < 4 else (size[0], size[1]); w, h = max(1, round(w)), max(1, round(h)); g = h
                for u in range(w):
                    for v in range(h):
                        P = [q[0] + (q[1] - q[0]) * a + (q[3] - q[0]) * b for a, b in ((u / w, v / h), ((u + 1) / w, v / h), ((u + 1) / w, (v + 1) / h), (u / w, (v + 1) / h))]
                        r = paint(f, u, h - 1 - v, w, h); hx, e = r if isinstance(r, tuple) else (r, .04)
                        B.setdefault(j, []).append((P, lin(mottle(hx, .05 if j == "head" and f == 3 else .11)), e))
        for j, L in B.items(): s.o[j] = quads(j, np.array([l[0] for l in L]) / 16, LIT, col=np.array([l[1] for l in L]), em=np.array([l[2] for l in L]))
        s.base = {j: (np.array([l[1] for l in L]), np.array([l[2] for l in L])) for j, L in B.items()}
    def pose(s, base, show=True, **rot):
        """rot: joint=(x, y, z) angles; lean / bob move the whole body. Modelled facing -y."""
        root = base @ SC(s.sc) @ T((0, 0, rot.pop("bob", 0) / 16)); hips = T((0, 0, 12 / 16)) @ RX(rot.pop("lean", 0)) @ T((0, 0, -12 / 16))
        for j, o in s.o.items():
            o.hide_render = not show; a = rot.get(j, (0, 0, 0)); m = root if j.startswith("leg") else root @ hips
            if j == "hair": h = rot.get("head", (0, 0, 0)); m = m @ T(V(s.J["head"]) / 16) @ RZ(h[2]) @ RY(h[1]) @ RX(h[0])
            o.matrix_world = m @ T(V(s.J[j]) / 16) @ RZ(a[2]) @ RY(a[1]) @ RX(a[0])
    def joint(s, j): return s.o[j].matrix_world
