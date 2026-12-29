"""Pop-up book engine (paper theatre). Every shot imports this: from paper import *
Everything is real card in 3D. Units: frame height is about 15.6 at the figures. Camera looks along +Y; cards face -Y; Z is up.
"""
import bpy,json,math,random,sys,os,time
from mathutils import Vector,Matrix
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')); SH=ROOT+'/work/sheets/'
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; col=sc.collection; random.seed(5)
R=json.load(open(ROOT+'/audio/reel.json')); FPS=30; DUR=R['dur']; BEATS=R['beats']
def lin(c): return tuple(((v/255)/12.92 if v/255<=.04045 else ((v/255+.055)/1.055)**2.4) for v in c)+(1,)
# ------------------------------------------------ paper
def paper(name,rgb,edge=None,foil=False,emit=0,rough=.78,bump=1.0,ecol=None):
    """returns [face material, cut-edge material]"""
    out=[]
    for part in (0,1):
        m=bpy.data.materials.new(name+('_edge' if part else '')); m.use_nodes=True; nt=m.node_tree; N=nt.nodes; K=nt.links
        b=next(n for n in N if n.type=='BSDF_PRINCIPLED'); base=lin(rgb if not part else (edge or rgb))
        tc=N.new('ShaderNodeTexCoord'); oi=N.new('ShaderNodeObjectInfo')
        add=N.new('ShaderNodeVectorMath'); add.operation='ADD'; K.new(tc.outputs['Object'],add.inputs[0])
        cmb=N.new('ShaderNodeCombineXYZ'); mul=N.new('ShaderNodeMath'); mul.operation='MULTIPLY'; mul.inputs[1].default_value=37; K.new(oi.outputs['Random'],mul.inputs[0]); K.new(mul.outputs[0],cmb.inputs[0]); K.new(mul.outputs[0],cmb.inputs[2]); K.new(cmb.outputs[0],add.inputs[1])
        def noise(scale,det,stretch=(1,1,1),rot=0):
            mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; mp.inputs['Rotation'].default_value=(0,rot,0); K.new(add.outputs[0],mp.inputs[0])
            n=N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=scale; n.inputs['Detail'].default_value=det; n.inputs['Roughness'].default_value=.65; K.new(mp.outputs[0],n.inputs['Vector']); return n.outputs[0]
        fib=noise(26,4,(1,1,.34),.9); fib2=noise(31,4,(.38,1,1),.5); grain=noise(62,3); mott=noise(2.2,3)
        def mth(op,a,c):
            q=N.new('ShaderNodeMath'); q.operation=op
            for i,v in enumerate((a,c)):
                if isinstance(v,(int,float)): q.inputs[i].default_value=v
                else: K.new(v,q.inputs[i])
            return q.outputs[0]
        h=mth('ADD',mth('ADD',mth('MULTIPLY',fib,.5),mth('MULTIPLY',fib2,.5)),mth('MULTIPLY',grain,.7))
        # colour: fibre flecks + mottling + slight per-sheet shift
        v=mth('ADD',mth('MULTIPLY',mth('SUBTRACT',h,.85),1.25),mth('MULTIPLY',mth('SUBTRACT',mott,.5),.42)); v=mth('ADD',v,mth('MULTIPLY',mth('SUBTRACT',oi.outputs['Random'],.5),.16)); v=mth('ADD',v,1.0)
        vm=N.new('ShaderNodeVectorMath'); vm.operation='SCALE'; vm.inputs[0].default_value=base[:3]; K.new(v,vm.inputs['Scale']); K.new(vm.outputs[0],b.inputs['Base Color'])
        b.inputs['Roughness'].default_value=rough; b.inputs['Specular IOR Level'].default_value=.28
        bp=N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.55*bump; bp.inputs['Distance'].default_value=.012; K.new(h,bp.inputs['Height'])
        if foil and not part:
            b.inputs['Metallic'].default_value=.82; b.inputs['Roughness'].default_value=.40
            cr=noise(3.2,4); bp2=N.new('ShaderNodeBump'); bp2.inputs['Strength'].default_value=.35; bp2.inputs['Distance'].default_value=.05; K.new(cr,bp2.inputs['Height']); bp.inputs['Strength'].default_value=.2; K.new(bp2.outputs[0],bp.inputs['Normal'])
        K.new(bp.outputs[0],b.inputs['Normal'])
        if emit:
            ec=lin(ecol or rgb); vm2=N.new('ShaderNodeVectorMath'); vm2.operation='SCALE'; vm2.inputs[0].default_value=ec[:3]; K.new(v,vm2.inputs['Scale']); K.new(vm2.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=emit
        out.append(m)
    return out
M={ 'ivory':paper('ivory',(240,226,200),(250,240,220)),'cream':paper('cream',(214,190,150),(235,215,180)),'shade':paper('shade',(140,108,72),(190,160,120)),
 'gold':paper('gold',(232,168,66),(214,160,70),foil=True),'gold2':paper('gold2',(168,104,30),(232,178,96)),'amber':paper('amber',(205,122,34),(246,196,122)),'tan':paper('tan',(234,182,100),(240,205,140)),
 'crimson':paper('crimson',(168,20,28),(236,130,104)),'red':paper('red',(200,34,36),(244,150,120)),'wine':paper('wine',(92,10,20),(196,84,74)),'plum':paper('plum',(56,18,42),(150,92,48)),'hwine':paper('hwine',(104,12,26),(176,104,54)),'hblack':paper('hblack',(20,14,18),(128,80,38)),'black':paper('black',(24,17,20),(74,56,54)),'coal':paper('coal',(40,27,31),(90,68,64)),
 'skin':paper('skin',(214,146,96),(245,215,185),bump=.6),'skin3':paper('skin3',(112,60,38),(180,120,84)),'skin2':paper('skin2',(156,90,54),(215,170,135)),'umber':paper('umber',(92,46,22),(206,148,92)),'night':paper('night',(38,14,24),(120,70,60)),
 'moon':paper('moon',(150,13,17),(240,120,80),emit=.14,ecol=(255,60,30)),'moonmid':paper('moonmid',(118,9,14),(255,170,90),emit=.30,ecol=(255,50,25)),'moonlow':paper('moonlow',(110,26,6),(255,170,80),emit=.55,ecol=(255,104,18)),
 'goldhi':paper('goldhi',(250,196,92),(250,210,120),foil=True,emit=.12,ecol=(255,170,60)),'page':paper('page',(120,18,26),(226,206,170)),'riser':paper('riser',(30,16,20),(120,80,70)),'tread':paper('tread',(150,24,30),(190,70,60)),'stepr':paper('stepr',(54,14,20),(190,70,60)),
 'stock':paper('stock',(226,206,170)),'leaf':paper('leaf',(176,146,104),(236,214,176)),'cover':paper('cover',(74,8,14)),'table':paper('table',(16,9,10),rough=.55)}
def emis(name,rgb,s):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); e=nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=lin(rgb); e.inputs[1].default_value=s; o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0],o.inputs[0]); return m# ================================================ CARD -> MESH
BEV=.008
def sheet(rings,mat,s,t,name,curl=None,origin=None):
    """flat rings (x,z) -> card of thickness t; local origin kept so grain scales stay constant"""
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='2D'; cu.fill_mode='BOTH'; cu.extrude=t/2; cu.bevel_depth=BEV; cu.bevel_resolution=0
    for r in rings:
        sp=cu.splines.new('POLY'); sp.points.add(len(r)-1); sp.use_cyclic_u=True
        for p,q in zip(sp.points,r): p.co=(q[0]*s,q[1]*s,0,1)
    o=bpy.data.objects.new(name,cu); col.objects.link(o); dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); bpy.data.objects.remove(o); 
    me.transform(Matrix.Rotation(math.pi/2,4,'X')); me.materials.clear()
    for m in M[mat]: me.materials.append(m)
    for p in me.polygons: p.material_index=0 if abs(p.normal.y)>.92 else 1; p.use_smooth=False
    if curl:
        ox,oz,L,k,sk=curl
        for v in me.vertices:
            d=math.hypot(v.co.x-ox,v.co.z-oz)/L; v.co.y-=k*d*d
        for p in me.polygons: p.use_smooth=(p.material_index==0)
    ob=bpy.data.objects.new(name,me); col.objects.link(ob); return ob
