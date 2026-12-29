"""Times every sung word (MMS_FA on the voice stem): audio/lyrics.txt -> audio/timing.json, one entry per word: line, w, s, e, p, and back=true for words in brackets.
Lyrics may be in Latin, Devanagari or Gurmukhi letters, also mixed. | only parts words. A line that starts with # is a heading and is not sung. Numbers stop it: only a person knows how they are sung."""
import json,os,re,sys,unicodedata as ud
AUDIO=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','audio'); VOICE='sep/htdemucs/song/vocals.wav'; SR=16000
def die(m): sys.exit('STOP: '+m)

# ---------------------------------------------------------------- letters. Devanagari and Gurmukhi are laid out alike, so one table by place in the block serves both.
# Long vowels are one letter: measured on a real song that scored best (0.59 against 0.53 for aa, ee, oo)
_C={0x15:'k',0x16:'kh',0x17:'g',0x18:'gh',0x19:'n',0x1a:'ch',0x1b:'chh',0x1c:'j',0x1d:'jh',0x1e:'n',0x1f:'t',0x20:'th',0x21:'d',0x22:'dh',0x23:'n',0x24:'t',0x25:'th',0x26:'d',0x27:'dh',0x28:'n',0x2a:'p',0x2b:'ph',0x2c:'b',0x2d:'bh',0x2e:'m',0x2f:'y',0x30:'r',0x32:'l',0x33:'l',0x35:'v',0x36:'sh',0x37:'sh',0x38:'s',0x39:'h'}
_V={0x05:'a',0x06:'a',0x07:'i',0x08:'i',0x09:'u',0x0a:'u',0x0b:'ri',0x0d:'e',0x0f:'e',0x10:'ai',0x11:'o',0x13:'o',0x14:'au'}
_M={0x3e:'a',0x3f:'i',0x40:'i',0x41:'u',0x42:'u',0x43:'ri',0x45:'e',0x47:'e',0x48:'ai',0x49:'o',0x4b:'o',0x4c:'au'}
CONS,VOWEL,MATRA=({chr(b+k):v for b in (0x900,0xa00) for k,v in t.items()} for t in (_C,_V,_M)); CONS['\u0a5c']='r'; VOWEL.update({'\u0a72':'i','\u0a73':'u'})
NUKTA={'k':'k','kh':'kh','g':'g','j':'z','d':'r','dh':'rh','ph':'f','s':'sh','y':'y','l':'l','n':'n','r':'r'}      # what a dot under the letter makes of it
NASAL='\u0901\u0902\u0a01\u0a02\u0a70'; HALANT='\u094d\u0a4d'; ADDAK='\u0a71'
TWIN=str.maketrans('еаосрхуі\u2019\u2018\u02bc','eaocpxyi\'\'\'')      # lookalikes that lyric sites hide in their text
def indic(w):
    """one Hindi or Punjabi word in the letters the listener knows, spelled as it is said: silent a's at the end and in the middle go"""
    u=[]; dbl=False      # pieces: [kind, letters, vowel, doubled]. '.' is the unwritten a
    for ch in w.replace('\u091c\u094d\u091e','\u0917\u094d\u092f').replace('\u0950','ओम').replace('\u0a74','ਇੱਕ ਓਅੰਕਾਰ'.replace(' ','')):
        if ch in CONS: c=CONS[ch]; u.append(['c',c[0]+c if dbl else c,'.',dbl]); dbl=False
        elif ch in VOWEL: u.append(['v',VOWEL[ch],'',False])
        elif ch in MATRA and u: u[-1][2 if u[-1][0]=='c' else 1]=MATRA[ch]
        elif ch in '\u093c\u0a3c' and u and u[-1][0]=='c': u[-1][1]=NUKTA.get(u[-1][1],u[-1][1])
        elif ch in HALANT and u: u[-1][2]=''
        elif ch in NASAL: u.append(['n','n','',False])
        elif ch==ADDAK: dbl=True
        elif ch=='\u0903': u.append(['n','h','',False])
        elif ch.isascii() and ch.isalpha(): u.append(['v',ch.lower(),'',False])
    if len(u)>1 and u[-1][2]=='.': u[-1][2]=''
    for i in range(len(u)-2,0,-1):      # vowel + consonant + (a) + consonant + vowel: the a is not said: kar(a)na, dhad(a)kan
        a,b,c=u[i-1:i+2]
        if b[0]=='c' and b[2]=='.' and not b[3] and (a[0]=='v' or a[2]) and c[0]=='c' and c[2] and not c[3]: b[2]=''
    for i,x in enumerate(u[:-1]):
        if x[1]=='n' and x[0]=='n' and u[i+1][1][0] in 'pbm': x[1]='m'      # mumbai, lambi
    return ''.join(x[1]+x[2].replace('.','a') for x in u)
def roman(w):
    """the letters a-z and ' for one word; '' if it has none; None if it is in a script this cannot read"""
    w=ud.normalize('NFD',w).translate(TWIN)
    if re.search('[\u0900-\u097f\u0a00-\u0a7f]',w): return indic(w)
    if any(ud.category(c)[0]=='L' and not ud.name(c,'').startswith(('LATIN','MODIFIER')) for c in w): return None
    return re.sub("[^a-z']",'',w.lower().replace('ß','ss').replace('æ','ae').replace('ø','o').replace('ı','i')).strip("'")

