"""Makes a small made-up reel in a temporary folder, then plants faults in its decoded pictures and sound, in memory only.   python inkloud/tests/test_check.py [part 0-2]"""
import os,sys,atexit,shutil,tempfile,numpy as np
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'); sys.path.insert(0,R); import check as C
import fixtures as FX
D=tempfile.mkdtemp(prefix='inkloud-check-'); atexit.register(shutil.rmtree,D,True)
V=os.path.join(D,'film.mp4'); W=os.path.join(D,'reel.wav'); FX.wav(W,20); FX.film(V,20,W)      # a made-up 20 s reel
P0,M0,E0=C.pictures(V,1080,1350); mono=C.mono; import tempfile
with tempfile.TemporaryDirectory() as T: S0=mono(V,T,'a.wav'); G0=mono(W,T,'b.wav')
def go(F=None,S=None):
    F=P0 if F is None else F; ch=(np.abs(np.diff(F,axis=0))>0).mean((1,2,3)); M=np.where(ch==0,0,np.maximum(M0,1e-3)) if F is not P0 else M0
    C.pictures=lambda *a:(F,M,''); C.mono=lambda p,d,n:S0 if n=='a.wav' and S is None else S if n=='a.wav' else G0; r=C.measure(V,'4x5',W); return r
def f(fn): x=P0.copy(); fn(x); return x
def blk(a,b): return lambda x: x.__setitem__(slice(a,b),0)
def flash(col,part=1.,n=6):
    def g(x):
        for i in range(300,390): x[i,:,:int(96*part)]=np.array(col) if (i//(n//2))%2 else 0
    return g
def wave(x):
    for i in range(300,390): x[i]=60+45*np.sin(2*np.pi*5*i/30)
def put(a,b): return lambda x: x.__setitem__(a,P0[b])
late=S0.copy(); k=int(len(S0)*.7); late[k+1600:]=S0[k:-1600]; late[k:k+1600]=0; mute=S0.copy(); mute[int(len(S0)*.6):]=0
T=[('good reel',go,None,'ok',''),('black last 10 s',blk(-300,None),None,'fail','black at the end'),('black first 2 s',blk(0,60),None,'fail','starts'),('one black picture',blk(400,401),None,'fail','black inside'),
('every second picture repeated',lambda x:x.__setitem__(slice(1,None,2),x[0:-1:2]),None,'look','new pictures'),('red flashes',flash((115,0,0)),None,'fail','flashes'),('white flashes in a quarter',flash((235,235,235),.27),None,'fail','flashes'),('soft wave 5 a second',wave,None,'fail','flashes'),
('two wrong pictures',put(slice(400,402),100),None,'look','do not belong'),('wrong first picture',put(0,500),None,'look','do not belong'),('wrong last picture',put(-1,300),None,'look','do not belong'),('last 30% of the song 200 ms late',None,late,'fail','does not fit'),('last 40% silent',None,mute,'fail','does not fit')]
bad=0; part=int(sys.argv[1]) if len(sys.argv)>1 else None
for n,(name,fn,s,want,text) in enumerate(T):
    if part is not None and n%3!=part: continue
    r=go(None if fn in (None,go) else f(fn),s); hit=[x for x,t in r['lines'] if text and text in t and x==want]; ok=r['ok'] and not [t for x,t in r['lines'] if x!='ok'] if want=='ok' else bool(hit); bad+=not ok
    print('pass ' if ok else 'FAIL ',name,'' if ok else r['lines'])
sys.exit(bad>0)
