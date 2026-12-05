import bpy, bmesh, struct, json, numpy as np, math, os
from mathutils import Vector, Matrix
info = json.load(open("tnuc_out/info.json")); w = np.array(info["w"]); c = np.array(info["c"]); R = info["R"]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
def load(p, name):
    raw = open(p, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3).astype(float)
    u, inv = np.unique(v, axis=0, return_inverse=True)
    me = bpy.data.meshes.new(name); me.from_pydata(u.tolist(), [], inv.reshape(-1, 3).tolist()); me.validate()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob
def save(ob, p, M=None):
    me = ob.data; me.calc_loop_triangles()
    V = np.array([v.co[:] for v in me.vertices]); F = np.array([t.vertices[:] for t in me.loop_triangles])
    if M is not None: V = V @ M[:3, :3].T + M[:3, 3]
    T = V[F].astype("<f4"); nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["n"], rec["v"] = nrm, T
    with open(p, "wb") as fh:
        fh.write(b"T nucleus complete".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())
    return V
ob = load("tnuc_out/T_Nucleus_complete_world.stl", "nuc")
bpy.context.view_layer.objects.active = ob
md = ob.modifiers.new("d", 'DECIMATE'); md.ratio = 150000 / len(ob.data.polygons)
bpy.ops.object.modifier_apply(modifier="d")
# flat base on the hidden back (opposite the way it slides out): 3 mm cap off -> ~21 mm round base
CUT = 3.0
bm = bmesh.new(); bm.from_mesh(ob.data)
co = Vector((c - w * (R - CUT)).tolist())
r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=Vector((-w).tolist()), clear_outer=True)
edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
bmesh.ops.holes_fill(bm, edges=edges, sides=0)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(ob.data); bm.free()
nm = sum(1 for e in ob.data.edges if False)
bm = bmesh.new(); bm.from_mesh(ob.data)
print("TN non-manifold edges", sum(1 for e in bm.edges if not e.is_manifold), "faces", len(bm.faces), "vol", round(bm.calc_volume(), 0))
bm.free()
os.makedirs("tnuc_out", exist_ok=True)
save(ob, "tnuc_out/T_Nucleus_complete_inplace.stl")
# print orientation: flat base (normal -w) down on the bed
a = Vector((-w).tolist()); q = a.rotation_difference(Vector((0, 0, -1)))
M = np.array(q.to_matrix().to_4x4())
V = save(ob, "tnuc_out/tmp.stl", M)
off = np.array([-(V[:, 0].min() + V[:, 0].max()) / 2, -(V[:, 1].min() + V[:, 1].max()) / 2, -V[:, 2].min()])
M[:3, 3] = off
V = save(ob, "tnuc_out/T_Nucleus_complete_print.stl", M)
os.remove("tnuc_out/tmp.stl")
print("TN print size", (V.max(0) - V.min(0)).round(1))
