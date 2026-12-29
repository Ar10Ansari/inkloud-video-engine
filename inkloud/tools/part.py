"""Cuts the chosen part out of the song for looks without a cutter of their own (the drawn looks): audio/reel.wav and audio/reel.json, in reel seconds.
<audio python> scripts/part.py      needs audio/cut.json (inkloud.py part <slug> <start> <seconds>) and audio/timing.json
cut.json may hold "fade": seconds of fade at the end (0.5), and "fix": {"3": [100.10, 100.50]} for hand-set word times in song seconds, counted from the first word of the part."""
import json,os,sys,numpy as np,soundfile as sf
sys.stdout.reconfigure(encoding='utf8',errors='replace'); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','audio'))
def get(f,must=True):
    if os.path.exists(f):
        with open(f,encoding='utf-8-sig') as h: return json.load(h)
    if must: sys.exit(f'STOP: audio/{f} is missing')
def main():
    J=get('cut.json'); A,D=float(J['start']),float(J['dur']); y,sr=sf.read('song.wav',always_2d=True)
    if not 0<=A<A+D<=len(y)/sr+.01: sys.exit(f'STOP: the part {A} to {A+D} s is not inside the song ({len(y)/sr:.1f} s)')
    o=y[round(A*sr):round((A+D)*sr)].copy(); f=int(.02*sr); o[:f]*=np.linspace(0,1,f)[:,None]; f=max(1,int(float(J.get('fade',.5))*sr)); o[-f:]*=np.cos(np.linspace(0,np.pi/2,f))[:,None]
    o*=min(1,10**(-1/20)/max(1e-9,abs(o).max())); sf.write('reel.wav',o,sr)      # only as much quieter as the peak of -1 dB needs
    W=[dict(w) for w in get('timing.json') if A<=w['s']<A+D]
    for n,(s,e) in J.get('fix',{}).items(): W[int(n)].update(s=s,e=e)
    if not W: sys.exit('STOP: nothing is sung in this part')
    S=get('sync.json',False) or {}; B=get('beats.json',False) or {}; r=lambda t:round(t-A,3); inn=lambda t:A<=t<A+D
    beats=[b[0] if isinstance(b,list) else b for b in S.get('beats') or B.get('beats',[])]
    hits=[[r(m['t']),round(m['force'],3)] for m in S.get('moments',[]) if inn(m['t'])]
    with open('reel.json','w',encoding='utf8') as h: json.dump(dict(A0=A,dur=D,words=[dict(w=w['w'],s=r(w['s']),e=r(w['e']),line=w.get('line',0),**({'back':True} if w.get('back') else {})) for w in W],beats=[r(b) for b in beats if inn(b)],downbeats=[r(b) for b in S.get('downbeats',[]) if inn(b)],hits=hits),h,ensure_ascii=False)
    late=[w['w'] for w in W if w['e']>A+D-.4]; print(f'audio/reel.wav {D:.2f} s, {len(W)} words, {len(hits)} hits'+(f'\nCAREFUL: sung in the last 0.4 s: {", ".join(late)}. Make the part longer.' if late else ''))
main()
