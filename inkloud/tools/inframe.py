"""Can every word be read, and does the camera jump?     python scripts/inframe.py [audio/boxes.json] [--table]
Reads audio/boxes.json, which the look's scripts/boxes.py makes with Blender and without rendering. Exit code 1 if there is a fault.
Judges only where words stand, not focus, light or contrast: still look at the pictures."""
import json,os,sys,numpy as np
# ---- all limits; shares are of the picture's width or height, times are seconds
SAFE={'9x16':(.04,240/1920,.96,1590/1920),'4x5':(.04,.04,.96,.96),'16x9':(.05,.05,.95,.95)}      # left, top, right, bottom
BUTTONS={'9x16':(930/1080,1070/1920),'4x5':(930/1080,785/1350)}      # Instagram's buttons, about: right of this and below that
SLACK=.005        # over the safe edge by less than this does not count
CAP=.026          # capitals at least this high (of the picture's height); the middle value of its sung time counts
FAST=.35          # a word that moves more than this many of its own cap heights in one 1/30 s is smeared
STILL=.15         # it needs at least this long ready, whole, uncovered and not smeared (or 60 % of its sung time, if that is shorter)
HIDE=.20          # covered: at least this share of the points on the word, about one letter in five
BAD=.10           # a word may be outside or hidden for this long before it counts
LATE,EARLY=.20,.20     # ready this long after its sung start; gone this long before its sung end
HOLD=3.           # a long held word need not stand longer than this
JUMP,FLOOR=3.5,.03     # camera: the picture moves so many times more than in the frames beside it, and at least so far (share of the picture)
def judge(D):
    fps,step=D['fps'],D['step']; w,h=D['size']; q=w/h; form='9x16' if q<.65 else '4x5' if q<1.2 else '16x9'; S=SAFE[form]; first,last=(f/fps for f in D['frames']); dt=step/fps; out=[]; table=[]; notes=[]; starts=sorted(x['s'] for x in D['words'] if x['s'] is not None)
    for i,x in enumerate(D['words']):
        s,e=x['s'],x['e']; sung=s is not None; name=f"{x['t']} (card {x['card']+1})"; say=lambda t,k,m:out.append((t,name,k,m))
        if sung and (e<first or s>last): continue
        if sung: e=min([e,s+HOLD]+[q for q in starts if q>s][:1])      # nor longer than until the next word
        A=np.array([r[:8] for r in x['rows']],float).reshape(-1,8); W=np.minimum(np.diff(A[:,0],append=1e9),step)/fps; F,x0,y0,x1,y1,cap,ready,hid=A.T; t=F/fps
        if not (ready>0).any():
            if sung: say(s,'never shown',f"sung {s:.2f} to {e:.2f} s, but never stands ready in the picture")
            else: notes.append(f'{name}: no sung time found, and not shown in the measured seconds')
            continue
        if not sung: s,e=t[ready>0][0],t[ready>0][-1]
        on=(ready>0)&(t>=s-dt-1e-6)&(t<=max(e,s+dt)+1e-6); mv=np.full(len(F),np.inf); d=np.diff(F)
        if len(F)>1: v=np.hypot(np.diff((x0+x1)/2)*q,np.diff((y0+y1)/2))/d; v=np.where(d<=step*1.01,v,np.inf); mv=np.minimum(np.r_[np.inf,v],np.r_[v,np.inf])      # share of the height per frame; the calmer side counts
        if not on.any():
            g=t[ready>0]; say(s,'gone too early' if g.max()<s else 'comes too late',f"sung {s:.2f} to {e:.2f} s but stands {g.min():.2f} to {g.max():.2f} s"); continue
        off=np.stack([-x0,-y0,x1-1,y1-1],1).max(1); saf=np.stack([S[0]-x0,S[1]-y0,x1-S[2],y1-S[3]],1); side=('left','top','right','bottom'); C=np.median(cap[on]); smear=mv/cap*1. ; out_=on&(off>.002); saf_=on&(saf.max(1)>SLACK)
        for bad,k,over in ((out_,'outside the picture',np.stack([-x0,-y0,x1-1,y1-1],1)),(saf_&~out_&(W[out_].sum()<=BAD+1e-6),'outside the safe area',saf)):
            T=W[bad].sum()
            if T>BAD+1e-6: j=np.where(bad)[0][over[bad].max(1).argmax()]; say(t[bad][0],k,f"{side[over[j].argmax()]}, by {100*over[j].max():.1f} % at {t[j]:.2f} s; {T:.2f} s in all")
        bad=on&(hid>=HIDE); T=W[bad].sum(); by=[r[8] for r,b in zip(x['rows'],bad) if b and r[8]]
        if T>BAD+1e-6: say(t[bad][0],'covered',f"{100*hid[bad].max():.0f} % hidden by {max(set(by),key=by.count) if by else '?'}, {T:.2f} s in all")
        if form in BUTTONS:
            bx,by_=BUTTONS[form]; deep=np.minimum(x1-bx,y1-by_); bad=on&(deep>SLACK); T=W[bad].sum()
            if T>BAD+1e-6: j=np.where(bad)[0][deep[bad].argmax()]; say(t[bad][0],"under Instagram's buttons",f"{100*(x1[j]-bx):.1f} % of the width too far right at {t[j]:.2f} s; {T:.2f} s in all")
        if C<CAP:
            m=f"capitals {100*C:.2f} % of the height, needs {100*CAP:.2f} %"
            if sung: say(s,'too small',m)
            else: notes.append(f'{name}: not sung; {m}')
        good=(ready>0)&(t>=s-.15)&(off<=.002)&(hid<HIDE)&(smear<=FAST); T=W[good].sum(); need=min(STILL,.6*max(e-s,dt))
        if T<need-1e-6 and not any(n==name and a>=s-.2 and k in('outside the picture','covered') for a,n,k,_ in out): say(s,'moves too fast to read',f"readable for {T:.2f} s, needs {need:.2f} s; it moves {np.median(smear[on]):.1f} cap heights a frame")
        g=t[(ready>0)&(t>=s-.5)]; end=min(e,last)
        if sung and g[0]-s>LATE: say(s,'comes too late',f"sung at {s:.2f} s, ready at {g[0]:.2f} s")
        if sung and end-g[g<=end+dt].max()>EARLY+dt: say(g.max(),'gone too early',f"gone {end-g[g<=end+dt].max()-dt:.2f} s before its sung end at {e:.2f} s")
        table.append((x['t'],s,e,g[0],g.max(),100*C,float(np.median(smear[on])),100*off[on].max(),100*saf[on].max(),100*hid[on].max(),T))
    K=D['camera']; f=np.array([k[0] for k in K]); m=np.array([np.nan if k[4] is None or k[4]<0 else k[4] for k in K],float); gap=np.diff(f,prepend=f[0]-1); look=[]; place=[]
    for i in range(1,len(K)):
        if np.isnan(m[i]):
            if K[i][4] is not None: continue
            if place and f[i]-place[-1][1]<=4*step: place[-1][1]=f[i]
            else: place.append([f[i],f[i]])
            continue
        near=np.r_[m[max(1,i-3):i],m[i+1:i+4]]; near=near[~np.isnan(near)]; side=np.r_[m[max(1,i-1):i],m[i+1:i+2]]; side=side[~np.isnan(side)]
        if len(near)<3 or not len(side) or m[i]*gap[i]<=FLOOR or m[i]<=JUMP*np.median(near): continue
        if gap[max(1,i-1):i+2].max()==1:      # every frame measured: a quick move gathers speed and slows down, a jump does not
            if m[i]>JUMP*side.max(): out.append((f[i]/fps,'camera','jump',f"the picture moves {100*m[i]:.1f} % in one frame, {100*side.max():.1f} % in the frames beside it"))
        elif look and f[i-1]-look[-1][1]<=4*step: look[-1][1]=f[i]
        else: look.append([f[i-1],f[i]])
    notes+=[f"{a/fps:.2f} s: change of place; hide it in speed or a flash" for a,_ in place]+[f"{a/fps:.2f} to {b/fps:.2f} s: a quick move or a jump, not every frame was measured. To know: boxes.py 1 {max(0,a-5)}-{b+5}" for a,b in look]
    return sorted(out,key=lambda o:o[0]),notes,table,form
