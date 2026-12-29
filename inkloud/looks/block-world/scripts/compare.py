"""before | after pairs. Usage: python compare.py <before folder> <after folder> <out.jpg> [frames per row] [height]"""
import os, sys; from PIL import Image, ImageDraw
a, b, o = sys.argv[1:4]; n = int(sys.argv[4]) if len(sys.argv) > 4 else 3; h = int(sys.argv[5]) if len(sys.argv) > 5 else 700
F = [f for f in sorted(os.listdir(b)) if f.endswith(".png") and os.path.exists(os.path.join(a, f))]; w = None; S = None
for i, f in enumerate(F):
    for j, d in enumerate((a, b)):
        im = Image.open(os.path.join(d, f)).convert("RGB"); w = im.width * h // im.height
        if S is None: S = Image.new("RGB", ((2 * w + 14) * n, (h + 6) * -(-len(F) // n)))
        im = im.resize((w, h), Image.LANCZOS); ImageDraw.Draw(im).text((8, 6), f"{'before' if j == 0 else 'after'} {int(f[1:5]) / 30:.2f}", fill="white"); S.paste(im, ((2 * w + 14) * (i % n) + j * w, (h + 6) * (i // n)))
S.save(o, quality=90)
