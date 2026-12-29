"""Petals (or leaves, ash, snow) falling for ever in a box of air, drifting with the wind. Needs cubes.py.
  p=Petals(420,centre=(0,0,0),box=(26,28,9),colours=('ffb3d6','f28abf')); p.set(t,lens)      lens = camera position; every frame
The same t always gives the same picture, so frames may be rendered in any order. A petal within 1.1 units of the lens shrinks to nothing: otherwise one of them fills a frame."""
import numpy as np
from cubes import Cubes,lin
def fall(t,r,centre,box,lens,speed=.7):
    """positions, sizes (N,3) and spin at time t. r: (N,6) fixed random numbers"""
    z=box[2]-(r[:,2]*box[2]+t*(speed+.5*r[:,3]))%box[2]; P=np.asarray(centre,float)+np.stack([(r[:,0]-.5)*box[0]+np.sin(t*1.1+r[:,4]*6.3)*.6+(box[2]-z)*.25,(r[:,1]-.5)*box[1],z],1); near=np.clip((np.linalg.norm(P-np.asarray(lens,float),axis=1)-1.1)/1.2,0,1)
    return P,np.stack([.085+.05*r[:,5],.085+.04*r[:,4],np.full(len(r),.018)],1)*near[:,None],t*2.2*(r[:,3]+.3)+r[:,4]*6
class Petals:
    def __init__(s,n=420,centre=(0,0,0),box=(26,28,9),colours=('ffb3d6','f28abf'),glow=.25,speed=.7,seed=4): s.r=np.random.default_rng(seed).random((n,6)); s.a=(centre,box); s.v=speed; s.g=glow; s.c=np.array([lin(c) for c in colours])[(s.r[:,5]*len(colours)).astype(int)]; s.b=Cubes('petals',n)
    def set(s,t,lens): P,z,a=fall(t,s.r,*s.a,lens,s.v); s.b.set(P,z,s.c,s.g,a)
