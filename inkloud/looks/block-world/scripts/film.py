"""Block-world lyric film. Words, card layout and credit come from data/cards.json (see data/cards.example.json).
The camera and story times in this file, written as plain seconds, are one 40 s choreography: retime them for your song."""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voxel import *
import voxel as vx
import look as lk; ON = lk.ON
ST = None
if os.environ.get("STYLE", "") not in ("", "classic"):   # a look from scripts/styles/ (see style.py); unset = the film exactly as written here
    import style; ST = style.load()
if ST: ON.difference_update(ST.off)
argv = sys.argv[sys.argv.index("--") + 1:]; OUT, SAMPLES, PCT, FR = argv[0], int(argv[1]), int(argv[2]), argv[3]
import clock; CK, PU, J = clock.load(ROOT); FPS, DUR = 30, J.get("dur", 40.0); TOTAL = int(FPS * DUR + .5)
# Two clocks. Every time written in this file is STORY time; the song runs on SONG time (seconds of the reel). audio/plan.json ties them together; without it they are the same.
def beat(t, k=6.): return PU.beat(CK.song(t), k)          # weighted: bar starts and loud parts hit harder
def bphase(t): return PU.phase(CK.song(t))                # steps and hammers follow the real beat
def glow(t): return .8 + .4 * PU.energy(CK.song(t))       # 1 = as designed; follows how loud the music is
STORY_END = CK.story(DUR)
F45 = os.environ.get('FMT') == '4x5'   # FMT=4x5 renders 1080x1350 with its own zoom and framing; default is 1080x1920
V0, G0, S0 = V((0, 0, 0)), V((3000, 0, 0)), V((0, 0, 5000))
CUT_G, CUT_S, HIT, BURST, GONE, RING = clock.moments(CK, CUT_G=21.0, CUT_S=27.55, HIT=31.78, BURST=34.6, GONE=36.78, RING=37.18)
EPS = .02 if CK.same else min(.02, CK.story(CK.song(HIT) + .016) - HIT)   # half a frame

# ------------------------------------------------------------ sets
R_ = np.random.default_rng(4)
def terrain(g, hf, top):
    nx, ny, nz = [n - 2 for n in g.a.shape]
    for i in range(nx):
        for j in range(ny):
            x, y = i + g.o[0], j + g.o[1]; h = hf(x, y); k0 = 1 - g.o[2] + h
            g.a[i + 1, j + 1, 1:max(2, k0)] = NAMES.index("stone" if h > 7 else "dirt") + 1; g.a[i + 1, j + 1, max(1, k0 - 1)] = NAMES.index(top(x, y, h)) + 1
