"""Finds frames that change much more than their neighbours, frozen, black and missing frames.   python scripts/pops.py DIR [--fps N]
Works on any folder of numbered pictures. With audio/reel.json it also names the nearest word start; without it it just leaves that out."""
import json,os,sys,numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from sheet import HERE,pictures,rate
A=sys.argv[1:]; fps=rate(A)
if len(A)!=1: sys.exit(__doc__)
F=pictures(A[0]); n=[k for k,_ in F]; W,H=Image.open(F[0][1]).size; size=(216,round(216*H/W)); d=[]; dark=[]; odd=[]; last=None
def small(f):
    with Image.open(f) as im: return im.size,np.asarray(im.convert('L').resize(size))
for (k,_),(wh,a) in zip(F,ThreadPoolExecutor(6).map(small,[f for _,f in F])):
    if wh!=(W,H): odd.append(k)
    a=a.astype(np.float32)
    if a.mean()<4: dark.append(k)
    if last is not None: d.append(np.abs(a-last).mean())
    last=a
if len(F)<3: sys.exit(f'STOP: {len(F)} pictures are too few to compare')
d=np.array(d); gap=np.diff(n); step=int(np.median(gap)); words=[]; p=os.path.join(HERE,'..','audio','reel.json')
if os.path.exists(p):
    with open(p,encoding='utf8') as f: words=[w['s'] for w in json.load(f).get('words',[])]
short=lambda q: f"{', '.join(map(str,q[:20]))}{f' ... {len(q)} in all' if len(q)>20 else ''}" if q else 'none'
print(f"frames {len(F)}"+(f' (every {step}th)' if step>1 else '')+f", {fps:g} a second | missing: {short([m for a,b in zip(n,n[1:]) for m in range(a+step,b,step)] if step else [])} | same as the one before: {short([n[i+1] for i in range(len(d)) if d[i]<.002])} | very dark: {short(dark)}"+(f' | OTHER SIZE: {short(odd)}' if odd else ''))
found=0
for i in range(len(d)):
    m=np.median(d[max(0,i-5):i+6])
    if gap[i]==step and d[i]>1.5 and d[i]>2.4*m:
        t=n[i+1]/fps; found+=1; print(f'f{n[i+1]} {t:.2f}s change {d[i]:.1f} (x{d[i]/max(m,.01):.1f})'+(f' nearest word {min(words,key=lambda q:abs(q-t)):.2f}s' if words else ''))
if not found: print('no sudden changes')
