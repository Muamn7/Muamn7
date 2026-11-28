# =============================================================================
#  SUSTAINABLE GARAGE — Northern Technical University, Mosul (Dr. Fares)
#  كراج مستدام — نموذج ثلاثي الأبعاد لبرنامج Blender
#
#  How to use / طريقة الاستخدام:
#    Blender 4.2+ / 5.x  ->  Scripting workspace  ->  Open this file  ->  Run Script
#    افتح Blender  ←  Scripting  ←  Open  ←  Run Script
#
#  The model is generated from the same engineering data as sheets S-01..S-05
#  (rev P1, 2026-11-28): 59 stalls, 31 columns CHS 406.4, IPE 330 rafters,
#  320 PV modules, levels per sheet S-03. Units: metres. North = +Y.
#  Everything is parented to the empty "GARAGE_ROOT" (rotate / move it freely).
# =============================================================================
import bpy, bmesh, math, json, random
from mathutils import Vector, Matrix

# ---------------- PARAMETERS (edit and re-run) ----------------
H_RAFTER   = 0.33     # IPE 330 depth
PURLIN_H   = 0.20     # Z/C 200
RAIL_H     = 0.045    # mounting rail
MOD_T      = 0.035    # PV module thickness
COL_R      = 0.2032   # CHS 406.4 radius
COL_TOP    = {'north': 4.265, 'south': 3.00, 'west': 3.00, 'east': 3.00, 'arm': 3.00}
HIGH_AT_COL= {'north': True,  'south': False,'west': False,'east': False,'arm': False}
ADD_CARS   = True     # parked cars (props)
CAR_FILL   = 0.70     # share of occupied stalls
ADD_TREES  = True
ADD_CONTEXT= True     # APPROXIMATE massing of neighbouring buildings (replace with survey)
CLEAR_SCENE= True
SEED       = 11

