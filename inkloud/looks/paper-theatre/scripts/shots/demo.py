"""Smallest shot: two columns fold up, a moon drops in on its threads, and a slow push in. Copy this file to start a new one. build() makes things once; pose() sets EVERYTHING for time t and returns the camera."""
from paper import *
def build(T0,T1): return dict(T0=T0,T1=T1,moon=moon(),cols=[column(-3.6,4.6,.0062),column(3.6,4.6,.0062)])
def pose(S,t):
    a=S['T0']; hang(S['moon'].root,spring(t,a+.05,.5),6.9)
    for i,c in enumerate(S['cols']): fold(c,spring(t,a+.15+.1*i,.45))
    k=min(1,max(0,(t-a)/4)); return dict(r=26-2*k,az=-4+6*k)
