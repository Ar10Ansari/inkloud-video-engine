"""Hand-drawn storybook: flat two-tone colour, hard sun shadows, one width of brown ink line, painted patches and drifting cloud shadows.
Patches and cloud shadows are painted on the blocks in world space, so they stay put as the camera moves.
Approximation: the ink lines come from the depth pass and from colour steps, not from the mesh, so two faces of the same
brightness at the same distance get no line."""
import numpy as np

DESC = "storybook page: two flat tones, hard shadows, brown ink lines, painted patches and cloud shadows"
SOURCE = "https://github.com/AZ0318/blender-toon-kit (MIT), idea only; code written from scratch"
OFF = ("gi", "relief", "focus", "rays", "halo", "grain")
_drift = []

def flatten_atlas(ctx, keep):
    """pull every 16 x 16 tile towards its own mean colour; windows and lamps keep more of their drawing"""
    im = ctx.ATLAS; a = np.empty(128 * 128 * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(128, 128, 4)
    for i, name in enumerate(ctx.NAMES):
        r, c = divmod(i, 8); q = a[r * 16:r * 16 + 16, c * 16:c * 16 + 16, :3]; k = .8 if name in ("win", "lamp") else keep
        mean = q.mean((0, 1)); q[:] = mean + (q - mean) * k
    im.pixels.foreach_set(a.ravel()); im.update(); im.pack()

def scene(ctx):
    flatten_atlas(ctx, .42)
    ctx.sun.data.angle = 0.
    _drift.clear()
    def paint(n, src):
        pos = n.n.new("ShaderNodeNewGeometry").outputs["Position"]
        def cloud_of(v, scale, detail):
            t = n.n.new("ShaderNodeTexNoise"); n.put(t.inputs["Vector"], v); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = detail; return t.outputs[0]
        # soft warm and cool patches, as if dabbed on
        patch = n.smooth(cloud_of(pos, .55, 2.), .42, .58)
        c = n.vec("MULTIPLY", src, n.mix(patch, (.88, .93, 1.04), (1.12, 1.04, .90)))
        # cloud shadows that drift with story time
        off = n.n.new("ShaderNodeCombineXYZ"); _drift.append(off)
        shade = n.smooth(cloud_of(n.vec("ADD", pos, off.outputs[0]), .06, 1.), .52, .58)
        return n.vec("MULTIPLY", c, n.mix(shade, (1, 1, 1), (.62, .66, .86)))
    ctx.filter_colour(ctx.BLOCK, paint)

def frame(ctx, t):
    for off in _drift: off.inputs[0].default_value, off.inputs[1].default_value = t * 1.1, t * .35
    ctx.sun.data.energy *= 1.35   # the film sets these again every frame
    ctx.fill.data.energy *= .7

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def ink(rgb, depth, far, s):
    """0..1 where a line goes. Depth: a flat face has a straight 1/distance across the screen, a step in distance does not"""
    from scipy.ndimage import gaussian_filter, minimum_filter
    w = max(1, int(round(1.6 * s))); H, W = rgb.shape[:2]
    soft = gaussian_filter(lum(rgb), 1.1 * s); gy, gx = np.gradient(soft)
    line = np.clip((np.hypot(gx, gy) * s - .045) * 16, 0, 1) * .75
    if depth is not None:
        d = np.maximum(depth * far, .3); inv = 1. / d; p = np.pad(inv, w, mode="edge")
        bend = np.abs(p[w:-w, :-2 * w] + p[w:-w, 2 * w:] - 2 * inv) + np.abs(p[:-2 * w, w:-w] + p[2 * w:, w:-w] - 2 * inv)
        near = minimum_filter(d, 2 * w + 1)
        edge = np.clip((bend * d - .05) * 9, 0, 1) * np.clip((95 - near) / 45, 0, 1)   # far hills stay quiet
        line = np.maximum(line, edge)
    return gaussian_filter(line.astype(np.float32), .6 * s)

def post(rgb, depth, meta, frame_index):
    import style
    from scipy.ndimage import median_filter, gaussian_filter
    H, W = rgb.shape[:2]; s = W / 1080
    k = max(3, int(round(5 * s)) | 1)
    flat = median_filter(rgb, size=(k, k, 1))
    l = lum(flat); broad = gaussian_filter(l, 2.5 * s)
    lit = np.clip((broad - .34) / .08, 0, 1); lit = lit * lit * (3 - 2 * lit)
    tone = (broad * .5 + .10) * (1 - lit) + (broad * .45 + .42) * lit   # two bands, each squeezed towards one value
    a = flat * np.clip(tone / np.maximum(broad, .04), .6, 1.9)[..., None]
    a = a * (1 - lit[..., None] * (1 - np.array((1.04, 1.0, .93), np.float32)))
    y, x = np.mgrid[:H, :W]; cell = max(1, int(round(3 * s)))
    paper = gaussian_filter(style.noise(51, x // cell, y // cell), .8)
    a = np.clip(a, 0, 1) * np.array((1.0, .975, .915), np.float32) + np.array((.018, .012, .0), np.float32)
    a = a * (1 + .09 * (paper - .5))[..., None]
    line = ink(rgb, depth, meta.get("far", 118.), s)[..., None]
    a = a * (1 - .9 * line) + np.array((.17, .10, .08), np.float32) * .9 * line
    return np.clip(a, 0, 1).astype(np.float32)