DATA = json.loads(r'''{"ANG": -12.494645437728519, "RM": [4.912000000000001, 66.76199999999999], "site": [[[11.06, -0.08], [0.0, 0.0], [0.06, -22.96], [1.25, -22.78], [1.83, -29.92], [6.02, -29.53], [6.89, -48.03], [10.94, -47.54], [10.33, -32.36], [34.02, -31.57], [34.74, -54.97], [49.36, -57.44], [52.81, -44.39], [57.05, -45.5], [60.19, -34.42], [83.84, -41.2], [93.63, -20.25], [11.04, -20.25]]], "land": [[[1.83, -29.92], [4.999, -29.625], [4.999, -22.301], [0.119, -22.3], [0.119, -8.3], [4.999, -8.299], [4.999, -0.036], [0.0, 0.0], [0.06, -22.96], [1.25, -22.78]], [[34.74, -54.97], [40.079, -55.872], [40.079, -54.951], [34.779, -54.95], [34.779, -31.551], [11.501, -31.551], [11.501, -32.321], [34.02, -31.57]], [[57.05, -45.5], [58.24, -41.301], [52.0, -41.301], [51.999, -38.3], [58.5, -38.299], [58.501, -40.38], [60.19, -34.42], [83.84, -41.2], [88.349, -31.551], [84.281, -31.551], [84.28, -36.851], [68.68, -36.851], [68.679, -31.551], [59.481, -31.551], [59.481, -36.851], [51.381, -36.851], [51.381, -47.25], [46.081, -47.251], [46.081, -56.886], [49.36, -57.44], [52.81, -44.39]], [[93.63, -20.25], [89.041, -20.25], [89.041, -25.549], [91.154, -25.549]]], "paved": [[[34.78, -54.95], [40.08, -54.95], [40.08, -55.872], [46.08, -56.886], [46.08, -47.25], [51.38, -47.25], [51.38, -36.85], [59.48, -36.85], [59.48, -31.55], [68.68, -31.55], [68.68, -36.85], [84.28, -36.85], [84.28, -31.55], [88.349, -31.55], [91.153, -25.55], [89.04, -25.55], [89.04, -20.25], [11.04, -20.25], [11.06, -0.08], [5.0, -0.036], [5.0, -8.3], [0.12, -8.3], [0.12, -22.3], [5.0, -22.3], [5.0, -29.625], [6.02, -29.53], [6.89, -48.03], [10.94, -47.54], [10.33, -32.36], [11.5, -32.321], [11.5, -31.55], [34.78, -31.55]], [[58.5, -40.383], [58.5, -38.3], [52.0, -38.3], [52.0, -41.3], [58.24, -41.3]]], "stalls": [{"id": "P01", "row": "arm", "b": [0.62, -11.1, 5.42, -8.3], "ev": false}, {"id": "P02", "row": "arm", "b": [0.62, -13.9, 5.42, -11.1], "ev": false}, {"id": "P03", "row": "arm", "b": [0.62, -16.7, 5.42, -13.9], "ev": false}, {"id": "P04", "row": "arm", "b": [0.62, -19.5, 5.42, -16.7], "ev": false}, {"id": "P05", "row": "arm", "b": [0.62, -22.3, 5.42, -19.5], "ev": false}, {"id": "P06", "row": "north", "b": [11.04, -25.55, 13.64, -20.75], "ev": false}, {"id": "P07", "row": "north", "b": [13.64, -25.55, 16.24, -20.75], "ev": false}, {"id": "P08", "row": "north", "b": [16.24, -25.55, 18.84, -20.75], "ev": false}, {"id": "P09", "row": "north", "b": [18.84, -25.55, 21.44, -20.75], "ev": false}, {"id": "P10", "row": "north", "b": [21.44, -25.55, 24.04, -20.75], "ev": false}, {"id": "P11", "row": "north", "b": [24.04, -25.55, 26.64, -20.75], "ev": false}, {"id": "P12", "row": "north", "b": [26.64, -25.55, 29.24, -20.75], "ev": false}, {"id": "P13", "row": "north", "b": [29.24, -25.55, 31.84, -20.75], "ev": false}, {"id": "P14", "row": "north", "b": [31.84, -25.55, 34.44, -20.75], "ev": false}, {"id": "P15", "row": "north", "b": [34.44, -25.55, 37.04, -20.75], "ev": false}, {"id": "P16", "row": "north", "b": [37.04, -25.55, 39.64, -20.75], "ev": false}, {"id": "P17", "row": "north", "b": [39.64, -25.55, 42.24, -20.75], "ev": false}, {"id": "P18", "row": "north", "b": [42.24, -25.55, 44.84, -20.75], "ev": false}, {"id": "P19", "row": "north", "b": [44.84, -25.55, 47.44, -20.75], "ev": false}, {"id": "P20", "row": "north", "b": [47.44, -25.55, 50.04, -20.75], "ev": false}, {"id": "P21", "row": "north", "b": [50.04, -25.55, 52.64, -20.75], "ev": false}, {"id": "P22", "row": "north", "b": [52.64, -25.55, 55.24, -20.75], "ev": false}, {"id": "P23", "row": "north", "b": [55.24, -25.55, 57.84, -20.75], "ev": false}, {"id": "P24", "row": "north", "b": [57.84, -25.55, 60.44, -20.75], "ev": false}, {"id": "P25", "row": "north", "b": [60.44, -25.55, 63.04, -20.75], "ev": false}, {"id": "P26", "row": "north", "b": [63.04, -25.55, 65.64, -20.75], "ev": false}, {"id": "P27", "row": "north", "b": [65.64, -25.55, 68.24, -20.75], "ev": false}, {"id": "P28", "row": "north", "b": [68.24, -25.55, 70.84, -20.75], "ev": false}, {"id": "P29", "row": "north", "b": [70.84, -25.55, 73.44, -20.75], "ev": false}, {"id": "P30", "row": "north", "b": [73.44, -25.55, 76.04, -20.75], "ev": false}, {"id": "P31", "row": "north", "b": [76.04, -25.55, 78.64, -20.75], "ev": false}, {"id": "P32", "row": "north", "b": [78.64, -25.55, 81.24, -20.75], "ev": false}, {"id": "P33", "row": "north", "b": [81.24, -25.55, 83.84, -20.75], "ev": false}, {"id": "P34", "row": "north", "b": [83.84, -25.55, 86.44, -20.75], "ev": false}, {"id": "P35", "row": "north", "b": [86.44, -25.55, 89.04, -20.75], "ev": false}, {"id": "P36", "row": "west", "b": [35.28, -34.15, 40.08, -31.55], "ev": false}, {"id": "P37", "row": "west", "b": [35.28, -36.75, 40.08, -34.15], "ev": false}, {"id": "P38", "row": "west", "b": [35.28, -39.35, 40.08, -36.75], "ev": false}, {"id": "P39", "row": "west", "b": [35.28, -41.95, 40.08, -39.35], "ev": false}, {"id": "P40", "row": "west", "b": [35.28, -44.55, 40.08, -41.95], "ev": false}, {"id": "P41", "row": "west", "b": [35.28, -47.15, 40.08, -44.55], "ev": false}, {"id": "P42", "row": "west", "b": [35.28, -49.75, 40.08, -47.15], "ev": false}, {"id": "P43", "row": "west", "b": [35.28, -52.35, 40.08, -49.75], "ev": false}, {"id": "P44", "row": "west", "b": [35.28, -54.95, 40.08, -52.35], "ev": false}, {"id": "P45", "row": "east", "b": [46.08, -34.25, 50.88, -31.55], "ev": true}, {"id": "P46", "row": "east", "b": [46.08, -36.85, 50.88, -34.25], "ev": false}, {"id": "P47", "row": "east", "b": [46.08, -39.45, 50.88, -36.85], "ev": false}, {"id": "P48", "row": "east", "b": [46.08, -42.05, 50.88, -39.45], "ev": false}, {"id": "P49", "row": "east", "b": [46.08, -44.65, 50.88, -42.05], "ev": false}, {"id": "P50", "row": "east", "b": [46.08, -47.25, 50.88, -44.65], "ev": false}, {"id": "P51", "row": "south", "b": [51.38, -36.35, 54.08, -31.55], "ev": true}, {"id": "P52", "row": "south", "b": [54.08, -36.35, 56.78, -31.55], "ev": true}, {"id": "P53", "row": "south", "b": [56.78, -36.35, 59.48, -31.55], "ev": true}, {"id": "P54", "row": "south", "b": [68.68, -36.35, 71.28, -31.55], "ev": false}, {"id": "P55", "row": "south", "b": [71.28, -36.35, 73.88, -31.55], "ev": false}, {"id": "P56", "row": "south", "b": [73.88, -36.35, 76.48, -31.55], "ev": false}, {"id": "P57", "row": "south", "b": [76.48, -36.35, 79.08, -31.55], "ev": false}, {"id": "P58", "row": "south", "b": [79.08, -36.35, 81.68, -31.55], "ev": false}, {"id": "P59", "row": "south", "b": [81.68, -36.35, 84.28, -31.55], "ev": false}], "strips": [[11.04, -20.75, 13.639999999999999, -20.25], [13.639999999999999, -20.75, 16.24, -20.25], [16.24, -20.75, 18.84, -20.25], [18.84, -20.75, 21.44, -20.25], [21.44, -20.75, 24.040000000000003, -20.25], [24.040000000000003, -20.75, 26.640000000000004, -20.25], [26.640000000000004, -20.75, 29.240000000000006, -20.25], [29.240000000000006, -20.75, 31.840000000000007, -20.25], [31.840000000000007, -20.75, 34.440000000000005, -20.25], [34.440000000000005, -20.75, 37.040000000000006, -20.25], [37.040000000000006, -20.75, 39.64000000000001, -20.25], [39.64000000000001, -20.75, 42.24000000000001, -20.25], [42.24000000000001, -20.75, 44.84000000000001, -20.25], [44.84000000000001, -20.75, 47.44000000000001, -20.25], [47.44000000000001, -20.75, 50.04000000000001, -20.25], [50.04000000000001, -20.75, 52.640000000000015, -20.25], [52.640000000000015, -20.75, 55.240000000000016, -20.25], [55.240000000000016, -20.75, 57.84000000000002, -20.25], [57.84000000000002, -20.75, 60.44000000000002, -20.25], [60.44000000000002, -20.75, 63.04000000000002, -20.25], [63.04000000000002, -20.75, 65.64000000000001, -20.25], [65.64000000000001, -20.75, 68.24000000000001, -20.25], [68.24000000000001, -20.75, 70.84, -20.25], [70.84, -20.75, 73.44, -20.25], [73.44, -20.75, 76.03999999999999, -20.25], [76.03999999999999, -20.75, 78.63999999999999, -20.25], [78.63999999999999, -20.75, 81.23999999999998, -20.25], [81.23999999999998, -20.75, 83.83999999999997, -20.25], [83.83999999999997, -20.75, 86.43999999999997, -20.25], [86.43999999999997, -20.75, 89.03999999999996, -20.25], [51.379999999999995, -36.85, 54.08, -36.35], [54.08, -36.85, 56.78, -36.35], [56.78, -36.85, 59.480000000000004, -36.35], [68.67999999999948, -36.85, 71.27999999999948, -36.35], [71.27999999999948, -36.85, 73.87999999999947, -36.35], [73.87999999999947, -36.85, 76.47999999999946, -36.35], [76.47999999999946, -36.85, 79.07999999999946, -36.35], [79.07999999999946, -36.85, 81.67999999999945, -36.35], [81.67999999999945, -36.85, 84.27999999999945, -36.35], [34.78, -34.15, 35.28, -31.55], [34.78, -36.75, 35.28, -34.15], [34.78, -39.35, 35.28, -36.75], [34.78, -41.95, 35.28, -39.35], [34.78, -44.550000000000004, 35.28, -41.95], [34.78, -47.150000000000006, 35.28, -44.550000000000004], [34.78, -49.75000000000001, 35.28, -47.150000000000006], [34.78, -52.35000000000001, 35.28, -49.75000000000001], [34.78, -54.95000000000001, 35.28, -52.35000000000001], [50.879999999999995, -34.25, 51.379999999999995, -31.55], [50.879999999999995, -36.85, 51.379999999999995, -34.25], [50.879999999999995, -39.45, 51.379999999999995, -36.85], [50.879999999999995, -42.050000000000004, 51.379999999999995, -39.45], [50.879999999999995, -44.650000000000006, 51.379999999999995, -42.050000000000004], [50.879999999999995, -47.25000000000001, 51.379999999999995, -44.650000000000006], [0.12, -11.100000000000001, 0.62, -8.3], [0.12, -13.900000000000002, 0.62, -11.100000000000001], [0.12, -16.700000000000003, 0.62, -13.900000000000002], [0.12, -19.500000000000004, 0.62, -16.700000000000003], [0.12, -22.300000000000004, 0.62, -19.500000000000004]], "rows": [{"row": "north", "seg": 0, "horiz": true, "v0": 11.04, "v1": 89.03999999999996, "cline": -20.5, "vcols": [13.639999999999999, 18.84, 24.040000000000003, 29.240000000000006, 34.440000000000005, 39.64000000000001, 44.84000000000001, 50.04000000000001, 55.240000000000016, 60.44000000000002, 65.64000000000001, 70.84, 76.03999999999999, 81.23999999999998, 86.43999999999997], "ids": ["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "N9", "N10", "N11", "N12", "N13", "N14", "N15"]}, {"row": "south", "seg": 0, "horiz": true, "v0": 51.379999999999995, "v1": 59.480000000000004, "cline": -36.6, "vcols": [51.379999999999995, 56.78], "ids": ["S1", "S2"]}, {"row": "south", "seg": 1, "horiz": true, "v0": 68.67999999999948, "v1": 84.27999999999945, "cline": -36.6, "vcols": [71.27999999999948, 76.47999999999946, 81.67999999999945], "ids": ["S3", "S4", "S5"]}, {"row": "west", "seg": 0, "horiz": false, "v0": -54.95000000000001, "v1": -31.55, "cline": 35.03, "vcols": [-34.15, -39.35, -44.550000000000004, -49.75000000000001, -52.35000000000001], "ids": ["W1", "W2", "W3", "W4", "W5"]}, {"row": "east", "seg": 0, "horiz": false, "v0": -47.25000000000001, "v1": -31.55, "cline": 51.129999999999995, "vcols": [-34.25, -39.45, -44.650000000000006], "ids": ["E1", "E2", "E3"]}, {"row": "arm", "seg": 0, "horiz": false, "v0": -22.300000000000004, "v1": -8.3, "cline": 0.37, "vcols": [-8.3, -13.900000000000002, -19.500000000000004], "ids": ["A1", "A2", "A3"]}], "cols": [{"id": "N1", "row": "north", "x": 13.64, "y": -20.5}, {"id": "N2", "row": "north", "x": 18.84, "y": -20.5}, {"id": "N3", "row": "north", "x": 24.04, "y": -20.5}, {"id": "N4", "row": "north", "x": 29.24, "y": -20.5}, {"id": "N5", "row": "north", "x": 34.44, "y": -20.5}, {"id": "N6", "row": "north", "x": 39.64, "y": -20.5}, {"id": "N7", "row": "north", "x": 44.84, "y": -20.5}, {"id": "N8", "row": "north", "x": 50.04, "y": -20.5}, {"id": "N9", "row": "north", "x": 55.24, "y": -20.5}, {"id": "N10", "row": "north", "x": 60.44, "y": -20.5}, {"id": "N11", "row": "north", "x": 65.64, "y": -20.5}, {"id": "N12", "row": "north", "x": 70.84, "y": -20.5}, {"id": "N13", "row": "north", "x": 76.04, "y": -20.5}, {"id": "N14", "row": "north", "x": 81.24, "y": -20.5}, {"id": "N15", "row": "north", "x": 86.44, "y": -20.5}, {"id": "S1", "row": "south", "x": 51.38, "y": -36.6}, {"id": "S2", "row": "south", "x": 56.78, "y": -36.6}, {"id": "S3", "row": "south", "x": 71.28, "y": -36.6}, {"id": "S4", "row": "south", "x": 76.48, "y": -36.6}, {"id": "S5", "row": "south", "x": 81.68, "y": -36.6}, {"id": "W1", "row": "west", "x": 35.03, "y": -34.15}, {"id": "W2", "row": "west", "x": 35.03, "y": -39.35}, {"id": "W3", "row": "west", "x": 35.03, "y": -44.55}, {"id": "W4", "row": "west", "x": 35.03, "y": -49.75}, {"id": "W5", "row": "west", "x": 35.03, "y": -52.35}, {"id": "E1", "row": "east", "x": 51.13, "y": -34.25}, {"id": "E2", "row": "east", "x": 51.13, "y": -39.45}, {"id": "E3", "row": "east", "x": 51.13, "y": -44.65}, {"id": "A1", "row": "arm", "x": 0.37, "y": -8.3}, {"id": "A2", "row": "arm", "x": 0.37, "y": -13.9}, {"id": "A3", "row": "arm", "x": 0.37, "y": -19.5}], "yA": [-31.55, -25.55], "spur": [40.08, 46.08], "armx": [0.62, 5.42], "gate_y": -8.0, "CS": 0.5, "BK": 0.25, "LC": 5.5, "CD": 5.75, "tilt": {"north": 10, "south": 10, "west": 5, "east": 5, "arm": 5}, "mod": [2.278, 1.134, 0.02], "container": [52.2, -41.04, 58.26, -38.6], "tank": [60.2, -34.1, 68.2, -31.95], "ev_cols": ["S1", "S2", "E1"], "trees": [[3.25, -27.75, 0.99], [1.5, -6.15, 1.04], [3.12, -2.98, 1.09], [62.05, -32.82, 0.85], [67.31, -33.62, 0.87], [81.77, -38.15, 0.96], [48.18, -49.66, 0.8], [86.12, -33.88, 0.82], [48.44, -53.69, 1.06], [91.23, -22.22, 0.85]]}''')

