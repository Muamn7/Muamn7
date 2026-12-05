import bpy, sys, struct, json, math, numpy as np
from mathutils import Vector
info = json.load(open("tnuc_out/info.json")); w = np.array(info["w"]); c = np.array(info["c"])
SEP = "sep_out/E1_T_Cell_Core"
man = json.load(open(SEP + "/manifest.json"))
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def lin(h):
    cc = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in cc]
def add(p, hexc, M=None):
    raw = open(p, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3)
    me = bpy.data.meshes.new("m"); me.from_pydata(v.tolist(), [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(n)]); me.validate()
    ob = bpy.data.objects.new("o", me); sc.collection.objects.link(ob)
    m = bpy.data.materials.new("c"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin(hexc), 1); b.inputs["Roughness"].default_value = 0.5
    me.materials.append(m); return ob
mode, out = sys.argv[1], sys.argv[2]
if mode in ("core", "empty"):
    for f in man["cytoplasm"]:
        if not f.startswith("fill_T_Nucleus"):
            add(SEP + "/" + f, "FF7A1A")
    if mode == "core":
        add("tnuc_out/T_Nucleus_complete_inplace.stl", "9D432C")
    tgt = Vector(c.tolist()) + Vector((0, 0, -5)); dist = 230
    d = w + np.array([0, 0, 0.45]); d /= np.linalg.norm(d)
    camloc = tgt + Vector((d * dist).tolist())
else:
    add("tnuc_out/T_Nucleus_complete_print.stl", "9D432C")
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -0.05))
    bm = bpy.data.materials.new("bed"); bm.use_nodes = True; bm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.3, 0.3, 0.32, 1)
    bpy.context.object.data.materials.append(bm)
    tgt = Vector((0, 0, 16)); camloc = tgt + Vector((60, -110, 70))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.85, 0.83, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (0.5, 0.2, 0.7); sun.data.energy = 3.5
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = camloc; cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 60
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 800, 700; sc.render.filepath = out
bpy.ops.render.render(write_still=True)
