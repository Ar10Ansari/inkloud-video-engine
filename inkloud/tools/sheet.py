"""Frames side by side in one picture.   python scripts/sheet.py DIR OUT.jpg [columns] [width] [frames] [--fps N]      frames: 0-120  0-120:4  3,17,40-44
Reads any names that hold a number (00001.png, f0001.png). The shape comes from the first picture, the frame rate from --fps, else inkloud.json, else 30."""
import json,os,re,sys
from PIL import Image,ImageDraw,ImageFont
HERE=os.path.dirname(os.path.abspath(__file__))
def number(f):
    """frame number: the longest run of digits in the name, the last one if two are as long"""
    q=re.findall(r'\d+',os.path.splitext(os.path.basename(f))[0]); return int(max(reversed(q),key=len)) if q else None
def pictures(d):
    """[(number, path)] in frame order; names without a number are counted"""
    if not os.path.isdir(d): sys.exit(f'STOP: no such folder: {d}')
    F=[f for f in sorted(os.listdir(d)) if re.search(r'\.(png|jpe?g|webp)$',f,re.I) and '.tmp' not in f]
    if not F: sys.exit(f'STOP: no pictures in {d}')
    return sorted((i if number(f) is None else number(f),os.path.join(d,f)) for i,f in enumerate(F))
def rate(A):
    """takes --fps N out of the arguments A; else fps in inkloud.json of the reel; else 30"""
    if '--fps' in A:
        i=A.index('--fps')
        try: v=float(A[i+1]); del A[i:i+2]; assert v>0; return v
        except (IndexError,ValueError,AssertionError): sys.exit('STOP: --fps needs a number, like --fps 24')
    for p in (os.path.join(HERE,'..','inkloud.json'),os.path.join(HERE,'inkloud.json')):
        if os.path.exists(p):
            with open(p,encoding='utf8') as f: v=json.load(f).get('fps')
            if v: return float(v)
    return 30.
def chosen(q):
    """a set of frame numbers out of 0-120:4,200"""
    S=set()
    for x in filter(None,q.split(',')):
        m=re.fullmatch(r'(\d+)(?:-(\d+)(?::(\d+))?)?',x)
        if not m: sys.exit(f'STOP: cannot read the frames "{x}". Write 0-120, 0-120:4 or 3,17,40')
        a,b,s=m.groups(); S|=set(range(int(a),int(b or a)+1,int(s or 1)))
    return S
if __name__=='__main__':
    A=sys.argv[1:]; fps=rate(A)
    if len(A)<2: sys.exit(__doc__)
    d,out=A[:2]; q=[x for x in A[2:] if re.search('[-,:]',x)]; n=[int(x) for x in A[2:] if x.isdigit()]; F=pictures(d)
    if q: S=chosen(','.join(q)); F=[f for f in F if f[0] in S]
    if not F: sys.exit(f'STOP: none of these frames are in {d}')
    c=min(n[0] if n else 4,len(F)); w=n[1] if len(n)>1 else 400; W,H=Image.open(F[0][1]).size; h=round(w*H/W); r=-(-len(F)//c); font=ImageFont.load_default(max(11,w//22))
    if r*h>65000 or c*w>65000: sys.exit(f'STOP: {len(F)} pictures do not fit on one sheet. Give a range with a step, like {F[0][0]}-{F[-1][0]}:{max(2,r*h//20000)}')
    S=Image.new('RGB',(c*w,r*h))
    for i,(k,f) in enumerate(F):
        im=Image.open(f).convert('RGB').resize((w,h),Image.LANCZOS); ImageDraw.Draw(im).text((6,4),f'f{k}  {k/fps:.2f} s',fill=(120,255,120),font=font,stroke_width=2,stroke_fill=(0,0,0)); S.paste(im,(i%c*w,i//c*h))
    os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True); S.save(out,quality=88); print(f'{out}: {len(F)} pictures, {S.width}x{S.height}')
