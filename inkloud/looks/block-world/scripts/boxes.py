"""Where every word stands in the picture, frame by frame, without making a picture. The same file serves Paper theatre and Block world.
  blender -b --python-exit-code 1 -P scripts/boxes.py -- [STEP] [FROM-TO]      measure every STEPth frame (default 3) of the whole reel. Writes audio/boxes.json, also on the way
      after a change in one place, measure only those frames: they replace the old ones in the file. Use STEP 1 around a cut or a fast move
  python scripts/inframe.py                                                  then says which words cannot be read
It runs scripts/film.py as it is, but at the moment the film would render, it measures instead. Nothing is rendered; light baking is off.
For each word: its box (letters only), the height of its capitals, how much of it something hides (rays from the lens to up to 9 points), and whether it stands ready to read.
A film with its own lettering, or one whose finish bends the picture, needs scripts/boxes_film.py with one or both of:
  def words(film): return [dict(t='WORD',s=1.2,e=1.6,card=0,letters=[objects],own=[more objects of this word],up=lambda t:True), ...]      film: the names of film.py; s, e: sung seconds, None if not sung
  def lens(film,x,y): return x,y            picture shares from the top left (numpy), before and after the finish
Not measured: focus, light, contrast, glow, and anything added after Blender."""
import bpy,sys,os,json,math,time,tempfile,shutil,importlib.util
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); FPS=30; GRID=[(x,y) for x in (.06,.28,.5,.72,.94) for y in (.06,.28,.5,.72,.94)]; SKY=400.
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; STEP=int(A[0]) if A else 3
with open(ROOT+'/audio/reel.json',encoding='utf8') as h: J=json.load(h)
a,b=(int(x) for x in A[1].split('-')) if len(A)>1 else (0,int(J.get('dur',40)*FPS+.5)-1); TODO=list(range(a,b+1,STEP))
sys.path[:0]=[HERE,HERE+'/shots']; plain=lambda w:''.join(c for c in str(w).upper() if c.isalnum()); own_=None
if os.path.exists(HERE+'/boxes_film.py'): q=importlib.util.spec_from_file_location('boxes_film',HERE+'/boxes_film.py'); own_=importlib.util.module_from_spec(q); q.loader.exec_module(own_)
if os.path.exists(HERE+'/voxel.py'):      # block world: cards must remember their rows
    import voxel
    if hasattr(voxel,'Card'):
        _i=voxel.Card.__init__
        def _init(s,host,t_out,rows,*p,**k): s.rows=rows; _i(s,host,t_out,rows,*p,**k)
        voxel.Card.__init__=_init
if os.path.exists(HERE+'/paper.py'):      # paper theatre: the same point as Fig.world, worked out from the chain of parents instead of recalculating the whole scene for every point
    import paper
    def at(e): m=e.matrix_basis.copy(); return at(e.parent)@e.matrix_parent_inverse@m if e.parent else m
    def _world(s,x,z,layer=0,part=None): px,pz=s.piv[part] if part else (0,0); return at(s.parts[part] if part else s.root)@paper.Vector(((x-px)*s.s,-layer*s.dz,(z-pz)*s.s))
    paper.Fig.world=_world
kids=lambda e:[e]+[k for c in e.children for k in kids(c)]
def verts(o): v=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get('co',v); return v.reshape(-1,3)
def world(o,v): m=np.array(o.matrix_world); return np.asarray(v)@m[:3,:3].T+m[:3,3]
bound=lambda o:np.array([c[:] for c in o.bound_box])
class Solid:
    """a word made of objects: every letter one object, or the whole word one object"""
    def __init__(s,t,s_,e,card,letters,own=(),up=None): s.t,s.s,s.e,s.card,s.letters,s.up=t,s_,e,card,letters,up; s.own={o.name for o in (*letters,*own)}; s.key=letters[0]
    def points(s,t):
        L=[world(o,bound(o)) for o in s.letters if not o.hide_render]
        if not L: return None
        n=len(L); C=[q[[0,1,4,5]].mean(0) for q in L]; F=[q[i] for q in (L[0],L[-1]) for i in (0,1,4,5)]      # letter middles and the outer corners, all on the front: a sign may stand half in a wall
        F=[c+.8*(p-c) for p,c in zip(F,[C[0]]*4+[C[-1]]*4)]; return L,[C[i] for i in sorted({round(x) for x in np.linspace(0,n-1,min(n,5))})]+F[::2],len(L)==len(s.letters) and (s.up is None or s.up(t))