def box(name,x0,x1,y0,y1,z0,z1,mats):
    """mats: front, top, (rest=front)"""
    v=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]; f=[(0,1,5,4),(4,5,6,7),(1,2,6,5),(3,0,4,7),(2,3,7,6)]
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); 
    for m in mats: me.materials.append(m)
    for i,p in enumerate(me.polygons): p.material_index=1 if i==1 else (2 if len(mats)>2 and i in(2,3) else 0)
    o=bpy.data.objects.new(name,me); col.objects.link(o); bv=o.modifiers.new('b','BEVEL'); bv.width=.012; bv.segments=2; return o
def strip(p0,p1,w,mat,name='strip'):
    """thin flat strip lying between two points (crease lines, threads)"""
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; cu.bevel_depth=w; sp=cu.splines.new('POLY'); sp.points.add(1); sp.points[0].co=(*p0,1); sp.points[1].co=(*p1,1); cu.materials.append(mat); o=bpy.data.objects.new(name,cu); col.objects.link(o); return o
def area(loc,tgt,size,power,rgb,sy=None):
    l=bpy.data.lights.new('a','AREA'); l.size=size; l.energy=power; l.color=lin(rgb)[:3]
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('a',l); col.objects.link(o); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); o.visible_camera=False; return o
def point(loc,power,rgb,r=.15):
    l=bpy.data.lights.new('p','POINT'); l.energy=power; l.color=lin(rgb)[:3]; l.shadow_soft_size=r; o=bpy.data.objects.new('p',l); col.objects.link(o); o.location=loc; o.visible_camera=False; return o