# ---------------- utilities ----------------
random.seed(SEED)
if CLEAR_SCENE:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for b in list(blk):
            if b.users == 0: blk.remove(b)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def coll(name, parent=None, hide=False):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    if hide:
        c.hide_viewport = True; c.hide_render = True
    return c

def mat(name, rgb, rough=0.6, metal=0.0, emit=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit is not None:
        for key in ('Emission Color', 'Emission'):
            if key in b.inputs: b.inputs[key].default_value = (*emit, 1); break
        if 'Emission Strength' in b.inputs: b.inputs['Emission Strength'].default_value = strength
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    m.diffuse_color = (*rgb, alpha)
    return m

M = dict(
    paver   = mat('Paver_light_permeable', (0.72, 0.69, 0.63), 0.9),
    land    = mat('Landscape_xeric',       (0.36, 0.40, 0.22), 1.0),
    campus  = mat('Campus_ground',         (0.62, 0.55, 0.42), 1.0),
    strip   = mat('Column_strip_concrete', (0.60, 0.59, 0.57), 0.85),
    paint   = mat('Line_paint_white',      (0.92, 0.92, 0.90), 0.5),
    evpaint = mat('EV_bay_green',          (0.16, 0.55, 0.33), 0.6),
    yellow  = mat('Safety_yellow',         (0.95, 0.75, 0.05), 0.5),
    steel   = mat('Steel_light_grey',      (0.82, 0.83, 0.84), 0.35, 0.6),
    galv    = mat('Galvanised',            (0.70, 0.72, 0.74), 0.30, 0.8),
    pv      = mat('PV_glass_glass',        (0.02, 0.04, 0.10), 0.08, 0.3),
    led     = mat('LED_warm',              (1.0, 0.95, 0.85), 0.3, 0, (1.0, 0.92, 0.80), 25.0),
    ind_g   = mat('Indicator_green',       (0.1, 1.0, 0.2), 0.3, 0, (0.1, 1.0, 0.2), 15.0),
    ind_r   = mat('Indicator_red',         (1.0, 0.1, 0.05), 0.3, 0, (1.0, 0.1, 0.05), 15.0),
    ind_b   = mat('Indicator_blue',        (0.1, 0.35, 1.0), 0.3, 0, (0.1, 0.35, 1.0), 15.0),
    charger = mat('EV_charger',            (0.10, 0.45, 0.25), 0.4),
    rubber  = mat('Rubber',                (0.05, 0.05, 0.05), 0.9),
    boom    = mat('Barrier_red',           (0.80, 0.08, 0.06), 0.4),
    dark    = mat('Dark_grey',             (0.12, 0.12, 0.13), 0.5),
    screen  = mat('Display_amber',         (1.0, 0.55, 0.05), 0.4, 0, (1.0, 0.55, 0.05), 8.0),
    contain = mat('Container_white',       (0.88, 0.88, 0.86), 0.5, 0.2),
    concrete= mat('Concrete',              (0.55, 0.54, 0.52), 0.9),
    water   = mat('Rain_tank',             (0.15, 0.45, 0.75), 0.2, 0, None, 0, 0.5),
    pipe    = mat('Rain_pipe',             (0.20, 0.45, 0.70), 0.4),
    trunk   = mat('Tree_trunk',            (0.30, 0.22, 0.15), 0.9),
    leaf    = mat('Tree_olive',            (0.30, 0.38, 0.18), 0.8),
    context = mat('Context_massing',       (0.70, 0.67, 0.62), 0.9),
    glass   = mat('Car_glass',             (0.05, 0.07, 0.09), 0.05, 0.5),
)
CAR_COLS = [mat('Car_white', (0.9, 0.9, 0.9), 0.25, 0.4), mat('Car_silver', (0.6, 0.62, 0.64), 0.25, 0.7),
            mat('Car_black', (0.04, 0.04, 0.05), 0.25, 0.5), mat('Car_red', (0.5, 0.05, 0.05), 0.25, 0.4),
            mat('Car_blue', (0.08, 0.15, 0.35), 0.25, 0.5), mat('Car_beige', (0.65, 0.58, 0.45), 0.3, 0.3)]

class MB:
    """mesh builder: collect quads/boxes then make one object"""
    def __init__(s): s.v = []; s.f = []
    def face(s, pts):
        i = len(s.v); s.v += [tuple(p) for p in pts]; s.f.append(tuple(range(i, i + len(pts))))
    def hexa(s, c):   # 8 corners: bottom 0-3 ccw, top 4-7
        i = len(s.v); s.v += [tuple(p) for p in c]
        for q in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            s.f.append(tuple(i + k for k in q))
    def box(s, x0, y0, z0, x1, y1, z1):
        s.hexa([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)])
    def poly(s, pts, z0, z1):
        if sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))) < 0: pts = pts[::-1]
        n = len(pts); i = len(s.v)
        s.v += [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
        s.f.append(tuple(i + k for k in range(n))[::-1]); s.f.append(tuple(i + n + k for k in range(n)))
        for k in range(n):
            a, b = k, (k + 1) % n
            s.f.append((i + a, i + b, i + n + b, i + n + a))
    def obj(s, name, material, collection, parent):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.validate(); me.update()
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], quad_method='BEAUTY', ngon_method='BEAUTY')
        
        if all(e.is_manifold for e in bm.edges): bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free(); me.update()
        o = bpy.data.objects.new(name, me); o.data.materials.append(material)
        collection.objects.link(o); o.parent = parent
        try: o.data.shade_flat()
        except Exception: pass
        return o

