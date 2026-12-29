"""The style switch. STYLE=<name> loads scripts/styles/<name>.py; unset or STYLE=classic is the film as written, and nothing here runs.
    STYLE=noir bash scripts/test.sh clip 0 90          python scripts/style.py          (checks $STYLE, lists what there is)

A STYLE FILE must import without bpy, scipy or PIL at the top (import them inside the function that needs them: Blender has no scipy)
and, for grade.py, keep post() at module level.
    DESC    = "one line"                                   required
    SOURCE  = "URL and licence of the idea"                required. Write the code yourself; copy none
    OFF     = ("rays", "vignette")      parts to switch off. LOOK parts: gi relief rim halo focus rays wind face spring
                                        finish parts: glow curve (contrast, colour) tint vignette flash grain
    TWOS    = 2                         characters, crate and heart move every 2nd frame (3 = every 3rd); camera stays smooth
    TEXT    = 1.0                       after post(), how much of the clean picture goes back over the lyrics. 0 = none
    def variant(): -> "" or a short name, for a style with a second choice (PAINT, PRINT). It is added to the graded folder and
                                        the mp4 name; rendered frames are shared between variants

HOOKS, all optional. Times are STORY time, the time film.py is written in.
    scene(ctx)            once, after the scene is built and before the bake: materials, textures, new objects, render settings
    frame(ctx, t)         every frame, after the film's own colour, light and particles; also before the bake, so bounce
                          light takes the style's colours. Do NOT move camera or characters here (motion blur would undo it)
    camera(ctx, t, seg, C) -> C    the camera matrix; planets and lyrics follow whatever comes back
    pose(ctx, t, seg)     after the film's transforms: move characters, sun, new objects (ctx.key() them for motion blur)
    post(rgb, depth, meta, frame_index) -> rgb     in grade.py. rgb: float32 (H,W,3) 0..1, display space, the finished picture
                          before flash, fade-out and grain. depth: float32 (H,W) 0..1 (times meta["far"] = blocks; 1 = sky only:
                          planets have a real distance, find them with style.planet_mask), None for png input. Same shape must come back.

EVERY hook must depend only on its arguments: frames are rendered in two halves and graded in parallel, in any order.
Set what you change on every call; never add up from the frame before. Noise: ctx.rng / meta["rng"] / style.noise.

meta: the frame's note (t light focus blur rays far size R ball view place) plus
    song (s), f, fps, beat (0..1, bar starts hit harder), phase (beat number + fraction), energy (0..1, .5 = normal),
    drop (1 at a big moment, fading), since_drop (s), moments {name: story time},
    text      float32 (H,W) 0..1, 1 on visible lyrics and their outline: use it to spare them
    look_back(k=1) -> (rgb, depth) of the frame k earlier, finished but without post(); None if that frame is not there
    look_back_text(k=1) -> the lyric mask of that frame; None if it or its note is not there
    rng(*keys) -> numpy Generator, same keys same numbers
    data      whatever frame() put in ctx.note (must be JSON)

ctx (inside Blender):
    film (all of film.py's globals), vx (voxel.py), lk (look.py), scene, world, render, eevee, cam, cd, f, seg ("V" "G" "S"), fps
    materials BLOCK LIT GLOW (particles) LETTERS (lyrics only) ; ATLAS (tile image), TILES, NAMES ; planets [A, B] (.m, .u)
    filter_colour(mat, fn)   put fn(nodes, colour_socket) -> socket in front of a material's colours ; principled(mat) ; nodes(mat)
    figs {boy girl miner farmer} (.o: joint -> object), crate, heart, cards
    sets {"V" "G" "S": [objects]}, grids {"V": (grid, offset), "G": ...}
    sun rim fill hlamp (light objects), village_lamps, grove_lamps, cast (rim lights on characters), halos, lamp_glow (node value)
    set_sky(horizon, middle, zenith, stars, ambient), sky() -> (h, m, z) linear rgb ; SKYC, STAR, AMB, SKY ; fog_colour, fog_distance (node values)
    keyed, key(obj) ; note (dict, emptied each frame) ; rng(*keys)
    beat(t, k=6) phase(t) energy(t) drop(t, k=3) since_drop(t) moments

GOOD TO KNOW
    LIT paints characters, crate, lanterns, flowers, petals and tears; GLOW paints particles AND clouds; lyrics are LETTERS; planets have their own.
    set_sky() replaces the ambient the film set (it halves it when gi is on): pass ctx.AMB.default_value and ctx.STAR.default_value to keep them.
    Frames already rendered are kept: after changing a style's Blender side, patch.sh those ranges or move the style's folder away.
    A style with post() renders .exr frames, and its lyric mask is written beside each one: classic frames cannot be re-graded with a style.
"""
import ast, importlib.util, json, math, os, re, sys, zlib
import numpy as np
import clock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles")
FPS = 30
PARTS = ("gi", "relief", "rim", "halo", "focus", "rays", "wind", "face", "spring", "glow", "curve", "tint", "vignette", "flash", "grain")
DROPS = dict(CUT_G=21.0, CUT_S=27.55, HIT=31.78, BURST=34.6, RING=37.18)   # the story's big moments

