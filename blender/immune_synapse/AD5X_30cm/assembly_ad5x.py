# -*- coding: utf-8 -*-
"""
Prepare the immune-synapse model for a Flashforge AD5X (220 x 220 x 220 mm, 4 colours per print):
  * scale to 30 cm height, split into numbered parts that fit the bed and need <= 4 colours each
  * dowel pins, rod couplers, every part numbered
  * per-plate STL files (one STL per colour body, assembled coordinates -> load as one multi-part object)
  * exploded overview + step-by-step assembly images (numbers + arrows)
Run on the full-size model built with --clr 0.30 (after scaling the clearance becomes 0.25 mm).
  blender -b full_clr30.blend -P assembly_ad5x.py -- --out <dir> [--samples 48] [--norender]
"""
import bpy, bmesh, math, os, sys, struct
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[argv.index("--out") + 1] if "--out" in argv else "ad5x_out"
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 48
RENDER = "--norender" not in argv
os.makedirs(OUT, exist_ok=True)
H_FULL, H_TARGET = 354.5, 300.0
SC = H_TARGET / H_FULL
BED = 220.0
sc = bpy.context.scene
SOLVERS = [e.identifier for e in bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items]
SOLVER = 'MANIFOLD' if 'MANIFOLD' in SOLVERS else 'EXACT'


def log(*a):
    print("[ad5x]", *a, flush=True)


def dg():
    return bpy.context.evaluated_depsgraph_get()


def apply_mods(ob):
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg()))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def boolean(ob, cutter, op='DIFFERENCE'):
    m = ob.modifiers.new("b", 'BOOLEAN')
    m.operation, m.object, m.solver = op, cutter, SOLVER
    apply_mods(ob)


TMP = bpy.data.collections.new("tmp_ad5x")
sc.collection.children.link(TMP)


def obj_from_bm(name, bm, coll=TMP):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def box(name, lo, hi):
    bm = bmesh.new()
    lo, hi = Vector(lo), Vector(hi)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((*(hi - lo), 1)))
    return obj_from_bm(name, bm)


def cyl_bm(bm, a, b, r, seg=32, r2=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    M = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                          depth=d.length, matrix=M)


def kill(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)


def dup(ob, name):
    o = bpy.data.objects.new(name, ob.data.copy())
    for c in ob.users_collection:
        c.objects.link(o)
        break
    return o


# ------------------------------------------------------------------ 1. clean scene, scale to 30 cm
for ob in list(sc.objects):
    if ob.users_collection and ob.users_collection[0].name == "99_Render_Scene" and ob.type == 'MESH':
        kill(ob)
MODEL = [o for o in sc.objects if o.type == 'MESH' and o.users_collection[0].name[:2] in ("01", "02", "03", "04", "05", "06", "07")]
for o in MODEL:
    o.data.transform(Matrix.Scale(SC, 4))
    o.data.update()
log("scaled %d objects by %.4f" % (len(MODEL), SC))
OBJ = {o.name: o for o in MODEL}

# ------------------------------------------------------------------ 2. macrophage in two halves (+ dowel pins)
SPLIT_X = -58.0 * SC
macro_names = [n for n in OBJ if n.startswith(("Macrophage_", "M_"))]
halves = {"L": [], "R": []}
for n in macro_names:
    src = OBJ[n]
    for side, (lo, hi) in (("L", (-999, SPLIT_X)), ("R", (SPLIT_X, 999))):
        h = dup(src, n + "_" + side)
        cut = box("half", (lo, -999, -999), (hi, 999, 999))
        boolean(h, cut, 'INTERSECT')
        kill(cut)
        if len(h.data.polygons) < 8:
            kill(h)
            continue
        halves[side].append(h)
    kill(src)
    del OBJ[n]
for side in halves:
    for h in halves[side]:
        OBJ[h.name] = h
# dowels across the split, inside solid cytoplasm behind the cut
core_full = [OBJ[n] for n in OBJ if n.startswith("Macrophage_Cytoplasm")]
trees = [BVHTree.FromObject(o, dg()) for o in core_full]


def solid(p):
    for t in trees:
        loc, nrm, i, dist = t.find_nearest(p)
        if loc is not None and (p - loc).dot(nrm) < 0 and dist > 3.2:
            return True
    return False


