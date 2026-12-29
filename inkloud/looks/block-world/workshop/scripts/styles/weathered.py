"""An old, used world: paint chipped off block edges, grime rising from the ground, rain streaks, moss, stained planets.
Everything is worked out in the shaders on the same 1/16 grid as the painted pixels, so no baking and no new pixel size."""
DESC = "worn and grimy: chipped edges, ground dirt, rain streaks, moss, stained planets"
SOURCE = "idea: https://github.com/egenbearo1986/patinel-shader (GPL-3.0, the idea of edge wear and grime only); written from scratch"

GRIME, MUD, MOSS, BARE, RUST = (.030, .017, .008), (.075, .045, .022), (.055, .085, .018), (.46, .37, .25), (.20, .060, .012)   # linear rgb


def tools(ctx, n):
    tc = n.n.new("ShaderNodeTexCoord"); p, nor = tc.outputs["Object"], tc.outputs["Normal"]
    # one value per painted pixel: step a hair inside the face first, so the pixel is never decided on a boundary
    q = n.vec("SNAP", n.vec("SUBTRACT", p, n.vec("SCALE", nor, scale=.02)), (1 / 16,) * 3)

    def noise(v, scale):
        t = n.n.new("ShaderNodeTexNoise"); n.put(t.inputs["Vector"], v); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = 2.; return t.outputs[0]

    def white(shift):
        t = n.n.new("ShaderNodeTexWhiteNoise"); n.put(t.inputs["Vector"], n.vec("ADD", q, (shift, shift * 2, shift * 3))); return t.outputs["Value"]
    return p, nor, q, noise, white


def world(ctx):
    def fn(n, src):
        p, nor, q, noise, white = tools(ctx, n)
        sn = n.n.new("ShaderNodeSeparateXYZ"); n.put(sn.inputs[0], nor); up = n.smooth(sn.outputs[2], .5, .9); side = n.math("SUBTRACT", 1., n.math("ABSOLUTE", sn.outputs[2]), clamp=True)
        sq = n.n.new("ShaderNodeSeparateXYZ"); n.put(sq.inputs[0], q)
        keep = n.math("SUBTRACT", 1., n.math("MULTIPLY", n.attr("em"), 2., clamp=True))   # windows and lamps stay clean
        mul = lambda a, b: n.math("MULTIPLY", a, b)
        # rain streaks: noise pulled long downwards
        streak = mul(mul(side, n.smooth(noise(n.vec("MULTIPLY", q, (4.5, 4.5, .45)), 1.), .50, .68)), .55)
        c = n.mix(mul(streak, keep), src, n.color(GRIME))
        # rust bleeding in a few big patches
        c = n.mix(mul(mul(side, n.smooth(noise(q, .55), .60, .70)), mul(white(3.1), .7)), c, n.color(RUST))
        # grime climbing from the ground, ragged at the top
        low = n.smooth(n.math("ADD", sq.outputs[2], mul(n.math("SUBTRACT", noise(q, 1.3), .5), 2.4)), 1.7, .1)
        c = n.mix(mul(mul(low, keep), n.math("ADD", .35, mul(side, .4))), c, n.color(MUD))
        # moss and dirt lying on open tops
        c = n.mix(mul(mul(up, n.smooth(noise(q, .42), .52, .64)), n.math("ADD", .25, mul(white(5.7), .55))), c, n.color(MOSS))
        # chips: whole pixels knocked out along the block edges, showing the pale stuff under the paint
        d = n.vec("ABSOLUTE", n.vec("SUBTRACT", n.vec("FRACTION", n.vec("ADD", q, (.5 + 1 / 32, .5 + 1 / 32, 1 / 32))), (.5, .5, .5)))
        sd = n.n.new("ShaderNodeSeparateXYZ"); n.put(sd.inputs[0], n.vec("MULTIPLY", d, n.vec("SUBTRACT", (1, 1, 1), n.vec("ABSOLUTE", nor))))
        edge = n.smooth(n.math("MAXIMUM", sd.outputs[0], n.math("MAXIMUM", sd.outputs[1], sd.outputs[2])), .32, .47)
        where = mul(edge, n.smooth(noise(q, .9), .42, .60))
        chip = n.math("GREATER_THAN", n.math("ADD", white(0.), mul(where, .75)), 1.02)
        return n.mix(mul(mul(chip, keep), .8), c, n.color(BARE))
    ctx.filter_colour(ctx.BLOCK, fn)


def props(ctx, m, amount):
    """characters, crate and lanterns: blotches and specks fixed to each part"""
    def fn(n, src):
        p, nor, q, noise, white = tools(ctx, n)
        c = n.mix(n.math("MULTIPLY", n.smooth(noise(q, 3.2), .48, .66), .6 * amount), src, n.color(MUD))
        return n.mix(n.math("MULTIPLY", n.math("GREATER_THAN", white(0.), .94), .55 * amount), c, n.color(BARE))
    ctx.filter_colour(m, fn)


def planet(ctx, m):
    """old stains from the planet's own per-face numbers, so they ride with the pieces when it breaks"""
    def fn(n, src):
        dark = n.math("ADD", n.math("MULTIPLY", n.smooth(n.attr("lump"), .05, -.4), .26), n.math("MULTIPLY", n.math("GREATER_THAN", n.attr("rnd"), .86), .14))
        return n.vec("MULTIPLY", n.vec("SCALE", src, scale=n.math("SUBTRACT", 1., dark)), (1.03, .97, .88))
    ctx.filter_colour(m, fn)


def scene(ctx):
    heads = ctx.LIT.copy(); heads.name = "heads_worn"
    for f in ctx.figs.values(): f.o["head"].data.materials[0] = heads   # faces stay nearly clean, or expressions get lost
    props(ctx, ctx.LIT, 1.); props(ctx, heads, .25)
    world(ctx)
    for P in ctx.planets: planet(ctx, P.m)
    for m, rough in ((ctx.LIT, .95),):
        ctx.principled(m).inputs["Roughness"].default_value = rough
