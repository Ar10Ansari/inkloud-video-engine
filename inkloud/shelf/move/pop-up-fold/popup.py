"""Pop-up book moves for any Blender object: fold up from the floor, open like a door, drop in on threads. Put the object's origin on its hinge.
  k=snap(t,1.2)          0 before 1.2 s, then up with one card-like overshoot and a small settle; (1-away(t,3.0,3.17)) takes it down again
  fold(o,k)              stands up from lying flat (hinge along x)          fold(o,k,back=False) falls the other way
  door(o,k)              turns open round its upright edge (hinge along z)
  hang(o,k,z)            comes down from above the picture to height z
  rise(o,k)              a block grows out of the floor
Children move along; everything is hidden while k is about 0. The value is set new each frame, so frames may be rendered in any order."""
import math
clamp=lambda x:min(1.,max(0.,x))
def snap(t,start,d=.42):
    x=(t-start)/d; return 0. if x<=0 else 1. if x>=3 else 1-math.exp(-4.6*x)*math.cos(6.4*x)
def away(t,a,b): x=clamp((t-a)/(b-a)); return x*x      # slow start, fast end: a page falling shut
def kick(t,beat,d=.35): return 0. if t<beat else math.exp(-(t-beat)/d*3.2)      # 1 on the beat, gone d seconds later: add a little of it to a height or a light
def family(o): return [o]+[k for c in o.children for k in family(c)]
def show(o,on):
    for q in family(o): q.hide_render=not on
def fold(o,k,back=True): show(o,k>.015); o.rotation_euler.x=(-1 if back else 1)*(1-k)*math.pi/2
def door(o,k,left=True): show(o,k>.015); o.rotation_euler.z=(1 if left else -1)*(1-k)*math.pi/2
def hang(o,k,z,drop=9.): show(o,k>.002); o.location.z=z+(1-k)*drop
def rise(o,k): show(o,k>.01); o.scale.z=max(k,.01)
if __name__=='__main__': print('snap:',[(round(i/30,2),round(snap(i/30,0),2)) for i in range(0,40,3)])
