"""Queue for the graphics card: python scripts/r.py OUTDIR PCT SAMPLES FRAMES [SEED]     waits its turn, renders, prints errors and frame times.
Camera test, same queue:        python scripts/r.py boxes [STEP] [FROM-TO]               runs scripts/boxes.py; then python scripts/inframe.py
Never more than two Blenders on this PC, whoever started them and for whichever reel: only one queue at a time may count and start (a file lock for the whole PC, freed by Windows if its owner dies)."""
import sys,os,time,subprocess,msvcrt
R=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')); B=os.environ.get('BLENDER_EXE') or os.environ.get('BLENDER') or 'blender'; MOST=2
L=os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),'Temp','inkloud-gpu'); os.makedirs(L,exist_ok=True)
def running():
    """how many Blenders are alive now; as many as allowed if Windows gives no answer"""
    n=os.path.basename(B).lower(); q=subprocess.run(['tasklist','/FI',f'IMAGENAME eq {n}','/FO','CSV','/NH'],capture_output=True,text=True,errors='replace'); return sum(l.lower().startswith(f'"{n}"') for l in q.stdout.splitlines()) if q.returncode==0 else MOST
def start(cmd):
    said=0; t0=time.time()
    while True:
        with open(L+'/gate','a+b') as g:
            g.seek(0)
            try: msvcrt.locking(g.fileno(),msvcrt.LK_NBLCK,1); mine=True
            except OSError: mine=False
            if mine:
                try:
                    if running()<MOST: return subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',cwd=R)
                finally: g.seek(0); msvcrt.locking(g.fileno(),msvcrt.LK_UNLCK,1)
        if time.time()-t0>said: print(f'waiting: {MOST} Blenders are running ({round(time.time()-t0)} s)',file=sys.stderr,flush=True); said=max(60,said*2)
        time.sleep(1.5)
if len(sys.argv)<2 or sys.argv[1]!='boxes' and len(sys.argv)<5: sys.exit(__doc__)
box=sys.argv[1]=='boxes'; p=start([B,'-b','--python-exit-code','1','-P',R+('/scripts/boxes.py' if box else '/scripts/film.py'),'--',*(sys.argv[2:] if box else [os.path.abspath(sys.argv[1]),*sys.argv[2:]])])
K=[l for l in p.communicate()[0].split('\n') if any(k in l for k in ('FRAME','BUILT','NO SHOT','Error','error','File "','line ','DBG','BOXES','no lyric words'))]; print('\n'.join(K[-60:])); sys.exit(p.returncode)
