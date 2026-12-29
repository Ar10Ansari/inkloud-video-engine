"""An ending in five beats: something bursts, glowing blocks fly out, wind into a spiral with two arms, fall into one point, and leap out as a ring that frames the last words. Needs cubes.py.
  b=BurstRing(centre,hit,wind,gone,ring,end)     seconds of the reel: the hit, when the blocks start to turn, when all is one point, when the ring leaps out, when it is over
  b.set(t,beat)                                  every frame; beat 0..1 makes it glow on the beat
The camera looks along +y from about 100 units away; reach = how far the blocks fly (30), radius = the ring (29.5). Put hit and ring on strong hits, with 1.5 to 3 s from hit to gone.
Frames may be rendered in any order. Around 9000 cubes: about a tenth of a second a frame before the render."""
import math,numpy as np
from cubes import Cubes,lin
FIRE=('8a1c08','d8400c','ff7a1c','ffb04d','ffe2a6'); sm=lambda t,a,b:(lambda x:x*x*(3-2*x))(min(1,max(0,(t-a)/(b-a))))
class BurstRing:
    def __init__(s,centre,hit,wind,gone,ring,end,reach=30.,radius=29.5,n=2600,m=6500,colours=FIRE,seed=4):
        r=np.random.default_rng(seed); s.o=np.array(centre,float); s.T=(hit,wind,gone,ring,end); s.reach,s.R=reach,radius; s.e,s.r=r.random((n,6)),r.random((m,6)); s.C=np.array([lin(c) for c in colours]); s.eb,s.rb=Cubes('embers',n),Cubes('ring',m)
    def embers(s,t):
        hit,wind,gone,_,_=s.T; e=s.e; g=max(0,t-hit); L=gone-wind; pull=1-sm(t,wind+.45*L,gone)**1.1; a=e[:,0]*6.283; arms=sm(t,wind-.4,wind+.35*L); far=np.sqrt(e[:,1])
        q=s.reach*(.06+.94*far**(1+arms))*(1-math.exp(-g*2.2))*(1+.45*np.cos(2*a-2.1)*arms); an=a+(1.8*sm(t,wind-.4,wind+.5*L)+5*sm(t,wind+.4*L,gone))*(1.5-far)      # the middle turns faster: two arms wind up
        p=np.stack([np.cos(an)*q,(e[:,3]-.5)*(3+9*(1-math.exp(-g))),np.sin(an)*q],1)*pull
        hot=np.clip(1.25-g*(.20+.35*e[:,4])+1.2*sm(t,wind-.3,wind+.9)-.45*far,.12,1); return p,(.16+1.1*e[:,4]**5)*(.25+.75*pull)*np.clip(hot*1.5,.35,1),np.clip((hot*3.4+e[:,5]*1.5).astype(int),0,4),.25+1.25*hot,t*4*(e[:,5]-.5)+e[:,0]*6
    def ringed(s,t):
        _,_,_,ring,end=s.T; r=s.r; o=max(0,t-ring); z=sm(t,end-.95,end-.2); R=s.R*(1-math.exp(-o*3.4))*(1-z)**1.3+.4; w=(5.5*math.exp(-o*1.6)+1.1)*(1-z); a=r[:,0]*6.283+o*(.9+.5*r[:,1])+5*z; q=R+w*(r[:,2]+r[:,3]-1)*1.3; tl=math.radians(24)
        return np.stack([np.cos(a)*q,np.sin(a)*q*math.sin(tl)+(r[:,4]-.5)*w*.5,np.sin(a)*q*math.cos(tl)],1),(.16+.34*r[:,5]**2)*(.35+.65*sm(t,ring-.1,ring+.15))*(1-.8*z),np.clip((r[:,5]*2.4+1.6+1.6*math.exp(-o*2)).astype(int),0,4),1+1.2*math.exp(-o*3),r[:,4]*6+t*2
    def set(s,t,beat=0.):
        hit,_,gone,ring,end=s.T
        for b,f,on in ((s.eb,s.embers,hit<=t<gone+.15),(s.rb,s.ringed,ring-.1<t<end)):
            b.o.hide_render=not on
            if on: p,z,i,em,a=f(t); b.set(s.o+p,z,s.C[i],em+.4*beat,a)
