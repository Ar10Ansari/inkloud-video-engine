"""Reel audio: one section of the song, or two joined on a beat. Writes audio/reel.wav and audio/reel.json. Edit the settings below."""
import json, os, subprocess, numpy as np, soundfile as sf, scipy.signal as ss, librosa
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio"))
# ---- settings, in seconds of the song; cut.json (inkloud.py part) replaces them ----
DUR = 40.0          # length of the reel
A0 = 0.0            # where the reel starts, just before a beat
A1 = None           # beat where the first section ends; None = one unbroken section
B_GUESS = 0.0       # beat where the second section starts; fine-tuned to +-0.16 s
SEMITONES = 0       # lift of the first section to match the second. Start with 0, read the printed key shift, then set it
if os.path.exists("cut.json"):   # the part the user chose (inkloud.py part) wins over the example values above. "join": {"leave": 104.97, "enter": 132.96, "semitones": 1} joins two sections
    CUT = json.load(open("cut.json", encoding="utf8")); jn = CUT.get("join") or {}; A0, DUR, A1, B_GUESS, SEMITONES = CUT["start"], CUT["dur"], jn.get("leave"), jn.get("enter", 0), jn.get("semitones", 0)
else: CUT = {}
# -------------------------------------------------------------------------------
y, sr = sf.read("song.wav"); y = y if y.ndim > 1 else np.stack([y, y], 1); yv = y.copy()
if A1 is None: A1, B0, la = A0 + DUR, A0 + DUR, DUR
else:
    la = A1 - A0; m = ss.resample_poly(y.mean(1), 1, 2).astype(np.float32); s2 = sr // 2
    if SEMITONES:   # formants kept; the filter's delay is measured and removed
        c0, n = max(0, int(A0 - 2)), int(la + 6)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(c0), "-t", str(n), "-i", "song.wav", "-af", f"rubberband=pitch={2 ** (SEMITONES / 12):.7f}:formant=preserved:pitchq=quality", "up.wav"], check=True)
        u, _ = sf.read("up.wav"); u = u if u.ndim > 1 else np.stack([u, u], 1); ref = y[c0*sr:c0*sr+len(u)].mean(1); u = u[:len(ref)]
        ea, eb = (np.convolve(np.abs(q)[:(n-1)*sr], np.ones(441)/441, "same")[::21] for q in (ref, u.mean(1)))
        cc = ss.correlate(eb-eb.mean(), ea-ea.mean(), "full", "fft"); lag = (int(np.argmax(cc)) - len(ea) + 1) * 21; u = np.roll(u, -lag, 0); yv[c0*sr:c0*sr+len(u)] = u
    ch = lambda q, a, n: librosa.feature.chroma_stft(y=q[int(a*s2):int((a+n)*s2)], sr=s2).mean(1)
    n = 8 if A1 + 8 < B_GUESS else max(2, B_GUESS - A1); a, b = ch(m, A1, n), ch(m, B_GUESS, n); k = int(np.argmax([np.corrcoef(np.roll(a, q), b)[0, 1] for q in range(12)]))
    print("key shift of the song after B_GUESS against after A1, before any lift:", k if k < 7 else k - 12, "semitones | lift used:", SEMITONES)
    env = librosa.onset.onset_strength(y=m, sr=s2, hop_length=64)
    def seg(t, w=.6): i = int(t*s2/64); n = int(w*s2/64); return env[i-n:i+n]
    B0 = float(max(np.arange(B_GUESS - .16, B_GUESS + .16, .003), key=lambda t: np.corrcoef(seg(A1), seg(t))[0, 1])); print("join", A1, "->", round(B0, 3), "match", round(float(np.corrcoef(seg(A1), seg(B0))[0, 1]), 2))
if la < DUR:
    x = int(.06*sr); p, q = yv[int(A0*sr):int(A1*sr)+x].copy(), y[int(B0*sr)-x:int((B0+DUR-la)*sr)].copy(); r = np.linspace(0, np.pi/2, 2*x)[:, None]
    p[-2*x:] *= np.cos(r); q[:2*x] *= np.sin(r); out = np.zeros((int(DUR*sr), 2)); out[:len(p)] += p; i = len(p) - 2*x; q = q[:len(out)-i]; out[i:i+len(q)] += q
else: out = np.zeros((int(DUR*sr), 2)); q = y[int(A0*sr):int(A0*sr)+len(out)]; out[:len(q)] = q
f = int(.03*sr); out[:f] *= np.linspace(0, 1, f)[:, None]; f = max(1, int(CUT.get("fade", 2.2)*sr)); out[-f:] *= np.cos(np.linspace(0, np.pi/2, f))[:, None]
out *= min(1, .97/abs(out).max()); sf.write("reel.wav", out, sr)
to = lambda s: s - A0 if s < A1 + .05 else s - B0 + la
inside = lambda s: A0 <= s < A1 or (la < DUR and B0 - .02 <= s < B0 + DUR - la)
W = json.load(open("timing.json")); segs = [[A0, A0 + DUR, 0.]] if la >= DUR else [[A0, A1, 0.], [B0, B0 + DUR - la, la]]
if os.path.exists("sync.json"):   # what sync.py heard: beats with weight, bar starts, sections, moments, energy
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import clock; smart = clock.project(json.load(open("sync.json")), segs); Be = dict(beats=[], onsets=[])
else: smart = {}; Be = json.load(open("beats.json"))
words = [dict(w=o["w"], s=round(to(o["s"]), 3), e=round(to(o["e"]), 3)) for o in W if inside(o["s"])]
beats = [round(to(b), 3) for b in Be["beats"] if inside(b)]
ons = [[round(to(b), 3), c] for b, c in Be["onsets"] if inside(b)]
print("Now run plan.py (story moments) and mouth.py (singing mouths) again: both belong to one cut of the song.")
json.dump(dict(words=words, beats=smart.pop('beats', beats), onsets=[[m['t'], round(m['force'] * 2.4, 2)] for m in smart.get('moments', [])] or ons, join=la, B0=B0, A0=A0, dur=DUR, segs=segs, **smart), open("reel.json", "w"))
assert words, 'no sung words inside this section: check A0, A1, B_GUESS and DUR'
print([(w["w"], w["s"]) for w in words]); print("beats", json.load(open("reel.json"))["beats"])