def cyl(name, p0, p1, r, material, collection, parent, seg=24):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.data.materials.append(material); collection.objects.link(o); o.parent = parent
    o.location = (p0 + p1) / 2; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    try: o.data.shade_smooth()
    except Exception: pass
    return o

def text(name, body, loc, rotz, size, material, collection, parent, flat=True):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    o = bpy.data.objects.new(name, cu); o.data.materials.append(material); collection.objects.link(o); o.parent = parent
    o.location = loc; o.rotation_euler = (0 if flat else math.pi / 2, 0, rotz)
    return o

# ---------------- frames & collections ----------------
ROOT = bpy.data.objects.new('GARAGE_ROOT', None); scene.collection.objects.link(ROOT)
ROOT.rotation_euler = (0, 0, math.radians(DATA['ANG'])); ROOT.location = (DATA['RM'][0], DATA['RM'][1], 0)
C_SITE  = coll('01_SITE_GROUND');  C_MARK = coll('02_MARKINGS');  C_STR = coll('03_STRUCTURE')
C_PV    = coll('04_PV_CANOPY');    C_MEP  = coll('05_RAIN_ENERGY_SMART'); C_ACC = coll('06_ACCESS_GATES')
C_LAND  = coll('07_LANDSCAPE');    C_CARS = coll('08_CARS_props');  C_CTX = coll('09_CONTEXT_approximate')
C_BELOW = coll('10_BELOW_GRADE_footings_tank', hide=True); C_CAM = coll('11_CAMERAS_LIGHTS')

