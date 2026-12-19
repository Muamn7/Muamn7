import bpy, bmesh, math, sys, os
from mathutils import Vector

OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'; sc.unit_settings.length_unit = 'CENTIMETERS'

# ---------- dimensions (metres) : total height = 0.45 m ----------
# proportions measured from the reference photo
H        = 0.45
CAP_A, CAP_B = 0.0680, 0.0342     # oval cap half-width / half-depth
CAP_H    = 0.076                  # white part of cap
BAND_H   = 0.013                  # peach stripe (flush, top of cap)
CAP_TOP  = CAP_H + BAND_H         # 0.089
CRIMP_H  = 0.033
CRIMP_W  = 0.163
CRIMP_T  = 0.0036
BODY_Z0  = CAP_TOP + 0.0015
BODY_Z1  = H - CRIMP_H + 0.004
BODY_A0, BODY_B0 = 0.0676, 0.0336 # oval at the bottom of the body
BODY_T_END = 0.0024

def mat(name, rgb, rough, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = rough
    if "Coat Weight" in p.inputs: p.inputs["Coat Weight"].default_value = coat
    return m
M_TUBE = mat("Tube_White", (0.85, 0.85, 0.84), 0.30, 0.3)
M_CAP  = mat("Cap_White",  (0.87, 0.87, 0.86), 0.38, 0.2)
M_RING = mat("Ring_Peach", (0.88, 0.24, 0.11), 0.35, 0.2)

def obj_from_bm(bm, name, material, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(material)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return ob

def ellipse_per(a, b):
    return math.pi*(3*(a+b) - math.sqrt((3*a+b)*(a+3*b)))

N = 160
def loft(sections, close_bottom=True, close_top=True):
    """sections: list of (z, a, b, sharp)"""
    bm = bmesh.new(); rings = []
    for z, a, b, sh in sections:
        ring = []
        for j in range(N):
            t = 2*math.pi*j/N
            y = b*math.copysign(abs(math.sin(t))**(1+sh), math.sin(t))
            ring.append(bm.verts.new((a*math.cos(t), y, z)))
        rings.append(ring)
    for i in range(len(rings)-1):
        for j in range(N):
            bm.faces.new((rings[i][j], rings[i][(j+1)%N], rings[i+1][(j+1)%N], rings[i+1][j]))
    if close_bottom: bm.faces.new(list(reversed(rings[0])))
    if close_top: bm.faces.new(rings[-1])
    return bm

# ---------- BODY (oval -> flat seal), perimeter kept like a real tube ----------
M = 140; secs = []
P0 = ellipse_per(BODY_A0, BODY_B0)
for i in range(M+1):
    s = i/M
    z = BODY_Z0 + s*(BODY_Z1-BODY_Z0)
    b = BODY_T_END/2 + (BODY_B0 - BODY_T_END/2) * (1 - s**1.45)**0.8
    lo, hi = b, 0.3
    for _ in range(60):
        a = (lo+hi)/2
        lo, hi = (a, hi) if ellipse_per(a, b) < P0 else (lo, a)
    if s < 0.025:                         # small roll-in at the cap seam
        k = math.sin(0.5*math.pi*s/0.025); f = 0.993 + 0.007*k; a *= f; b *= f
    secs.append((z, a, b, 0.45*(1 - b/BODY_B0)))
body = obj_from_bm(loft(secs), "Tube_Body", M_TUBE)
print("body width bottom/top cm:", round(secs[0][1]*200,2), round(secs[-1][1]*200,2))

# ---------- CRIMP (flat sealed end with vertical serrations) ----------
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, H-CRIMP_H/2))
crimp = bpy.context.object; crimp.name = "Tube_Crimp"
crimp.scale = (CRIMP_W, CRIMP_T, CRIMP_H); bpy.ops.object.transform_apply(scale=True)
bv = crimp.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.0012; bv.segments = 4
crimp.data.materials.append(M_TUBE); bpy.ops.object.shade_smooth()
parts = []
SER_H = 0.009; pitch = 0.0028
n = int((CRIMP_W-0.006)/pitch)
for k in range(n):
    x = -(n-1)*pitch/2 + k*pitch
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, side*CRIMP_T/2, H-0.0015-SER_H/2))
        r = bpy.context.object; r.scale = (0.0011, 0.0010, SER_H)
        bpy.ops.object.transform_apply(scale=True); parts.append(r)