pins_M = []
cands = []
for y in range(-20, 70, 4):
    for z in range(48, 140, 4):
        c = Vector((SPLIT_X, y, z))
        if all(solid(c + Vector((dx, 0, 0))) for dx in (-11, -6, 6, 11)):
            cands.append(c)
if cands:                                                 # two pins as far apart as possible
    best = max(((a, b) for a in cands for b in cands), key=lambda ab: (ab[0] - ab[1]).length)
    pins_M = list(best)
log("macrophage dowels at", [tuple(round(v, 1) for v in p) for p in pins_M])
PIN_R, PIN_HOLE_R = 2.5, 2.75
bm = bmesh.new()
for c in pins_M:
    cyl_bm(bm, c - Vector((12.5, 0, 0)), c + Vector((12.5, 0, 0)), PIN_HOLE_R, 32)
holes = obj_from_bm("pinholes", bm)
for n in list(OBJ):
    if n.startswith(("Macrophage_Body", "Macrophage_Cytoplasm")):
        boolean(OBJ[n], holes)
bm = bmesh.new()
for c in pins_M:
    cyl_bm(bm, c - Vector((11.5, 0, 0)), c + Vector((11.5, 0, 0)), PIN_R, 32)
OBJ["Macro_Dowel_Pins"] = obj_from_bm("Macro_Dowel_Pins", bm, bpy.data.collections["02_Macrophage"])
# base dowel pins (holes already in the base: r 3.15 full size)
bm = bmesh.new()
for y in (-45, 60):
    cyl_bm(bm, (-15.5 * SC, y * SC, 16 * SC), (15.5 * SC, y * SC, 16 * SC), 3.15 * SC - 0.2, 32)
OBJ["Base_Dowel_Pins"] = obj_from_bm("Base_Dowel_Pins", bm, bpy.data.collections["01_Base"])

# ------------------------------------------------------------------ 3. rods split in two + gold couplers
ROD_R = 3.0 * SC
Z_SPLIT = 120.0
for side in ("Left", "Right"):
    r = OBJ.pop("Rod_" + side)
    for part, (lo, hi) in (("Lower", (-1, Z_SPLIT)), ("Upper", (Z_SPLIT, 999))):
        h = dup(r, "Rod_%s_%s" % (side, part))
        cut = box("rc", (-999, -999, lo), (999, 999, hi))
        boolean(h, cut, 'INTERSECT')
        kill(cut)
        OBJ[h.name] = h
    xy = Vector((sum(v.co.x for v in r.data.vertices if v.co.z < 60) / max(1, sum(1 for v in r.data.vertices if v.co.z < 60)),
                 sum(v.co.y for v in r.data.vertices if v.co.z < 60) / max(1, sum(1 for v in r.data.vertices if v.co.z < 60)), 0))
    bm = bmesh.new()
    cyl_bm(bm, (xy.x, xy.y, Z_SPLIT - 9), (xy.x, xy.y, Z_SPLIT + 9), ROD_R + 2.2, 40)
    cp = obj_from_bm("Rod_Coupler_" + side, bm, bpy.data.collections["05_Rods_Posts"])
    bm = bmesh.new()
    cyl_bm(bm, (xy.x, xy.y, Z_SPLIT - 12), (xy.x, xy.y, Z_SPLIT + 12), ROD_R + 0.25, 40)
    hc = obj_from_bm("cph", bm)
    boolean(cp, hc)
    OBJ[cp.name] = cp
    kill(r)

# ------------------------------------------------------------------ 4. gold collars -> separate rings
col = OBJ.pop("Gold_Collars")
bm = bmesh.new()
bm.from_mesh(col.data)
bm.verts.ensure_lookup_table()
seen, islands = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    stack, isl = [v], []
    seen.add(v.index)
    while stack:
        a = stack.pop()
        isl.append(a.index)
        for e in a.link_edges:
            b = e.other_vert(a)
            if b.index not in seen:
                seen.add(b.index)
                stack.append(b)
    islands.append(set(isl))
