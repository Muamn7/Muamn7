"""Cell core -> separately printed pieces in the ORIGINAL colours (one per organelle island) + the cytoplasm alone.
Each piece = the part of the organelle in the cut-away (what you see). Thin flat pieces get a 2.5 mm plug that drops
into a matching recess in the cytoplasm (strength + they find their place); the rest of every socket is filled.
Usage: blender python, env PLATE=<print_files plate>, writes sep_out/<PLATE>/*.stl + manifest.json"""
import bpy, sys, os, struct, json, numpy as np, bmesh
from mathutils import Vector, Matrix
src = open("assembly_ad5x.py").read()
head = src[:src.index("# ------------------------------------------------------------------ 1. clean scene")]
sys.argv = ["x", "--", "--out", "dbg_out", "--norender"]
g = {"__name__": "sep"}
exec(head, g)
ts = open("t_split.py").read()
exec(ts[ts.index("def vol_of"):ts.index("# The Golgi sat")], g)
obj_from_bm, kill, dup, sboolean, vol_of = (g[k] for k in ("obj_from_bm", "kill", "dup", "sboolean", "vol_of"))
asrc = open("assembly_ad5x.py").read()
exec(asrc[asrc.index("def write_stl"):asrc.index("report = [")], g)
write_stl = g["write_stl"]
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

PLATE = os.environ["PLATE"]
OUTD = os.path.join("sep_out", PLATE)
os.makedirs(OUTD, exist_ok=True)
for f in os.listdir(OUTD):
    os.remove(os.path.join(OUTD, f))
PLUG = 2.5
PL = {"E1_T_Cell_Core": [((0.645, -0.764, 0.001), -5.47), ((-0.644, -0.765, 0.003), -4.99), ((0.0, -0.019, 1.0), 202.02)],
      "C_Macrophage_Core": [((0, 0, 1), 78.7), ((-0.301, -0.954, 0), -8.18), ((0.639, -0.769, 0), -20.58),
                            ((-0.922, 0.387, 0), -73.38)]}[PLATE]
PL = [(np.array(n, float) / np.linalg.norm(n), float(d)) for n, d in PL]
PAIRS = (("Mitochondria", "Cristae"), ("Nucleus", "Nucleolus"), ("Phagosome", "Phagosome_core"))


def load(path, name):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[80:84])[0]
    rec = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    v, inv = np.unique(rec["v"].reshape(-1, 3).astype(float), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    bm = bmesh.new()
    bv = [bm.verts.new(p) for p in v]
    for a, b, c in f:
        if a != b and b != c and a != c:
            try:
                bm.faces.new((bv[a], bv[b], bv[c]))
            except ValueError:
                pass
    return obj_from_bm(name, bm)


def arrays(o):
    me = o.data
    npo = len(me.polygons)
    fn = np.empty(npo * 3); me.polygons.foreach_get("normal", fn)
    fc = np.empty(npo * 3); me.polygons.foreach_get("center", fc)
    fa = np.empty(npo); me.polygons.foreach_get("area", fa)
    return fn.reshape(-1, 3), fc.reshape(-1, 3), fa


def islands(o):
    """-> list of new objects, one per connected piece"""
    me = o.data
    nv = len(me.vertices)
    if nv == 0:
        return []
    ed = np.empty(len(me.edges) * 2, np.int64); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
    nc, lab = connected_components(coo_matrix((np.ones(len(ed)), (ed[:, 0], ed[:, 1])), shape=(nv, nv)), directed=False)
    out = []
    for k in range(nc):
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in range(nv) if lab[i] != k], context='VERTS')
        out.append(obj_from_bm(o.name + "_%d" % k, bm))
    return out


d = "ad5x_v4/print_files/" + PLATE
parts = {}
for fn_ in sorted(os.listdir(d)):
    n = fn_.split("__")[1][:-4]
    parts[n] = load(os.path.join(d, fn_), n)
    if not n.endswith("Cytoplasm"):
        if g["heal"](parts[n]) > 100 and vol_of(parts[n]) < 5000:   # badly self-touching small part: clean voxel remesh
            m = parts[n].modifiers.new("r", 'REMESH')
            m.mode, m.voxel_size = 'VOXEL', 0.08
            g["apply_mods"](parts[n])
            print("SEP remeshed", n, round(vol_of(parts[n]), 1))