class Pixels:
    """a word on a block-world card: some of the card's little cubes"""
    def __init__(s,t,s_,e,k,card,cuts): s.t,s.s,s.e,s.card,s.c,s.cuts=t,s_,e,k,card,cuts; s.own={card.cu.o.name,card.bk.o.name}; s.key=card.cu.o
    def points(s,t):
        o=s.c.cu.o
        if o.hide_render: return None
        a,b=s.cuts[0],s.cuts[-1]; V=verts(o).reshape(-1,24,3)[a:b]; mid=(V.min(1)+V.max(1))/2; z=s.c.s[a:b]; ok=(np.ptp(V[...,0],1)>.7*z)&(abs(mid[:,0]-s.c.x[a:b])<2.5*z)&(abs(mid[:,2]-s.c.z[a:b])<2.5*z)      # flown in and not yet scattered
        if ok.mean()<.1: return None
        L=[world(o,V[i-a:j-a][ok[i-a:j-a]].reshape(-1,3)) for i,j in zip(s.cuts,s.cuts[1:]) if ok[i-a:j-a].any()]; Q=mid[ok]; Q=Q[np.linspace(0,len(Q)-1,min(9,len(Q))).astype(int)]; return L,list(world(o,Q)),ok.mean()>.85
def find(G):
    sung=J['words']; ck=G.get('CK')
    def when(t,w):
        t=ck.song(float(t)) if ck else float(t); q=min((x for x in sung if plain(x['w'])==plain(w) or plain(x['w'])[:3]==plain(w)[:3]),key=lambda x:abs(x['s']-t),default=None); return (q['s'],q['e']) if q and abs(q['s']-t)<.35 else (None,None)
    if hasattr(own_,'words'): return [Solid(w['t'],w['s'],w['e'],w.get('card',0),w['letters'],w.get('own',()),w.get('up')) for w in own_.words(G)]
    if hasattr(G.get('W'),'w'):       # paper theatre
        with open(G['SH']+'words.json') as h: D=json.load(h)
        def faces(d,e):      # without commas and brackets: they may hang over an edge
            L=[(l['ch'].isalnum(),[o for o in kids(k) if o.name.startswith('let_face')]) for l,k in zip(sorted(d['letters'],key=lambda l:l['x']),sorted(e.children,key=lambda o:o.location.x))]; return [o for a,q in L if a or not any(b for b,_ in L) for o in q]
        return [Solid(d['t'],q['s'],q['end'],q['card'],faces(d,q['e']),kids(q['e'])+kids(q['tabs']),lambda t,e=q['e']:abs(e.rotation_euler.x)<.3) for d,q in zip(D,G['W'].w)]
    out=[]
    for k,c in enumerate(G.get('CARDS') or []):
        if hasattr(c,'W'): out+=[Solid(getattr(w,'txt',None) or next((x['w'].upper() for x in sung if abs(x['s']-w.t)<.002),'?'),w.t,w.e,k,[w.o]) for w in c.W]; continue      # one object per word, as in the poster signs
        i=0
        for size,row in c.rows:
            for w,t,_ in row:
                cuts=[i]
                for ch in w:
                    i+=sum(l.count('#') for l in voxel.GLYPH[ch]); cuts+=[i]*(ch.isalnum() or ch==w[-1])      # an apostrophe goes with the next letter
                cuts[-1]=i; out.append(Pixels(w,*when(t,w),k,c,cuts))
    if not out: raise SystemExit('no lyric words found in this film: write scripts/boxes_film.py (see the top of boxes.py)')
    return out
clear_={}
def see_through(o):
    """air, haze and light cards do not hide a word"""
    if not o.visible_camera: return True
    k=o.data.name
    if k not in clear_:
        M=[m for m in getattr(o.data,'materials',[]) if m]; clear_[k]=bool(M) and all(m.node_tree and (any(n.type in('BSDF_TRANSPARENT','HOLDOUT') for n in m.node_tree.nodes) or any(n.type=='OUTPUT_MATERIAL' and not n.inputs[0].is_linked for n in m.node_tree.nodes)) for m in M)
    return clear_[k]
def cast(dg,p,d,far,own=()):
    """first solid thing on the line of sight: (distance, name) or None"""
    at=p.copy(); gone=0.
    for _ in range(80):
        hit,loc,_,_,o,_=S.ray_cast(dg,at,d,distance=far-gone)
        if not hit: return None
        gone=(loc-p).length
        if not(o.hide_render or o.name in own or see_through(o)): return gone,o.name
        gone+=2e-3; at=p+d*gone
        if gone>=far: return None
def save():
    p=ROOT+'/audio/boxes.json'; rows=[OUT.get(i,[]) for i in range(len(WORDS))]; cam=CAMS; step=STEP; now=[CAMS[0][0],CAMS[-1][0]]
    if OLD and [w['t'] for w in OLD['words']]==[w.t for w in WORDS] and OLD['size']==size:
        keep=lambda L:[r for r in L if not now[0]<=r[0]<=now[1]]; rows=[sorted(keep(w['rows'])+r) for w,r in zip(OLD['words'],rows)]; cam=sorted(keep(OLD['camera'])+CAMS,key=lambda c:c[0]); step=max(STEP,OLD['step'])
    with open(p+'.tmp','w',encoding='utf8') as h: json.dump(dict(size=size,fps=FPS,step=step,frames=[cam[0][0],cam[-1][0]],row=['frame','x0','y0','x1','y1','cap','ready','hidden','by'],camera_row=['frame','x','y','z','shift_middle','shift_largest'],words=[dict(t=w.t,s=w.s,e=w.e,card=w.card,rows=r) for w,r in zip(WORDS,rows)],camera=cam),h,separators=(',',':'))
    os.replace(p+'.tmp',p)
