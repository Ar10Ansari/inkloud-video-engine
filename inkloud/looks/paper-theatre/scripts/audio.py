"""Cut the reel from the song: audio/reel.wav + audio/reel.json (word times in reel seconds, cards for the lettering, beats)."""
import json,numpy as np,soundfile as sf,os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','audio'))
J=json.load(open('cut.json',encoding='utf8'))      # made by inkloud.py part; add "cards" by hand, see cut.example.json
A0,DUR=J['start'],J['dur']   # audio/cut.json: start and length in song seconds, and the cards
y,sr=sf.read('song.wav'); o=y[int(A0*sr):int((A0+DUR)*sr)].copy(); f=int(.02*sr); o[:f]*=np.linspace(0,1,f)[:,None]; f=max(1,int(J.get('fade',.9)*sr)); o[-f:]*=np.cos(np.linspace(0,np.pi/2,f))[:,None]**2
sf.write('reel.wav',o,sr)
W=[w for w in json.load(open('timing.json')) if A0<=w['s']<A0+DUR and not (w.get('back') and not J.get('echoes'))]   # backing vocals stay off the cards unless "echoes": true
for n,(s,e) in J.get('fix',{}).items(): W[int(n)]['s'],W[int(n)]['e']=s,e   # hand-set times for words the aligner missed: {"0":[100.10,100.50]}
w=[[round(q['s']-A0,3),round(q['e']-A0,3)] for q in W]
# cards: rows of words exactly as pasted (upper case); each card replaces the one before it
C=J.get('cards')
if not C:                                              # first try: one card for each sung line, long lines on two rows
    L={}; [L.setdefault(q.get('line',0),[]).append(q['w'].upper()) for q in W]; C=[]
    for t in L.values(): k=next((n for n in range(1,len(t)) if len(' '.join(t[:n]))>=len(' '.join(t))/2),len(t)); C.append([' '.join(t[:k]),' '.join(t[k:])] if len(' '.join(t))>12 and k<len(t) else [' '.join(t)])
    print('no cards in cut.json: made one for each sung line. Write better ones there: '+json.dumps(C,ensure_ascii=False))
i=0; cards=[]
for c in C:
    rows=[]
    for r in c:
        rr=[]
        for t in r.split(): 
            a=''.join(x for x in t.lower() if x.isalpha() or x=="'"); b=''.join(x for x in W[i]['w'].lower() if x.isalpha() or x=="'"); assert a==b,(a,b)
            rr.append(dict(t=t,s=w[i][0],e=w[i][1])); i+=1
        rows.append(rr)
    cards.append(rows)
assert i==len(W),(i,len(W))
B=json.load(open('beats.json')); 
json.dump(dict(A0=A0,dur=DUR,fps=30,cards=cards,beats=[round(b-A0,3) for b in B['beats'] if A0<=b<A0+DUR],onsets=[[round(b-A0,3),c] for b,c in B['onsets'] if A0<=b<A0+DUR],join=DUR,B0=0,words=[dict(w=q['w'],s=x[0],e=x[1]) for q,x in zip(W,w)]),open('reel.json','w'),indent=0)
for c in cards: print(' / '.join(' '.join(f"{q['t']}@{q['s']:.2f}" for q in r) for r in c))
