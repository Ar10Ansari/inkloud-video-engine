"""Inkloud: one engine, many looks, and a memory that grows with every reel.   python inkloud/inkloud.py <command> -h

THE WORK, in this order: listen > look > plan > board > draft > review > render > finish > check > send > learn
  status                          reels in work, what waits for the user, what the memory holds
  new <slug> --song F --format 4x5       makes projects/<slug>, ready for listening
  setlook <slug> <look/style>     puts the chosen look's scripts in the project (listening work stays)
  step <slug> <stage> --proof F   marks a stage done; also: step <slug> show | undo | drop
  openings, board                 picture sheets for the user: three first seconds; one still of every scene
  ok <slug> board|draft|render "words"   the user's own yes. No video, not even a rough one, before it. One yes, one video
  check <video> [--slug S]        measures a finished video
  phone, cover                    stills under Instagram's buttons; three cover ideas
  score <slug> <report.json>      story, readability, movement, timing, look, each 1 to 5 with proof
  learn <slug> <report.json>      stores what this reel taught; also written to projects/learnings.md
CHOOSING
  suggest --mood sad,night        ranks the looks;  styles --mood romantic --kind 3d  ranks single styles
  pick style lemo/one-line --over a/b,c/d --why "words"   what the user chose and turned down;  taste  shows it
  brief <look> [--stage build]    the lessons that matter, strongest first;  teach  adds one from the user
  shelf, take, shelve             characters, props, lights, moves and camera paths shared between reels
AFTER POSTING
  posted <slug> --date D;  result <slug> --viewers N ..;  results;  said <slug> "words";  trend, trends, addstyle;  dash
"""
import argparse,contextlib,datetime,json,math,os,re,shutil,statistics,subprocess as sp,sys,time,wave
sys.stdout.reconfigure(encoding='utf8',errors='replace'); sys.stderr.reconfigure(encoding='utf8',errors='replace')
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.environ.get('INKLOUD_ROOT') or os.path.dirname(HERE)
BRAIN=os.environ.get('INKLOUD_BRAIN') or os.path.join(HERE,'brain'); PROJ=os.path.join(ROOT,'projects')
STAGES=['listen','look','plan','board','draft','review','render','finish','check','send','learn']
ASK=['board','draft','render']      # finish joins them when another film follows one that already passed the check
NEEDS=dict(listen='audio/timing.json with the word times',look='the picture the user chose; pick style and setlook come first',plan='PLAN.md',board='out/board.jpg; the board command and the user\'s ok come first',draft='the rough moving film',review='out/review.md',render='one of the final frames, or the full-size film',finish='the finished video with sound',check='made by the check command',send='the video that was sent',learn='made by the learn command')
PARTS=['listen','story','lyrics','build','camera','light','motion','render','finish','check','post']
MUST=['lessons.json','runs.json','looks.json','styles.json','taste.json','trends.json']
now=lambda: datetime.date.today().isoformat()
def die(m): sys.exit('STOP: '+m)
def read(p):
    try:
        with open(p,encoding='utf-8-sig') as f: return json.load(f)
    except (ValueError,OSError) as e: die(f'{p} is damaged ({e}).'+(' Older copies are in brain/backup' if BRAIN in p else ''))
def load(n,d):
    p=os.path.join(BRAIN,n)
    if os.path.exists(p): return read(p)
    if n in MUST: die(f'the memory file {p} is missing. Put back the newest copy from brain/backup before anything else')
    return d
def write(p,s):
    os.makedirs(os.path.dirname(p),exist_ok=True)
    with open(p+'.new','w',encoding='utf8',newline='\n') as f: f.write(s)
    for i in range(20):
        try: os.replace(p+'.new',p); return          # never leaves half a file behind
        except PermissionError: time.sleep(.05)      # another program is reading it
    os.replace(p+'.new',p)
