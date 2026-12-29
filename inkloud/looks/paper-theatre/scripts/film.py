"""blender -b --python-exit-code 1 -P scripts/film.py -- OUTDIR PCT SAMPLES FRAMES [SEED]     FRAMES: 0-947 or 10,20,30 or 0-947:4 (steps) or t1.5,t2.0 (seconds)"""
import sys,os; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),os.path.join(os.path.dirname(os.path.abspath(__file__)),'shots')]
from paper import *
import importlib
A=sys.argv[sys.argv.index('--')+1:]; OUT,PCT,SPP=A[0],int(A[1]),int(A[2]); F=[]; SEED=A[4] if len(A)>4 else 'fix'
for q in A[3].split(','):
    if q[0]=='t': F.append(round(float(q[1:])*FPS)); continue
    st=1
    if ':' in q: q,st=q.split(':')
    if '-' in q: a,b=q.split('-'); F+=range(int(a),int(b)+1,int(st))
    else: F.append(int(q))
from cuts import SHOTS
os.makedirs(OUT,exist_ok=True); setup(PCT,SPP); W=Words(); base=set(bpy.data.objects); cur=None; mod=st_=None
for f in F:
    fp=f'{OUT}/{f:05d}.png'
    if os.path.exists(fp) and os.environ.get('SKIP'): continue
    t=f/FPS; n=next(i for i,s in enumerate(SHOTS) if s[1]<=t<s[2])
    if n!=cur:
        for o in list(bpy.data.objects):
            if o not in base: bpy.data.objects.remove(o,do_unlink=True)
        bpy.ops.outliner.orphans_purge(do_recursive=True) if False else None
        for me in list(bpy.data.meshes):
            if not me.users: bpy.data.meshes.remove(me)
        random.seed(5); NIGHT.rotation_euler=(0,0,0); STAGE.scale=(1,1,1); cur=n; t0=time.time(); st_=None
        try: mod=importlib.import_module(SHOTS[n][0])
        except ModuleNotFoundError as e:
            if e.name!=SHOTS[n][0]: raise
            mod=None; print('NO SHOT',SHOTS[n][0])
        if mod: st_=mod.build(SHOTS[n][1],SHOTS[n][2])
        print('BUILT',SHOTS[n][0],round(time.time()-t0,1),flush=True)
    W.pose(t); c=mod.pose(st_,t) if mod else None; camera(c); wo=(st_ or {}).get('words_out') if isinstance(st_,dict) else None
    if wo and t>wo:
        for q in W.w: show(q['tabs'],False); fold(q['e'],0 if q['e'].hide_render else 1-in2(t,wo,wo+.17))
    sc.cycles.seed=f if SEED=='move' else 0
    sc.render.filepath=fp+'.tmp.png'; t0=time.time(); bpy.ops.render.render(write_still=True); os.replace(fp+'.tmp.png',fp); print('FRAME',f,round(time.time()-t0,2),flush=True)