yA = DATA['yA']; CS = DATA['CS']; BK = DATA['BK']; LC = DATA['LC']; CD = DATA['CD']
ML, MW, MG = DATA['mod']

# ---------------- 01 site & ground ----------------
g = MB(); g.box(-120, -140, -0.30, 220, 90, -0.006); g.obj('Campus_ground_context', M['campus'], C_SITE, ROOT)
g = MB()
for p in DATA['paved']: g.poly(p, -0.20, 0.0)
g.obj('Paving_permeable_light', M['paver'], C_SITE, ROOT)
g = MB()
for p in DATA['land']: g.poly(p, -0.20, 0.03)
g.obj('Landscape_beds', M['land'], C_LAND, ROOT)
g = MB()
for x0, y0, x1, y1 in DATA['strips']: g.box(x0, y0, 0.0, x1, y1, 0.012)
g.obj('Column_head_strips', M['strip'], C_SITE, ROOT)

# ---------------- row frame helpers ----------------
UDIR = {'north': (0, -1), 'south': (0, 1), 'west': (1, 0), 'east': (-1, 0), 'arm': (1, 0)}
def frame(row):
    """returns f(u, v, z) -> design-frame xyz.  u: from column line towards canopy tip; v: along row"""
    ux, uy = UDIR[row['row']]; cl = row['cline']
    if row['horiz']: return lambda u, v, z: (v, cl + uy * u, z)
    return lambda u, v, z: (cl + ux * u, v, z)

def tos(row):   # top of rafter as function of u
    t = math.tan(math.radians(DATA['tilt'][row['row']])); hv = H_RAFTER / math.cos(math.radians(DATA['tilt'][row['row']]))
    zc = COL_TOP[row['row']] + hv; s = -t if HIGH_AT_COL[row['row']] else t
    return (lambda u: zc + s * u), hv

def stall_frame(st):
    """stall -> (row, u0 head, v0, v1); u measured from column line"""
    x0, y0, x1, y1 = st['b']; r = st['row']
    rr = next(rw for rw in DATA['rows'] if rw['row'] == r and rw['v0'] - 0.01 <= ((x0 + x1) / 2 if rw['horiz'] else (y0 + y1) / 2) <= rw['v1'] + 0.01)
    if rr['horiz']: v0, v1 = x0, x1
    else: v0, v1 = y0, y1
    return rr, v0, v1

# ---------------- 02 markings ----------------
lines = MB(); evp = MB(); stops = MB(); seen_lines = set()
for st in DATA['stalls']:
    rr, v0, v1 = stall_frame(st); f = frame(rr); u0, u1 = CS / 2, CS / 2 + 4.8
    for vv in (v0, v1):
        for off in (-0.12, 0.12):
            key = (rr['row'], round(vv + off, 3))
            if key in seen_lines: continue
            seen_lines.add(key)
            a = f(u0, vv + off - 0.05, 0.0); b = f(u1, vv + off + 0.05, 0.0)
            x0_, x1_, y0_, y1_ = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            lines.face([(x0_, y0_, 0.004), (x1_, y0_, 0.004), (x1_, y1_, 0.004), (x0_, y1_, 0.004)])
    if st['ev']:
        a = f(u0, v0 + 0.2, 0); b = f(u1, v1 - 0.2, 0); x0_, x1_, y0_, y1_ = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        evp.face([(x0_, y0_, 0.003), (x1_, y0_, 0.003), (x1_, y1_, 0.003), (x0_, y1_, 0.003)])
    vm = (v0 + v1) / 2; a = f(u0 + 0.78, vm - 0.8, 0); b = f(u0 + 0.93, vm + 0.8, 0)
    stops.box(min(a[0], b[0]), min(a[1], b[1]), 0.0, max(a[0], b[0]), max(a[1], b[1]), 0.12)
    # stall number painted near aisle end, readable from aisle
    ux, uy = UDIR[rr['row']]; rot = math.atan2(uy, ux) - math.pi / 2 + math.pi
    text('No_' + st['id'], st['id'] + ('\nEV' if st['ev'] else ''), f(u1 - 0.7, vm, 0.008), rot, 0.38, M['paint'], C_MARK, ROOT)