for k, isl in enumerate(islands):
    b2 = bm.copy()
    b2.verts.ensure_lookup_table()
    bmesh.ops.delete(b2, geom=[b2.verts[i] for i in range(len(b2.verts)) if i not in isl], context='VERTS')
    c = sum((v.co for v in b2.verts), Vector()) / len(b2.verts)
    kind = "Entry" if c.z > 200 else ("PostCap" if c.z > 50 else "BaseRing")
    o = obj_from_bm("Collar_%s_%02d" % (kind, k), b2, bpy.data.collections["05_Rods_Posts"])
    OBJ[o.name] = o
bm.free()
kill(col)

if "--presplit" in argv:                                  # debug checkpoint: save the state before the T-cell split
    bpy.ops.wm.save_as_mainfile(filepath=argv[argv.index("--presplit") + 1])
    raise SystemExit(0)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ".", "t_split.py")).read())
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ".", "hidden.py")).read())

# ------------------------------------------------------------------ 5. print plates (<= 4 colours, <= 220 mm)
FIL = {  # slot colour : (filament, hex)
    "Black": ("PLA Matte Charcoal", "000000"), "Gold": ("PLA Basic Gold", "E4BD68"), "TextBlack": ("PLA Basic Black", "000000"),
    "Lilac": ("PLA Matte Lilac Purple", "AE96D4"), "Pink": ("PLA Matte Sakura Pink", "E8AFCF"),
    "Purple": ("PLA Basic Purple", "5E43B7"), "Orange": ("PLA Basic Orange", "FF6A13"),
    "Pumpkin": ("PLA Basic Pumpkin Orange", "FF9016"), "Mandarin": ("PLA Matte Mandarin Orange", "F99963"),
    "Brown": ("PLA Basic Brown", "9D432C"), "Red": ("PLA Basic Red", "C12E1F"),
    "Blue": ("PLA Basic Blue", "0A2989"), "Green": ("PLA Basic Bambu Green", "00AE42"),
    "Yellow": ("PLA Basic Yellow", "F4EE2A"), "Turquoise": ("PLA Basic Turquoise", "00B1B7"),
    "Silver": ("PLA Basic Silver", "A6A9AA"), "Bronze": ("PLA Basic Bronze", "847D48"),
}
M_PURPLE = ("M_Nucleus", "M_Golgi", "M_Rough_ER", "M_Smooth_ER", "M_Vesicles_MVB", "M_Lysosomes_dense", "M_Deep_granules",
            "M_Inclusions", "M_Granules", "M_Cristae", "M_Phagosome_core")
M_ORANGE = ("M_Mitochondria", "M_Phagosome", "M_Vesicles", "M_Lysosome")
T_BROWN = ("T_Nucleus", "T_ER", "T_Golgi", "T_Cristae", "T_Centrioles")
T_RED = ("T_Nucleolus", "T_Mitochondria", "T_Granules", "T_Vesicles", "T_Lysosome", "T_Lysosomes_dense", "T_Deep_granules")


def colour_of(n):
    if n.startswith("Base"):
        return "Black"
    if n.startswith("Macrophage_Body") or n == "Macro_Dowel_Pins":
        return "Lilac"
    if n.startswith("Macrophage_Cytoplasm"):
        return "Pink"
    base = n[:-2] if n.endswith(("_L", "_R")) else n
    if base in M_PURPLE:
        return "Purple"
    if base in M_ORANGE:
        return "Orange"
    if n.startswith("T_Shell_"):
        return "Pumpkin"
    if n == "T_Cell_Cytoplasm":
        return "Mandarin"
    if n in T_BROWN:
        return "Brown"
    if n in T_RED:
        return "Red"
    table = {"TCR": "Blue", "MHC_II": "Green", "CD4": "Red", "Antigen_Peptide": "Orange", "CD28": "Yellow",
             "B7_CD80_CD86": "Turquoise"}
    if n in table:
        return table[n]
    if n.startswith(("Rod_Left", "Rod_Right", "Post_")):
        return "Silver"
    if n.startswith(("Collar_", "Rod_Coupler", "Plaque_Plate", "Plaque_Screws")) or n.endswith(("_Plate", "_Clip")):
        return "Gold"
    if n.endswith("_Text"):
        return "TextBlack"
    if n.startswith("Wire_"):
        return "Bronze"
    return None


