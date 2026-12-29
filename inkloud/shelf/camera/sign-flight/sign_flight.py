"""One fast flight along +y with a sign that flies ahead of the lens while it is read. Plain numpy; metres and seconds of the reel.
  f=SignFlight([(first word start, last word start, last word end), ...])      one entry per sign, in order
  f.y(t)          how far the camera is                 f.sign(k,t)   where sign k stands on y
  f.pose(t)       -> position (x,y,z), look direction, roll in degrees, lens in mm, speed in m/s
  f.signs[k]['in'/'out']     show sign k from 'in' to 'out'; at 'out' the camera flies through it
Why it works: a sign that stood still would force the camera to brake for a long line. Here the sign keeps its distance and the walls keep rushing by.
Settings: near, rest = how close the sign is when its line ends and starts; pace = the least speed; extra={k: metres} = room before sign k, for a change of place."""
import math,numpy as np
def smooth_path(K):
    """a curve through (time, value) that never overshoots and never stops at a key"""
    x=np.array([k[0] for k in K],float); v=np.array([k[1] for k in K],float); h=np.diff(x); d=np.diff(v)/h; m=np.zeros(len(x)); m[0],m[-1]=d[0],d[-1]*.9
    for i in range(1,len(x)-1):
        if d[i-1]*d[i]>0: a,b=2*h[i]+h[i-1],h[i]+2*h[i-1]; m[i]=(a+b)/(a/d[i-1]+b/d[i])
    def f(t): t=min(max(t,x[0]),x[-1]); i=min(int(np.searchsorted(x,t,'right')-1),len(h)-1); s=(t-x[i])/h[i]; return float((1+2*s)*(1-s)**2*v[i]+s*(1-s)**2*h[i]*m[i]+s*s*(3-2*s)*v[i+1]+s*s*(s-1)*h[i]*m[i+1])
    return f
ease=lambda x:(lambda q:q*q*(3-2*q))(min(1,max(0,x)))
class SignFlight:
    def __init__(s,lines,near=7.4,rest=14.,pace=12.5,start=(-.4,-14.),first=22.,sign_z=5.1,extra=None,swerve=1.,heights=(3.4,2.3,4.9,3.0,5.3,2.5),rolls=(3,-5,4,-3,6,-4,2)):
        s.sign_z=sign_z; s.signs=S=[]; K=[start]; y=first
        for k,(a,w,e) in enumerate(lines):
            nx=lines[k+1][0] if k+1<len(lines) else None; prev=S[-1] if S else None
            out=max(e+.05,w+.38) if nx is None else min(max(e+.03,w+.30),max(nx+.03,min(w+.22,nx+.07))); lead=max(0,pace*(out-a)-(rest-near))
            if prev: g=max(0,a-.04-prev['out']-.10); y=prev['y']+1.6+min(g*62,40)+rest+lead+(4 if g<.08 else 0)+(extra or {}).get(k,0)
            S.append({'in':a,'out':out,'lead':lead,'y':y})
            if a-.04>K[-1][0]+.12: K.append((a-.04,y-rest-lead))
            K+=[(out,y-near),(out+.10,y+1.6)]
        s.y=smooth_path(K+[(K[-1][0]+1.5,K[-1][1]+30)]); s.sw=[]      # swerves in the gaps: place, sideways, up, width
        for k,(a,b) in enumerate(zip(S,S[1:])): room=b['y']-b['lead']-a['y']-rest; big=min(1,max(.35,room/24))*swerve; s.sw.append((a['y']+room/2+1,(-1)**k*2.5*big,[4.6,-1.7,3.4,5.2,-1.5][k%5]*big,max(4.5,min(8,room/3))))
        Y=[c['y']-c['lead']-rest for c in S]; H=[heights[k%len(heights)] for k in range(len(S))]; R=[rolls[k%len(rolls)] for k in range(len(S))]; s.h=lambda y:float(np.interp(y,Y,H)); s.r=lambda y:float(np.interp(y,Y,R))
    def sign(s,k,t): c=s.signs[k]; return c['y']-c['lead']*(1-min(1,max(0,(t-c['in'])/(c['out']-c['in']))))
    def place(s,t):
        y=s.y(t); x,z=.5*math.sin(t*1.1),(s.h(y-3)+s.h(y)+s.h(y+3))/3
        for m,a,b,w in s.sw:
            if abs(y-m)<4*w: q=math.exp(-((y-m)/w)**2); x+=a*q; z+=b*q
        return np.array([x,y,z])
    def pose(s,t):
        p=s.place(t); v=(s.place(t+.02)-s.place(t-.02))/.04; sp=float(np.linalg.norm(v)); y=p[1]; k=next((i for i,c in enumerate(s.signs) if c['y']>y+3 and s.sign(i,t)>y+3),len(s.signs)-1); q=s.sign(k,t)
        near=ease((27-(q-y))/9)*ease((q-y)/4); a=np.array([0,max(q,y+3),s.sign_z-.1])-p; b=s.place(t+.16)+[0,9,.4]-p; d=near*a/np.linalg.norm(a)+(1-near)*b/np.linalg.norm(b); return p,d/np.linalg.norm(d),float(np.clip(-v[0]*.8,-30,30))+s.r(y),20-6*min(1,sp/80),sp
if __name__=='__main__':
    f=SignFlight([(0.,1.1,1.6),(2.0,2.9,3.3),(3.4,5.4,6.0),(6.9,7.5,8.0)]); T=np.arange(0,8,1/30); sp=[f.pose(t)[4] for t in T]
    print('speed least, middle, most:',*(round(float(q),1) for q in (min(sp),np.median(sp),max(sp)))); [print(f"sign {k}: shown {c['in']:.2f} to {c['out']:.2f} s, {f.sign(k,c['in'])-f.y(c['in']):.1f} m ahead at its start, {f.sign(k,c['out'])-f.y(c['out']):.1f} m at its end") for k,c in enumerate(f.signs)]
