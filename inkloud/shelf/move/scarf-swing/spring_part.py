"""A scarf end, hair, a chain, a lamp: anything that hangs from something that moves. It follows late, swings past and settles. Plain numpy.
  s=Spring(target,seconds)      target(t) -> tuple of angles the part would take if it were stiff
  s(t)                          -> the angles it really has, for any t in any order (worked out once from the first frame)
  half = seconds to cover half the way (.09 light scarf, .16 heavy hair), bounce = 0 none .. 1 swings long (.75 scarf, .6 hair)
drive(move) makes the target from the wearer's own movement: move(t) -> (height, turn in radians). A step down throws the end out, a turn throws it sideways, wind keeps it alive."""
import math,numpy as np
class Spring:
    def __init__(s,target,seconds,half=.09,bounce=.35,hz=240):
        x=np.array(target(0.),float); v=np.zeros_like(x); s.hz,s.x=hz,[]; w=.69/half; z=1-bounce*.8; dt=1/hz
        for i in range(int(seconds*hz)+hz): v+=(w*w*(np.array(target(i*dt),float)-x)-2*z*w*v)*dt; x=x+v*dt; s.x.append(x.copy())
    def __call__(s,t): return s.x[max(0,min(len(s.x)-1,int(t*s.hz)))]
def drive(move,rest=-.16,bob=.035,turn=.10,wind=.10):
    """angles (forward, sideways) for a part hanging at the back or front of a walking figure"""
    def f(t,e=.02): (h0,r0),(h1,r1)=move(t-e),move(t+e); g=.5+.5*math.sin(t*.9); return rest-bob*(h1-h0)/(2*e)-wind*g*math.sin(t*2.3)**2,max(-.8,min(.8,-(r1-r0)/(2*e)*turn))+.9*wind*math.sin(t*2.1)*g
    return f
if __name__=='__main__':      # a figure that walks, stops at 2 s and turns round at 3 s
    move=lambda t:(abs(math.cos(math.pi*t/.45))*.7 if t<2 else .7*0,(lambda u:u*u*(3-2*u))(min(1,max(0,(t-3)/.6)))*3.05); s=Spring(drive(move,wind=0.),6,.10,.75); stiff=drive(move,wind=0.)
    print('turn at 3.0 to 3.6 s, sideways angle stiff / sprung:',[(round(t,1),round(stiff(t)[1],2),round(float(s(t)[1]),2)) for t in np.arange(3.,4.7,.2)])
