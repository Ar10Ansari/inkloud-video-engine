"""Hologram. In Blender the block material gets glowing lines along the real edges of the blocks (a true wireframe
that follows the camera). post() turns the picture into a see-through blue projection: outlines from the depth,
scanlines, a gentle flicker, glow and a small line jitter on strong beats. An approximation: surfaces are tinted and
thinned on screen, you cannot really see what is behind them, and characters get outlines but no wire grid."""
import numpy as np
import style

DESC = "the block world as a flickering blue projection with wireframe block edges and scanlines"
SOURCE = "https://github.com/jackhumbert/hologram-effect (MIT; idea only, written from scratch)"
OFF = ("vignette", "tint")
TEXT = 1.0

def scene(ctx):
    m = ctx.BLOCK; n = ctx.nodes(m); p = ctx.principled(m)
    pos = n.n.new("ShaderNodeNewGeometry").outputs["Position"]
    sep = n.n.new("ShaderNodeSeparateXYZ"); n.l.new(pos, sep.inputs[0])
    dist = n.n.new("ShaderNodeCameraData").outputs["View Distance"]
    width = n.math("ADD", .022, n.math("MULTIPLY", dist, .0011))          # wider far away, so lines do not sparkle
    hits = []
    for i in range(3):
        a = n.math("ABSOLUTE", n.math("SUBTRACT", n.math("FRACT", sep.outputs[i]), .5))
        # blocks are centred on whole x and y (edges at halves) and stand on whole z
        hits.append(n.math("LESS_THAN", a, width) if i < 2 else n.math("GREATER_THAN", a, n.math("SUBTRACT", .5, width)))
    line = n.math("GREATER_THAN", n.math("ADD", n.math("ADD", hits[0], hits[1]), hits[2]), 1.5)
    line = n.math("MULTIPLY", line, n.math("SUBTRACT", 1, n.smooth(dist, 14., 75.)))
    ec, es = p.inputs["Emission Color"], p.inputs["Emission Strength"]
    colour = ec.links[0].from_socket if ec.is_linked else n.color(tuple(ec.default_value)[:3])
    strength = es.links[0].from_socket if es.is_linked else n.value(es.default_value)
    n.l.new(n.mix(line, colour, n.color((.05, .65, 1.0))), ec)
    n.l.new(n.math("ADD", strength, n.math("MULTIPLY", line, .9)), es)

def post(rgb, depth, meta, frame_index):
    from scipy.ndimage import gaussian_filter, maximum_filter
    H, W = rgb.shape[:2]; song = float(meta["song"])
    lum = (rgb @ np.array((.3, .59, .11), np.float32)).astype(np.float32)
    px = max(1, int(round(W / 720)))
    gl = np.maximum(np.abs(lum - np.roll(lum, px, 0)), np.abs(lum - np.roll(lum, px, 1)))
    edge = np.clip((gl - .06) * 4, 0, 1) * .6
    solid = np.ones((H, W), np.float32)
    if depth is not None:
        d = depth * meta["far"]
        gd = np.maximum(np.abs(d - np.roll(d, px, 0)), np.abs(d - np.roll(d, px, 1))) / (d + 1.)
        edge = np.maximum(edge, np.clip((gd - .025) * 12, 0, 1))
        solid = (depth < .995).astype(np.float32)
    edge[:px] = 0; edge[:, :px] = 0
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    # the body of the projection: thin over solid things, dim over sky
    body = np.clip(lum, 0, 1) ** 1.1
    cyan = np.array((.12, .72, 1.0), np.float32); white = np.array((.75, .97, 1.0), np.float32)
    dots = .80 + .20 * (((xx // (3 * px)).astype(int) + (yy // (3 * px)).astype(int)) % 2)
    out = (body * (.45 + .35 * solid) * np.where(solid > 0, dots, 1.))[..., None] * cyan
    out += (np.clip(lum - .6, 0, 1) * 1.1)[..., None] * white + rgb * .10
    out += (edge * .75)[..., None].astype(np.float32) * white
    out += np.array((.004, .016, .040), np.float32) * (1 - .5 * yy / H)[..., None]
    out += gaussian_filter((edge + np.clip(lum - .55, 0, 1)).astype(np.float32), W * .006)[..., None] * cyan * .55
    text = maximum_filter(meta["text"], size=max(3, int(W * .012)))
    # scanlines rolling slowly down, and a soft bright band
    period = max(3.0, W / 270)
    scan = .80 + .20 * np.cos(2 * np.pi * (yy - song * period * 6) / period)
    band = 1 + .12 * np.exp(-(((yy / H - (song * .23) % 1.3 + .15) / .05) ** 2))
    flick = 1 + .07 * (float(style.noise(201, int(song * 12))) - .5)
    out *= (scan * band * flick)[..., None].astype(np.float32)
    # a few thin rows slip sideways on a strong beat, never where there are lyrics
    push = max(0.0, float(meta["beat"]) - .55) + float(meta["drop"])
    if push > .05:
        tick = int(np.floor(meta["phase"])); tall = max(4, H // 90)
        row = np.arange(H) // tall
        shift = ((style.noise(202, row, tick) - .5) * W * .05 * min(1.0, push)).astype(int)
        shift[style.noise(203, row, tick) > .12] = 0
        shift[text.max(1) > .05] = 0
        for y in np.nonzero(shift)[0]: out[y] = np.roll(out[y], shift[y], 0)
    dim = np.clip(gaussian_filter(text.astype(np.float32), W * .008), 0, 1)
    out *= (1 - .6 * dim)[..., None]
    return np.clip(out, 0, 1).astype(np.float32)
