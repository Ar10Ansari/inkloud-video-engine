"""The director: puts the story's big moments on the right hits of the song.
  plan.py                     plans audio/reel.json -> audio/plan.json (film.py, grade.py follow it by themselves)
  plan.py --pick 40           which 40 seconds of the song tell this story best (reads audio/sync.json, before audio.py)
  plan.py --set HIT=31.5      pin a moment by hand (seconds of the reel); --off  removes the plan, back to the times in film.py
The story is audio/story.json if it exists, else STORY below: [name, story second, what it wants, optional word]."""
import argparse, json, math, os, numpy as np
import clock
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio")
STORY = dict(length=40.0, moments=[["BREAK", 14.5, "hit"], ["CUT_G", 21.0, "cut"], ["CUT_S", 27.55, "cut"], ["HIT", 31.78, "biggest"], ["BURST", 34.6, "hit"], ["RING", 37.18, "hit"]], tied=[["GONE", 36.78, "RING"]])
#            on the bar  loud hit  new section  gets louder  quiet just before  on top of a sung word
WANT = dict(cut=(1.0, .35, 1.1, .3, .1, -.7), hit=(.6, 1.1, .3, .5, .3, -.05), biggest=(.7, 1.5, .8, 1.3, .7, -.05), soft=(.8, -.3, .4, -.3, 0., -.3))
def marks(E, meter):
    g = [(1. if e["beat"] == 1 else .45 if e["beat"] == 3 and meter == 4 else .25 if e["beat"] else .05) * e.get("pulse", 1.) for e in E]   # a beat counts for less where the song has no steady pulse
    return np.array([[a, e["force"], e["section"], np.clip(e["jump"] / 8, -.5, 1), min(1, e["hush"] / 12), e["sung"]] for a, e in zip(g, E)]).reshape(-1, 6)
def gap(story, dur, m):
    """a tied moment keeps its distance, scaled with the reel but never under 4 frames"""
    k = {q[0]: q[1] for q in story["moments"]}[m[2]] - m[1]; return math.copysign(max(4 / 30, abs(k) * min(1.25, dur / story["length"])), k)
def read_story():
    f = os.path.join(A, "story.json"); s = json.load(open(f)) if os.path.exists(f) else json.loads(json.dumps(STORY)); s["moments"].sort(key=lambda m: m[1]); s.setdefault("tied", []); n = [m[0] for m in s["moments"]]; bad = []
    if len(set(n + [t[0] for t in s["tied"]])) < len(n) + len(s["tied"]): bad.append("two moments share a name")
    for m in s["moments"]:
        if not 0 < m[1] < s["length"]: bad.append(f"{m[0]} is at {m[1]}, outside the story")
        if m[2] not in WANT: bad.append(f"{m[0]} wants '{m[2]}'; choose from {', '.join(WANT)}")
    if any(b[1] - a[1] < .2 for a, b in zip(s["moments"], s["moments"][1:])): bad.append("two moments are closer than 0.2 s")
    bad += [f"{t[0]} is tied to {t[2]}, which is not in the story" for t in s["tied"] if t[2] not in n]
    if bad: raise SystemExit("story.json: " + "; ".join(bad))
    return s