def plate_of(n):
    if n == "Base_Left" or n == "Base_Dowel_Pins":
        return "A1_Base_Left"
    if n == "Base_Right":
        return "A2_Base_Right"
    if n.endswith("_L") and (n.startswith(("Macrophage_", "M_"))) or n == "Macro_Dowel_Pins":
        return "C_Macrophage_Left"
    if n.endswith("_R") and n.startswith(("Macrophage_", "M_")):
        return "D_Macrophage_Right"
    if n.startswith("T_Shell_"):
        return "E2_T_Cell_Shell"
    if n.startswith("T_"):
        return "E1_T_Cell_Core"
    if n in ("TCR", "MHC_II", "CD4", "Antigen_Peptide"):
        return "F_Receptors_1"
    if n in ("CD28", "B7_CD80_CD86") or n.startswith(("Rod_Left", "Rod_Right", "Post_", "Wire_")):
        return "G_Receptors_2_Rods"
    if n.startswith(("Collar_", "Rod_Coupler", "Plaque", "Label_")):
        return "B_Labels_Plaque_Gold"
    return None


PLATES = {}
for n, o in OBJ.items():
    p, c = plate_of(n), colour_of(n)
    if p is None or c is None:
        log("  UNASSIGNED", n)
        continue
    PLATES.setdefault(p, {}).setdefault(c, []).append(o)

# ------------------------------------------------------------------ 6. export + report
RHO, T_SHELL, INFILL = 1.24, 0.84, 0.05


def mesh_stats(o):
    me = o.data
    me.calc_loop_triangles()
    vol = area = 0.0
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices)
        vol += a.dot(b.cross(c)) / 6.0
        area += (b - a).cross(c - a).length / 2
    vol = abs(vol)
    shell = min(vol, area * T_SHELL)
    return vol, (shell + INFILL * max(0.0, vol - shell)) / 1000 * RHO


def write_stl(o, path):
    me = o.data
    me.calc_loop_triangles()
    with open(path, "wb") as fh:
        fh.write(b"immune synapse AD5X".ljust(80, b" "))
        fh.write(struct.pack("<I", len(me.loop_triangles)))
        for t in me.loop_triangles:
            vs = [me.vertices[i].co for i in t.vertices]
            nrm = (vs[1] - vs[0]).cross(vs[2] - vs[0]).normalized()
            fh.write(struct.pack("<12fH", *nrm, *vs[0], *vs[1], *vs[2], 0))


report = ["AD5X plates (height 30 cm, scale %.4f, clearance 0.25 mm)\n" % SC]
grams_by_fil = {}
for p in sorted(PLATES):
    d = os.path.join(OUT, "print_files", p)
    os.makedirs(d, exist_ok=True)
    cols = sorted(PLATES[p])
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    report.append("== %s  colours: %s" % (p, ", ".join("%s (%s #%s)" % (c, *FIL[c]) for c in cols)))
    for slot, c in enumerate(cols, 1):
        g_c = 0.0
        for o in PLATES[p][c]:
            write_stl(o, os.path.join(d, "slot%d_%s__%s.stl" % (slot, c, o.name)))
            for v in o.data.vertices:
                for k in range(3):
                    lo[k] = min(lo[k], v.co[k])
                    hi[k] = max(hi[k], v.co[k])
            g_c += mesh_stats(o)[1]
        grams_by_fil[c] = grams_by_fil.get(c, 0) + g_c
        report.append("     slot %d  %-10s %6.1f g" % (slot, c, g_c))
    size = hi - lo
    report.append("     size of the plate's parts together (as assembled): %.0f x %.0f x %.0f mm" % tuple(size))
    big = max(((max(o.dimensions), o.name) for cl in PLATES[p].values() for o in cl))
    report.append("     largest single part: %s %.0f mm %s" % (big[1], big[0], "OK" if big[0] <= BED else "TOO BIG FOR AD5X"))
report.append("\nFilament totals (no supports, 2 walls, 5%% cubic infill):")
for c, g in sorted(grams_by_fil.items(), key=lambda kv: -kv[1]):
    report.append("  %-10s %-28s #%s  %6.1f g" % (c, *FIL[c], g))
