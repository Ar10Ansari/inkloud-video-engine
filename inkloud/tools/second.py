"""A second, independent look at the word times.   video-tools python scripts/second.py      needs audio/timing.json and the voice stem
Hears the voice again six times, faster, slower, higher and lower, then line by line in short cuts at two speeds, takes the middle, and looks for a sudden rise of the voice at each start.
timing.json gets one new field per word, sure: yes / check / no. Its times are never changed. audio/second.json holds what was measured, and a proposed time where both ways of hearing agree against the first.
It tests times, not words: a wrong word sung in the right place passes. All hearings use the same listener, so on a heavily processed voice they can be wrong together."""
import json,os,sys,time,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import align
from align import SR,die
NEAR,FAR=.08,.12      # seconds: this close is the same time; this far apart is a different one
FULL=[('tape',.88),('tape',.94),('tape',1.06),('tape',1.13),('pitch',-2),('pitch',2)]      # tape = pitch and speed together, the cleanest; pitch alone in half tones

def versions(v,which=FULL):
    """each version of the voice as (sound, song seconds per second of it, song time of its first sample). Each is cut into 30 s pieces at other places than the first pass, whose cuts can throw a word off"""
    import librosa,scipy.signal as ss
    from fractions import Fraction
    for n,(k,x) in enumerate(which):
        if k=='tape': q=Fraction(x).limit_denominator(100); yield ss.resample_poly(v,q.denominator,q.numerator),float(q),0.
        else: p=(7+4*n%11)*SR; yield np.pad(librosa.effects.pitch_shift(v.astype(np.float32),sr=SR,n_steps=x,n_fft=1024),(p,0)),1.,-p/SR
def whole(v,R,which=FULL):
    """starts and ends from every version: two arrays, version x word"""
    o=[]
    for x,f,at in versions(v,which): em,st=align.hear(x); o.append([(at+f*s,at+f*e) for s,e,_ in align.fit(em,st,R)])
    o=np.array(o); return o[:,:,0],o[:,:,1]
def pieces(L,most=12):
    """word numbers of each sung line; very long lines are halved"""
    P=[]
    for i,l in enumerate(L):
        if P and L[P[-1][0]]==l and len(P[-1])<most: P[-1].append(i)
        else: P.append([i])
    return P
def cuts(v,R,L,S,E,speed=1.):
    """every two lines again, cut out of the song with a line of company on each side. S, E: where the versions put the words"""
    if speed!=1: v,speed,_=next(versions(v,[('tape',speed)]))
    P=pieces(L); o=np.full((len(R),2),np.nan); far=[k==0 or S[p[0]]-E[P[k-1][-1]]>2.5 for k,p in enumerate(P)]+[True]; k=0      # far: a long pause before this line; no cut crosses one
    while k<len(P):
        n=1 if far[k+1] else 2; mine=[i for p in P[k:k+n] for i in p]; i0=mine[0] if far[k] else P[k-1][0]; i1=mine[-1] if far[k+n] else P[k+n][-1]; k+=n
        a=max(0,S[i0]-1.,(E[i0-1]+S[i0])/2 if i0 else 0); b=min(len(v)/SR*speed,E[i1]+1.,(E[i1]+S[i1+1])/2 if i1+1<len(R) else 1e9)
        if b-a<.5: continue
        try: em,st=align.hear(v[int(a*SR/speed):int(b*SR/speed)]); T=align.fit(em,st*speed,R[i0:i1+1],a)
        except RuntimeError: continue      # more letters than moments: these words cannot be here
        for i in mine: o[i]=T[i-i0][:2]
    return o[:,0],o[:,1]
def rises(v):
    """how suddenly the voice changes, every 5 ms; 1 = as strong as the strongest tenth"""
    import librosa
    from scipy.ndimage import maximum_filter1d
    M=np.log1p(16*librosa.feature.melspectrogram(y=v.astype(np.float32),sr=SR,n_fft=512,hop_length=80,n_mels=60,fmin=80,fmax=7600,power=1.)/(np.percentile(np.abs(v),99.9)+1e-9)); D=np.maximum(0,M[:,4:]-maximum_filter1d(M,3,axis=0)[:,:-4]).mean(0)
    D=np.pad(D,2); return D/(np.percentile(D,90)+1e-9)
def rise_at(x,t,w=.045): t=np.nan_to_num(np.asarray(t,float)); i=np.clip((t*200).astype(int),0,len(x)-1); k=int(w*200); return np.array([x[max(0,j-k):j+k+1].max() for j in i])