# ================================================ EASING
clamp=lambda x,a=0.,b=1.:max(a,min(b,x))
def ramp(t,a,b): return clamp((t-a)/(b-a)) if b!=a else float(t>=a)
def smooth(t,a,b): x=ramp(t,a,b); return x*x*(3-2*x)
def out3(t,a,b): x=ramp(t,a,b); return 1-(1-x)**3
def in2(t,a,b): x=ramp(t,a,b); return x*x
def spring(t,a,d=.42,over=.13):
    """0 before a, snaps to 1 with one card-like overshoot and a small settle"""
    x=(t-a)/d
    if x<=0: return 0.
    if x>=3: return 1.
    return 1-math.exp(-5.2*x)*math.cos(7.2*x)*(1 if x>0 else 0) if over is None else 1-math.exp(-4.6*x)*(math.cos(6.4*x)-.0*over)
def hit(t,b,d=.35):
    """1 at beat b, falling to 0 over d seconds: use it for kicks on the beat"""
    return 0. if t<b else math.exp(-(t-b)/d*3.2)
def beatpulse(t,d=.3):
    b=[x for x in BEATS if x<=t]; return hit(t,b[-1],d) if b else 0.
# ================================================ OBJECTS
def empty(name,loc=(0,0,0),parent=None):
    e=bpy.data.objects.new(name,None); col.objects.link(e); e.location=loc; e.parent=parent; return e
def allkids(e): return [e]+[k for c in e.children for k in allkids(c)]
def show(e,on):
    for o in allkids(e):
        if o.hide_render==bool(on): o.hide_render=not on
