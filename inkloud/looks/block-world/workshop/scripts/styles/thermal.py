"""A heat camera. Materials are replaced by a grey "temperature" (people and the heart hot, lamps and windows warm,
ground, trees, clouds and sky cold) and post() colours that grey blue -> violet -> red -> yellow. Own code and ramp.
An approximation: temperatures are assigned by material and brightness, not simulated, and are read back from the
finished picture, so the depth of field stays off."""
import numpy as np

DESC = "heat camera: hot people and lamps against a cold blue world"
SOURCE = "idea: https://github.com/exeldro/obs-shaderfilter thermal filter (GPL-2.0); no code or gradient copied"
OFF = ("gi", "relief", "rim", "halo", "focus", "rays", "glow", "curve", "tint", "vignette", "flash", "grain")
TEXT = 0.          # lyrics are redone below: white on black

STOPS = (0., .13, .27, .42, .56, .70, .84, 1.)
RAMP = np.array(((6, 6, 30), (24, 24, 112), (36, 82, 176), (116, 40, 160), (204, 36, 88), (244, 102, 22), (255, 204, 36), (255, 250, 206)), np.float32) / 255
LUMA = np.array((.2126, .7152, .0722), np.float32)

def _lum(n, colour): return n.vec("DOT_PRODUCT", colour, (.2126, .7152, .0722))
def _sum(n, *terms):
    out = terms[0]
    for q in terms[1:]: out = n.math("ADD", out, q)
    return out
def _emit(n, heat):
    """emission that comes out of grade.py as the grey `heat` (0..1): sRGB to linear, then the Neutral curve's toe undone"""
    want = n.math("POWER", n.math("MINIMUM", n.math("MAXIMUM", heat, 0.), 1.), 2.2)
    toe = n.math("MULTIPLY", n.math("SQRT", n.math("MINIMUM", want, .04)), .4)
    return n.math("ADD", toe, n.math("MAXIMUM", n.math("SUBTRACT", want, .04), 0.))
def _show(n, m, heat):
    """the material glows with its temperature; heat is given as the grey seen on screen, 0..1"""
    out = next(q for q in m.node_tree.nodes if q.type == "OUTPUT_MATERIAL")
    n.l.new(n.emit(n.vec("SCALE", (1., 1., 1.), scale=_emit(n, heat))), out.inputs["Surface"])

def _body(ctx, name, base, gain):
    """a lit-style box material (colour attributes) at a given temperature"""
    m, n = ctx.vx.mat(name); n.out(n.emit((0, 0, 0)))
    facing = n.math("ABSOLUTE", n.vec("DOT_PRODUCT", n.n.new("ShaderNodeNewGeometry").outputs["True Normal"], n.n.new("ShaderNodeNewGeometry").outputs["Incoming"]))
    _show(n, m, _sum(n, base, n.math("MULTIPLY", _lum(n, n.attr("col", "Vector")), gain), n.math("MULTIPLY", facing, .08)))
    return m

def scene(ctx):
    # the set: cold, the ground a little warmer than walls, lit windows and lamps warm
    n = ctx.nodes(ctx.BLOCK); tx = n.n.new("ShaderNodeTexImage"); tx.image = ctx.ATLAS; tx.interpolation = "Closest"
    geo = n.n.new("ShaderNodeSeparateXYZ"); n.l.new(n.n.new("ShaderNodeNewGeometry").outputs["True Normal"], geo.inputs[0])
    cold = _sum(n, .07, n.math("MULTIPLY", _lum(n, tx.outputs[0]), .22), n.math("MULTIPLY", geo.outputs["Z"], .06), n.math("MULTIPLY", n.math("ABSOLUTE", geo.outputs["X"]), .04))
    cold = n.math("MULTIPLY", cold, n.math("ADD", .4, n.math("MULTIPLY", n.attr("ao"), .6)))
    _show(n, ctx.BLOCK, _sum(n, cold, n.math("MULTIPLY", n.math("MINIMUM", n.attr("em"), 1.6), .34)))
    # flowers, petals, crate, lantern posts: cool, except what gives light
    n = ctx.nodes(ctx.LIT)
    _show(n, ctx.LIT, _sum(n, .12, n.math("MULTIPLY", _lum(n, n.attr("col", "Vector")), .18), n.math("MULTIPLY", n.smooth(n.attr("em"), .2, 1.2), .55)))
    skin = _body(ctx, "thermal_body", .62, .22)
    for fig in ctx.figs.values():
        for o in fig.o.values(): o.data.materials[0] = skin
    ctx.heart.o.data.materials[0] = _body(ctx, "thermal_heart", .84, .2)
    air = _body(ctx, "thermal_cloud", .14, .1)
    for seg in ("V", "G"):
        for o in ctx.sets[seg]:
            if o.name in ("cv", "cg"): o.data.materials[0] = air
    # the Earths: cool globes, their lava left hot
    def globe(n, colour):
        red = n.math("MAXIMUM", n.math("SUBTRACT", n.vec("DOT_PRODUCT", colour, (1., -1., 0.)), .2), 0.)   # lava is far redder than any land or sea
        heat = _sum(n, .10, n.math("MULTIPLY", _lum(n, colour), .35), n.math("MULTIPLY", red, .8))
        return n.vec("SCALE", (1., 1., 1.), scale=_emit(n, heat))
    for P in ctx.planets: ctx.filter_colour(P.m, globe)

def frame(ctx, t):
    ctx.set_sky((.008,) * 3, (.005,) * 3, (.003,) * 3, 0., 1.)

def post(rgb, depth, meta, frame_index):
    heat = np.clip((rgb @ LUMA - .02) / .90, 0, 1)
    out = np.stack([np.interp(heat, STOPS, RAMP[:, i]) for i in range(3)], -1).astype(np.float32)
    t = meta.get("text")
    if t is not None:
        on = np.clip(t, 0, 1); letter = (on > .5) & (rgb.max(-1) > .85)   # higher than hot scenery beside the letters
        out = out * (1 - .85 * on * ~letter)[..., None]
        out = np.where(letter[..., None], np.float32(1.), out)
    return out.astype(np.float32)
