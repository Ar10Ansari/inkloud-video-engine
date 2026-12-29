"""Two lights that make a night picture look finished.
  air=lamp_air([(3,5,2.2),...]); set_air(air,cam,k)          soft lit air round every lamp: a card that faces the lens and hides behind whatever stands in front. k: .5 is normal, a little more on the beat
  suns=only_on([objects of the character],around=(0,0,0))    two lights from behind that touch only these objects, so a figure stands out from a dark set without lighting the set
EEVEE: lamp_air needs no volume and costs nearly nothing. In Cycles the cards work too; only_on uses light linking, which both engines know."""
import bpy,math
from mathutils import Matrix,Vector
def lamp_air(places,colour=(1,.56,.22),size=1.7):
    m=bpy.data.materials.new('lampair'); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); N=t.nodes.new; L=t.links.new; m.surface_render_method='BLENDED'
    def mth(op,a,b): n=N('ShaderNodeMath'); n.operation=op; n.use_clamp=op=='SUBTRACT'; [L(v,n.inputs[i]) if isinstance(v,bpy.types.NodeSocket) else setattr(n.inputs[i],'default_value',v) for i,v in enumerate((a,b))]; return n.outputs[0]
    c=N('ShaderNodeTexCoord'); d=N('ShaderNodeVectorMath'); d.operation='LENGTH'; L(c.outputs['Object'],d.inputs[0]); s=N('ShaderNodeMapRange'); s.interpolation_type='SMOOTHSTEP'; L(d.outputs['Value'],s.inputs[0]); k=N('ShaderNodeValue'); k.name='k'; k.outputs[0].default_value=.5; g=mth('MULTIPLY',mth('POWER',mth('SUBTRACT',1.,s.outputs[0]),2.6),k.outputs[0])
    e=N('ShaderNodeEmission'); e.inputs[0].default_value=(*colour,1); L(g,e.inputs[1]); a=N('ShaderNodeAddShader'); L(N('ShaderNodeBsdfTransparent').outputs[0],a.inputs[0]); L(e.outputs[0],a.inputs[1]); L(a.outputs[0],N('ShaderNodeOutputMaterial').inputs[0])
    me=bpy.data.meshes.new('air'); me.from_pydata([(-1,0,-1),(1,0,-1),(1,0,1),(-1,0,1)],[],[(0,1,2,3)]); me.materials.append(m); out=[]
    for p in places: o=bpy.data.objects.new('air',me); bpy.context.scene.collection.objects.link(o); o.visible_shadow=False; o['at']=tuple(p); o['size']=size; out.append(o)
    return out
def set_air(air,cam,k=.5):
    for o in air: o.matrix_world=Matrix.Translation(o['at'])@cam.matrix_world.to_quaternion().to_matrix().to_4x4()@Matrix.Rotation(-math.pi/2,4,'X')@Matrix.Scale(o['size'],4)
    if air: next(n for n in air[0].data.materials[0].node_tree.nodes if n.type=='VALUE').outputs[0].default_value=k
def only_on(objects,around=(0,0,0),colours=((1,.48,.19),(1,.38,.58)),power=(3.6,1.4),facing=(0,-1)):
    """facing: the way the camera sees them from, as seen from the figure; the lights stand on the other side, left and right"""
    C=bpy.data.collections.new('cast'); [C.objects.link(o) for o in objects]; out=[]; f=Vector((*facing,0)).normalized(); s=Vector((-f.y,f.x,0))
    for i,(c,p) in enumerate(zip(colours,power)):
        d=bpy.data.lights.new('cast','SUN'); d.energy,d.color,d.angle,d.use_shadow=p,c,.05,False; o=bpy.data.objects.new('cast',d); bpy.context.scene.collection.objects.link(o); o.light_linking.receiver_collection=C; q=Vector(around)-f*8+s*(5 if i else -5)+Vector((0,0,5)); o.location=q; o.rotation_euler=(Vector(around)-q).to_track_quat('-Z','Y').to_euler(); out.append(o)
    return out