class Fig:
    """a layered card figure. root = empty at its base; parts[name] = empty at that joint. Angles in degrees, + = anticlockwise as seen by the camera"""
    def __init__(s,key,scale,loc,dz=.052,t=.022,parts=None,partof=None,curls=None,remap=None,data=None,parent=None):
        """parts: {name: (pivot_x, pivot_z, parent or None)} in drawing units. partof(sheet dict) -> part name or None. A sheet dict may also carry its own 'part'."""
        s.root=empty(key,loc,parent); s.s=scale; s.parts={}; s.piv={}; s.sheets={}; s.dz=dz
        for n,(x,z,p) in (parts or {}).items():
            px,pz=s.piv[p] if p else (0,0); s.parts[n]=empty(f'{key}.{n}',((x-px)*scale,0,(z-pz)*scale),s.parts[p] if p else s.root); s.piv[n]=(x,z)
        s.rest={n:e.location.copy() for n,e in s.parts.items()}; rnd=random.Random(5)
        for i,sh in enumerate(data or json.load(open(SH+key+'.json'))):
            if not sh['rings']: continue
            nm=sh['name']; cu=None
            if curls and nm.rstrip('0123456789') in curls:
                k=curls[nm.rstrip('0123456789')]; cu=(k[0]*scale,k[1]*scale,k[2]*scale,k[3]*rnd.uniform(.6,1.4),0)
            c=(remap or {}).get(sh['col'],sh['col'])
            if c=='black' and nm.startswith(('hair','cap','sidelock')): c='hblack'
            o=sheet(sh['rings'],c,scale,t,f'{key}_{nm}',cu); p=(partof(sh) if partof else None) or sh.get('part')
            if p in s.parts:
                x,z=s.piv[p]; o.data.transform(Matrix.Translation((-x*scale,0,-z*scale))); o.parent=s.parts[p]
            else: o.parent=s.root
            o.location.y=-sh['z']*dz-.0004*(i%9); s.sheets.setdefault(nm,[]).append(o)
    def turn(s,part,deg,dx=0,dz=0):
        e=s.parts[part]; e.rotation_euler=(0,-math.radians(deg),0); e.location=s.rest[part]+Vector((dx*s.s,0,dz*s.s))
    def stand(s,k,back=True): fold(s.root,k,back)
    def world(s,x,z,layer=0,part=None):
        """world position of drawing point (x,z) on a part, after posing"""
        bpy.context.view_layer.update(); e=s.parts[part] if part else s.root; px,pz=s.piv[part] if part else (0,0)
        return e.matrix_world@Vector(((x-px)*s.s,-layer*s.dz,(z-pz)*s.s))
def fold(e,k,back=True):
    """k=1 standing, k=0 flat on the floor (hidden when flat); values above 1 overshoot. The hinge is the object's own origin"""
    show(e,k>.015); e.rotation_euler.x=(-1 if back else 1)*(1-k)*math.pi/2
def side(e,k,left=True):
    """same, hinged like a door on its vertical edge"""
    show(e,k>.015); e.rotation_euler.z=(1 if left else -1)*(1-k)*math.pi/2
def hang(e,k,z,drop=9.):
    """k=0 pulled up out of frame on its threads, k=1 hanging at height z"""
    show(e,k>.002); e.location.z=z+(1-k)*drop
class Thread:
    def __init__(s,w=.011,mat='thread',bead=0):
        s.w=w; bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=1,depth=1); s.o=bpy.context.object; s.o.data.materials.append(EM[mat] if mat in EM else S_(mat)); s.b=None
        if bead: bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=bead); s.b=bpy.context.object; s.b.data.materials.append(S_('gold'))
    def set(s,p,q,on=True):
        p,q=Vector(p),Vector(q); d=q-p; s.o.hide_render=not on or d.length<1e-4; s.o.location=(p+q)/2; s.o.scale=(s.w,s.w,d.length); s.o.rotation_mode='QUATERNION'; s.o.rotation_quaternion=d.to_track_quat('Z','Y')
        if s.b: s.b.location=q; s.b.hide_render=not on
class Lamp:
    """a light with a stored full power; .on(k) sets it to k times that"""
    def __init__(s,o): s.o=o; s.p=o.data.energy; s.on(0)
    def on(s,k): s.o.data.energy=s.p*max(k,0); s.o.hide_render=k<=.002
S_=lambda k:M[k][0]
EM=dict(thread=emis('thread',(255,196,110),1.1),star=emis('star',(255,196,110),5),glow=emis('glow',(255,120,50),3))
# ================================================ THE BOOK (always there, the same in every shot)
PW=5.95; YF=7.4; Z0,Z1,Z2=.44,1.46,2.58; SW=5.15; YB=-2.35
box('table',-40,40,-20,40,-2,-1.02,[S_('table')]*3); box('wall',-40,40,19,20,-2,40,[S_('table')]*3)
def zp(x):
    u=abs(x)/PW; return .10-.62*math.exp(-abs(x)/.42)+.06*math.sin(math.pi*min(u,1))-.34*max(0,u-.55)**1.6