def solve(E, meter, dur, story, words=None, pins=None, stiff=3.0, lo=.6, hi=1.65):
    """best hit for every moment at once; the story may stretch or squeeze a little between them, never badly. Returns (score, [(moment, event or None, song time)])"""
    M = story["moments"]; T = np.array([e["t"] for e in E]); K = marks(E, meter); scale = dur / story["length"]; pins = pins or {}
    if words is not None: K[:, 5] = [max([1. for w in words if w["s"] + .07 < t < w["e"] - .08] or [0.]) for t in T]
    before = {t[2]: gap(story, dur, t) for t in story.get("tied", []) if t[1] < {q[0]: q[1] for q in M}[t[2]]}; fr = np.round(T * 30) / 30; cost = lambda a, b, s0, s1: np.where(b - a < .19, -1e12, np.where((b - a > (s1 - s0) * scale * lo) & (b - a < (s1 - s0) * scale * hi), -stiff * np.log(np.maximum(b - a, 1e-3) / ((s1 - s0) * scale)) ** 2, -1e6 - abs(np.log(np.maximum(b - a, 1e-3) / ((s1 - s0) * scale))) * 1e3))
    last_t, last_v, back, C, s0 = np.zeros(1), np.zeros(1), [], [], 0.
    for name, at, want, *w in M:
        c = [(t, float(k @ WANT[want]), i) for t, k, i in zip(fr, K, range(len(E))) if 0 < t < dur - .2]
        nom = round(at * scale * 30) / 30; c.append((nom, -.35, -1))      # nothing suitable: stay where the story had it
        if w and words: c = [(round(q["s"] * 30) / 30, 5., -2) for q in words if q["w"].strip("'.,!?").upper() == w[0].upper()] or c
        if name in pins: c = [(round(pins[name] * 30) / 30, 9., -3)]
        t = np.array([q[0] for q in c]); v = np.array([q[1] for q in c]); gb = before.get(name, 0.); at_ = next((q[1] for q in story.get('tied', []) if q[2] == name and gb), at); G = last_v[None] + cost(last_t[None], t[:, None] - gb, s0, at_); j = G.argmax(1); back.append(j); C.append(c); last_t, last_v, s0 = t, v + G.max(1), at
    if last_v.max() < -1e11: raise SystemExit("these moments cannot all fit" + (f": check --set {', '.join(f'{k}={v}' for k, v in pins.items())}" if pins else "; the reel is too short for this story"))
    f = last_v + cost(last_t, np.full(len(last_t), dur), s0, story["length"]); k = int(f.argmax()); total = float(f[k]); out = []
    if total < -1e11: raise SystemExit("these moments cannot all fit" + (f": check --set {', '.join(f'{k_}={v_}' for k_, v_ in pins.items())}" if pins else ""))
    for (name, at, want, *_), c, b in list(zip(M, C, back))[::-1]: out.append((name, at, want, c[k])); k = int(b[k])
    return total, out[::-1]
def why(e, meter):
    if e is None: return "no clear hit nearby, kept at the story's own pace"
    p = ["bar start" if e["beat"] == 1 else f"beat {e['beat']}" if e["beat"] else "off-beat hit"]
    if e["section"]: p.append("new section")
    if e["force"] > .8: p.append("one of the strongest hits")
    elif e["force"] > .5: p.append("clear hit")
    elif e["force"] < .2: p.append("soft")
    if e["jump"] > 3: p.append(f"music jumps up {e['jump']:.0f} dB")
    if e["hush"] > 4: p.append("silence just before")
    return ", ".join(p)
def pins_of(L):
    out = {}
    for q in L or []:
        k, _, v = q.partition("=")
        try: out[k.strip()] = float(v)
        except ValueError: raise SystemExit(f"--set needs NAME=seconds, got '{q}'") from None
    return out
def pick(n, story, top=3):
    d = json.load(open(os.path.join(A, "sync.json"))); p = os.path.join(A, "timing.json"); W = json.load(open(p)) if os.path.exists(p) else None; V = d["curves"].get("voice"); hook = np.array(d["bars"]["hook"]); D = d["downbeats"]; heard = lambda t: V[min(len(V) - 1, max(0, int(t * 30)))] if V else 0.; R = []
    for t0 in D:
        a = t0 - .04; note = []
        if W:
            r = [w for w in W if w["s"] < a + .02 and w["e"] > a - .25]
            if r:
                i = W.index(r[-1])
                while i and W[i]["s"] - W[i - 1]["e"] < .30 and a - W[i - 1]["s"] < 2: i -= 1
                a = W[i]["s"] - .12; note.append("starts on the pick-up word")
                if t0 - a > 2: continue
                if i and W[i]["s"] - W[i - 1]["e"] < .1: note.append("CUTS INTO A SUNG LINE")
        elif heard(a - .05) > .55:
            q = a
            while q > a - 1.6 and heard(q) > .45: q -= 1 / 30
            if q <= a - 1.6: note.append("CUTS INTO A SUNG LINE")
            else: a = q - .05; note.append("starts on the pick-up")
        a = max(0, a)
        if a + n > d["dur"] + .05: continue
        r = clock.project(d, [[a, a + n, 0.]]); w = [dict(w=q["w"], s=q["s"] - a, e=q["e"] - a) for q in W if a <= q["s"] < a + n] if W else None
        if len(r["beats"]) < 8: continue
        z_ = a + n; late = ""
        if W: q = next((q for q in W if q["s"] < z_ - .05 and q["e"] > z_ + .05), None); late = f"ends inside '{q['w']}': make it {q['e'] - a + .3:.1f} s" if q else ""
        elif heard(z_ - .1) > .55 and heard(z_ + .1) > .55: late = "ends while the voice sounds"
        if late: note = note + [late]
        try: s, m = solve(r["moments"], d["meter"], n, story, w)
        except SystemExit: continue
        s -= .5 * bool(late); ins = [h for h, q in zip(hook, D) if a <= q < a + n]; sung = np.mean([q > .45 for q in V[int(a * 30):int((a + n) * 30)]]) if V else 0; sec = next((x["change"] for x in d["sections"] if abs(x["start"] - t0) < .05), 0)
        R.append((s + 5 * float(np.mean(ins)) + 1.6 * float(sung) + .8 * sec - 2.5 * any("CUTS" in q for q in note), a, note, m, float(np.mean(ins)), float(sung), r))
    R.sort(key=lambda q: -q[0]); out = []
    for q in R:
        if len(out) < top and all(abs(q[1] - o[1]) > n * .2 for o in out): out.append(q)
    return d, out
