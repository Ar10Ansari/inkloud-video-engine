"""Made-up songs whose beats, bars, sections and drop are known exactly; measures how well sync.py hears them. No song, no video.
Usage: sync_test.py [case ...]   prints one line per case, exit code 1 if any fails"""
import os, sys, tempfile, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import sync
S = 44100
def tone(f, n, d, a=1.): t = np.arange(n) / S; return a * sum(np.sin(2 * np.pi * f * k * t) / k ** 1.5 for k in (1, 2, 3, 4)) * np.exp(-t / d) * np.minimum(1, t / .004)
def song(bpm=100, meter=4, bars=(4, 8, 8, 4, 8), mood=("quiet", "mid", "loud", "quiet", "loud"), sub=2, drift=0., lead=.37, drums=True, jitter=0., seed=1, pickup=0, gap=False):
    r = np.random.default_rng(seed); nb = sum(bars) * meter + pickup; per = 60 / bpm * (1 + drift * np.sin(np.arange(nb + 1) / 23.)); B = lead + np.concatenate([[0], np.cumsum(per)]); n = int((B[-1] + 1.5) * S); tr = {k: np.zeros(n + S * 4) for k in ("drums", "bass", "other", "vocals")}
    def put(k, t, x): i = int((t + r.normal(0, jitter)) * S); i = max(0, i); tr[k][i:i + len(x)] += x
    kick = np.sin(2 * np.pi * (50 * np.arange(9000) / S + 6 * (1 - np.exp(-np.arange(9000) / 1100)))) * np.exp(-np.arange(9000) / 2600); noise = lambda n, d: r.normal(size=n) * np.exp(-np.arange(n) / d); chords = [(0, 4, 7), (9, 12, 16), (5, 9, 12), (7, 11, 14)]; secs, i = [], pickup
    for j in range(pickup): put("other", B[j], tone(440, S // 3, .15, .15))
    for s, (nbar, md) in enumerate(zip(bars, mood)):
        secs.append(B[i]); g = dict(quiet=.25, mid=.6, loud=1.)[md]; tp = 0 if md != "loud" else 5
        for q in range(nbar):
            ch = chords[q % 4]
            for c in ch: put("other", B[i], tone(220 * 2 ** ((c + tp) / 12), int(S * meter * 60 / bpm), 1.2, .12 * g))
            for k in range(meter):
                t = B[i + k]; p = B[i + k + 1] - t; f = 55 * 2 ** ((ch[0] + tp) / 12)
                if k in (0, 2) and md != "quiet": put("bass", t, tone(f, int(S * p), .35, .4 * g))
                elif k == 0: put("bass", t, tone(f, int(S * p), .5, .2))
                if drums and md != "quiet" and not (gap and s == 2 and q in (3, 4)):
                    if (k == 0) or (meter == 4 and k == 2): put("drums", t, kick * .8 * g)
                    elif meter == 3 or k in (1, 3): put("drums", t, noise(7000, 1800) * .22 * g)
                    for u in range(sub): put("drums", t + p * u / sub, noise(1500, 300) * .07 * g)
                elif drums is False or md == "quiet":
                    for u in range(sub): put("other", t + p * u / sub, tone(440 * 2 ** ((ch[(u + k) % 3] + tp) / 12), int(S * .4), .2, .10 * (1 if u == 0 else .6)))
            i += meter
    return {k: v[:n] for k, v in tr.items()}, B[:nb], B[pickup:nb:meter], secs
CASES = {"plain 100": {}, "fast 140": dict(bpm=140, bars=(4, 8, 8, 8, 8)), "slow 70, threes": dict(bpm=69, sub=3), "waltz 110": dict(bpm=110, meter=3, bars=(8, 8, 8, 8, 8)), "drifting": dict(bpm=92, drift=.05), "no drums": dict(bpm=84, drums=False), "loose players": dict(bpm=96, jitter=.012), "one pick-up beat": dict(bpm=104, pickup=1), "drums stop": dict(bpm=120, bars=(4, 8, 8, 8, 8), gap=True), "slow threes, no drums": dict(bpm=72, sub=3, drums=False), "ballad 60, threes": dict(bpm=60, sub=3), "swing 128": dict(bpm=128, sub=3, bars=(4, 8, 8, 8, 8))}
def double(a, d):   # a steady pulse at exactly twice the written one is as good for the eye
    return np.sort(np.concatenate([a, (a[1:] + a[:-1]) / 2])) if d else a
def fscore(a, b, w):
    a, b = np.asarray(a), np.asarray(b); hit = sum(abs(a - t).min() < w for t in b) if len(a) else 0; good = sum(abs(b - t).min() < w for t in a) if len(a) else 0; return hit / len(b), good / max(1, len(a))
def check(name, stems=True):
    tr, B, D, X = song(**CASES[name])
    with tempfile.TemporaryDirectory() as f:
        mix = sum(tr.values()); k = .9 / abs(mix).max(); sf.write(f + "/s.wav", mix * k, S)
        if stems: [sf.write(f"{f}/{q}.wav", v * k, S) for q, v in tr.items()]
        d = sync.listen(f + "/s.wav", f if stems else None)
    B = double(B, d["bpm"] > 1.8 * CASES[name].get("bpm", 100)); D = double(D, d["bpm"] > 1.8 * CASES[name].get("bpm", 100)); rb, pb = fscore(d["beats"], B, .035); rd, pd = fscore(d["downbeats"], D, .05); er = [min(abs(np.array(d["beats"]) - t)) for t in B]; sx = np.array([q["start"] for q in d["sections"]]); xs = np.mean([abs(sx - t).min() < .6 * 60 / d["bpm"] * d["meter"] for t in X[1:]]); extra = len(sx) - len(X); drop = X[2]; m = [e for e in d["moments"] if abs(e["t"] - drop) < .04]
    ok = min(rb, pb) > .93 and min(rd, pd) > .85 and xs >= .75; print(f"{'ok  ' if ok else 'FAIL'} {name:22s} {'stems' if stems else 'mix  '} | beats found {rb * 100:3.0f}% right {pb * 100:3.0f}%, off by {np.median(er) * 1000:4.1f} ms | bars {rd * 100:3.0f}% {pd * 100:3.0f}% | sections {xs * 100:3.0f}% (+{extra}) | said {d['bpm']} x{d['meter']} sure {d['bar_sure']} | drop heard {m[0]['jump'] if m else None} dB", flush=True); return ok
def odd():
    """files that are not normal songs: they must give a clear message or a sane answer, never invented facts"""
    ok = []; f = tempfile.mkdtemp(); say = lambda n, good, x="": (ok.append(good), print(f"{'ok  ' if good else 'FAIL'} {n:34s} {x}", flush=True))
    def hear(tag, mix, stems=None, **k):
        g = os.path.join(f, tag); os.makedirs(g); sf.write(g + "/s.wav", mix, k.pop("rate", S)); [sf.write(f"{g}/{q}.wav", v, S) for q, v in (stems or {}).items()]
        try: return sync.listen(g + "/s.wav", g if stems else None, **k)
        except SystemExit as e: return str(e)
    d = hear("silent", np.zeros(20 * S)); say("silence", isinstance(d, str), d if isinstance(d, str) else "invented beats")
    tr, B, D, X = song(); m = sum(tr.values()); k = .9 / abs(m).max(); q = {a: v * k for a, v in tr.items()}
    d = hear("novoice", m * k, dict(q, vocals=np.random.default_rng(0).normal(size=len(m)) * 1e-4)); say("empty voice stem", d["curves"]["voice"] is None, "treated as an instrumental")
    late = {a: np.concatenate([np.zeros(1105), v])[:len(m)] for a, v in q.items()}; d = hear("late", m * k, late); say("stems 25 ms late", np.median([abs(np.array(d["beats"]) - t).min() for t in B]) < .005)
    d = hear("part", m * k, dict(drums=q["drums"], vocals=q["vocals"])); say("drums stem without the bass", min(fscore(d["beats"], B, .035)) > .93)
    tr, B, D, X = song(**CASES["waltz 110"]); m = sum(tr.values()); d = hear("first", m * .9 / abs(m).max(), first=float(D[9])); say("waltz with --first", d["meter"] == 3 and fscore(d["downbeats"], D, .05)[0] > .9)
    tr, B, D, X = song(bpm=120, bars=(4,), mood=("mid",), lead=0.); m = sum(tr.values())[:8 * S]; d = hear("loop", np.tile(m * .9 / abs(m).max(), 8)); say("unchanging loop", all(x["change"] < .45 for x in d["sections"][1:]), [x["change"] for x in d["sections"][1:]]); return ok
if __name__ == "__main__":
    if "odd" in sys.argv: R = odd(); print(sum(R), "of", len(R), "passed"); sys.exit(not all(R))
    a = [q for q in sys.argv[1:] if q != "mix"] or list(CASES); R = [check(c, "mix" not in sys.argv) for c in a]; print(sum(R), "of", len(R), "passed"); sys.exit(not all(R))