def leaf(zo,xo,y0,mats,th=.05,x_in=.02):
    for sg in (-1,1):
        n=46; X=[x_in+(xo-x_in)*(i/n)**1.35 for i in range(n+1)]; v=[];f=[]
        for x in X:
            z=zp(x)+zo*(1-.55*math.exp(-x/.5)); v+=[(sg*x,y0,z),(sg*x,YF,z),(sg*x,y0,z-th),(sg*x,YF,z-th)]
        for i in range(n):
            a=4*i;b=a+4; f+=[(a,b,b+1,a+1),(a+2,a+3,b+3,b+2),(a,a+2,b+2,b)]
        a=4*n; f.append((a,a+2,a+3,a+1)); me=bpy.data.meshes.new('leaf'); me.from_pydata(v,[],f)
        for m in mats: me.materials.append(m)
        for p in me.polygons: p.material_index=1 if abs(p.normal.z)<.6 and abs(p.normal.y)>.5 or abs(p.normal.x)>.9 else 0
        me.update(); o=bpy.data.objects.new('leaf',me); col.objects.link(o)
for i in range(9): leaf(-.075*i,PW-random.uniform(0,.05)+.012*i,YB-.01*i-random.uniform(0,.03),[S_('leaf'),M['leaf'][1]],.046)
box('cover',-PW-.22,PW+.22,YB-.24,YF+.6,-1.02,-.86,[S_('cover')]*3)
strip((-PW-.22,YB-.25,-.875),(PW+.22,YB-.25,-.875),.02,S_('gold'))
# printed gold rule on the page
def rule(y,x0,x1,w,mat):
    n=40; cu=bpy.data.curves.new('rule','CURVE'); cu.dimensions='3D'; cu.bevel_depth=w; sp=cu.splines.new('POLY'); sp.points.add(n)
    for i,p in enumerate(sp.points): x=x0+(x1-x0)*i/n; p.co=(x,y,zp(x)+.004,1)
    cu.materials.append(S_(mat)); o=bpy.data.objects.new('rule',cu); col.objects.link(o)
for sg in (-1,1): rule(YB+.30,sg*.75,sg*(PW-.3),.022,'crimson'); rule(YB+.46,sg*.75,sg*(PW-.3),.010,'crimson')
_n0=set(bpy.data.objects)
# ---- upright night page
Fig('sky',.0104,(0,YF,0),.02,.05)
box('backstock',-PW-.1,PW+.1,YF+.5,YF+.6,0,14.4,[S_('cover')]*3)
for x in (-PW,PW):
    for k in range(5): strip((x*(1+.006*k),YF+.02+k*.06,0),(x*(1+.006*k),YF+.02+k*.06,14.2),.02,S_('stock'))
