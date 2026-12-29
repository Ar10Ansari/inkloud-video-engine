"""A leaded church window with random coloured panes that glows by itself. All drawn in code; no picture file.
  w=window(seed=3)                      a pointed window 3 wide and 7 high, standing on z=0 with its middle at x=0, facing -y; w.location / w.rotation_euler place it
  window(5,glow=1.05,warm=True)         warmer panes         window(3,width=2.,height=5.)
  picture(seed)                         only the picture: numpy (800,320,3), linear colours, bottom row first
Make 3 or 4 seeds and repeat them along a wall; a different seed for each window is not needed. For light on the floor add your own coloured lamps: the glass shines but lights little."""
import bpy,math,numpy as np
PANES=np.array([(.75,.02,.03),(.55,0,.05),(.02,.06,.55),(.03,.16,.75),(.95,.52,.05),(.02,.30,.32),(.30,.02,.40),(.95,.75,.30)])
def picture(seed,warm=False,w=320,h=800,g=56):
    r=np.random.default_rng(seed); pr=np.array([.22,.16,.16,.12,.16,0,.06,.12] if warm else [.23,.14,.22,.17,.10,.05,.05,.04]); n,m=h//g+3,w//g+3
    P=np.stack([(np.arange(m)[None]+r.random((n,m))-1)*g,(np.arange(n)[:,None]+r.random((n,m))-1)*g],-1).reshape(-1,2); y,x=np.mgrid[0:h,0:w].astype(np.float32); d=np.stack([(x-a)**2+(y-b)**2 for a,b in P],-1); o=np.argpartition(d,1,-1)[...,:2]; q=np.sqrt(np.take_along_axis(d,o,-1)); I=np.take_along_axis(o,q.argmin(-1)[...,None],-1)[...,0]
    c=PANES[r.choice(8,len(P),p=pr/pr.sum())][I]; lead=(abs(q[...,0]-q[...,1])<6)|(abs((y/h*5)%1-.5)>.485)|(abs(x-w/2)<6)|(x<10)|(x>w-10); c=np.clip(c*(.55+.45*r.random((h//10+1,w//10+1)).repeat(10,0).repeat(10,1)[:h,:w])[...,None],0,1); c[lead]=0; return c
def arch(w,z0,z1,n=9):
    h=z1-z0; R=(w*w+h*h)/(2*w); a=math.asin(min(1,h/R)) if R>=w else math.pi-math.asin(h/R); q=np.linspace(0,a,n); L=np.stack([R-w-R*np.cos(q),z0+R*np.sin(q)],1); return np.concatenate([L,(L*[-1,1])[::-1][1:]])
def window(seed=3,glow=1.5,warm=False,width=3.,height=7.,frame=.07):
    c=picture(seed,warm); h,w,_=c.shape; im=bpy.data.images.new(f'glass{seed}',w,h,float_buffer=True); px=np.ones((h,w,4),np.float32); px[...,:3]=c; im.pixels.foreach_set(px.ravel()); im.pack()
    m=bpy.data.materials.new('glass'); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); i=t.nodes.new('ShaderNodeTexImage'); i.image=im; e=t.nodes.new('ShaderNodeEmission'); e.inputs[1].default_value=glow; u=t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(i.outputs[0],e.inputs[0]); t.links.new(e.outputs[0],u.inputs[0])
    a=width/2; Q=np.concatenate([[(-a,0)],arch(a,height*.514,height),[(a,0)]]); me=bpy.data.meshes.new('window'); me.from_pydata([(x,0,z) for x,z in Q],[],[tuple(range(len(Q)))]); me.materials.append(m); l=me.uv_layers.new(); l.data.foreach_set('uv',np.array([((Q[v][0]+a)/width,Q[v][1]/height) for p in me.polygons for v in p.vertices]).ravel()); o=bpy.data.objects.new('window',me); bpy.context.scene.collection.objects.link(o)
    if frame:
        cu=bpy.data.curves.new('lead','CURVE'); cu.dimensions='3D'; cu.bevel_depth=frame; s=cu.splines.new('POLY'); s.points.add(len(Q)-1); s.use_cyclic_u=True
        for p,(x,z) in zip(s.points,Q): p.co=(x,-.02,z,1)
        k=bpy.data.materials.new('lead'); k.use_nodes=True; b=next(n for n in k.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.004,.004,.006,1); b.inputs['Roughness'].default_value=.6; cu.materials.append(k); f=bpy.data.objects.new('lead',cu); bpy.context.scene.collection.objects.link(f); f.parent=o
    return o
