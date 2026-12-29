"""Paper-cutting toolkit: splines -> raster masks -> booleans/offsets -> clean vector rings."""
import numpy as np, math
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
S=4  # raster px per drawing unit
class Canvas:
    def __init__(s,x0,y0,x1,y1):
        s.x0,s.y0,s.x1,s.y1=x0,y0,x1,y1; s.w=int((x1-x0)*S); s.h=int((y1-y0)*S); s.sheets=[]
    def px(s,p): p=np.asarray(p,float); return np.c_[(p[:,0]-s.x0)*S,(s.y1-p[:,1])*S]
    def poly(s,*rings):
        im=Image.new('1',(s.w,s.h)); d=ImageDraw.Draw(im)
        for r in rings: d.polygon([tuple(q) for q in s.px(r)],fill=1)
        return np.array(im)
    def add(s,name,col,z,mask,sm=1.1):
        """store a sheet: colour key, stacking order z (units of card), mask"""
        s.sheets.append(dict(name=name,col=col,z=z,mask=mask,sm=sm))
    def disc(s,cx,cy,r):
        a=np.linspace(0,2*math.pi,200); return s.poly(np.c_[cx+r*np.cos(a),cy+r*np.sin(a)])
def bbox(m,pad=0):
    r=np.where(m.any(1))[0]; k=np.where(m.any(0))[0]
    if len(r)==0: return None
    return max(r[0]-pad,0),r[-1]+1+pad,max(k[0]-pad,0),k[-1]+1+pad
def grow(m,r):
    pad=int(abs(r)*S)+4; b=bbox(m,pad)
    if b is None: return m
    out=np.zeros_like(m) if r>0 else m.copy(); sl=(slice(b[0],b[1]),slice(b[2],b[3])); q=m[sl]
    out[sl]= ndi.distance_transform_edt(~q)<=r*S if r>0 else ndi.distance_transform_edt(np.pad(q,1))[1:-1,1:-1]>-r*S
    return out
def spl(pts,closed=False,n=14):
    """centripetal Catmull-Rom; a point given as (x,y,1) is a sharp corner"""
    P=[(p[0],p[1]) for p in pts]; C=[len(p)>2 and p[2] for p in pts]; N=len(P)
    out=[]; segs=N if closed else N-1
    for i in range(segs):
        p1=np.array(P[i],float);p2=np.array(P[(i+1)%N],float)
        p0=np.array(P[i-1],float) if (closed or i>0) and not C[i] else 2*p1-p2
        p3=np.array(P[(i+2)%N],float) if (closed or i+2<N) and not C[(i+1)%N] else 2*p2-p1
        t0=0;t1=t0+max(np.linalg.norm(p1-p0),1e-6)**.5;t2=t1+max(np.linalg.norm(p2-p1),1e-6)**.5;t3=t2+max(np.linalg.norm(p3-p2),1e-6)**.5
        for t in np.linspace(t1,t2,n,endpoint=False):
            A1=(t1-t)/(t1-t0)*p0+(t-t0)/(t1-t0)*p1;A2=(t2-t)/(t2-t1)*p1+(t-t1)/(t2-t1)*p2;A3=(t3-t)/(t3-t2)*p2+(t-t2)/(t3-t2)*p3
            B1=(t2-t)/(t2-t0)*A1+(t-t0)/(t2-t0)*A2;B2=(t3-t)/(t3-t1)*A2+(t-t1)/(t3-t1)*A3
            out.append((t2-t)/(t2-t1)*B1+(t-t1)/(t2-t1)*B2)
    if not closed: out.append(np.array(P[-1],float))
    return np.array(out)
def rib(pts,w,n=14,round_=False):
    """variable width strip along a spline; w = widths at evenly spaced stations"""
    c=spl(pts,n=n); d=np.gradient(c,axis=0); d/=np.linalg.norm(d,axis=1)[:,None]+1e-9
    L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]; L/=L[-1]
    xs=np.linspace(0,1,len(w)); 
    from scipy.interpolate import PchipInterpolator
    ww=PchipInterpolator(xs,w)(L)/2 if len(w)>2 else np.interp(L,xs,w)/2
    nn=np.c_[-d[:,1],d[:,0]]
    a=c+nn*ww[:,None]; b=c-nn*ww[:,None]
    if round_:
        def cap(p,dr,r): 
            th=np.linspace(math.pi/2,-math.pi/2,14); nr=np.array([-dr[1],dr[0]]); return np.array([p+r*(math.sin(t)*nr+math.cos(t)*dr) for t in th])
        return np.r_[a,cap(c[-1],d[-1],ww[-1]),b[::-1],cap(c[0],-d[0],ww[0])]
    return np.r_[a,b[::-1]]