OLD=None
if len(A)>1 and os.path.exists(ROOT+'/audio/boxes.json'):
    with open(ROOT+'/audio/boxes.json',encoding='utf8') as h: OLD=json.load(h)
S=None; OUT={}; WORDS=None; CAMS=[]; last=None; T0=time.time(); TMP=tempfile.mkdtemp(prefix='boxes-'); size=None
def measure(*_,**__):
    global WORDS,last,size,S
    from mathutils import Vector
    f=G['f']; S=bpy.context.scene; open(S.render.filepath or TMP+'/x','wb').close(); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); cam=S.camera; r=S.render; C=cam.matrix_world.copy(); eye=C.translation.copy()
    if WORDS is None: WORDS=find(G); print('WORDS',len(WORDS),flush=True)
    view=np.array(cam.calc_matrix_camera(dg,x=r.resolution_x,y=r.resolution_y)@C.inverted())
    def look(P):
        q=np.c_[np.asarray(P,float),np.ones(len(P))]@view.T; w=np.where(q[:,3]>1e-6,q[:,3],np.nan); x,y=q[:,0]/w/2+.5,.5-q[:,1]/w/2; return np.stack(own_.lens(G,x,y) if hasattr(own_,'lens') else (x,y),1)
    for i,w in enumerate(WORDS):
        q=None if w.key.hide_render else w.points(f/FPS)
        if not q: continue
        L=[look(p) for p in q[0]]; B=np.concatenate(L)
        if not np.isfinite(B).all(): continue      # partly behind the lens
        cap=float(np.median([np.ptp(p[:,1]) for p,_ in zip(L,range(99))])); hid=[]
        if B[:,0].max()>0 and B[:,0].min()<1 and B[:,1].max()>0 and B[:,1].min()<1:
            for p in q[1]: d=Vector(p)-eye; n=d.length; h=cast(dg,eye,d/n,n*.998-.01,w.own); hid.append(h[1] if h else None)
        what=[h for h in hid if h]; OUT.setdefault(i,[]).append([f,*[round(float(x),4) for x in (*B.min(0),*B.max(0),cap)],int(q[2]),round(len(what)/max(1,len(hid)),2),max(set(what),key=what.count) if what else ''])
    inv=np.linalg.inv(view); mv=None if last else (-1,-1)      # None: a change of place; -1: nothing to compare with
    if last is not None:      # how far the same points of the world moved in the picture since the last measured frame
        q=look(last[1]); d=np.hypot(*(q-last[2]).T)/(f-last[0]); d=d[np.isfinite(d)]; mv=[round(float(x),4) for x in (np.median(d),d.max())] if len(d)>=8 and (eye-last[3]).length<200 else None
    P=[]
    for x,y in GRID:
        p=inv@(2*x-1,1-2*y,.5,1.); d=(Vector(p[:3]/p[3])-eye).normalized(); h=cast(dg,eye,d,SKY); P.append(eye+d*(h[0] if h else SKY))
    last=(f,np.array(P),look(P),eye); size=[r.resolution_x,r.resolution_y]; CAMS.append([f,*[round(x,4) for x in eye],*(mv or [None,None])])
    if len(CAMS)%30==0: save(); print('MEASURED',len(CAMS),'of',len(TODO),'frames,',round(time.time()-T0),'s',flush=True)
os.environ['LOOK']=','.join(x for x in (os.environ.get('LOOK') or 'wind,face,spring').split(',') if x not in('gi','relief','rim','halo','focus','rays')) or 'none'; os.environ.pop('SKIP',None)
with open(HERE+'/film.py',encoding='utf8') as h: src=h.read()
if 'bpy.ops.render.render(' not in src: raise SystemExit('film.py never renders: nothing to measure')
sys.argv=['blender','--',TMP,'1','10',','.join(map(str,TODO)),'noblur']; G=dict(__name__='__main__',__file__=HERE+'/film.py',_measure=measure)
try: exec(compile(src.replace('bpy.ops.render.render(','_measure('),HERE+'/film.py','exec'),G)
finally: shutil.rmtree(TMP,ignore_errors=True)
save(); print('BOXES',len(WORDS),'words',len(CAMS),'frames',round(time.time()-T0),'s ->',ROOT+'/audio/boxes.json')