CY = [n for n in parts if n.endswith("Cytoplasm")][0]
allv = np.vstack([np.array([v.co[:] for v in o.data.vertices]) for o in parts.values()])
lo, hi = allv.min(0) - 5, allv.max(0) + 5
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((lo + hi) / 2)) @ Matrix.Diagonal((*(hi - lo), 1)))
for n, dd in PL:                                          # cut-away region R = all half-spaces n.x >= d
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(n * dd),
                               plane_no=Vector(-n), clear_outer=True)
    bmesh.ops.contextual_create(bm, geom=[e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
RC = obj_from_bm("Rcut", bm)

pieces = []                                               # dicts: name, organelle, obj, plane, thin
specks = []
plugs = []
for on in sorted(parts):
    if on == CY:
        continue
    O = parts[on]
    vis = dup(O, on + "_vis")
    if not sboolean(vis, RC, 'INTERSECT', "visible part") or len(vis.data.polygons) == 0:
        kill(vis)
        continue
    for isl in islands(vis):
        v_ = vol_of(isl)
        V = np.array([v.co[:] for v in isl.data.vertices])
        ext = np.sort(np.sqrt(np.maximum(np.linalg.eigvalsh(np.cov((V - V.mean(0)).T)), 0)) * 3.4)  # ~ extents
        if np.linalg.norm(V.max(0) - V.min(0)) < 2.0 or ext[1] < 1.2:   # a speck or sliver: printed with the cytoplasm
            isl.name = "fill_speck_" + on
            specks.append(isl)
            continue
        fn, fc, fa = arrays(isl)
        best = (0.0, None)
        for pi, (n, dd) in enumerate(PL):
            sel = (fn @ n < -0.99) & (np.abs(fc @ n - dd) < 0.02)
            if fa[sel].sum() > best[0]:
                best = (fa[sel].sum(), pi, sel)
        rec = {"organelle": on, "obj": isl, "vol": v_, "plane": best[1], "contact": best[0], "thin": False}
        if best[1] is not None:
            n, dd = PL[best[1]]
            h = float((V @ n - dd).max())
            rec["height"] = h
            if h < 1.5:                                   # a flat slab on the cut face: give it a plug
                rec["thin"] = True
                pb = bmesh.new()
                vm = {}
                me = isl.data
                for fi in np.nonzero(best[2])[0]:
                    pol = me.polygons[fi]
                    vs = []
                    for vi in pol.vertices:
                        if vi not in vm:
                            vm[vi] = pb.verts.new(Vector(me.vertices[vi].co) + Vector(n * 0.05))
                        vs.append(vm[vi])
                    try:
                        pb.faces.new(vs)
                    except ValueError:
                        pass
                ex = bmesh.ops.extrude_face_region(pb, geom=pb.faces[:])
                bmesh.ops.translate(pb, verts=[e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)],
                                    vec=Vector(-n * (PLUG + 0.05)))
                bmesh.ops.recalc_face_normals(pb, faces=pb.faces)
                prism = obj_from_bm("prism", pb)
                plug = dup(O, on + "_plug")
                bare = isl.data.copy()
                if sboolean(plug, prism, 'INTERSECT', "plug") and len(plug.data.polygons) and vol_of(plug) > 0.05 \
                        and sboolean(isl, plug, 'UNION', "piece + plug"):
                    prism.name = on + "_prism"
                    plugs.append(prism)
                    rec["bare"], rec["prism"] = bare, prism
                else:
                    rec["thin"] = False
                    kill(prism)
                kill(plug)
        pieces.append(rec)
    kill(vis)

# groups: an organelle and what sits in it (mitochondrion + cristae, nucleus + nucleolus ...) print as one object
grp = list(range(len(pieces)))
def root(i):
    while grp[i] != i:
        i = grp[i]
    return i
bbs = []
for p in pieces:
    V = np.array([v.co[:] for v in p["obj"].data.vertices])
    bbs.append((V.min(0) - 0.3, V.max(0) + 0.3))
for i, a in enumerate(pieces):
    for j, b in enumerate(pieces):
        if i < j and any(a["organelle"].endswith(x) and b["organelle"].endswith(y) or b["organelle"].endswith(x) and a["organelle"].endswith(y)
                         for x, y in PAIRS) and (bbs[i][0] <= bbs[j][1]).all() and (bbs[j][0] <= bbs[i][1]).all():
            grp[root(j)] = root(i)

# cytoplasm alone: its sockets are filled by "filler" parts of the same colour (the hidden part of every organelle minus
# the plugs); the slicer merges the parts of one object, so the big cytoplasm mesh needs no boolean
plug_of = {}
for pl_ in plugs:
    plug_of.setdefault(pl_.name.rsplit("_prism", 1)[0], []).append(pl_)
fills = []
for on in sorted(parts):
    if on == CY:
        continue
    f_ = dup(parts[on], "fill_" + on)
    ok = sboolean(f_, RC, 'DIFFERENCE', "filler " + on)
    for pl_ in plug_of.get(on, []):
        if not sboolean(f_, pl_, 'DIFFERENCE', "filler recess " + on):
            for p in pieces:                              # no recess -> that piece loses its plug
                if p.get("prism") is pl_:
                    p["obj"].data, p["thin"] = p["bare"], False
                    print("SEP   plug removed again from a piece of", on)
    if len(f_.data.polygons) and vol_of(f_) > 0.05:
        fills.append(f_)
    print("SEP filler %-22s %8.1f mm3 %s" % (on, vol_of(f_), "" if ok else "(boolean failed)"))
fills += specks
cyt = parts[CY]
man = {"plate": PLATE, "cytoplasm": [CY + ".stl"] + [f_.name + ".stl" for f_ in fills], "pieces": []}
write_stl(cyt, os.path.join(OUTD, CY + ".stl"))
for f_ in fills:
    write_stl(f_, os.path.join(OUTD, f_.name + ".stl"))
cnt = {}
for i, p in enumerate(pieces):
    k = cnt[p["organelle"]] = cnt.get(p["organelle"], 0) + 1
    fn_ = "%s_%02d.stl" % (p["organelle"], k)
    write_stl(p["obj"], os.path.join(OUTD, fn_))
    n = PL[p["plane"]][0].tolist() if p["plane"] is not None else None
    man["pieces"].append({"file": fn_, "organelle": p["organelle"], "group": root(i), "normal": n, "thin": p["thin"],
                          "vol": round(vol_of(p["obj"]), 2), "height": round(p.get("height", -1), 2)})
    print("SEP %-26s grp %2d plane %s thin %d vol %8.1f h %.1f" % (fn_, root(i), p["plane"], p["thin"], vol_of(p["obj"]), p.get("height", -1)))
json.dump(man, open(os.path.join(OUTD, "manifest.json"), "w"), indent=1)
