"""Dive from one place to another in one move: the camera tips up, shoots off, and falls into the next place; a short tinted flash covers the change. Plain numpy.
  place,position,look,flash=dive(t,cut,leave,arrive)
  leave(t), arrive(t): your own cameras in the old and the new place -> (position, look point), 3 numbers each
  place: 'old' or 'new' (switch sets on it). flash: 0..1, mix that much of a flash colour over the finished picture, for instance (226,170,235)
The two sets may stand anywhere: keep them far apart (3000 units), so that no light or fog of one reaches the other. Motion blur must open on the frame, never before it, or the change smears.
Settings: up, down = seconds of climb and fall; climb = (back, up) units; high = how far above the new place it starts; tip = degrees it looks up at the end of the climb."""
import math,numpy as np
def dive(t,cut,leave,arrive,up=1.35,down=1.35,climb=(34.,30.),high=(2.,26.,62.),tip=56.,glow=.55,fade=9.):
    flash=glow*math.exp(-max(0,t-cut)*fade) if t>=cut-.035 else 0.
    if t<cut:
        p,q=(np.array(x,float) for x in leave(t)); u=min(1,max(0,(t-(cut-up))/up))      # starts from rest, fastest at the cut
        if u<=0: return 'old',p,q,flash
        d=q-p; f=np.hypot(d[0],d[1]); a=math.atan2(d[2],f); a+=(math.radians(tip)-a)*u**1.15; fwd=np.array([d[0],d[1],0])/max(f,1e-9); return 'old',(e:=p-fwd*climb[0]*u**1.6+[0,0,climb[1]*u**1.5]),e+fwd*math.cos(a)+[0,0,math.sin(a)],flash
    p,q=(np.array(x,float) for x in arrive(t)); k=1-(1-min(1,(t-cut)/down))**3.2; o=np.array(high,float); base=np.array([p[0],p[1],0.]); return 'new',(base+o)*(1-k)+p*k,np.array([q[0],q[1],0.])*(1-k)+q*k,flash
if __name__=='__main__':
    L=lambda t:((0,-5.3,1.25),(0,0,2.05)); A=lambda t:((3000.9,4.2,1.75),(3000,0,2.25)); last=None
    for f in range(0,90,5):
        t=f/30; w,p,q,g=dive(t,1.5,L,A); d=(q-p)/np.linalg.norm(q-p); print(f"{t:.2f} s {w} at {np.round(p-(3000*(w=='new'),0,0),1)} looks up {math.degrees(math.asin(d[2])):5.0f} deg  flash {g:.2f}")