def names(): return sorted(f[:-3] for f in os.listdir(DIR) if re.fullmatch(r"[a-z][a-z0-9_]*\.py", f)) if os.path.isdir(DIR) else []

def load(name=None):
    """the style asked for, or None for the classic film"""
    name = (os.environ.get("STYLE", "") if name is None else name).strip()
    if name in ("", "classic"): return None
    if name not in names(): raise SystemExit(f"STYLE={name}: no such style. Choose one of: {', '.join(['classic'] + names())}")
    check_imports(os.path.join(DIR, name + ".py"))
    spec = importlib.util.spec_from_file_location("styles_" + name, os.path.join(DIR, name + ".py")); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    return Style(name, mod)

def check_imports(path):
    """a style is loaded inside Blender too, which has no scipy or PIL, and by grade.py, which has no bpy: none may be imported at the top"""
    with open(path, encoding="utf-8") as h: todo = list(ast.parse(h.read(), path).body)
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): continue
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
        bad = sorted({m.split(".")[0] for m in mods} & {"bpy", "mathutils", "bmesh", "scipy", "PIL"})
        if bad: raise SystemExit(f"{path}: line {n.lineno} imports {', '.join(bad)} at the top; move it inside the function that uses it")
        todo += ast.iter_child_nodes(n)

def noise(seed, *i):
    """0..1 fixed to integer coordinates (arrays or numbers, broadcast together): the same everywhere, every run"""
    h = np.full((), (int(seed) * 0x9E3779B1) & 0xffffffff, np.uint32)
    with np.errstate(over="ignore"):
        for v in i:
            h = (h ^ np.asarray(v, np.int64).astype(np.uint32)) * np.uint32(0x85EBCA6B); h = (h ^ (h >> np.uint32(13))) * np.uint32(0xC2B2AE35); h = h ^ (h >> np.uint32(16))
    return (h >> np.uint32(8)).astype(np.float32) / np.float32(1 << 24)

class Music:
    """beats and drops by story time"""
    def __init__(s):
        try: s.CK, s.PU, _ = clock.load(ROOT)
        except OSError: s.CK, s.PU = clock.Clock(), None
        s.moments = {k: getattr(s.CK, "names", {}).get(k, v) for k, v in DROPS.items()}
    def beat(s, t, k=6.): return s.PU.beat(s.CK.song(t), k) if s.PU else 0.
    def phase(s, t): return s.PU.phase(s.CK.song(t)) if s.PU else s.CK.song(t) / .5
    def energy(s, t): return s.PU.energy(s.CK.song(t)) if s.PU else .5
    def since_drop(s, t): return min([t - q for q in s.moments.values() if t >= q - 1e-3] or [math.inf])
    def drop(s, t, k=3.): return math.exp(-max(0., s.since_drop(t)) * k)