def save(n,d):
    p=os.path.join(BRAIN,n); b=os.path.join(BRAIN,'backup',f'{n[:-5]}-{now()}.json')
    if os.path.exists(p) and not os.path.exists(b): os.makedirs(os.path.dirname(b),exist_ok=True); shutil.copy2(p,b)      # how it was this morning
    write(p,json.dumps(d,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
looks=lambda: load('looks.json',{}); lessons=lambda: load('lessons.json',[]); runs=lambda: load('runs.json',{}); stylesx=lambda: load('styles.json',{})
def slug_ok(s):
    if not re.fullmatch(r'[a-z0-9_][a-z0-9_-]*',s): die(f'"{s}" is not a good folder name: use small letters, numbers and dashes')
    return s
def jobfile(s): return os.path.join(PROJ,slug_ok(s),'inkloud.json')
def job(s):
    p=jobfile(s)
    if not os.path.exists(p): die(f'projects/{s} was not started with this engine (no inkloud.json). See status')
    return read(p)
def savejob(s,j): write(jobfile(s),json.dumps(j,indent=1,ensure_ascii=False)+'\n')
def jobs():
    o={}
    for d in sorted(os.listdir(PROJ)) if os.path.isdir(PROJ) else []:
        p=os.path.join(PROJ,d,'inkloud.json')
        if os.path.exists(p):
            try: o[d]=read(p); o[d]['done']
            except (SystemExit,KeyError,TypeError): o.pop(d,None); print(f'CAREFUL: {p} is damaged; this reel is left out',file=sys.stderr)
    return o
def owed(): return [s for s,j in jobs().items() if 'send' in j['done'] and 'learn' not in j['done'] and not j.get('dropped')]
def num(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

# ---------------------------------------------------------------- lessons
def weight(l):
    """how much a lesson counts: proven again and again > seen once; doubted ones sink fast, ones that never matter sink slowly"""
    return 1+math.log2(max(1,l.get('held',1)))+(.6 if l.get('by')=='user' else 0)-1.2*l.get('failed',0)-(0 if l.get('by')=='user' else .08*l.get('idle',0))
ABC=r'[\w\u0900-\u0d7f\u200c\u200d]'      # with the vowel signs of the Indian scripts, or different words look the same
def plain(s): return ' '.join(re.findall(ABC+'+',s.lower()))
def words(s): return {w[:6] for w in re.findall(ABC+'{2,}',s.lower()) if len(w)>3 or w>'\u0900'}-{'before','after','every','never','always','with','that','this','from','when','than'}
def like(a,b):
    if plain(a)==plain(b): return 1.
    x,y=words(a),words(b); return len(x&y)/max(1,min(len(x),len(y))) if min(len(x),len(y))>2 else 0.
def for_look(look):
    fam=looks().get(look,{}).get('family'); return [l for l in lessons() if not l.get('retired') and l['look'] in ('all',look,fam) and look not in l.get('not',[])]
def cmd_brief(a):
    if a.look!='all' and a.look not in looks(): die(f'no look called {a.look}. Looks: all, '+', '.join(looks()))
    j=job(a.slug) if a.slug else None
    L=for_look(a.look); rule=[l for l in L if l.get('always')]
    if a.stage:
        S=a.stage.split(','); bad=[s for s in S if s not in PARTS]
        if bad: die(f"no such part: {', '.join(bad)}. Parts: {', '.join(PARTS)}")
        L=[l for l in L if l['part'] in S]
    print("The look's own guide wins over these lessons, and the user's words win over both."); [print('ALWAYS: '+l['rule']) for l in rule]; L=[l for l in L if l not in rule]
    L.sort(key=lambda l:(-(l['look']!='all')*.5-weight(l))); cut=L[:a.max]
    if j: j['shown']=sorted({*j.get('shown',[]),*(l['id'] for l in cut)}); savejob(a.slug,j)      # only lessons that somebody read can prove useless
    print(f'\n# Lessons for {a.look}: {len(cut)} of {len(L)}, strongest first in each part')
    for p in PARTS:
        q=[l for l in cut if l['part']==p]
        if q: print(f'\n## {p}')
        for l in q: print(f"- [{l['id']}] {l['rule']}"+(f" ({l['why']})" if l.get('why') else '')+(' [the user said so]' if l.get('by')=='user' else '')+(f" [held {l['held']}x]" if l.get('held',1)>1 else '')+(' [doubted once: test it]' if l.get('failed') else ''))
    if len(L)>len(cut): print(f'\n{len(L)-len(cut)} weaker lessons not shown; use --max {len(L)}')
    r=[(k,x) for k,x in runs().items() if x['look']==a.look]
    if r: print('\n## Past reels in this look'); [print(f"- {k}: {x.get('note','')}"+(f" Score {x['score']['total']}, weakest {x['score']['weakest']}." if x.get('score') else '')+(f" User: \"{x['said'][-1]}\"" if x.get('said') else '')) for k,x in r]

# ---------------------------------------------------------------- choosing a look
SYN={}
for k,v in dict(romantic='love romance wedding tender',sad='heartbreak lonely melancholy tragic betrayal emotional',rap='hiphop hip-hop drill trap swagger',aggressive='angry hard diss',party='dance happy upbeat energetic fun edm',calm='slow soft quiet acoustic lofi lo-fi minimal chill',nostalgic='memory childhood',dark='night scary gothic',funny='playful comic cartoon comedy',epic='powerful dramatic myth theatrical cinematic',devotional='bhajan spiritual worship sufi',retro='vintage 80s 90s',electronic='techno synth',dreamy='space').items():
    for w in v.split(): SYN[w]=k
FORMATS=['9x16','4x5','16x9']
KINDS='aggressive calm dark devotional dreamy electronic epic funny nostalgic party rap retro romantic sad story'.split()
def moods(t): return [x for x in dict.fromkeys(SYN.get(m.strip(),m.strip()) for m in (t.lower().split(',') if isinstance(t,str) else t)) if x]
def fresh(kind,days=None):
    days=days or (60 if kind=='style' else 21)      # styles last longer than songs
    t=datetime.date.today(); return [x for x in load('trends.json',[]) if x['kind']==kind and (t-datetime.date.fromisoformat(x['date'])).days<=days]
def ranked(M,fmt=None,kind=None,look=None):
    """every style that fits, best first. One place for the sums, so suggest and styles always agree."""
    R=runs(); K=looks(); out=[]; hot={plain(n):t for t in fresh('style') for n in [t['name'],*t.get('styles',[])]}; last=sorted((x for x in R.values() if x.get('date')),key=lambda x:x['date'])[-5:]; PL={l:S.pull(lambda x,l=l:x.get('look')==l) for l in K}
    for n,x in stylesx().items():
        if x.get('blocked') or (kind and x['kind']!=kind) or (look and x['look']!=look) or (fmt and fmt not in made_for(x)): continue
        hit=[m for m in M if m in x['moods']]
        if M and not hit: continue
        s=2*len(hit)/max(1,len(M))+(.4 if hit and hit[0]==M[0] else 0); why=['fits '+', '.join(hit)] if hit else []; used=sum(v.get('style')==n for v in last)
        if used: s-=.3*used; why.append(f'used in {used} of the last {len(last)} reels')
        if x['proven']: s+=.3; why.append('proven')
        elif x.get('plan'): s-=.3; why.append('only a plan: its code must be written first, then a sample picture')
        else: why.append('new to us: needs a sample picture first')
        t=hot.get(plain(n)) or hot.get(plain(n.split('/')[1])) or hot.get(plain(x['name']))
        if t: s+=.5; why.append(f"trending ({t['date']})")
        g=S.liking(n,M)
        if abs(g)>.05: s+=1.2*g; why.append('the user chose it before' if g>0 else 'the user turned it down before')
        p,c=S.pull(lambda v,n=n:v.get('style')==n); q,d=(0,0) if apart(x) else PL[x['look']]
        if c or d: s+=1.2*p+.5*q
        if c: why.append(f"{c} reel{'s'*(c>1)} posted, {'above' if p>0 else 'below'} our usual")
        out.append((s,n,x,why))
    return sorted(out,key=lambda q:(-q[0],q[1]))
def asked(a):
    if not a.mood: return []
    M=moods(a.mood); known={m for x in stylesx().values() for m in x['moods']}; bad=[m for m in M if m not in known]
    if bad: print(f"Not known: {', '.join(bad)}. Known kinds: {', '.join(sorted(known))}\n")
    M=[m for m in M if m in known]
    if not M: die('give at least one known kind of song')
    return M
def cmd_styles(a):
    if a.look and a.look not in looks(): die('no such look: '+a.look)
    O=ranked(asked(a),a.format,a.kind,a.look)
    for s,n,x,w in O[:a.top]: print(f"{s:.2f}  {n}: {x['name']}. {x.get('what','')}\n      {'; '.join(w)}; {estimate(n,30)}; guide {x['guide']}")
    print(f'\n{len(O)} styles fit. The song kinds are our own judgement, not measured results. The user picks.')
def cmd_suggest(a):
    if a.seconds<=0: die('--seconds must be above 0')
    M=asked(a); O=ranked(M,a.format); K=looks(); n=0
    for l in dict.fromkeys(x['look'] for _,_,x,_ in O):
        n+=1
        if n>a.top: break
        q=[z for z in O if z[2]['look']==l]; print(f"{n}. {K[l]['name']} ({l})  best {q[0][0]:.2f}\n   {q[0][2]['what'] if apart(q[0][2]) else K[l]['what']}\n   styles: {', '.join(z[1].split('/')[1] for z in q[:4])}\n   {q[0][1].split('/')[1]}: about {estimate(q[0][1],a.seconds)}")
    c=sum(bool(x.get('results')) for x in runs().values()); print(f'\nBased on {len(runs())} reels, {c} with Instagram numbers. That is little proof: show the user two or three looks and let them pick.')
def made_for(x): return x.get('formats') or looks()[x['look']]['formats']      # a style may allow other formats than the look whose tools it uses
def apart(x): return '/looks/new/' in x['guide']                                # one of our invented styles: it borrows tools, so the look's times do not count for it
def estimate(st,sec):
    X=stylesx(); x=X[st]; T=[v for v in runs().values() if v.get('minutes') and v.get('seconds')]; own=[v for v in T if v.get('style')==st]
    P=sorted(v['minutes']/v['seconds']*sec for v in own or [v for v in T if not apart(x) and v['look']==x['look'] and not (v.get('style') in X and apart(X[v['style']]))])
    f=lambda m:f'{m:.0f} min' if m<90 else f'{m/60:.1f} hours'
    if not P: return f"{f(x['guess'][0]*sec/30)} to {f(x['guess'][1]*sec/30)} of rendering and finishing for {sec} s (a guess from its guide, never timed)" if x.get('guess') else 'an unknown render time (never measured)'
    return f"{f(statistics.median(P))} of rendering and finishing for {sec} s (measured on {len(P)} reel{'s'*(len(P)>1)}{'' if own else ' of this look'}"+(f', from {f(P[0])} to {f(P[-1])}' if len(P)>1 and P[-1]>1.3*P[0] else '')+')'
def keep_code(st,P):
    """a planned style was built in this reel: keep its code with its guide, so that the next reel starts from it"""
    x=stylesx()[st]; d=os.path.join(ROOT,os.path.dirname(x['guide']),'scripts')
    if apart(x) and os.path.isdir(os.path.join(P,'scripts')): shutil.copytree(os.path.join(P,'scripts'),d,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.png','*.jpg','*.mp4','*.wav','*.blend*')); return os.path.relpath(d,ROOT)
def cmd_addstyle(a):
    X=stylesx(); look=a.id.split('/')[0]
    if not re.fullmatch(r'[a-z0-9-]+/[a-z0-9_-]+',a.id) or look not in looks(): die('write it as look/name, with one of these looks: '+', '.join(looks()))
    if a.id in X and not a.update: die('that style exists; use --update')
    if not os.path.isfile(os.path.join(ROOT,a.guide)): die(f'no guide file: {a.guide}')
    M=moods(a.mood); known=KINDS; bad=[m for m in M if m not in known]
    if bad or not M: die(f"unknown kinds: {', '.join(bad)}. Known: {', '.join(sorted(known))}")
    fm=[x.strip() for x in a.formats.split(',')] if a.formats else X.get(a.id,{}).get('formats'); g=X.get(a.id,{}).get('guess')
    if fm and any(x not in FORMATS for x in fm): die('--formats must be some of: '+', '.join(FORMATS))
    if a.minutes:
        m=re.fullmatch(r'(\d+)-(\d+)',a.minutes); g=[int(m[1]),int(m[2])] if m else die('--minutes must look like 30-60: the guess for a reel of 30 seconds')
        if not 0<g[0]<=g[1]: die('--minutes must go from low to high')
    X[a.id]={**X.get(a.id,{}),**dict(name=a.name,look=look,kind=a.kind,what=a.what,moods=M,proven=X.get(a.id,{}).get('proven',False),guide=a.guide,source=a.source,date=now())}
    if fm: X[a.id]['formats']=fm
    if g: X[a.id]['guess']=g
    if apart(X[a.id]) and not X[a.id]['proven']: X[a.id]['plan']=True
    save('styles.json',X); print('added',a.id,'for',', '.join(M))
def cmd_trend(a):
    U=[u.strip() for u in a.source.split(',')]; kinds=KINDS; bad=[m for m in moods(a.mood) if m not in kinds]
    if any(not re.match(r'https?://\S+$',u) for u in U): die('--source must be the web pages where you saw it, with commas')
    if bad: die(f"unknown kinds: {', '.join(bad)}. Known: {', '.join(sorted(kinds))}")
    if a.styles and any(x.strip() not in stylesx() for x in a.styles.split(',')): die('--styles must name styles from our list')
    try: d=datetime.date.fromisoformat(a.date or now())
    except ValueError: die('--date must look like 2026-12-28')
    if d>datetime.date.today(): die('--date is in the future')
    T=[x for x in load('trends.json',[]) if not (x['kind']==a.kind and plain(x['name'])==plain(a.name))]; T.append(dict(kind=a.kind,name=a.name,why=a.why,moods=moods(a.mood),source=U[0],more=U[1:],styles=[x.strip() for x in (a.styles or '').split(',') if x.strip()],date=str(d),seen=now())); save('trends.json',T); print('noted',a.name)
def cmd_untrend(a):
    T=load('trends.json',[]); K=[x for x in T if plain(x['name'])!=plain(a.name)]
    if len(K)==len(T): die('no such trend')
    save('trends.json',K); print('removed',a.name)
def cmd_trends(a):
    for k in ('song','style'):
        F=sorted(fresh(k,a.days),key=lambda x:x['date'],reverse=True); print(f'{k}s still fresh: {len(F)}')
        for x in F: print(f"- {x['name']} ({x['date']}; {', '.join(x['moods'])}): {x['why']} {' '.join([x['source'],*x.get('more',[])])}"+(f" Our styles: {', '.join(x['styles'])}" if x.get('styles') else ''))
    q=[x.get('seen',x['date']) for x in load('trends.json',[]) if x['kind']=='style']; d=(datetime.date.today()-datetime.date.fromisoformat(max(q))).days if q else None
    if d is None or d>=14: print('\nThe style scout has not looked '+('yet' if d is None else f'for {d} days')+': ask the user whether to send it.')

# ---------------------------------------------------------------- a new reel
def cmd_new(a):
    slug_ok(a.slug); P=os.path.join(PROJ,a.slug)
    if os.path.exists(P): die(f'projects/{a.slug} already exists; pick another name')
    if a.slug in runs(): die(f'{a.slug} is the name of a finished reel in the memory; pick another name')
    if not os.path.isfile(a.song): die(f'song not found: {a.song}')
    if a.look: fits(a.look,a.format)
    o=owed()
    if o: die(f"{', '.join(o)} was sent but never learned from. Run learn for it first (or: step {o[0]} drop)")
    T=P+'.making'; shutil.rmtree(T,ignore_errors=True)
    for d in ('audio','scripts','out','plan'): os.makedirs(os.path.join(T,d))
    q=sp.run(['ffmpeg','-v','error','-y','-i',a.song,'-vn',os.path.join(T,'audio','song.wav')],capture_output=True,text=True,encoding='utf8',errors='replace')
    if q.returncode: shutil.rmtree(T,ignore_errors=True); die('ffmpeg could not read the song: '+(q.stderr or '').strip()[-300:])
    tools(os.path.join(T,'scripts')); open(os.path.join(T,'audio','lyrics.txt'),'a').close(); os.replace(T,P)
    title=a.title or os.path.splitext(os.path.basename(a.song))[0]; savejob(a.slug,dict(slug=a.slug,look=None,style=None,format=a.format,song=title,started=now(),done={}))
    print(f"ready: projects/{a.slug}\nnext: put the sung words in audio/lyrics.txt, then  \"{os.environ.get('INKLOUD_AUDIO_PYTHON') or 'python'}\" projects/{a.slug}/scripts/listen.py")
    old=[k for k,x in runs().items() if x.get('song') and min(len(plain(x['song'])),len(plain(title)))>2 and (plain(x['song']) in plain(title) or plain(title) in plain(x['song']))]
    if old: print(f"CAREFUL: we made this song before: {', '.join(old)}. Tell the user, and choose another part and another look.")
    if a.look: cmd_setlook(argparse.Namespace(slug=a.slug,style=a.look))
def tools(D):
    for f in os.listdir(os.path.join(HERE,'tools')):
        if f.endswith('.py'): shutil.copy2(os.path.join(HERE,'tools',f),os.path.join(D,f))
def fits(st,fmt):
    X=stylesx()
    if st not in X: die(f'{st} is not in the styles list. Write look/style, for example block-world/classic')
    if X[st].get('blocked'): die(f"{st}: {X[st]['blocked']}")
    if fmt not in made_for(X[st]): die(f"{st} is made for {', '.join(made_for(X[st]))}, this reel is {fmt}")
def cmd_setlook(a):
    j=job(a.slug); P=os.path.join(PROJ,a.slug); K=looks(); X=stylesx(); st=a.style; fits(st,j['format']); look=X[st]['look']; k=K[look]
    if 'plan' in j['done']: die('the plan is made for the old look; undo back to look first (step .. undo)')
    if j.get('style')==st: print('already set'); return
    D=os.path.join(P,'scripts')
    if j.get('look'):
        o=os.path.join(P,'old',f"scripts-{j['style'].replace('/','-')}-{datetime.datetime.now():%Y%m%d%H%M%S}"); os.makedirs(os.path.dirname(o),exist_ok=True); shutil.move(D,o); os.makedirs(D); print('the scripts of the old look are in',os.path.relpath(o,P))
    ig=shutil.ignore_patterns('__pycache__'); base=os.path.join(HERE,'looks',look); shop=os.path.join(base,'workshop','scripts')
    for src,dst in k.get('copy',{}).items(): shutil.copytree(os.path.join(base,src),os.path.join(P,dst),dirs_exist_ok=True,ignore=ig)
    name=st.split('/')[1]; run=''
    if os.path.exists(os.path.join(shop,'styles',name+'.py')): shutil.copytree(shop,D,dirs_exist_ok=True,ignore=ig); run=f'\nput STYLE={name} in front of every look.sh, final.sh and patch.sh command'
    own=os.path.join(ROOT,os.path.dirname(X[st]['guide']),'scripts')
    if apart(X[st]) and os.path.isdir(own): shutil.copytree(own,D,dirs_exist_ok=True,ignore=ig); run+='\nits own code, kept from an earlier reel, is in scripts'
    elif X[st].get('plan'): run+=f"\nONLY A PLAN: scripts holds the tools of {look}, not this style. Build it by the style guide, one still first. Time: {estimate(st,30)}, plus writing the code"+('' if j['format'] in k['formats'] else f"\nThe copied tools are set for {', '.join(k['formats'])}: change the picture size in them to {j['format']} before the first still")
    tools(D)
    if j['done'].pop('look',None): later(j,'look'); print('the look stage is open again: store the choice (pick style) and mark it')
    j.update(look=look,style=st,fps=k.get('fps',30)); savejob(a.slug,j); print(f"{a.slug} is now {st}\nguide: {k['guide']}"+(f"\nstyle guide: {X[st]['guide']}" if X[st]['guide']!=k['guide'] else '')+run)
def cmd_part(a):
    """the part of the song the user chose; every look cuts by this file"""
    j=job(a.slug); A=os.path.join(PROJ,a.slug,'audio'); c=os.path.join(A,'cut.json'); old=read(c) if os.path.exists(c) else {}
    with wave.open(os.path.join(A,'song.wav')) as w: n=w.getnframes()/w.getframerate()
    if not (0<=a.start<a.start+a.seconds<=n+.01 and a.seconds>=3): die(f'the part must lie inside the song, which lasts {n:.1f} s')
    if 'learn' in j['done']: die('this reel is finished and learned from')
    new={**{k:v for k,v in old.items() if k=='fade' or (k in ('cards','fix','join') and (old.get('start'),old.get('dur'))==(a.start,a.seconds))},'start':a.start,'dur':a.seconds}
    write(c,json.dumps(new,indent=1,ensure_ascii=False)+'\n'); j['part']=[a.start,a.seconds]
    if j['done'].pop('plan',None): later(j,'plan'); print('the plan was made for another part: plan again')
    savejob(a.slug,j); t=os.path.join(A,'timing.json'); print(f'part: {a.start} to {a.start+a.seconds:g} s of the song')
    if os.path.exists(t):
        W=read(t); I=[w for w in W if a.start<=w['s']<a.start+a.seconds]; cut=[w['w'] for w in W if w['s']<a.start<w['e']]
        if not I: print('CAREFUL: nothing is sung in it'); return
        print(f"first words: {' '.join(w['w'] for w in I[:4])}; last words: {' '.join(w['w'] for w in I[-4:])}")
        if cut: print(f'CAREFUL: it starts in the middle of "{cut[0]}"')
        if I[-1]['e']>a.start+a.seconds-.4: print(f"CAREFUL: the last word ends at {I[-1]['e']-a.start:.2f} s of {a.seconds:g}: leave 0.4 s after it")
def later(j,stage,own=True):
    """a stage is done again: everything after it is old, and so is every yes given for it"""
    i=STAGES.index(stage)
    for s in STAGES[i+1:]: j['done'].pop(s,None)
    for s in STAGES[i+(not own):]: j.get('ok',{}).pop(s,None)
def find(P,f): return next((os.path.abspath(p) for p in (([f] if os.path.isabs(f) else [os.path.join(P,f),os.path.abspath(f)]) if f else []) if os.path.isfile(p) and os.path.getsize(p)),None)
def cmd_step(a):
    j=job(a.slug); P=os.path.join(PROJ,a.slug); D=j['done']
    if a.stage=='drop': j['dropped']=now(); savejob(a.slug,j); print('dropped: it no longer waits to be learned from'); return
    if a.stage=='show': pass
    elif a.stage=='undo':
        if not D: die('nothing to undo')
        s=[x for x in STAGES if x in D][-1]
        if s=='learn': die('what was learned cannot be undone; start a new reel for a new version')
        del D[s]; later(j,s); savejob(a.slug,j); print('undone:',s)
    else:
        if a.stage not in STAGES: die('stages: '+' > '.join(STAGES))
        if a.stage in ('check','learn'): die(f'"{a.stage}" is set by the {a.stage} command itself')
        if 'learn' in D: die('this reel is finished and learned from; start a new one for a new version')
        miss=[s for s in STAGES[:STAGES.index(a.stage)] if s not in D]
        if miss: die('first finish: '+', '.join(miss))
        f=find(P,a.proof)
        if not f: die(f"needs --proof, a real file: {NEEDS[a.stage]}")
        if a.stage=='plan' and not j.get('part'): die(f'the part of the song is not stored. The user chooses it, then: part {a.slug} <start> <seconds>')
        if a.stage=='look':
            if not j.get('style'): die('no look set. After the user has chosen: pick style .., then setlook')
            if j.get('picks',{}).get('style')!=j['style']: die(f"the user's choice is not stored, or it is not {j['style']}. Run: pick style {j['style']} --slug {a.slug} --over .. --why \"their words\"")
        yes=j.get('ok',{}).get(a.stage)
        if a.stage=='finish' and j.get('film') and S.digest(f)!=j['film'] and not yes: die(f'another film already passed the check. A changed video needs its own yes. Ask first, then: ok {a.slug} finish "their words"')
        if a.stage in ASK and not yes: die(f'the user has not said yes to the {a.stage}. Ask first, then: ok {a.slug} {a.stage} "their words"')
        if a.stage=='board':
            bad,key=S.board_state(a.slug)
            if bad: die(bad)
            if key!=yes.get('key'): die('the board changed after the user said yes; show it again')
        if a.stage=='draft' and S.board_state(a.slug)[1]!=D['board'].get('key'): die('the board changed after it was approved; mark the board again first')
        if a.stage=='send':
            c=D['check']
            if not os.path.samefile(f,c['proof']) if os.path.exists(c['proof']) else True: die('this is not the video that was checked: '+c['proof'])
            if S.digest(f)!=c['key']: die('the video changed after it was checked; run check again')
        if a.stage=='render' or (a.stage=='finish' and yes): j.pop('film',None)
        later(j,a.stage); j.pop('dropped',None); D[a.stage]=dict(date=now(),proof=f,note=a.note or '',**(dict(yes=yes['words']) if yes else {}),**(dict(key=yes['key']) if a.stage=='board' else {})); savejob(a.slug,j)      # later() uses the yes up
    left=[s for s in STAGES if s not in D]; print(' '.join(('[x] ' if s in D else '[ ] ')+s for s in STAGES)); print('next: '+(f"{left[0]} ({NEEDS[left[0]]})"+(" ASK THE USER FIRST" if left[0] in ASK and left[0] not in j.get('ok',{}) else '') if left else 'nothing, this reel is complete'))
def cmd_ok(a):
    j=job(a.slug); miss=[s for s in STAGES[:STAGES.index(a.stage)] if s not in j['done']]; key=None
    if miss: die('ask when the stages before it are done, so the user knows what they agree to. Missing: '+', '.join(miss))
    if not a.words.strip(): die('give the words the user wrote')
    if a.stage=='board':
        bad,key=S.board_state(a.slug)
        if bad: die(bad)
        if j.get('sheet')!=key: die(f'the user has not seen this board: run board {a.slug}, show the sheet, then ask')
        if 'opening' not in j.get('picks',{}): die('the user has not picked the first second yet: openings, then pick opening')
    if a.stage=='finish' and not j.get('film'): die('no yes is needed: no film of this reel has passed the check yet')
    j.setdefault('ok',{})[a.stage]=dict(date=now(),words=a.words.strip(),**(dict(key=key) if key else {})); savejob(a.slug,j); print(f'the board is approved' if a.stage=='board' else f'the {a.stage} may be made now, once')

# ---------------------------------------------------------------- check
def cmd_check(a):
    import check
    j=job(a.slug) if a.slug else None
    if j: a.video=find(os.path.join(PROJ,a.slug),a.video) or a.video
    if j and a.quiet: die('--quiet is for the version without the song; the reel itself is checked with its sound')
    if j and a.reel: die('with --slug the project\'s own audio/reel.wav is used')
    reel=a.reel or (os.path.join(PROJ,a.slug,'audio','reel.wav') if j else None)
    if j:
        miss=[s for s in STAGES[:STAGES.index('check')] if s not in j['done']]
        if miss: die('first finish '+', '.join(miss))
        if 'learn' in j['done']: die('this reel is finished and learned from')
        f=j['done']['finish']['proof']
        if not os.path.exists(a.video) or not os.path.exists(f) or not os.path.samefile(a.video,f): die('this is not the video given at the finish stage: '+f)
        if not os.path.isfile(reel): die('audio/reel.wav, the cut song, is missing: the timing cannot be checked')
    elif a.reel and not os.path.isfile(a.reel): die('no such file: '+a.reel)
    if not os.path.isfile(a.video): die('no such video: '+a.video)
    film=S.digest(a.video); r=check.measure(a.video,j and j['format'],reel,a.quiet)
    if j: write(os.path.join(PROJ,a.slug,'out','check.txt'),'\n'.join(f'{x}  {t}' for x,t in r['lines'])+'\n')
    print('\n'.join(('FAIL  ' if x=='fail' else 'look  ' if x=='look' else 'ok    ')+t for x,t in r['lines']))
    if j:
      with locked():                                             # measuring takes half a minute; others may have worked meanwhile
        was=j['done']['finish']; j=job(a.slug)
        if j['done'].get('finish')!=was or S.digest(a.video)!=film: die('the reel or its film changed while it was measured; check again')
        later(j,'check'); j['done'].pop('check',None); j.pop('score',None)
        if r['ok']: j['film']=film; j['done']['check']=dict(date=now(),proof=os.path.abspath(a.video),key=film,seconds=r['seconds'],frames=r['frames'],look=[t for x,t in r['lines'] if x=='look'])
        savejob(a.slug,j); print('check passed and marked' if r['ok'] else 'not marked')
    sys.exit(0 if r['ok'] else 1)

# ---------------------------------------------------------------- learning
def cmd_learn(a):
    j=job(a.slug); R=runs(); L=lessons(); byid={l['id']:l for l in L}; miss=[s for s in STAGES[:-1] if s not in j['done']]
    if 'learn' in j['done'] or R.get(a.slug,{}).get('learned') is not None: die('this reel was already learned from')
    if miss: die('learn comes after the finished reel is sent. Missing: '+', '.join(miss))
    if not j.get('score'): die('score the reel first: score <slug> <report.json>')
    try:
        with open(a.report,encoding='utf-8-sig') as f: q=json.load(f)
    except (OSError,ValueError) as e: die(f'cannot read the report: {e}')
    bad=[f'"{k}" is missing' for k in ('note','plan_vs_result','minutes','held','failed','new') if not isinstance(q,dict) or k not in q]
    if not bad:
        for k in ('note','plan_vs_result'):
            if not isinstance(q[k],str) or len(q[k].strip())<20: bad.append(f'"{k}" must say it in a sentence')
        if not num(q['minutes']) or q['minutes']<=0: bad.append('"minutes" must be the measured render and finish time')
        for k in ('held','failed'):
            if not isinstance(q[k],list) or any(not isinstance(i,str) for i in q[k]): bad.append(f'"{k}" must be a list of ids'); q[k]=[]
            bad+=[f'{k}: there is no lesson {i}' for i in q[k] if i not in byid]
        if not isinstance(q['new'],list) or any(not isinstance(x,dict) for x in q['new']): bad.append('"new" must be a list of lessons'); q['new']=[]
        if not q['new'] and not q['held'] and not q['failed']: bad.append('nothing learned at all: list lessons that held or failed, or a new one')
        both=set(q['held'])&set(q['failed'])
        if both: bad.append(f'both held and failed: {sorted(both)}')
        for n,x in enumerate(q['new']):
            m=[k for k in ('part','rule','why','proof') if not isinstance(x.get(k),str) or not x[k].strip()]
            if m: bad.append(f'new[{n}] needs words for {", ".join(m)}'); x['rule']=str(x.get('rule','')); continue
            if x['part'] not in PARTS: bad.append(f"new[{n}].part must be one of {', '.join(PARTS)}")
            if x.get('look','all') not in ('all','blender','canvas',*looks()): bad.append(f"new[{n}].look is unknown: {x['look']}")
            if len(x['rule'])>240: bad.append(f'new[{n}].rule is too long: one clear order, under 240 letters')
            if any(like(x['rule'],y.get('rule',''))>=.6 for y in q['new'][:n]): bad.append(f'new[{n}] says the same as an earlier one in this report')
            same=sorted(((like(x['rule'],l['rule']),l) for l in L if not l.get('retired')),key=lambda z:-z[0])[:1]
            if same and same[0][0]>=.6 and not x.get('really_new'): bad.append(f"new[{n}] looks like {same[0][1]['id']} \"{same[0][1]['rule']}\". Put that id in held, or add \"really_new\": true")
    if bad: die('nothing was stored.\n - '+'\n - '.join(bad))
    H,F=set(q['held']),set(q['failed']); gone=[]
    for i in H: byid[i]['held']=byid[i].get('held',1)+1; byid[i].setdefault('reels',[]).append(a.slug); byid[i]['idle']=0
    for l in for_look(j['look']):              # read by an agent of this reel and it made no difference
        if l['id'] in j.get('shown',[]) and not l.get('always') and l['id'] not in H|F: byid[l['id']]['idle']=byid[l['id']].get('idle',0)+1
    for i in F: byid[i]['failed']=byid[i].get('failed',0)+1
    for l in L:
        if l.get('by')!='user' and not l.get('retired') and ((l.get('failed',0)>=2 and l['failed']*2>=l.get('held',1)) or (l.get('idle',0)>=8 and l.get('held',1)==1)): l['retired']=now(); gone.append(l['id'])
    n=max((int(l['id'][1:]) for l in L),default=0); add=[]
    for x in q['new']: n+=1; l=dict(id=f'L{n:03d}',look=x.get('look','all'),part=x['part'],rule=x['rule'].strip(),why=x['why'].strip(),proof=x['proof'],by='user' if x.get('by')=='user' else 'reel',held=1,reels=[a.slug],date=now()); L.append(l); add.append(l)
    c=j['done']['check']; R[a.slug]={**R.get(a.slug,{}),**dict(look=j['look'],style=j['style'],format=j['format'],song=j['song'],date=now(),seconds=c['seconds'],frames=c['frames'],minutes=q['minutes'],note=q['note'].strip(),plan_vs_result=q['plan_vs_result'].strip(),score=j['score'],picks=j.get('picks',{}),shelf=j.get('shelf',[]),learned=[l['id'] for l in add],**{k:j[k] for k in ('said','liked','posted','url','part') if k in j})}
    X=stylesx()
    if j['style'] in X:
        kept=keep_code(j['style'],os.path.join(PROJ,a.slug)); X[j['style']]['proven']=True; X[j['style']].pop('plan',None); save('styles.json',X)
        if kept: print(f"the code of this style is kept in {kept}. Correct its guide: it still holds guesses")
    for i in set(j.get('shelf',[])):
        p=os.path.join(S.shelf(),i,'item.json')
        if os.path.exists(p): x=read(p); x['used']=sorted({*x['used'],a.slug}); write(p,json.dumps(x,indent=1,ensure_ascii=False))
    save('lessons.json',L); save('runs.json',R); j['done']['learn']=dict(date=now(),proof=os.path.abspath(a.report)); savejob(a.slug,j)
    with open(os.path.join(PROJ,'learnings.md'),'a',encoding='utf8') as f: f.write(f"\n## {a.slug} ({now()})\n- {q['note'].strip()} Style: {j['style']}. Score {j['score']['total']} of 100, weakest: {j['score']['weakest']}. Render and finish: {q['minutes']:.0f} min.\n- Plan against result: {q['plan_vs_result'].strip()}\n"+''.join(f"- [{l['id']}] {l['rule']} {l['why']}\n" for l in add))
    print(f"learned: {len(add)} new, {len(H)} confirmed, {len(F)} doubted"+(f", retired {', '.join(gone)}" if gone else '')+f". The memory now holds {sum(not l.get('retired') for l in L)} lessons from {len(R)} reels.\nWhat of this reel could another one use? Put it on the shelf (shelve). Then: dash")
def run_of(s):
    R=runs()
    if s not in R: die(f'no finished reel called {s}. Known: '+', '.join(R))
    return R
def cmd_result(a):
    R=run_of(a.slug); d={k:getattr(a,k) for k in ('viewers','likes','saves','shares','follows','views','comments') if getattr(a,k) is not None}; D=a.date or now()
    if any(v<0 for v in d.values()) or not d['viewers']: die('numbers cannot be below 0, and viewers not 0')
    try: ok=datetime.date.fromisoformat(D)<=datetime.date.today()
    except ValueError: ok=False
    if not ok: die('--date must be a past day like 2026-12-28')
    old=next((x for x in R[a.slug].get('results',[]) if x['date']==D),{}); r=[x for x in R[a.slug].get('results',[]) if x['date']!=D]; r.append({**old,'date':D,**d}); R[a.slug]['results']=sorted(r,key=lambda x:x['date']); save('runs.json',R); print('stored',a.slug,r[-1])
def cmd_said(a):
    if not a.words.strip(): die('give the words of the user')
    R=runs(); own=a.slug not in R and os.path.exists(jobfile(a.slug)); x=job(a.slug) if own else run_of(a.slug)[a.slug]; R[a.slug]=x; x.setdefault('said',[]).append(a.words)
    if a.liked: x['liked']=x.get('liked',0)+{'yes':1,'no':-1}[a.liked]
    savejob(a.slug,x) if own else save('runs.json',R)      # before learn the words wait in the reel's own file
    if a.liked and x.get('style'): T=load('taste.json',[]); T.append(dict(date=now(),slug=a.slug,what='style',chose=x['style'] if a.liked=='yes' else 'none',over=[] if a.liked=='yes' else [x['style']],why=a.words,moods=[])); save('taste.json',T)
    print('stored. If this is a rule for later reels too, use teach')
def cmd_teach(a):
    L=lessons()
    if not a.rule.strip() or not a.why.strip(): die('a rule and its reason, please')
    if a.look not in ('all','blender','canvas',*looks()): die('unknown look')
    s=[l for l in L if like(a.rule,l['rule'])>=.6 and not l.get('retired')]
    if a.confirm:
        l=next((l for l in L if l['id']==a.confirm),None)
        if not l: die('there is no lesson '+a.confirm)
        l.update(by='user',held=l.get('held',1)+1,why=(l.get('why','')+' The user: '+a.why.strip()).strip()); l.pop('retired',None); l.pop('failed',None); save('lessons.json',L); print(f"{l['id']} is now the user's own rule: {l['rule']}"); return
    if s and not a.force: die(f"looks like {s[0]['id']} \"{s[0]['rule']}\". If the user means that one, add --confirm {s[0]['id']}: it becomes their own rule. Use --force if it is really new")
    n=max((int(l['id'][1:]) for l in L),default=0)+1; L.append(dict(id=f'L{n:03d}',look=a.look,part=a.part,rule=a.rule.strip(),why=a.why.strip(),by='user',held=1,reels=[],date=now())); save('lessons.json',L); print(f'stored as L{n:03d}')
def cmd_status(a):
    L=lessons(); R=runs(); A=[l for l in L if not l.get('retired')]; T=load('taste.json',[]); print(f"Memory: {len(A)} lessons ({sum(l.get('held',1)>1 for l in A)} confirmed more than once, {len(L)-len(A)} retired), {len(R)} finished reels, {sum(bool(x.get('results')) for x in R.values())} with Instagram numbers, {len(T)} choices by the user, {len(S.items())} things on the shelf.\nLooks: "+', '.join(looks())+f"; {sum(not x.get('blocked') for x in stylesx().values())} styles")
    for s,j in jobs().items():
        if j.get('dropped') or 'learn' in j['done']: continue
        n=[x for x in STAGES if x not in j['done']][0]; print(f"In work: {s} ({j.get('style') or 'no look yet'}), next: {n}"+(f'. WAITS FOR THE USER: {S.waiting(s,j)}' if S.waiting(s,j) else ''))
    for s in owed(): print(f'NOT LEARNED FROM YET: {s}. No new reel can start before this.')
    for k,n in S.due(): print(f'Instagram numbers of day {n} are due: {k}')
@contextlib.contextmanager
def locked():
    """agents work side by side: one at a time in the memory"""
    k=os.path.join(BRAIN,'.lock'); os.makedirs(BRAIN,exist_ok=True); end=time.time()+20
    while True:
        try: os.close(os.open(k,os.O_CREAT|os.O_EXCL)); break
        except (FileExistsError,PermissionError):
            try:
                if time.time()-os.path.getmtime(k)>30: os.remove(k); continue
            except OSError: pass
            if time.time()>end: die('the memory is busy; try again')
            time.sleep(.05)
    try: yield
    finally:
        try: os.remove(k)
        except OSError: pass
def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); Q=p.add_subparsers(dest='c',required=True); F=FORMATS
    Q.add_parser('status')
    q=Q.add_parser('suggest'); q.add_argument('--mood',required=True); q.add_argument('--format',choices=F); q.add_argument('--seconds',type=int,default=30); q.add_argument('--top',type=int,default=3)
    q=Q.add_parser('styles'); q.add_argument('--mood',help='leave out to see all'); q.add_argument('--kind',choices=['3d','drawn']); q.add_argument('--look'); q.add_argument('--format',choices=F); q.add_argument('--top',type=int,default=8)
    q=Q.add_parser('addstyle'); q.add_argument('id'); [q.add_argument('--'+k,required=True) for k in ('name','what','mood','guide','source')]; q.add_argument('--kind',choices=['3d','drawn'],default='3d'); q.add_argument('--formats',help='only if other than the look: 4x5,9x16'); q.add_argument('--minutes',help='guessed render time for 30 s, like 30-60'); q.add_argument('--update',action='store_true')
    q=Q.add_parser('trend'); q.add_argument('kind',choices=['song','style']); q.add_argument('name'); [q.add_argument('--'+k,required=True) for k in ('why','mood','source')]; q.add_argument('--date',help='the day the source says, not today by habit'); q.add_argument('--styles',help='our own styles that use this trend')
    q=Q.add_parser('untrend',help='a wrong or faded trend'); q.add_argument('name')
    q=Q.add_parser('trends'); q.add_argument('--days',type=int,help='default: songs 21, styles 60')
    q=Q.add_parser('brief'); q.add_argument('look',help='a look, or all'); q.add_argument('--slug',help='the reel it is for, so that the memory knows who read what'); q.add_argument('--stage',help='parts, with commas: '+', '.join(PARTS)); q.add_argument('--max',type=int,default=45)
    q=Q.add_parser('new'); q.add_argument('slug');  q.add_argument('--song',required=True); q.add_argument('--title',help='the song name, if the file name does not say it'); q.add_argument('--look',help='look/style, only if the user already chose it'); q.add_argument('--format',default='4x5',choices=F)
    q=Q.add_parser('part',help='the part of the song the user chose, in song seconds'); q.add_argument('slug'); q.add_argument('start',type=float); q.add_argument('seconds',type=float)
    q=Q.add_parser('setlook'); q.add_argument('slug'); q.add_argument('style')
    q=Q.add_parser('step'); q.add_argument('slug'); q.add_argument('stage',help='a stage name, or show, undo, drop'); q.add_argument('--proof'); q.add_argument('--note')
    q=Q.add_parser('ok'); q.add_argument('slug'); q.add_argument('stage',choices=[*ASK,'finish']); q.add_argument('words')
    q=Q.add_parser('pick'); q.add_argument('what',choices=S.WHAT); q.add_argument('chose',help='or none'); q.add_argument('--over',help='what was turned down, with commas'); q.add_argument('--why'); q.add_argument('--mood'); q.add_argument('--slug'); q.add_argument('--kind',help='for a cover: what it shows, like "face" or "big word"')
    q=Q.add_parser('taste'); q.add_argument('--what',choices=S.WHAT); q.add_argument('--mood'); q.add_argument('--max',type=int,default=20)
    q=Q.add_parser('openings'); q.add_argument('slug'); q.add_argument('pictures',nargs='+'); q.add_argument('--kinds',required=True,help='what each one is, with commas: "face,big word,moving lamp"')
    q=Q.add_parser('board'); q.add_argument('slug')
    q=Q.add_parser('shelf'); q.add_argument('--type',choices=S.SHELF); q.add_argument('--look'); q.add_argument('--show',metavar='TYPE/NAME')
    q=Q.add_parser('shelve'); q.add_argument('slug',help='the reel it comes from'); q.add_argument('id',metavar='type/name'); [q.add_argument('--'+k,required=True) for k in ('files','look','what','use','limits','proof')]; q.add_argument('--still'); q.add_argument('--update',action='store_true')
    q=Q.add_parser('take'); q.add_argument('slug'); q.add_argument('id',metavar='type/name')
    q=Q.add_parser('check'); q.add_argument('video'); q.add_argument('--slug'); q.add_argument('--reel',help='the cut song, to measure the sound offset'); q.add_argument('--quiet',action='store_true',help='the version without the song')
    q=Q.add_parser('phone'); q.add_argument('slug'); q.add_argument('video'); q.add_argument('--at',required=True,help='seconds, with commas')
    q=Q.add_parser('cover'); q.add_argument('slug'); q.add_argument('video'); q.add_argument('--at')
    q=Q.add_parser('score'); q.add_argument('slug'); q.add_argument('report')
    q=Q.add_parser('learn'); q.add_argument('slug'); q.add_argument('report')
    q=Q.add_parser('posted'); q.add_argument('slug'); q.add_argument('--date'); q.add_argument('--url')
    q=Q.add_parser('result'); q.add_argument('slug'); q.add_argument('--viewers',type=int,required=True); [q.add_argument('--'+k,type=int) for k in ('likes','saves','shares','follows','views','comments')]; q.add_argument('--date')
    Q.add_parser('results'); q=Q.add_parser('dash'); q.add_argument('--out')
    q=Q.add_parser('said'); q.add_argument('slug'); q.add_argument('words'); q.add_argument('--liked',choices=['yes','no'])
    q=Q.add_parser('teach'); q.add_argument('rule'); q.add_argument('--why',required=True); q.add_argument('--part',required=True,choices=PARTS); q.add_argument('--look',default='all'); q.add_argument('--force',action='store_true'); q.add_argument('--confirm',metavar='L012',help='the user says what this lesson already says')
    a=p.parse_args(); go=globals().get('cmd_'+a.c) or getattr(S,'cmd_'+a.c)
    if a.c in ('check','new','phone','cover'): return go(a)      # slow ones; check takes the lock itself when it writes
    with locked(): go(a)
import studio as S; S.E=sys.modules[__name__]
if __name__=='__main__': main()