def judge(first,S,C,x,lag=0.):
    """first: times to test, S: version x word, C: 2 x word from the short cuts, x: rises -> [{middle, spread, sure, ...}]"""
    heard=~np.isnan(C).any(0); C=np.where(np.isnan(C),np.median(S,0),C); X=np.concatenate([S,C,C]); M=np.median(X,0); near=(np.abs(X-M)<NEAR).mean(0); cut=heard&(np.abs(C-M)<NEAR).all(0); firm=cut&(near>=.65); out=[]      # firm: both cuts and half of the versions say the same
    old,new=rise_at(x,np.asarray(first)+lag),rise_at(x,M+lag)
    for i,t in enumerate(first):
        d=t-M[i]; sure='check' if not firm[i] or NEAR<=abs(d)<=FAR else 'yes' if abs(d)<NEAR else 'no'
        why='' if sure=='yes' else f'both ways of hearing put it {abs(d):.2f} s {"earlier" if d>0 else "later"}' if sure=='no' else 'a little off' if firm[i] else 'the short cuts do not agree' if not cut[i] else 'the versions do not agree with each other'
        q=dict(first=round(float(t),3),middle=round(float(M[i]),3),agree=round(float(near[i]),2),cuts=[round(float(c),3) for c in C[:,i]],rise=round(float(new[i]),2),rise_first=round(float(old[i]),2),sure=sure)
        if why: q['why']=why
        if sure=='no' and (new[i]>=1 or new[i]>=.8*old[i]): q['propose']=round(float(M[i]),3)      # and the voice must rise there
        out.append(q)
    return out

def main():
    t0=time.time(); os.chdir(align.AUDIO)
    if not os.path.exists('timing.json'): die('no audio/timing.json: run align.py first')
    with open('timing.json',encoding='utf8') as f: W=json.load(f)
    R=[align.roman(w['w']) for w in W]; bad=[w['w'] for w,r in zip(W,R) if not r]
    if bad: die('no letters to listen for in: '+', '.join(bad[:10]))
    v=align.voice(align.VOICE); which=FULL
    if align.ear()['dev']=='cpu': which=[FULL[1],FULL[2],FULL[4]]; print('no free graphics card: three versions instead of six, and it takes many minutes')
    S,E=whole(v,R,which); q=[cuts(v,R,[w['line'] for w in W],np.median(S,0),np.median(E,0),f) for f in (1.,.94)]; C,Ce=(np.array([c[k] for c in q]) for k in (0,1)); x=rises(v)
    good=np.ptp(S,0)<.08; g=np.median(S,0)[good]; lag=max(np.arange(-.02,.061,.005),key=lambda q:rise_at(x,g+q,.015).mean()) if good.sum()>10 else 0.
    J=judge([w['s'] for w in W],S,C,x,lag); Me=np.nanmedian(np.concatenate([E,Ce,Ce]),0)
    for w,n,j in zip(W,W[1:],J):
        if j['sure']=='yes' and w['line']==n['line'] and n['s']-w['s']>1.4 and w.get('p',1)<.2: j.update(sure='check',why='heard weakly, with a long hole after it')
    for w,j,e in zip(W,J,Me):
        w['sure']=j['sure']
        if 'propose' in j: j['propose_end']=round(max(float(e),j['propose']+.02),3)
    n={k:sum(j['sure']==k for j in J) for k in ('yes','check','no')}
    with open('second.json','w') as f: json.dump(dict(about='s and e in timing.json are the first times; propose is a suggestion to test, never applied by itself',counts=n,seconds=round(time.time()-t0),words=[dict(n=i,line=w['line'],w=w['w'],**j) for i,(w,j) in enumerate(zip(W,J))]),f,indent=0)
    with open('timing.json.new','w') as f: json.dump(W,f)
    os.replace('timing.json.new','timing.json'); show(W,J,n); print(f'{time.time()-t0:.0f} s')
def show(W,J,n):      # lines are counted from 1 here, as in a text editor; from 0 in the files
    print(f"second look at {len(W)} words: {n['yes']} sure, {n['check']} to check, {n['no']} probably wrong"); bad=[(w,j) for w,j in zip(W,J) if j['sure']=='no']; chk=[(w,j) for w,j in zip(W,J) if j['sure']=='check']
    for w,j in bad[:25]: print(f"  no    line {w['line']+1} \"{w['w']}\" at {w['s']}: {j['why']}"+(f", proposed {j['propose']}" if 'propose' in j else ', but the voice hardly rises there: listen'))
    if chk: print('  check '+', '.join(f"{w['w']}@{w['s']}" for w,_ in chk[:40])+(f' ... {len(chk)} in all' if len(chk)>40 else ''))
    L={}
    for w,j in zip(W,J): L.setdefault(w['line'],[]).append(j['sure']!='yes')
    lost=[k for k,q in L.items() if len(q)>2 and np.mean(q)>.6]
    runs=[]      # 36, 37, 38 -> 36 to 38
    for k in lost: runs=runs[:-1]+[[runs[-1][0],k+1]] if runs and runs[-1][1]==k else runs+[[k+1,k+1]]
    if lost: print(f"  whole lines in doubt: {', '.join(str(a) if a==b else f'{a} to {b}' for a,b in runs)}. Are they sung in this recording, and in this order?")
if __name__=='__main__': main()