lines.obj('Stall_lines_double', M['paint'], C_MARK, ROOT); evp.obj('EV_bays', M['evpaint'], C_MARK, ROOT); stops.obj('Wheel_stops', M['yellow'], C_MARK, ROOT)
# flow arrows (design frame): (x, y, heading_deg)
arrows = MB()
def arrow(x, y, hdg, L=3.0, W=0.9):
    c, s = math.cos(math.radians(hdg)), math.sin(math.radians(hdg))
    pts = [(-L/2, -0.15), (L/2 - 0.9, -0.15), (L/2 - 0.9, -W/2), (L/2, 0), (L/2 - 0.9, W/2), (L/2 - 0.9, 0.15), (-L/2, 0.15)]
    arrows.poly([(x + px * c - py * s, y + px * s + py * c) for px, py in pts], 0.0, 0.006)
for a_ in [(8.2, -12, -90), (8.2, -18, -90), (20, -29.6, 0), (45, -29.6, 0), (75, -29.6, 0), (30, -27.4, 180), (60, -27.4, 180), (86, -27.4, 180),
           (41.6, -40, -90), (44.6, -44, 90), (8.6, -36, -90), (8.7, -44.5, -90)]:
    arrow(*a_)
arrows.obj('Flow_arrows', M['paint'], C_MARK, ROOT)
text('Paint_REVERSE_PARK', 'REVERSE PARKING', (8.2, -9.6, 0.008), math.pi / 2, 0.55, M['paint'], C_MARK, ROOT)

# ---------------- 03 structure + 04 PV + 05 MEP ----------------
colmap = {c['id']: c for c in DATA['cols']}
for rr in DATA['rows']:
    f = frame(rr); z, hv = tos(rr); name = f"{rr['row']}{rr['seg']}"
    v0, v1 = rr['v0'], rr['v1']; ua, ub = -BK, LC
    raf = MB(); pur = MB(); pv = MB(); gut = MB(); leds = MB()
    # columns, cap plates, impact sleeves
    for vc, cid in zip(rr['vcols'], rr['ids']):
        base = f(0, vc, 0); top = f(0, vc, COL_TOP[rr['row']])
        o = cyl('COL_' + cid, base, top, COL_R, M['steel'], C_STR, ROOT); o['section'] = 'CHS 406.4x10 S355'
        cyl('COL_' + cid + '_impact', base, f(0, vc, 1.0), COL_R + 0.004, M['yellow'], C_STR, ROOT)
        a = f(-0.30, vc - 0.30, 0); b = f(0.30, vc + 0.30, 0); zt = COL_TOP[rr['row']]
        raf.box(min(a[0], b[0]), min(a[1], b[1]), zt - 0.03, max(a[0], b[0]), max(a[1], b[1]), zt)
        # IPE 330 rafter (3 plates) following slope
        for (dv, w, top_off, dep) in ((0, 0.16, 0, 0.0115), (0, 0.0075, 0.0115, H_RAFTER - 0.023), (0, 0.16, H_RAFTER - 0.0115, 0.0115)):
            pts = []
            for (uu, vv) in ((ua, vc - w/2), (ub, vc - w/2), (ub, vc + w/2), (ua, vc + w/2)):
                pts.append((uu, vv))
            c8 = [f(uu, vv, z(uu) - top_off - dep) for uu, vv in pts] + [f(uu, vv, z(uu) - top_off) for uu, vv in pts]
            raf.hexa(c8)
        # haunch / knee plate under rafter near column (towards tip)
        hp = [f(0.21, vc - 0.01, z(0.21) - hv), f(0.75, vc - 0.01, z(0.75) - hv), f(0.21, vc - 0.01, z(0.21) - hv - 0.45),
              f(0.21, vc + 0.01, z(0.21) - hv), f(0.75, vc + 0.01, z(0.75) - hv), f(0.21, vc + 0.01, z(0.21) - hv - 0.45)]
        raf.face([hp[0], hp[1], hp[2]]); raf.face([hp[3], hp[5], hp[4]])
        # north row: rain pipe under rafter tip -> column (1% fall)
        if rr['row'] == 'north':
            cyl('RainPipe_' + cid, f(LC - 0.1, vc + 0.12, z(LC) - hv - 0.12), f(0.25, vc + 0.12, z(LC) - hv - 0.12 - 0.01 * (LC - 0.35)), 0.055, M['pipe'], C_MEP, ROOT, 12)
        if cid in DATA['ev_cols']:
            for side in ((-1, 1) if cid != 'S1' else (1,)):
                a = f(0.22, vc + side * 0.45 - 0.2, 1.0); b = f(0.42, vc + side * 0.45 + 0.2, 1.65)
                g = MB(); g.box(min(a[0], b[0]), min(a[1], b[1]), 1.0, max(a[0], b[0]), max(a[1], b[1]), 1.65); g.obj(f'EV_charger_{cid}_{side}', M['charger'], C_MEP, ROOT)
    raf.obj('Rafters_IPE330_' + name, M['steel'], C_STR, ROOT)
    # purlins (6) along the row, horizontal, sitting on rafters
    for i in range(6):
        uu = ua + 0.12 + i * (CD - 0.24) / 5
        c8 = [f(uu - 0.035, v0, z(uu)), f(uu + 0.035, v0, z(uu)), f(uu + 0.035, v1, z(uu)), f(uu - 0.035, v1, z(uu))]
        c8 += [(p[0], p[1], p[2] + PURLIN_H) for p in c8]
        pur.hexa(c8)
    pur.obj('Purlins_Z200_' + name, M['galv'], C_STR, ROOT)
    # PV modules: 5 across u (landscape), n along v
    n = int((v1 - v0 + MG) // (ML + MG)); off = ((v1 - v0) - (n * (ML + MG) - MG)) / 2
    zb = lambda uu: z(uu) + PURLIN_H + RAIL_H
    for i in range(n):
        va = v0 + off + i * (ML + MG); vb = va + ML
        for j in range(5):
            u_0 = ua + j * (MW + MG); u_1 = u_0 + MW
            q = [(u_0, va), (u_1, va), (u_1, vb), (u_0, vb)]
            pv.hexa([f(uu, vv, zb(uu)) for uu, vv in q] + [f(uu, vv, zb(uu) + MOD_T) for uu, vv in q])
    o = pv.obj('PV_modules_' + name, M['pv'], C_PV, ROOT); o['modules'] = n * 5
    # gutter on the low edge
    ug = LC if HIGH_AT_COL[rr['row']] else ua
    if HIGH_AT_COL[rr['row']]: zt_ = z(ug) - hv; zb_ = zt_ - 0.18
    else: zt_ = z(ug) + 0.02; zb_ = zt_ - 0.18
    c8 = [f(ug - 0.1, v0, zb_), f(ug + 0.1, v0, zb_), f(ug + 0.1, v1, zb_), f(ug - 0.1, v1, zb_)]
    gut.hexa(c8 + [(p[0], p[1], zt_) for p in c8]); gut.obj('Gutter_' + name, M['galv'], C_MEP, ROOT)

# per-stall LED luminaire + occupancy indicator (under canopy)
occupied = {}
for st in DATA['stalls']:
    rr, v0, v1 = stall_frame(st); f = frame(rr); z, hv = tos(rr); vm = (v0 + v1) / 2
    occ = random.random() < CAR_FILL and ADD_CARS; occupied[st['id']] = occ
    led = MB(); uu = 2.6
    c8 = [f(uu - 0.04, vm - 0.6, z(uu) - 0.10), f(uu + 0.04, vm - 0.6, z(uu) - 0.10), f(uu + 0.04, vm + 0.6, z(uu) - 0.10), f(uu - 0.04, vm + 0.6, z(uu) - 0.10)]
    led.hexa(c8 + [(p[0], p[1], p[2] + 0.05) for p in c8]); led.obj('LED_' + st['id'], M['led'], C_MEP, ROOT)
    mt = M['ind_r'] if occ else (M['ind_b'] if st['ev'] else M['ind_g'])
    p = f(LC - 0.2, vm, z(LC - 0.2) - hv - 0.12)
    s = bpy.data.meshes.new('ind'); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.07); bm.to_mesh(s); bm.free()
    o = bpy.data.objects.new('Indicator_' + st['id'], s); o.data.materials.append(mt); C_MEP.objects.link(o); o.parent = ROOT; o.location = p