box('starlight',-PW+.1,PW-.1,YF+.3,YF+.32,3,14,[EM['star']]*3)
_night=set(bpy.data.objects)-_n0; _n0=set(bpy.data.objects)
# ---- stage folded out of the page
box('step0',-SW-.2,SW+.2,-1.0,.6,-1,Z0,[S_('stepr'),S_('tread'),M['riser'][0]]); strip((-SW-.2,-1.0,Z0-.012),(SW+.2,-1.0,Z0-.012),.016,S_('gold'))
box('step1',-SW,SW,.55,1.35,.02,Z1,[S_('riser'),S_('tread'),M['riser'][0]])
box('step2',-SW,SW,1.35,4.3,.02,Z2,[S_('riser'),S_('tread'),M['riser'][0]])
Fig('key',.0079,(0,1.335,Z2-.37),.01,.012)
for a,b in (((0,.545,Z0),(0,.545,Z1)),((0,1.342,Z1),(0,1.342,Z2)),((0,1.35,Z2+.004),(0,3.3,Z2+.004)),((0,-1,Z0+.004),(0,.55,Z0+.004)),((0,.55,Z1+.004),(0,1.35,Z1+.004))): strip(a,b,.012,S_('black')); strip((a[0]+.022,a[1]-.002,a[2]),(b[0]+.022,b[1]-.002,b[2]),.006,S_('crimson'))
for y,z in ((.545,Z1),(1.345,Z2)): strip((-SW,y,z-.012),(SW,y,z-.012),.014,S_('stock'))
_stage=set(bpy.data.objects)-_n0
def tab(x,y,z,w,d,mat='stock'):
    """glue tab: folded trapezoid lying on the floor in front of a standing sheet"""
    me=bpy.data.meshes.new('tab'); q=w*.22; t=.022
    v=[(x-w/2,y,z+.03),(x+w/2,y,z+.03),(x+w/2-q,y-d,z+t),(x-w/2+q,y-d,z+t)]; v+=[(a,b,z) for a,b,_ in v]
    me.from_pydata(v,[],[(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]); me.materials.append(S_(mat)); o=bpy.data.objects.new('tab',me); col.objects.link(o); return o
# base light, never changes
area((-7.6,-7.5,17.5),(0,3.5,4.8),1.2,7600,(255,240,218)); area((9.5,-6,8),(0,3,5),4,300,(255,120,90)); area((0,-14,5),(0,0,3),7,250,(255,226,200))
_n0=set(bpy.data.objects); area((0,6.7,1.7),(0,7.6,5.6),11.6,900,(255,70,30),.3); _night|=set(bpy.data.objects)-_n0
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; _bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); _bg.inputs[0].default_value=(.05,.02,.025,1); _bg.inputs[1].default_value=.7
# NIGHT = the upright page (hinge at its foot, y=YF); STAGE = the three steps. Only the last shot moves them.
NIGHT=empty('NIGHT',(0,YF,0)); STAGE=empty('STAGE',(0,0,0))
for _s,_e in ((_night,NIGHT),(_stage,STAGE)):
    for o in _s:
        if o.parent is None: o.parent=_e; o.matrix_parent_inverse=Matrix.Translation(-_e.location)
# ================================================ PROPS shots may use (each returns something you fold, hang or turn)
def stairs(CX=1.95,N=5,w0=3.5):
    """red staircase; returns (list of step empties, top z, top y). fold each step up in turn"""
    rh,rd=.30,.34; L=[]
    for i in range(N):
        w=w0-i*.25; y=3.35+i*rd; xl=max(CX-w,-SW+.15*i); xr=min(CX+w,SW-.15*i); e=empty('stair',(0,y,Z2)); L.append(e)
        for o in (box('stair',xl,xr,y,5.6,Z2-.01,Z2+rh*(i+1),[S_('stepr'),S_('tread'),S_('stepr')]),strip((xl,y-.006,Z2+rh*(i+1)-.02),(xr,y-.006,Z2+rh*(i+1)-.02),.014,S_('gold'))): o.parent=e; o.matrix_parent_inverse=Matrix.Translation(-e.location)
    return L,Z2+rh*N,3.35+(N-1)*rd
def rise(e,k):
    """grow a stair (or any floor block) up out of the floor"""
    show(e,k>.01); e.scale.z=max(k,.01)
def sea(r): return Fig(f'sea{r}',.0108,((-.35,.3,-.2,.4)[r],5.25+r*.42,2.0+r*.60),.035,.03)   # r=0..3 front to back; fold, then rock location.x
def column(x,y,s): 
    e=empty('column',(x,y,Z2)); a=Fig('col',s,(0,0,0),.045,.03,parent=e); b=Fig('entab',.0052 if s>.0065 else .0045,(0,-.02,1000*s),.05,.03,parent=e); return e
