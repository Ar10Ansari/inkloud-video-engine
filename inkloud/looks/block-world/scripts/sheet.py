import sys, os; from PIL import Image, ImageDraw
d, out = sys.argv[1:3]; cols = int(sys.argv[3]) if len(sys.argv) > 3 else 6; fs = sorted(f for f in os.listdir(d) if f.endswith(".png")); w = 324; q = Image.open(os.path.join(d, fs[0])).size; h = w * q[1] // q[0]
S = Image.new("RGB", (cols * w, -(-len(fs) // cols) * h))
for i, f in enumerate(fs):
    im = Image.open(os.path.join(d, f)).convert("RGB").resize((w, h), Image.LANCZOS); ImageDraw.Draw(im).text((5, 4), f"{int(f[1:5]) / 30:.2f}", fill="yellow"); S.paste(im, (i % cols * w, i // cols * h))
S.save(out, quality=88)
