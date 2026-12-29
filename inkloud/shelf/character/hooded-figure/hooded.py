"""A hooded figure: pleated robe, hood, and a black hollow where a face would be, with a thin cold light round its edge. 3.7 units tall, feet on z=0, facing -y.
  o=hooded()                 one parent object with two meshes; copy it with again(o,place,turn), which shares the meshes
It has no arms and no joints: let it stand, turn, sway a degree or two, slide or sink. It is dark on purpose; it shows as an outline against something lighter."""
import bpy,math,numpy as np
SHAPE=[(.66,0),(.55,.8),(.47,1.6),(.49,2.1),(.52,2.4),(.48,2.6),(.41,2.76),(.37,2.92),(.36,3.1),(.33,3.3),(.25,3.48),(.13,3.6),(.01,3.66)]
def _paint(name,col,edge=None,k=.16):
    m=bpy.data.materials.new(name); m.use_nodes=True; t=m.node_tree; b=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=.9
    if edge: w=t.nodes.new('ShaderNodeLayerWeight'); w.inputs[0].default_value=.25; q=t.nodes.new('ShaderNodeMath'); q.operation='MULTIPLY'; q.inputs[1].default_value=k; t.links.new(w.outputs['Facing'],q.inputs[0]); t.links.new(q.outputs[0],b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value=(*edge,1)
    return m
def _add(name,v,f,m,parent,smooth):
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.materials.append(m); me.polygons.foreach_set('use_smooth',[smooth]*len(f)); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); o.parent=parent; return o
def hooded(robe=(.022,.022,.028),edge=(.35,.5,1.),k=22):
    v=[]
    for r,z in SHAPE:
        for j in range(k): q=2*math.pi*j/k; fold=1+.07*math.sin(7*q)*max(0,1-z/2.6); v.append((r*fold*math.cos(q)*(1.3 if 2<z<2.7 else 1.08 if z<2.8 else .95),r*fold*math.sin(q)*.85-(.10 if z>2.8 else 0),z))
    e=bpy.data.objects.new('hooded',None); bpy.context.scene.collection.objects.link(e); _add('robe',v,[(i*k+j,i*k+(j+1)%k,(i+1)*k+(j+1)%k,(i+1)*k+j) for i in range(len(SHAPE)-1) for j in range(k)],_paint('robe',robe,edge),e,True)
    _add('hollow',[(.20*math.cos(b),-.425+.02*math.sin(b),3.08+.29*math.sin(b)) for b in np.linspace(0,2*math.pi,18,False)],[tuple(range(18))],_paint('hollow',(0,0,0)),e,False); return e
def again(o,place,turn=0.):
    e=bpy.data.objects.new('hooded',None); bpy.context.scene.collection.objects.link(e); e.location=place; e.rotation_euler.z=turn
    for c in o.children: q=bpy.data.objects.new(c.name,c.data); bpy.context.scene.collection.objects.link(q); q.parent=e
    return e
