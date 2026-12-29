"""Shared timing for film.py, grade.py, plan.py and audio.py. Plain numpy, so Blender can use it too.
Song time = seconds of the finished reel. Story time = the seconds written inside film.py. The plan ties the two together."""
import json, math, os, zlib, numpy as np
class Clock:
    """anchors [[story, song], ...] -> a smooth, never-reversing bend of time. No anchors: story time is song time."""
    def __init__(s, anchors=None):
        s.same = not anchors
        if s.same: return
        a = np.array(sorted(anchors), float); s.y, s.x = a[:, 0], a[:, 1]
        if len(a) < 2 or (np.diff(s.x) <= 0).any() or (np.diff(s.y) <= 0).any(): raise ValueError("plan: moments out of order")
        h, d = np.diff(s.x), np.diff(s.y) / np.diff(s.x); m = np.empty(len(a)); m[0], m[-1] = d[0], d[-1]
        for i in range(1, len(a) - 1): w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
        s.m, s.h, s.d = m, h, d; g = np.unique(np.concatenate([np.linspace(s.x[0], s.x[-1], int((s.x[-1] - s.x[0]) * 480) + 2), s.x])); s.gx, s.gy = g, np.array([s._f(q) for q in g])
    def _f(s, t):
        if t <= s.x[0]: return s.y[0] + (t - s.x[0]) * s.m[0]
        if t >= s.x[-1]: return s.y[-1] + (t - s.x[-1]) * s.m[-1]
        i = min(len(s.h) - 1, int(np.searchsorted(s.x, t, "right")) - 1); h = s.h[i]; u = (t - s.x[i]) / h
        return (1 + 2 * u) * (1 - u) ** 2 * s.y[i] + u * (1 - u) ** 2 * h * s.m[i] + u * u * (3 - 2 * u) * s.y[i + 1] + u * u * (u - 1) * h * s.m[i + 1]
    def story(s, t): return t if s.same else float(s._f(t))
    def song(s, y):
        if s.same: return y
        if y <= s.gy[0]: return float(s.gx[0] + (y - s.gy[0]) / s.m[0])
        if y >= s.gy[-1]: return float(s.gx[-1] + (y - s.gy[-1]) / s.m[-1])
        return float(np.interp(y, s.gy, s.gx))
class Pulse:
    """how hard the picture should beat at a song time: bar starts more than other beats, loud parts more than quiet ones"""
    def __init__(s, reel):
        p = reel.get("pulses"); s.smart = bool(p)
        if p: s.t, s.w = np.array([q[0] for q in p], float), np.array([q[1] for q in p], float)
        else: s.t = np.array(sorted(set(reel["beats"])), float); s.w = np.ones(len(s.t))
        s.beats = np.array(reel["beats"], float) if p else s.t; c = (reel.get("curves") or {}).get("loud"); s.loud = np.array(c, float) if c else None
    def beat(s, t, k=6.):
        j = int(np.searchsorted(s.t, t + .017, "right"))
        if not s.smart: return math.exp(-(t - s.t[j - 1]) * k) if j and t - s.t[j - 1] < 1 else 0.
        return max([s.w[i] * math.exp(-max(0., t - s.t[i]) * k) for i in range(max(0, j - 4), j) if t - s.t[i] < 1.5] or [0.])
    def phase(s, t):
        B = s.beats; i = int(np.searchsorted(B, t)) - 1
        return i + (t - B[i]) / (B[min(i + 1, len(B) - 1)] - B[i] + 1e-6) if 0 <= i < len(B) - 1 else t / .583 if not s.smart else (i + (t - B[i]) / (B[-1] - B[-2]) if i >= 0 else (t - B[0]) / (B[1] - B[0]))
    def energy(s, t): return .5 if s.loud is None else float(np.interp(t * 30, np.arange(len(s.loud)), s.loud))   # .5 = leave the look as it is
def reel_id(J): return zlib.crc32(json.dumps([J.get("dur"), J.get("segs"), J["beats"], [w["s"] for w in J["words"]]]).encode())   # changes whenever the reel is cut again
def load(root):
    a = os.path.join(root, "audio"); reel = json.load(open(os.path.join(a, "reel.json"))); p = os.path.join(a, "plan.json"); plan = json.load(open(p)) if os.path.exists(p) else None
    if plan and plan.get("reel") != reel_id(reel): raise SystemExit("audio/plan.json was made for another cut of the song: run plan.py again (or plan.py --off)")
    c = Clock([[m["story"], m["song"]] for m in plan["moments"]] if plan else None); c.names = {m["name"]: m["story"] for m in plan["moments"]} if plan else {}; return c, Pulse(reel), reel
