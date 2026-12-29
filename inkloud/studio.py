"""Taste, storyboard, shelf, openings, scores, results, dashboard. Used through inkloud.py; keeps no state of its own."""
import datetime,hashlib,html,json,math,os,re,shutil,statistics,subprocess as sp
E=None      # inkloud.py puts itself here
SHAPE={'9x16':(1080,1920),'4x5':(1080,1350),'16x9':(1920,1080)}
PARTS5=('story','readability','movement','timing','look')
WHAT=['style','opening','story','storyboard','cover','lettering','colour','character','camera','song']
SHELF=['character','prop','light','move','camera','opening','lettering']
today=lambda: datetime.date.today()
def digest(p):
    with open(p,'rb') as f: return hashlib.sha256(f.read()).hexdigest()[:16]
def inside(slug,p):
    """a file named from the reel's folder or from the project root"""
    q=os.path.join(E.PROJ,slug,p); return p if os.path.isabs(p) else os.path.abspath(p) if not os.path.exists(q) and os.path.exists(p) else q
def picture(p):
    from PIL import Image
    if not os.path.isfile(p): E.die(f'no such picture: {p}')
    try: im=Image.open(p); im.load(); return im.convert('RGB')
    except Exception: E.die(f'not a picture: {p}')
def font(n,t=''):
    from PIL import ImageFont
    for f in (*(['C:/Windows/Fonts/Nirmala.ttc'] if re.search('[\u0900-\u0d7f]',t) else []),'C:/Windows/Fonts/segoeuib.ttf','C:/Windows/Fonts/arialbd.ttf'):
        if os.path.exists(f): return ImageFont.truetype(f,n)
    return ImageFont.load_default()
