"""A mid-90s console: corners that snap and wobble, a small picture blown up, 15-bit colour with dither, close fog,
stepped animation. Own code. Approximations: textures do not swim (no affine mapping), and corners snap to a grid of
view directions from the lens, not to true screen pixels."""
import numpy as np

DESC = "32-bit console: wobbling corners, big pixels, 15-bit dithered colour, close fog"
SOURCE = "idea: https://github.com/MenacingMecha/godot-psx-style-demo (MIT); no code copied"
OFF = ("gi", "relief", "focus", "rays", "glow", "halo", "vignette", "grain")
TWOS = 2
STEP = .0045       # size of one snapping step, as a slope seen from the lens (about two big pixels)
FOG = dict(V=72., G=66., S=120.)
BAYER = (np.array(((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)), np.float32) + .5) / 16

def scene(ctx):
    ctx.render.use_motion_blur = False
    for m in (ctx.BLOCK, ctx.LIT):
        n = ctx.nodes(m)
        eye = n.n.new("ShaderNodeCombineXYZ"); eye.name = "ps1eye"
        d = n.vec("SUBTRACT", n.n.new("ShaderNodeNewGeometry").outputs["Position"], eye.outputs[0])
        r = n.math("MAXIMUM", n.vec("LENGTH", d), .5)
        u = n.vec("SCALE", d, scale=n.math("DIVIDE", 1., r))
        snapped = n.vec("SNAP", n.vec("ADD", u, (STEP / 2,) * 3), (STEP,) * 3)
        off = n.vec("SCALE", n.vec("SUBTRACT", snapped, u), scale=r)
        vd = n.n.new("ShaderNodeVectorDisplacement"); vd.space = "WORLD"
        vd.inputs["Midlevel"].default_value = 0.; vd.inputs["Scale"].default_value = 1.
        n.l.new(off, vd.inputs["Vector"])
        out = next(q for q in m.node_tree.nodes if q.type == "OUTPUT_MATERIAL")
        n.l.new(vd.outputs["Displacement"], out.inputs["Displacement"])
        m.displacement_method = "DISPLACEMENT"; m.max_vertex_displacement = .5

def frame(ctx, t):
    at = ctx.cam.matrix_world.translation
    for m in (ctx.BLOCK, ctx.LIT):
        eye = m.node_tree.nodes["ps1eye"]
        for i in range(3): eye.inputs[i].default_value = at[i]
    ctx.fog_distance.default_value = FOG[ctx.seg]

def post(rgb, depth, meta, frame_index):
    H, W = rgb.shape[:2]; c = max(2, int(round(W / 270.)))
    p = np.pad(rgb, ((0, -H % c), (0, -W % c), (0, 0)), mode="edge"); h, w = p.shape[0] // c, p.shape[1] // c
    small = p.reshape(h, c, w, c, 3).mean((1, 3))
    l = small.mean(-1, keepdims=True); small = l + (small - l) * 1.12
    d = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    small = np.clip(np.floor(np.clip(small, 0, 1) * 31 + d) / 31, 0, 1)
    return np.repeat(np.repeat(small, c, 0), c, 1)[:H, :W].astype(np.float32)
