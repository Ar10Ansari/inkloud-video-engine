"""Measures any finished reel, whatever look made it. Used by: inkloud.py check"""
import json,os,re,subprocess as sp,wave,tempfile
import numpy as np
SIZE={'9x16':(1080,1920),'4x5':(1080,1350),'16x9':(1920,1080)}
RATE=8000
def run(*a): return sp.run(a,capture_output=True,text=True,encoding='utf8',errors='replace')
def rate(s):
    try: a,b=map(int,s.split('/')); return a/b if a>0 and b>0 else 0.
    except (ValueError,AttributeError): return 0.
def mono(p,d,n):
    o=os.path.join(d,n); r=run('ffmpeg','-v','error','-y','-i',p,'-ac','1','-ar',str(RATE),'-c:a','pcm_s16le',o)
    if r.returncode or not os.path.exists(o): return np.zeros(0)
    with wave.open(o) as w: return np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(float)
def pictures(p,w,h):
    """whole film small: colour at 96 wide, and for each step the share of pixels that really moved at 360 wide"""
    H=round(96*h/w/2)*2; G=round(360*h/w/2)*2
    r=sp.run(['ffmpeg','-v','error','-i',p,'-vf',f'scale=96:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True); F=np.frombuffer(r.stdout,np.uint8); F=F[:len(F)//(H*96*3)*(H*96*3)].reshape(-1,H,96,3).astype(np.int16)
    q=sp.Popen(['ffmpeg','-v','error','-i',p,'-vf',f'scale=360:{G}:flags=area,format=gray','-f','rawvideo','-'],stdout=sp.PIPE,stderr=sp.DEVNULL); M=[]; last=None
    while True:
        b=q.stdout.read(360*G)
        if len(b)<360*G: break
        x=np.frombuffer(b,np.uint8).astype(np.int16)
        if last is not None: M.append(float((np.abs(x-last)>6).mean()))
        last=x
    q.wait(); return F,np.array(M),r.stderr.decode('utf8','replace').strip()
def swings(x,least):
    """where a brightness line has moved at least that much away from its last turning point: slow waves count too"""
    o=[]; lo=hi=x[0]; way=0
    for i,v in enumerate(x):
        if way<=0:
            lo=min(lo,v)
            if v-lo>=least: o.append(i); way=1; hi=v; continue
        if way>=0:
            hi=max(hi,v)
            if hi-v>=least: o.append(i); way=-1; lo=v
    return o
def offset(a,b):
    """how many ms a sits after b, and how alike they are"""
    z=min(len(a),len(b)); a,b=a[:z]-a[:z].mean(),b[:z]-b[:z].mean(); e=np.sqrt((a*a).sum()*(b*b).sum())
    if e<=0: return 0.,0.
    c=np.fft.irfft(np.fft.rfft(a,2*z)*np.conj(np.fft.rfft(b,2*z))); k=int(c.argmax()); return (k-2*z if k>z else k)*1000/RATE,float(c.max()/e)
def measure(p,fmt=None,reel=None,quiet=False):
    try: return judge(p,fmt,reel,quiet)
    except Exception as e: return dict(ok=False,lines=[('fail',f'the check itself broke: {type(e).__name__} {e}')],frames=0,seconds=0.)
def judge(p,fmt,reel,quiet):
    L=[]; add=lambda s,t:L.append((s,t)); done=lambda n=0,s=0.:dict(ok=not any(x=='fail' for x,_ in L),lines=L,frames=n,seconds=s)
    if not os.path.isfile(p): add('fail',f'no such file: {p}'); return done()
    J=json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',p).stdout or '{}'); V=next((s for s in J.get('streams',[]) if s['codec_type']=='video'),None); A=next((s for s in J.get('streams',[]) if s['codec_type']=='audio'),None)
    if not V: add('fail','no picture in this file'); return done()
    w,h=V['width'],V['height']; fps=rate(V.get('avg_frame_rate')) or rate(V.get('r_frame_rate')); name=next((k for k,v in SIZE.items() if v==(w,h)),None)
    if not fps: add('fail','the frame rate cannot be read'); return done()
    add('ok' if name and (not fmt or name==fmt) else 'fail',f"size {w}x{h}"+(f', {fmt} was asked' if fmt and name!=fmt else ''))
    add('ok' if V['pix_fmt']=='yuv420p' and V['codec_name']=='h264' else 'fail',f"{V['codec_name']} {V['pix_fmt']}"+('' if V['pix_fmt']=='yuv420p' else ': phones may show wrong colours'))
    mb=int(J['format']['size'])/1e6; add('ok' if mb<=100 else 'look',f'{mb:.0f} MB'+('' if mb<=100 else ', over the 100 MB house limit'))
    F,M,err=pictures(p,w,h)
    if err: add('fail','the file has decoding errors: '+err[:200])
    N=len(F); sec=N/fps
    if N<2: add('fail','fewer than two pictures'); return done(N,sec)
    vd=float(V.get('duration') or J['format']['duration']); add('ok' if abs(vd-sec)<1.5/fps else 'fail',f'{N} frames, {sec:.2f} s at {fps:g} a second')
    m=F.mean((1,2,3)); top=np.percentile(F.reshape(N,-1),99,axis=1); D=np.abs(np.diff(F,axis=0)).mean((1,2,3)); t=lambda i:f'{i/fps:.2f} s'; black=(m<1.5)&(top<8)
    if black.all(): add('fail','every picture is black'); return done(N,sec)
    first=int(np.argmax(~black)); last=N-1-int(np.argmax(~black[::-1])); a0,a1=first/fps,(N-1-last)/fps
    add('ok' if first<=2 else 'look' if a0<=1 else 'fail',f'the picture starts at {t(first)}'); add('ok' if a1<=.35 else 'look' if a1<=1 or N/fps>90 else 'fail',f'black at the end for {a1:.2f} s')      # a whole song may fade out, a reel must loop
    dark=[i for i in range(first,last+1) if black[i]]; runs=np.split(dark,np.where(np.diff(dark)>1)[0]+1) if dark else []
    add('ok' if not dark else 'fail' if any(len(r)<=2 for r in runs) or len(dark)>1.5*fps else 'look','no black frames inside' if not dark else 'black inside at '+', '.join(f'{t(r[0])} ({len(r)} frames)' for r in runs[:8]))
    same=M<.00002; run_=best=at=0
    for i,x in enumerate(same):
        run_=run_+1 if x and first<=i<last else 0
        if run_>best: best,at=run_,i+1-run_
    s=best/fps; add('ok' if s<.25 else 'look' if s<1 else 'fail',f'longest frozen stretch {s:.2f} s'+(f', from {t(at)}' if s>=.1 else '')); u=1-same[first:max(first+1,last)].mean()
    add('ok' if u>.9 else 'look',f'{u*fps:.0f} new pictures a second'+('' if u>.9 else ': right for drawings held on purpose, wrong for a smooth camera'))
    med=np.array([np.median(np.r_[D[max(0,i-6):i],D[i+1:i+7]]) for i in range(len(D))]); J1=[i+1 for i in range(len(D)) if D[i]>6 and D[i]>3*med[i]+2]; gap=lambda i,j:np.abs(F[i]-F[j]).mean(); lone=[]
    for i in J1:                  # a jump there and back again within three pictures: those pictures belong somewhere else
        for n in (1,2,3):
            if i+n<N and i>0 and gap(i-1,i+n)<.35*D[i-1] and D[i+n-1]>.6*D[i-1]: lone.append((i,n)); break
    if N>4 and D[0]>8 and D[0]>4*np.median(D[1:7])+2: lone.insert(0,(0,1))
    if N>4 and D[-1]>8 and D[-1]>4*np.median(D[-7:-1])+2: lone.append((N-1,1))
    add('ok' if not lone else 'look','no stray pictures' if not lone else 'pictures that do not belong to their neighbours, open these: '+', '.join(f'{t(i)} (frame {i}'+(f' to {i+n-1}' if n>1 else '')+')' for i,n in lone[:12]))
    add('ok',f'{len(J1)} sudden changes: '+(', '.join(t(i) for i in J1[:20]) or 'none')+'. Each should be a planned hit or cut')
    # flashing: brightness of 4 x 4 blocks and of red alone, counted in swings; a quarter of the picture is enough to harm
    H=F.shape[1]//4*4; B=F[:,:H].reshape(N,4,H//4,4,24,3).mean((2,4)); lum=B@np.array([.21,.72,.07]); red=np.clip(B[...,0]-(B[...,1]+B[...,2])/2,0,None); hot=np.zeros((N,16))
    for k,X,least in (('l',lum.reshape(N,16),26),('r',red.reshape(N,16),40)):
        for c in range(16):
            z=np.zeros(N); z[swings(X[:,c],least)]=1; hot[:,c]=np.maximum(hot[:,c],np.convolve(z,np.ones(max(1,round(fps))))[:N])
    q=np.sort(hot,axis=1)[:,-4]; worst=int(q.max()); at=max(0,int(q.argmax())-round(fps)); add('ok' if worst<=6 else 'look' if worst<=8 else 'fail',f'at most {worst//2} flashes in one second'+('' if worst<=6 else f', near {t(at)}: more than 3 can harm viewers'))
    if quiet: add('ok' if not A else 'look','silent file' if not A else 'has sound: right only if these are our own effects')
    elif not A: add('fail','no sound')
    else:
        e=run('ffmpeg','-hide_banner','-nostats','-i',p,'-vn','-af','ebur128=peak=true','-f','null','-').stderr; I=re.findall(r'I:\s+(-?[\d.]+|-inf) LUFS',e); K=re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS',e); lu=float(I[-1]) if I else -99; pk=float(K[-1]) if K else 9
        add('fail' if lu<-40 else 'ok' if -17<=lu<=-8 else 'look',f'loudness {lu:.1f} LUFS'); add('ok' if pk<=-.5 else 'look' if pk<=0 else 'fail',f'peak {pk:+.1f} dB'+('' if pk<=0 else ': lower the sound, it can crackle'))
        ad=float(A.get('duration') or 0); add('ok' if abs(ad-sec)<.12 else 'fail',f'sound lasts {ad:.2f} s')
        if not reel: add('look','sound offset not measured: give --reel, the cut song')
        else:
            with tempfile.TemporaryDirectory() as T: a,b=mono(p,T,'a.wav'),mono(reel,T,'b.wav')
            st=1000*(float(A.get('start_time') or 0)-float(V.get('start_time') or 0)); z=min(len(a),len(b))
            if z<RATE or not b[:z].any(): add('fail','the cut song could not be compared with the sound')
            else:
                k,c=offset(a,b); k+=st; add('fail' if abs(k)>=30 or c<.5 else 'ok' if c>=.9 else 'look',f'sound sits {k:+.0f} ms from the cut song (match {c:.2f})'); W=5*RATE; bad=[]
                for i in range(0,max(1,z-W//2),W):         # the whole film can look fine while the end has slipped
                    x,y=a[i:i+W],b[i:i+W]; n=min(len(x),len(y)); x,y=x[:n],y[:n]
                    if np.sqrt((y*y).mean())<60: continue
                    k2,c2=offset(x,y); k2+=st
                    if np.sqrt((x*x).mean())<.05*np.sqrt((y*y).mean()): bad.append(f'{i/RATE:.0f} s: silent')
                    elif abs(k2)>=30 or c2<.5: bad.append(f'{i/RATE:.0f} s: {k2:+.0f} ms, match {c2:.2f}')
                add('ok' if not bad else 'fail','the sound fits the cut song all the way' if not bad else 'the sound does not fit the cut song at '+'; '.join(bad[:6]))
    return done(N,sec)