# thin line under the serrations
for side in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, side*CRIMP_T/2, H-0.0015-SER_H-0.0015))
    r = bpy.context.object; r.scale = (CRIMP_W-0.006, 0.0008, 0.0009)
    bpy.ops.object.transform_apply(scale=True); parts.append(r)
for r in parts: r.select_set(True)
crimp.select_set(True); bpy.context.view_layer.objects.active = crimp
bpy.ops.object.join()

# ---------- CAP (oval, same width as body, rounded bottom edge) ----------
R = 0.011
secs = []
for i in range(25):                        # rounded bottom edge
    ang = 0.5*math.pi*i/24
    z = R - R*math.cos(ang); inset = R - R*math.sin(ang)
    secs.append((z, CAP_A-inset, CAP_B-inset, 0))
secs.append((CAP_H-0.0006, CAP_A, CAP_B, 0))
secs.append((CAP_H, CAP_A-0.0006, CAP_B-0.0006, 0))
cap = obj_from_bm(loft(secs), "Cap", M_CAP)

# ---------- PEACH STRIPE (flush band on top of the cap) ----------
secs = [(CAP_H, CAP_A-0.0006, CAP_B-0.0006, 0), (CAP_H+0.0006, CAP_A, CAP_B, 0),
        (CAP_TOP-0.0008, CAP_A, CAP_B, 0), (CAP_TOP, CAP_A-0.0012, CAP_B-0.0012, 0)]
ring = obj_from_bm(loft(secs), "Cap_Ring", M_RING)

# parent everything to an empty at origin
root = bpy.data.objects.new("SunCream_Tube_45cm", None); sc.collection.objects.link(root)
for o in (body, crimp, cap, ring): o.parent = root

# ---------- save + export ----------
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "tube_45cm.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "tube_45cm.glb"), export_apply=True)
bpy.ops.wm.obj_export(filepath=os.path.join(OUT, "tube_45cm.obj"), apply_modifiers=True)
try:
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "tube_45cm.fbx"), use_mesh_modifiers=True)
except Exception as ex: print("FBX skipped:", ex)

# report real size
dg = bpy.context.evaluated_depsgraph_get()
zs=[];xs=[];ys=[]
for o in (body, crimp, cap, ring):
    ev=o.evaluated_get(dg)
    for v in ev.data.vertices:
        w=o.matrix_world@v.co; xs.append(w.x); ys.append(w.y); zs.append(w.z)
print("SIZE cm  X=%.2f Y=%.2f Z=%.2f" % ((max(xs)-min(xs))*100,(max(ys)-min(ys))*100,(max(zs)-min(zs))*100))

# ---------- preview renders (transparent background) ----------
sc.render.engine = 'CYCLES'; sc.cycles.samples = 96; sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.resolution_x = 1000; sc.render.resolution_y = 1300
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.82, 0.85, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
def light(name, loc, energy, size):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size
    o = bpy.data.objects.new(name, L); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector((0,0,0.22)) - Vector(loc)).to_track_quat('-Z','Y').to_euler()
light("Key", (0.6, -0.8, 0.7), 45, 0.5); light("Fill", (-0.8, -0.4, 0.3), 12, 0.8); light("Rim", (0, 0.9, 0.6), 30, 0.4)
cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 70
cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
def shot(loc, fname):
    cam.location = loc
    cam.rotation_euler = (Vector((0,0,0.225)) - Vector(loc)).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath = os.path.join(OUT, fname); bpy.ops.render.render(write_still=True)
shot((0.0, -1.25, 0.26), "preview_front.png")
shot((0.85, -0.9, 0.42), "preview_angle.png")
shot((1.25, 0.0, 0.24), "preview_side.png")

