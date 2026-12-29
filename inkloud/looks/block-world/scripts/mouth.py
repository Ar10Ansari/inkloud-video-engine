"""Mouth shape for every frame from word times, spelling and how loud the separated voice is -> audio/mouth.json"""
import json, os, re, numpy as np, soundfile as sf
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio")); J = json.load(open("reel.json")); y, sr = sf.read("vocals.wav" if os.path.exists("vocals.wav") else "sep/htdemucs/song/vocals.wav"); y = y.mean(1) if y.ndim > 1 else y
A0, join, B0, dur = J.get("A0", 0.), J.get("join", J.get("dur", 40.)), J.get("B0", 0.), J.get("dur", 40.); song = lambda t: t + A0 if t < join else t - join + B0
rms = np.array([np.sqrt(np.mean(y[int(max(0, song(i / 30) - .02) * sr):int((song(i / 30) + .035) * sr)] ** 2) + 1e-12) for i in range(int(dur * 30))]); loud = np.clip(rms / np.percentile(rms, 92), 0, 1.2)
SOUND = {}   # word -> mouth shapes, e.g. "go": ["small", "round"]; add words whose mouth looks wrong
def shapes(w):   # words not in SOUND fall back to their vowels, so romanised Hindi and Punjabi work too
    k = w.lower()
    if k in SOUND: return SOUND[k]
    out = [{"a": "open", "e": "wide", "i": "wide", "o": "round", "u": "round"}[q[0]] for q in re.findall("[aeiou]+", k)] or ["small"]; return (["shut"] if k[0] in "mbp" else []) + out
M = ["shut"] * len(loud)
for w in J["words"]:
    S = shapes(w["w"]); a, b = int(round((w["s"] - .033) * 30)), int(round(w["e"] * 30)); b = min(b, len(M))
    n = b - a; cut = np.linspace(0, 1, len(S) + 1)
    if len(S) > 1 and S[0] in ("shut", "small", "round") and n > 6: cut = np.concatenate([[0], np.linspace(2 / n, 1, len(S))])
    for i in range(max(0, a), b):
        s = S[min(len(S) - 1, int(np.searchsorted(cut, (i - a) / max(1, n), "right")) - 1)]; M[i] = s if loud[i] > .16 or s == "shut" else "small" if loud[i] > .06 else "shut"
for i in range(1, len(M) - 1):   # nothing shorter than two frames
    if M[i] != M[i - 1] and M[i] != M[i + 1]: M[i] = M[i - 1]
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import clock
json.dump(dict(reel=clock.reel_id(J), mouth=M, loud=[round(float(q), 3) for q in loud]), open("mouth.json", "w")); print("".join({"shut": ".", "small": "s", "open": "O", "wide": "W", "round": "o"}[q] for q in M[:660]))