def moon(MR=3.35,y=6.95): return Fig('moon',MR/300,(0,y,0),.075,.03)
def sun(r=1.9,y=6.6): return Fig('sun',r/325,(0,y,0),.075,.025)
def cloud(i,s,y): return Fig(f'cloud{i}',s,(0,y,0),.05,.025)
# ================================================ LYRICS (done for you: standing letters on the two front steps)
class Words:
    def __init__(s):
        s.w=[]; D=json.load(open(SH+'words.json')); n=max(q['card'] for q in D)+1; first=[min(q['s'] for q in D if q['card']==c) for c in range(n)]
        for q in D:
            sc_=.0100 if q['row']==0 else .0104; y,z=((.85,Z1),(-.35,Z0))[q['row']]; e=empty('word',(0,y,z+.012)); tb=empty('tabs',(0,y,z+.012)); big=q['h']>=140
            for L in q['letters']:
                le=empty('letter',(L['x']*sc_,0,0),e)
                for k,(m,lay) in (('back',('gold2' if big else 'gold',1)),('face',('goldhi' if big else 'ivory',2))):
                    if not L[k]: continue
                    o=sheet(L[k],m,sc_,.055,'let_'+k); o.parent=le; o.location.y=-lay*.055
                if L['ch'] not in ',.?!()\'': tab((L['x']+L['w']/2)*sc_,-.08,0,L['w']*sc_*.8,.26,'gold2').parent=tb
            nxt=first[q['card']+1] if q['card']+1<n else 99
            s.w.append(dict(e=e,tabs=tb,s=q['s'],end=q['e'],out=min(max(q['e'],nxt-.24),nxt-.12) if nxt<90 else 99,kill=nxt-.05,card=q['card']))
    def pose(s,t):
        for q in s.w:
            a=q['s']-.085; k=spring(t,a,.30)
            if t>q['out']: k=1-in2(t,q['out'],max(q['kill'],q['out']+.05))
            fold(q['e'],k); show(q['tabs'],k>.5)
            if k>.015: q['e'].location.z=(Z0 if q['e'].location.y<0 else Z1)+.012+.10*hit(t,q['s'],.16)*(k>.9)
# ================================================ CAMERA
_c=bpy.data.cameras.new('c'); CAM=bpy.data.objects.new('c',_c); col.objects.link(CAM); sc.camera=CAM; _c.sensor_fit='VERTICAL'; _c.sensor_height=24; _c.lens=24*26/15.6; _c.dof.use_dof=True; _c.dof.aperture_fstop=.40
HOME=dict(x=0.,y=2.,z=6.16,r=26.,el=12.,az=0.,roll=0.,focus=1.2)
def camera(c):
    """x,y,z = point looked at; r = distance; el/az = degrees up / to the right; focus = extra distance to the sharp plane"""
    q={**HOME,**(c or {})}; el,az=math.radians(q['el']),math.radians(q['az']); T=Vector((q['x'],q['y'],q['z'])); r=q['r']
    CAM.location=T+Vector((r*math.sin(az)*math.cos(el),-r*math.cos(az)*math.cos(el),r*math.sin(el))); m=(T-CAM.location).to_track_quat('-Z','Y'); CAM.rotation_euler=(m.to_matrix()@Matrix.Rotation(math.radians(q['roll']),3,'Z')).to_euler(); _c.dof.focus_distance=r+q['focus']
def mix(a,b,k): a={**HOME,**a}; b={**HOME,**b}; return {i:a[i]+(b[i]-a[i])*k for i in a}
def setup(pct,spp):
    rs=sc.render; rs.resolution_x,rs.resolution_y=1080,1350; rs.resolution_percentage=pct; rs.image_settings.file_format='PNG'; rs.image_settings.compression=15; sc.view_settings.view_transform='AgX'
    try: sc.view_settings.look='AgX - Medium High Contrast'
    except TypeError as e: print(e)
    rs.engine='CYCLES'; rs.use_persistent_data=True; p=bpy.context.preferences.addons['cycles'].preferences
    for d in ('OPTIX','CUDA'):
        try: p.compute_device_type=d; p.get_devices(); break
        except TypeError: pass
    for d in p.devices: d.use=d.type!='CPU'
    cy=sc.cycles; cy.device='GPU'; cy.samples=spp; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.02; cy.max_bounces=4; cy.diffuse_bounces=2; cy.glossy_bounces=2; cy.use_denoising=True; cy.caustics_reflective=False; cy.caustics_refractive=False; cy.sample_clamp_indirect=4; cy.denoiser='OPTIX'; cy.denoising_use_gpu=True
