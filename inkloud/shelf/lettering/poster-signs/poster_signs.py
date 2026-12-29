"""Lyrics as heavy block signs with a black plate behind them, which slam down on their sung moment. The alphabet is drawn here (A to Z, 2, ' - * ?), 10 cells tall, so no font file is needed.
  cells,width=word('WORD')                        the word as a set of cells; width counted in cells
  o=sign('WORD',cell=.16,colour='ff2f22')         one mesh object, its lower left corner at its origin, front facing -y
  slam(o,t,sung,place)                             every frame: comes from behind (+y) in 0.1 s, lands on the sung moment, squashes and springs back
  L=layout([['FIRST','BIG'],['ROW']],width=10.2,top=5.6)   -> [(row, word, x, z, cell)] with every row as wide as the road
Harsh words: write the stars yourself, the * sign is in the alphabet."""
import bpy,math,numpy as np
from mathutils import Matrix
from cubes import BOX,lin,paint
ABC={'A':"0 0 1 8,4 0 5 8,1 8 4 9,2 3 3 4",'B':"0 0 1 9,2 0 4 1,2 4 4 5,2 8 4 9,4 1 5 4,4 5 5 8",'C':"0 1 1 8,1 0 4 1,1 8 4 9,4 1 5 3,4 6 5 8",'D':"0 0 1 9,2 0 4 1,2 8 4 9,4 1 5 8",
'E':"0 0 1 9,2 0 4 1,2 4 3 5,2 8 4 9",'F':"0 0 1 9,2 4 3 5,2 8 4 9",'G':"0 1 1 8,1 0 4 1,1 8 4 9,4 1 5 4,3 4 5 4,4 7 5 8",'H':"0 0 1 9,4 0 5 9,2 4 3 5",'I':"0 0 1 9",'J':"3 1 4 9,0 1 1 3,1 0 3 1",
'K':"0 0 1 9,2 4 3 5,3 6 4 7,4 7 5 9,3 2 4 3,4 0 5 2",'L':"0 0 1 9,2 0 4 1",'M':"0 0 1 9,6 0 7 9,2 6 2 8,5 6 5 8,3 4 4 7",'N':"0 0 1 9,5 0 6 9,2 5 2 8,3 3 3 6,4 1 4 4",'O':"0 1 1 8,4 1 5 8,1 0 4 1,1 8 4 9",
'P':"0 0 1 9,2 8 4 9,2 3 4 4,4 4 5 8",'Q':"0 1 1 8,4 1 5 8,1 0 4 1,1 8 4 9,3 2 3 2,5 0 5 0",'R':"0 0 1 9,2 8 4 9,2 4 4 5,4 5 5 8,3 2 4 3,4 0 5 2",'S':"0 1 1 2,1 0 4 1,4 1 5 4,1 4 4 5,0 5 1 8,1 8 4 9,4 7 5 8",'T':"2 0 3 9,0 8 5 9",
'U': "0 1 1 9,4 1 5 9,1 0 4 1", 'V': "0 4 1 9,4 4 5 9,1 2 2 4,3 2 4 4,2 0 3 2", 'W': "0 0 1 9,6 0 7 9,2 1 2 3,5 1 5 3,3 2 4 5", 'X': "0 7 1 9,4 7 5 9,1 5 2 7,3 5 4 7,2 4 3 5,1 2 2 4,3 2 4 4,0 0 1 2,4 0 5 2", 'Y': "0 6 1 9,4 6 5 9,1 4 4 6,2 0 3 4", 'Z': "0 8 5 9,4 6 5 7,3 5 4 6,2 3 3 4,1 2 2 3,0 0 5 1,0 1 1 2",
"'": "0 7 1 9", '-': "0 4 2 5", '*': "2 3 2 7,0 5 4 5,1 4 3 6,0 3 0 3,4 3 4 3,0 7 0 7,4 7 4 7", '?': "0 6 1 8,1 8 4 9,4 6 5 8,2 4 4 5,2 3 3 3,2 0 3 1", '2': "0 7 1 8,1 8 4 9,4 5 5 8,3 4 4 5,2 3 3 4,1 2 2 3,0 0 5 1"}
NORM=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
def letter(ch):
    c={(x,y) for q in ABC[ch].split(',') for a,b,d,e in [map(int,q.split())] for x in range(a,d+1) for y in range(b,e+1)}; return c,max(x for x,_ in c)+1
def word(w):
    out,x=set(),0
    for ch in w: c,n=letter(ch); out|={(x+a,b) for a,b in c}; x+=n+1
    return out,x-1
def layout(rows,width=10.2,top=5.6,most=.32,gap=.16):
    n=[sum(word(w)[1] for w in r)+4*(len(r)-1) for r in rows]; c=[min(width/q,most) for q in n]; k=min(1,(top-gap*(len(c)-1))/sum(10*q for q in c)); c=[q*k for q in c]; z=sum(10*q for q in c)+gap*(len(c)-1); L=[]
    for i,(r,m,q) in enumerate(zip(rows,n,c)):
        z-=10*q; x=-m*q/2
        for w in r: L.append((i,w,x,z,q)); x+=(word(w)[1]+4)*q
        z-=gap
    return L
def sign(text,cell=.16,colour='f6e7c8',side='7d5a48',glow=.5,depth=5):
    cl,_=word(text); pl={(a+i,b+j) for a,b in cl for i in (-1,0,1) for j in (-1,0,1)}; P,C,E=[],[],[]
    for S,y0,y1,f_,s_,e_ in ((cl,0,depth,lin(colour),lin(side),glow),(pl,depth*.5,depth+.6,lin('0b080b'),lin('0b080b'),0)):
        for a,b in sorted(S):
            for f,(nx,ny,nz) in enumerate(NORM):
                if (nx and (a+nx,b) in S) or (nz and (a,b+nz) in S) or ny==1: continue
                q=BOX[f]+.5; P.append(np.stack([(q[:,0]+a)*cell,(y0+q[:,1]*(y1-y0))*cell,(q[:,2]+b)*cell],1)); C.append(f_ if ny else s_); E.append(e_ if ny else e_*.2)
    me=bpy.data.meshes.new(text); me.from_pydata(np.concatenate(P).tolist(),[],[tuple(range(4*i,4*i+4)) for i in range(len(P))]); me.attributes.new('col','FLOAT_VECTOR','FACE').data.foreach_set('vector',np.array(C,np.float32).ravel()); me.attributes.new('em','FLOAT','FACE').data.foreach_set('value',np.array(E,np.float32))
    m=bpy.data.materials.get('signs') or paint(.6); m.name='signs'; me.materials.append(m); o=bpy.data.objects.new(text,me); bpy.context.scene.collection.objects.link(o); return o
def slam(o,t,sung,place):
    p=min(1,max(0,(t-sung+.10)/.10)); o.hide_render=t<=sung-.10; o.matrix_world=Matrix.Translation((place[0],place[1]+9*(1-p*p),place[2]))@Matrix.Diagonal((1,1,1-.22*math.exp(-max(0,t-sung)*16)*(p>=1),1))