report.append("  TOTAL %.0f g" % sum(grams_by_fil.values()))
open(os.path.join(OUT, "plates_report.txt"), "w").write("\n".join(report) + "\n")
print("\n".join(report))

# ------------------------------------------------------------------ 7. materials in plate colours
def lin(h):
    def c(v):
        v = int(v, 16) / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(h[0:2]), c(h[2:4]), c(h[4:6]))


MAT = {}
for c, (fname, hx) in FIL.items():
    m = bpy.data.materials.new("AD5X " + c)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(hx), 1)
    b.inputs["Roughness"].default_value = 0.5
    for k in ("Transmission Weight", "Subsurface Weight", "Coat Weight", "Emission Strength"):
        if k in b.inputs:
            b.inputs[k].default_value = 0.0
    m.diffuse_color = (*lin(hx), 1)
    MAT[c] = m
for n, o in OBJ.items():
    c = colour_of(n)
    if c:
        o.data.materials.clear()
        o.data.materials.append(MAT[c])
        for p_ in o.data.polygons:
            p_.use_smooth = not n.startswith("Base")

# ------------------------------------------------------------------ 8. numbered assembly parts
PARTS = [  # number, name, object-name predicate, step
    (1, "Base - left half", lambda n: n == "Base_Left", 1),
    (2, "Base - right half", lambda n: n == "Base_Right", 1),
    (3, "Base dowel pins (2)", lambda n: n == "Base_Dowel_Pins", 1),
    (4, "Plaque", lambda n: n.startswith("Plaque"), 1),
    (5, "Short posts (2)", lambda n: n.startswith("Post_"), 2),
    (6, "Gold base rings + post caps", lambda n: n.startswith(("Collar_BaseRing", "Collar_PostCap")), 2),
    (7, "Rods - lower parts (2)", lambda n: n.endswith("_Lower"), 2),
    (8, "Rod couplers (2)", lambda n: n.startswith("Rod_Coupler"), 2),
    (9, "Macrophage - left half", lambda n: n.endswith("_L") and n.startswith(("Macrophage_", "M_")), 3),
    (10, "Macrophage - right half", lambda n: n.endswith("_R") and n.startswith(("Macrophage_", "M_")), 3),
    (11, "Macrophage dowel pins (2)", lambda n: n == "Macro_Dowel_Pins", 3),
    (12, "MHC class II", lambda n: n == "MHC_II", 4),
    (13, "Antigenic peptide", lambda n: n == "Antigen_Peptide", 4),
    (14, "B7 (CD80/CD86)", lambda n: n == "B7_CD80_CD86", 4),
    (15, "Helper T cell - core (cytoplasm + organelles)", lambda n: n.startswith("T_") and not n.startswith("T_Shell_"), 5),
    (16, "TCR", lambda n: n == "TCR", 5),
    (17, "CD4", lambda n: n == "CD4", 5),
    (18, "CD28", lambda n: n == "CD28", 5),
    (19, "Rods - upper parts (2)", lambda n: n.endswith("_Upper"), 5),
    (20, "Gold entry sleeves (2)", lambda n: n.startswith("Collar_Entry"), 5),
    (21, "Labels (7)", lambda n: n.startswith("Label_") and not n.endswith("_Clip"), 6),
    (22, "Label clips (5)", lambda n: n.endswith("_Clip"), 6),
    (23, "Leader wires (7)", lambda n: n.startswith("Wire_"), 6),
    (24, "Helper T cell - lower shell", lambda n: n == "T_Shell_Lower", 5),
    (25, "Helper T cell - upper shell", lambda n: n == "T_Shell_Upper", 5),
]
PART_OBJS = {num: [o for n, o in OBJ.items() if pred(n)] for num, name, pred, st in PARTS}
for num, name, pred, st in PARTS:
    if not PART_OBJS[num]:
        log("  part %d (%s) has no objects" % (num, name))


def centre(objs):
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for v in list(o.data.vertices)[::7]:
            for k in range(3):
                lo[k] = min(lo[k], v.co[k])
                hi[k] = max(hi[k], v.co[k])
    return (lo + hi) / 2, lo, hi


