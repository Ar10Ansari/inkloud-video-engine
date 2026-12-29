"""What the sound alone says about the mood.   video-tools python scripts/sound.py [song.wav] [stems folder] [-o sound.json]      no names: audio/song.wav and its stems
Writes audio/sound.json: tempo, busyness, major or minor, loudness, brightness, bass, voice, sung or spoken, energy per section, build-ups, and up to three suggested kinds with the reason and a certainty.
It never understands the words. Nostalgic, funny, devotional, retro and story live in words and memories, so it never suggests those."""
import json,os,re,subprocess as sp,sys,warnings,numpy as np
warnings.filterwarnings('ignore'); HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); SR=22050
UNHEARD=['nostalgic','funny','devotional','retro','story']
KEYS='C C# D Eb E F F# G Ab A Bb B'.split()
# how much each note of the scale is used in major and minor music (Krumhansl; Temperley)
PROF=[([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],[6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]),([.748,.060,.488,.082,.670,.460,.096,.715,.104,.366,.057,.400],[.712,.084,.474,.618,.049,.460,.105,.747,.404,.067,.133,.330])]
lin=lambda x,a,b: float(np.clip((x-a)/(b-a),0,1))      # 0 at a, 1 at b
def load(p):
    import librosa,soundfile as sf
    y,s=sf.read(p,dtype='float32',always_2d=True); return librosa.resample(y.mean(1),orig_sr=s,target_sr=SR)
def dbs(y,win=.4,hop=.1):
    c=np.concatenate([[0],np.cumsum(y.astype(float)**2)]); i=(np.arange(0,max(1,len(y)-win*SR),hop*SR)).astype(int); return 10*np.log10((c[np.minimum(i+int(win*SR),len(y))]-c[i])/(win*SR)+1e-10)