def main():
    p = argparse.ArgumentParser(); p.add_argument("--pick", type=float); p.add_argument("--set", action="append"); p.add_argument("--off", action="store_true"); a = p.parse_args(); story = read_story()
    if a.off: os.path.exists(q := os.path.join(A, "plan.json")) and os.remove(q); print("plan removed: film.py runs on its own times"); return
    if a.pick:
        d, L = pick(a.pick, story)
        if not L: raise SystemExit("no window of that length fits this song")
        for i, (s, t, note, m, h, v, r) in enumerate(L): print(f"{i + 1}. A0 = {t:.2f} to {t + a.pick:.2f}   score {s:.1f}   hook {h:.2f}   sung {v * 100:.0f} %   {'; '.join(note)}"); print("     " + "   ".join(f"{n} {c[0]:.2f}" for n, _, _, c in m) + "   (seconds of the reel)")
        print("Put the A0 you like into audio.py with A1 = None, or join two parts as before. New words mean new CARDS in film.py."); return
    J = json.load(open(os.path.join(A, "reel.json")))
    if "moments" not in J: raise SystemExit("reel.json has no song facts: run sync.py, then audio.py, then plan.py")
    P = pins_of(a.set); low_ = {m[0].lower(): m[0] for m in story["moments"]}; P = {low_.get(k.lower(), k): v for k, v in P.items()}; bad = set(P) - set(low_.values()); far = [k for k, v in P.items() if not .1 < v < J.get("dur", 40.) - .1]
    if far: raise SystemExit(f"{', '.join(far)}: --set takes seconds of the reel (0 to {J.get('dur', 40.):.0f}), not of the whole song")
    if bad: raise SystemExit(f"unknown moment {sorted(bad)}; the story has {[m[0] for m in story['moments']]}")
    dur = J.get("dur", 40.); s, m = solve(J["moments"], J["meter"], dur, story, J.get("words"), P); E = J["moments"]; L = [dict(name="START", story=0., song=0., why="")]
    for name, at, want, (t, v, i) in m: e = E[i] if i >= 0 else None; L.append(dict(name=name, story=at, song=t, off=round((t - e["t"]) * 1000) if e else 0, why="set by hand" if i == -3 else "on the sung word" if i == -2 else why(e, J["meter"])))
    for name, at, to in story.get("tied", []): k = next(q for q in L if q["name"] == to); L.append(dict(name=name, story=at, song=round((k["song"] - gap(story, dur, [name, at, to])) * 30) / 30, why=f"tied to {to}"))
    L.append(dict(name="END", story=story["length"], song=dur, why="")); L.sort(key=lambda q: q["story"]); clock.Clock([[q["story"], q["song"]] for q in L])
    base = story["length"] / dur; hard = [f"{p['name']} to {q['name']} x{v:.2f}" for p, q in zip(L, L[1:]) if not .58 < (v := (q["story"] - p["story"]) / (q["song"] - p["song"]) / base) < 1.75]
    if hard: print("WARNING: stretched past the comfortable limit:", ", ".join(hard), "- try another part of the song or fewer pins")
    json.dump(dict(reel=clock.reel_id(J), moments=L, score=round(s, 2)), open(os.path.join(A, "plan.json"), "w"), indent=1); prev = None
    for q in L:
        pace = "" if prev is None else f"pace x{(q['story'] - prev['story']) / (q['song'] - prev['song']):.2f}"; print(f"{q['name']:6s} story {q['story']:6.2f} -> song {q['song']:6.2f}  {pace:10s}  {q['why']}"); prev = q
if __name__ == "__main__": main()