def rdp(P,eps):
    keep=np.zeros(len(P),bool);keep[0]=keep[-1]=True;st=[(0,len(P)-1)]
    while st:
        a,b=st.pop()
        if b<=a+1: continue
        d=P[b]-P[a];q=P[a+1:b]-P[a];l=np.hypot(*d)
        h=np.abs(d[0]*q[:,1]-d[1]*q[:,0])/l if l>1e-9 else np.hypot(q[:,0],q[:,1])
        i=h.argmax()
        if h[i]>eps: k=a+1+i;keep[k]=True;st+=[(a,k),(k,b)]
    return P[keep]
def trace(mask,cv,sm=1.1,eps=.10,minarea=6):
    """marching squares on a softened mask -> rings in drawing units"""
    ys,xs=np.where(mask)
    if len(ys)==0: return []
    y0,y1,x0,x1=max(ys.min()-6,0),ys.max()+7,max(xs.min()-6,0),xs.max()+7
    f=np.pad(mask[y0:y1,x0:x1].astype(np.float32),2); f=ndi.gaussian_filter(f,sm)-.5; f[f==0]=1e-6
    b=f>0; code=(b[:-1,:-1]*1+b[:-1,1:]*2+b[1:,1:]*4+b[1:,:-1]*8)
    T={1:[(3,0)],2:[(0,1)],3:[(3,1)],4:[(1,2)],5:[(3,0),(1,2)],6:[(0,2)],7:[(3,2)],8:[(2,3)],9:[(2,0)],10:[(0,1),(2,3)],11:[(2,1)],12:[(1,3)],13:[(1,0)],14:[(0,3)]}
    nxt={};pos={}
    for i,j in zip(*np.where((code>0)&(code<15))):
        i=int(i);j=int(j)
        def e(k):
            if k==0: key=(0,i,j);a,c=f[i,j],f[i,j+1];p=(j+a/(a-c),i)
            elif k==2: key=(0,i+1,j);a,c=f[i+1,j],f[i+1,j+1];p=(j+a/(a-c),i+1)
            elif k==3: key=(1,i,j);a,c=f[i,j],f[i+1,j];p=(j,i+a/(a-c))
            else: key=(1,i,j+1);a,c=f[i,j+1],f[i+1,j+1];p=(j+1,i+a/(a-c))
            pos[key]=p;return key
        for a,c in T[int(code[i,j])]: nxt[e(a)]=e(c)
    rings=[]
    while nxt:
        k=next(iter(nxt));r=[]
        while k in nxt: r.append(pos[k]);k=nxt.pop(k)
        P=np.array(r,float)
        if len(P)<8: continue
        P=np.c_[(P[:,0]-2+x0+.5)/S+cv.x0,cv.y1-(P[:,1]-2+y0+.5)/S]
        A=.5*np.sum(P[:,0]*np.roll(P[:,1],-1)-P[:,1]*np.roll(P[:,0],-1))
        if abs(A)<minarea: continue
        h=len(P)//2; Q=np.r_[rdp(P[:h+1],eps)[:-1],rdp(np.r_[P[h:],P[:1]],eps)[:-1]]
        rings.append([[round(float(a),3),round(float(c),3)] for a,c in Q])
    return rings
COL=dict(ivory=(240,226,198),cream=(214,192,154),shade=(150,122,88),gold=(214,160,58),gold2=(170,112,34),amber=(196,120,36),
 crimson=(168,24,30),wine=(98,12,20),black=(22,16,18),coal=(42,28,30),skin=(232,190,150),skin2=(196,146,108),red=(200,36,36),tan=(222,170,92),umber=(96,48,22),skin3=(112,60,38),stock=(226,206,170),plum=(58,18,40),hwine=(110,16,28),bg=(120,14,18))
def preview(cv,path,scale=1.0,bg='bg'):
    im=np.zeros((cv.h//2,cv.w//2,3),np.float32);im[:]=COL[bg]
    for s in sorted(cv.sheets,key=lambda s:s['z']):
        m=s['mask'][::2,::2][:cv.h//2,:cv.w//2]; b=bbox(m,14)
        if b is None: continue
        sl=(slice(b[0],b[1]),slice(b[2],b[3])); m=m[sl]
        a=ndi.gaussian_filter(np.roll(m,(5,4),(0,1)).astype(np.float32),3)*.55
        q=im[sl]; q*=(1-a)[...,None]; q[m]=COL[s['col']]
    Image.fromarray(im.clip(0,255).astype('uint8')).resize((int(cv.w/S*scale),int(cv.h/S*scale)),Image.LANCZOS).save(path)