# ---------------------------------------------------------------- lyrics
SPLIT=re.compile(r'[^\s\-\u2010-\u2015,.?!|;:"\u201c\u201d\u201e\u00ab\u00bb\u2026\u0964\u0965/~\u266a-\u266f()\[\]{}]+|[()\[\]{}]')
def read(path):
    """[{line, w, back, r}]; line counts every line of the file from 0, w is the word as written, r its letters for the listener"""
    with open(path,encoding='utf-8-sig') as f: L=f.read().split('\n')
    out=[]; num=[]; odd=[]; strange=[]
    for i,l in enumerate(L):
        if l.lstrip().startswith('#'): continue
        if l.lstrip().startswith('['): die(f'line {i+1} is a heading, not sung: take it out or put # before it: {l.strip()}')
        num+=[f'line {i+1} "{x}"' for x in re.findall(r'\S*\d\S*',l)]; b=re.search(r'[()\[\]{}]',l); deep=int(bool(b) and b.group() in ')]}')
        for t in SPLIT.findall(l):
            if t in '([{': deep+=1
            elif t in ')]}': deep=max(0,deep-1)
            else:
                r=roman(t); out.append(dict(line=i,w=t,back=deep>0,r=r))
                if r is None: strange.append(f'line {i+1} "{t}"')
                elif not r and not re.search(r'\d',t): odd.append(f'line {i+1} "{t}"')
    if num: die('write numbers the way they are sung (24 as "twenty four", 2Pac as "Tupac"): '+', '.join(num[:12]))
    if strange: die('I read Latin, Devanagari and Gurmukhi letters only. Write these as they sound: '+', '.join(strange[:12]))
    if odd: die('no letters in: '+', '.join(odd[:12])+'. Write & as "and", take lone signs out')
    if not out: die('audio/lyrics.txt has no words')
    return out

# ---------------------------------------------------------------- listening
_ear={}
def voice(path,sr=SR):
    import librosa,soundfile as sf
    y,s=sf.read(path,always_2d=True); return librosa.resample(y.mean(1),orig_sr=s,target_sr=sr)
def ear():
    import torch,torchaudio
    if not _ear:
        B=torchaudio.pipelines.MMS_FA; m=B.get_model().eval(); _ear.update(m=m,tok=B.get_tokenizer(),al=B.get_aligner(),dev='cpu')
        try: _ear['m']=m.to('cuda'); _ear['dev']='cuda'
        except Exception: _ear['m']=m.to('cpu')      # no graphics card, or its memory is full: the same result, some 25 times slower
    return _ear
def hear(v):
    """(how likely each letter is at each moment, seconds per moment)"""
    import torch
    E=ear(); em=[]; n=SR*30
    with torch.inference_mode():
        for a in range(0,len(v),n):
            c=torch.tensor(v[a:a+n],dtype=torch.float32)[None]
            if c.shape[1]<800: break
            try: q=E['m'](c.to(E['dev']))
            except RuntimeError:
                if E['dev']=='cpu': raise
                print('graphics card is busy or full: going on without it, slower'); E['m']=E['m'].to('cpu'); E['dev']='cpu'; torch.cuda.empty_cache(); q=E['m'](c)
            em.append(q[0][0].cpu())
    em=torch.cat(em); return em,len(v)/len(em)/SR
def joins(v,em,w=100):
    """hear() cuts the voice every 30 s and is nearly deaf at the cuts; one lost word there can push the next lines seconds off. This hears 10 s to both sides of each cut and puts the 2 s around it (w moments of 20 ms) back in"""
    n=SR*30; one=1499; out=em.clone(); at=0      # 30 s give 1499 moments
    for b in range(n,len(v),n):
        at+=one; q,_=hear(v[b-10*SR:b+10*SR]); k=min(w,len(em)-at,len(q)-500); out[at-w:at]=q[499-w:499]
        if k>0: out[at:at+k]=q[500:500+k]
    return out
def both(v,R):
    """first pass, and its correction at the cuts: taken only where a word was heard badly (under .25) or lands over .05 s away"""
    em,step=hear(v); A=fit(em,step,R)
    if len(v)<=SR*30: return A
    B=fit(joins(v,em),step,R); use=[a[2]<.25 or abs(a[0]-b[0])>.05 for a,b in zip(A,B)]
    while True:
        T=[b if u else a for a,b,u in zip(A,B,use)]; bad=[i for i in range(1,len(T)) if T[i][0]<T[i-1][0]]
        if not bad: return T
        for i in bad: use[i]=use[i-1]=True      # mixing must not turn the order round
def fit(em,step,R,at=0.):
    """[(start, end, certainty)] for the words R (letters), laid over em in order"""
    E=ear(); S=E['al'](em,E['tok'](R)); return [(at+s[0].start*step,at+s[-1].end*step,sum(x.score for x in s)/len(s)) for s in S]

if __name__=='__main__':
    os.chdir(AUDIO); W=read('lyrics.txt'); v=voice(VOICE)
    try: T=both(v,[w['r'] for w in W])
    except RuntimeError as e: die(f'{len(W)} words do not fit into {len(v)/SR:.0f} s of voice. Are these the lyrics of this recording? ({str(e)[:120]})')
    out=[dict(line=w['line'],w=w['w'],s=round(s,3),e=round(e,3),p=round(float(p),2),**({'back':True} if w['back'] else {})) for w,(s,e,p) in zip(W,T)]
    with open('timing.json','w') as f: json.dump(out,f)
    for i in sorted({o['line'] for o in out}): print(i,' '.join(f"{o['w']}@{o['s']}-{o['e']}({o['p']})" for o in out if o['line']==i))
