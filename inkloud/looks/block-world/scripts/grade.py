"""Finish: depth-aware focus, light rays, glow from unclipped light, film curve, vignette, impact flash.
Reads .exr (with depth in alpha and a .json note) or .png. Usage: python grade.py <in> <out>   (folders)"""
import json, os, subprocess, sys, numpy as np
from multiprocessing import Pool
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, zoom
FLASH = [(21.0, .55, 9, (226, 170, 235)), (31.78, .95, 10, (255, 226, 180)), (37.18, .85, 15, (255, 232, 200))]  # time, strength, decay, colour
ON = set((os.environ.get("LOOK") or "gi,relief,rim,halo,focus,rays,wind,face,spring").split(",")); SPACE = 28.0
import clock
ST, SKIP = None, set()
if os.environ.get("STYLE", "") not in ("", "classic"):   # see style.py
    import style; ST = style.load()
if ST: ON.difference_update(ST.off); SKIP = ST.off
try: CK, _, J_ = clock.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); DUR = J_.get("dur", 40.0)
except OSError: CK, DUR = clock.Clock(), 40.0   # FLASH and SPACE are story times; the plan moves them with the film
if not CK.same: FLASH = [(CK.names[n], *q[1:]) for n, q in zip(('CUT_G', 'HIT', 'RING'), FLASH) if n in CK.names]; SPACE = CK.names.get('CUT_S', 27.55) + .45
def load(p):
    if p.endswith(".png"): q = np.asarray(Image.open(p).convert("RGB"), np.float32) / 255; return np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4).astype(np.float32), None, None
    m = json.load(open(p[:-4] + ".json")); W, H = m["size"]
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "gbrapf32le", "-"], capture_output=True, check=True).stdout, np.float32).reshape(4, H, W)
    return np.stack([a[2], a[0], a[1]], -1).copy(), a[3].copy(), m
def hi(a): return np.maximum(np.maximum(a[..., :1], a[..., 1:2]), a[..., 2:3])   # far quicker than a.max(-1)
def lo_(a): return np.minimum(np.minimum(a[..., :1], a[..., 1:2]), a[..., 2:3])
_S = np.linspace(0, 1, 4097) ** 2; _S = np.where(_S <= .0031308, _S * 12.92, 1.055 * np.maximum(_S, 1e-9) ** (1 / 2.4) - .055).astype(np.float32)
def neutral(c):
    """Khronos PBR Neutral, the same curve Blender used before"""
    x = lo_(c); o = np.where(x < .08, x - 6.25 * x * x, .04); c = c - o; p = hi(c); s = .8 - .04; d = 1 - s; n = 1 - d * d / (np.maximum(p, s) + d - s); q = c * n / np.maximum(p, 1e-6); g = 1 - 1 / (.15 * (p - n) + 1)
    return np.where(p < s, c, q * (1 - g) + n * g)
def blur(a, s): return np.stack([gaussian_filter(a[..., i], s, mode="nearest", truncate=2.6) for i in range(a.shape[-1])], -1)
def up(a, H, W): return np.asarray(np.stack([np.asarray(Image.fromarray(a[..., i]).resize((W, H), Image.BICUBIC)) for i in range(a.shape[-1])], -1))
def down(a, k): H, W = a.shape[0] // k * k, a.shape[1] // k * k; return a[:H, :W].reshape(H // k, k, W // k, k, -1).mean((1, 3))
def sharp(z, m):
    """True where the picture must stay crisp: sky, clouds, planet and its lyrics; hills in front of the planet are not"""
    H, W = z.shape; s = z > .995; R = m["R"]
    if R:   # where each line of sight would meet the planet
        P = np.array(m["view"], np.float32); c = np.array(m["ball"], np.float32); u, v = np.linspace(P[:, 0].min(), P[:, 0].max(), W, dtype=np.float32)[None], np.linspace(P[:, 1].max(), P[:, 1].min(), H, dtype=np.float32)[:, None]; w = float(P[0, 2])
        n = np.sqrt(u * u + v * v + w * w); b = (u * c[0] + v * c[1] + w * c[2]) / n; q = float(c @ c) - b * b; hit = b - np.sqrt(np.clip(R * R - q, 0, None)); d = z * m["far"]; low = (v * c[2] / w < c[1] - .5 * R)
        s |= (q < (1.12 * R) ** 2) & (d > np.where(low, hit - 4, 60))
    return s
def soft(a, s):
    """wide blurs on a smaller copy: same look, much faster"""
    k = 1 if s < 2.4 else 2 if s < 4.5 else 4; H, W = a.shape[:2]
    if k == 1: return blur(a, s)
    p = np.pad(a, ((0, -H % k), (0, -W % k), (0, 0)), mode="edge"); return up(blur(down(p, k).astype(np.float32), s / k).astype(np.float32), p.shape[0], p.shape[1])[:H, :W]
def focus(im, z, m, crisp):
    """softens what lies behind and in front of the subject; planets, sky and lyrics (all at far depth) stay sharp"""
    H, W = z.shape; d = z * m["far"]; f = m["focus"]; k = m["blur"] * W / 1080
    far = ~crisp; c = np.clip((d - f - 2.2) / (f + 9), 0, 1) * 5.6 * k * far
    for lo, s in ((.6, 1.6), (2.4, 3.2), (4.6, 5.6)):      # behind: three depth layers, far to near would hide seams, so weights are soft
        w = np.clip((c / k - lo) / 1.4, 0, 1)[..., None].astype(np.float32)
        if w.max() == 0: continue
        g = np.concatenate([im * w, w], -1); g = soft(g, s * k); im = im * (1 - np.where(w > 0, w, 0)) + (g[..., :3] / np.maximum(g[..., 3:], 1e-4)) * w
    n = np.clip((f * .55 - d) / (f * .3), 0, 1)[..., None].astype(np.float32)
    if n.max() > 0: g = soft(np.concatenate([im * n, n], -1), 7 * k); a = np.clip(g[..., 3:], 0, 1); im = im * (1 - a) + g[..., :3]
    return im
