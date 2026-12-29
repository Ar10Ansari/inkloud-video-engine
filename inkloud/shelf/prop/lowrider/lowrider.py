"""A long, low open car from painted 1/16 blocks (own design, no real model or badge): red with cream stripes, chrome bumpers, cream roof. Needs the block-world engine (scripts/voxel.py).
  car=Lowrider(); car.pose(t, x, y, hop=0., tilt=0.)      drives along +y; y = metres driven, so the wheels turn by themselves; hop lifts the body, tilt (radians) rocks it over the front wheels
  bounce(phase, beat)  -> hop, tilt that dance to the song: phase = beat number + fraction, beat = 0..1 on the hit
  car.lamps            two head lamps (spot) and one tail lamp (point), moved by pose()
Give Lowrider(paint=('1c3f8f','12285e')) another colour. Seats are open: a Figure at scale .62 fits at T((-.45,0,.17)) @ RZ(pi) of car.body."""
import math
import bpy
from voxel import PixBox,T,RX,V,lin,scene
CHROME='a9a5b2'; CREAM='f1d9a6'
def body(p1,p2,seat='3a0d10',roof='ece2cf'):
    b=PixBox(); a=b.add; side=lambda f,u,v,w,h:CREAM if v==3 and f<2 else p1 if v<h*.55 else p2
    a((2.0,5.0,.4375),(0,0,.62),side,.05); a((1.94,1.5,.125),(0,1.62,.90),p1,.05); a((1.94,1.25,.125),(0,-1.8,.90),lambda f,u,v,w,h:CREAM if f==4 and u in (4,w-5) else p1,.05)
    for s in (-1,1): a((.125,5.0,.125),(s*.94,0,.90),p1,.05); a((.125,.125,.5),(s*.87,.74,1.2),p2); a((.1875,.1875,.5),(s*.87,-1.08,1.2),p2); a((.125,4.4,.0625),(s*1.02,0,.50),CHROME,.1)
    a((1.87,1.95,.125),(0,-.18,1.50),roof,.06); a((1.7,.3,.3),(0,-.95,.85),seat); a((1.7,.8,.15),(0,-.6,.75),seat); a((1.7,.25,.3),(0,.25,.85),seat); a((1.8,.25,.25),(0,.72,.92),'1a1216')
    a((2.06,.19,.19),(0,-2.55,.50),CHROME,.12); a((2.06,.19,.19),(0,2.55,.50),CHROME,.12); a((1.5,.06,.19),(0,2.52,.68),lambda f,u,v,w,h:'17131a' if u%2 else CHROME,.1); a((.5,.06,.19),(0,-2.53,.72),lambda f,u,v,w,h:CREAM if 0<v<h-1 and u%2 else '20151a',.5)
    for s in (-1,1): a((.44,.07,.19),(s*.66,-2.53,.74),'ff2416',5.5,.05); a((.30,.07,.19),(s*.74,2.53,.74),'fff0cf',6.,.05)
    return b.build('car')
def wheel(): b=PixBox(); b.add((.25,.5,.75),(0,0,0),'121014'); b.add((.25,.75,.5),(0,0,0),'121014'); b.add((.28,.44,.44),(0,0,0),lambda f,u,v,w,h:CHROME if f<2 and (u+v)%2==0 else 'e9d9a8' if f<2 else '121014',.12); return b.build('wheel')
def lamp(kind,power,col,**k): d=bpy.data.lights.new('l',kind); d.energy,d.color=power,lin(col); [setattr(d,a,b) for a,b in k.items()]; o=bpy.data.objects.new('l',d); scene.collection.objects.link(o); return o
def bounce(phase,beat): return .30*abs(math.sin(math.pi*phase))**1.5,.09*math.sin(math.pi*phase)*(.5+.5*beat)
class Lowrider:
    def __init__(s,paint=('9c0d14','5e070c')): s.body=body(*paint); s.wheels=[wheel() for _ in range(4)]; s.at=[(x*.93,y,.375) for x in (-1,1) for y in (1.55,-1.6)]; s.head=[lamp('SPOT',900,'ffe8c4',spot_size=math.radians(62),spot_blend=.6,shadow_soft_size=.1) for _ in range(2)]; s.tail=lamp('POINT',26,'ff2a18',shadow_soft_size=.3); s.tail.data.use_shadow=False; s.lamps=[*s.head,s.tail]
    def pose(s,t,x=0.,y=0.,hop=0.,tilt=0.):
        s.body.matrix_world=T((x,y,hop))@T((0,-1.6,.375))@RX(tilt)@T((0,1.6,-.375))
        for o,p in zip(s.wheels,s.at): o.matrix_world=T((p[0]+x,y+p[1],p[2]))@RX(-(y/.375)%(2*math.pi))
        for l,q in zip(s.head,(-1,1)): a=V((x+q*.74,y+2.65,.74+hop)); l.matrix_world=T(a)@(V((x+q*1.4,y+12,.5))-a).to_track_quat('-Z','Y').to_matrix().to_4x4()
        s.tail.location=(x,y-3.7,.35)
