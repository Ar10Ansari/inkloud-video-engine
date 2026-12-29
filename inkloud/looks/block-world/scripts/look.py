"""Look upgrades for the block-world engine. Loaded by film.py; each part has a switch.
LOOK=gi,relief,rim,halo,focus,rays,wind,face,spring   (default: all; LOOK=none gives the first engine's look)"""
import json, os, time
import numpy as np
import bpy
from bpy_extras.object_utils import world_to_camera_view
from voxel import *
import voxel as vx
ON = set((os.environ.get("LOOK") or "gi,relief,rim,halo,focus,rays,wind,face,spring").split(","))
FAR = 118.  # depth pass: 0 at the lens, 1 at this distance; clouds and sky are beyond it, planets are told apart by shape

def relief():
    """painted pixels get tilted faces and their own shine, one flat value per pixel, so the pixel size never changes"""
    im = np.zeros((128, 128, 4), np.float32); im[:] = (.5, .5, 1, .9)
    ROUGH = dict(win=.16, lamp=.3, water=.08, path=.88, cobble=.62, stone=.72, plank=.66, dplank=.6, log=.75, clog=.7, snow=.55, hay=.9)
    AMT = dict(cobble=2.6, plank=1.8, dplank=2.2, log=2.0, clog=2.0, path=1.6, dirt=1.4, stone=1.5, win=1.2, hay=1.6)
    for i, k in enumerate(NAMES):
        h = TILES[k].mean(-1)[::-1]; r, c = divmod(i, 8); a = AMT.get(k, 1.); gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * a, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * a
        n = np.stack([-gx, -gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); q = im[r * 16:r * 16 + 16, c * 16:c * 16 + 16]; q[..., :3] = n * .5 + .5; q[..., 3] = ROUGH.get(k, .9)
        if k == "win": q[..., 3] = np.where(h > h.mean(), .14, .7)
    I = bpy.data.images.new("relief", 128, 128, alpha=True, float_buffer=True); I.colorspace_settings.name = "Non-Color"; I.alpha_mode = "CHANNEL_PACKED"; I.pixels.foreach_set(im.ravel()); I.pack()
    nt = BLOCK.node_tree; tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = I; tx.interpolation = "Closest"; nm = nt.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "UVMap"; nm.inputs["Strength"].default_value = 1.
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); nt.links.new(tx.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"]); nt.links.new(tx.outputs[1], p.inputs["Roughness"]); p.inputs["Specular IOR Level"].default_value = .45

def probe(name, centre, half, res):
    bpy.ops.object.lightprobe_add(type="VOLUME", location=centre); o = bpy.context.object; o.name = name; o.scale = half; d = o.data
    d.resolution_x, d.resolution_y, d.resolution_z = res; d.surfel_density = 6; d.bake_samples = 512; d.capture_distance = 30; d.capture_emission = True; d.capture_indirect = True; d.capture_world = False; d.influence_distance = .4; d.clamp_indirect = 6; d.intensity = float(os.environ.get("GI", 1.6)); return o
def bake(o, hide, fog):
    """store the light bouncing round one set. Fog goes far away first, or its colour would be baked in as light"""
    t = time.time(); keep = [(h, h.hide_render) for h in hide]; f = fog.default_value
    for h in hide: h.hide_render = True
    fog.default_value = 1e7; bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = o; o.select_set(True)
    r = bpy.ops.object.lightprobe_cache_bake(subset="ACTIVE"); fog.default_value = f
    for h, v in keep: h.hide_render = v
    print("BAKE", o.name, r, round(time.time() - t, 1), "s", flush=True)

def halos(posts, off, k=.5):
    """soft lit air round each lantern: a card facing the lens, hidden behind whatever stands in front"""
    m, n = mat("lampair"); d = n.vec("LENGTH", n.n.new("ShaderNodeTexCoord").outputs["Object"]); g = n.math("POWER", n.math("SUBTRACT", 1, n.smooth(d, 0., 1.)), 2.6); K = n.value(k)
    a = n.n.new("ShaderNodeAddShader"); n.l.new(n.n.new("ShaderNodeBsdfTransparent").outputs[0], a.inputs[0]); n.l.new(n.emit((1, .56, .22), n.math("MULTIPLY", g, K)), a.inputs[1]); n.out(a.outputs[0]); m.surface_render_method = "BLENDED"; L = []
    for x, y, z in posts:
        o = quads("air", np.array([[(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)]]), m); o.visible_shadow = False; o["at"] = tuple(V((x, y, z + 2.15)) + V(off)); L.append(o)
    return L, K

def rim_light(figs, extra=()):
    """a light that only touches the characters, from behind"""
    C = bpy.data.collections.new("cast")
    for f in figs:
        for o in f.o.values(): C.objects.link(o)
    for o in extra: C.objects.link(o)
    out = []
    for e, col, ang in ((4.2, "ffb87a", .05), (2.4, "ffa6c8", .05)):
        d = bpy.data.lights.new("cast", "SUN"); d.energy, d.color, d.angle, d.use_shadow = e, lin(col), ang, False; o = bpy.data.objects.new("cast", d); scene.collection.objects.link(o); o.light_linking.receiver_collection = C; out.append(o)
    return out

def passes(r):
    """half-float frames with the depth in the alpha channel: highlights stay unclipped and grade.py knows what is far"""
    w = scene.world.mist_settings; w.start, w.depth, w.falloff = 0, FAR, "LINEAR"; bpy.context.view_layer.use_pass_mist = True
    g = bpy.data.node_groups.new("passes", "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    a, s, o = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeSetAlpha"), g.nodes.new("NodeGroupOutput"); s.inputs["Type"].default_value = "Replace Alpha"
    g.links.new(a.outputs["Image"], s.inputs["Image"]); g.links.new(a.outputs["Mist"], s.inputs["Alpha"]); g.links.new(s.outputs[0], o.inputs[0]); scene.compositing_node_group = g; r.use_compositing = True
    i = r.image_settings; i.file_format, i.color_mode, i.color_depth, i.exr_codec = "OPEN_EXR", "RGBA", "16", "ZIP"

def meta(path, t, cam, light, focus, blur, rays, R=0.):
    q = world_to_camera_view(scene, cam, light); json.dump(dict(t=t, light=[q.x, 1 - q.y], focus=focus, blur=blur, rays=rays, far=FAR, size=[scene.render.resolution_x * scene.render.resolution_percentage // 100, scene.render.resolution_y * scene.render.resolution_percentage // 100], R=R, ball=list(cam.matrix_world.inverted() @ light), view=[list(v) for v in cam.data.view_frame(scene=scene)]), open(path, "w"))

class Spring:
    """a hanging or trailing part: follows its target late and overshoots. Worked out from the first frame, so every render agrees"""
    def __init__(s, target, dur, half=.09, bounce=.35, hz=240):
        n = int(dur * hz) + hz; x = np.array(target(0.), float); v = np.zeros_like(x); s.hz, s.x = hz, []; w = .69 / half; z = 1 - bounce * .8; dt = 1 / hz
        for i in range(n): v += (w * w * (np.array(target(i * dt), float) - x) - 2 * z * w * v) * dt; x = x + v * dt; s.x.append(x.copy())
    def __call__(s, t): return s.x[max(0, min(len(s.x) - 1, int(t * s.hz)))]

class Wind:
    """plants lean as rigid pixels: every little box shifts, none is stretched much"""
    def __init__(s, o, k=.09): s.o = o; n = len(o.data.vertices); P = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", P); s.P = P.reshape(-1, 3); s.k = k
    def set(s, t, gust=1.):
        c = np.floor(s.P[:, :2] * 1.5) ; a = np.sin(t * 2.1 + s.P[:, 0] * .55 + s.P[:, 1] * .35) + .45 * np.sin(t * 4.3 + c[:, 0] * 1.7 + c[:, 1] * 2.3); h = np.maximum(0, s.P[:, 2]) ; P = s.P.copy(); P[:, 0] += a * h * s.k * 2.2 * gust; P[:, 1] += a * h * s.k * .9 * gust
        s.o.data.vertices.foreach_set("co", P.ravel()); s.o.data.update()

# ---- singing pixel faces: mouth rows laid over any expression; m = lip, M = open mouth
MOUTH = dict(shut=("ssssssss", "sssmmsss"), small=("ssssssss", "sssMMsss"), open=("ssMMMMss", "ssMttMss"), wide=("ssssssss", "ssMMMMss"), round=("sssMMsss", "sssMMsss"))