def house(g, x, y, w, d, h, wall="plank", z=0):
    g.box(x, y, z, x + w - 1, y + d - 1, z + h, None); g.box(x, y, z - 1, x + w - 1, y + d - 1, z - 1, "cobble")
    for i in range(w):
        for j in range(d):
            if i in (0, w - 1) or j in (0, d - 1):
                c = i in (0, w - 1) and j in (0, d - 1)
                for k in range(h):
                    mid = (i == w // 2 and j in (0, d - 1)) or (j == d // 2 and i in (0, w - 1))
                    g.set(x + i, y + j, z + k, "log" if c else "cobble" if k == 0 else "win" if k in (1, 2) and mid and h > 2 and k == h // 2 else wall)
    for l in range((w + 3) // 2):
        for j in range(-1, d + 1):
            for i in (-1 + l, w - l):
                g.set(x + i, y + j, z + h - 1 + l + (1 if l else 0) - 0, "dplank")
                if l and 0 <= j < d and j in (0, d - 1): g.box(x + l, y + j, z + h, x + w - 1 - l, y + j, z + h - 1 + l, wall)
    g.set(x + w // 2, y - 1, z + h - 1, "lamp")
def tree(g, x, y, z, h, r, kinds, trunk):
    for k in range(h): g.set(x, y, z + k, trunk)
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            for k in range(-1, r + 1):
                if (i * i + j * j) / (r + .3) ** 2 + (k / (r * .85)) ** 2 < 1 - .25 * R_.random(): g.set(x + i, y + j, z + h + k, kinds[int(R_.random() < .3)], False)
POSTS = {}
def post(g, x, y, z=0): POSTS.setdefault(id(g), []).append((x, y, z))
def lanterns(g, off):
    X = PixBox(); bark_ = lambda f, u, v, w, h: "4a3320" if (u + v // 5) % 4 == 0 else "6b4c30"
    for x, y, z in POSTS[id(g)]:
        X.add((.25, .25, 1.875), (x, y, z + .9375), bark_); X.add((.4375, .4375, .0625), (x, y, z + 1.906), "3a3a44"); X.add((.3125, .3125, .375), (x, y, z + 2.125), lambda f, u, v, w, h: "ffe9b0" if 0 < u < w - 1 and 0 < v < h - 1 else "ffbf5e", 1.3); X.add((.4375, .4375, .125), (x, y, z + 2.375), "3a3a44"); X.add((.1875, .1875, .125), (x, y, z + 2.5), "2e2e36")
    o = X.build("lanterns", off); o.visible_shadow = False; return o

def n2(x, y, s): return math.sin(x * .11 + s) * math.cos(y * .09 + s * 2) + .5 * math.sin(x * .23 + y * .19 + s) + .25 * math.sin(x * .51 - y * .43)
def hv(x, y): r = max(abs(x) * .75, y) - 34; return 0 if r < 0 else int(max(0, min(20, r * .12 + max(0, r - 9) * .42) + n2(x, y, 1) * min(5.5, r * .2)))
vg = Grid((130, 128, 40), (-65, -14, -4)); path = lambda x, y: abs(x - 1.6 * math.sin(y * .12)) < 1.7
terrain(vg, hv, lambda x, y, h: "path" if path(x, y) and h < 1 else "snow" if h > 7 + 2 * n2(x * 3, y * 3, 5) else "stone" if h > 5 else "grass")
house(vg, 6, 8, 7, 7, 5); house(vg, -13, 13, 6, 6, 4); house(vg, 8, 21, 6, 6, 4); house(vg, -9, 25, 7, 6, 5); house(vg, 5, 32, 6, 5, 4); house(vg, -21, 21, 6, 6, 4)
vg.set(2, 7, -1, "cobble")
for x, y in ((-5, 6), (-4, 6), (-5, 7), (-4, 7), (-6, 7)): vg.set(x, y, 0, "hay")
vg.set(-5, 7, 1, "hay"); vg.set(-5, 6, 1, "hay"); vg.set(5, 5, 0, "hay")
for x in range(-9, -3):
    for y in range(10, 13): vg.set(x, y, -1, "farm"); vg.set(x, y, 0, "wheat" if (x + y) % 5 else None)
for p in ((3, 6), (-3, 12), (3, 17), (-3, 23), (4, 29)): post(vg, *p)
for _ in range(150):
    x, y = R_.integers(-46, 46), R_.integers(6, 70)
    if abs(x) > 15 and not vg.a[tuple(np.array(vg.idx(x, y, hv(x, y))))]: tree(vg, x, y, hv(x, y), R_.integers(4, 7), 2 + int(R_.random() < .5), ("oak", "dark"), "log")
VS = vg.build("village"); VP = lanterns(vg, V0)
def hg(x, y): r = math.hypot(x, y * .9) - 26; return 0 if r < 0 else int(min(16, r * .10 + max(0, r - 16) * .24) + max(0, n2(x, y, 3)) * min(3.5, r * .1))
gg = Grid((130, 130, 40), (-65, -65, -4)); pt = R_.random((140, 140))
terrain(gg, hg, lambda x, y, h: "snow" if h > 10 else "petal" if pt[x + 66, y + 66] < .42 + .3 * n2(x * 2, y * 2, 2) else "dgrass")
house(gg, -13, 9, 6, 6, 4); house(gg, 9, 14, 6, 6, 4); house(gg, 7, -15, 6, 6, 4, "wool")
for p in ((-4, 7), (5, 8), (-5, -4), (5, -5), (-3, 17)): post(gg, *p)
for _ in range(330):
    x, y = R_.integers(-46, 46), R_.integers(-46, 50); c = math.hypot(x, y)
    if c > 10 and not (abs(x) < 4.5 + .10 * abs(y) and c < 24) and not gg.a[tuple(np.array(gg.idx(x, y, hg(x, y))))]: tree(gg, x, y, hg(x, y), R_.integers(3, 6), 2 + int(R_.random() < .6), ("cherry", "cherry2"), "clog")
GS = gg.build("grove", T(G0)); GPO = lanterns(gg, G0)
def flowers(name, spots, off, cols):  # stem and four petals, whole pixels
    X = PixBox(); p = 1 / 16
    for x, y in spots:
        h = int(R_.integers(4, 8)); c_ = cols[R_.integers(len(cols))]; X.add((p, p, h * p), (x, y, h * p / 2), "3f7a3a", .06); X.add((2 * p, 2 * p, 2 * p), (x, y, (h + 1) * p), "ffe08a", .1)
        for a, b in ((2, 0), (-2, 0), (0, 2), (0, -2)): X.add((2 * p, 2 * p, p), (x + a * p, y + b * p, (h + 1) * p), c_, .1)
    return X.build(name, off)
VF = flowers("fv", [(x, y) for x, y in zip(R_.uniform(-9, 9, 160), R_.uniform(-1, 22, 160)) if not path(x, y) and abs(x) > 2.4], V0, ["f6f1ff", "ffb84d", "e8657a"])
GF = flowers("fg", [(x, y) for x, y in zip(R_.uniform(-12, 12, 420), R_.uniform(-12, 14, 420)) if math.hypot(x, y) > 1.2 and math.hypot(x, y - 0) and not 4.6 < math.hypot(x, y) < 5.9], G0, ["f7f0ff", "ff9fce", "b79bff"])
def clouds(name, off, n, col, em):
    P = []
    for _ in range(n):
        c = np.array((R_.uniform(-190, 190), R_.uniform(120, 230), R_.uniform(26, 60)))
        for _ in range(R_.integers(3, 7)): P.append(CUBE * np.array((R_.integers(3, 8) * 4, 12, R_.integers(1, 3) * 2.5)) + c + np.array((R_.integers(-4, 5) * 4, 0, R_.integers(-1, 2) * 2.5)))
    P = np.concatenate(P); o = quads(name, P, GLOW, col=np.tile(lin(col), (len(P), 1)), em=np.full(len(P), em)); o.matrix_world = T(off); return o
VC, GC = clouds("cv", V0, 16, "e9b7d6", .62), clouds("cg", G0, 14, "6a55b8", .5)

# ------------------------------------------------------------ characters (our own designs)
def shade(c, k): return "".join(f"{int(clamp(x * k) * 255):02x}" for x in rgb(c))
def solid(c, e=.04): return lambda f, u, v, w, h: (shade(c, .84 if (u * 3 + v * 5) % 7 == 0 else 1.0 if v < h * .7 else .92), e)
def strands(c): return lambda f, u, v, w, h: shade(c, (.78, 1.0, 1.14, .92)[(u + (v // 3) * 2 + f) % 4])
def head(rows, pal, hair, skin, e=.12):
    def p(f, u, v, w, h):
        if f == 3: return pal[rows[v][u]], e
        if f == 4 or f == 2: return hair
        if f == 5: return skin
        back = u if f == 0 else w - 1 - u   # hair on the back half of both sides
        return hair if v < 2 or (back > 3 and v < 6) or back > 5 else (skin, e)
    return p
def rows(*r): return lambda f, u, v, w, h: r[min(v, len(r) - 1)] if isinstance(r[min(v, len(r) - 1)], (str, tuple)) else r[min(v, len(r) - 1)](f, u, w)
def limb(up, n, low, tip=None): return lambda f, u, v, w, h: low if v >= h - n else up
BP = dict(h="3a2418", H="54361f", s="e6ae86", S="cf9470", w="f7f4ff", e="3a6ea8", b="2c1a12", m="a35a4a", t="7fd0ff", r="e79a86")
BOYF = dict(sad=["hhhhhhhh", "hHhhhHhh", "hshhshsh", "ssbssbss", "swessews", "rssssssr", "ssssssss", "sssmmsss"], cry=["hhhhhhhh", "hHhhhHhh", "hshhshsh", "ssssssss", "sbbssbbs", "rtssssts", "stsmmsts", "sssmmsss"],
            blink=["hhhhhhhh", "hHhhhHhh", "hshhshsh", "ssssssss", "sbbssbbs", "rssssssr", "sssSSsss", "sssmmsss"])
SCARF = "e2432f"; TEAL, TEAL2 = "1f7f86", "17636b"
def hoodie(f, u, v, w, h): return SCARF if v < 2 else "f2e7cf" if v == 7 else ("f2e7cf" if f == 3 and v in (3, 4) and u in (2, 5) else TEAL2 if v > 10 or (f == 3 and v in (8, 9) and 1 < u < 6) else TEAL)
arm = lambda x: [(x, (4, 4, 9), (0, 0, -2.5), solid(TEAL)), (x, (4.1, 4.1, 1), (0, 0, -7), solid("f2e7cf")), (x, (3.9, 3.9, 3), (0, 0, -8.7), solid("e6ae86"))]
leg = lambda x: (x, (3.95, 4, 12), (0, 0, -6), lambda f, u, v, w, h: "f4f1ea" if v > 9 else "cfcac0" if v == 9 else "33405f")
boy = Figure([("head", (8, 8, 8), (0, 0, 4), head(BOYF["sad"], BP, "3a2418", "e6ae86")), ("head", (9, 9, 2), (0, 0, 8.3), strands("3a2418")), ("head", (9, 4, 5), (0, 2.7, 5.4), strands("442b1c")), ("head", (3, 2, 2), (-2.2, -4, 8.2), strands("54361f")), ("head", (3, 1.6, 1.6), (1.6, -4.2, 7.9), strands("442b1c")),
              ("torso", (8, 4, 12), (0, 0, 6), hoodie), ("torso", (9.4, 5.6, 2.6), (0, 0, 11.4), solid(SCARF, .1)), (("tail", (2.4, 1, 7), (0, 0, -3.5), solid("c93624", .1)) if "spring" in ON else ("torso", (2.4, 1, 7), (2.4, -2.9, 7.6), solid("c93624", .1))), *arm("armL"), *arm("armR"), leg("legL"), leg("legR")])
GP = dict(h="b5502c", H="d06a3a", s="f6cdb0", w="ffffff", e="6b4fc0", b="6a2c1a", m="c65a62", r="f3a79c")
GIRF = dict(sad=["hhhhhhhh", "hHhhhHHh", "hhshhssh", "hssssssh", "hwesseWh".replace("W", "w"), "rrssssrr", "sssmmsss", "ssssssss"], shut=["hhhhhhhh", "hHhhhHHh", "hhshhssh", "hssssssh", "hbbssbbh", "rrssssrr", "sssmmsss", "ssssssss"])
def coat(f, u, v, w, h): return "f4ecdf" if not (f == 3 and u in (3, 4) and v % 3 == 1) else "e0b25a"
garm = lambda x: [(x, (3.6, 4, 9), (0, 0, -2.5), solid("f4ecdf")), (x, (3.8, 4.2, 1), (0, 0, -7), solid("ee8fb8")), (x, (3.5, 3.9, 3), (0, 0, -8.7), solid("f6cdb0"))]
gleg = lambda x: (x, (3.8, 4, 12), (0, 0, -6), lambda f, u, v, w, h: "8a4a34" if v > 7 else "f6cdb0")
girl = Figure([("head", (8, 8, 8), (0, 0, 4), head(GIRF["sad"], GP, "b5502c", "f6cdb0")), ("head", (9, 9, 2), (0, 0, 8.2), strands("b5502c")), ("hair" if "spring" in ON else "head", (9.2, 3.4, 13), (0, 0, -6.5) if "spring" in ON else (0, 3.6, 1.8), lambda f, u, v, w, h: "d06a3a" if (u * 3 + v) % 7 == 0 else "b5502c"), ("head", (1.4, 6, 9), (-4.5, .8, 3.6), strands("c25a30")), ("head", (1.4, 6, 9), (4.5, .8, 3.6), strands("c25a30")),
               ("head", (2.4, 1.2, 2.4), (3.4, -4.6, 7.2), solid("ff9fce", .4)), ("head", (1, 1.5, 1), (3.4, -4.8, 7.2), solid("ffe08a", .5)),
               ("torso", (8, 4, 12), (0, 0, 6), coat), ("torso", (9.4, 5.6, 2.6), (0, 0, 11.4), solid(SCARF, .1)), ("torso", (2.4, 1, 8), (-2.2, 2.8, 7.2), solid("c93624", .1)), ("torso", (9.4, 6, 3), (0, 0, .4), solid("f4ecdf")), ("torso", (11, 7.6, 3), (0, 0, -2.2), solid("f4ecdf")), ("torso", (11.8, 8.4, 1), (0, 0, -4.1), solid("ee8fb8")),
               *garm("armL"), *garm("armR"), gleg("legL"), gleg("legR")], .97)
def worker(robe, hat, tool):
    P = dict(s="c98f6a", b="3a2418", w="ffffff", e="2f6b35", h=hat, n="b57a56"); F = ["hhhhhhhh", "hhhhhhhh", "ssssssss", "bbbssbbb", "swessews", "sssnnsss", "sssnnsss", "sbbbbbbs"]
    L = [("head", (8, 8, 8), (0, 0, 4), head(F, P, hat, "c98f6a")), ("head", (12, 12, 1), (0, 0, 6.4), solid(hat)), ("torso", (8, 5, 12), (0, 0, 6), lambda f, u, v, w, h: "3a2a22" if v == 8 else robe), ("torso", (8.6, 5.8, 6), (0, 0, -2.4), solid(robe))]
    for a in ("armL", "armR"): L += [(a, (4, 4, 9), (0, 0, -2.5), solid(robe)), (a, (3.8, 3.8, 3), (0, 0, -8.6), solid("c98f6a"))]
    L += [("armR", (1.4, 18, 1.4), (0, -7, -9), solid("7a5230"))] + ([("armR", (1.8, 2.4, 13), (0, -15, -9), solid("aeb6c4"))] if tool == "pick" else [("armR", (5, 1.8, 4), (0, -15.5, -11), solid("aeb6c4"))])
    for a in ("legL", "legR"): L.append((a, (3.9, 4, 12), (0, 0, -6), solid("3a2a22")))
    return Figure(L)
miner, farmer = worker("7a4a2e", "5a3a24", "pick"), worker("4f6b45", "d8b25a", "hoe")
BP["M"], GP["M"] = "571018", "5a1424"
TONGUE = "e0605c"
def talk(F, base, m, gaze=0, brow=0, low=6):
    """expression + mouth + eyes looking left (-1) or right (1)"""
    R = list(F[base]); R[low:low + 2] = [q.replace("t", "*") for q in lk.MOUTH[m]]
    if base == "sad" and gaze: R[4] = "sewssews" if gaze < 0 else "swesswes"
    if low == 5: R[5:8] = ["rrssssrr", *dict(open=("sssMMsss", "sssMMsss"), wide=("ssMMMMss", "ssssssss"), round=("sssMMsss", "sssMMsss"), small=("sssMMsss", "ssssssss"), shut=("sssmmsss", "ssssssss"))[m]]   # the girl sings small
    if brow and base == "sad": R[2], R[3] = R[2][:2] + "b" + R[2][3:5] + "b" + R[2][6:], "ssssssss"
    if base == "cry":   # brows down, mouth narrow at the top: crying, not laughing
        R[5] = "rtssssts"
        if m == "open": R[low:low + 2] = "sssMMsss", "ssM**Mss"
        if m == "wide": R[low:low + 2] = "sssMMsss", "ssMMMMss"
    return R
def pix(P, R): return np.array([lin(TONGUE if R[7 - i % 8][i // 8] == '*' else P[R[7 - i % 8][i // 8]]) for i in range(64)])
MO = json.load(open(ROOT + "/audio/mouth.json")) if os.path.exists(ROOT + "/audio/mouth.json") else dict(mouth=["shut"])   # made by mouth.py
if MO.get("reel", clock.reel_id(J)) != clock.reel_id(J): raise SystemExit("audio/mouth.json was made for another cut of the song: run mouth.py again")
BOYH, GIRH = {k: np.array([lin(BP[v[7 - i % 8][i // 8]]) for i in range(64)]) for k, v in BOYF.items()}, {k: np.array([lin(GP[v[7 - i % 8][i // 8]]) for i in range(64)]) for k, v in GIRF.items()}
SKINPX = np.random.default_rng(2).choice([.95, .985, 1.015, 1.05], 64)[:, None]
def face(fig, img): img = img * SKINPX; c = fig.base["head"][0].copy(); c[192:256] = img; recolor(fig.o["head"], "col", c)

# crate with the glowing heart
X = PixBox(); p = 1 / 16; wood = lambda f, u, v, w, h: "6e4a26" if v % 4 == 3 else "9a6c3a" if (u * 5 + v // 4 * 7) % 11 else "7c5530"; frame_ = lambda f, u, v, w, h: "c79a5c" if u and v else "a67c44"
for c, s in (((0, 0, .5), (11, 9, 1)), ((0, -4, 3.5), (11, 1, 5)), ((0, 4, 3.5), (11, 1, 5)), ((-5, 0, 3.5), (1, 7, 5)), ((5, 0, 3.5), (1, 7, 5))): X.add(np.array(s) * p, np.array(c) * p, wood, .05)
for c, s in (((0, -5, 6), (13, 1, 1)), ((0, -5, .5), (13, 1, 1)), ((-6, -5, 3.25), (1, 1, 4.5)), ((6, -5, 3.25), (1, 1, 4.5)), ((0, 5, 6), (13, 1, 1)), ((-6, 0, 6), (1, 9, 1)), ((6, 0, 6), (1, 9, 1))): X.add(np.array(s) * p, np.array(c) * p, frame_, .05)
crate = X.build("crate")
HM = [".##..##.", "########", "########", "########", ".######.", "..####..", "...##..."]
HP = np.array([((c - 3.5) * .0625, d * .0625, (3 - r) * .0625) for r, l in enumerate(HM) for c, q in enumerate(l) if q == "#" for d in (-.5, .5)]); HN = len(HP)
HC = np.array([lin(mottle("ffb3bd" if (p[0] < -.1 and p[2] > .1) else "e01f40" if p[2] < -.08 or p[0] > .2 else "ff3d5a", .10)) for p in HP]); heart = Cubes("heart", HN); hr = R_.normal(size=(HN, 3))

# ------------------------------------------------------------ planets, particles
A = Planet("A", spin=math.radians(-12), tilt=math.radians(12), seed=3); B = Planet("B", spin=math.radians(-168), tilt=math.radians(16), pink=True, seed=8)
tears, petals, motes = Cubes("tears", 26, LIT), Cubes("petals", 420, LIT), Cubes("motes", 90)
tears.o.visible_shadow = petals.o.visible_shadow = False
pr, mr_, tr = R_.random((420, 6)), R_.random((90, 5)), R_.random((26, 3))
NE, NC, NR = 2600, 3200, 6500
emb, core, ring, sparks = Cubes("embers", NE), Cubes("core", NC), Cubes("ring", NR), Cubes("sparks", 260)
er, cr, rr, sr = R_.random((NE, 6)), R_.random((NC, 6)), R_.random((NR, 6)), R_.random((260, 5)); cn = R_.normal(size=(NC, 3)); cn /= np.linalg.norm(cn, axis=1)[:, None]
LAVA = np.array([lin(c) for c in ("8a1c08", "d8400c", "ff7a1c", "ffb04d", "ffe2a6")])

gm, gn = mat("burst"); gd = gn.vec("LENGTH", gn.n.new("ShaderNodeTexCoord").outputs["Object"]); GK = gn.value(0.); ga = gn.n.new("ShaderNodeAddShader"); gn.l.new(gn.n.new("ShaderNodeBsdfTransparent").outputs[0], ga.inputs[0])
gn.l.new(gn.emit((1, .55, .2), gn.math("MULTIPLY", gn.math("POWER", gn.math("SUBTRACT", 1, gn.smooth(gd, 0, 1)), 3), GK)), ga.inputs[1]); gn.out(ga.outputs[0]); gm.surface_render_method = "BLENDED"
burst = quads("burst", np.array([[(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)]]), gm); burst.visible_shadow = False

# ------------------------------------------------------------ lyrics: (host, out, rows, options)
W = clock.Words(clock.Word(CK.story(w["s"]), w["w"]) for w in J["words"])
if not os.path.exists(ROOT + "/data/cards.json"): raise SystemExit("data/cards.json is missing: copy data/cards.example.json and write the cards for your words")
CONF = json.load(open(ROOT + "/data/cards.json", encoding="utf-8")); COL = dict(cream=CREAM, coral=CORAL, ice=ICE, rose=ROSE)
def when(x): return W[int(x[1:])] if isinstance(x, str) else x   # "#3" = sung start of aligned word 3; a number = story seconds
CARDS = [Card(q["host"], q["out"], [(size, [(w, when(at), COL.get(col, col)) for w, at, col in words]) for size, words in q["rows"]],
              q["width"], q["y"], curve=q.get("curve", True)) for q in CONF["cards"]]
# ------------------------------------------------------------ lights and camera
def light(kind, e, col, **k):
    d = bpy.data.lights.new("l", kind); d.energy, d.color = e, lin(col); [setattr(d, a, b) for a, b in k.items()]
    o = bpy.data.objects.new("l", d); scene.collection.objects.link(o); return o
def aim(p, q, roll=0.): return T(p) @ (V(q) - V(p)).to_track_quat("-Z", "Y").to_matrix().to_4x4() @ RZ(roll)
sun = light("SUN", 3, "ffb27a", angle=.03); rim = light("SUN", 1, "9fb4ff", angle=.1); fill = light("AREA", 60, "ffd9c4", size=3); fill.data.use_shadow = False
hlamp = light("POINT", 40, "ff4a5e", shadow_soft_size=.2); hlamp.data.use_shadow = False
VL = [(light("POINT", 170, "ffae52", shadow_soft_size=.3), V(p)) for p in ((3, 5.3, 2.2), (-3, 11.2, 2.2), (9, 6.4, 3.4), (3, 16, 2.4), (-10, 11.4, 3))]
GL = [(light("POINT", 230, "ffa850", shadow_soft_size=.3), G0 + V(p)) for p in ((-4, 6.2, 2.2), (4.7, 7.2, 2.4), (-4.7, -3.6, 2.4), (4.6, -4.6, 2.4), (-10, 7.4, 3), (12, 12.4, 3))]
cd = bpy.data.cameras.new("cam"); cd.sensor_fit, cd.sensor_height, cd.lens, cd.clip_end, cd.clip_start = "VERTICAL", 36, 30, 1500, .05
cam = bpy.data.objects.new("cam", cd); scene.collection.objects.link(cam); scene.camera = cam
def pitch(p, elev, az=0.): return V(p) + V((math.sin(az) * math.cos(elev), math.cos(az) * math.cos(elev), math.sin(elev)))
rad = math.radians
def camera(t, seg):
    d = V((.05 * math.sin(t * .9), .03 * math.sin(t * .7 + 1), .035 * math.sin(t * 1.1 + 2))); push = .035 * beat(t, 5)
    if seg == "V":
        p = V(keys([(0, (.55, .2, 1.05)), (6.4, (.35, .0, 1.2)), (8.4, (.10, 2.2, 1.42)), (13.6, (-.16, 2.05, 1.40)), (15.2, (-1.0, -1.5, 1.75)), (18.9, (-.75, -.9, 1.8)), (20.6, (0, -3, 15))], t)) + d
        e = keys([(0, 11.), (6.4, 12.), (8.4, 13.), (13.6, 13.5), (15.2, 11.), (18.9, 12.5), (20.5, 52.)], t); az = keys([(0, .5), (6.4, 1.), (8.4, .4), (13.6, 1.6), (15.2, 4.), (18.9, 2.), (20.4, 0.)], t)
        p.y += push; return aim(p, pitch(p, rad(e), rad(az)), .012 * math.sin(t * .8))
    if seg == "G":
        k = 1 - (1 - clamp((t - CUT_G) / 1.35)) ** 3.2; th = keys([(22.1, 78.), (23.1, 62.), (25.5, -90.)], t); r = keys([(22., 4.3), (24, 5.2), (25.6, 5.3)], t)
        q = V((r * math.cos(rad(th)), r * math.sin(rad(th)), keys([(22, 1.75), (25.5, 1.25)], t)))
        p = V((2, 26, 62)).lerp(q, k); look = V((0, 0, lerp(0, 2.25, k)))
        if t > 25.5: look = look.lerp(V((0, 0, 2.05)), ramp(t, 25.5, 26))
        m = aim(p + d, look); u = clamp((t - 26.15) / 1.35); u = u * u * (3 - 2 * u) if u < 1 else 1
        if u > 0: p2 = q + d + V((0, -34 * u ** 1.6, 30 * u ** 1.5)); e0 = math.atan2(2.05 - 1.25, 5.3); m = aim(p2, pitch(p2, lerp(e0, rad(56), u ** 1.15)))
        return T(G0) @ m
    sh = 1.5 * math.exp(-max(0, t - HIT) * 1.6) * (t > HIT - EPS) + 1.1 * ramp(t, 33.6, 34.6) * (1 - ramp(t, 34.9, 36.2))
    s = V((math.sin(t * 61) + math.sin(t * 37), 0, math.sin(t * 53 + 1) + math.sin(t * 41))) * sh * .5
    return aim(S0 + s, S0 + s * .6 + V((0, 100, 0)), .03 * math.sin((t - 28) * .5) * ramp(t, 27.6, 29))
AX = V((.37, 0, .929))
# 4:5 framing. The lens is fitted by height, so 30 shows the 9:16 picture's full height; longer lens = closer. mid = middle of the picture (0 = as 9:16, +.6 = its top edge)
Z45 = [(0, 32.), (6.4, 32), (8.4, 31), (14.6, 31), (15.6, 33), (18.9, 33.5), (19.8, 37), (20.4, 37), (21.0, 34), (22.2, 36), (25.3, 35), (26.1, 33), (26.9, 35.5), (27.5, 34), (31.6, 36.5), (34.4, 34), (35.3, 28.5), (35.9, 31), (36.7, 42)]
def frame45(t):
    if not F45: return
    L = keys(Z45, t); top = .6 - 18 / L; cd.lens = L; cd.shift_y = keys([(0, 1.), (19., 1.), (20.4, 0.), (21., 0.), (22.2, -.6), (25.3, -.5), (26.1, .9), (27.4, 0.)], t) * top * L / 36
def sep(t): return 1.42 if t < 28.1 else lerp(1.42, 1.0, clamp((t - 28.1) / (HIT - 28.1)) ** 1.7) if t < HIT else keys([(HIT, 1.0), (32.6, .95), (BURST, .78), (GONE, .74)], t)
def planets(t, seg, C):
    """camera-space targets become world matrices; returns {A: (pos, R), B: ...}"""
    inv = C.inverted(); out = {}
    if seg == "V":
        w = inv @ (C.translation + V((math.sin(rad(1.5)), 1, math.tan(rad(26)))).normalized() * 100); k = ramp(t, 19.0, 20.3); z = clamp((t - 20.2) / .8)
        s = V((0, lerp(3, -4, z), -lerp(100, 29.5, z ** 1.9))); out[B] = (C @ w.lerp(s, k), 27)
    elif seg == "G":
        w = inv @ (C.translation + V((math.sin(rad(-1.5)), 1, math.tan(rad(27)))).normalized() * 100); k = ramp(t, 26.5, 27.5); q = AX * 21 * 1.42
        out[A] = (C @ w.lerp(V((q.x * .86, q.z, -100)), k), lerp(27, 21, k))
    else:
        g = S0 + V((0, 100, 0)); q = AX * 21 * sep(t); an = keys([(33.5, 0.), (35.2, 1.6), (GONE, 7.5)], t, lambda x: x ** 1.7); s = 1 - ramp(t, 35.1, GONE) ** 1.2; q = V((math.cos(an) * q.x + math.sin(an) * q.z, 0, -math.sin(an) * q.x + math.cos(an) * q.z)) * s
        k = 1 - (1 - clamp((t - CUT_S) / .75)) ** 3; q.x *= lerp(.86, 1, ramp(t, 28.5, 31.5)); out[A] = (g + V((q.x, 0, q.z)), 21 * max(s, 1e-3)); out[B] = (g - V((q.x, 0, q.z + 75 * (1 - k))), 21 * max(s, 1e-3)); out["an"] = an
    return out

# ------------------------------------------------------------ one frame
def show(o, on): o.hide_render = not on
SETS = dict(V=[VS, VF, VC, VP], G=[GS, GF, GC, GPO], S=[])
def walk(t): w = 1 - ramp(t, 6.0, 6.5); return lerp(7.4, 4.3, clamp(t / 6.4)), abs(math.cos(math.pi * bphase(max(0, t)))) * .7 * w + 1.2 * math.sin(math.pi * clamp((t - 14.0) / .22)) * 0, ramp(t, 14.75, 15.35) * math.pi * .97
def drive_tail(t):   # scarf tail: swings out when he bobs and stops, flies sideways when he turns, breathes with the wind
    e = .02; (_, b0, r0), (_, b1, r1) = walk(t - e), walk(t + e); g = .5 + .5 * math.sin(t * .9)
    return (-.16 - .10 * (b1 - b0) / (2 * e) * .35 - .10 * g * math.sin(t * 2.3) ** 2 - .5 * math.sin(math.pi * clamp((t - 14.05) / .5)), clamp(-(r1 - r0) / (2 * e) * .10, -.8, .8) + .09 * math.sin(t * 2.1) * g)
def drive_hair(t): return (.05 + .05 * math.sin(t * 1.7) + .28 * math.exp(-max(0, t - 21.) * 1.4), .05 * math.sin(t * 1.3) + .10 * math.sin(t * 2.6) * .5 + .20 * ramp(t, 23.2, 23.8) * (1 - ramp(t, 24.8, 25.4)))
TAIL, HAIR = lk.Spring(drive_tail, STORY_END, .10, .75), lk.Spring(drive_hair, STORY_END, .16, .6)
def breath(t): t = CK.song(t); return sum(.55 * math.exp(-((t - (w["s"] - .22)) / .13) ** 2) for w, q in zip(J["words"], [None] + J["words"][:-1]) if q is None or w["s"] - q["e"] > .3)   # a small lift just before each sung line
def pose(t, seg):
    """every transform (keyed on this frame and the next, so motion blur is real)"""
    C = camera(t, seg); cam.matrix_world = C; PL = planets(t, seg, C); an = PL.get("an", 0)
    for P in (A, B):
        on = P in PL
        if on:
            pos, r = PL[P]; Fq = (pos - C.translation).to_track_quat("Y", "Z"); F = M() if seg == "S" else Fq.slerp((C.to_quaternion().to_matrix() @ RX(rad(-90)).to_3x3()).to_quaternion(), ramp(t, 26.4, 27.45) if seg == "G" else 0).to_matrix().to_4x4()
            P.o.matrix_world = T(pos) @ F @ RY(an) @ (RZ(.02 * (t - 20)) if t < HIT else RZ(.02 * (HIT - 20))) @ SC(r); P.host = T(pos) @ F @ SC(r); P.halo.matrix_world = T(pos + (pos - C.translation).normalized() * r * .25) @ F @ SC(r)
    for q in CARDS:
        if q.host in ("A", "B"): P = A if q.host == "A" else B; q.place(P.host) if P in PL else None
        elif q.host == "cam": q.place(C @ T((0, .62 + 0 * t, -2.6)) @ RX(rad(-90)) @ SC(.88) @ RX(0))
        else: q.place(T(S0 + V((0, 96, 0))) @ SC(32))
    if seg == "V":
        y = lerp(7.4, 4.3, clamp(t / 6.4)) + .0; w = 1 - ramp(t, 6.0, 6.5); ph = math.pi * bphase(t); s = math.sin(ph) * .55 * w; turn = ramp(t, 14.75, 15.35) * math.pi * .97; hold = 1 - ramp(t, 14.03, 14.22)
        sob = .05 * math.sin(t * 9) * ramp(t, 10.6, 11) * (1 - ramp(t, 13.4, 13.9)); up = ramp(t, 17.75, 18.05)
        ah = lerp(1.12, .72, ramp(t, 6.2, 8.2)); aL, aR = (lerp(.12, ah, hold), -.12 * hold, .12 * hold), (lerp(.12, ah, hold), .12 * hold, -.12 * hold); aR = tuple(lerp(a, b, up) for a, b in zip(aR, (2.45, .25, 0)))
        base = T((0, y, 0)) @ RZ(turn); hp = keys([(0, -.05), (6.4, -.1), (7.2, .14), (10.4, .08), (10.8, -.16), (13.6, -.12), (14.3, -.35), (15.2, .1), (16, .38)], t)
        _t = TAIL(t); boy.pose(base, **({'tail': (min(.0, _t[0]), _t[1], 0)} if 'spring' in ON else {}), head=(hp + sob, 0, .10 * math.sin(t * .6)), legL=(s, 0, 0), legR=(-s, 0, 0), armL=aL, armR=aR, bob=abs(math.cos(ph)) * .7 * w + sob * 4 + (breath(t) if 'spring' in ON else 0), lean=-.03 - sob * .5)
        g = max(0, t - 14.1); z = max(0, lerp(.80, .52, ramp(t, 6.2, 8.2)) - 6.2 * g * g); land = z == 0; box = T((0, y - .62, z + abs(math.cos(ph)) * .04 * w)) @ RZ(.35 * min(g, .39)) @ RX(.0 if not g else -.35 * min(g, .39) * (0 if land else 1)); crate.matrix_world = box
        heart.o.matrix_world = box @ T((0, 0, .40)); hlamp.matrix_world = box @ T((0, -.35, .7))
        for m, p, r0, off in ((miner, (2.1, 8.8, 0), -1.2, 0), (farmer, (-3.0, 8.4, 0), .95, 1)):
            u = (bphase(t) + off) % 2 / 2; a = keys([(0, .35), (.12, .5), (.6, 2.7), (.86, 2.75), (1, .35)], u, lambda x: x * x if u > .86 else smooth(x)); m.pose(T(p) @ RZ(r0), head=(-.15 + .1 * a / 2.7, 0, 0), armR=(a, 0, 0), armL=(a * .92, 0, .25), lean=-.28 + .12 * a)
        vlk = [(l, p) for l, p in VL]
    if seg == "G":
        wv = ramp(t, 25.45, 25.95); a = math.sin(bphase(t) * math.pi) * .42; br = .02 * math.sin(t * 2)
        _h = HAIR(t); girl.pose(T(G0) @ RZ(math.pi), **({'hair': (max(0, _h[0]), _h[1], 0)} if 'spring' in ON else {}), head=(keys([(22, -.05), (23.4, .1), (24.6, .34)], t) + br, 0, .06 * math.sin(t)), armR=(lerp(.05, 2.75, wv), (.25 + a) * wv, 0), armL=(.05 + br, -.06, 0), legL=(0, 0, 0), legR=(0, 0, 0), bob=br * 4)
    k = {"V": 0, "G": 1, "S": 2}[seg]; fill.matrix_world = C @ T((.8, .6, .3))
    sun.matrix_world = [aim((-6, -5, 6.5), (0, 3, 0)), aim((-6, -4, 8), (0, 0, 0)), M()][k]; [setattr(o, 'matrix_world', m_) for o, m_ in zip(CASTL, ((aim((3.5, 9, 6), (0, 0, 0)), aim((-6, 7, 3.5), (0, 0, 0))) if k == 0 else (C @ aim((-4, 3, -9), (0, 0, 0)), C @ aim((5, 2.5, -8), (0, 0, 0)))))]; rim.matrix_world = [aim((3, 9, 7), (0, 0, 0)), aim((4, 9, 9), (0, 0, 0)), M()][k]
def seg_objs(k): return SETS[k]
FIGS = [boy, girl, miner, farmer]
if "relief" in ON: lk.relief()
CASTL = lk.rim_light(FIGS, [crate, heart.o]) if "rim" in ON else []
PV, PG = [(x, y, z) for x, y, z in POSTS[id(vg)]], [(x, y, z) for x, y, z in POSTS[id(gg)]]
AIR = {k: lk.halos(P_, off, .55) for k, P_, off in (("V", PV, V0), ("G", PG, G0))} if "halo" in ON else {}
WIND = {k: lk.Wind(o) for k, o in (("V", VF), ("G", GF))} if "wind" in ON else {}
DRY = "dry" in argv   # no pictures: works out every movement and light and writes the numbers, for tests
PROBES = dict(V=lk.probe("village", (0, 18, 6.5), (26, 32, 8.5), (26, 32, 9)), G=lk.probe("grove", tuple(G0 + V((0, 0, 6.5))), (26, 26, 8.5), (26, 26, 9))) if "gi" in ON else {}
KEYED = [cam, A.o, B.o, A.halo, B.halo, crate, heart.o, hlamp, fill] + [o for f in (boy, girl, miner, farmer) for o in f.o.values()] + [c.o for q in CARDS for c in (q.cu, q.bk)]
for l, p in VL + GL: l.location = p
for o in KEYED: o.rotation_mode = "QUATERNION"

def exec_face(t, fi, blink):
    base = "cry" if 10.55 < t < 13.7 else "blink" if blink else "sad"; gz = 0 if t < 2.4 else 1 if t < 3.0 else 0 if t < 4.9 else -1 if t < 5.5 else 0 if t < 7.3 else -1 if t < 8.0 else 0
    face(boy, pix(BP, talk(BOYF, base, MO["mouth"][fi], gz, int(6.9 < t < 8.4 or 9.0 < t < 9.7))))
LAMP_ = 3. if 'gi' in ON else 1.
def dress(t, seg):
    """visibility, colours, particles for this frame"""
    b = beat(t); v, g, s = seg == "V", seg == "G", seg == "S"
    for k, L in SETS.items(): [show(o, k == seg) for o in L]
    for f, on in ((boy, v), (miner, v), (farmer, v), (girl, g)): [show(o, on) for o in f.o.values()]
    show(crate, v); show(heart.o, v and t < 16.5); show(hlamp, v and t < 15.2)
    up, sp = ramp(t, 19.1, 20.35), ramp(t, 26.5, 27.4)
    dusk = [lin(q) * 1.0 for q in ("ff9d8a", "b983cf", "4a4fa6")]; tear = [lin(q) for q in ("e07f9e", "8a6cc4", "2f3488")]; nite = [lin(q) for q in ("9a5fc0", "3d3a9c", "12143f")]; blk = np.array((.0006, .0007, .002))
    if v: k = ramp(t, 6.5, 11) * (1 - .5 * ramp(t, 14, 16)); S = [lerp(lerp(a, c_, k), blk, up) for a, c_ in zip(dusk, tear)]; set_sky(*S, .15 * k + .85 * up, lerp(.62, .4, k)); FOGC.default_value = (*lerp(S[0], S[1], .35), 1); FOGD.default_value = 130
    elif g: S = [lerp(a, blk, sp) for a in nite]; set_sky(*S, .45 + .55 * sp, .62); FOGC.default_value = (*lerp(S[0], S[1], .55), 1); FOGD.default_value = 120
    else: set_sky(blk, blk, blk, 1, .2)
    STARROT.default_value = rad(56) if s else 0
    LAMPK.default_value = (1 + .35 * b) * glow(t)
    sun.data.energy, sun.data.color = (3.0, lin("ffd2b4")) if v else (1.7, lin("d8ccff")) if g else (0, (1, 1, 1)); rim.data.energy, rim.data.color = (1.6, lin("b7a2ff")) if v else (2.0, lin("ff9fd0")) if g else (0, (1, 1, 1))
    fill.data.energy = 30 if v else 26 if g else 0
    for l, _ in VL: show(l, v); l.data.energy = 150 * LAMP_ * (1 + .3 * b) * glow(t)
    for l, _ in GL: show(l, g); l.data.energy = 210 * (1 + (LAMP_ - 1) * .6) * (1 + .3 * b) * glow(t)
    for k_, (L_, K_) in AIR.items():
        K_.default_value = .5 * (1 + .35 * b) * glow(t)
        for o in L_: show(o, k_ == seg); o.matrix_world = T(V(o["at"])) @ cam.matrix_world.to_quaternion().to_matrix().to_4x4() @ RX(rad(-90)) @ SC(1.7)
    if seg in WIND: WIND[seg].set(t, .8 + .5 * math.sin(t * .5) ** 2)
    for i_, o in enumerate(CASTL): show(o, not s); o.data.energy = ((3.6, 1.1) if v else (3.0, 1.6))[i_] * (1 + .12 * b)
    if 'gi' in ON: AMB.default_value *= .5; sun.data.energy *= 1.12   # less flat sky light, more from the lamps and the bounce
    # planets
    for P, on in ((A, g or s), (B, v or s)):
        on = on and t < GONE; show(P.o, on); show(P.halo, on and t < HIT + .8 if s else on); u = P.u; hz = (1 - up if v else 1 - sp if g else 0)
        u["haze"].outputs if 0 else None
        u["haze"].default_value = hz * .95 if hasattr(u["haze"], "default_value") else 0; u["pulse"].default_value = 1 + .8 * b; u["bright"].default_value = 1.0 + (.12 * hz) + .06 * b
        txt = max([ramp(t, q.first, q.first + .3) * (1 - ramp(t, q.t_out, q.t_out + .4)) for q in CARDS if q.host == ("A" if P is A else "B")] or [0]); u["dim"].default_value = txt; u["pulse"].default_value *= 1 - .85 * ramp(t, 19.1, 19.5) * (1 - ramp(t, 20.45, 20.75)) if v else 1   # city lights step back behind the last card
        d = V((-.62, -.55, .5)) if P is B else V((.62, -.5, .55)); ds_ = V((-.86, -.30, .40)); d = (ds_ if s else d.lerp(cam.matrix_world.to_3x3() @ (RX(rad(-90)).to_3x3() @ ds_), ramp(t, 26.4, 27.45)) if g else d).normalized(); u["S"].inputs[0].default_value, u["S"].inputs[1].default_value, u["S"].inputs[2].default_value = d
        P.halo_k.default_value = (.85 + .35 * b) * (1 - .75 * hz) * (1 - ramp(t, HIT + .1, HIT + .8)); O = S0 + V((0, 97, 0)); [setattr(u["O"].inputs[i], "default_value", O[i]) for i in range(3)]
        u["crack"].default_value = keys([(HIT, -8.), (HIT + .25, 13.), (33.3, 30.), (BURST, 62.)], t) if s else -99; u["heat"].default_value = keys([(HIT, -12.), (HIT + .15, 7.), (32.7, 9.), (BURST, 34.), (35.3, 60.)], t) if s else -99
        if s and t > 32.6:
            dO = np.array(AX) * (-1 if P is A else 1); sd = P.seeds; di = np.linalg.norm(sd - dO, axis=1); age = np.clip((t - 32.7 - di * .92) / 1.5, 0, 1.6) * (1 + .5 * P.rr[:, 0]); u["reach"].default_value = keys([(32.6, 34.), (BURST, 74.), (35.4, 80.), (GONE, 40.)], t); aw = sd * .36 - dO * .10 + (P.rr - .5) * .55
            tan = np.cross(np.array([0, 1, 0]), sd - dO) * .30; off = aw * (age ** 1.5)[:, None] + tan * (age ** 2)[:, None]
            O_ = dO * sep(t); rel = sd * .87 + off - O_; along = (rel @ dO)[:, None] * dO; k_ = ramp(t, 34.75, 35.55); rel = along * (1 + .10 * k_) + (rel - along) * (1 - .50 * k_); ds = np.hypot(rel[:, 0], rel[:, 2]); f_ = -1.75 * k_ * (ds / 1.5) ; cf, sf = np.cos(f_), np.sin(f_)
            off = np.stack([rel[:, 0] * cf + rel[:, 2] * sf, rel[:, 1], -rel[:, 0] * sf + rel[:, 2] * cf], 1) + O_ - sd * .87; P.shatter(off, age * 2.4 * (P.rr[:, 1] - .3))
        else: P.rest()
    for q in CARDS: q.update(t, b)
    # hearts, tears, petals, motes
    if v:
        k = np.exp(-max(0, t - 14.6) * 1.2); hb = 1.0 + .20 * b; g_ = max(0, t - 14.50); br = g_ > 0
        pos = HP * hb if not br else HP + np.stack([hr[:, 0] * .75 * min(g_, .9), hr[:, 1] * .6 * min(g_, .9) - .3 * min(g_, .8), np.maximum(HP[:, 2] * 0 - .55, (1.6 + abs(hr[:, 2])) * g_ - 4.6 * g_ * g_)], 1)
        heart.set(pos, .0622 * hb * (1 - .5 * ramp(t, 15.6, 16.5)), HC, (1.0 + .9 * b) * (1 if not br else .15 + .85 * k), spin=(hr[:, 1] * 7 * min(g_, .8)) if br else np.zeros(HN)); hlamp.data.energy = (16 + 26 * b) * k
        cry = t > 10.5; fi = min(len(MO["mouth"]) - 1, int(CK.song(t) * FPS + .5)); blink = any(abs(t - q) < .07 for q in (1.0, 4.4, 7.05, 9.5, 14.0)); exec_face(t, fi, blink) if 'face' in ON else face(boy, BOYH["cry" if 10.55 < t < 13.7 else "blink" if any(abs(t - q) < .07 for q in (1.0, 4.4, 7.05, 9.5, 14.0)) else "sad"])
        n = 26; per = 1.5; u = ((t + tr[:, 0] * per) % per) / per; act = (t > 8.9 + tr[:, 1] * (1.2 if 1 else 0) + (np.arange(n) > 9) * 1.5) & (t < 14.1); side = np.where(np.arange(n) % 2, 1, -1); fall = np.maximum(0, u - .5)
        P3 = np.stack([side * (1.95 + (tr[:, 2] - .5) * .9) / 16, -.262 - fall * .10, (2.6 - u * 5.8) / 16 - fall ** 2 * 5.5], 1); tears.o.matrix_world = boy.o["head"].matrix_world.copy() @ T((0, 0, 0)); tears.set(P3, (.034 + .02 * tr[:, 1]) * act * np.clip((1 - u) * 6, 0, 1), np.tile(lin("4fb4ff"), (n, 1)), .30)
        m = mr_; x = (m[:, 0] - .5) * 16 + np.sin(t * .7 + m[:, 3] * 6); motes.set(np.stack([x, 1 + m[:, 1] * 16, .3 + (m[:, 2] * 5 + t * .25) % 5], 1), .035 * (.5 + m[:, 4]), np.tile(lin("ffce7a"), (90, 1)), .7 + .9 * np.sin(t * 3 + m[:, 3] * 9) ** 2)
    show(tears.o, v and t < 14.2); show(motes.o, v and t < 20); show(petals.o, g)
    if g:
        [show(o, True) for o in ()]; gm_ = MO["mouth"][min(len(MO["mouth"]) - 1, int(CK.song(t) * FPS + .5))]; face(girl, pix(GP, talk(GIRF, "shut" if abs(t - 23.0) < .08 or abs(t - 24.3) < .07 else "sad", gm_, 0, 0, 5) ) if "face" in ON else GIRH["shut" if abs(t - 23.0) < .08 else "sad"]); m = pr; z = 9 - (m[:, 2] * 9 + t * (.7 + .5 * m[:, 3])) % 9
        pp = np.array(G0) + np.stack([(m[:, 0] - .5) * 26 + np.sin(t * 1.1 + m[:, 4] * 6.3) * .6 + (9 - z) * .25, (m[:, 1] - .5) * 28, z], 1); near = np.clip((np.linalg.norm(pp - np.array(cam.matrix_world.translation), axis=1) - 1.1) / 1.2, 0, 1)   # no petal may touch the lens
        petals.set(pp, np.stack([.085 + .05 * m[:, 5], .085 + .04 * m[:, 4], np.full(420, .018)], 1) * near[:, None], np.where(m[:, 5:6] < .5, lin("ffb3d6"), lin("f28abf")), .25, spin=t * 2.2 * (m[:, 3] + .3) + m[:, 4] * 6)
    # collision
    for o in (emb, core): show(o.o, s and HIT - EPS < t < GONE + .15)
    show(sparks.o, s and 29.6 < t < HIT + .1); show(ring.o, s and t > GONE - .1); c0 = np.array(S0) + (0, 97, 0)
    u1, u2 = np.array([.866, 0, -.5]), np.array([0, 1., 0]); ax = np.array(AX)
    if s and 29.6 < t < HIT + .1:  # dust pulled between the worlds
        k = ramp(t, 29.6, 31.7); u = (sr[:, 0] + t * (.35 + .8 * k)) % 1; sd = np.where(sr[:, 1] < .5, 1, -1); gap = 21 * (sep(t) - 1) + 3 + 8 * (1 - k); r = (1.2 + 9 * sr[:, 2]) * (1 - .7 * k * (1 - u)); a = sr[:, 3] * 6.28 + t
        sparks.set(c0 + (ax * (sd * gap * (1 - u))[:, None]) + (u1 * np.cos(a)[:, None] + u2 * np.sin(a)[:, None] * .5) * r[:, None] * 1.4, .32 * (.4 + sr[:, 4]) * k, LAVA[2 + (sr[:, 4] * 2.9).astype(int)], .5 + 1.1 * k, spin=t * 3 * sr[:, 1])
    if s and HIT - EPS < t < GONE + .15:
        g_ = max(0, t - HIT); pull = 1 - ramp(t, 35.0, GONE) ** 1.1; a = er[:, 0] * 6.283; sp_ = 6 + 30 * er[:, 1] ** 1.7; r = 8 * np.sqrt(er[:, 2]) * min(1, g_ * 6 + .3) + sp_ * (1 - np.exp(-g_ * .9)) * .95; an = 1.2 * ramp(t, 33.5, 35.2) + 5 * ramp(t, 35, GONE) * (1.2 - .4 * er[:, 1])
        p = u1 * (np.cos(a) * r)[:, None] + u2 * (np.sin(a) * r * .55)[:, None] + ax * ((er[:, 3] - .5) * (4 + 14 * (1 - math.exp(-g_ * .7))))[:, None]; ca, sa = np.cos(an), np.sin(an); p = np.stack([p[:, 0] * ca + p[:, 2] * sa, p[:, 1], -p[:, 0] * sa + p[:, 2] * ca], 1) * pull
        hot = np.clip(1.25 - g_ * (.30 + .5 * er[:, 4]) + 1.2 * ramp(t, 33.2, 34.4), .22, 1); ix = np.clip((hot * 3.4 + er[:, 5] * 1.5).astype(int), 0, 4); emb.set(c0 + p, (.16 + 1.1 * er[:, 4] ** 5) * (.25 + .75 * pull) * np.clip(hot * 1.5, 0, 1), LAVA[ix], .25 + 1.25 * hot, spin=t * 4 * (er[:, 5] - .5) + er[:, 0] * 6)
        rad_ = keys([(HIT, 1.), (HIT + .2, 6.), (33.0, 7.), (BURST, 19.), (35.2, 21.), (GONE, .4)], t); q = cr[:, 0] ** .45 * rad_; an = (1.6 * ramp(t, 33.5, 35.2) + 6 * ramp(t, 35, GONE)) * (1.4 - .6 * cr[:, 0]); p = cn * q[:, None] * (1, .5, 1); arm_ = 1 + .38 * np.cos(2 * np.arctan2(p[:, 2], p[:, 0]) - 2.1) * ramp(t, 34.2, 35.2); p = p * arm_[:, None]; ca, sa = np.cos(an), np.sin(an); p = np.stack([p[:, 0] * ca + p[:, 2] * sa, p[:, 1], -p[:, 0] * sa + p[:, 2] * ca], 1)
        ix = np.clip(((1 - cr[:, 0]) * 3.2 + cr[:, 1] * 2.2).astype(int), 0, 4); core.set(c0 + p, (.5 + 1.3 * cr[:, 2]) * (.3 + .7 * min(1, rad_ / 15)), LAVA[ix], .75 + .9 * cr[:, 3] + .3 * b, spin=cr[:, 4] * 6 + t)
    show(burst, s and HIT - .3 < t < 39.9)
    if s and t > HIT - .3:
        GK.default_value = keys([(HIT - .3, 0.), (HIT, 1.8), (32.3, .7), (33.4, .5), (BURST, 1.25), (GONE - .1, 1.5), (RING, 3.0), (37.6, 0.), (39.25, 0.), (39.6, .6), (39.85, 0.)], t) * (1 + .25 * b); q = .62 * keys([(HIT - .3, 6.), (HIT, 24.), (32.3, 20.), (BURST, 34.), (GONE, 14.), (RING, 26.), (37.6, 9.), (39.6, 6.)], t); burst.matrix_world = T(S0 + V((0, 62, 0))) @ SC(q)
    if s and t > GONE - .1:
        o = max(0, t - RING); end = ramp(t, 39.05, 39.8); R0 = 29.5 * (1 - math.exp(-o * 3.4)) * (1 - end) ** 1.3 + .4; w = (5.5 * math.exp(-o * 1.6) + 1.1) * (1 - end); a = rr[:, 0] * 6.283 + (t - RING) * (.9 + .5 * rr[:, 1]) + 5 * end; r = R0 + w * (rr[:, 2] + rr[:, 3] - 1) * 1.3
        tl = rad(24); p = np.stack([np.cos(a) * r, np.sin(a) * r * math.sin(tl) + (rr[:, 4] - .5) * w * .5, np.sin(a) * r * math.cos(tl)], 1); ix = np.clip((rr[:, 5] * 2.4 + 1.6 + 1.6 * math.exp(-o * 2)).astype(int), 0, 4)
        ring.set(np.array(S0) + (0, 100, 0) + p, (.16 + .34 * rr[:, 5] ** 2) * (.35 + .65 * ramp(t, RING - .1, RING + .15)) * (1 - .8 * end), LAVA[ix], 1.0 + .5 * b + 1.2 * math.exp(-o * 3), spin=rr[:, 4] * 6 + t * 2)

# ------------------------------------------------------------ render
r = scene.render; r.engine = "BLENDER_EEVEE"; e = scene.eevee; e.taa_render_samples = SAMPLES; e.use_raytracing = False; e.use_shadows = True
r.use_motion_blur = "noblur" not in argv and (PCT >= 50 or "blur" in argv); r.motion_blur_shutter = .5; r.motion_blur_position = "START"; e.motion_blur_steps = 1
scene.view_settings.view_transform = "Khronos PBR Neutral"; r.dither_intensity = 1; r.image_settings.file_format = "PNG"; r.image_settings.compression = 4
r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps, r.use_persistent_data = 1080, 1350 if F45 else 1920, PCT, FPS, True
scene.frame_start, scene.frame_end = 0, TOTAL + 1; bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
os.makedirs(OUT, exist_ok=True)
if "-" in FR: todo = [f for part in FR.split("+") for a, b in [part.split("/")[0].split("-")] for f in range(int(a), min(int(b), TOTAL), int(part.split("/")[1]) if "/" in part else 1)]
else: todo = [int(x) for x in FR.split(",")]
for l_, _ in VL + GL: l_.data.shadow_maximum_resolution = .04   # lamp shadows need no more; keeps the 4 GB card's shadow memory from filling up
sun.data.shadow_maximum_resolution = .006
QP = {}
def lens_note(f, t, seg):
    P_ = {"V": B, "G": A}.get(seg); C = cam.matrix_world; at = P_.o.matrix_world.translation if P_ else V(S0) + V((0, 97, 0))
    near = (boy if seg == "V" else girl).o["head"].matrix_world.translation if seg != "S" else at; foc = (near - C.translation).length
    away = ramp(t, 19.0, 19.8) if seg == "V" else ramp(t, 26.2, 26.9) if seg == "G" else 1; dive = 1 - ramp(t, 21.0, 22.0) if seg == "G" else 0
    lk.meta(os.path.join(OUT, f"f{f:04d}.json"), t, cam, at, foc, (1 - away) * (1 - dive), (1 - ramp(t, 19.4, 20.2) if seg == "V" else 1 - ramp(t, 26.6, 27.3) if seg == "G" else 0), 27. if seg != "S" else 0.)
if "focus" in ON or "rays" in ON or (ST and ST.post): lk.passes(r); EXT = "exr"
else: EXT = "png"
def place_of(t): return "V" if t < CUT_G - .001 else "G" if t < CUT_S - .001 else "S"
if ST: CTX = ST.attach(globals())   # wraps camera, pose, dress and lens_note, then runs the style's scene()
if PROBES and not DRY:
    for k in {place_of(CK.story(f / FPS)) for f in todo} - {"S"}:
        t = {"V": 8., "G": 24.}[k]; pose(t, k); dress(t, k); hide = [o for f_ in FIGS for o in f_.o.values()] + [crate, heart.o, hlamp, fill, A.o, B.o, A.halo, B.halo, tears.o, petals.o, motes.o] + CASTL + [c.o for q in CARDS for c in (q.cu, q.bk)] + [o for L_, _ in AIR.values() for o in L_]
        lk.bake(PROBES[k], hide, FOGD)
for f in todo:
    path_ = os.path.join(OUT, f"f{f:04d}.{EXT}")
    if ST: CTX.f = f
    if DRY:
        t = CK.story(f / FPS); seg = place_of(t); frame45(t); pose(t, seg); bpy.context.view_layer.update(); dress(t, seg)
        N_ = [f / FPS, t, "VGS".index(seg), beat(t), bphase(t), cd.lens, cd.shift_y, LAMPK.default_value, GK.default_value, sun.data.energy, *[l.data.energy for l, _ in VL + GL], *[x for o in KEYED for row in o.matrix_world for x in row], *[float(o.hide_render) for o in scene.objects], *[x for q in CARDS if not q.cu.o.hide_render for x in (q.cu.o.data.vertices[0].co[:] + q.cu.o.data.vertices[-1].co[:])]]
        with open(os.path.join(OUT, "dry.jsonl"), "a") as h_: h_.write(json.dumps([round(float(x), 5) for x in N_]) + "\n")
        if ST: lens_note(f, t, seg)   # a style's frame note (lyric boxes, place, data), so it can be tested without a picture
        continue
    if "-" in FR and os.path.exists(path_) and os.path.getsize(path_) > 1000: continue
    t0 = time.time(); t = CK.story(f / FPS); seg = place_of(t)
    if r.use_motion_blur:
        for o in KEYED: o.animation_data_clear()
        for k in (0, 1):
            pose(CK.story((f + k) / FPS), seg)
            for o in KEYED:   # q and -q are the same turn; keep both keys on the same side or the blur spins the long way round
                q_ = o.rotation_quaternion.copy()
                if k and q_.dot(QP[o.name]) < 0: o.rotation_quaternion = q_ = -q_
                QP[o.name] = q_
            for o in KEYED: [o.keyframe_insert(p, frame=f + k) for p in ("location", "rotation_quaternion", "scale")]
    frame45(t); pose(t, seg); bpy.context.view_layer.update(); dress(t, seg); scene.frame_set(f)
    r.filepath = path_; bpy.ops.render.render(write_still=True); EXT == 'exr' and lens_note(f, t, seg); print("FRAME", f, round(time.time() - t0, 2), flush=True)
