"""Are the word times on the voice? Compares them with vocal onsets, and with the same words moved 0.35 s as a control that must look clearly worse"""
import json, os, numpy as np, soundfile as sf, librosa
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio"))
J = json.load(open("reel.json")); y, sr = sf.read("sep/htdemucs/song/vocals.wav"); y = librosa.resample(y.mean(1), orig_sr=sr, target_sr=16000); H = 80
o = librosa.onset.onset_strength(y=y, sr=16000, hop_length=H, n_fft=512); on = librosa.onset.onset_detect(onset_envelope=o, sr=16000, hop_length=H, units="time", delta=.08, wait=16)
song = lambda t: t + J["A0"] if t < J["join"] else t - J["join"] + J["B0"]
s = np.array([song(w["s"]) for w in J["words"]]); near = lambda q: np.array([on[np.argmin(abs(on - t))] - t for t in q]); d = near(s)
for w, k in zip(J["words"], d): print(f"{w['w']:10s} {w['s']:6.2f}  nearest vocal onset {1000*k:+5.0f} ms" + ("   <- look at this one" if abs(k) > .12 else ""))
print("median", round(1000 * np.median(abs(d))), "ms | control, moved 0.35 s:", round(1000 * np.median(abs(near(s + .35)))), "ms (must be at least twice as large, or this check says nothing)")