def planet_mask(meta, depth, H, W):
    """bool (H,W), True on the planet. It has a real distance in the depth pass (only the sky reads 1), so it is found from the frame note"""
    d = depth * meta.get("far", 118.); R = meta.get("R", 0)
    if meta.get("place") == "S": return d > 40   # nothing but the planets is that far out in space
    if not R or "view" not in meta: return np.zeros((H, W), bool)
    P = np.array(meta["view"], np.float32); c = np.array(meta["ball"], np.float32); w = float(P[0, 2])
    u = np.linspace(P[:, 0].min(), P[:, 0].max(), W, dtype=np.float32)[None]; v = np.linspace(P[:, 1].max(), P[:, 1].min(), H, dtype=np.float32)[:, None]
    b = (u * c[0] + v * c[1] + w * c[2]) / np.sqrt(u * u + v * v + w * w); q = float(c @ c) - b * b
    return (q < (1.12 * R) ** 2) & (d > np.maximum(b - np.sqrt(np.clip(R * R - q, 0, None)) - 4, 40))   # hills in front of it are not it

def text_mask(rects, W, H, depth, far):
    """rects: [x0, y0, x1, y1, distance] in picture fractions (y down). Letters hidden behind something nearer are left out"""
    near = np.full((H, W), np.inf, np.float32); pad = .004 * W
    for x0, y0, x1, y1, d in rects:
        i0, i1, j0, j1 = max(0, int(x0 * W - pad)), min(W, int(math.ceil(x1 * W + pad))), max(0, int(y0 * H - pad)), min(H, int(math.ceil(y1 * H + pad)))
        if i1 > i0 and j1 > j0: np.minimum(near[j0:j1, i0:i1], d, out=near[j0:j1, i0:i1])
    on = np.isfinite(near)
    if depth is not None: on &= depth * far >= np.minimum(near, far * .99) - np.maximum(1.5, .04 * near)
    m = on.astype(np.float32)
    if not on.any(): return m
    from scipy.ndimage import gaussian_filter   # here: Blender's Python has no scipy
    return np.maximum(m, np.clip(gaussian_filter(m, W * .0015) * 1.6, 0, 1)).astype(np.float32)

