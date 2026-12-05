"""Marker-only assembly pictures (no words) for the frame rods + gold collars, and the 7 labels with their clips.
Renders dbg_out/lg_frame.png, dbg_out/lg_labels.png + JSON of projected marker points."""
import bpy, sys, json, math, numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
MODE = sys.argv[1]; OUTP = sys.argv[2]; LEFT = MODE == "labelsL"; MODE = "labels" if LEFT else MODE
bpy.ops.wm.open_mainfile(filepath="ad5x_v4/immune_synapse_AD5X_30cm.blend")
sc = bpy.context.scene; V = Vector
OB = {o.name: o for o in sc.objects if o.type == 'MESH'}
def wc(o):
    M = np.array(o.matrix_world); P = np.array([v.co[:] for v in o.data.vertices]); P = P @ M[:3, :3].T + M[:3, 3]
    return P
FRAME = ["Post_1", "Post_2", "Collar_BaseRing_00", "Collar_BaseRing_02", "Collar_BaseRing_04", "Collar_BaseRing_06",
         "Collar_PostCap_01", "Collar_PostCap_05", "Rod_Left_Lower", "Rod_Right_Lower", "Rod_Coupler_Left", "Rod_Coupler_Right",
         "Rod_Left_Upper", "Rod_Right_Upper", "Collar_Entry_03", "Collar_Entry_07"]
BASE = ["Base_Left", "Base_Right", "Plaque_Plate", "Plaque_Screws", "Plaque_Text", "Base_Dowel_Pins"]
off, marks = {}, []          # marks: (kind, number, world point final, world point exploded)
if MODE == "frame":
    show = set(FRAME + BASE)
    side = lambda n: -1 if ("Left" in n or n.endswith(("_00", "_02", "_03", "_01"))) else 1
    step = {"Collar_BaseRing": (1, 12), "Rod_Left_Lower": (2, 30), "Rod_Right_Lower": (2, 30), "Post_": (2, 30),
            "Rod_Coupler": (3, 52), "Collar_PostCap": (3, 50), "Rod_Left_Upper": (4, 75), "Rod_Right_Upper": (4, 75),
            "Collar_Entry": (5, 75)}
    for n in FRAME:
        k, dz = next(v for p, v in step.items() if n.startswith(p))
        o = V((0, 0, dz))
        if n.startswith("Collar_Entry"):
            o = V((side(n) * -28, 0, 75))          # sleeve slides onto the inner end of the upper rod
        off[n] = o
        P = wc(OB[n]); c = (P.min(0) + P.max(0)) / 2
        if n.startswith(("Rod_Left_Upper", "Rod_Right_Upper")):
            c = np.array([P[:, 0].min() if side(n) < 0 else P[:, 0].max(), c[1], 175.0])
        fin = (V(c.tolist()) + V((0, 0, 75)))[:] if n.startswith("Collar_Entry") else c.tolist()
        marks.append(("f", k, list(fin), (V(c.tolist()) + o)[:]))
else:
    show = {n for n, o in OB.items() if not o.hide_render}
    for i in range(1, 8):
        labs = [n for n in OB if n.startswith("Label_%d_" % i) and not n.endswith("_Clip")]
        clip = "Label_%d_Clip" % i
        P = np.vstack([wc(OB[n]) for n in labs]); c = (P.min(0) + P.max(0)) / 2
        sx = -1 if c[0] < 0 else 1
        R = V((0.81, -0.58, 0)) if LEFT and sx < 0 else (V((0.81, 0.58, 0)) if not LEFT else V((0.81, -0.58, 0))); o = R * (sx * 70) + V((0, -10, 4))
        for n in labs: off[n] = o
        if clip in OB:
            off[clip] = R * (sx * 32) + V((0, -5, 0))
            Q = wc(OB[clip]); cc = (Q.min(0) + Q.max(0)) / 2
            marks.append(("clip", i, cc.tolist(), (V(cc.tolist()) + off[clip])[:]))
        marks.append(("label", i, c.tolist(), (V(c.tolist()) + o)[:]))
        w = [n for n in OB if n.startswith("Wire_")]
    WN = {1: "helper", 2: "tcr", 3: "mhc", 4: "macro", 5: "cd4", 6: "cd28", 7: "syn"}
    for i, nm in WN.items():
        W = wc(OB["Wire_" + nm]); lab = np.array(marks[[m[1] for m in marks if m[0] == "label"].index(i) * 0][2]) if False else None
        Lc = [m for m in marks if m[0] == "label" and m[1] == i][0][2]
        far = W[np.argmax(np.linalg.norm(W - np.array(Lc), axis=1))]      # the wire end that touches the part
        marks.append(("target", i, far.tolist(), far.tolist()))
for n, o in OB.items():
    o.hide_render = n not in show
    if n in off: o.location = o.location + off[n]
# camera like the assembly sheets
pts = np.vstack([np.array([[x, y, z] for x in (P.min(0)[0], P.max(0)[0]) for y in (P.min(0)[1], P.max(0)[1]) for z in (P.min(0)[2], P.max(0)[2])]) for P in [wc(OB[n]) + np.array(off.get(n, V())[:]) for n in show if len(OB[n].data.vertices)]])
lo, hi = pts.min(0), pts.max(0); c = V(((lo + hi) / 2).tolist())
cam = sc.camera; view = (V((-0.62, -0.86, 0.52)) if LEFT else V((0.62, -0.86, 0.52))).normalized() if MODE == "labels" else V((0.35, -0.9, 0.45)).normalized()
cam.data.type = 'PERSP'; cam.data.lens = 50; cam.data.sensor_width = 36
sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
for dist in range(200, 4000, 10):
    cam.location = c + view * dist; cam.rotation_euler = (-view).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()
    pr = [world_to_camera_view(sc, cam, V(p.tolist())) for p in pts]
    if all(0.04 < q.x < 0.96 and 0.05 < q.y < 0.95 and q.z > 0 for q in pr): break
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
sc.render.filepath = OUTP; bpy.ops.render.render(write_still=True)
pj = lambda p: [world_to_camera_view(sc, cam, V(p)).x * 1600, (1 - world_to_camera_view(sc, cam, V(p)).y) * 1200]
json.dump([(k, n, pj(a), pj(b)) for k, n, a, b in marks], open(OUTP + ".json", "w"))
