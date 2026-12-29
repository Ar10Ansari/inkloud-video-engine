"""Listens to a song: beats, bar starts, sections, drops, how strong every hit is, energy per frame -> sync.json
Usage: sync.py <song.wav|mp3> [stems folder] [-o sync.json] [--bpm N] [--meter 3|4] [--first SECONDS]
Stems may be drums/bass/other/vocals (best) or no_vocals/vocals. Without stems it still works, less surely.
--bpm, --meter and --first (time of any bar start) overrule the listener when a person knows better."""
import argparse, json, math, os, warnings, numpy as np, soundfile as sf, scipy.signal as ss, librosa
from scipy.ndimage import gaussian_filter1d as g1, maximum_filter1d as mx1, median_filter
from numba import njit
warnings.filterwarnings("ignore"); SR, HOP = 22050, 220; FR = SR / HOP

def read(p):
    y, s = sf.read(p, dtype="float32", always_2d=True); y = y.mean(1); return y, s
def stems_of(path, folder):
    y, s = read(path); n = len(y); out = {}
    for k in ("drums", "bass", "other", "vocals", "no_vocals"):
        for e in (".wav", ".flac", ".mp3"):
            p = os.path.join(folder or "", k + e)
            if folder and os.path.exists(p):
                q, r = read(p)
                if r != s: q = librosa.resample(q, orig_sr=r, target_sr=s)
                out[k] = np.pad(q, (0, max(0, n - len(q))))[:n]
    if all(k in out for k in ("drums", "bass", "other")): out["inst"] = out["drums"] + out["bass"] + out["other"]
    else: out["inst"] = out.get("no_vocals", y - out["vocals"] if "vocals" in out else y)
    out.pop("no_vocals", None)
    if len(out) > 1:   # stems made from an MP3 come out some 25 ms late; measure it against the song and cancel it
        w = min(n, 90 * s); a = max(0, n // 2 - w // 2); x, q = y[a:a + w:4], (out["inst"] + out.get("vocals", 0))[a:a + w:4]; c = ss.correlate(q, x, "full", "fft"); m = len(x) - 1; e = int(.25 * s / 4); k = int(np.argmax(c[m - e:m + e + 1])) - e
        if c[m + k] < .5 * np.linalg.norm(x) * np.linalg.norm(q): print("WARNING: these stems do not match this song")
        else:
            f = np.arange(-6, 7) + 4 * k; lag = int(f[np.argmax([float(np.dot((out["inst"] + out.get("vocals", 0))[max(0, a + j):a + j + w][:w - 40], y[a + max(0, -(a + j)):][:len((out["inst"] + out.get("vocals", 0))[max(0, a + j):a + j + w][:w - 40])])) for j in f])])
            if abs(lag) > s // 1000: print(f"stems were {1000 * lag / s:+.0f} ms off the song: corrected"); out = {q: (np.pad(v[lag:], (0, lag)) if lag > 0 else np.pad(v[:lag], (-lag, 0))) for q, v in out.items()}
    rms = lambda x: 10 * np.log10(np.percentile([np.mean(x[i:i + s // 10] ** 2) for i in range(0, max(1, n - s // 10), s // 10)], 95) + 1e-12)
    if rms(y) < -75: raise SystemExit("this file is silent")
    if "vocals" in out and rms(out["vocals"]) < rms(y) - 26: del out["vocals"]          # an instrumental: the voice stem holds only leftovers
    if rms(out["inst"]) < rms(y) - 26: out = {"inst": y, **({"vocals": out["vocals"]} if "vocals" in out else {})}   # voices only
    return y, s, out
def flux(y):
    """rise in loudness per frame: (all, below 150 Hz, middle, above 5 kHz); a neighbour-bin maximum keeps vibrato out"""
    M = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024, hop_length=HOP, n_mels=81, fmin=30, fmax=10000, power=1.0); f = librosa.mel_frequencies(n_mels=81, fmin=30, fmax=10000)
    L = np.log1p(M * 60 / max(1e-6, np.percentile(M, 99))); P = mx1(L, 3, axis=0); D = np.maximum(0, L[:, 2:] - P[:, :-2]); D = np.pad(D, ((0, 0), (2, 0)))
    return D.mean(0), D[f < 150].mean(0), D[(f >= 150) & (f < 5000)].mean(0), D[f >= 5000].mean(0)
def level(x, w):   # 0..1 against its own neighbourhood of w seconds, but never blowing silence up into beats
    n = int(w * FR); top = g1(mx1(x, n), n / 2); return np.clip(x / np.maximum(top, .25 * np.percentile(x, 98) + 1e-9), 0, 1)

@njit(cache=True)
def _walk(ob, no, T, tr, zone):
    """best path of (position in beat, beat length); returns the frames where beats start"""
    n, m = len(ob), len(T); off = np.zeros(m + 1, np.int64)
    for i in range(m): off[i + 1] = off[i] + T[i]
    N = off[m]; v = np.zeros(N); w = np.zeros(N); bp = np.zeros((n, m), np.int32); fr = np.zeros((n, m), np.int32)
    head = np.zeros(m, np.int64); score = np.zeros((m, 1)); buf = np.full(N, -np.log(N))
    for t in range(n):
        for j in range(m):   # a new beat of length j may follow any finished beat i
            best, bi = -1e18, 0
            for i in range(m):
                q = buf[off[i] + (T[i] - 1)] + tr[i, j]
                if q > best: best, bi = q, i
            w[off[j]] = best + ob[t]; bp[t, j] = bi
        for j in range(m):
            for p in range(1, T[j]): w[off[j] + p] = buf[off[j] + p - 1] + (ob[t] if p < zone[j] else no[t])
        for k in range(N): buf[k] = w[k]
    k = int(np.argmax(buf)); j = int(np.searchsorted(off, k, side="right") - 1); p = k - off[j]; t = n - 1; out = []
    while t >= 0:
        t0 = t - p
        if t0 < 0: break
        out.append(t0); i = bp[t0, j]; j = i; p = T[j] - 1; t = t0 - 1
    return np.array(out[::-1], dtype=np.int64)
def beats_of(act, bpm=None, lo=66., hi=148.):
    """one steady pulse the eye can follow (66 to 148 a minute; faster or slower music is counted in half or double)"""
    if bpm:
        while bpm < lo: bpm *= 2
        while bpm > hi: bpm /= 2
    a = act - act.mean(); n = int(2 ** math.ceil(math.log2(2 * len(a)))); ac = np.fft.irfft(abs(np.fft.rfft(a, n)) ** 2)[:int(FR * 8)]; ac = g1(ac / ac[0], 1.)
    T = np.arange(int(round(FR * 60 / hi)), int(round(FR * 60 / lo)) + 1)
    comb = np.array([sum(np.interp(t * k, np.arange(len(ac)), ac) * c for k, c in ((1, 1.), (2, .8), (3, .35), (4, .7), (.5, .35))) for t in T]); pr = np.exp(-.5 * (np.log2(60 * FR / T / 100) / .55) ** 2)
    pull = np.maximum(comb, .02) * pr
    if bpm: pull = np.exp(-.5 * ((60 * FR / T) / bpm - 1) ** 2 / .035 ** 2) + 1e-4
    pull = np.log(pull / pull.max() + 1e-3); tr = -90. * abs(T[None] / T[:, None] - 1); tr = tr - np.log(np.exp(tr).sum(1, keepdims=True)) + .8 * pull[None]
    p = np.clip(act, .03, .97); return _walk(np.log(p), np.log((1 - p) / 15), T.astype(np.int64), tr, np.maximum(1, T // 16).astype(np.int64))

def comes_back(act, low):
    """how well the music repeats after P frames and after two or three bars of it"""
    ac = 0.
    for x in (act, low): x = g1(x, 1.5); x = x - x.mean(); n = len(x); a = np.fft.irfft(abs(np.fft.rfft(x, 2 * n)) ** 2)[:n]; ac = ac + a / (a[0] + 1e-9) * n / np.maximum(1, n - np.arange(n))
    def at(q): i, w = int(round(q)), 1 + int(1.5 * math.sqrt(q / 50)); return max(0., float(ac[max(0, i - w):i + w + 1].max())) if i + w < .6 * len(ac) else 0.
    return lambda P: at(P) + max(at(2 * P) + at(4 * P), at(3 * P) + at(6 * P))
def pulse_of(act, low, bpm=None, drums=False):
    """songs that count in threes fool beat finders into a pulse 1.5 times too fast or slow. Rivals are tried; one wins only if it lands on stronger hits and the music repeats better at its length"""
    b = beats_of(act, bpm)
    if len(b) < 8: return b
    sal = mx1(act, 5) + 1.2 * mx1(low, 5); hit = lambda c: float(sal[c].mean())
    if not bpm:
        P = float(np.median(np.diff(b))); own = 60 * FR / P; back = comes_back(act, low); mine = back(P); best, top = b, hit(b) * 1.08
        for k in (2 / 3, 3 / 2):
            if back(P / k) <= mine: continue
            q = own * k; twice = q < 66; q = q * 2 if twice else q / 2 if q > 148 else q; c = beats_of(act, q)
            if len(c) < 8: continue
            v = max(hit(c[::2]), hit(c[1::2])) if twice else hit(c)
            if v > top: best, top = c, v
        b = best
    if drums:   # the whole pulse may sit on the off-beat; only a clean drum stem can tell
        c = b[:-1] + np.diff(b) // 2
        if hit(c) > 1.2 * hit(b): b = c
    return b
def agree(b, runs, act, low):
    """a stretch counted 4:3 or 3:2 against the rest of the song is nearly always a miscount, not a tempo change: count it again at the song's own speed"""
    if len(runs) < 2: return b
    own = lambda T: sum(b[j - 1] - b[i] for i, j, U, _ in runs if abs(U / T - 1) < .04); T0 = max((q[2] for q in runs), key=own); out = b.copy(); bad = [q for q in runs if min(abs(q[2] / T0 / k - 1) for k in (3 / 4, 4 / 3, 2 / 3, 3 / 2)) < .035]
    for i, j, T, _ in bad:
        near_ = [q[2] for q in runs if abs(q[2] / T0 - 1) < .04]; a, z_ = b[i], b[j - 1]; f0, f1 = int(a * FR), int(z_ * FR) + 1; back = comes_back(act[f0:f1], low[f0:f1]); U = max(near_, key=lambda q: back(q * FR))
        if back(U * FR) < .85 * back(T * FR): continue
        c = beats_of(act[max(0, f0 - 8):f1 + 8], 60 / U) / FR + max(0, f0 - 8) / FR
        if len(c) > 4: out = np.concatenate([out[out < c[0] - .4 * U], c, out[out > c[-1] + .4 * U]])
    return out
def lock(b, weigh):
    """machine-steady songs keep counting through a break. If the pulse slips by half or a third of a beat there, the longer, better supported count wins everywhere"""
    runs, i = [], 0
    while i < len(b) - 12:
        j = i + 12
        def fit(j): k = np.arange(j - i); T, c = np.polyfit(k, b[i:j], 1); return T, c, np.abs(b[i:j] - c - T * k)
        T, c, e = fit(j)
        if e.max() > .045: i += 1; continue
        while j < len(b) and abs(b[j] - (c + T * (j - i))) < .05: j += 1; T, c, e = fit(j)
        if j - i >= 16 and np.sqrt((e ** 2).mean()) < .018: runs.append([i, j, T, c])
        i = j
    if len(runs) < 2: return b, runs
    out = b.copy(); done = []; used = [False] * len(runs)
    for u, (i, j, T, c) in sorted(enumerate(runs), key=lambda q: q[1][0] - q[1][1]):   # longest first
        if used[u]: continue
        used[u] = True; same = [u]
        for step in (1, -1):
            v = u + step
            while 0 <= v < len(runs) and not used[v] and abs(runs[v][2] / T - 1) < .004: same.append(v); used[v] = True; v += step
        if len(same) < 2: continue
        lo, hi = runs[min(same)][0], runs[max(same)][1] - 1; a, z_ = b[lo], b[hi]; best = None
        for h in {round(q, 3) for v in same for q in (0., .5, 1 / 3, 2 / 3)}:   # one count for the whole stretch, tried from each phase
            for k in np.linspace(-.0025, .0025, 41):
                T_ = T * (1 + k); mid = c + T * round((j - i) / 2) + h * T; n0, n1 = math.ceil((a - mid) / T_ - .3), math.floor((z_ - mid) / T_ + .3); g = mid + T_ * np.arange(n0, n1 + 1); on = np.array([abs(g - t).min() < .035 for t in b[lo:hi + 1]]).mean(); v = on + .6 * weigh(g)
                if best is None or v > best[0]: best = (v, g, on)
        if best[2] > .45: done.append((a, z_, best[1]))
    for a, z_, g in done: out = np.concatenate([out[out < g[0] - .3 * np.diff(g).mean()], g, out[out > g[-1] + .3 * np.diff(g).mean()]])
    return np.sort(out), runs

def attack(env, r, t, before=.045, after=.045):
    """exact start of a hit: the steepest rise of the loudness near t"""
    i, j = max(1, int((t - before) * r)), int((t + after) * r); q = env[i - 1:j]
    if len(q) < 8: return t, 0.
    d = np.diff(q); k = int(np.argmax(d)); return (i + k) / r, float(d[k])
def fast_env(y, s):   # loudness every millisecond, in decibels above a floor
    n = s // 1000; m = len(y) // n; r = np.sqrt((y[:m * n].reshape(m, n) ** 2).mean(1)); r = np.convolve(r, np.ones(5) / 5, "same"); return g1(20 * np.log10(r + 10 ** (-50 / 20) * max(1e-9, np.percentile(r, 99.5))), 2.), s / n
def glide(t, firm):
    """beats with a clear hit stay on it; the ones between (quiet passages, held notes) are spaced evenly instead of chasing faint sounds"""
    n = len(t); firm = firm.copy()
    if n < 8 or firm.sum() < 4: firm[:] = True; keep = False
    else: keep = True
    D2 = np.diff(np.eye(n), 2, axis=0); D2 = D2.T @ D2
    for _ in range(3):   # a hit far from the even line is not the beat's own hit
        x = np.linalg.solve(np.diag(firm + 1e-6) + 2. * D2, firm * t + 1e-6 * t); far = firm & (abs(t - x) > .035)
        if not far.any(): break
        firm &= ~far
    return np.where(firm, t, x) if keep else x
def rank(x): return np.argsort(np.argsort(x)) / max(1, len(x) - 1)
def z(x): x = np.asarray(x, float); q = np.percentile(x, [25, 50, 75]); return np.clip((x - q[1]) / max(1e-9, q[2] - q[0], .3 * x.std()), -2, 3)
def db(y, s, hop=.02, win=.05):
    w = int(win * s); c = np.concatenate([[0], np.cumsum(y.astype(np.float64) ** 2)]); i = np.round(np.arange(0, len(y) / (hop * s)) * hop * s).astype(int); a, b = np.clip(i - w // 2, 0, len(y)), np.clip(i + w // 2, 0, len(y)); return 10 * np.log10((c[b] - c[a]) / np.maximum(1, b - a) + 1e-10)

def bars_of(D, meters, stay=3.):
    """which beat is number one. Follows the evidence, and may slip only when the song really adds or drops a beat"""
    best = None
    for m in meters:
        n = len(D); E = np.full((n, m), 0.); E[:, 0] = D * (m - 1) / m; E[:, 1:] = -D[:, None] / m
        v = E[0].copy(); B = np.zeros((n, m), int)
        for i in range(1, n):
            step = np.roll(v, 1); jump = v.max() - stay; B[i] = np.where(step >= jump, (np.arange(m) - 1) % m, int(np.argmax(v))); v = np.maximum(step, jump) + E[i]
        p = int(np.argmax(v)); P = np.zeros(n, int)
        for i in range(n - 1, -1, -1): P[i] = p; p = B[i][p]
        one = P == 0; other = [D[P == q].mean() if (P == q).any() else 0. for q in range(1, m)]; gain = D[one].mean() - np.mean(other); sure = (D[one].mean() - max(other)) / (D.std() / math.sqrt(max(1, one.sum())) + 1e-9)
        best = max(best or (-9,), (gain * (1. if m == 4 else .82), m, tuple(P), sure))
    return best[1], np.array(best[2]), float(best[3])

def listen(path, folder=None, bpm=None, meter=None, first=None):
    y, s, st = stems_of(path, folder); lo = {k: librosa.resample(v, orig_sr=s, target_sr=SR) for k, v in st.items()}; mix = librosa.resample(y, orig_sr=s, target_sr=SR); dur = len(y) / s
    F, Fl, Fm, Fh = flux(lo["inst"]); act = level(F, 4.)
    if "drums" in lo and np.sqrt((lo["drums"] ** 2).mean()) > .08 * np.sqrt((mix ** 2).mean()): d = flux(lo["drums"]); act = np.maximum(.75 * act, level(d[0], 4.)); Fl = np.maximum(Fl, d[1]); drum = d
    else: drum = (F, Fl, Fm, Fh)
    quiet = db(st["inst"], s, HOP / SR, .1)[:len(act)]; Lq = len(quiet); act = act[:Lq] * np.clip((quiet - (np.percentile(quiet, 95) - 48)) / 12, 0, 1)
    if act.max() < .05: raise SystemExit("no pulse found: the music has no clear hits")
    lw = level(Fl[:len(act)], 4.); b = pulse_of(act, lw, bpm, drum[0] is not F) / FR
    har = lo["other"] + lo.get("bass", 0) if "other" in lo else lo["inst"]; C = librosa.feature.chroma_stft(y=har, sr=SR, hop_length=HOP, n_fft=4096); cc = C / (np.linalg.norm(C, axis=0) + 1e-9); turn = np.zeros(len(act)); k = int(.18 * FR); cs = np.cumsum(np.pad(cc, ((0, 0), (1, 0))), 1)
    for i in range(k + 3, min(len(act), C.shape[1]) - k - 6): p_, q_ = cs[:, i - 2] - cs[:, i - 2 - k], cs[:, i + 5 + k] - cs[:, i + 5]; turn[i] = 1 - p_ @ q_ / (np.linalg.norm(p_) * np.linalg.norm(q_) + 1e-9)
    turn = turn / (np.percentile(turn, 98) + 1e-9); sal = mx1(turn, 5) + mx1(lw, 5); weigh = lambda g: float(sal[np.clip((g * FR).astype(int), 0, len(sal) - 1)].mean()); b, runs = lock(b, weigh)
    if not bpm:
        b1 = agree(b, lock(b, weigh)[1], act, lw)
        if len(b1) != len(b): b, runs = lock(b1, weigh)
    runs = lock(b, weigh)[1]
    if first is not None and len(b) > 2:
        gap = first - b[int(np.argmin(abs(b - first)))]
        if abs(gap) > .2 * np.median(np.diff(b)) and b[0] - 1 <= first <= b[-1]: b = b + gap
    # ---- hits: every audible attack, timed to the millisecond on the full-rate sound
    ei, r = fast_env(st["inst"], s); src = [("inst", ei)] + [(k, fast_env(st[k], s)[0]) for k in ("drums",) if k in st]
    n = len(act); pk = ss.find_peaks(act, height=.10, distance=int(.07 * FR), prominence=.07)[0]; H = []
    for i in pk:
        t = i / FR; c = [attack(e, r, t) for _, e in src]; tt, up_ = max(c, key=lambda q: q[1]); w = slice(max(0, i - 3), i + 4); l, m_, h = drum[1][w].max(), drum[2][w].max(), drum[3][w].max(); H.append([tt, F[w].max() + .7 * Fl[w].max(), l, m_, h, up_])
    H = np.array(H) if H else np.zeros((0, 6)); H = H[np.argsort(H[:, 0])]
    if len(H): H = H[np.concatenate([[True], np.diff(H[:, 0]) > .03])]
    pw = np.array([10 ** (db(y[int(t * s):int((t + .12) * s)], s, .12, .24)[0] / 20) if t < dur - .15 else 0 for t in H[:, 0]]) if len(H) else np.zeros(0)
    force = (.65 * rank(H[:, 1]) + .35 * rank(pw)) if len(H) else np.zeros(0)
    # ---- beats sit on the real attack when there is one, else on the pulse
    if len(b) > 2:
        per = np.median(np.diff(b)); d = [(H[k, 0] - t) if len(H) and abs(H[(k := int(np.argmin(abs(H[:, 0] - t)))), 0] - t) < .055 else np.nan for t in b]; d = np.array(d); med = np.nanmedian(d) if np.isfinite(d).any() else 0.; d = np.where(abs(d - med) < .026, d, np.nan); got = np.isfinite(d); b = np.where(got, b + np.where(got, d, 0), b + med); clear = max(1.2, .5 * np.percentile(H[:, 5], 75)) if len(H) else 9.; rise = np.array([H[k, 5] if len(H) and abs(H[(k := int(np.argmin(abs(H[:, 0] - t)))), 0] - t) < .004 else 0. for t in b]); b = glide(b, rise >= clear); b = np.unique(np.round(b[(b >= 0) & (b < dur)], 4)); b = b[np.concatenate([[True], np.diff(b) > .5 * per])]
    hit_at = lambda t: len(H) and abs(H[:, 0] - t).min() < .055
    while len(b) and not hit_at(b[-1]): b = b[:-1]      # no pulse where the song has not begun or has rung out
    while len(b) and not hit_at(b[0]): b = b[1:]
    near = lambda x, t, w=.045: float(x[max(0, int((t - w) * FR)):int((t + w) * FR) + 1].max(initial=0))
    if len(b) < 8: raise SystemExit("too short or no pulse found: needs at least eight beats")
    # ---- bar starts: bass and chord changes and low hits fall on one, the snare does not
    Cb = librosa.feature.chroma_stft(y=ss.sosfilt(ss.butter(4, 260, "low", fs=SR, output="sos"), lo.get("bass", lo["inst"])).astype(np.float32), sr=SR, hop_length=HOP, n_fft=8192, tuning=0)
    def mean(X, a, e): a = min(int(max(0, a) * FR), X.shape[1] - 1); e = int(e * FR); return X[:, a:max(a + 1, e)].mean(1)
    def change(X, t, w): p, q = mean(X, t - w, t - .03), mean(X, t + .05, t + w); return 1 - float(p @ q / (np.linalg.norm(p) * np.linalg.norm(q) + 1e-9))
    p2 = per * 2; har_, bas_ = np.array([change(C, t, per) + change(C, t, p2) for t in b]), np.array([change(Cb, t, per) + .5 * change(Cb, t, p2) for t in b]); low, top, on = (np.array([near(x, t) for t in b]) for x in (Fl, drum[3] + .6 * drum[2], F))
    D = .9 * z(har_) + .7 * z(bas_) + .6 * z(low) + .3 * z(on) - .35 * z(top - low); D = D - D.mean(); D /= D.std() + 1e-9
    Lb = db(y, s); e_ = lambda a, z_: 10 * np.log10(np.mean(10 ** (Lb[max(0, int(a * 50)):max(1, int(z_ * 50))] / 10)) + 1e-10); ju = np.array([e_(t, t + p2) - e_(t - p2, t - .03) if t > p2 else 0. for t in b]); D = D + .3 * np.clip(ju - 5, 0, 5) * (ju >= mx1(ju, 7))
    if first is not None:
        if not meter: meter = bars_of(D, [4, 3])[0]
        D = D * .02; D[int(np.argmin(abs(b - first)))] += 60
    m, pos, sure = bars_of(D, [meter] if meter else [4, 3]); downs = b[pos == 0]
    if first is not None: sure = 99.
    # ---- loudness
    L, Lv = db(y, s), db(st["vocals"], s) if "vocals" in st else None; g = lambda t: int(np.clip(t * 50, 0, len(L) - 1))
    ref = np.percentile(L, 95); pwr = lambda a, e, X=L: 10 * np.log10(np.mean(10 ** (X[g(max(0, a)):max(g(max(0, a)) + 1, g(e))] / 10)) + 1e-10)
    voice = lambda a, e: float((Lv[g(a):max(g(a) + 1, g(e))] > np.percentile(Lv, 95) - 24).mean()) if Lv is not None else 0.
    lev = {k: db(st[k], s) for k in ('drums', 'bass') if k in st}
    # ---- sections: where harmony, colour and loudness of whole bars change together
    ed = np.concatenate([downs, [min(dur, downs[-1] + m * per)]]); nb = len(downs); mf = librosa.feature.mfcc(y=mix, sr=SR, hop_length=HOP, n_mfcc=13)[1:]
    X = np.stack([np.concatenate([mean(C, a, e) / (np.linalg.norm(mean(C, a, e)) + 1e-9) * 1.6, mean(mf, a, e) / 22, [max(-24, pwr(a, e, v) - np.percentile(v, 95)) / 9 for v in lev.values()], [max(-40, pwr(a, e) - ref) / 5, voice(a, e)]]) for a, e in zip(ed[:-1], ed[1:])])
    X = X - np.median(X, 0); S = -np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1)); nov = np.zeros(nb)
    for w in (2, 4, 8):
        for i in range(1, nb):
            a, e = max(0, i - w), min(nb, i + w); k = min(i - a, e - i)
            if k < min(w, 2): continue
            a, e = i - k, i + k; nov[i] += (S[a:i, a:i].mean() + S[i:e, i:e].mean() - 2 * S[a:i, i:e].mean()) / 3 * min(1, k / w)
    jump = np.array([pwr(t, t + max(1.6, m * per)) - pwr(t - max(1.2, .75 * m * per), t - .04) if t > .5 else 0. for t in downs]); score = nov / max(np.percentile(nov, 95), 3.0) + .5 * np.clip(abs(jump) / 6, 0, 1); score[0] = 0
    cut = [i for i in ss.find_peaks(np.pad(score, 1), distance=3, height=max(.45, np.percentile(score, 72)))[0] - 1 if 2 <= i <= nb - 2]; idx = [0] + cut + [nb]
    step = np.array([np.linalg.norm(X[i:i + 2].mean(0) - X[max(0, i - 2):i].mean(0)) if i else 0. for i in range(nb)])   # put each border on the exact bar where most changes
    idx = [0]
    for i in cut: k = max(range(max(1, i - 2), min(nb - 1, i + 3)), key=lambda q: step[q] / (np.percentile(step, 95) + 1e-9) + .9 * np.clip(abs(jump[q]) / 6, 0, 1) + .12 * (q == i)); idx += [k] if k - idx[-1] >= 2 else []
    idx.append(nb)
    # how much each bar comes back later or earlier (four bars at a time): choruses and hooks repeat
    Q = np.stack([np.concatenate([X[min(nb - 1, i + k)][:12] for k in range(4)]) for i in range(nb)]); Q /= np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9; R = Q @ Q.T; rep = np.array([np.sort(np.where(abs(np.arange(nb) - i) >= 4, R[i], -1))[-3:].mean() for i in range(nb)])
    lv = np.array([pwr(a, e) for a, e in zip(ed[:-1], ed[1:])]); vo = np.array([voice(a, e) for a, e in zip(ed[:-1], ed[1:])]); loud01 = np.clip((lv - (ref - 18)) / 18, 0, 1); hook = .45 * loud01 + .25 * rank(rep) + .30 * vo; secs, names = [], []
    for i, j in zip(idx[:-1], idx[1:]):
        c = X[i:j].mean(0); k = next((q for q, e in enumerate(names) if np.linalg.norm(c - e) < 1.15), None)
        if k is None: names.append(c); k = len(names) - 1
        secs.append(dict(start=round(float(ed[i]), 3), end=round(float(ed[j]), 3), name="ABCDEFGHIJKLMNOPQRSTUVWXYZ"[k % 26], bars=int(j - i), loud=round(float(loud01[i:j].mean()), 2), voice=round(float(vo[i:j].mean()), 2), hook=round(float(hook[i:j].mean()), 2), change=round(float(min(1, max(score[max(0, i - 2):i + 3]) / 1.5)), 2) if i else 1.))
    # ---- one list of moments: beats and off-beat hits, each with what a director needs to know
    sec_at = {x["start"]: x["change"] for x in secs[1:]}; E = []
    def feel(t):
        return dict(jump=round(float(pwr(t, t + 1.8) - pwr(t - 1.4, t - .04)), 1) if t > .4 else 0., hush=round(float(np.clip(pwr(t - 1.9, t - .5) - pwr(t - .32, t - .04), 0, 30)), 1) if t > 1 else 0., sung=round(voice(t - .06, t + .02), 2))
    used = set()
    for i, t in enumerate(b):
        k = int(np.argmin(abs(H[:, 0] - t))) if len(H) else -1; ok = k >= 0 and abs(H[k, 0] - t) < .03; used |= {k} if ok else set()
        E.append(dict(t=round(float(t), 3), beat=int(pos[i]) + 1, force=round(float(force[k]) if ok else 0., 3), kind=kind(H[k]) if ok else "none", section=sec_at.get(round(float(t), 3), 0.), **feel(t)))
    for k in range(len(H)):
        if k not in used and force[k] > .55: E.append(dict(t=round(float(H[k, 0]), 3), beat=0, force=round(float(force[k]), 3), kind=kind(H[k]), section=0., **feel(H[k, 0])))
    E.sort(key=lambda e: e["t"]); iv = np.diff(b)
    for e in E:   # how far this stretch can be trusted to have a real pulse (free intros, long held notes)
        k = int(np.searchsorted(b, e["t"])); q = iv[max(0, k - 4):k + 4]; w = b[max(0, k - 4):k + 5]; e["pulse"] = round(float(np.clip(1.4 - 8 * np.std(q) / np.median(iv), 0, 1) * min(1, .4 + 1.2 * np.mean([hit_at(t) for t in w]))), 2)
    f = np.arange(int(dur * 30)) / 30
    def curve(X, span=30.): top_ = np.percentile(X, 97); q = np.clip((np.interp(f, np.arange(len(X)) / 50, X) - top_ + span) / span, 0, 1); return [round(float(v), 3) for v in g1(q, 1.2)]
    cur = dict(loud=curve(db(y, s, .02, .12)), low=curve(db(ss.sosfilt(ss.butter(4, 150, "low", fs=s, output="sos"), st["inst"]), s, .02, .08)), voice=curve(db(st["vocals"], s, .02, .08)) if "vocals" in st else None)
    iv = np.diff(b); return dict(dur=round(dur, 3), bpm=round(60 / float(np.median(iv)), 2), tempos=[[round(float(b[min(i, len(b) - 1)]), 2), round(60 / T, 2)] for i, _, T, _ in runs], steady=round(float(1 - min(1, np.median(abs(iv - np.median(iv))) / np.median(iv) * 8)), 2), meter=int(m), bar_sure=round(sure, 1), stems=sorted(k for k in st if k != "inst"), beats=[round(float(t), 3) for t in b], downbeats=[round(float(t), 3) for t in downs], bars=dict(hook=[round(float(q), 3) for q in hook], again=[round(float(q), 3) for q in rep]), sections=secs, moments=E, curves=dict(fps=30, **cur))
def kind(h):
    l, m, t = h[2:5]; q = l + m + t + 1e-9; return "low" if l / q > .45 else "snap" if t / q > .30 and l / q < .30 else "tick" if t / q > .45 else "tone"
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("song"); p.add_argument("stems", nargs="?"); p.add_argument("-o", default=None); p.add_argument("--bpm", type=float); p.add_argument("--meter", type=int, choices=(3, 4)); p.add_argument("--first", type=float); a = p.parse_args()
    d = listen(a.song, a.stems, a.bpm, a.meter, a.first); o = a.o or os.path.join(os.path.dirname(os.path.abspath(a.song)), "sync.json"); json.dump(d, open(o, "w"))
    print(f"{d['dur']:.0f} s | {d['bpm']} beats a minute, steadiness {d['steady']} | {d['meter']} beats to a bar, certainty {d['bar_sure']} {'(good)' if d['bar_sure'] > 4 else '(weak: check by ear, use --first)' if d['bar_sure'] < 2 else '(fair)'} | stems: {', '.join(d['stems']) or 'none'}")
    for q in d["sections"]: print(f"  {q['start']:7.2f} to {q['end']:7.2f}  {q['name']}  {q['bars']:2d} bars  loud {q['loud']:.2f}  voice {q['voice']:.2f}  hook {q['hook']:.2f}  change {q['change']:.2f}")
    print("strongest:", [(e["t"], e["kind"], e["force"], f"{e['jump']:+.0f} dB") for e in sorted(d["moments"], key=lambda e: -(e["force"] + max(0, e["jump"]) / 10 + e["section"] * .5))[:10]])