# ---------------- 06 access: gates, LPR, display ----------------
gy = DATA['gate_y']
def barrier(name, x_post, x_end, y):
    g = MB(); g.box(x_post - 0.2, y - 0.2, 0, x_post + 0.2, y + 0.2, 1.1); g.obj(name + '_cabinet', M['dark'], C_ACC, ROOT)
    cyl(name + '_boom', (x_post + 0.2, y, 0.95), (x_end, y, 0.95), 0.05, M['boom'], C_ACC, ROOT, 12)
    cyl(name + '_LPR_pole', (x_post, y + 0.6, 0), (x_post, y + 0.6, 2.6), 0.05, M['dark'], C_ACC, ROOT, 12)
    g = MB(); g.box(x_post - 0.08, y + 0.6, 2.45, x_post + 0.08, y + 0.95, 2.6); g.obj(name + '_LPR_camera', M['dark'], C_ACC, ROOT)
barrier('Entry_barrier', 5.3, 10.8, gy)
g = MB(); g.box(0.2, gy - 0.25, 0, 5.1, gy + 0.25, 0.6); g.obj('Entry_planter_kerb', M['concrete'], C_ACC, ROOT)
barrier('Exit_barrier', 6.75, 10.45, -40.0)
cyl('Display_post', (2.0, gy + 2.5, 0), (2.0, gy + 2.5, 2.2), 0.06, M['dark'], C_ACC, ROOT, 12)
g = MB(); g.box(1.2, gy + 2.45, 2.2, 2.8, gy + 2.55, 3.1); g.obj('Display_FREE_SPACES', M['dark'], C_ACC, ROOT)
t = text('Display_text', 'FREE  23', (2.0, gy + 2.62, 2.65), math.pi, 0.35, M['screen'], C_ACC, ROOT, flat=False)

# ---------------- 05 equipment: container, tank cover ----------------
x0, y0, x1, y1 = DATA['container']
g = MB(); g.box(x0, y0, 0, x1, y1, 2.59); g.obj('BESS_inverter_container_20ft', M['contain'], C_MEP, ROOT)
g = MB(); g.box(x0, y1 - 0.02, 0, x1, y1 + 0.03, 2.65); g.obj('BESS_EI120_wall_stall_side', M['concrete'], C_MEP, ROOT)
text('BESS_label', 'BESS / INVERTERS', ((x0 + x1) / 2, y0 - 0.04, 1.8), 0, 0.3, M['dark'], C_MEP, ROOT, flat=False)
tx0, ty0, tx1, ty1 = DATA['tank']
cyl('RainTank_manhole', ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 0.0), ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 0.04), 0.35, M['galv'], C_MEP, ROOT)
g = MB(); g.box(tx0, ty0, -2.30, tx1, ty1, -0.30); g.obj('RainTank_UG_approx_30m3', M['water'], C_BELOW, ROOT)
g = MB()
for c in DATA['cols']:
    x, y = c['x'], c['y']; r = c['row']
    fb = {'north': (x - 0.7, y + 0.25 - 2.4, x + 0.7, y + 0.25), 'south': (x - 0.7, y - 0.25, x + 0.7, y - 0.25 + 2.4),
          'west': (x - 0.25, y - 0.7, x - 0.25 + 2.4, y + 0.7), 'arm': (x - 0.25, y - 0.7, x - 0.25 + 2.4, y + 0.7),
          'east': (x + 0.25 - 2.4, y - 0.7, x + 0.25, y + 0.7)}[r]
    g.box(fb[0], fb[1], -1.10, fb[2], fb[3], -0.30); g.box(x - 0.4, y - 0.4, -0.30, x + 0.4, y + 0.4, -0.02)