def rays(im, z, m, crisp):
    """light from the sky and planet streaming past roofs and trees"""
    s = down(im, 4); far = down(crisp.astype(np.float32)[..., None], 4); l = hi(s); src = blur((s * np.minimum(1, .42 / np.maximum(l, 1e-4)) * far).astype(np.float32), 2.0); h, w = src.shape[:2]
    y, x = np.mgrid[:h, :w].astype(np.float32); lx, ly = m["light"][0] * w, m["light"][1] * h; acc = np.zeros_like(src); N = 28; wt = 0
    for i in range(N): q = 1 - .72 * i / N; g = .955 ** i; acc += g * np.stack([map_coordinates(src[..., c], [ly + (y - ly) * q, lx + (x - lx) * q], order=1, mode="constant") for c in range(3)], -1); wt += g
    r = np.hypot((x - lx) / w, (y - ly) / w)[..., None]; acc = acc / wt * np.clip(1.25 - r, 0, 1); acc = np.maximum(0, acc - .55 * blur(acc.astype(np.float32), w * .05)); acc = blur(acc.astype(np.float32), 1.2); d = z * m['far']; k = np.clip((d - m['focus'] - 1.5) / 16, 0, 1) * (1 - .9 * crisp)   # streaks, not a veil; the subject stays clean
    return im + up(acc, *im.shape[:2]) * k[..., None] * float(os.environ.get('RAYS', 1.7)) * m["rays"]
def picture(a):
    """the graded frame before flash, fade and grain: 0..255 floats, with depth, note and both times"""
    im, z, m = load(a); H, W = im.shape[:2]; f_ = int(os.path.basename(a)[1:5]); ts = f_ / 30; t = CK.story(ts)   # ts: song time, t: story time
    if z is not None:
        crisp = sharp(z, m)
        if "focus" in ON and m["blur"] > .02: im = focus(im, z, m, crisp)
        if "rays" in ON and m["rays"] > .02: im = rays(im, z, m, crisp)
        s = down(im, 4); l = hi(s); hot = (s * np.clip((l - .62) / .5, 0, 1)).astype(np.float32); hot = hot * np.minimum(1, 2.2 / np.maximum(hi(hot), 1e-4)); sp = min(1, max(0, t - SPACE)); g = 0
        for rad, k in ((W * .0022, .20), (W * .009, .16), (W * .034, .13 + .12 * sp)): g = g + soft(hot, rad).astype(np.float32) * k
        if "glow" not in SKIP: im = im + up(g.astype(np.float32), H, W)
        im = neutral(im)
    x = np.sqrt(np.clip(im, 0, 1)); q = x * 4096; i = q.astype(np.int32); q -= i; x = _S[i]; x += (_S[np.minimum(i + 1, 4096)] - x) * q
    if z is None:
        q = down(x, 4) * 255; h_ = (q * np.clip((q.max(-1, keepdims=True) - 178) / 77, 0, 1)).astype(np.float32); sp = min(1, max(0, t - SPACE)); g = sum(up(blur(h_, rad).astype(np.float32), H, W) * k for rad, k in ((W * .0022, .34), (W * .008, .30), (W * .028, .24 + .22 * sp))); x = x if "glow" in SKIP else 1 - (1 - x) * (1 - np.clip(g / 255, 0, 1))
    if "curve" not in SKIP: x = x + .12 * (x * x * (3 - 2 * x) - x)
    l = (x[..., :1] + x[..., 1:2] + x[..., 2:3]) / 3
    if "curve" not in SKIP: x = l + (x - l) * 1.07
    if z is not None and "tint" not in SKIP: x = x + (np.array([-.010, -.002, .016], np.float32) * (1 - np.clip(l * 2.4, 0, 1)) + np.array([.016, .005, -.012], np.float32) * np.clip(l * 1.6 - .7, 0, 1)) * (1 - min(1, max(0, t - SPACE)))   # cool shadows, warm lights
    y, xx = np.mgrid[:H, :W].astype(np.float32); r2 = ((xx - W / 2) / (H / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2; im = x * 255 if "vignette" in SKIP else x * 255 * (1 - .30 * np.clip(r2 - .35, 0, 1))[..., None]
    return im, z, m, t, ts, f_
def grade(a, b):
    if os.path.exists(b): return
    im, z, m, t, ts, f_ = picture(a)
    if ST: im = ST.finish(a, im, z, m, t, ts, f_, picture)   # the style's own pass, lyrics kept readable
    H, W = im.shape[:2]
    for t0, k, d, c in ([] if "flash" in SKIP else FLASH):
        if (t >= t0 - .035 if CK.same else f_ >= round(CK.song(t0) * 30)): q = k * np.exp(-max(0, t - t0) * d); im = im + (np.array(c, np.float32) - im) * q if q > .01 else im
    if ts > DUR - .4: im = im * max(0, 1 - (ts - DUR + .4) / .35)
    if "grain" not in SKIP: im = im + np.random.default_rng(int(ts * 30)).standard_normal((H, W, 1), dtype=np.float32) * 1.1
    Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).save(b, compress_level=1)
if __name__ == "__main__":
    a, b = sys.argv[1:3]; os.makedirs(b, exist_ok=True); L = sorted(f for f in os.listdir(a) if f.endswith((".png", ".exr")))
    with Pool(int(os.environ.get('WORKERS', 4))) as p: p.starmap(grade, [(os.path.join(a, f), os.path.join(b, f[:5] + ".png")) for f in L], chunksize=2)
