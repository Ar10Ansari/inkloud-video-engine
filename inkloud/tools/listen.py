"""Hears the song: separates the voice, times every word, looks at the times a second time, finds beats and bars, measures the mood, makes a click track to check by ear.
<audio python> scripts/listen.py [--again]      needs audio/song.wav and audio/lyrics.txt (sung words only, one line per sung line)"""
import json,os,re,subprocess as sp,sys
H=os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.join(H,'..','audio')); os.environ['PYTHONUTF8']='1'; sys.stdout.reconfigure(encoding='utf8',errors='replace')
for f in ('song.wav','lyrics.txt'):
    if not os.path.exists(f): sys.exit(f'STOP: audio/{f} is missing')
with open('lyrics.txt',encoding='utf-8-sig') as f: T=f.read().strip()
if not T: sys.exit('STOP: audio/lyrics.txt is empty')
junk=[l for l in T.split('\n') if re.search(r'you might also like|^\d*embed$|contributors|^\[|https?:|get tickets',l.strip(),re.I)]
if junk: sys.exit('STOP: these lines are not sung, take them out of audio/lyrics.txt: '+' | '.join(junk[:6]))
S='sep/htdemucs/song/'; lost=[]
def go(name,*a,must=True,exe=sys.executable,without=''):
    """runs one step. A step the reel can live without may fail; it says so and the rest goes on"""
    print(f'... {name}',flush=True)
    try: r=sp.run([exe,*a],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=1800); bad=((r.stdout+r.stderr).strip()[-1500:] or f'it stopped with code {r.returncode} and no message') if r.returncode else ''; out=r.stdout.strip()
    except (OSError,sp.TimeoutExpired) as e: bad,out=str(e),''
    if not bad: return out
    if must: sys.exit(f'STOP: {name} failed\n{bad}')
    lost.append(name); print(f'NOT DONE: {name}. {without}\n   '+bad.split('\n')[-1][-300:]); return ''
tool=lambda n: os.path.join(H,n)
new='--again' in sys.argv or not all(os.path.exists(S+n+'.wav') for n in ('vocals','drums','bass','other'))
if new: go('separating the voice','-m','demucs','-n','htdemucs','-o','sep','song.wav')
if new or not os.path.exists(S+'no_vocals.wav'):
    import soundfile as sf
    q=[sf.read(S+n+'.wav') for n in ('drums','bass','other')]; sf.write(S+'no_vocals.wav',sum(x[0] for x in q),q[0][1])
for f in ('second.json','sound.json'):      # made by an earlier run: must not pass for new ones if a step fails
    if os.path.exists(f): os.remove(f)
go('timing the words',tool('align.py')); print(go('second look at the times',tool('second.py'),must=False,without='No word is marked sure or unsure: test the times another way.'))
go('beats for the older looks',tool('beats.py')); print(go('beats, bars and sections',tool('sync.py'),'song.wav',S.rstrip('/'))); print(go('mood of the sound',tool('sound.py'),must=False,without='Choose the kind of song from its words.'))
with open('timing.json',encoding='utf8') as f: W=json.load(f)
low=[w for w in W if w['p']<.25]; room=[b['s']-a['s'] for a,b in zip(W,W[1:])]+[9.]      # a one-letter word is a single tick for the listener, so only the room before the next word tells if it was squeezed
flat=[w for w,r in zip(W,room) if (w['e']-w['s']<.04 if len(w['w'])>1 else r<.05)]; name=lambda q,n: ', '.join(f"{w['w']}@{w['s']}" for w in q[:n])+(f' ... {len(q)} in all' if len(q)>n else '')
print(f"{len(W)} words timed, {W[0]['s']} to {W[-1]['e']} s. Weak: {name(low,15) or 'none'}")
if len(low)>.4*len(W): print('CAREFUL: many weak words. The lyrics may not match this recording, or the voice is heavily processed. Check by ear before going on.')
if flat: print('Squeezed to almost nothing (often a word that is not sung): '+name(flat,10))
os.makedirs('../out',exist_ok=True); go('click track','-3.14',tool('sync_view.py'),'sync.json','song.wav','../out/song',must=False,exe='py',without='Nobody can check the beats by ear until it works.')
if 'click track' not in lost: print('click track: out/song-clicks.wav')
print('listening is done'+(f". Missing: {', '.join(lost)}" if lost else ''))
