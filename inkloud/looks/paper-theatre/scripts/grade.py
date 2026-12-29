"""lens glow, vignette, moving grain. python scripts/grade.py SRC_DIR DST_DIR [workers]  (skips frames already graded from a newer or same source)"""
import sys,os,glob,numpy as np
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
from scipy import ndimage as ndi
def one(a):
    src,dst=a
    if os.path.exists(dst) and os.path.getmtime(dst)>=os.path.getmtime(src): return 0
    n=int(os.path.basename(src)[:5]); a=np.asarray(Image.open(src).convert('RGB')).astype(np.float32)/255; h,w,_=a.shape; k=h/1350
    L=a**2.2; hi=np.clip(L-.55,0,None)+np.clip(L[...,:1]-.45,0,None)*np.array([.5,.12,.05],np.float32)
    def blur(s,q):   # wide blurs on a small copy
        hh,ww=h//q,w//q; m=hi[:hh*q,:ww*q].reshape(hh,q,ww,q,3).mean((1,3)); m=ndi.gaussian_filter(m,(s*k/q,s*k/q,0))
        return np.stack([np.asarray(Image.fromarray(m[...,c]).resize((w,h),Image.BICUBIC)) for c in range(3)],-1)
    L=L+.12*blur(7,2)+.13*blur(28,6)+.13*blur(90,15)
    y,x=np.ogrid[0:h,0:w]; r=np.hypot((x/w-.5),(y/h-.52)*1.15); v=(1-.40*np.clip((r-.36)/.42,0,1)**1.6).astype(np.float32)
    L=np.clip(L-.004,0,None)*np.array([1.0,1.03,1.10],np.float32); o=np.clip(L*v[...,None],0,1)**(1/2.2); o+=np.random.default_rng(n).normal(0,.0055,(h,w,1)).astype(np.float32)
    Image.fromarray((o.clip(0,1)*255+.5).astype('uint8')).save(dst+'.tmp.png',compress_level=1); os.replace(dst+'.tmp.png',dst); return 1
if __name__=='__main__':
    s,d=sys.argv[1:3]; os.makedirs(d,exist_ok=True); F=[f for f in sorted(glob.glob(s+'/*.png')) if '.tmp' not in f]
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 4) as p: print('graded',sum(p.map(one,[(f,d+'/'+os.path.basename(f)) for f in F],chunksize=4)),'of',len(F))
