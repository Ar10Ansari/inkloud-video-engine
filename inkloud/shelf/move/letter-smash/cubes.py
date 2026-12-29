"""A cloud of N loose cubes, moved every frame with numpy. One object, one mesh.   c=Cubes('petals',420); c.set(pos (N,3), size (N,) or (N,3), colour (N,3) linear, glow (N,), spin (N,) radians)"""
import bpy,numpy as np
BOX=np.array([[(1,-1,-1),(1,1,-1),(1,1,1),(1,-1,1)],[(-1,1,-1),(-1,-1,-1),(-1,-1,1),(-1,1,1)],[(1,1,-1),(-1,1,-1),(-1,1,1),(1,1,1)],[(-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1)],[(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)],[(-1,1,-1),(1,1,-1),(1,-1,-1),(-1,-1,-1)]],float)/2
def lin(h): c=np.array([int(h[i:i+2],16) for i in (0,2,4)])/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def paint(rough=.8):
    """a material that takes its colour ('col') and glow ('em') from the faces"""
    m=bpy.data.materials.new('cubes'); m.use_nodes=True; n=m.node_tree; b=next(q for q in n.nodes if q.type=='BSDF_PRINCIPLED'); b.inputs['Roughness'].default_value=rough
    for name,out,ins in (('col','Vector',('Base Color','Emission Color')),('em','Fac',('Emission Strength',))):
        a=n.nodes.new('ShaderNodeAttribute'); a.attribute_name=name; [n.links.new(a.outputs[out],b.inputs[i]) for i in ins]
    return m
class Cubes:
    def __init__(s,name,n,material=None,shadow=False):
        me=bpy.data.meshes.new(name); me.vertices.add(n*24); me.loops.add(n*24); me.loops.foreach_set('vertex_index',np.arange(n*24,dtype=np.int32)); me.polygons.add(n*6); me.polygons.foreach_set('loop_start',np.arange(0,n*24,4,dtype=np.int32)); me.update(calc_edges=True)
        me.attributes.new('col','FLOAT_VECTOR','FACE'); me.attributes.new('em','FLOAT','FACE'); me.materials.append(material or paint()); s.n=n; s.o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(s.o); s.o.visible_shadow=shadow
        a=np.random.default_rng(11).normal(size=(n,3)); s.ax=a/np.linalg.norm(a,axis=1)[:,None]
    def set(s,pos,size,col=(1,1,1),em=0.,spin=None):
        z=np.asarray(size,float); z=np.broadcast_to(z[:,None] if z.ndim==1 else z,(s.n,3)); c=BOX[None]*z[:,None,None,:]
        if spin is not None: k=s.ax[:,None,None]; a=np.broadcast_to(spin,s.n)[:,None,None,None]; k_=np.broadcast_to(k,c.shape); c=c*np.cos(a)+np.cross(k_,c)*np.sin(a)+k_*(c*k_).sum(-1,keepdims=True)*(1-np.cos(a))
        d=s.o.data; d.vertices.foreach_set('co',(np.asarray(pos,float)[:,None,None]+c).astype(np.float32).ravel()); d.attributes['col'].data.foreach_set('vector',np.repeat(np.broadcast_to(col,(s.n,3)),6,0).astype(np.float32).ravel()); d.attributes['em'].data.foreach_set('value',np.repeat(np.broadcast_to(em,s.n),6).astype(np.float32)); d.update()