class Style:
    def __init__(s, name, mod):
        miss = [k for k in ("DESC", "SOURCE") if not getattr(mod, k, "")]
        if miss: raise SystemExit(f"styles/{name}.py: {' and '.join(miss)} missing")
        s.name, s.mod, s.desc, s.source = name, mod, mod.DESC, mod.SOURCE
        s.off = set(getattr(mod, "OFF", ())); s.twos = int(getattr(mod, "TWOS", 1)); s.text = float(getattr(mod, "TEXT", 1.))
        if s.off - set(PARTS): raise SystemExit(f"styles/{name}.py: OFF has unknown parts {sorted(s.off - set(PARTS))}; the parts are {', '.join(PARTS)}")
        s.scene, s.frame, s.camera, s.pose, s.post = (getattr(mod, k, None) for k in ("scene", "frame", "camera", "pose", "post"))
        s._music, s._seen = None, {}
    @property
    def music(s):
        if s._music is None: s._music = Music()
        return s._music
    @property
    def variant(s):
        """'-crayon' and the like, or '' for the style's usual choice"""
        v = s.mod.variant() if hasattr(s.mod, "variant") else ""
        return "-" + v if v else ""
    def rng(s, *keys): return np.random.default_rng([zlib.crc32(s.name.encode())] + [zlib.crc32(k.encode()) if isinstance(k, str) else int(k) & 0xffffffff for k in keys])

    # ---- grade.py
    def finish(s, path, im, depth, note, t, song, f, base):
        """im: (H,W,3) 0..255 before flash. base(path) -> grade.py's own picture of any frame"""
        if note is not None and note.get("style") != s.name: raise RuntimeError(f"{path} was rendered with STYLE={note.get('style') or 'classic'}, not {s.name}: keep their folders apart")
        if not s.post: return im
        H, W = im.shape[:2]; M = s.music; rgb = np.clip(im / 255, 0, 1).astype(np.float32); clean = rgb.copy() if s.text > 0 else None
        meta = dict(note or {}); meta.pop("text", None)
        mask = text_mask((note or {}).get("text", []), W, H, depth, (note or {}).get("far", 1.))
        meta.update(t=t, song=song, f=f, fps=FPS, style=s.name, beat=M.beat(t), phase=M.phase(t), energy=M.energy(t), drop=M.drop(t), since_drop=M.since_drop(t), moments=dict(M.moments), rng=s.rng, text=mask.copy(), look_back=lambda k=1: s.earlier(path, f - k, base), look_back_text=lambda k=1: s.earlier_text(path, f - k, base), data=(note or {}).get("data", {}))
        out = np.asarray(s.post(rgb, depth, meta, f), np.float32)
        if out.shape != (H, W, 3): raise RuntimeError(f"styles/{s.name}.py: post() returned {out.shape}, the picture is {(H, W, 3)}")
        if clean is not None and s.text > 0: k = (mask * min(1., s.text))[..., None]; out = out * (1 - k) + clean * k
        return np.clip(out, 0, 1) * 255
    def earlier(s, path, f, base):
        q = os.path.join(os.path.dirname(path), f"f{f:04d}" + os.path.splitext(path)[1])
        if f < 0 or not os.path.exists(q): return None
        if q not in s._seen:
            if len(s._seen) >= 4: del s._seen[next(iter(s._seen))]
            im, z = base(q)[:2]; s._seen[q] = (np.clip(im / 255, 0, 1).astype(np.float32), z)
        im, z = s._seen[q]; return im.copy(), None if z is None else z.copy()

    def earlier_text(s, path, f, base):
        got = s.earlier(path, f, base); q = os.path.join(os.path.dirname(path), f"f{f:04d}.json")
        if got is None or not os.path.exists(q): return None
        with open(q) as h: note = json.load(h)
        H, W = got[0].shape[:2]
        return text_mask(note.get("text", []), W, H, got[1], note.get("far", 1.))

    # ---- film.py
    def attach(s, g):
        """hang the style on the built scene; g is film.py's globals"""
        c = Ctx(s, g); camera, pose, dress, lens_note = g["camera"], g["pose"], g["dress"], g["lens_note"]
        letters = c.GLOW.copy(); letters.name = "letters"; c.LETTERS = letters   # lyrics get their own glow, so particles can change without them
        for q in c.cards:
            for k in (q.cu, q.bk): k.o.data.materials[0] = letters
        def camera_(t, seg):
            C = camera(t, seg); return s.camera(c, t, seg, C) if s.camera else C
        def pose_(t, seg):
            c.seg = seg; held = []
            if s.twos > 1 and c.f is not None:
                th = g["CK"].story(c.f // s.twos * s.twos / FPS)
                if g["place_of"](th) == seg: pose(th, seg); held = [(o, o.matrix_world.copy()) for o in c.props]   # not across a cut
            pose(t, seg)
            for o, m in held: o.matrix_world = m
            if s.pose: s.pose(c, t, seg)
        def dress_(t, seg):
            c.seg = seg; c.note.clear(); dress(t, seg)
            if s.frame: s.frame(c, t)
        def lens_note_(f, t, seg):
            lens_note(f, t, seg); p = os.path.join(g["OUT"], f"f{f:04d}.json")
            with open(p) as h: m = json.load(h)
            m.update(style=s.name, place=seg, text=c.text_rects(), data=c.note)
            with open(p, "w") as h: json.dump(m, h)
        g.update(camera=camera_, pose=pose_, dress=dress_, lens_note=lens_note_)
        if s.scene: s.scene(c)
        return c

class Ctx:
    def __init__(c, style, g):
        vx, lk, r = g["vx"], g["lk"], g["r"]
        c.style, c.film, c.vx, c.lk, c.render, c.music = style, g, vx, lk, r, style.music
        c.scene, c.world, c.eevee, c.cam, c.cd, c.fps, c.f, c.seg, c.note = vx.scene, vx.world, vx.scene.eevee, g["cam"], g["cd"], FPS, None, "V", {}
        c.BLOCK, c.LIT, c.GLOW, c.LETTERS, c.ATLAS, c.TILES, c.NAMES = vx.BLOCK, vx.LIT, vx.GLOW, vx.GLOW, vx.ATLAS, vx.TILES, vx.NAMES
        c.planets, c.cards = [g["A"], g["B"]], g["CARDS"]
        c.figs = {k: g[k] for k in ("boy", "girl", "miner", "farmer")}; c.crate, c.heart = g["crate"], g["heart"]
        c.props = [o for f in c.figs.values() for o in f.o.values()] + [c.crate, c.heart.o, g["hlamp"]]
        c.sets = g["SETS"]; c.grids = dict(V=(g["vg"], g["V0"]), G=(g["gg"], g["G0"]))
        c.sun, c.rim, c.fill, c.hlamp = g["sun"], g["rim"], g["fill"], g["hlamp"]
        c.village_lamps, c.grove_lamps, c.cast, c.halos = [l for l, _ in g["VL"]], [l for l, _ in g["GL"]], g["CASTL"], g["AIR"]
        c.lamp_glow, c.set_sky, c.SKYC, c.STAR, c.AMB, c.SKY = vx.LAMPK, vx.set_sky, vx.SKYC, vx.STAR, vx.AMB, vx.SKY
        c.fog_colour, c.fog_distance, c.keyed = vx.FOGC, vx.FOGD, g["KEYED"]
    def sky(c): return tuple(np.array(q.default_value[:3]) for q in c.SKYC)
    def key(c, o):
        o.rotation_mode = "QUATERNION"
        if o not in c.keyed: c.keyed.append(o)
        return o
    def rng(c, *keys): return c.style.rng(*keys)
    def beat(c, t, k=6.): return c.music.beat(t, k)
    def phase(c, t): return c.music.phase(t)
    def energy(c, t): return c.music.energy(t)
    def drop(c, t, k=3.): return c.music.drop(t, k)
    def since_drop(c, t): return c.music.since_drop(t)
    @property
    def moments(c): return c.music.moments
    def nodes(c, m): return c.vx.Nodes(m.node_tree)
    def principled(c, m): return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    def filter_colour(c, m, fn):
        """works on the Principled colours (base and emission), or on a plain emission material's colour"""
        n = c.nodes(m); p = c.principled(m); done = {}
        inputs = [p.inputs["Base Color"], p.inputs["Emission Color"]] if p else [q.inputs[0] for q in m.node_tree.nodes if q.type == "EMISSION"]
        for i in inputs:
            src = i.links[0].from_socket if i.is_linked else n.color(tuple(i.default_value)[:3])
            key = src.as_pointer()
            if key not in done: done[key] = fn(n, src)
            n.l.new(done[key], i)
    def text_rects(c):
        """where each lyric pixel and its outline lands in the picture: [x0, y0, x1, y1, distance]"""
        F = np.array([list(v) for v in c.cd.view_frame(scene=c.scene)]); x0, x1, y0, y1, w = F[:, 0].min(), F[:, 0].max(), F[:, 1].min(), F[:, 1].max(), -F[0, 2]
        inv = np.array(c.cam.matrix_world.inverted()); out = []
        for q in c.cards:
            if q.cu.o.hide_render: continue
            for o in (q.cu.o, q.bk.o):
                P = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", P); M = inv @ np.array(o.matrix_world)
                P = (P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]).reshape(-1, 24, 3)   # 24 corners per cube, in camera space
                P = P[(np.ptp(P, axis=1).max(1) > 1e-6) & (P[..., 2].max(1) < -.05)]
                if not len(P): continue
                k = w / -P[..., 2] if c.cd.type == "PERSP" else 1.
                u, v = (P[..., 0] * k - x0) / (x1 - x0), (y1 - P[..., 1] * k) / (y1 - y0)
                R = np.stack([u.min(1), v.min(1), u.max(1), v.max(1), np.linalg.norm(P.mean(1), axis=1)], 1)
                out += R[(R[:, 2] > 0) & (R[:, 0] < 1) & (R[:, 3] > 0) & (R[:, 1] < 1)].round(4).tolist()
        return out

if __name__ == "__main__":
    if sys.argv[1:] == ["variant"]:   # for the shell scripts: the name suffix of the chosen variant, no newline
        st = load(); sys.stdout.write(st.variant if st else ""); sys.exit()
    st = load(); print(f"style {st.name}: {st.desc}" if st else "style classic"); print("available:", ", ".join(["classic"] + names()))
