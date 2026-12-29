"""A block boy who can walk, carry, nod, turn, cry and sing: brown hair, teal hoodie, red scarf with a loose end (own design). Needs the block-world engine (scripts/voxel.py).
  b=Courier()
  b.pose(place, walk=phase, carry=0..1, head=(nod,0,tilt), tail=(forward,sideways), wave=0..1)     place: a Matrix, for instance T((0,4,0)) @ RZ(turn); he faces -y. walk: beat number + fraction, None = he stands
  b.face('sad'|'cry'|'blink', mouth='shut'|'small'|'open'|'wide'|'round', gaze=-1|0|1, brow=False)
1.9 blocks tall. Give the scarf end the angles of a spring (shelf: move/scarf-swing). Faces are 8 x 8 pixels, repainted, never swapped. For singing, mouth.py of the look writes one mouth per frame."""
import math
import numpy as np
from voxel import Figure,T,rgb,lin,clamp,recolor
HAIR,SKIN,SCARF,TEAL,TEAL2='3a2418','e6ae86','e2432f','1f7f86','17636b'
PAL=dict(h=HAIR,H='54361f',s=SKIN,S='cf9470',w='f7f4ff',e='3a6ea8',b='2c1a12',m='a35a4a',t='7fd0ff',r='e79a86',M='571018',q='e0605c')
FACE=dict(sad=['hhhhhhhh','hHhhhHhh','hshhshsh','ssbssbss','swessews','rssssssr','ssssssss','sssmmsss'],cry=['hhhhhhhh','hHhhhHhh','hshhshsh','ssssssss','sbbssbbs','rtssssts','stsmmsts','sssmmsss'],blink=['hhhhhhhh','hHhhhHhh','hshhshsh','ssssssss','sbbssbbs','rssssssr','sssSSsss','sssmmsss'])
MOUTH=dict(shut=('ssssssss','sssmmsss'),small=('ssssssss','sssMMsss'),open=('ssMMMMss','ssMqqMss'),wide=('ssssssss','ssMMMMss'),round=('sssMMsss','sssMMsss'))
def shade(c,k): return ''.join(f'{int(clamp(x*k)*255):02x}' for x in rgb(c))
def solid(c,e=.04): return lambda f,u,v,w,h:(shade(c,.84 if (u*3+v*5)%7==0 else 1. if v<h*.7 else .92),e)
def strands(c): return lambda f,u,v,w,h:shade(c,(.78,1.,1.14,.92)[(u+(v//3)*2+f)%4])
def head(f,u,v,w,h):
    if f==3: return PAL[FACE['sad'][v][u]],.12
    if f in (2,4): return HAIR
    if f==5: return SKIN
    back=u if f==0 else w-1-u; return HAIR if v<2 or (back>3 and v<6) or back>5 else (SKIN,.12)
def hoodie(f,u,v,w,h): return SCARF if v<2 else 'f2e7cf' if v==7 else 'f2e7cf' if f==3 and v in (3,4) and u in (2,5) else TEAL2 if v>10 or (f==3 and v in (8,9) and 1<u<6) else TEAL
arm=lambda x:[(x,(4,4,9),(0,0,-2.5),solid(TEAL)),(x,(4.1,4.1,1),(0,0,-7),solid('f2e7cf')),(x,(3.9,3.9,3),(0,0,-8.7),solid(SKIN))]
leg=lambda x:(x,(3.95,4,12),(0,0,-6),lambda f,u,v,w,h:'f4f1ea' if v>9 else 'cfcac0' if v==9 else '33405f')
lerp=lambda a,b,k:a+(b-a)*k
class Courier:
    def __init__(s):
        s.f=Figure([('head',(8,8,8),(0,0,4),head),('head',(9,9,2),(0,0,8.3),strands(HAIR)),('head',(9,4,5),(0,2.7,5.4),strands('442b1c')),('head',(3,2,2),(-2.2,-4,8.2),strands('54361f')),('head',(3,1.6,1.6),(1.6,-4.2,7.9),strands('442b1c')),('torso',(8,4,12),(0,0,6),hoodie),('torso',(9.4,5.6,2.6),(0,0,11.4),solid(SCARF,.1)),('tail',(2.4,1,7),(0,0,-3.5),solid('c93624',.1)),*arm('armL'),*arm('armR'),leg('legL'),leg('legR')]); s.px=np.random.default_rng(2).choice([.95,.985,1.015,1.05],64)[:,None]
    def pose(s,place,walk=None,carry=0.,head=(0,0,0),tail=(-.16,0),wave=0.,breath=0.):
        a=0 if walk is None else math.sin(math.pi*walk)*.55; L=(lerp(.12-a*.6,1.12,carry),-.12*carry,.12*carry); R=tuple(lerp(p,q,wave) for p,q in zip((lerp(.12+a*.6,1.12,carry),.12*carry,-.12*carry),(2.45,.25,0)))
        s.f.pose(place,head=head,tail=(min(0,tail[0]),tail[1],0),legL=(a,0,0),legR=(-a,0,0),armL=L,armR=R,bob=(0 if walk is None else abs(math.cos(math.pi*walk))*.7)+breath,lean=-.03)
    def face(s,mood='sad',mouth='shut',gaze=0,brow=False):
        R=list(FACE[mood]); R[6:8]=MOUTH[mouth]
        if mood=='sad' and gaze: R[4]='sewssews' if gaze<0 else 'swesswes'
        if mood=='sad' and brow: R[2],R[3]=R[2][:2]+'b'+R[2][3:5]+'b'+R[2][6:],'ssssssss'
        if mood=='cry':      # narrow at the top: an open mouth four pixels wide there looks like a laugh
            R[5]='rtssssts'
            if mouth in ('open','wide'): R[6:8]=('sssMMsss','ssMqqMss' if mouth=='open' else 'ssMMMMss')
        c=s.f.base['head'][0].copy(); c[192:256]=np.array([lin(PAL[R[7-i%8][i//8]]) for i in range(64)])*s.px; recolor(s.f.o['head'],'col',c)