def tonality(y,starts=()):
    """(key, minor 0..1, certainty 0..1). A major key and its relative minor use the same notes and often the same chords; the only hint is the bass where sections start (starts, in seconds)"""
    import librosa
    C=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=2048,fmin=librosa.note_to_hz('C2'),n_octaves=5); e=C.sum(0); K=C[:,e>np.percentile(e,20)]; n=max(1,int(20*SR/2048)); W=[K.mean(1)]+[K[:,a:a+n].mean(1) for a in range(0,K.shape[1]-n//2,n)]; d=[]; best=None
    for c in W:
        f=lambda p: max((np.corrcoef(np.roll(p,k),c)[0,1],k) for k in range(12)); q=[(f(a),f(b)) for a,b in PROF]; d.append(np.mean([b[0]-a[0] for a,b in q])); best=best or q[0]
    (M,m)=best; minor=.5*(np.mean([x>0 for x in d[1:]])+lin(d[0],-.12,.12)) if len(d)>1 else lin(d[0],-.12,.12); fit=lin(max(M[0],m[0]),.45,.8); top=1.
    if (M[1]+9)%12==m[1]:
        top=.35
        if len(starts):
            B=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=1024,fmin=librosa.note_to_hz('C1'),n_octaves=3,norm=None); i=[int((t+.1)*SR/1024) for t in starts]; h=np.mean([(lambda x: (x[m[1]]-x[M[1]])/(x[m[1]]+x[M[1]]+1e-9))(B[:,k:k+int(1.2*SR/1024)].mean(1)) for k in i if k<B.shape[1]-8]); minor=.35*minor+.65*lin(h,-.6,.6); top=.7
    k=m[1] if minor>=.5 else M[1]; return KEYS[k]+(' minor' if minor>=.5 else ' major'),float(minor),float(top*abs(2*minor-1)*fit)
def sung(v,on):
    """0 = spoken or rapped, 1 = held notes: how much of the voiced time the pitch stays within a half tone for a fifth of a second"""
    import librosa
    y=librosa.resample(v,orig_sr=SR,target_sr=11025); f,vo,_=librosa.pyin(y,sr=11025,fmin=70,fmax=800,frame_length=512,hop_length=220,resolution=.4); p=12*np.log2(np.where(vo,f,np.nan)/55); L=np.interp(np.arange(len(p))*.01996,np.arange(len(on))*.1,on); p[L<.5]=np.nan; w=10; ok=held=0
    for i in range(0,len(p)-w,5):
        q=p[i:i+w]
        if np.isnan(q).mean()>.2: continue
        ok+=1; held+=np.nanpercentile(q,90)-np.nanpercentile(q,10)<.8
    s=p[~np.isnan(p)]; return (held/ok if ok>50 else None),(float(np.percentile(s,90)-np.percentile(s,10)) if len(s)>50 else None)
def climbs(L,hop=.1):
    """stretches of 4 to 25 s in which the loudness (3 s middle) climbs 5 dB or more without falling back"""
    from scipy.ndimage import median_filter,uniform_filter1d
    top=np.percentile(L,95); q=uniform_filter1d(median_filter(np.maximum(L,top-35),30),20); o=[]; i=0
    while i<len(q)-40:
        lo=hi=i; j=i
        while j+1<len(q) and q[j+1]>q[hi]-1.: j+=1; hi=j if q[j]>q[hi] else hi
        if q[hi]-q[lo]>=5 and 40<=hi-lo<=250: o.append(dict(start=round(lo*hop,1),end=round(hi*hop,1),db=round(float(q[hi]-q[lo]),1))); i=hi
        i+=5
    return o
def measure(song,stems=None,sync=None,timing=None):
    import librosa,scipy.signal as ss
    y=load(song); get=lambda k: load(os.path.join(stems,k+'.wav')) if stems and os.path.exists(os.path.join(stems,k+'.wav')) else None; v=get('vocals'); n=len(y); fix=lambda x: x if x is None else np.pad(x,(0,max(0,n-len(x))))[:n]; v=fix(v); inst=y-v if v is not None else y; dr=fix(get('drums')); ton=inst-dr if dr is not None else librosa.effects.harmonic(inst,margin=2.)
    if not sync:
        import sync as S
        try: sync=S.listen(song,stems)
        except SystemExit: sync=None
    L=dbs(y); top=np.percentile(L,95); r=sp.run(['ffmpeg','-hide_banner','-nostats','-i',song,'-af','ebur128','-f','null','-'],capture_output=True,text=True,errors='replace').stderr; g=lambda k: (lambda m: float(m[-1]) if m else None)(re.findall(k+r':\s+(-?[\d.]+) L',r))
    P=np.abs(librosa.stft(y,n_fft=2048,hop_length=1024))**2; f=librosa.fft_frequencies(sr=SR,n_fft=2048); loud=P.sum(0)>np.percentile(P.sum(0),30); T=P[:,loud].mean(1); T/=T.sum(); cen=float(np.median((f[:,None]*np.sqrt(P[:,loud])).sum(0)/np.sqrt(P[:,loud]).sum(0)))
    on=librosa.onset.onset_strength(y=inst,sr=SR,hop_length=256); on=on/(np.percentile(on,99)+1e-9); pk=ss.find_peaks(on,height=.18,distance=5,prominence=.1)[0]*256/SR; dur=n/SR; key,minor,ksure=tonality(ton,[s['start'] for s in sync['sections']] if sync else ())
    o=dict(seconds=round(dur,1),bpm=sync and sync['bpm'],steady=sync and sync['steady'],hits=round(len(pk)/dur,2),punch=round(float(np.mean(np.sort(on[(pk*SR/256).astype(int)])[-max(1,len(pk)//3):])/max(1e-6,np.median(on)))/10,2) if len(pk) else 0.,key=key,minor=round(minor,2),key_sure=round(ksure,2),lufs=g('I'),range=g('LRA'),bright=round(cen),air=round(float(T[f>4000].sum()),4),bass=round(float(T[f<130].sum()),3))
    if v is not None:
        Lv=dbs(v); act=(Lv>np.percentile(Lv,95)-22)&(Lv>top-32); o['voice']=round(float(act.mean()),2); o['voice_db']=round(float(np.median(Lv[act]-dbs(inst)[act])) if act.any() else -40.,1)
        if act.mean()>.05: a,b=sung(v,act.astype(float)); o.update(held=a and round(float(a),2),span=b and round(b,1))
    if timing:
        s=np.array([w['s'] for w in timing if w.get('sure')!='check']); q=np.diff(s); q=q[(q>0)&(q<1.5)]; o['words_per_second']=round(float(len(q)/q.sum()),2) if len(q)>10 else None
    if sync:
        p=lambda a,b: L[int(a*10):max(int(a*10)+1,int(b*10))]; E=[(10*np.log10(np.mean(10**(p(s['start'],s['end'])/10))),s) for s in sync['sections']]; m=max(e for e,_ in E); o['sections']=[dict(start=s['start'],end=s['end'],name=s['name'],db=round(float(e-m),1),energy=round(lin(e-m,-18,0),2),hits=round(float(((pk>=s['start'])&(pk<s['end'])).sum()/max(.1,s['end']-s['start'])),1),voice=s['voice']) for e,s in E]
        o['drops']=[dict(t=e['t'],db=e['jump']) for e in sorted(sync['moments'],key=lambda e:-e['jump'])[:4] if e['jump']>=6]
    o['build_ups']=climbs(L); return o
def kinds(o):
    """[{kind, certainty, why}], best first, three at most. Plain rules on the numbers, set by hand on seven songs: a hint for the matcher, never a verdict"""
    held,wps,bpm=o.get('held'),o.get('words_per_second'),o['bpm'] or 0; minor,dur=o['minor'],o['range'] or 4.; H=[]; w=lambda *q: ', '.join(filter(None,q))
    talk=None if held is None else 1-lin(held,.2,.5) if not wps else .5*(1-lin(held,.2,.5))+.5*lin(wps,2.2,3.6); sing=0. if talk is None else 1-talk
    busy,bright,bass,wide=lin(o['hits'],3,6),lin(o['bright'],1500,2800),lin(o['bass'],.3,.6),lin(dur,3,7); slow=lin(wps or 2.5,2.8,1.8); ups=[u for u in o['build_ups'] if u['start']>10]; dance=min(lin(bpm,97,104),lin(bpm,140,130))
    add=lambda k,c,why: H.append(dict(kind=k,certainty=round(float(c),2),why=why)); beat=f"{bpm:.0f} beats a minute"; key='minor key' if minor>.6 else ''
    if talk is not None: add('rap',min(.8,talk*(.5+.25*bass+.15*busy)),w('the voice slides like speech instead of holding notes' if held<.35 else 'half spoken, half sung',wps and f'{wps} words a second','heavy bass' if bass>.5 else '')); add('aggressive',min(.6,talk*(.2+.35*bright+.25*busy)),w('spoken hard over a bright, busy beat',f"{o['hits']} hits a second"))
    add('dark',.5*lin(minor,.5,1)*(1-bright)*(.6+.4*lin(o['key_sure'],0,.6)),w('minor key','little treble'))
    add('sad',min(.5,sing*(.1+.2*minor+.2*slow+.15*wide+.1*(1-busy))),w('held notes',key,'few words' if slow>.6 else '','quiet and loud parts' if wide>.4 else ''))
    add('romantic',min(.35,sing*(.1+.1*(1-busy)+.1*(1-bright)+.1*slow)),'sung, with little treble; only the words can tell if it is about love')
    add('party',.55*dance*bass*lin(o['steady'] or 0,.9,.98)*(1-.7*wide)*(1-.6*(talk or 0)),w(beat,'steady beat','strong bass'))
    add('dreamy',.5*sing*lin(held or 0,.45,.75)*(1-.5*busy),w('long held notes','not busy' if busy<.5 else ''))
    add('calm',.6*(1-lin(o['hits'],1.5,3.4))*(1-bright)*(1-(talk or 0)),w('few hits','little treble'))
    add('epic',min(.5,.15*len(ups[:3])+(.2*wide if ups else 0)),w(f"{len(ups)} climb{'s'*(len(ups)>1)} in loudness, the biggest {max([u['db'] for u in ups],default=0):.0f} dB",'quiet and loud parts' if wide>.4 else ''))
    add('electronic',.35*lin(o['steady'] or 0,.96,.99)*(1-(talk if talk is not None else .4))*(.5+.5*lin(o['air'],.005,.03)),w('a beat as even as a machine','bright top'))
    return [h for h in sorted(H,key=lambda h:-h['certainty']) if h['certainty']>=.2][:3]
def line(n,o): return f"{n[:22]:22s} {o['bpm'] or 0:5.0f} bpm {o['hits']:4.1f} hits/s  {o['key']:9s}({o['key_sure']:.2f})  {o['lufs'] or 0:6.1f} LUFS range {o['range'] or 0:4.1f}  bright {o['bright']:4d}  bass {o['bass']:.2f}  voice {o.get('voice','-')!s:4s} held {o.get('held','-')!s:4s} words/s {o.get('words_per_second','-')!s:4s} climbs {len(o['build_ups'])}  -> "+(', '.join(f"{k['kind']} {k['certainty']:.2f}" for k in kinds(o)) or 'nothing clear')
if __name__=='__main__':
    A=sys.argv[1:]; D=os.path.join(HERE,'..','audio'); out=os.path.join(D,'sound.json')
    if '-o' in A: i=A.index('-o'); out=A[i+1]; del A[i:i+2]
    elif A: out=None
    def js(n):
        p=os.path.join(D,n)
        if A or not os.path.exists(p): return None
        with open(p,encoding='utf8') as f: return json.load(f)
    song=A[0] if A else os.path.join(D,'song.wav'); stems=A[1] if len(A)>1 else None if A else os.path.join(D,'sep','htdemucs','song')
    if not os.path.exists(song): sys.exit('STOP: no such song: '+song)
    o=measure(song,stems,js('sync.json'),js('timing.json')); o['kinds']=kinds(o); o['cannot_hear']=UNHEARD; o['note']='numbers from the sound only; the words decide. Certainty is a rough guess from seven songs'
    if out:
        with open(out+'.new','w',encoding='utf8') as f: json.dump(o,f,indent=1)
        os.replace(out+'.new',out)
    print(line(os.path.basename(song),o)); [print(f"  {k['kind']} ({k['certainty']:.2f}): {k['why']}") for k in o['kinds']]; print('  the sound cannot tell: '+', '.join(UNHEARD))
