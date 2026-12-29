"""A lyric sign bursts: every little block of its letters flies on ahead of the lens and outwards, falls, and shrinks away before the lens touches it. Needs cubes.py.
  s=Smash(P,size,colour)      P: (N,3) block middles in the world, size: block edge (number or (N,)), colour (N,3) linear
  s.set(t-t_break,lens_y)     every frame; hides itself before 0 and after 1.1 s. lens_y = where the camera is along +y (the sign is in front of it, the way of flight is +y)
Hide the whole sign at the same moment. Blocks fly the way the camera goes, faster than it, so the lens never swallows them."""
import numpy as np
from cubes import Cubes
def fly(P,size,q,lens_y,r):
    """positions, sizes and spin at q seconds after the break. r: (N,6) fixed random numbers"""
    mid=P.mean(0); v=np.stack([np.sign(P[:,0]-mid[0]+.01)*(3+9*r[:,0])+(P[:,0]-mid[0])*2.4,13+16*r[:,1],(P[:,2]-mid[2])*2.4+6*r[:,2]],1); X=P+v*q+np.array([0,0,-11.])*q*q; X[:,2]=np.maximum(X[:,2],.1)
    return X,size*np.clip(1.6-q*2.5,0,1)*np.clip((X[:,1]-lens_y-.5)/.6,0,1)*(1+r[:,3]),q*14*(r[:,4]-.5)
class Smash:
    def __init__(s,P,size,colour,seed=4,most=1500):
        i=np.linspace(0,len(P)-1,min(len(P),most)).astype(int); s.P=np.asarray(P,float)[i]; s.z=np.broadcast_to(size,len(P))[i]; s.c=np.broadcast_to(colour,(len(P),3))[i]; s.r=np.random.default_rng(seed).random((len(i),6)); s.b=Cubes('smash',len(i))
    def set(s,q,lens_y):
        s.b.o.hide_render=not 0<=q<1.1
        if 0<=q<1.1: X,z,a=fly(s.P,s.z,q,lens_y,s.r); s.b.set(X,z,s.c,.35,a)
