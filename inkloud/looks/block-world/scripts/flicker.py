"""flicker and jumps, new look against old. Usage: python flicker.py <old graded> <new graded>"""
import os, sys, numpy as np; from PIL import Image; from multiprocessing import Pool
def L(p): return np.asarray(Image.open(p).convert("RGB").resize((216, 270), Image.BOX), np.float32)
if __name__ == "__main__":
    a, b = sys.argv[1:3]; F = sorted(f for f in os.listdir(b) if os.path.exists(os.path.join(a, f)))
    with Pool(5) as p: X, Y = np.array(p.map(L, [os.path.join(a, f) for f in F])), np.array(p.map(L, [os.path.join(b, f) for f in F]))
    for n, Z in (("old", X), ("new", Y)):
        f = np.abs(Z[1:-1] - (Z[:-2] + Z[2:]) / 2); d = np.abs(np.diff(Z, axis=0)).mean((1, 2, 3)); med = np.array([np.median(d[max(0, i - 4):i + 5]) for i in range(len(d))])
        print(n, "flicker mean", round(float(f.mean()), 3), "| worst frames", [(F[i + 1][1:5], round(float(f[i].mean()), 2)) for i in np.argsort(-f.mean((1, 2, 3)))[:6]], "| jumps", [(F[i + 1][1:5], round(float(d[i]), 1)) for i in np.where(d > 2.2 * med + 2)[0]])