# ------------------------------------------------------------------ 9. diagram scene
for o in list(TMP.objects):                               # helper cutters must not show up in the images
    kill(o)
PARTED = {o.name for objs in PART_OBJS.values() for o in objs}
for o in sc.objects:
    if o.type == 'MESH' and o.name not in PARTED:
        o.hide_render = True
for ob in list(sc.objects):
    if ob.type == 'LIGHT':
        kill(ob) if ob.type == 'MESH' else bpy.data.objects.remove(ob, do_unlink=True)
world = sc.world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.78, 0.78, 0.76, 1)
bg.inputs[1].default_value = 1.0
for nm, rot, en in (("Key", (math.radians(40), 0, math.radians(30)), 3.0), ("Fill", (math.radians(65), 0, math.radians(-60)), 1.4),
                    ("Top", (0, 0, 0), 1.0)):
    ld = bpy.data.lights.new(nm, 'SUN')
    ld.energy, ld.angle = en, math.radians(20)
    lo_ = bpy.data.objects.new(nm, ld)
    lo_.rotation_euler = rot
    sc.collection.objects.link(lo_)
cam = sc.camera
sc.render.engine = 'CYCLES'
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 1200, 100
sc.view_settings.exposure = 0.0
ARROW_M = bpy.data.materials.new("arrow")
ARROW_M.use_nodes = True
ARROW_M.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.03, 0.02, 1)
NUM_M = bpy.data.materials.new("num")
NUM_M.use_nodes = True
NUM_M.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)
FONT = None
for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
    if os.path.exists(fp):
        FONT = bpy.data.fonts.load(fp)
ANNOT = []


def arrow(a, b, r=1.8):
    a, b = Vector(a), Vector(b)
    d = b - a
    if d.length < 6:
        return
    bm = bmesh.new()
    tip = min(12.0, d.length * 0.4)
    cyl_bm(bm, a, b - d.normalized() * tip, r, 16)
    cyl_bm(bm, b - d.normalized() * tip, b, r * 2.6, 20, r2=0.01)
    o = obj_from_bm("arrow", bm)
    o.data.materials.append(ARROW_M)
    ANNOT.append(o)