def moments(ck, **default):
    """story times by name. A plan made from another story brings its own numbers"""
    miss = [k for k in default if ck.names and k not in ck.names]
    if miss: raise SystemExit(f"audio/plan.json has no {', '.join(miss)}: this film needs them (story.json or STORY in plan.py)")
    return [ck.names.get(k, v) for k, v in default.items()]
class Word(float):
    """a word's time that remembers which word it is, so a lyric card cannot show the wrong one"""
    def __new__(c, t, w=""): q = super().__new__(c, t); q.word = w; return q
class Words(list):
    def __getitem__(s, i):
        try: return super().__getitem__(i)
        except IndexError: raise SystemExit(f"CARDS in film.py use sung word number {i}, but this part of the song has only {len(s)}: write the cards for these words") from None
def same_word(shown, t):
    a, b = ("".join(q for q in w.upper() if q.isalnum()) for w in (shown, getattr(t, "word", "")))
    if b and not (a.startswith(b) or b.startswith(a)): raise SystemExit(f"a lyric card shows {shown} where the singer sings '{t.word}' ({float(t):.2f} s): update CARDS in film.py")

def project(d, segs):
    """what sync.py heard in the whole song -> the same facts on the reel's own clock. segs: [[song from, song to, reel from], ...]"""
    E, dur = [], sum(b - a for a, b, _ in segs)
    for k, (a, b, r) in enumerate(segs): E += [dict(e, t=max(0., round(e["t"] - a + r, 3)), part=k) for e in d["moments"] if a - (.06 if k else .02) <= e["t"] < b + (.06 if k < len(segs) - 1 else -.02)]
    E.sort(key=lambda e: e["t"]); out = []; per = 60 / d["bpm"]; joins = [r for _, _, r in segs[1:]]
    for e in E:   # at a join the same beat can arrive twice
        k = next((i for i in range(len(out) - 1, max(-1, len(out) - 5), -1) if e["t"] - out[i]["t"] < (.4 * per if e["beat"] and out[i]["beat"] and e["part"] != out[i]["part"] else .03 if any(abs(e["t"] - j) < .15 for j in joins) else 0)), None)
        if k is None: out.append(e); continue
        o = out[k]; new = e if (e["beat"] > 0, e["part"]) >= (o["beat"] > 0, o["part"]) else o; out[k] = dict(new, force=max(e["force"], o["force"]), section=max(e["section"], o["section"]))   # the new part's bar count goes on
    out.sort(key=lambda e: e["t"]); [e.pop("part", None) for e in out]
    c = {}
    for k, v in d["curves"].items():
        if k != "fps" and v:
            q = np.interp(np.arange(int(round(dur * 30))) / 30, *zip(*[(i / 30 - a + r, v[i]) for a, b, r in segs for i in range(max(0, math.ceil(a * 30)), min(len(v), int(b * 30)))])); c[k] = [round(float(x), 3) for x in q]
    if "loud" in c: q = np.array(c["loud"]); lo, hi = np.percentile(q, [5, 95]); c["loud"] = [round(float(x), 3) for x in np.clip(.5 + (q - np.median(q)) / max(.25, hi - lo), 0, 1)]
    secs = [dict(x, start=round(max(a, x["start"]) - a + r, 3), end=round(min(b, x["end"]) - a + r, 3)) for a, b, r in segs for x in d["sections"] if min(b, x["end"]) - max(a, x["start"]) > .5]
    P = []
    for e in out:
        if e["beat"]: P.append([e["t"], (1. if e["beat"] == 1 else .78 if e["beat"] == 3 and d["meter"] == 4 else .66) * (.5 + .5 * e["force"]) + .25 * (e["section"] > 0)])
        elif e["force"] > .82: P.append([e["t"], .55 * e["force"]])
    if P: top = np.percentile([p[1] for p in P], 92); L = c.get("loud"); P = [[t, round(float(min(1.2, w / top) * (.72 + .56 * (L[min(len(L) - 1, int(t * 30))] if L else .5))), 3)] for t, w in P]
    return dict(bpm=d["bpm"], meter=d["meter"], bar_sure=d["bar_sure"], beats=[e["t"] for e in out if e["beat"]], downbeats=[e["t"] for e in out if e["beat"] == 1], pulses=P, moments=out, sections=secs, curves=dict(fps=30, **c))
