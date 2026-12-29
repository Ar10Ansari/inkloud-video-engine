"""Only for finding a reference inside the song; sync.py does the beats now. Finds which part of the song the reference used."""
import json, os, sys, numpy as np, soundfile as sf, scipy.signal as ss, librosa
REF = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio"))
def load(p, sr=11025):
    y, s = sf.read(p); y = y.mean(1) if y.ndim > 1 else y
    return ss.resample_poly(y, sr, s).astype(np.float32)
mix, inst, ref = load("song.wav"), load("sep/htdemucs/song/no_vocals.wav" if os.path.exists("sep/htdemucs/song/no_vocals.wav") else "song.wav"), load(REF) if REF else None
j = 0
if ref is not None:   # which part of the song a reference video used
    c = ss.correlate(mix, ref, "valid", "fft"); j = int(np.argmax(np.abs(c))); print("ref at", j / 11025, "corr", abs(c[j]) / (np.linalg.norm(ref) * np.linalg.norm(mix[j:j+len(ref)])))
env = librosa.onset.onset_strength(y=inst, sr=11025, hop_length=128)
tempo, bt = librosa.beat.beat_track(onset_envelope=env, sr=11025, hop_length=128, units="time")
on = librosa.onset.onset_detect(onset_envelope=env, sr=11025, hop_length=128, units="time")
st = [float(env[min(len(env)-1, int(t*11025/128))]) for t in on]
rms = librosa.feature.rms(y=mix, frame_length=5512, hop_length=5512)[0]
json.dump(dict(tempo=float(np.atleast_1d(tempo)[0]), beats=bt.round(3).tolist(), onsets=[[round(float(a),3), round(b,2)] for a, b in zip(on, st)], rms=rms.round(3).tolist(), ref=j/11025), open("beats.json", "w"))
print(tempo, "beats", [round(float(b),2) for b in bt]); print("rms .5s:", " ".join(f"{i/2:.0f}:{x:.2f}" if i%10==0 else f"{x:.2f}" for i, x in enumerate(rms)))
print("strong onsets", [(round(float(a),2), round(b,1)) for a, b in zip(on, st) if b > np.percentile(st, 70)])