def main():
    here=os.path.dirname(os.path.abspath(__file__)); a=[x for x in sys.argv[1:] if not x.startswith('--')]; p=a[0] if a else os.path.join(here,'..','audio','boxes.json')
    if not os.path.exists(p): sys.exit(f'{p} is missing. Make it: blender -b --python-exit-code 1 -P scripts/boxes.py   (Paper theatre: python scripts/r.py boxes)')
    with open(p,encoding='utf8') as h: D=json.load(h)
    R=os.path.dirname(os.path.dirname(os.path.abspath(p))); new=[f for d in ('scripts','scripts/shots') if os.path.isdir(os.path.join(R,d)) for f in os.listdir(os.path.join(R,d)) if f.endswith('.py') and f not in('inframe.py','boxes.py') and os.path.getmtime(os.path.join(R,d,f))>os.path.getmtime(p)]
    out,notes,table,form=judge(D); print(f"{len(D['words'])} words, {len(D['camera'])} frames ({D['frames'][0]/D['fps']:.2f} to {D['frames'][1]/D['fps']:.2f} s), {form}")
    if new: print('OLD NUMBERS: changed since boxes.json was made: '+', '.join(sorted(new)[:6]))
    if '--table' in sys.argv:
        print('word            sung from-to    ready from-to   capitals% smear/frame over edge% over safe% hidden% readable s')
        for q in table: print(f'{q[0][:14]:14} {q[1]:6.2f} {q[2]:6.2f}  {q[3]:6.2f} {q[4]:6.2f} {q[5]:8.1f} {q[6]:10.2f} {q[7]:10.1f} {q[8]:10.1f} {q[9]:7.0f} {q[10]:9.2f}')
    for t,n,k,m in out: print(f'FAULT {t:6.2f} s  {n}: {k}. {m}')
    for n in notes: print('note  '+n)
    print(f"{len(out)} fault{'s'*(len(out)!=1)} in {len({n for _,n,_,_ in out})} places" if out else 'every word can be read where it stands; no camera jumps'); return 1 if out else 0
if __name__=='__main__': sys.exit(main())
