"""Cut every lyric word as standing card letters -> work/sheets/words.json"""
import json,os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from cut import *
from PIL import ImageFont
J=json.load(open('audio/reel.json')); out=[]
def width(t,h): 
    f=ImageFont.truetype(os.environ.get('PAPER_FONT','palab.ttf'),int(h*S/.70)); return sum(h*.42 if c==' ' else f.getlength(c)/S+h*.055 for c in t)
cache={}
def glyph(ch,h):
    k=(ch,h)
    if k in cache: return cache[k]
    f=ImageFont.truetype(os.environ.get('PAPER_FONT','palab.ttf'),int(h*S/.70)); w=f.getlength(ch)/S; c=Canvas(-20,-int(h*.45),int(w)+24,int(h*1.35)); im=Image.new('1',(c.w,c.h)); ImageDraw.Draw(im).text((20*S,c.y1*S),ch,font=f,fill=1,anchor='ls'); m=np.array(im)
    g=grow(m,4.2)
    if ch not in ',': g&=np.arange(c.h)[:,None]<=(c.y1+2)*S
    cache[k]=(w,trace(m,c,1.0,.06),trace(g,c,1.0,.06)); return cache[k]
for ci,c in enumerate(J['cards']):
    for ri,r in enumerate(c):
        t=' '.join(w['t'] for w in r); H=150 if len(c)==1 else (92 if ri==0 else 104); LIM=(900 if ri==0 else 950); h=H
        while width(t,h)>LIM: h-=2
        x=-width(t,h)/2
        for w in r:
            L=[]
            for ch in w['t']: gw,a,b=glyph(ch,h); L.append(dict(x=round(x,2),w=gw,face=a,back=b,ch=ch)); x+=gw+h*.055
            x+=h*.42; out.append(dict(card=ci,row=ri if len(c)>1 else 1,t=w['t'],s=w['s'],e=w['e'],h=h,letters=L))
        print(ci,ri,t,h)
json.dump(out,open('work/sheets/words.json','w'))