def number(txt, pos, size=20.0):
    cu = bpy.data.curves.new("n", 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = txt, size, 'CENTER', 'CENTER', 0.6
    if FONT:
        cu.font = FONT
    o = bpy.data.objects.new("num", cu)
    TMP.objects.link(o)
    o.location = pos
    o.rotation_euler = (cam.location - Vector(pos)).to_track_quat('Z', 'Y').to_euler()
    o.data.materials.append(NUM_M)
    ANNOT.append(o)


def frame_camera(objs_offsets, margin=1.06):
    pts = []
    for o, off in objs_offsets:
        for v in list(o.data.vertices)[::25]:
            pts.append(v.co + off)
    lo_ = Vector([min(p[k] for p in pts) for k in range(3)])
    hi_ = Vector([max(p[k] for p in pts) for k in range(3)])
    c = (lo_ + hi_) / 2
    view = Vector((0.62, -0.86, 0.52)).normalized()
    cam.data.type = 'PERSP'
    cam.data.lens = 50
    cam.data.sensor_width = 36
    best = 300.0
    for dist in range(200, 4000, 10):
        cam.location = c + view * dist
        cam.rotation_euler = (-view).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.view_layer.update()
        mw = cam.matrix_world.inverted()
        k = cam.data.lens / 36.0
        ok = True
        for p in pts:
            q = mw @ p
            if q.z >= -1:
                ok = False
                break
            x, y = q.x / -q.z * k, q.y / -q.z * k
            if abs(x) > 0.5 / margin or abs(y) > 0.375 / margin:
                ok = False
                break
        if ok:
            best = dist
            break
    cam.location = c + view * best
    cam.rotation_euler = (-view).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()


def render_view(path, shown, offsets, numbered):
    """shown: set of part numbers to show; offsets: {num: Vector}; numbered: parts that get number + arrow"""
    for num, objs in PART_OBJS.items():
        for o in objs:
            o.hide_render = num not in shown
            o.location = offsets.get(num, Vector())
    frame_camera([(o, offsets.get(num, Vector())) for num in shown for o in PART_OBJS[num]])
    for num in numbered:
        objs = PART_OBJS[num]
        if not objs:
            continue
        off = offsets.get(num, Vector())
        c, lo, hi = centre(objs)
        if off.length > 6:
            n_ = off.normalized()
            half = hi - c
            ext = abs(half.x * n_.x) + abs(half.y * n_.y) + abs(half.z * n_.z)
            a0 = c + off - n_ * (ext + 3)
            arrow(a0, a0 - n_ * min(32.0, max(10.0, off.length - 2 * ext - 6)))
        right = Vector((0.82, 0.57, 0))
        number(str(num), Vector((hi.x, c.y, (c.z + hi.z) / 2)) + off + right * 12)
    sc.render.filepath = path
    if RENDER:
        bpy.ops.render.render(write_still=True)
    for o in ANNOT:
        bpy.data.objects.remove(o, do_unlink=True)
    ANNOT.clear()
    log("rendered", path)


ALL = [p[0] for p in PARTS]
V = Vector
# exploded overview
over = {1: V((-45, 0, 0)), 2: V((45, 0, 0)), 3: V((0, -10, 0)), 4: V((0, -70, -6)), 5: V((0, 0, 40)), 6: V((0, 0, 28)),
        7: V((0, 0, 55)), 8: V((0, 0, 85)), 9: V((-70, 0, 70)), 10: V((10, 0, 70)), 11: V((-35, 0, 70)),
        12: V((0, 0, 115)), 13: V((0, -20, 135)), 14: V((0, 0, 115)), 15: V((0, 0, 245)), 16: V((-6, 0, 150)),
        17: V((0, 0, 152)), 18: V((6, 0, 150)), 19: V((0, 0, 180)), 20: V((0, 0, 225)), 21: V((0, -60, 120)),
        22: V((0, -30, 120)), 23: V((0, -60, 120)), 24: V((0, 0, 180)), 25: V((0, 0, 310))}
# split left/right halves of symmetric parts in the overview
render_view(os.path.join(OUT, "00_exploded_overview.png"), set(ALL) - {23}, over, set(ALL) - {23, 3})
STEPS = [
    (1, {1: V((-40, 0, 0)), 2: V((40, 0, 0)), 4: V((0, -55, 0))}, [1, 2, 3, 4]),
    (2, {5: V((0, 0, 55)), 6: V((0, 0, 30)), 7: V((0, 0, 70)), 8: V((0, 0, 105))}, [5, 6, 7, 8]),
    (3, {9: V((-60, 0, 45)), 10: V((10, 0, 60)), 11: V((-30, 0, 50))}, [9, 10, 11]),
    (4, {12: V((0, 0, 45)), 13: V((0, 0, 75)), 14: V((0, 0, 45))}, [12, 13, 14]),
    (5, {24: V((0, 0, 60)), 15: V((0, 0, 125)), 25: V((0, 0, 195)), 16: V((0, 0, 30)), 17: V((0, 0, 32)), 18: V((0, 0, 30)),
         19: V((0, 0, 60)), 20: V((0, 0, 100))},
     [24, 15, 25, 16, 17, 18, 19, 20]),
    (6, {21: V((0, -55, 0)), 22: V((0, -28, 0)), 23: V((0, -55, 0))}, [21, 22, 23]),
]
done = set()
for st, offs, nums in STEPS:
    shown = done | set(nums)
    render_view(os.path.join(OUT, "%02d_step_%d.png" % (st, st)), shown, offs, nums)
    done |= set(nums)
render_view(os.path.join(OUT, "07_assembled.png"), set(ALL), {}, [])
open(os.path.join(OUT, "parts_list.txt"), "w").write(
    "\n".join("%2d  step %d  %s" % (num, st, name) for num, name, pred, st in PARTS) + "\n")
for num, objs in PART_OBJS.items():
    for o in objs:
        o.location = Vector()
        o.hide_render = False
for o in list(TMP.objects):
    kill(o) if o.type == 'MESH' else bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "immune_synapse_AD5X_30cm.blend"))
log("done")