def sheet(cells,out,w=300,cols=4,note=lambda i:''):
    """cells: [(label, picture)]"""
    from PIL import Image,ImageDraw
    h=max(round(w*c.height/c.width) for _,c in cells); cols=min(cols,len(cells)); rows=math.ceil(len(cells)/cols); two=26*any('\n' in t for t,_ in cells); S=Image.new('RGB',(cols*(w+14)+14,rows*(h+52+two)+14),(24,24,28)); d=ImageDraw.Draw(S)
    for i,(t,c) in enumerate(cells):
        x,y=14+(i%cols)*(w+14),14+(i//cols)*(h+52+two); S.paste(c.resize((w,round(w*c.height/c.width))),(x,y+34+two)); f=font(18,t)
        for n,l in enumerate(t.split('\n')[:2]):
            l=' '.join(l.split()); full=l
            while d.textlength(l,font=f)>w and len(l)>4: l=full[:len(l.rstrip('.'))-2].rstrip()+'...'
            d.text((x,y+6+26*n),l,font=f,fill=(255,235,190))
    os.makedirs(os.path.dirname(out),exist_ok=True); S.save(out,quality=90); return out

# ---------------------------------------------------------------- taste
def cmd_pick(a):
    """what the user chose, what they passed over, and why, in their words"""
    over=[x.strip() for x in (a.over or '').split(',') if x.strip()]; T=E.load('taste.json',[]); st=E.load('styles.json',{})
    if a.chose=='none' and not over: E.die('nothing chosen and nothing turned down: give --over')
    if a.chose in over: E.die('the same thing cannot be chosen and turned down')
    if a.what=='style':
        bad=[x for x in [a.chose,*over] if x!='none' and x not in st]
        if bad: E.die(f"not in the styles list: {', '.join(bad)}. Write look/name")
        if st.get(a.chose,{}).get('blocked'): E.die(f"{a.chose}: {st[a.chose]['blocked']}")
    if a.slug: j=E.job(a.slug)
    letter=a.chose; kind=lambda x:x
    if a.what=='opening':
        o=(j if a.slug else {}).get('openings',{})
        if any(x not in o for x in [a.chose,*over] if x!='none'): E.die('show the openings first (openings), then pick by letter, with --slug')
        kind=lambda x:o[x]['kind'] if x in o else x
    if a.what=='cover' and a.chose!='none':
        if not a.kind: E.die('say what the cover shows: --kind "face", "big word"..')
        kind=lambda x:a.kind if x==a.chose else 'cover '+x
    M=E.moods(a.mood or ''); T.append(dict(date=E.now(),slug=a.slug,what=a.what,chose=kind(a.chose),over=[kind(x) for x in over],why=(a.why or '').strip(),moods=M)); E.save('taste.json',T)
    if a.slug: j.setdefault('picks',{})[a.what]=letter; j['picks'].update({a.what+'_kind':kind(letter)} if a.what in ('opening','cover') else {}); E.savejob(a.slug,j)
    print('remembered: '+a.what+' '+kind(letter)+(f" over {', '.join(kind(x) for x in over)}" if over else '')+('' if a.why else '. No reason given: ask only if it helps the next choice'))
def liking(name,M=()):
    """-1..1: how the user met this choice before; the same kind of song counts more; pulled to 0 while there is little to go on"""
    s=n=0.
    for t in E.load('taste.json',[]):
        w=1. if set(M)&set(t['moods']) or not t['moods'] else .4
        if t['chose']==name: s+=w; n+=w
        elif name in t['over']: s-=w; n+=w
    return s/(n+2)
def cmd_taste(a):
    T=[t for t in E.load('taste.json',[]) if (not a.what or t['what']==a.what)]; M=E.moods(a.mood or '')
    if M: T.sort(key=lambda t:(not set(M)&set(t['moods']),))
    print(f'# What the user chose before: {len(T)} choices'+('' if len(T)>=5 else '. Few choices: a hint, not a rule'))
    for t in T[:a.max]: print(f"- {t['date']} {t['what']}{' ('+t['slug']+')' if t.get('slug') else ''}: {t['chose']}"+(f" over {', '.join(t['over'])}" if t['over'] else '')+(f" for {', '.join(t['moods'])}" if t['moods'] else '')+(f". Why: \"{t['why']}\"" if t['why'] else '. No reason given'))
    said=[(k,q) for k,x in E.runs().items() for q in x.get('said',[])]
    if said: print('\n# What they said about finished reels'); [print(f'- {k}: "{q}"') for k,q in said[-12:]]

# ---------------------------------------------------------------- storyboard
def board_state(slug):
    """(problem or None, fingerprint of the board and its pictures)"""
    j=E.job(slug); P=os.path.join(E.PROJ,slug); p=os.path.join(P,'plan','board.json')
    if not os.path.exists(p): return 'plan/board.json is missing',None
    try:
        with open(p,encoding='utf8') as f: B=json.load(f)
        S=B['scenes']; dur=float(B['seconds']); rows=[(str(s['name']),float(s['start']),float(s['end']),s['still'],str(s['shows'])) for s in S]
    except (json.JSONDecodeError,KeyError,TypeError,ValueError) as e: return f'plan/board.json is not complete ({type(e).__name__} {e}). It needs seconds and scenes with name, start, end, still, shows',None
    if not rows: return 'the board has no scenes',None
    at=0.; W,H=SHAPE[j['format']]; key=[]
    for n,s,e,q,_ in rows:
        if abs(s-at)>.05: return f'{n} starts at {s} but the scene before ends at {at}',None
        if e<=s: return f'{n} ends before it starts',None
        q=inside(slug,q); im=picture(q); at=e; key.append(f'{n}|{s}|{e}|{digest(q)}')
        if abs(im.width/im.height-W/H)>.01: return f"{n}: the picture is {im.width}x{im.height}, not the shape of {j['format']}",None
    if abs(at-dur)>.05: return f'the scenes end at {at} s, the reel at {dur} s',None
    if len({k.split('|')[3] for k in key})<len(key): return 'two scenes show the very same picture',None
    return None,hashlib.sha256('\n'.join(key).encode()).hexdigest()[:16]
def cmd_board(a):
    bad,key=board_state(a.slug)
    if bad: E.die(bad)
    P=os.path.join(E.PROJ,a.slug)
    with open(os.path.join(P,'plan','board.json'),encoding='utf8') as f: B=json.load(f)
    o=sheet([(f"{i+1}. {float(s['start']):.1f}-{float(s['end']):.1f} s\n{' '.join(s['name'].split())}",picture(inside(a.slug,s['still']))) for i,s in enumerate(B['scenes'])],os.path.join(P,'out','board.jpg'))
    j=E.job(a.slug); j['sheet']=key; E.savejob(a.slug,j)
    if j['format']!='16x9': print('for your own eyes, under Instagram\'s buttons:',sheet([(s['name'],ui(picture(inside(a.slug,s['still'])),j['format'])) for s in B['scenes']],os.path.join(P,'out','board-phone.jpg')))      # the yes counts for exactly this sheet
    for i,s in enumerate(B['scenes']): print(f"{i+1}. {float(s['start']):.1f} to {float(s['end']):.1f} s, {s['name']}: {s['shows']}")
    print(f'\nshow the user {o}\nthen: ok {a.slug} board "their words"')

# ---------------------------------------------------------------- openings
def cmd_openings(a):
    j=E.job(a.slug); kinds=[x.strip() for x in a.kinds.split(',') if x.strip()]
    if not 2<=len(a.pictures)<=4: E.die('give two to four pictures, best three')
    if len(kinds)!=len(a.pictures) or len({k.lower() for k in kinds})<len(kinds): E.die('--kinds must name each picture, and each differently: openings differ in kind, not in detail')
    C=[]
    for i,p in enumerate(a.pictures):
        im=picture(inside(a.slug,p)); W,H=SHAPE[j['format']]
        if abs(im.width/im.height-W/H)>.01: E.die(f"{p} is {im.width}x{im.height}, not the shape of {j['format']}")
        C.append((f"{'ABCD'[i]}  {kinds[i]}",im))
    if len({digest(inside(a.slug,p)) for p in a.pictures})<len(a.pictures): E.die('two of these are the same picture')
    P=os.path.join(E.PROJ,a.slug); o=sheet(C,os.path.join(P,'out','openings.jpg'),w=330)
    new={'ABCD'[i]:dict(file=os.path.abspath(inside(a.slug,p)).replace('\\','/'),kind=kinds[i],key=digest(inside(a.slug,p))) for i,p in enumerate(a.pictures)}
    if new!=j.get('openings') and j.get('picks',{}).pop('opening',None): j['picks'].pop('opening_kind',None); print('the pictures changed, so the old choice is forgotten')
    j['openings']=new; E.savejob(a.slug,j)
    print(f'show the user {o}\nthen: pick opening B --slug {a.slug} --over A,C --why "their words"')

# ---------------------------------------------------------------- shelf
def shelf(): return os.path.join(E.ROOT,'inkloud','shelf')
def items():
    o={}
    for t in SHELF:
        d=os.path.join(shelf(),t)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p=os.path.join(d,n,'item.json')
            if os.path.exists(p):
                try:
                    with open(p,encoding='utf-8-sig') as f: x=json.load(f); x['used'],x['what'],x['limits'],x['look'],x['type'],x['use']; o[f'{t}/{n}']=x
                except (OSError,ValueError,KeyError,TypeError): print(f'CAREFUL: {p} is damaged; this thing is left out')
    return o
def cmd_shelf(a):
    I=items()
    if a.show:
        if a.show not in I: E.die('not on the shelf: '+a.show)
        x=I[a.show]; print(json.dumps(x,indent=1,ensure_ascii=False)); print('folder:',os.path.join(shelf(),a.show)); return
    fam=E.looks().get(a.look,{}).get('family') if a.look else None
    I={k:x for k,x in I.items() if (not a.type or x['type']==a.type) and (not a.look or x['look'] in (a.look,fam,'all'))}
    print(f'{len(I)} on the shelf'+('' if I else ' for this; build new and shelve what works'))
    for k,x in sorted(I.items(),key=lambda q:-len(q[1]['used'])): print(f"- {k} [{x['look']}] {x['what']} Used in {len(x['used'])} reel{'s'*(len(x['used'])!=1)}. Limits: {x['limits']}")
def cmd_shelve(a):
    t,_,n=a.id.partition('/')
    if t not in SHELF or not re.fullmatch(r'[a-z0-9-]+',n): E.die('write it as type/name; types: '+', '.join(SHELF))
    if a.look not in ('all','blender','canvas',*E.looks()): E.die('unknown look')
    D=os.path.join(shelf(),t,n)
    if os.path.exists(D) and not a.update: E.die('that is on the shelf already; use --update to replace it')
    F=[inside(a.slug,x.strip()) for x in a.files.split(',') if x.strip()]; still=inside(a.slug,a.still) if a.still else None
    miss=[f for f in F+([still] if still else []) if not os.path.isfile(f)]
    if not F or miss: E.die('no such file: '+', '.join(miss or ['(none given)']))
    if len({os.path.basename(f) for f in F})<len(F): E.die('two files have the same name')
    if any(re.search(r'\.(mp4|mov|webm|mkv|mp3|wav|m4a|blend1)$',f,re.I) for f in F): E.die('the shelf holds code, drawings and stills, not videos or songs')
    if sum(os.path.getsize(f) for f in F)>30e6: E.die('over 30 MB: save the code that makes it, not the result')
    if not still and t!='move' and t!='camera': E.die('give --still, a picture that shows it')
    old=items().get(a.id,{}); tmp=D+'.new'; shutil.rmtree(tmp,ignore_errors=True); os.makedirs(tmp)
    for f in F: shutil.copy2(f,os.path.join(tmp,os.path.basename(f)))
    if still: picture(still).save(os.path.join(tmp,'still.jpg'),quality=88)
    with open(os.path.join(tmp,'item.json'),'w',encoding='utf8') as f: json.dump(dict(name=n,type=t,look=a.look,what=a.what,use=a.use,limits=a.limits,proof=a.proof,origin=a.slug,files=[os.path.basename(f) for f in F],used=sorted({a.slug,*old.get('used',[])}),date=E.now()),f,indent=1,ensure_ascii=False)
    if os.path.exists(D):
        k=os.path.join(shelf(),'old',f'{t}-{n}-{datetime.datetime.now():%Y%m%d%H%M%S}'); os.makedirs(os.path.dirname(k),exist_ok=True); shutil.move(D,k)
    os.replace(tmp,D); print('on the shelf:',a.id)
def cmd_take(a):
    I=items(); j=E.job(a.slug)
    if a.id not in I: E.die('not on the shelf: '+a.id)
    k=j.get('look'); own=I[a.id]['look']
    if k and own not in (k,E.looks()[k].get('family'),'all'): E.die(f"{a.id} is made for {own}; this reel is {k} and cannot use its code. Use its picture as an idea: {os.path.join(shelf(),a.id,'still.jpg')}")
    d=os.path.join(E.PROJ,a.slug,'shelf',a.id.replace('/','-'))
    if os.path.exists(d): E.die(f'already taken: {d}')
    shutil.copytree(os.path.join(shelf(),a.id),d); j.setdefault('shelf',[]).append(a.id); E.savejob(a.slug,j); print(f"copied to {d}\nhow to use it: {I[a.id]['use']}\nlimits: {I[a.id]['limits']}")

# ---------------------------------------------------------------- quality score
def cmd_score(a):
    j=E.job(a.slug)
    if 'check' not in j['done']: E.die('score the finished, checked video')
    try:
        with open(a.report,encoding='utf-8-sig') as f: q=json.load(f)
    except (OSError,ValueError) as e: E.die(f'cannot read the report: {e}')
    if not isinstance(q,dict): E.die('the report must be one object with by, '+', '.join(PARTS5))
    bad=[]
    for k in PARTS5:
        x=q.get(k)
        if not isinstance(x,dict) or not isinstance(x.get('mark'),(int,float)) or isinstance(x.get('mark'),bool) or not 1<=x['mark']<=5: bad.append(f'{k}.mark must be 1 to 5'); continue
        if len(str(x.get('proof','')))<15: bad.append(f'{k}.proof: name the seconds or frames that show it')
        if x['mark']<5 and len(str(x.get('better','')))<10: bad.append(f'{k}.better: what would have earned the next mark')
    if len(str(q.get('by','')))<3: bad.append('by: who scored; not someone who built the reel')
    if bad: E.die('nothing was stored.\n - '+'\n - '.join(bad))
    S={k:q[k]['mark'] for k in PARTS5}; S['total']=round(sum(q[k]['mark']-1 for k in PARTS5)/len(PARTS5)/4*100); S['weakest']=min(PARTS5,key=lambda k:q[k]['mark']); S['better']=str(q[S['weakest']].get('better','')); j['score']=S; E.savejob(a.slug,j)
    p=[(x['score']['total'],k) for k,x in E.runs().items() if x.get('score')]; print(f"score {S['total']} of 100. Weakest: {S['weakest']} ({S[S['weakest']]} of 5). {S['better']}"+(f"\nearlier reels: {', '.join(f'{k} {v}' for v,k in sorted(p,reverse=True)[:6])}" if p else '')+'\nThis is a judgement by an AI, good for comparing our own reels, not a promise of views.')

# ---------------------------------------------------------------- results
def age(x,r): return (datetime.date.fromisoformat(r['date'])-datetime.date.fromisoformat(x['posted'])).days if x.get('posted') else None
def cmd_posted(a):
    R=E.runs(); own=a.slug not in R and os.path.exists(E.jobfile(a.slug)); x=E.job(a.slug) if own else E.run_of(a.slug)[a.slug]; R[a.slug]=x; d=a.date or E.now()
    if own and 'send' not in x['done']: E.die('this reel was not sent yet')
    try: ok=datetime.date.fromisoformat(d)<=today()
    except ValueError: ok=False
    if not ok: E.die('--date must be a past day like 2026-12-28')
    R[a.slug]['posted']=d
    if a.url: R[a.slug]['url']=a.url
    E.savejob(a.slug,x) if own else E.save('runs.json',R); print(f'{a.slug} posted {d}. Read its numbers after 1, 3 and 7 days. Now write "Posted {d}" in its row of instagram/growth-plan.md')
def due():
    o=[]
    for k,x in E.runs().items():
        if not x.get('posted'): continue
        d=(today()-datetime.date.fromisoformat(x['posted'])).days; have=[age(x,r) for r in x.get('results',[])]
        for n,hi in ((1,2),(3,5),(7,10)):      # late numbers are not the same as day-1 numbers: a missed day stays missed
            if n<=d<=hi and not any(h is not None and n<=h<=hi for h in have): o.append((k,n))
    return o
def outcome(x,r=None):
    """viewers, and how strongly they reacted. A share or save says more than a like. react is None when likes, saves and shares were not read."""
    r=r or x.get('results') or []
    if not r: return None
    new=lambda q:(q['date'],q['viewers']); q=max(r,key=new); g=age(x,q); full=[z for z in r if all(z.get(k) is not None for k in ('likes','saves','shares'))]; z=max(full,key=new) if full else None; per=lambda k:100*z[k]/max(1,z['viewers'])
    return dict(early=g is not None and g<1,age=g,viewers=q['viewers'],date=q['date'],react=None if not z else per('likes')+3*per('saves')+5*per('shares')+800*z.get('follows',0)/max(1,z['viewers']),per={k:per(k) for k in ('likes','saves','shares')} if z else {})
AGES=((7,10),(3,5),(1,2))
def fair(R):
    """numbers of the same age where nearly every reel has them, else the latest ones. (outcomes, the days compared or None)"""
    O={k:outcome(x) for k,x in R.items()}; O={k:o for k,o in O.items() if o and not o['early']}      # a reel of a few hours cannot be compared
    for lo,hi in AGES:
        S={k:[q for q in R[k]['results'] if age(R[k],q) is not None and lo<=age(R[k],q)<=hi] for k in O}; S={k:q for k,q in S.items() if q}
        if len(S)>=3 and len(S)>=.8*len(O): return {k:outcome(R[k],q) for k,q in S.items()},(lo,hi)
    return O,None
def pull(pred):
    """how reels that match did against all others: sum of log differences, shrunk hard while there are few"""
    R=E.runs(); O,_=fair(R)
    if len(O)<3: return 0.,0
    mean=lambda f,K: sum(f(O[k]) for k in K)/len(K); lv=lambda o:math.log(max(1,o['viewers'])); lr=lambda o:math.log(1+o['react']); A=list(O); m=[k for k in A if pred(R[k])]
    if not m: return 0.,0
    B=[k for k in A if O[k]['react'] is not None]; b=[k for k in m if k in B]; d=.6*(mean(lv,m)-mean(lv,A))+(.4*(mean(lr,b)-mean(lr,B)) if b else 0); n=len(m); return max(-1.,min(1.,d))*n/(n+4),n
def cmd_results(a):
    R=E.runs(); O=[(k,x,outcome(x)) for k,x in R.items() if outcome(x)]; O.sort(key=lambda q:-q[2]['viewers'])
    print(f'# Results of {len(O)} posted reels, latest numbers')
    for k,x,o in O: print(f"- {k}: {o['viewers']:,} viewers"+(f"; of every 100: {o['per']['likes']:.1f} liked, {o['per']['saves']:.1f} saved, {o['per']['shares']:.1f} shared" if o['per'] else '; likes, saves and shares not read')+(f". Posted {x['posted']}, read {o['age']} day{'s'*(o['age']!=1)} later" if o['age'] is not None else f". Read {o['date']}")+('. Too early to compare' if o['early'] else ''))
    F,days=fair(R); O=[(k,R[k],o) for k,o in F.items()]; print('\nThe groups below compare '+(f'numbers read {days[0]} to {days[1]} days after posting.' if days else 'the latest numbers of reels of different ages: older reels had more time.'))
    G={}
    for k,x,o in O:
        for g,v in (('look',x.get('look')),('style',x.get('style')),('opening',(x.get('picks') or {}).get('opening_kind')),('length','under 25 s' if (x.get('seconds') or 99)<25 else '25 to 32 s' if (x.get('seconds') or 99)<=32 else 'over 32 s')):
            if v: G.setdefault(g,{}).setdefault(v,[]).append(o['viewers'])
    for g,V in G.items():
        print(f'\nby {g}:')
        for v,q in sorted(V.items(),key=lambda z:-len(z[1])): print(f"  {v}: {len(q)} reel{'s'*(len(q)>1)}, "+(f'{q[0]:,} viewers' if len(q)==1 else f'middle {statistics.median(q):,.0f} viewers (from {min(q):,} to {max(q):,})')+('' if len(q)>=5 else '. Too few to say'))
    s=[(x['score']['total'],o['viewers']) for _,x,o in O if x.get('score')]
    print(f'\nDo our own scores agree with the viewers? '+('not enough scored reels yet' if len(s)<5 else f"agreement {rank(s):+.2f} on {len(s)} reels (1 = yes, 0 = no link)"))
    print('Songs, day and luck matter too. Reels posted on different days are not a fair test.')
def rank(s):
    def r(v): o=sorted(v); return [o.index(x)+(o.count(x)-1)/2 for x in v]
    a,b=r([x for x,_ in s]),r([y for _,y in s]); m=(len(s)-1)/2; d=math.sqrt(sum((x-m)**2 for x in a)*sum((y-m)**2 for y in b)); return sum((x-m)*(y-m) for x,y in zip(a,b))/d if d else 0.

# ---------------------------------------------------------------- phone preview and cover
def ui(im,fmt):
    """where Instagram draws over a reel: top bar, buttons on the right, name and caption at the bottom. Sizes are approximate."""
    from PIL import Image,ImageDraw
    W,H=1080,1920; S=Image.new('RGB',(W,H)); h=round(W*im.height/im.width); S.paste(im.resize((W,h)),(0,(H-h)//2)); o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o); f=font(38); w=(255,255,255,235)
    for y in range(420): d.line((0,H-420+y,W,H-420+y),fill=(0,0,0,int(150*y/420)))
    d.text((40,110),'Reels',font=font(52),fill=w)
    for y,t in ((1090,'likes'),(1250,'talk'),(1410,'send'),(1560,'...')): d.ellipse((950,y,1040,y+90),outline=w,width=6); d.text((995,y+112),t.replace('talk','comment'),font=font(26),fill=w,anchor='mm')
    d.ellipse((40,1610,120,1690),fill=(200,200,200,255)); d.text((140,1628),os.environ.get('INKLOUD_HANDLE', 'yourpage'),font=f,fill=w); d.text((40,1712),'First line of the caption ...',font=f,fill=w); d.text((40,1778),'Song title',font=font(32),fill=w); d.rectangle((0,1850,W,H),fill=(0,0,0,255))
    S.paste(o,(0,0),o); return S
def length(v):
    if not os.path.isfile(v): E.die('no such video: '+v)
    q=sp.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout.strip()
    try: return float(q)
    except ValueError: E.die('not a video: '+v)
def moments(t,dur):
    try: T=[float(x) for x in t.split(',') if x.strip()]
    except ValueError: E.die('--at takes seconds, like 0,4.2,17')
    late=[x for x in T if not 0<=x<dur]
    if late or not T: E.die(f"{', '.join(f'{x:g} s' for x in late) or 'no moment given'}: outside the film, which lasts {dur:.1f} s")
    return T
def grab(v,t,out):
    r=sp.run(['ffmpeg','-v','error','-y','-ss',f'{t:.3f}','-i',v,'-frames:v','1','-update','1',out],capture_output=True,text=True)
    if r.returncode or not os.path.exists(out): E.die(f'could not take a still at {t:.2f} s: '+(r.stderr[-200:] or 'no picture there; try a little earlier'))
def cmd_phone(a):
    """stills from the finished video, under Instagram's buttons"""
    j=E.job(a.slug); v=inside(a.slug,a.video); P=os.path.join(E.PROJ,a.slug,'out','phone'); T=moments(a.at,length(v)); C=[]; os.makedirs(P,exist_ok=True)
    for f in os.listdir(P):
        if re.fullmatch(r'phone-\d+\.jpg',f): os.remove(os.path.join(P,f))      # sheets of an earlier film
    for t in T: q=os.path.join(P,f'{t:.2f}.png'); os.path.exists(q) and os.remove(q); grab(v,t,q); C.append((f'{t:.2f} s',ui(picture(q),j['format'])))
    for n in range(0,len(C),12): print('look at',sheet(C[n:n+12],os.path.join(P,f'phone-{n//12+1}.jpg'),w=320))
    print(f'{len(C)} moments. Nothing was measured here. Look yourself: is a word or a face under a button, the name or the caption? The places of the buttons are approximate.')
def lines(P):
    """for each line of words the middle of its last word: everything stands, and nothing has begun to leave"""
    p=os.path.join(P,'audio','reel.json')
    if not os.path.exists(p): return []
    try:
        with open(p,encoding='utf8') as f: R=json.load(f)
        mid=lambda w:min(max((w['s']+w['e'])/2,w['s']+.25),max(w['s'],w['e']-.12))
        if R.get('cards'): return [mid(max((w for r in c for w in r),key=lambda w:w['s'])) for c in R['cards'] if any(c)]
        W=R.get('words',[]); k=lambda w:w.get('card',w.get('line')); return [mid(w) for w,n in zip(W,[*W[1:],None]) if n is None or (k(w)!=k(n) if k(w) is not None else n['s']-w['e']>.3)]
    except (ValueError,KeyError,TypeError,AttributeError): return []
def cmd_cover(a):
    """three cover ideas out of the finished video, cut the way the profile grid cuts them, and each one full size for the upload"""
    import numpy as np
    from PIL import Image,ImageFilter
    j=E.job(a.slug); v=inside(a.slug,a.video); D=os.path.join(E.PROJ,a.slug); P=os.path.join(D,'out','cover'); dur=length(v); os.makedirs(P,exist_ok=True); S=[]
    for f in os.listdir(P):
        if re.fullmatch(r'(cover-[ABC](-upload)?|covers)\.jpg',f): os.remove(os.path.join(P,f))
    T=moments(a.at,dur) if a.at else sorted({round(min(dur-.1,max(0,t)),2) for t in lines(D)} or {round(dur*(i+.5)/16,2) for i in range(16)})
    for t in T:
        f=os.path.join(P,f'{t:.2f}.png'); os.path.exists(f) and os.remove(f); grab(v,t,f); im=picture(f); w=min(im.width,im.height*3/4); h=w*4/3; c=im.crop((round((im.width-w)/2),round((im.height-h)/2),round((im.width+w)/2),round((im.height+h)/2))); g=np.asarray(c.convert('L').resize((90,120)),float)
        gx=np.abs(np.diff(g,axis=1)).mean(); mid=g[30:90,20:70].std()/(g.std()+1); S.append((g.std()/60+mid*.8+min(gx/12,1)-(1 if g.mean()<18 else 0),t,c,np.asarray(c.resize((12,16)),float),im))
    K=[]
    for s in S if a.at else sorted(S,key=lambda s:-s[0]):
        if a.at or all(np.abs(s[3]-k[3]).mean()>14 and abs(s[1]-k[1])>=3 for k in K): K.append(s)
        if len(K)==3: break
    for n,k in zip('ABC',K):
        k[2].save(os.path.join(P,f'cover-{n}.jpg'),quality=93); im=k[4]; W,H=1080,1920; h=round(W*im.height/im.width)
        big=im.resize((max(W,round(H*im.width/im.height)),H)); x=(big.width-W)//2; U=big.crop((x,0,x+W,H)).filter(ImageFilter.GaussianBlur(40)).point(lambda z:z*.4) if h<H-4 else Image.new('RGB',(W,H)); U.paste(im.resize((W,h)),(0,(H-h)//2)); U.save(os.path.join(P,f'cover-{n}-upload.jpg'),quality=94)
    print('look at',sheet([(f'{n}  {k[1]:.2f} s',k[2]) for n,k in zip('ABC',K)],os.path.join(P,'covers.jpg'),w=360),f'\nThe sheet shows the cut of the profile grid. cover-A-upload.jpg and so on are the full 1080x1920 files.'+('' if len(K)==3 else f'\nOnly {len(K)} that differ enough: give --at with better moments.')+f'\nPicked only by contrast, while the last word of a line is sung: open them, and give --at with up to three better moments if a face or word is cut or a line is unfinished. Then: pick cover B --slug {a.slug} --over A,C --kind "what it shows"')

# ---------------------------------------------------------------- dashboard
MONTHS='january february march april may june july august september october november december'.split()
def calendar():
    """rows of the posting queue that are still to come: [(reel, when, late)]"""
    p=os.path.join(E.ROOT,'instagram','growth-plan.md'); o=[]; R=E.runs()
    if not os.path.exists(p): return o
    with open(p,encoding='utf8') as f: t=f.read()
    m=re.search(r'## Posting queue(.*?)(\n## |\Z)',t,re.S)
    for l in (m.group(1) if m else '').split('\n'):
        c=[x.strip() for x in l.strip().strip('|').split('|')]
        if not l.startswith('|') or len(c)<4 or not c[0].isdigit() or 'Posted' in c[-1]: continue
        q=re.search(r'(?:instagram/\d+-|projects/)([a-z0-9-]+)',c[2]); k=[r for r in R if q and (r==q[1] or r.startswith(q[1]+'-'))]
        if len(k)==1 and R[k[0]].get('posted'): continue
        q=re.search(r'(\d{1,2}) ('+'|'.join(MONTHS)+')',c[-1].lower()); late=False
        if q:
            try: d=min((datetime.date(today().year+y,MONTHS.index(q[2])+1,int(q[1])) for y in (-1,0,1)),key=lambda d:abs((d-today()).days)); late=d<today()
            except ValueError: pass
        o.append((c[1],c[-1],late))
    return o
def waiting(s,j):
    """what this reel needs from the user right now, or ''"""
    P=os.path.join(E.PROJ,s); n=next((x for x in E.STAGES if x not in j['done']),None); has=lambda *f:os.path.exists(os.path.join(P,*f)); ok=j.get('ok',{}); k=j.get('picks',{})
    if n in ('listen','look','plan') and has('audio','timing.json') and not j.get('part'): return 'listen to out/song-clicks.wav and choose the part of the song'
    if n=='look' and not k.get('style') and os.path.isdir(os.path.join(P,'plan')) and any(f.startswith('style-') for f in os.listdir(os.path.join(P,'plan'))): return 'choose one of the styles'
    if n=='board':
        o='choose the first second (A, B or C)' if j.get('openings') and not k.get('opening') else ''
        try: bad,key=board_state(s)
        except (SystemExit,KeyError): bad,key='x',None
        if not bad and j.get('sheet')==key and ok.get('board',{}).get('key')!=key: o+=(' and ' if o else '')+'say yes or no to the scene pictures (out/board.jpg)'
        return o
    if n=='draft' and not ok.get(n): return 'may the rough video be made?'
    if n=='render' and not ok.get(n): return 'may the full video be made?'
    if n=='send' and not k.get('cover') and has('out','cover','covers.jpg'): return 'choose a cover'
    return ''
def cmd_dash(a):
    e=lambda s:html.escape(str(s)); R=E.runs(); L=[l for l in E.lessons() if not l.get('retired')]; J=E.jobs(); C=calendar(); T=E.load('taste.json',[]); I=items(); D=due(); O=sorted(((k,x,outcome(x)) for k,x in R.items() if outcome(x)),key=lambda q:-q[2]['viewers']); top=max([o['viewers'] for *_,o in O],default=1)
    def table(h,rows,empty): return '<p class=e>'+empty+'</p>' if not rows else '<div class=w><table><tr>'+''.join(f'<th>{x}' for x in h)+'</tr>'+''.join('<tr>'+''.join(f'<td>{c}' for c in r)+'</tr>' for r in rows)+'</table></div>'
    name=lambda k:(lambda x:f"{x['song']} <span class=s>{e(k)}</span>" if x.get('song') else e(k))({**R.get(k,{}),'song':e(R.get(k,{}).get('song') or '')}); tidy=lambda s:e(re.sub(r',? ?in `[^`]*`','',s).replace('`',''))
    X=E.load('styles.json',{}); sn=lambda t:(lambda x:f"{e(x['name'])} <span class=s>{e(t)}</span>" if x else e(t))(X.get(t)); day=lambda d:(lambda q:f'{q.day} {MONTHS[q.month-1].capitalize()}')(datetime.date.fromisoformat(d)); t0=datetime.datetime.now()
    work=[]; ask=[]
    for s,j in J.items():
        if j.get('dropped') or 'learn' in j['done']: continue
        n=[x for x in E.STAGES if x not in j['done']][0]; work.append([f"{e(j.get('song') or s)} <span class=s>{e(s)}</span>",sn(j['style']) if j.get('style') else 'not chosen yet',f"<progress max={len(E.STAGES)} value={len(j['done'])}></progress> next: {n}"])
        q=waiting(s,j)
        if q: ask.append(f"{e(j.get('song') or s)}: {e(q)}")
    ask+=[f"{e(R[k].get('song') or k)}: time to read its Instagram numbers (day {n}); Claude can do it" for k,n in D]+[f'{e(s)}: finished, but the engine has not learned from it yet' for s in E.owed()]
    B=f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Inkloud</title><style>
:root{{--b:#f6f4ef;--c:#fff;--t:#23212b;--s:#6b6775;--l:#e2ded4;--a:#5b3fc4}}@media(prefers-color-scheme:dark){{:root{{--b:#15141a;--c:#1f1d27;--t:#eeebf5;--s:#a29db0;--l:#353240;--a:#a893ff}}}}
body{{margin:0;background:var(--b);color:var(--t);font:16px/1.5 "Segoe UI",sans-serif}}main{{max-width:1080px;margin:auto;padding:28px 18px}}h1{{margin:0;font-size:30px}}h2{{font-size:19px;margin:0 0 10px}}section{{background:var(--c);border:1px solid var(--l);border-radius:12px;padding:18px;margin-top:16px}}.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}}.g section{{margin:0}}.g{{margin-top:16px}}.w{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:15px}}th{{text-align:left;color:var(--s);font-weight:600}}td,th{{padding:6px 10px 6px 0;border-top:1px solid var(--l);vertical-align:top}}tr:first-child th{{border:0}}.e,.s{{color:var(--s);margin:0}}.bar{{background:var(--a);height:9px;border-radius:5px;min-width:3px}}progress{{accent-color:var(--a);width:90px}}ul{{margin:0;padding-left:20px}}a{{color:var(--a)}}td .s,small{{font-size:13px;color:#9a97a6}}@media(max-width:600px){{.wide,td .s{{display:none}}section{{padding:14px}}td,th{{padding-right:7px;font-size:14px}}}}</style><main>
<h1>Inkloud</h1><p class=s>Made {t0.day} {MONTHS[t0.month-1].capitalize()} {t0:%Y, %H:%M}. It does not change by itself: ask Claude for a new one.</p>
<section><h2>Waiting for you</h2>{'<ul>'+''.join(f'<li>{x}' for x in ask)+'</ul>' if ask else '<p class=e>Nothing.</p>'}</section>
<section><h2>Reels in work</h2>{table(['Reel','Style','Progress'],work,'None right now.')}</section>
<section><h2>Posting calendar</h2>{table(['Reel','When'],[[tidy(n),tidy(w)+(' <b>This day has passed.</b>' if l else '')] for n,w,l in C],'Nothing planned.')}<p class=s>From instagram/growth-plan.md.</p></section>
<section><h2>Results</h2>{table(['Reel','Viewers','<span class=wide></span>','Likes','Saves','Shares','Numbers from'],[[name(k)+(' <small>(new, too early to compare)</small>' if o['early'] else ''),f"{o['viewers']:,}",f'<div class="bar wide" style="margin-top:8px;width:{max(2,round(160*o["viewers"]/top))}px"></div>',*[e(max(x['results'],key=lambda r:(r['date'],r['viewers'])).get(q,'')) for q in ('likes','saves','shares')],day(o['date'])] for k,x,o in O],'No numbers yet.')}<p class=s>{len(O)} reels{', too few to prove what works' if len(O)<15 else ''}.</p></section>
<div class=g><section><h2>Trending songs</h2>{table(['Song','Why'],[[f'<a href="{e(x["source"])}">{e(x["name"])}</a>',e(x['why'])] for x in E.fresh('song')[:8]],'None noted in the last three weeks.')}</section><section><h2>Trending styles</h2>{table(['Style','Why'],[[f'<a href="{e(x["source"])}">{e(x["name"])}</a>',e(x['why'])] for x in E.fresh('style')[:8]],'None noted in the last two months.')}</section></div>
<div class=g><section><h2>Strongest lessons</h2><ul>{''.join(f"<li>{e(l['rule'])}" for l in sorted(L,key=lambda l:-E.weight(l))[:8])}</ul><p class=s>{len(L)} lessons from {len(R)} reels.</p></section><section><h2>Your choices</h2>{table(['What','You chose','Instead of','Why'],[[e(t['what'])+(f" <span class=s>{e(t['slug'])}</span>" if t.get('slug') else ''),sn(t['chose']),', '.join(e(X.get(o,{}).get('name',o)) for o in t['over']),e(t['why'])] for t in T[-8:][::-1]],'None stored yet.')}</section></div>
<section><h2>Shelf</h2>{table(['Thing','What it is','Used in'],[[e(k),e(x['what']),len(x['used'])] for k,x in I.items()],'Empty: finished reels fill it.')}</section></main></html>"""
    o=a.out or os.path.join(E.ROOT,'inkloud','dashboard.html'); E.write(o,B); print('open',o)
