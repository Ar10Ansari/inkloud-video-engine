"""Shows and plays what the beat sync heard. No video. Needs numpy, scipy, Pillow and ffmpeg.
sync_view.py                  the reel: audio/reel.json + plan.json + reel.wav -> out/sync.png and out/sync-clicks.wav
sync_view.py <sync.json> <song> <out name>   a whole song, straight from sync.py
Clicks: high = bar start, low = other beats, bells = story moments (add the word bells), soft ticks = thirds of a beat (add thirds)."""
import json, os, subprocess, sys, numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw, ImageFont
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORDS = {'bells', 'thirds'}; ARG = [a for a in sys.argv if a not in WORDS]
if len(ARG) > 3: J, wav, out, plan = json.load(open(ARG[1])), ARG[2], ARG[3], None
else: J, wav, out = json.load(open(R + "/audio/reel.json")), R + "/audio/reel.wav", R + "/out/sync"; p = R + "/audio/plan.json"; plan = json.load(open(p)) if os.path.exists(p) else None
sr = 44100; y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', wav, '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-'], capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(float); dur = len(y) / sr; big = [(m["song"], m["name"]) for m in plan["moments"] if m["name"] not in ("START", "END")] if plan else [(q["start"], q["name"]) for q in J["sections"][1:]]
o = y.copy() * .55; n = int(.045 * sr)
def click(t, f, a, d, n): i = int(t * sr); k = np.arange(min(n, len(o) - i)) / sr; o[i:i + len(k)] += (a * np.sin(2 * np.pi * f * k) * np.exp(-k / d))[:, None]
D = set(J["downbeats"])
for t in J["beats"]: click(t, 1900 if t in D else 1000, .5 if t in D else .32, .012, n)
if "thirds" in sys.argv:   # songs that count in threes: soft ticks inside each beat
    for a, b in zip(J["beats"], J["beats"][1:]): [click(a + (b - a) * k / 3, 600, .16, .008, n) for k in (1, 2)]
if "bells" in sys.argv:   # off by default: some moments sit between beats on purpose
    tied = {m["name"] for m in plan["moments"] if m["why"].startswith("tied")} if plan else set()
    for t, name in big:
        if name not in tied: click(t, 2640, .4, .25, sr); click(t, 3960, .2, .2, sr)
wavfile.write(out + "-clicks.wav", sr, (np.clip(o, -.98, .98) * 32767).astype(np.int16))
def F(s):      # Arial where there is one, else the font built into Pillow
    try: return ImageFont.truetype("arial.ttf", s)
    except OSError: return ImageFont.load_default(s)
rows = 4 if dur < 70 else 6; W, H, P = 1800, 190, 60; im = Image.new("RGB", (W, rows * H + 70), "#14131c"); d = ImageDraw.Draw(im); span = dur / rows; mono = abs(y).max(1); L = (J.get("curves") or {}).get("loud") or []
d.text((P, 14), f"{J['bpm']} beats a minute, {J['meter']} to a bar", font=F(24), fill="#f2ead8"); d.text((P + 420, 18), "tall line = bar start    short line = beat    dot = strong hit    band = energy    flag = story moment" if plan else "tall line = bar start    short line = beat    dot = strong hit    band = energy    flag = new section", font=F(18), fill="#9a94ad")
for r in range(rows):
    t0 = r * span; X = lambda t: P + (t - t0) / span * (W - 2 * P); top = 70 + r * H; mid = top + 100; hits = lambda t: t0 <= t < t0 + span
    for q in J["sections"]:
        a, b = max(q["start"], t0), min(q["end"], t0 + span)
        if b > a: d.rectangle([X(a), top + 30, X(b), top + 150], fill=("#1f1c2e", "#262238")[(ord(q["name"]) - 65) % 2])
    for px in range(W - 2 * P):
        a = int((t0 + px / (W - 2 * P) * span) * sr); q = mono[a:a + int(span * sr / (W - 2 * P)) + 1]; h = float(q.max(initial=0)) * 42; d.line([P + px, mid - h, P + px, mid + h], fill="#4c4668")
    if L: d.line([(X(t0 + k * span / 600), top + 150 - 40 * L[min(len(L) - 1, int((t0 + k * span / 600) * 30))]) for k in range(600)], fill="#5fc3b5", width=2)
    for t in filter(hits, J["beats"]): d.line([X(t), mid - (48 if t in D else 22), X(t), mid + (48 if t in D else 22)], fill="#f4c95d" if t in D else "#b99a52", width=3 if t in D else 1)
    for m in J["moments"]:
        if hits(m["t"]) and m["force"] > .8: d.ellipse([X(m["t"]) - 4, mid - 62, X(m["t"]) + 4, mid - 54], fill="#ff7a5c")
    for w in J.get("words", []):
        if hits(w["s"]): d.text((X(w["s"]), top + 152), w["w"], font=F(15), fill="#d8d2e6")
    for t, name in big:
        if hits(t): d.line([X(t), top + 6, X(t), top + 150], fill="#ff5e7a", width=3); w_ = d.textlength(name, font=F(16)); d.rectangle([X(t), top + 4, X(t) + w_ + 12, top + 25], fill="#ff5e7a"); d.text((X(t) + 6, top + 6), name, font=F(16), fill="#14131c")
    d.text((8, mid - 9), f"{t0:.0f} s", font=F(16), fill="#9a94ad")
im.save(out + ".png"); print("wrote", out + ".png", out + "-clicks.wav")