g.obj('Footings_eccentric_pads', M['concrete'], C_BELOW, ROOT)

# ---------------- 07 trees ----------------
if ADD_TREES:
    for i, (x, y, s) in enumerate(DATA['trees']):
        if y > DATA['gate_y'] - 1.0 and x < 11.5: continue   # keep sight line to entry display / LPR clear
        cyl(f'Tree_{i}_trunk', (x, y, 0), (x, y, 2.2 * s), 0.12 * s, M['trunk'], C_LAND, ROOT, 10)
        me = bpy.data.meshes.new('crown'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.9 * s); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(f'Tree_{i}_crown', me); o.data.materials.append(M['leaf']); C_LAND.objects.link(o); o.parent = ROOT
        o.location = (x, y, 3.0 * s); o.scale = (1, 1, 0.75)

# ---------------- 08 cars (simple props, reverse parked: nose to aisle) ----------------
def car_mesh(name, L, W, H):
    g = MB(); g.box(-L/2, -W/2, 0.28, L/2, W/2, 0.95)
    g.hexa([(-L/2 + 0.9, -W/2 + 0.12, 0.95), (L/2 - 1.3, -W/2 + 0.12, 0.95), (L/2 - 1.3, W/2 - 0.12, 0.95), (-L/2 + 0.9, W/2 - 0.12, 0.95),
            (-L/2 + 1.2, -W/2 + 0.18, H), (L/2 - 1.8, -W/2 + 0.18, H), (L/2 - 1.8, W/2 - 0.18, H), (-L/2 + 1.2, W/2 - 0.18, H)])
    me = bpy.data.meshes.new(name); me.from_pydata(g.v, [], g.f); me.update(); me.materials.append(CAR_COLS[0]); return me
if ADD_CARS:
    meshes = [car_mesh('car_sedan', 4.70, 1.82, 1.47), car_mesh('car_suv', 4.95, 1.98, 1.90)]
    for st in DATA['stalls']:
        if not occupied[st['id']]: continue
        rr, v0, v1 = stall_frame(st); f = frame(rr); vm = (v0 + v1) / 2
        k = random.random() < 0.4; me = meshes[1 if k else 0]; L = 4.95 if k else 4.70
        uc = CS / 2 - 0.30 + L / 2         # rear bumper 0.30 into head strip
        p = f(uc, vm, 0); ux, uy = UDIR[rr['row']]; hd = math.atan2(uy, ux)
        o = bpy.data.objects.new('Car_' + st['id'], me); C_CARS.objects.link(o)
        o.material_slots[0].link = 'OBJECT'; o.material_slots[0].material = random.choice(CAR_COLS); o.parent = ROOT; o.location = p; o.rotation_euler = (0, 0, hd)
        for wx in (-L/2 + 1.0, L/2 - 1.0):
            for wy in (-0.80, 0.80):
                c, s_ = math.cos(hd), math.sin(hd)
                cx, cy = p[0] + wx * c - wy * s_, p[1] + wx * s_ + wy * c
                cyl('wheel', (cx - 0.12 * -s_, cy - 0.12 * c, 0.33), (cx + 0.12 * -s_, cy + 0.12 * c, 0.33), 0.33, M['rubber'], C_CARS, ROOT, 16)

# ---------------- 09 context (APPROXIMATE — replace with surveyed buildings) ----------------
if ADD_CONTEXT:
    g = MB(); g.box(11.3, -20.0, 0, 90.0, 22.0, 7.5); g.obj('CTX_big_building_APPROX', M['context'], C_CTX, ROOT)
    g = MB(); g.box(12.5, -44.0, 0, 33.0, -33.0, 4.5); g.obj('CTX_small_building_APPROX', M['context'], C_CTX, ROOT)
    g = MB(); g.box(-24.0, -52.0, 0, 4.5, -31.0, 5.0); g.obj('CTX_continuing_education_APPROX', M['context'], C_CTX, ROOT)

# ---------------- 11 cameras & sun ----------------
def target(name, p):
    e = bpy.data.objects.new(name, None); C_CAM.objects.link(e); e.parent = ROOT; e.location = p; return e
def camera(name, p, tgt, lens=28):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 1000
    o = bpy.data.objects.new(name, cd); C_CAM.objects.link(o); o.parent = ROOT; o.location = p
    c = o.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'; return o
cam1 = camera('CAM_aerial_SSW', (30, -105, 48), target('TGT_center', (48, -30, 0)), 32)
cam2 = camera('CAM_aisle_eye_level', (13.5, -28.6, 1.65), target('TGT_aisle', (80, -28.0, 2.2)), 24)
cam3 = camera('CAM_entry_gate', (6.5, 10.0, 1.7), target('TGT_gate', (8.0, -20.0, 1.6)), 26)
cam4 = camera('CAM_spur_canopy', (43.0, -51.0, 1.7), target('TGT_spur', (43.0, -26.0, 3.0)), 22)
scene.camera = cam1
# sun: Mosul (36.4N) ~ 21 March 10:30 local -> azimuth ~135 deg, altitude ~47 deg (world frame, north = +Y)
ld = bpy.data.lights.new('SUN_Mosul_Mar_1030', 'SUN'); ld.energy = 4.0; ld.angle = math.radians(0.6)
sun = bpy.data.objects.new('SUN_Mosul_Mar_1030', ld); C_CAM.objects.link(sun)
az, alt = math.radians(135), math.radians(47)
to_sun = Vector((math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)))
sun.rotation_mode = 'QUATERNION'; sun.rotation_quaternion = (-to_sun).to_track_quat('-Z', 'Y')
w = scene.world or bpy.data.worlds.new('World'); scene.world = w
try: w.use_nodes = True
except Exception: pass
bg = w.node_tree.nodes.get('Background')
if bg: bg.inputs[0].default_value = (0.55, 0.70, 0.92, 1); bg.inputs[1].default_value = 0.9
try: scene.view_settings.view_transform = 'AgX'
except Exception: pass
print('SUSTAINABLE GARAGE model built:', len(DATA['stalls']), 'stalls,', len(DATA['cols']), 'columns')
