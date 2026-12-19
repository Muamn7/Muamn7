import bpy, bmesh, math, sys, os
from mathutils import Vector

OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'; sc.unit_settings.length_unit = 'CENTIMETERS'

# ---------- dimensions (metres) : total height = 0.45 m ----------
H        = 0.45
CAP_H    = 0.070      # cap height
CAP_R    = 0.048      # cap radius
RING_H   = 0.007      # peach ring
RING_R   = 0.0488
BODY_Z0  = CAP_H + RING_H          # 0.077
BODY_R   = 0.046                   # round part radius
CRIMP_H  = 0.040                   # flat sealed end
CRIMP_W  = 0.132
CRIMP_T  = 0.0036
BODY_Z1  = H - CRIMP_H + 0.004     # body ends hidden inside crimp
BODY_W_END = 0.126                 # body width at the top
BODY_T_END = 0.0024

def mat(name, rgb, rough, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = rough
    if "Coat Weight" in p.inputs: p.inputs["Coat Weight"].default_value = coat
    return m
M_TUBE = mat("Tube_White", (0.85, 0.85, 0.84), 0.32, 0.3)
M_CAP  = mat("Cap_White",  (0.88, 0.88, 0.87), 0.42)
M_RING = mat("Ring_Peach", (0.90, 0.30, 0.17), 0.4)

def obj_from_bm(bm, name, material, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(material)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return ob

def smoothstep(x):
    x = max(0.0, min(1.0, x)); return x*x*(3-2*x)

# ---------- BODY (lofted: round -> flat) ----------
N, M = 128, 120
bm = bmesh.new(); rings = []
for i in range(M+1):
    s = i / M
    z = BODY_Z0 + s*(BODY_Z1-BODY_Z0)
    # side profile: convex, thickness goes smoothly to ~0 at the seal
    b = BODY_T_END/2 + (BODY_R - BODY_T_END/2) * (1 - s**1.7)**0.7
    # width: keep the (ellipse) perimeter of the real tube, so no waist
    P = 2*math.pi*BODY_R + (4*BODY_W_END/2 - 2*math.pi*BODY_R) * s
    lo, hi = b, 0.2
    for _ in range(60):
        a = (lo+hi)/2
        per = math.pi*(3*(a+b) - math.sqrt((3*a+b)*(a+3*b)))
        lo, hi = (a, hi) if per < P else (lo, a)
    e = 1 - b/BODY_R
    if s < 0.03:
        k = math.sin(0.5*math.pi*s/0.03); a *= (0.94+0.06*k); b *= (0.94+0.06*k)
    ring = []
    for j in range(N):
        t = 2*math.pi*j/N
        # lens-ish section: sides get sharper as it flattens
        y = b*math.copysign(abs(math.sin(t))**(1+0.35*e), math.sin(t))
        ring.append(bm.verts.new((a*math.cos(t), y, z)))
    rings.append(ring)
for i in range(M):
    for j in range(N):
        bm.faces.new((rings[i][j], rings[i][(j+1)%N], rings[i+1][(j+1)%N], rings[i+1][j]))
bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
body = obj_from_bm(bm, "Tube_Body", M_TUBE)

# ---------- CRIMP (flat sealed end) ----------
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, H-CRIMP_H/2))
crimp = bpy.context.object; crimp.name = "Tube_Crimp"
crimp.scale = (CRIMP_W, CRIMP_T, CRIMP_H); bpy.ops.object.transform_apply(scale=True)
bv = crimp.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.0012; bv.segments = 4
crimp.data.materials.append(M_TUBE); bpy.ops.object.shade_smooth()
# embossed seal ridges (no text)
ridges = []
for k in range(7):
    z = H - 0.006 - k*0.0035
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, side*CRIMP_T/2, z))
        r = bpy.context.object; r.scale = (CRIMP_W-0.012, 0.0006, 0.0011)
        bpy.ops.object.transform_apply(scale=True); ridges.append(r)
for r in ridges: r.select_set(True)
crimp.select_set(True); bpy.context.view_layer.objects.active = crimp
bpy.ops.object.join()

# ---------- CAP ----------
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=CAP_R, depth=CAP_H, location=(0, 0, CAP_H/2))
cap = bpy.context.object; cap.name = "Cap"
bv = cap.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.007; bv.segments = 8; bv.limit_method = 'ANGLE'
cap.data.materials.append(M_CAP); bpy.ops.object.shade_smooth()
cap.data.shade_smooth() if hasattr(cap.data, "shade_smooth") else None

# ---------- PEACH RING ----------
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=RING_R, depth=RING_H, location=(0, 0, CAP_H + RING_H/2))
ring = bpy.context.object; ring.name = "Cap_Ring"
bv = ring.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.0015; bv.segments = 4; bv.limit_method = 'ANGLE'
ring.data.materials.append(M_RING); bpy.ops.object.shade_smooth()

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
sc.render.resolution_x = 900; sc.render.resolution_y = 1200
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
