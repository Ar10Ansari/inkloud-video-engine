"""Word times (MMS_FA on the vocal stem) for the lines in audio/lyrics.txt -> audio/timing.json"""
import json, re, sys, torch, torchaudio, librosa, numpy as np, soundfile as sf
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio"))
L = [l.strip() for l in open("lyrics.txt", encoding="utf-8") if l.strip()]   # you supply audio/lyrics.txt: the sung lines, one per line
y, sr = sf.read("sep/htdemucs/song/vocals.wav"); y = y.mean(1)
v = librosa.resample(y, orig_sr=sr, target_sr=16000)
B = torchaudio.pipelines.MMS_FA; m = B.get_model().eval(); tok = B.get_tokenizer(); al = B.get_aligner()
words = [(i, w) for i, l in enumerate(L) for w in l.split()]
norm = [re.sub("[^a-z']", "", w.lower()).strip("'") for _, w in words]
bad = [w for (_, w), q in zip(words, norm) if not q]
if bad: sys.exit(f"cannot align {bad}: romanise Hindi, spell out numbers, drop lone symbols")
em = []
with torch.inference_mode():
    n = 16000 * 30
    for a in range(0, len(v), n):
        c = v[a:a + n]
        if len(c) < 800: break
        em.append(m(torch.tensor(c, dtype=torch.float32)[None])[0][0].cpu())
em = torch.cat(em); r = len(v) / len(em) / 16000
sp = al(em, tok(norm))
out = []
for (i, w), s in zip(words, sp):
    out.append(dict(line=i, w=w, s=round(s[0].start * r, 3), e=round(s[-1].end * r, 3), p=round(float(np.mean([x.score for x in s])), 2)))
json.dump(out, open("timing.json", "w"))
for i, l in enumerate(L): print(i, " ".join(f"{o['w']}@{o['s']}-{o['e']}({o['p']})" for o in out if o["line"] == i))
