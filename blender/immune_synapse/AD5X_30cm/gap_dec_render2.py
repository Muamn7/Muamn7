import bpy, sys, os, math, struct, json, numpy as np
GO = os.environ.get("GOUT", "gap_out"); GB = os.environ.get("GBG", "dbg_out/c_userprint2"); GBC = os.environ.get("GBGCOL", "Pink")
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
HEX = {"Terracotta": "B15533", "Brown": "9D432C", "Core": "FF7A1A", "Pink": "E8AFCF", "Green": "00AE42", "Orange": "FF6A13", "Mandarin": "F99963", "Yellow": "F4EE2A", "Chocolate": "4D3324", "Magenta": "EC008C", "Plum": "950051", "Red": "C12E1F"}
COL = {"T_Lysosome": "Green", "T_Mitochondria": "Orange", "T_Vesicles": "Yellow", "T_Cristae": "Red", "T_Granules": "Red", "T_ER": "Terracotta", "T_Golgi": "Terracotta", "T_Lysosomes_dense": "Plum", "M_Lysosome": "Green", "M_Mitochondria": "Orange", "M_Phagosome": "Mandarin", "M_Vesicles": "Yellow", "M_Phagosome_core": "Chocolate", "M_Vesicles_MVB": "Magenta", "M_Lysosomes_dense": "Plum", "M_Granules": "Red"}
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
def load(p):
    raw = open(p, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3).astype(float)
    u, inv = np.unique(v, axis=0, return_inverse=True)
    me = bpy.data.meshes.new("m"); me.from_pydata(u.tolist(), [], inv.reshape(-1, 3).tolist()); me.validate()
    ob = bpy.data.objects.new(os.path.basename(p), me); sc.collection.objects.link(ob); return ob
def mat(ob, col):
    m = bpy.data.materials.new(col); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin(HEX[col]), 1); b.inputs["Roughness"].default_value = 0.5
    ob.data.materials.append(m)
def save(ob, p):
    me = ob.data; me.calc_loop_triangles()
    V = np.array([v.co[:] for v in me.vertices]); F = np.array([t.vertices[:] for t in me.loop_triangles])
    T = V[F].astype("<f4"); nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["n"], rec["v"] = nrm, T
    with open(p, "wb") as fh:
        fh.write(b"immune synapse gap fill".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())
man = json.load(open(GO + "/manifest.json"))
pcs = []
for p in man["pieces"]:
    ob = load(GO + "/" + p["file"])
    nt = len(ob.data.polygons)
    if nt > 30000:                                       # dense marching-cubes mesh -> lighter, same shape
        bpy.context.view_layer.objects.active = ob
        md = ob.modifiers.new("d", 'DECIMATE'); md.ratio = 30000 / nt
        bpy.ops.object.modifier_apply(modifier="d")
        save(ob, GO + "/" + p["file"])
        print("DEC", p["file"], nt, "->", len(ob.data.polygons))
    mat(ob, COL[p["organelle"]]); pcs.append((p, ob))
for f in sorted(os.listdir(GB)):
    if f.endswith(".stl"):
        mat(load(GB + "/" + f), "Brown" if "Nucleus" in f else GBC)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.85, 0.83, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (0.4, 0.1, -0.3); sun.data.energy = 3.5
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
allv = np.vstack([np.array([v.co[:] for v in o.data.vertices]) for o in sc.objects if o.type == 'MESH'])
tgt = Vector(((allv.min(0) + allv.max(0)) / 2).tolist())
a, e = math.radians(float(os.environ.get("GAZ", 10))), math.radians(float(os.environ.get("GEL", 55)))
cam.location = tgt + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * 380
cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 70
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1200, 933; sc.render.filepath = sys.argv[1]
bpy.context.view_layer.update()
labels = {}
for p, ob in pcs:
    c = world_to_camera_view(sc, cam, Vector(p["centre"]))
    labels.setdefault(p["hole"], None) or None
    labels[p["hole"]] = (c.x * 1200, (1 - c.y) * 933)
json.dump(labels, open(GO + "/labels.json", "w"))
bpy.ops.render.render(write_still=True)
