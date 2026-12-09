# =============================================================================
#  SUSTAINABLE GARAGE  —  Northern Technical University, Mosul  (Dr. Fares)
#  كراج مستدام — نموذج Blender احترافي (مواد PBR إجرائية + تفاصيل إنشائية)
#
#  Run: Blender 4.2+ / 5.x -> Scripting -> Open -> Run Script   (Cycles recommended)
#  Geometry = engineering package rev P3 (57 stalls = 50 staff + 7 visitor, 32 x CHS406.4,
#  IPE330, Z200, 325 PV modules, 6 canopies CN/CS-1/CS-2/CW/CE/CV per drawings C-01..C-05,
#  levels per sheet S-03; single entrance at the west end). Units m, north = +Y.
#  All objects are children of "GARAGE_ROOT".
#  Cars: none are added (ADD_CARS = False). Empties "CAR_SLOT_xxx" mark every stall
#  (stall centre + heading) so you can drop in your own car models.
# =============================================================================
import bpy, bmesh, math, json, random
from mathutils import Vector

# ---------------- PARAMETERS ----------------
H_R = 0.33; TF = 0.0115; TW = 0.0075; BF = 0.16        # IPE 330
PUR_H, PUR_B, PUR_L, PUR_T = 0.20, 0.065, 0.020, 0.002 # Z200x65x20x2
MOD_T = 0.035                                          # module incl. frame
COL_R = 0.2032                                         # CHS 406.4
COL_TOP = {'north': 4.265, 'south': 3.00, 'west': 3.00, 'east': 3.00, 'arm': 3.00}
HIGH_AT_COL = {'north': True, 'south': False, 'west': False, 'east': False, 'arm': False}
STEEL_COLOUR = (0.80, 0.81, 0.82)     # RAL 9006 white-aluminium powder coat
FASCIA_COLOUR = (0.055, 0.06, 0.065)  # RAL 7016 anthracite
NIGHT = False                         # True = night scene (LEDs, indicators, display)
ADD_CONTEXT = True                    # APPROXIMATE neighbouring buildings / roads
SAMPLES = 128
ADD_CARS = False                      # high-poly cars from the 'cars' folder next to this script / .blend
CAR_FILL = 0.68                       # share of occupied stalls
CARS_DIR = r''                        # leave empty = auto ('cars' folder beside the .blend or the script)
SEED = 3
DATA = json.loads(r'''{"ev_ped": [[54.08, -36.6, "north"]], "ev_db": [51.65, -40.25, 52.15, -39.0], "road": [[[10.94, -47.54], [10.33, -32.36], [11.04, -32.336], [11.04, -0.08], [0.0, 0.0], [0.003, -1.199], [5.371, -1.199], [5.371, -20.801], [0.054, -20.801], [0.06, -22.96], [1.25, -22.78], [1.83, -29.92], [6.02, -29.53], [6.89, -48.03]]], "island": [15.2, 18.6, -28.8, -27.8], "planter": [13.8, 22.9, -24.5, -20.25], "gate_x": 17.5, "entry_lane": [-32.05, -28.8], "exit_lane": [-27.8, -24.5], "drive": [[[40.08, -55.872], [46.08, -56.886], [46.08, -31.55], [88.349, -31.55], [91.153, -25.55], [23.1, -25.55], [23.1, -20.25], [22.9, -20.25], [22.9, -24.5], [13.8, -24.5], [13.8, -20.25], [11.041, -20.25], [11.041, -32.336], [23.1, -31.934], [23.1, -31.55], [40.08, -31.55]]], "pad": [[[51.6, -41.6], [58.155, -41.6], [58.9, -38.972], [58.9, -38.0], [51.6, -38.0]]], "bed": [[[91.058, -25.399], [93.394, -20.4], [90.851, -20.4], [90.851, -25.399]], [[46.231, -56.759], [49.25, -57.269], [52.703, -44.207], [56.946, -45.318], [58.042, -41.451], [51.929, -41.433], [51.874, -41.384], [51.849, -41.304], [51.849, -38.296], [51.874, -38.216], [51.996, -38.149], [58.529, -38.152], [58.617, -38.204], [58.65, -38.285], [58.651, -39.3], [59.303, -37.001], [51.531, -37.001], [51.525, -47.294], [51.476, -47.367], [51.384, -47.401], [46.231, -47.401]], [[59.631, -35.842], [60.087, -34.234], [68.529, -36.655], [68.529, -31.701], [59.631, -31.701]], [[69.737, -37.001], [83.758, -41.021], [88.113, -31.701], [84.431, -31.701], [84.431, -36.854], [84.397, -36.946], [84.324, -36.995]], [[25.591, -31.701], [23.251, -31.701], [23.251, -31.779]], [[34.174, -31.701], [34.629, -46.485], [34.629, -31.701]], [[36.416, -55.101], [39.929, -55.695], [39.929, -55.101]], [[22.749, -20.4], [13.951, -20.4], [13.951, -24.349], [22.749, -24.349]]], "kerbs": [[11.041, -0.08, 11.041, -19.242], [11.041, -19.242, 11.06, -0.08], [34.74, -54.97, 40.079, -55.872], [40.079, -55.872, 40.079, -54.951], [40.079, -54.951, 34.779, -54.95], [34.779, -54.95, 34.779, -31.551], [34.779, -31.551, 23.101, -31.551], [23.101, -31.551, 23.101, -31.934], [23.101, -31.934, 34.02, -31.57], [34.02, -31.57, 34.74, -54.97], [57.05, -45.5, 58.24, -41.301], [58.24, -41.301, 52.0, -41.301], [52.0, -41.301, 51.999, -38.3], [51.999, -38.3, 58.5, -38.299], [58.5, -38.299, 58.501, -40.38], [58.501, -40.38, 60.19, -34.42], [60.19, -34.42, 83.84, -41.2], [83.84, -41.2, 88.349, -31.551], [88.349, -31.551, 84.281, -31.551], [84.281, -31.551, 84.28, -36.851], [84.28, -36.851, 68.68, -36.851], [68.68, -36.851, 68.679, -31.551], [68.679, -31.551, 59.481, -31.551], [59.481, -31.551, 59.481, -36.851], [59.481, -36.851, 51.381, -36.851], [51.381, -36.851, 51.381, -47.25], [51.381, -47.25, 46.081, -47.251], [46.081, -47.251, 46.081, -56.886], [46.081, -56.886, 49.36, -57.44], [49.36, -57.44, 52.81, -44.39], [52.81, -44.39, 57.05, -45.5], [93.63, -20.25, 90.701, -20.25], [90.701, -20.25, 90.701, -25.549], [90.701, -25.549, 91.154, -25.549], [91.154, -25.549, 93.63, -20.25], [22.899, -20.25, 13.801, -20.25], [13.801, -20.25, 13.801, -24.499], [13.801, -24.499, 22.899, -24.499], [22.899, -24.499, 22.899, -20.25]], "ANG": -12.494645437728519, "RM": [4.912000000000001, 66.76199999999999], "site": [[[11.06, -0.08], [0.0, 0.0], [0.06, -22.96], [1.25, -22.78], [1.83, -29.92], [6.02, -29.53], [6.89, -48.03], [10.94, -47.54], [10.33, -32.36], [34.02, -31.57], [34.74, -54.97], [49.36, -57.44], [52.81, -44.39], [57.05, -45.5], [60.19, -34.42], [83.84, -41.2], [93.63, -20.25], [11.04, -20.25]]], "land": [[[11.06, -0.08], [11.041, -0.08], [11.041, -19.242]], [[34.74, -54.97], [40.079, -55.872], [40.079, -54.951], [34.779, -54.95], [34.779, -31.551], [23.101, -31.551], [23.101, -31.934], [34.02, -31.57]], [[57.05, -45.5], [58.24, -41.301], [52.0, -41.301], [51.999, -38.3], [58.5, -38.299], [58.501, -40.38], [60.19, -34.42], [83.84, -41.2], [88.349, -31.551], [84.281, -31.551], [84.28, -36.851], [68.68, -36.851], [68.679, -31.551], [59.481, -31.551], [59.481, -36.851], [51.381, -36.851], [51.381, -47.25], [46.081, -47.251], [46.081, -56.886], [49.36, -57.44], [52.81, -44.39]], [[93.63, -20.25], [90.701, -20.25], [90.701, -25.549], [91.154, -25.549]], [[22.899, -20.25], [13.801, -20.25], [13.801, -24.499], [22.899, -24.499]]], "paved": [[[34.78, -54.95], [40.08, -54.95], [40.08, -55.872], [46.08, -56.886], [46.08, -47.25], [51.38, -47.25], [51.38, -36.85], [59.48, -36.85], [59.48, -31.55], [68.68, -31.55], [68.68, -36.85], [84.28, -36.85], [84.28, -31.55], [88.349, -31.55], [91.153, -25.55], [90.7, -25.55], [90.7, -20.25], [22.9, -20.25], [22.9, -24.5], [13.8, -24.5], [13.8, -20.25], [11.04, -20.25], [11.04, -0.08], [0.0, 0.0], [0.003, -1.199], [5.371, -1.199], [5.371, -20.801], [0.054, -20.801], [0.06, -22.96], [1.25, -22.78], [1.83, -29.92], [6.02, -29.53], [6.89, -48.03], [10.94, -47.54], [10.33, -32.36], [23.1, -31.934], [23.1, -31.55], [34.78, -31.55]], [[0.003, -1.2], [0.054, -20.8], [5.37, -20.8], [5.37, -1.2]], [[58.5, -40.383], [58.5, -38.3], [52.0, -38.3], [52.0, -41.3], [58.24, -41.3]]], "stalls": [{"id": "V01", "row": "arm", "b": [0.57, -4.0, 5.37, -1.2], "ev": false, "visitor": true}, {"id": "V02", "row": "arm", "b": [0.57, -6.8, 5.37, -4.0], "ev": false, "visitor": true}, {"id": "V03", "row": "arm", "b": [0.57, -9.6, 5.37, -6.8], "ev": false, "visitor": true}, {"id": "V04", "row": "arm", "b": [0.57, -12.4, 5.37, -9.6], "ev": false, "visitor": true}, {"id": "V05", "row": "arm", "b": [0.57, -15.2, 5.37, -12.4], "ev": false, "visitor": true}, {"id": "V06", "row": "arm", "b": [0.57, -18.0, 5.37, -15.2], "ev": false, "visitor": true}, {"id": "V07", "row": "arm", "b": [0.57, -20.8, 5.37, -18.0], "ev": false, "visitor": true}, {"id": "P01", "row": "north", "b": [23.1, -25.55, 25.7, -20.75], "ev": false, "visitor": false}, {"id": "P02", "row": "north", "b": [25.7, -25.55, 28.3, -20.75], "ev": false, "visitor": false}, {"id": "P03", "row": "north", "b": [28.3, -25.55, 30.9, -20.75], "ev": false, "visitor": false}, {"id": "P04", "row": "north", "b": [30.9, -25.55, 33.5, -20.75], "ev": false, "visitor": false}, {"id": "P05", "row": "north", "b": [33.5, -25.55, 36.1, -20.75], "ev": false, "visitor": false}, {"id": "P06", "row": "north", "b": [36.1, -25.55, 38.7, -20.75], "ev": false, "visitor": false}, {"id": "P07", "row": "north", "b": [38.7, -25.55, 41.3, -20.75], "ev": false, "visitor": false}, {"id": "P08", "row": "north", "b": [41.3, -25.55, 43.9, -20.75], "ev": false, "visitor": false}, {"id": "P09", "row": "north", "b": [43.9, -25.55, 46.5, -20.75], "ev": false, "visitor": false}, {"id": "P10", "row": "north", "b": [46.5, -25.55, 49.1, -20.75], "ev": false, "visitor": false}, {"id": "P11", "row": "north", "b": [49.1, -25.55, 51.7, -20.75], "ev": false, "visitor": false}, {"id": "P12", "row": "north", "b": [51.7, -25.55, 54.3, -20.75], "ev": false, "visitor": false}, {"id": "P13", "row": "north", "b": [54.3, -25.55, 56.9, -20.75], "ev": false, "visitor": false}, {"id": "P14", "row": "north", "b": [56.9, -25.55, 59.5, -20.75], "ev": false, "visitor": false}, {"id": "P15", "row": "north", "b": [59.5, -25.55, 62.1, -20.75], "ev": false, "visitor": false}, {"id": "P16", "row": "north", "b": [62.1, -25.55, 64.7, -20.75], "ev": false, "visitor": false}, {"id": "P17", "row": "north", "b": [64.7, -25.55, 67.3, -20.75], "ev": false, "visitor": false}, {"id": "P18", "row": "north", "b": [67.3, -25.55, 69.9, -20.75], "ev": false, "visitor": false}, {"id": "P19", "row": "north", "b": [69.9, -25.55, 72.5, -20.75], "ev": false, "visitor": false}, {"id": "P20", "row": "north", "b": [72.5, -25.55, 75.1, -20.75], "ev": false, "visitor": false}, {"id": "P21", "row": "north", "b": [75.1, -25.55, 77.7, -20.75], "ev": false, "visitor": false}, {"id": "P22", "row": "north", "b": [77.7, -25.55, 80.3, -20.75], "ev": false, "visitor": false}, {"id": "P23", "row": "north", "b": [80.3, -25.55, 82.9, -20.75], "ev": false, "visitor": false}, {"id": "P24", "row": "north", "b": [82.9, -25.55, 85.5, -20.75], "ev": false, "visitor": false}, {"id": "P25", "row": "north", "b": [85.5, -25.55, 88.1, -20.75], "ev": false, "visitor": false}, {"id": "P26", "row": "north", "b": [88.1, -25.55, 90.7, -20.75], "ev": false, "visitor": false}, {"id": "P27", "row": "west", "b": [35.28, -34.15, 40.08, -31.55], "ev": false, "visitor": false}, {"id": "P28", "row": "west", "b": [35.28, -36.75, 40.08, -34.15], "ev": false, "visitor": false}, {"id": "P29", "row": "west", "b": [35.28, -39.35, 40.08, -36.75], "ev": false, "visitor": false}, {"id": "P30", "row": "west", "b": [35.28, -41.95, 40.08, -39.35], "ev": false, "visitor": false}, {"id": "P31", "row": "west", "b": [35.28, -44.55, 40.08, -41.95], "ev": false, "visitor": false}, {"id": "P32", "row": "west", "b": [35.28, -47.15, 40.08, -44.55], "ev": false, "visitor": false}, {"id": "P33", "row": "west", "b": [35.28, -49.75, 40.08, -47.15], "ev": false, "visitor": false}, {"id": "P34", "row": "west", "b": [35.28, -52.35, 40.08, -49.75], "ev": false, "visitor": false}, {"id": "P35", "row": "west", "b": [35.28, -54.95, 40.08, -52.35], "ev": false, "visitor": false}, {"id": "P36", "row": "east", "b": [46.08, -34.25, 50.88, -31.55], "ev": true, "visitor": false}, {"id": "P37", "row": "east", "b": [46.08, -36.85, 50.88, -34.25], "ev": false, "visitor": false}, {"id": "P38", "row": "east", "b": [46.08, -39.45, 50.88, -36.85], "ev": false, "visitor": false}, {"id": "P39", "row": "east", "b": [46.08, -42.05, 50.88, -39.45], "ev": false, "visitor": false}, {"id": "P40", "row": "east", "b": [46.08, -44.65, 50.88, -42.05], "ev": false, "visitor": false}, {"id": "P41", "row": "east", "b": [46.08, -47.25, 50.88, -44.65], "ev": false, "visitor": false}, {"id": "P42", "row": "south", "b": [51.38, -36.35, 54.08, -31.55], "ev": true, "visitor": false}, {"id": "P43", "row": "south", "b": [54.08, -36.35, 56.78, -31.55], "ev": true, "visitor": false}, {"id": "P44", "row": "south", "b": [56.78, -36.35, 59.48, -31.55], "ev": true, "visitor": false}, {"id": "P45", "row": "south", "b": [68.68, -36.35, 71.28, -31.55], "ev": false, "visitor": false}, {"id": "P46", "row": "south", "b": [71.28, -36.35, 73.88, -31.55], "ev": false, "visitor": false}, {"id": "P47", "row": "south", "b": [73.88, -36.35, 76.48, -31.55], "ev": false, "visitor": false}, {"id": "P48", "row": "south", "b": [76.48, -36.35, 79.08, -31.55], "ev": false, "visitor": false}, {"id": "P49", "row": "south", "b": [79.08, -36.35, 81.68, -31.55], "ev": false, "visitor": false}, {"id": "P50", "row": "south", "b": [81.68, -36.35, 84.28, -31.55], "ev": false, "visitor": false}], "strips": [[23.1, -20.75, 25.700000000000003, -20.25], [25.700000000000003, -20.75, 28.300000000000004, -20.25], [28.300000000000004, -20.75, 30.900000000000006, -20.25], [30.900000000000006, -20.75, 33.50000000000001, -20.25], [33.50000000000001, -20.75, 36.10000000000001, -20.25], [36.10000000000001, -20.75, 38.70000000000001, -20.25], [38.70000000000001, -20.75, 41.30000000000001, -20.25], [41.30000000000001, -20.75, 43.90000000000001, -20.25], [43.90000000000001, -20.75, 46.500000000000014, -20.25], [46.500000000000014, -20.75, 49.100000000000016, -20.25], [49.100000000000016, -20.75, 51.70000000000002, -20.25], [51.70000000000002, -20.75, 54.30000000000002, -20.25], [54.30000000000002, -20.75, 56.90000000000002, -20.25], [56.90000000000002, -20.75, 59.50000000000002, -20.25], [59.50000000000002, -20.75, 62.10000000000002, -20.25], [62.10000000000002, -20.75, 64.70000000000002, -20.25], [64.70000000000002, -20.75, 67.30000000000001, -20.25], [67.30000000000001, -20.75, 69.9, -20.25], [69.9, -20.75, 72.5, -20.25], [72.5, -20.75, 75.1, -20.25], [75.1, -20.75, 77.69999999999999, -20.25], [77.69999999999999, -20.75, 80.29999999999998, -20.25], [80.29999999999998, -20.75, 82.89999999999998, -20.25], [82.89999999999998, -20.75, 85.49999999999997, -20.25], [85.49999999999997, -20.75, 88.09999999999997, -20.25], [88.09999999999997, -20.75, 90.69999999999996, -20.25], [51.379999999999995, -36.85, 54.08, -36.35], [54.08, -36.85, 56.78, -36.35], [56.78, -36.85, 59.480000000000004, -36.35], [68.67999999999948, -36.85, 71.27999999999948, -36.35], [71.27999999999948, -36.85, 73.87999999999947, -36.35], [73.87999999999947, -36.85, 76.47999999999946, -36.35], [76.47999999999946, -36.85, 79.07999999999946, -36.35], [79.07999999999946, -36.85, 81.67999999999945, -36.35], [81.67999999999945, -36.85, 84.27999999999945, -36.35], [34.78, -34.15, 35.28, -31.55], [34.78, -36.75, 35.28, -34.15], [34.78, -39.35, 35.28, -36.75], [34.78, -41.95, 35.28, -39.35], [34.78, -44.550000000000004, 35.28, -41.95], [34.78, -47.150000000000006, 35.28, -44.550000000000004], [34.78, -49.75000000000001, 35.28, -47.150000000000006], [34.78, -52.35000000000001, 35.28, -49.75000000000001], [34.78, -54.95000000000001, 35.28, -52.35000000000001], [50.879999999999995, -34.25, 51.379999999999995, -31.55], [50.879999999999995, -36.85, 51.379999999999995, -34.25], [50.879999999999995, -39.45, 51.379999999999995, -36.85], [50.879999999999995, -42.050000000000004, 51.379999999999995, -39.45], [50.879999999999995, -44.650000000000006, 51.379999999999995, -42.050000000000004], [50.879999999999995, -47.25000000000001, 51.379999999999995, -44.650000000000006], [0.0, -4.0, 0.5700000000000001, -1.2], [0.0, -6.8, 0.5700000000000001, -4.0], [0.0, -9.6, 0.5700000000000001, -6.8], [0.0, -12.399999999999999, 0.5700000000000001, -9.6], [0.0, -15.2, 0.5700000000000001, -12.399999999999999], [0.0, -18.0, 0.5700000000000001, -15.2], [0.0, -20.8, 0.5700000000000001, -18.0]], "rows": [{"row": "north", "seg": 0, "horiz": true, "v0": 23.558999999999983, "v1": 90.24099999999999, "cline": -20.5, "vcols": [25.700000000000003, 30.900000000000006, 36.10000000000001, 41.30000000000001, 46.500000000000014, 51.70000000000002, 56.90000000000002, 62.10000000000002, 67.30000000000001, 72.5, 77.69999999999999, 82.89999999999998, 88.09999999999997], "ids": ["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "N9", "N10", "N11", "N12", "N13"]}, {"row": "south", "seg": 0, "horiz": true, "v0": 51.379999999999995, "v1": 58.31399999999999, "cline": -36.6, "vcols": [51.379999999999995, 56.78], "ids": ["S1", "S2"]}, {"row": "south", "seg": 1, "horiz": true, "v0": 68.67999999999948, "v1": 84.80599999999947, "cline": -36.6, "vcols": [71.27999999999948, 76.47999999999946, 81.67999999999945, 84.27999999999945], "ids": ["S3", "S4", "S5", "S6"]}, {"row": "west", "seg": 0, "horiz": false, "v0": -54.76, "v1": -31.740000000000002, "cline": 35.03, "vcols": [-34.15, -39.35, -44.550000000000004, -49.75000000000001, -52.35000000000001], "ids": ["W1", "W2", "W3", "W4", "W5"]}, {"row": "east", "seg": 0, "horiz": false, "v0": -47.676, "v1": -31.55, "cline": 51.129999999999995, "vcols": [-34.25, -39.45, -44.650000000000006, -47.25000000000001], "ids": ["E1", "E2", "E3", "E4"]}, {"row": "arm", "seg": 0, "horiz": false, "v0": -21.922, "v1": -1.2, "cline": 0.32000000000000006, "vcols": [-4.0, -9.6, -15.2, -20.8], "ids": ["V1", "V2", "V3", "V4"]}], "cols": [{"id": "N1", "row": "north", "x": 25.7, "y": -20.5}, {"id": "N2", "row": "north", "x": 30.9, "y": -20.5}, {"id": "N3", "row": "north", "x": 36.1, "y": -20.5}, {"id": "N4", "row": "north", "x": 41.3, "y": -20.5}, {"id": "N5", "row": "north", "x": 46.5, "y": -20.5}, {"id": "N6", "row": "north", "x": 51.7, "y": -20.5}, {"id": "N7", "row": "north", "x": 56.9, "y": -20.5}, {"id": "N8", "row": "north", "x": 62.1, "y": -20.5}, {"id": "N9", "row": "north", "x": 67.3, "y": -20.5}, {"id": "N10", "row": "north", "x": 72.5, "y": -20.5}, {"id": "N11", "row": "north", "x": 77.7, "y": -20.5}, {"id": "N12", "row": "north", "x": 82.9, "y": -20.5}, {"id": "N13", "row": "north", "x": 88.1, "y": -20.5}, {"id": "S1", "row": "south", "x": 51.38, "y": -36.6}, {"id": "S2", "row": "south", "x": 56.78, "y": -36.6}, {"id": "S3", "row": "south", "x": 71.28, "y": -36.6}, {"id": "S4", "row": "south", "x": 76.48, "y": -36.6}, {"id": "S5", "row": "south", "x": 81.68, "y": -36.6}, {"id": "S6", "row": "south", "x": 84.28, "y": -36.6}, {"id": "W1", "row": "west", "x": 35.03, "y": -34.15}, {"id": "W2", "row": "west", "x": 35.03, "y": -39.35}, {"id": "W3", "row": "west", "x": 35.03, "y": -44.55}, {"id": "W4", "row": "west", "x": 35.03, "y": -49.75}, {"id": "W5", "row": "west", "x": 35.03, "y": -52.35}, {"id": "E1", "row": "east", "x": 51.13, "y": -34.25}, {"id": "E2", "row": "east", "x": 51.13, "y": -39.45}, {"id": "E3", "row": "east", "x": 51.13, "y": -44.65}, {"id": "E4", "row": "east", "x": 51.13, "y": -47.25}, {"id": "V1", "row": "arm", "x": 0.32, "y": -4.0}, {"id": "V2", "row": "arm", "x": 0.32, "y": -9.6}, {"id": "V3", "row": "arm", "x": 0.32, "y": -15.2}, {"id": "V4", "row": "arm", "x": 0.32, "y": -20.8}], "yA": [-31.55, -25.55], "spur": [40.08, 46.08], "armx": [0.5700000000000001, 5.37], "gate_y": -8.0, "CS": 0.5, "BK": 0.25, "LC": 5.5, "CD": 5.75, "tilt": {"north": 10, "south": 10, "west": 5, "east": 5, "arm": 5}, "mod": [2.278, 1.134, 0.02], "container": [52.2, -41.04, 58.26, -38.6], "tank": [61.0, -31.2, 68.5, -26.0], "rain": {"T1": {"id": "T1", "box": [61.0, -31.2, 68.5, -26.0], "inner": [7.0, 4.7], "area": 32.9, "top": -0.3, "ceiling": -0.55, "twl": -1.08, "floor": -2.25, "base": -2.55, "usable": 33.6, "to_twl": 38.6, "gross": 55.9}, "T2": {"id": "T2", "box": [0.9, -19.2, 5.1, -16.8], "inner": [3.7, 1.9], "area": 7.03, "top": -0.3, "ceiling": -0.55, "twl": -0.77, "floor": -1.65, "base": -1.95, "usable": 5.1, "to_twl": 6.2, "gross": 7.7}, "FF1": [59.6, -32.9, 60.8, -31.7], "FF2": [67.4, -33.4, 68.4, -32.4], "routes": [{"name": "CN-W", "pts": [[25.7, -20.5], [60.2, -20.5]], "inv": [-0.55, -0.723]}, {"name": "CN-E", "pts": [[88.1, -20.5], [60.2, -20.5]], "inv": [-0.55, -0.723]}, {"name": "A", "pts": [[60.2, -20.5], [60.2, -31.7]], "inv": [-0.723, -0.778]}, {"name": "CW", "pts": [[35.03, -52.35], [35.03, -31.9], [51.13, -31.9], [56.78, -31.9], [59.6, -31.9]], "inv": [-0.55, -0.652, -0.733, -0.761, -0.775]}, {"name": "CE", "pts": [[51.13, -47.25], [51.13, -31.9]], "inv": [-0.55, -0.733]}, {"name": "CS-1", "pts": [[51.38, -36.6], [56.78, -36.6], [56.78, -31.9]], "inv": [-0.55, -0.577, -0.761]}, {"name": "CS-2", "pts": [[84.28, -36.6], [68.9, -36.6], [68.9, -32.9], [68.4, -32.9]], "inv": [-0.55, -0.627, -0.645, -0.648]}, {"name": "CV", "pts": [[0.32, -4.0], [0.32, -18.0], [0.9, -18.0]], "inv": [-0.55, -0.62, -0.623]}], "links": [{"name": "FF-1 \u2192 T1", "pts": [[60.8, -32.3], [61.6, -32.3], [61.6, -31.2]]}, {"name": "FF-2 \u2192 T1", "pts": [[67.9, -32.4], [67.9, -31.2]]}], "overflow": [{"name": "T1 overflow DN150 \u2192 campus storm drain / soakaway (TBC)", "pts": [[68.5, -28.6], [76.0, -28.6]]}, {"name": "T2 overflow DN100 \u2192 campus road gully (TBC)", "pts": [[5.1, -18.6], [6.6, -18.6]]}], "ff1_out": -1.03, "ff2_out": -0.9, "duct": [[57.8, -38.6], [57.8, -33.8], [69.5, -33.8], [69.5, -36.480000000000004], [84.27999999999945, -36.480000000000004]]}, "ev_cols": ["S2", "E1"], "trees": [[47.79, -49.84, 0.84], [81.77, -38.15, 0.96], [47.75, -54.36, 1.08], [91.93, -21.4, 1.11], [19.33, -22.89, 0.96]]}''')

random.seed(SEED)
_occ_rng = random.Random(SEED + 5)
OCC = {st['id']: (_occ_rng.random() < CAR_FILL) and ADD_CARS for st in DATA['stalls']}
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.node_groups):
    for b in list(blk):
        if b.users == 0: blk.remove(b)
sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'

def coll(name, hide=False):
    c = bpy.data.collections.new(name); sc.collection.children.link(c)
    if hide: c.hide_viewport = True; c.hide_render = True
    return c

# =============================================================================
#  MATERIAL LIBRARY (procedural PBR — no external textures needed)
# =============================================================================
def _new(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (900, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.location = (600, 0)
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b
def N(nt, t, x=0, y=0, **kw):
    n = nt.nodes.new(t); n.location = (x, y)
    for k, v in kw.items():
        if k.startswith('in_'): n.inputs[k[3:].replace('_', ' ')].default_value = v
        else: setattr(n, k, v)
    return n
def L(nt, a, b): nt.links.new(a, b)
def ramp(nt, x, y, stops):
    r = N(nt, 'ShaderNodeValToRGB', x, y); e = r.color_ramp
    while len(e.elements) < len(stops): e.elements.new(0.5)
    for el, (p, c) in zip(e.elements, stops):
        el.position = p; el.color = (*c, 1) if len(c) == 3 else c
    return r
def coord(nt, kind='Object', scale=1.0):
    tc = N(nt, 'ShaderNodeTexCoord', -1200, 0); mp = N(nt, 'ShaderNodeMapping', -1000, 0)
    mp.inputs['Scale'].default_value = (scale, scale, scale); L(nt, tc.outputs[kind], mp.inputs['Vector']); return mp.outputs[0]
def setin(b, name, v):
    if name in b.inputs: b.inputs[name].default_value = v
def bump(nt, b, height, strength, dist=0.02):
    bp = N(nt, 'ShaderNodeBump', 400, -400, in_Strength=strength); bp.inputs['Distance'].default_value = dist
    L(nt, height, bp.inputs['Height']); L(nt, bp.outputs[0], b.inputs['Normal']); return bp

def m_asphalt(name, light):
    m, nt, b = _new(name); v = coord(nt)
    agg = N(nt, 'ShaderNodeTexVoronoi', -800, 200, in_Scale=220.0)
    fine = N(nt, 'ShaderNodeTexNoise', -800, -50, in_Scale=60.0, in_Detail=10.0)
    patch = N(nt, 'ShaderNodeTexNoise', -800, -300, in_Scale=0.35, in_Detail=4.0)
    for t in (agg, fine, patch): L(nt, v, t.inputs['Vector'])
    base = (0.105, 0.105, 0.10) if light else (0.045, 0.045, 0.045)
    hi = (0.30, 0.29, 0.27) if light else (0.16, 0.155, 0.15)
    r1 = ramp(nt, -500, 200, [(0.0, hi), (0.18, base), (1.0, base)]); L(nt, agg.outputs['Distance'], r1.inputs[0])
    r2 = ramp(nt, -500, -300, [(0.35, (0.82, 0.82, 0.82)), (0.65, (1, 1, 1))]); L(nt, patch.outputs['Fac'], r2.inputs[0])
    mix = N(nt, 'ShaderNodeMix', 0, 100, data_type='RGBA', blend_type='MULTIPLY'); mix.inputs['Factor'].default_value = 1.0
    L(nt, r1.outputs[0], mix.inputs[6]); L(nt, r2.outputs[0], mix.inputs[7]); L(nt, mix.outputs[2], b.inputs['Base Color'])
    rr = N(nt, 'ShaderNodeMapRange', -200, -150, in_To_Min=0.72, in_To_Max=0.95); L(nt, fine.outputs['Fac'], rr.inputs[0]); L(nt, rr.outputs[0], b.inputs['Roughness'])
    hm = N(nt, 'ShaderNodeMath', 0, -400, operation='ADD'); L(nt, agg.outputs['Distance'], hm.inputs[0]); L(nt, fine.outputs['Fac'], hm.inputs[1])
    bump(nt, b, hm.outputs[0], 0.35, 0.004); return m

def m_pavers(name, c1, c2, joint=(0.30, 0.28, 0.24), w=0.20, h=0.10):
    m, nt, b = _new(name); v = coord(nt)
    br = N(nt, 'ShaderNodeTexBrick', -700, 100, offset=0.5, offset_frequency=2, squash=1.0)
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.006; br.inputs['Mortar Smooth'].default_value = 0.3
    br.inputs['Brick Width'].default_value = w; br.inputs['Row Height'].default_value = h
    br.inputs['Color1'].default_value = (*c1, 1); br.inputs['Color2'].default_value = (*c2, 1); br.inputs['Mortar'].default_value = (*joint, 1)
    br.inputs['Bias'].default_value = 0.0
    nz = N(nt, 'ShaderNodeTexNoise', -700, -200, in_Scale=35.0, in_Detail=8.0)
    for t in (br, nz): L(nt, v, t.inputs['Vector'])
    mix = N(nt, 'ShaderNodeMix', -200, 100, data_type='RGBA', blend_type='OVERLAY'); mix.inputs['Factor'].default_value = 0.25
    L(nt, br.outputs['Color'], mix.inputs[6]); L(nt, nz.outputs['Color'], mix.inputs[7]); L(nt, mix.outputs[2], b.inputs['Base Color'])
    rr = N(nt, 'ShaderNodeMapRange', -200, -150, in_To_Min=0.78, in_To_Max=0.95); L(nt, nz.outputs['Fac'], rr.inputs[0]); L(nt, rr.outputs[0], b.inputs['Roughness'])
    inv = N(nt, 'ShaderNodeMath', 0, -400, operation='SUBTRACT', in_Value=1.0); L(nt, br.outputs['Fac'], inv.inputs[1])
    bump(nt, b, inv.outputs[0], 0.6, 0.01); return m

def m_concrete(name, col=(0.58, 0.57, 0.54), speck=True, rough=0.85):
    m, nt, b = _new(name); v = coord(nt)
    nz = N(nt, 'ShaderNodeTexNoise', -700, 100, in_Scale=6.0, in_Detail=12.0)
    vo = N(nt, 'ShaderNodeTexVoronoi', -700, -150, in_Scale=180.0)
    for t in (nz, vo): L(nt, v, t.inputs['Vector'])
    r = ramp(nt, -400, 100, [(0.3, tuple(c * 0.86 for c in col)), (0.7, tuple(min(1, c * 1.08) for c in col))]); L(nt, nz.outputs['Fac'], r.inputs[0])
    if speck:
        r2 = ramp(nt, -400, -150, [(0.0, (0.35, 0.34, 0.32)), (0.12, (1, 1, 1))]); L(nt, vo.outputs['Distance'], r2.inputs[0])
        mx = N(nt, 'ShaderNodeMix', 0, 50, data_type='RGBA', blend_type='MULTIPLY'); mx.inputs['Factor'].default_value = 0.6
        L(nt, r.outputs[0], mx.inputs[6]); L(nt, r2.outputs[0], mx.inputs[7]); L(nt, mx.outputs[2], b.inputs['Base Color'])
    else: L(nt, r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    bump(nt, b, nz.outputs['Fac'], 0.15, 0.01); return m

def m_paint(name, col, rough=0.55, emis=None):
    m, nt, b = _new(name); v = coord(nt)
    nz = N(nt, 'ShaderNodeTexNoise', -700, 0, in_Scale=12.0, in_Detail=6.0); L(nt, v, nz.inputs['Vector'])
    r = ramp(nt, -400, 0, [(0.35, tuple(c * 0.80 for c in col)), (0.6, col)]); L(nt, nz.outputs['Fac'], r.inputs[0]); L(nt, r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    if emis: setin(b, 'Emission Color', (*emis[0], 1)); setin(b, 'Emission Strength', emis[1])
    return m

def m_metal(name, col, rough=0.35, metallic=1.0, spangle=False, aniso=0.0, coat=0.0):
    m, nt, b = _new(name); v = coord(nt)
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = metallic
    if spangle:
        vo = N(nt, 'ShaderNodeTexVoronoi', -700, -100, in_Scale=40.0); L(nt, v, vo.inputs['Vector'])
        rr = N(nt, 'ShaderNodeMapRange', -300, -100, in_To_Min=rough * 0.6, in_To_Max=rough * 1.4); L(nt, vo.outputs['Distance'], rr.inputs[0]); L(nt, rr.outputs[0], b.inputs['Roughness'])
    else:
        nz = N(nt, 'ShaderNodeTexNoise', -700, -100, in_Scale=30.0, in_Detail=6.0); L(nt, v, nz.inputs['Vector'])
        rr = N(nt, 'ShaderNodeMapRange', -300, -100, in_To_Min=rough * 0.85, in_To_Max=rough * 1.15); L(nt, nz.outputs['Fac'], rr.inputs[0]); L(nt, rr.outputs[0], b.inputs['Roughness'])
    setin(b, 'Anisotropic', aniso); setin(b, 'Coat Weight', coat); setin(b, 'Coat Roughness', 0.08)
    return m

def m_pv(name):
    """bifacial glass-glass module: 12 x 6 half-cut cells, busbars, glass coat"""
    m, nt, b = _new(name)
    tc = N(nt, 'ShaderNodeTexCoord', -1200, 0)
    br = N(nt, 'ShaderNodeTexBrick', -800, 100, offset=0.0, offset_frequency=1, squash=1.0)
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.004; br.inputs['Mortar Smooth'].default_value = 0.0
    br.inputs['Brick Width'].default_value = 1.0 / 12; br.inputs['Row Height'].default_value = 1.0 / 6
    br.inputs['Color1'].default_value = (0.006, 0.009, 0.022, 1); br.inputs['Color2'].default_value = (0.008, 0.012, 0.030, 1)
    br.inputs['Mortar'].default_value = (0.16, 0.17, 0.19, 1)
    wv = N(nt, 'ShaderNodeTexWave', -800, -200, wave_type='BANDS', bands_direction='Y'); wv.inputs['Scale'].default_value = 60.0; wv.inputs['Distortion'].default_value = 0.0
    for t in (br, wv): L(nt, tc.outputs['UV'], t.inputs['Vector'])
    bb = ramp(nt, -500, -200, [(0.0, (0, 0, 0)), (0.93, (0, 0, 0)), (0.97, (1, 1, 1))]); bb.color_ramp.interpolation = 'CONSTANT'
    L(nt, wv.outputs['Fac'], bb.inputs[0])
    mx = N(nt, 'ShaderNodeMix', -100, 100, data_type='RGBA', blend_type='MIX'); mx.inputs[7].default_value = (0.35, 0.37, 0.40, 1)
    mf = N(nt, 'ShaderNodeMath', -300, -100, operation='MULTIPLY', in_Value=0.18); L(nt, bb.outputs[0], mf.inputs[0])
    L(nt, mf.outputs[0], mx.inputs['Factor']); L(nt, br.outputs['Color'], mx.inputs[6]); L(nt, mx.outputs[2], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.22; b.inputs['Metallic'].default_value = 0.2
    setin(b, 'Coat Weight', 0.7); setin(b, 'Coat Roughness', 0.04); setin(b, 'Coat IOR', 1.5); setin(b, 'Specular IOR Level', 0.4)
    return m

def m_stripes(name, c1, c2, scale=4.0, direction='DIAGONAL'):
    m, nt, b = _new(name); v = coord(nt)
    wv = N(nt, 'ShaderNodeTexWave', -700, 0, wave_type='BANDS', bands_direction=direction, wave_profile='SAW'); wv.inputs['Scale'].default_value = scale; wv.inputs['Distortion'].default_value = 0
    L(nt, v, wv.inputs['Vector'])
    r = ramp(nt, -400, 0, [(0.0, c1), (0.5, c2)]); r.color_ramp.interpolation = 'CONSTANT'; L(nt, wv.outputs['Fac'], r.inputs[0]); L(nt, r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.4; return m

def m_gravel(name):
    m, nt, b = _new(name); v = coord(nt)
    vo = N(nt, 'ShaderNodeTexVoronoi', -800, 100, in_Scale=55.0); vo2 = N(nt, 'ShaderNodeTexVoronoi', -800, -150, in_Scale=55.0, feature='F1')
    for t in (vo, vo2): L(nt, v, t.inputs['Vector'])
    r = ramp(nt, -400, 100, [(0.0, (0.36, 0.31, 0.24)), (0.4, (0.50, 0.44, 0.35)), (0.75, (0.30, 0.28, 0.25)), (1.0, (0.58, 0.54, 0.47))])
    L(nt, vo.outputs['Color'], r.inputs[0]); L(nt, r.outputs[0], b.inputs['Base Color'])
    inv = N(nt, 'ShaderNodeMath', -200, -150, operation='SUBTRACT', in_Value=1.0); L(nt, vo2.outputs['Distance'], inv.inputs[1])
    b.inputs['Roughness'].default_value = 0.92; bump(nt, b, inv.outputs[0], 0.9, 0.02); return m

def m_foliage(name, c1, c2):
    m, nt, b = _new(name); v = coord(nt)
    nz = N(nt, 'ShaderNodeTexNoise', -700, 0, in_Scale=3.0, in_Detail=6.0); L(nt, v, nz.inputs['Vector'])
    vo = N(nt, 'ShaderNodeTexVoronoi', -700, -250, in_Scale=25.0); L(nt, v, vo.inputs['Vector'])
    r = ramp(nt, -400, 0, [(0.3, c1), (0.7, c2)]); L(nt, nz.outputs['Fac'], r.inputs[0]); L(nt, r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.7; setin(b, 'Subsurface Weight', 0.15)
    bump(nt, b, vo.outputs['Distance'], 0.8, 0.05); return m

def m_emit(name, col, strength):
    m, nt, b = _new(name); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = 0.3
    setin(b, 'Emission Color', (*col, 1)); setin(b, 'Emission Strength', strength); return m

def m_corrugated(name, col):
    m, nt, b = _new(name); v = coord(nt)
    wv = N(nt, 'ShaderNodeTexWave', -700, 0, wave_type='BANDS', bands_direction='X', wave_profile='SIN'); wv.inputs['Scale'].default_value = 3.6; wv.inputs['Distortion'].default_value = 0
    L(nt, v, wv.inputs['Vector']); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = 0.45; b.inputs['Metallic'].default_value = 0.3
    bump(nt, b, wv.outputs['Fac'], 0.8, 0.03); return m

E = 1.0 if NIGHT else 0.15   # emission scale for day/night
MAT = dict(
    asphalt_light = m_asphalt('Asphalt_high-albedo_cool_pavement', True),
    asphalt_road  = m_asphalt('Asphalt_campus_road', False),
    pavers        = m_pavers('Pavers_permeable_interlocking', (0.50, 0.47, 0.42), (0.43, 0.41, 0.37)),
    strip         = m_concrete('Concrete_exposed_aggregate', (0.62, 0.60, 0.56)),
    kerb          = m_concrete('Kerb_precast', (0.70, 0.69, 0.66), False, 0.8),
    concrete      = m_concrete('Concrete_cast', (0.56, 0.55, 0.52)),
    block         = m_pavers('Concrete_block_EI120', (0.62, 0.61, 0.58), (0.58, 0.57, 0.54), (0.45, 0.44, 0.42), 0.40, 0.20),
    paint         = m_paint('Thermoplastic_white', (0.86, 0.86, 0.83)),
    paint_y       = m_paint('Thermoplastic_yellow', (0.85, 0.62, 0.05)),
    ev            = m_paint('EV_bay_green', (0.08, 0.42, 0.22), 0.6),
    steel         = m_metal('Steel_powdercoat_RAL9006', STEEL_COLOUR, 0.40, 0.12, coat=0.25),
    galv          = m_metal('Steel_hot-dip_galvanised', (0.72, 0.74, 0.76), 0.35, 1.0, spangle=True),
    alu           = m_metal('Aluminium_anodised', (0.80, 0.81, 0.83), 0.28, 1.0, aniso=0.5),
    fascia        = m_metal('ACP_fascia_RAL7016', FASCIA_COLOUR, 0.45, 0.25, coat=0.05),
    darkmetal     = m_metal('Powdercoat_anthracite', (0.06, 0.065, 0.07), 0.4, 0.3),
    pv            = m_pv('PV_bifacial_glass-glass'),
    hazard        = m_stripes('Hazard_yellow_black', (0.90, 0.68, 0.03), (0.03, 0.03, 0.03), 6.0),
    boom          = m_stripes('Boom_red_white', (0.80, 0.05, 0.04), (0.92, 0.92, 0.92), 1.2, 'Y'),
    rubber        = m_paint('Rubber_recycled', (0.035, 0.035, 0.035), 0.9),
    gravel        = m_gravel('Gravel_xeric_mulch'),
    leaf          = m_foliage('Foliage_olive', (0.20, 0.27, 0.12), (0.36, 0.40, 0.20)),
    shrub         = m_foliage('Foliage_shrub', (0.22, 0.30, 0.10), (0.42, 0.45, 0.22)),
    bark          = m_concrete('Bark', (0.30, 0.24, 0.18), False, 0.95),
    soil          = m_concrete('Campus_soil_compacted', (0.30, 0.25, 0.19), True, 0.95),
    plaster       = m_concrete('Plaster_context', (0.62, 0.59, 0.53), False, 0.9),
    container     = m_corrugated('Container_corrugated', (0.84, 0.85, 0.84)),
    glass_dark    = m_metal('Glass_dark', (0.02, 0.02, 0.025), 0.05, 0.0, coat=1.0),
    plastic       = m_paint('Plastic_grey', (0.25, 0.26, 0.27), 0.5),
    led           = m_emit('LED_diffuser_4000K', (1.0, 0.93, 0.82), 12.0 * E),
    ind_g         = m_emit('Indicator_green', (0.1, 1.0, 0.25), 20.0 * E),
    ind_r         = m_emit('Indicator_red', (1.0, 0.08, 0.04), 20.0 * E),
    ind_b         = m_emit('Indicator_blue', (0.1, 0.4, 1.0), 20.0 * E),
    screen        = m_emit('LED_screen_amber', (1.0, 0.55, 0.05), 6.0 + 6.0 * E),
    sign_blue     = m_paint('Sign_blue', (0.02, 0.15, 0.45), 0.4),
    sign_white    = m_emit('Sign_white_retro', (0.95, 0.95, 0.95), 0.6),
    iron          = m_metal('Cast_iron', (0.10, 0.10, 0.10), 0.6, 0.8, spangle=True),
    water         = m_paint('Water_stored_rain', (0.04, 0.22, 0.42), 0.08),
    pvc           = m_paint('PVC-U_SN8_sewer_orange', (0.72, 0.30, 0.07), 0.45),
    duct          = m_paint('PE_power_duct_red', (0.55, 0.05, 0.04), 0.5),
)

# =============================================================================
#  GEOMETRY HELPERS
# =============================================================================
class MB:
    def __init__(s): s.v = []; s.f = []; s.uv = []
    def face(s, pts, uv=None):
        i = len(s.v); s.v += [tuple(p) for p in pts]; s.f.append(tuple(range(i, i + len(pts)))); s.uv.append(uv or [(0, 0)] * len(pts))
    def hexa(s, c, uvtop=None):
        i = len(s.v); s.v += [tuple(p) for p in c]
        for k, q in enumerate(((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))):
            s.f.append(tuple(i + j for j in q))
            s.uv.append(uvtop if (uvtop and k in (0, 1)) else [(0, 0)] * 4)
    def box(s, x0, y0, z0, x1, y1, z1):
        s.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
    def poly(s, pts, z0, z1, top_only=False):
        if sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))) < 0: pts = pts[::-1]
        n = len(pts)
        if top_only: s.face([(x, y, z1) for x, y in pts]); return
        i = len(s.v); s.v += [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
        s.f.append(tuple(i + k for k in range(n))[::-1]); s.uv.append([(0, 0)] * n)
        s.f.append(tuple(i + n + k for k in range(n))); s.uv.append([(0, 0)] * n)
        for k in range(n):
            a, b = k, (k + 1) % n; s.f.append((i + a, i + b, i + n + b, i + n + a)); s.uv.append([(0, 0)] * 4)
    def prism(s, prof3d_a, prof3d_b):
        """two matching closed 3D profiles (lists) -> extruded solid"""
        n = len(prof3d_a); i = len(s.v); s.v += list(prof3d_a) + list(prof3d_b)
        s.f.append(tuple(i + k for k in range(n))[::-1]); s.uv.append([(0, 0)] * n)
        s.f.append(tuple(i + n + k for k in range(n))); s.uv.append([(0, 0)] * n)
        for k in range(n):
            a, b = k, (k + 1) % n; s.f.append((i + a, i + b, i + n + b, i + n + a)); s.uv.append([(0, 0)] * 4)
    def obj(s, name, material, col, bevel=0.0, smooth=False, segs=2):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        uvl = me.uv_layers.new(name='UVMap'); k = 0
        for poly, uvs in zip(me.polygons, s.uv):
            for li, uv in zip(poly.loop_indices, uvs): uvl.data[li].uv = uv
        bm = bmesh.new(); bm.from_mesh(me)
        big = [f for f in bm.faces if len(f.verts) > 4]
        if big: bmesh.ops.triangulate(bm, faces=big, quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(me); bm.free(); me.update()
        o = bpy.data.objects.new(name, me); me.materials.append(material); col.objects.link(o); o.parent = ROOT
        if bevel > 0:
            md = o.modifiers.new('Bevel', 'BEVEL'); md.width = bevel; md.segments = segs; md.limit_method = 'ANGLE'
            try: md.harden_normals = True
            except Exception: pass
        try: (me.shade_smooth if smooth else me.shade_flat)()
        except Exception: pass
        return o

def cyl(name, p0, p1, r, material, col, seg=32, cap=True):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r, radius2=r, depth=d.length); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); me.materials.append(material); col.objects.link(o); o.parent = ROOT
    o.location = (p0 + p1) / 2; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    try: me.shade_smooth()
    except Exception: pass
    return o

def blob(name, loc, radius, scale, material, col, sub=3, jitter=0.18, seed=0):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    rnd = random.Random(seed)
    for v in bm.verts:
        n = v.co.normalized(); k = 1 + jitter * (math.sin(n.x * 7 + seed) * math.cos(n.y * 5 + seed * 2) + rnd.uniform(-0.6, 0.6))
        v.co = v.co * k
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); me.materials.append(material); col.objects.link(o); o.parent = ROOT; o.location = loc; o.scale = scale
    try: me.shade_smooth()
    except Exception: pass
    return o

def text(name, body, loc, rot, size, material, col, extrude=0.0):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = extrude
    o = bpy.data.objects.new(name, cu); cu.materials.append(material); col.objects.link(o); o.parent = ROOT; o.location = loc; o.rotation_euler = rot
    return o

# =============================================================================
#  SCENE STRUCTURE
# =============================================================================
ROOT = bpy.data.objects.new('GARAGE_ROOT', None); sc.collection.objects.link(ROOT)
ROOT.rotation_euler = (0, 0, math.radians(DATA['ANG'])); ROOT.location = (DATA['RM'][0], DATA['RM'][1], 0)
C = {k: coll(k) for k in ('01_GROUND_PAVING', '02_MARKINGS_SIGNAGE', '03_STRUCTURE_STEEL', '04_PV_CANOPY', '05_DRAINAGE_RAIN',
                          '06_ELECTRICAL_SMART', '07_ACCESS_CONTROL', '08_LANDSCAPE', '09_CONTEXT_approximate')}
C['cars'] = coll('08_CAR_SLOTS_add_your_cars'); C['below'] = coll('10_BELOW_GRADE_rain_tanks_pipes'); C['cam'] = coll('11_CAMERAS_LIGHTS')
yA = DATA['yA']; CS = DATA['CS']; BK = DATA['BK']; LC = DATA['LC']; CD = DATA['CD']; ML, MW, MG = DATA['mod']
UDIR = {'north': (0, -1), 'south': (0, 1), 'west': (1, 0), 'east': (-1, 0), 'arm': (1, 0)}
def frame(row):
    ux, uy = UDIR[row['row']]; cl = row['cline']
    if row['horiz']: return lambda u, v, z: (v, cl + uy * u, z)
    return lambda u, v, z: (cl + ux * u, v, z)
def tos(row):
    t = math.tan(math.radians(DATA['tilt'][row['row']])); hv = H_R / math.cos(math.radians(DATA['tilt'][row['row']]))
    zc = COL_TOP[row['row']] + hv; s = -t if HIGH_AT_COL[row['row']] else t
    return (lambda u: zc + s * u), hv
def stall_row(st):
    x0, y0, x1, y1 = st['b']
    rr = next(rw for rw in DATA['rows'] if rw['row'] == st['row'] and rw['v0'] - 0.01 <= ((x0 + x1) / 2 if rw['horiz'] else (y0 + y1) / 2) <= rw['v1'] + 0.01)
    v0, v1 = (x0, x1) if rr['horiz'] else (y0, y1)
    return rr, v0, v1
def heading(rr):
    ux, uy = UDIR[rr['row']]; return math.atan2(uy, ux)

# =============================================================================
#  01 GROUND & PAVING
# =============================================================================
g = MB(); g.box(-160, -170, -0.40, 260, 120, -0.012); g.obj('Campus_ground', MAT['soil'], C['01_GROUND_PAVING'])
g = MB()
for p in DATA['road']: g.poly(p, -0.25, 0.0)
g.obj('Campus_road_existing', MAT['asphalt_road'], C['01_GROUND_PAVING'])
rl = MB()
for (xa, ya, xb, yb) in ((8.20, -1.0, 8.20, -21.5), (8.55, -31.0, 8.80, -47.0)):     # dashed centre lines
    n_ = int(abs(yb - ya) // 3.0)
    for k in range(n_):
        t0 = k * 3.0 / abs(yb - ya); t1 = (k * 3.0 + 1.5) / abs(yb - ya)
        x0_, y0_ = xa + (xb - xa) * t0, ya + (yb - ya) * t0; x1_, y1_ = xa + (xb - xa) * t1, ya + (yb - ya) * t1
        rl.face([(x0_ - 0.06, y0_, 0.003), (x0_ + 0.06, y0_, 0.003), (x1_ + 0.06, y1_, 0.003), (x1_ - 0.06, y1_, 0.003)])
rl.obj('Road_centre_line', MAT['paint'], C['02_MARKINGS_SIGNAGE'])
g = MB()
for p in DATA['drive']: g.poly(p, -0.25, 0.0)
g.obj('Drive_aisles_asphalt_cool', MAT['asphalt_light'], C['01_GROUND_PAVING'])
g = MB()
for st in DATA['stalls']:
    x0, y0, x1, y1 = st['b']; g.box(x0, y0, -0.25, x1, y1, 0.0)
g.obj('Stalls_permeable_pavers', MAT['pavers'], C['01_GROUND_PAVING'])
g = MB()
for x0, y0, x1, y1 in DATA['strips']: g.box(x0, y0, -0.25, x1, y1, 0.01)
g.obj('Column_strips_concrete', MAT['strip'], C['01_GROUND_PAVING'])
g = MB()
for p in DATA['pad']: g.poly(p, -0.25, 0.02)
g.obj('Equipment_pad_concrete', MAT['concrete'], C['01_GROUND_PAVING'])
g = MB()
for p in DATA['land']: g.poly(p, -0.25, -0.03)
g.obj('Planting_beds_base', MAT['soil'], C['08_LANDSCAPE'])
g = MB()
for p in DATA['bed']: g.poly(p, -0.10, 0.06)
g.obj('Gravel_mulch_xeric', MAT['gravel'], C['08_LANDSCAPE'])
g = MB()      # precast kerbs 150 x 250, top +0.12, set inside the bed edge
for x0, y0, x1, y1 in DATA['kerbs']:
    dx, dy = x1 - x0, y1 - y0; Ln = math.hypot(dx, dy); nx, ny = -dy / Ln, dx / Ln
    c = [(x0, y0), (x1, y1), (x1 + nx * 0.15, y1 + ny * 0.15), (x0 + nx * 0.15, y0 + ny * 0.15)]
    g.poly(c, -0.13, 0.12)
g.obj('Kerbs_precast_150', MAT['kerb'], C['08_LANDSCAPE'], bevel=0.012)
# trench drains with galvanised grating (entry & exit)
xd, ya_, yb_ = 12.2, DATA['entry_lane'][0] + 0.05, DATA['exit_lane'][1] - 0.05
g = MB(); g.box(xd - 0.1, ya_, -0.02, xd + 0.1, yb_, 0.003); g.obj('Trench_drain_entrance', MAT['iron'], C['05_DRAINAGE_RAIN'])
g = MB(); k = ya_ + 0.03
while k < yb_ - 0.02: g.box(xd - 0.09, k, 0.0, xd + 0.09, k + 0.012, 0.006); k += 0.035
g.obj('Trench_drain_entrance_bars', MAT['galv'], C['05_DRAINAGE_RAIN'])

# =============================================================================
#  02 MARKINGS & WAYFINDING
# =============================================================================
lines = MB(); evp = MB(); stops_ = MB(); stopy = MB(); seen = set()
for st in DATA['stalls']:
    rr, v0, v1 = stall_row(st); f = frame(rr); u0, u1 = CS / 2, CS / 2 + 4.8
    for vv in (v0, v1):
        for off in (-0.11, 0.11):
            key = (rr['row'], round(vv + off, 3))
            if key in seen: continue
            seen.add(key); a = f(u0 + 0.05, vv + off - 0.05, 0); b = f(u1, vv + off + 0.05, 0)
            x0_, x1_, y0_, y1_ = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            lines.face([(x0_, y0_, 0.003), (x1_, y0_, 0.003), (x1_, y1_, 0.003), (x0_, y1_, 0.003)])
    vm = (v0 + v1) / 2
    if st['ev']:
        a = f(u0 + 0.1, v0 + 0.22, 0); b = f(u1 - 0.1, v1 - 0.22, 0)
        x0_, x1_, y0_, y1_ = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        evp.face([(x0_, y0_, 0.002), (x1_, y0_, 0.002), (x1_, y1_, 0.002), (x0_, y1_, 0.002)])
    # rubber wheel stop (reverse parking: rear wheels), 1.65 x 0.15 x 0.10, two yellow reflectors
    ca = f(u0 + 0.78, vm - 0.825, 0); cb = f(u0 + 0.93, vm + 0.825, 0)
    stops_.box(min(ca[0], cb[0]), min(ca[1], cb[1]), 0.0, max(ca[0], cb[0]), max(ca[1], cb[1]), 0.10)
    for vo in (-0.45, 0.45):
        ca = f(u0 + 0.775, vm + vo - 0.12, 0); cb = f(u0 + 0.935, vm + vo + 0.12, 0)
        stopy.box(min(ca[0], cb[0]), min(ca[1], cb[1]), 0.07, max(ca[0], cb[0]), max(ca[1], cb[1]), 0.102)
    rot = heading(rr) - math.pi / 2 + math.pi
    text('Paint_' + st['id'], st['id'], f(u1 - 0.55, vm, 0.004), (0, 0, rot), 0.42, MAT['paint'], C['02_MARKINGS_SIGNAGE'])
    if st['ev']: text('Paint_EV_' + st['id'], 'EV', f(2.7, vm, 0.004), (0, 0, rot), 0.9, MAT['paint'], C['02_MARKINGS_SIGNAGE'])
    if st.get('visitor'): text('Paint_VIS_' + st['id'], 'VISITOR', f(2.7, vm, 0.004), (0, 0, rot), 0.42, MAT['paint_y'], C['02_MARKINGS_SIGNAGE'])
    e = bpy.data.objects.new('CAR_SLOT_' + st['id'], None); e.empty_display_type = 'ARROWS'; e.empty_display_size = 1.0
    C['cars'].objects.link(e); e.parent = ROOT; e.location = f(CS / 2 - 0.30 + 2.45, vm, 0); e.rotation_euler = (0, 0, heading(rr))
lines.obj('Bay_lines_double_thermoplastic', MAT['paint'], C['02_MARKINGS_SIGNAGE'])
evp.obj('EV_bays_green', MAT['ev'], C['02_MARKINGS_SIGNAGE'])
stops_.obj('Wheel_stops_rubber', MAT['rubber'], C['02_MARKINGS_SIGNAGE'], bevel=0.02)
stopy.obj('Wheel_stops_reflectors', MAT['paint_y'], C['02_MARKINGS_SIGNAGE'])
arr = MB()
def arrow(x, y, hdg, Ln=3.6, W=1.0):
    c, s = math.cos(math.radians(hdg)), math.sin(math.radians(hdg))
    pts = [(-Ln / 2, -0.16), (Ln / 2 - 1.0, -0.16), (Ln / 2 - 1.0, -W / 2), (Ln / 2, 0), (Ln / 2 - 1.0, W / 2), (Ln / 2 - 1.0, 0.16), (-Ln / 2, 0.16)]
    arr.poly([(x + px * c - py * s, y + px * s + py * c) for px, py in pts], 0.0, 0.003, top_only=True)
ye_c = (DATA['entry_lane'][0] + DATA['entry_lane'][1]) / 2; yx_c = (DATA['exit_lane'][0] + DATA['exit_lane'][1]) / 2
for a_ in [(6.8, -8, -90), (9.6, -14, 90), (14.5, ye_c, 0), (28, -29.6, 0), (55, -29.6, 0), (78, -29.6, 0), (36, -27.4, 180), (64, -27.4, 180), (86, -27.4, 180),
           (14.5, yx_c, 180), (41.6, -40, -90), (44.6, -45, 90)]:
    arrow(*a_)
arr.obj('Flow_arrows_thermoplastic', MAT['paint'], C['02_MARKINGS_SIGNAGE'])
text('Paint_IN', 'IN', (21.0, ye_c, 0.004), (0, 0, -math.pi / 2), 0.9, MAT['paint'], C['02_MARKINGS_SIGNAGE'])
text('Paint_OUT', 'OUT', (21.0, yx_c, 0.004), (0, 0, math.pi / 2), 0.9, MAT['paint'], C['02_MARKINGS_SIGNAGE'])
text('Paint_STOP', 'STOP', (12.9, yx_c, 0.004), (0, 0, math.pi / 2), 0.7, MAT['paint'], C['02_MARKINGS_SIGNAGE'])
g = MB(); g.box(11.5, DATA['exit_lane'][0] + 0.1, 0.0, 11.8, DATA['exit_lane'][1] - 0.1, 0.003); g.obj('Stop_line_exit', MAT['paint'], C['02_MARKINGS_SIGNAGE'])
g = MB(); g.box(11.04, DATA['exit_lane'][0] - 0.05, 0.0, DATA['island'][0], DATA['exit_lane'][0] + 0.05, 0.003); g.obj('Lane_divider', MAT['paint_y'], C['02_MARKINGS_SIGNAGE'])

# =============================================================================
#  03 STRUCTURE / 04 PV / 05 DRAINAGE / 06 ELECTRICAL — per canopy
# =============================================================================
def zprofile(u, z0):
    """Z200 purlin cross-section (u,z) around anchor u, sitting on z0"""
    t = PUR_T; h = PUR_H; b = PUR_B; l = PUR_L
    return [(u - t / 2, z0), (u + b, z0), (u + b, z0 + l), (u + b - t, z0 + l), (u + b - t, z0 + t), (u + t / 2, z0 + t),
            (u + t / 2, z0 + h), (u - b, z0 + h), (u - b, z0 + h - l), (u - b + t, z0 + h - l), (u - b + t, z0 + h - t), (u - t / 2, z0 + h - t)]
col_ids = {}
for rr in DATA['rows']:
    f = frame(rr); z, hv = tos(rr); nm = f"{rr['row']}{rr['seg']}"; v0, v1 = rr['v0'], rr['v1']; ua, ub = -BK, LC
    # module grid sets the canopy length: nearest whole module count (no bare purlins at row ends)
    Lrow = v1 - v0; n = max(1, round((Lrow + MG) / (ML + MG)))
    if rr['row'] == 'south' and rr['seg'] == 0: n = int((Lrow + MG) // (ML + MG))   # avoid overlap with east-spur canopy
    ext = n * (ML + MG) - MG; vmid = (v0 + v1) / 2; v0, v1 = vmid - ext / 2 - 0.03, vmid + ext / 2 + 0.03
    st_mb = MB(); plate = MB(); pur = MB(); pvm = MB(); frm = MB(); clamp = MB(); gut = MB(); fas = MB(); led_h = MB(); led_d = MB(); sens = MB(); cond = MB(); collar = MB()
    zt = COL_TOP[rr['row']]
    for vc, cid in zip(rr['vcols'], rr['ids']):
        col_ids[cid] = (rr, vc)
        cyl('Column_' + cid + '_CHS406', f(0, vc, 0.05), f(0, vc, zt), COL_R, MAT['steel'], C['03_STRUCTURE_STEEL'], 48)
        cyl('Column_' + cid + '_impact_band', f(0, vc, 0.05), f(0, vc, 1.0), COL_R + 0.003, MAT['hazard'], C['03_STRUCTURE_STEEL'], 48)
        a = f(-0.40, vc - 0.40, 0); b = f(0.40, vc + 0.40, 0)
        collar.box(min(a[0], b[0]), min(a[1], b[1]), 0.0, max(a[0], b[0]), max(a[1], b[1]), 0.05)
        a = f(-0.30, vc - 0.30, 0); b = f(0.30, vc + 0.30, 0)
        plate.box(min(a[0], b[0]), min(a[1], b[1]), zt - 0.03, max(a[0], b[0]), max(a[1], b[1]), zt)
        # IPE 330 rafter: flanges + web following slope; end plates
        for (w, top_off, dep) in ((BF, 0.0, TF), (TW, TF, H_R - 2 * TF), (BF, H_R - TF, TF)):
            q = [(ua, vc - w / 2), (ub, vc - w / 2), (ub, vc + w / 2), (ua, vc + w / 2)]
            st_mb.hexa([f(uu, vv, z(uu) - top_off - dep) for uu, vv in q] + [f(uu, vv, z(uu) - top_off) for uu, vv in q])
        for ue in (ua, ub - 0.012):
            q = [(ue, vc - BF / 2), (ue + 0.012, vc - BF / 2), (ue + 0.012, vc + BF / 2), (ue, vc + BF / 2)]
            plate.hexa([f(uu, vv, z(uu) - hv) for uu, vv in q] + [f(uu, vv, z(uu)) for uu, vv in q])
        # haunch (20 mm) + web stiffeners over column
        for side in (-1, 1):
            vv0, vv1 = vc + side * 0.004, vc + side * 0.014
            A = [f(0.20, vv0, z(0.20) - hv), f(0.90, vv0, z(0.90) - hv), f(0.20, vv0, z(0.20) - hv - 0.42)]
            B = [f(0.20, vv1, z(0.20) - hv), f(0.90, vv1, z(0.90) - hv), f(0.20, vv1, z(0.20) - hv - 0.42)]
            plate.prism(A, B)
            for us in (-0.15, 0.15):
                q = [(us - 0.006, vc + side * 0.004), (us + 0.006, vc + side * 0.004), (us + 0.006, vc + side * 0.077), (us - 0.006, vc + side * 0.077)]
                plate.hexa([f(uu, vv, z(uu) - hv + TF) for uu, vv in q] + [f(uu, vv, z(uu) - TF) for uu, vv in q])
        # fly braces (L50) bottom flange -> purlin, both sides, two positions
        for uf in (1.25, 2.40):
            for side in (-1, 1):
                p0 = f(uf, vc, z(uf) - hv + 0.01); p1 = f(uf + 0.55, vc + side * 0.55, z(uf + 0.55) + 0.02)
                cyl(f'FlyBrace_{cid}_{uf}_{side}', p0, p1, 0.018, MAT['galv'], C['03_STRUCTURE_STEEL'], 6)
        # electrical conduit down the column face (towards stall)
        cond_p0 = f(COL_R + 0.03, vc + 0.12, 0.05); cond_p1 = f(COL_R + 0.03, vc + 0.12, zt - 0.05)
        cyl('Conduit_' + cid, cond_p0, cond_p1, 0.016, MAT['plastic'], C['06_ELECTRICAL_SMART'], 10)
        # column ID plate
        ro = heading(rr) + math.pi / 2
        text('ID_' + cid, cid, f(COL_R + 0.006, vc, 2.1), (math.pi / 2, 0, ro), 0.16, MAT['darkmetal'], C['02_MARKINGS_SIGNAGE'])
        # north row: rain pipe under rafter tip -> column (1 % fall) with clips
        if rr['row'] == 'north':
            pz = z(LC) - hv - 0.10
            cyl('RainPipe_' + cid, f(LC - 0.12, vc + 0.13, pz), f(0.24, vc + 0.13, pz - 0.01 * (LC - 0.36)), 0.055, MAT['galv'], C['05_DRAINAGE_RAIN'], 16)
            cyl('RainPipe_' + cid + '_elbow', f(0.24, vc + 0.13, pz - 0.051), f(0.24, vc + 0.13, z(0.24) - hv - 0.43), 0.055, MAT['galv'], C['05_DRAINAGE_RAIN'], 16)
    collar.obj('Column_collars_' + nm, MAT['concrete'], C['03_STRUCTURE_STEEL'], bevel=0.015)
    st_mb.obj('Rafters_IPE330_' + nm, MAT['steel'], C['03_STRUCTURE_STEEL'], bevel=0.003)
    plate.obj('Plates_haunches_' + nm, MAT['steel'], C['03_STRUCTURE_STEEL'], bevel=0.002)
    # purlins Z200 (6) along the row
    us = [ua + 0.12 + i * (CD - 0.24) / 5 for i in range(6)]
    for uu in us:
        pr = zprofile(uu, z(uu)); pur.prism([f(a, v0 - 0.05, b) for a, b in pr], [f(a, v1 + 0.05, b) for a, b in pr])
    pur.obj('Purlins_Z200_' + nm, MAT['galv'], C['03_STRUCTURE_STEEL'])
    # PV modules (glass with UV cells) + aluminium frames + clamps
    off = 0.03
    zb = lambda uu: z(uu) + PUR_H + 0.002
    nmods = 0
    for i in range(n):
        va = v0 + off + i * (ML + MG); vb = va + ML
        for j in range(5):
            u_0 = ua + j * (MW + MG); u_1 = u_0 + MW; e_ = 0.012
            q = [(u_0 + e_, va + e_), (u_1 - e_, va + e_), (u_1 - e_, vb - e_), (u_0 + e_, vb - e_)]
            uvq = [(0, 0), (0, 1), (1, 1), (1, 0)]
            pvm.hexa([f(uu, vv, zb(uu) + 0.010) for uu, vv in q] + [f(uu, vv, zb(uu) + MOD_T - 0.004) for uu, vv in q], uvtop=uvq)
            for (qa, qb, qc, qd) in (((u_0, va), (u_1, va), (u_1, va + e_), (u_0, va + e_)), ((u_0, vb - e_), (u_1, vb - e_), (u_1, vb), (u_0, vb)),
                                     ((u_0, va), (u_0 + e_, va), (u_0 + e_, vb), (u_0, vb)), ((u_1 - e_, va), (u_1, va), (u_1, vb), (u_1 - e_, vb))):
                qq = [qa, qb, qc, qd]; frm.hexa([f(uu, vv, zb(uu)) for uu, vv in qq] + [f(uu, vv, zb(uu) + MOD_T) for uu, vv in qq])
            nmods += 1
        for uu in us:   # clamps at module joints on every purlin
            for vv in (va, vb):
                q = [(uu - 0.025, vv - 0.015), (uu + 0.025, vv - 0.015), (uu + 0.025, vv + 0.015), (uu - 0.025, vv + 0.015)]
                clamp.hexa([f(a, b, zb(a) + MOD_T - 0.005) for a, b in q] + [f(a, b, zb(a) + MOD_T + 0.008) for a, b in q])
    o = pvm.obj('PV_modules_' + nm, MAT['pv'], C['04_PV_CANOPY']); o['modules'] = nmods
    frm.obj('PV_frames_' + nm, MAT['alu'], C['04_PV_CANOPY']); clamp.obj('PV_clamps_' + nm, MAT['alu'], C['04_PV_CANOPY'])
    # gutter (U 200x150, galvanised) on low edge, with end caps
    ug = (LC + 0.10) if HIGH_AT_COL[rr['row']] else (ua - 0.10)
    zgt = (z(LC) - hv + 0.03) if HIGH_AT_COL[rr['row']] else (z(ua) + 0.03)
    prof = [(ug - 0.10, zgt), (ug - 0.10, zgt - 0.15), (ug + 0.10, zgt - 0.15), (ug + 0.10, zgt), (ug + 0.098, zgt), (ug + 0.098, zgt - 0.148), (ug - 0.098, zgt - 0.148), (ug - 0.098, zgt)]
    gut.prism([f(a, v0, b) for a, b in prof], [f(a, v1, b) for a, b in prof])
    for ve in (v0, v1):
        q = [(ug - 0.10, ve - 0.002), (ug + 0.10, ve - 0.002), (ug + 0.10, ve + 0.002), (ug - 0.10, ve + 0.002)]
        gut.hexa([f(a, b, zgt - 0.15) for a, b in q] + [f(a, b, zgt) for a, b in q])
    gut.obj('Gutter_' + nm, MAT['galv'], C['05_DRAINAGE_RAIN'])
    if not HIGH_AT_COL[rr['row']]:
        for vc in rr['vcols']: cyl('Outlet_' + nm + f'_{vc:.1f}', f(ug, vc, zgt - 0.15), f(-0.05, vc, zt + 0.05), 0.05, MAT['galv'], C['05_DRAINAGE_RAIN'], 16)
    # ACP fascia along the aisle edge (hides tip, carries stall numbers & indicators)
    uf = LC + (0.22 if HIGH_AT_COL[rr['row']] else 0.02); zf1 = z(LC) + PUR_H + MOD_T + 0.02; zf0 = z(LC) - hv - (0.16 if HIGH_AT_COL[rr['row']] else 0.05)
    q = [(uf, v0 - 0.05), (uf + 0.03, v0 - 0.05), (uf + 0.03, v1 + 0.05), (uf, v1 + 0.05)]
    fas.hexa([f(a, b, zf0) for a, b in q] + [f(a, b, zf1) for a, b in q]); fas.obj('Fascia_ACP_' + nm, MAT['fascia'], C['03_STRUCTURE_STEEL'], bevel=0.004)
    col_ids[nm + '_fascia'] = (uf, zf0, zf1)

# per-stall: LED luminaire, occupancy sensor + indicator, number on fascia
ledh = MB(); ledd = MB(); sh = MB()
for st in DATA['stalls']:
    rr, v0, v1 = stall_row(st); f = frame(rr); z, hv = tos(rr); vm = (v0 + v1) / 2
    for uu in (1.6, 3.6):
        zl = z(uu) - 0.02
        q = [(uu - 0.045, vm - 0.6), (uu + 0.045, vm - 0.6), (uu + 0.045, vm + 0.6), (uu - 0.045, vm + 0.6)]
        ledh.hexa([f(a, b, zl - 0.05) for a, b in q] + [f(a, b, zl) for a, b in q])
        q2 = [(uu - 0.035, vm - 0.58), (uu + 0.035, vm - 0.58), (uu + 0.035, vm + 0.58), (uu - 0.035, vm + 0.58)]
        ledd.face([f(a, b, zl - 0.052) for a, b in q2][::-1])
    uf, zf0, zf1 = col_ids[f"{rr['row']}{rr['seg']}_fascia"]
    us_ = uf - 0.10; zs = zf0 + 0.02
    q = [(us_ - 0.06, vm - 0.06), (us_ + 0.06, vm - 0.06), (us_ + 0.06, vm + 0.06), (us_ - 0.06, vm + 0.06)]
    sh.hexa([f(a, b, zs - 0.07) for a, b in q] + [f(a, b, zs) for a, b in q])
    s_ = bpy.data.meshes.new('dome'); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.045); bm.to_mesh(s_); bm.free()
    o = bpy.data.objects.new('Indicator_' + st['id'], s_); s_.materials.append(MAT['ind_r'] if OCC[st['id']] else (MAT['ind_b'] if st['ev'] else MAT['ind_g']))
    C['06_ELECTRICAL_SMART'].objects.link(o); o.parent = ROOT; o.location = f(us_, vm, zs - 0.08)
    ux, uy = UDIR[rr['row']]; ro = math.atan2(uy, ux) + math.pi / 2
    text('FasciaNo_' + st['id'], st['id'], f(uf + 0.035, vm, (zf0 + zf1) / 2), (math.pi / 2, 0, ro), 0.14, MAT['sign_white'], C['02_MARKINGS_SIGNAGE'])
ledh.obj('LED_luminaire_housings', MAT['alu'], C['06_ELECTRICAL_SMART'], bevel=0.004)
ledd.obj('LED_luminaire_diffusers', MAT['led'], C['06_ELECTRICAL_SMART'])
sh.obj('Occupancy_sensor_housings', MAT['darkmetal'], C['06_ELECTRICAL_SMART'], bevel=0.008)

# EV charging: dual AC pedestal (P42/P43), wallboxes on S2 (P44) and E1 (P36), EV distribution cabinet by the BESS
def bx(nm, c0, c1, mat, col, bev=0.0, segs=3):
    g = MB(); g.box(min(c0[0], c1[0]), min(c0[1], c1[1]), min(c0[2], c1[2]), max(c0[0], c1[0]), max(c0[1], c1[1]), max(c0[2], c1[2]))
    return g.obj(nm, mat, col, bevel=bev, segs=segs)
CE = C['06_ELECTRICAL_SMART']
def charger_face(nm, f, u_face, v, z0, sgn=1):
    """screen, LED ring, sockets, holster and coiled cable on the face of a charger at u=u_face (facing +u*sgn)"""
    d = sgn * 0.004
    bx(nm + '_screen', f(u_face, v - 0.075, 1.30), f(u_face + d * 2, v + 0.075, 1.42), MAT['glass_dark'], CE, 0.004)
    bx(nm + '_status_LED', f(u_face, v - 0.09, 1.47), f(u_face + d * 2, v + 0.09, 1.49), MAT['ind_g'], CE)
    bx(nm + '_logo_panel', f(u_face, v - 0.09, 1.10), f(u_face + d, v + 0.09, 1.24), MAT['ev'], CE, 0.003)
    dv_ = Vector(f(u_face + sgn, v, 0)) - Vector(f(u_face, v, 0)); rz_ = math.atan2(dv_.y, dv_.x) + math.pi / 2
    text(nm + '_label', 'EV  22 kW', f(u_face + d * 2.5, v, 1.17), (math.pi / 2, 0, rz_), 0.035, MAT['sign_white'], CE)
    cyl(nm + '_socket', f(u_face, v, 0.98), f(u_face + sgn * 0.05, v, 0.98), 0.038, MAT['darkmetal'], CE, 24)
    cyl(nm + '_holster', f(u_face, v + 0.10, 0.86), f(u_face + sgn * 0.09, v + 0.10, 0.80), 0.028, MAT['darkmetal'], CE, 20)
    for k in range(4):   # coiled Type-2 cable hanging on the hook
        r = 0.13 + 0.008 * k; cz = 0.62
        pts = [f(u_face + sgn * (0.07 + 0.012 * k), v - 0.05 + r * math.cos(t / 16 * 2 * math.pi), cz + r * math.sin(t / 16 * 2 * math.pi)) for t in range(17)]
        for i in range(16): cyl(f'{nm}_cable_{k}_{i}', pts[i], pts[i + 1], 0.012, MAT['rubber'], CE, 8)
# wallboxes on the column SIDE facing the EV stall (+v): clear of the parked car (cars start 0.30 m from the column line)
for cid in DATA['ev_cols']:
    rr, vc = col_ids[cid]; f0 = frame(rr)
    def fw(a, b, z, _f=f0, _vc=vc): return _f(b, _vc + a, z)        # a = along the row (+v), b = towards the stall (u)
    a0 = COL_R + 0.015
    bx(f'EV_wallbox_{cid}', fw(a0, -0.19, 0.85), fw(a0 + 0.18, 0.19, 1.60), MAT['steel'], CE, 0.035, 4)
    charger_face(f'EV_wallbox_{cid}', fw, a0 + 0.18, 0.0, 0.85)
    bx(f'EV_wallbox_{cid}_sign', f0(-0.20, vc + COL_R + 0.005, 2.15), f0(0.20, vc + COL_R + 0.012, 2.55), MAT['ev'], CE, 0.01)
# floor-standing dual pedestal on the shared stall line P42/P43 (in the head strip, between the bumpers)
for (xp, yp, _) in DATA['ev_ped']:
    rr = next(r_ for r_ in DATA['rows'] if r_['row'] == 'south' and r_['v0'] <= xp <= r_['v1']); f = frame(rr)
    bx('EV_pedestal_base', f(-0.20, xp - 0.24, 0.0), f(0.20, xp + 0.24, 0.12), MAT['concrete'], CE, 0.02)
    bx('EV_pedestal_body', f(-0.11, xp - 0.13, 0.12), f(0.11, xp + 0.13, 1.62), MAT['steel'], CE, 0.04, 4)
    bx('EV_pedestal_cap', f(-0.13, xp - 0.15, 1.62), f(0.13, xp + 0.15, 1.68), MAT['darkmetal'], CE, 0.025, 4)
    bx('EV_pedestal_stripe', f(-0.112, xp - 0.131, 0.30), f(0.112, xp + 0.131, 0.36), MAT['ev'], CE, 0.005)
    for side in (-1, 1):   # one charging face towards each EV stall (+v and -v)
        # faces are on the +/-v sides: local frame (a = face normal along the row, b = towards the stall)
        def ff(a, b, z, _s=side): return f(b, xp + _s * a, z)
        charger_face(f'EV_pedestal_{"E" if side > 0 else "W"}', ff, 0.13, 0.0, 0.12)
    for dv in (-0.45, 0.45): cyl(f'EV_pedestal_bollard_{dv}', f(0.0, xp + dv, 0.0), f(0.0, xp + dv, 0.9), 0.06, MAT['paint_y'], CE, 20)
# EV distribution cabinet (feeder pillar) beside the BESS container
x0e, y0e, x1e, y1e = DATA['ev_db']
bx('EV_DB_cabinet', (x0e, y0e, 0.02), (x1e, y1e, 1.55), MAT['steel'], CE, 0.02, 3)
bx('EV_DB_plinth', (x0e - 0.05, y0e - 0.05, 0.0), (x1e + 0.05, y1e + 0.05, 0.12), MAT['concrete'], CE, 0.01)
for k in range(2): bx(f'EV_DB_door_gap_{k}', (x0e - 0.002, y0e + 0.05 + k * 0.6, 0.15), (x0e, y0e + 0.07 + k * 0.6, 1.45), MAT['darkmetal'], CE)
bx('EV_DB_sign', (x0e - 0.004, y0e + 0.35, 1.2), (x0e - 0.001, y1e - 0.35, 1.4), MAT['paint_y'], CE)
text('EV_DB_text', 'EV  DB', (x0e - 0.006, (y0e + y1e) / 2, 1.30), (math.pi / 2, 0, -math.pi / 2), 0.07, MAT['darkmetal'], CE)

# =============================================================================
#  07 ACCESS CONTROL
# =============================================================================
def barrier_y(nm, x, y_post, y_end, face_x):
    """detailed boom barrier: cabinet, louvres, door, hub, striped boom with LED strip and rubber skirt,
    fork rest; LPR camera with sun-hood on a gooseneck pole; intercom pedestal with keypad"""
    sg = 1 if y_end > y_post else -1; CA = C['07_ACCESS_CONTROL']
    bx(nm + '_baseplate', (x - 0.22, y_post - 0.24, 0.15), (x + 0.22, y_post + 0.24, 0.17), MAT['galv'], CA, 0.005)
    for dx_ in (-0.18, 0.18):
        for dy_ in (-0.2, 0.2): cyl(f'{nm}_bolt_{dx_}_{dy_}', (x + dx_, y_post + dy_, 0.17), (x + dx_, y_post + dy_, 0.20), 0.012, MAT['galv'], CA, 6)
    bx(nm + '_cabinet', (x - 0.16, y_post - 0.18, 0.17), (x + 0.16, y_post + 0.18, 1.06), MAT['paint_y'], CA, 0.035, 5)
    bx(nm + '_top_cap', (x - 0.175, y_post - 0.195, 1.06), (x + 0.175, y_post + 0.195, 1.12), MAT['darkmetal'], CA, 0.03, 5)
    bx(nm + '_door_seam', (x - 0.162, y_post - 0.13, 0.25), (x - 0.159, y_post + 0.13, 0.95), MAT['darkmetal'], CA)
    for k in range(6): bx(f'{nm}_louvre_{k}', (x + 0.159, y_post - 0.12, 0.30 + 0.045 * k), (x + 0.163, y_post + 0.12, 0.315 + 0.045 * k), MAT['darkmetal'], CA)
    bx(nm + '_LED_band', (x - 0.166, y_post - 0.186, 0.98), (x + 0.166, y_post + 0.186, 1.01), MAT['ind_r'], CA)
    bx(nm + '_lock', (x - 0.163, y_post + 0.08, 0.80), (x - 0.159, y_post + 0.11, 0.83), MAT['galv'], CA)
    cyl(nm + '_hub', (x - 0.20, y_post + sg * 0.05, 0.95), (x - 0.16, y_post + sg * 0.05, 0.95), 0.09, MAT['galv'], CA, 32)
    bx(nm + '_boom_clamp', (x - 0.26, y_post + sg * 0.02, 0.88), (x - 0.20, y_post + sg * 0.34, 1.02), MAT['galv'], CA, 0.01)
    xb = x - 0.23
    cyl(nm + '_boom', (xb, y_post + sg * 0.3, 0.95), (xb, y_end, 0.95), 0.05, MAT['boom'], CA, 32)
    cyl(nm + '_boom_cap', (xb, y_end, 0.95), (xb, y_end + sg * 0.02, 0.95), 0.052, MAT['darkmetal'], CA, 32)
    bx(nm + '_boom_LED', (xb - 0.052, min(y_post + sg * 0.3, y_end), 0.94), (xb - 0.048, max(y_post + sg * 0.3, y_end), 0.96), MAT['ind_r'], CA)
    bx(nm + '_boom_skirt', (xb - 0.012, min(y_post + sg * 0.3, y_end), 0.86), (xb + 0.012, max(y_post + sg * 0.3, y_end), 0.905), MAT['rubber'], CA)
    yr = y_end - sg * 0.12
    cyl(nm + '_rest_post', (xb, yr, 0.0), (xb, yr, 0.84), 0.04, MAT['paint_y'], CA, 20)
    for d_ in (-0.07, 0.07): bx(f'{nm}_rest_fork_{d_}', (xb + d_ - 0.012, yr - 0.03, 0.84), (xb + d_ + 0.012, yr + 0.03, 0.96), MAT['darkmetal'], CA, 0.004)
    bx(nm + '_rest_pad', (xb - 0.06, yr - 0.03, 0.84), (xb + 0.06, yr + 0.03, 0.87), MAT['rubber'], CA)
    # LPR camera on gooseneck pole facing the approaching car
    xl = x + face_x * 2.2
    bx(nm + '_LPR_base', (xl - 0.12, y_post - 0.12, 0.15), (xl + 0.12, y_post + 0.12, 0.17), MAT['galv'], CA)
    cyl(nm + '_LPR_pole', (xl, y_post, 0.17), (xl, y_post, 1.55), 0.045, MAT['darkmetal'], CA, 24)
    cyl(nm + '_LPR_arm', (xl, y_post, 1.55), (xl + face_x * 0.25, y_post, 1.72), 0.035, MAT['darkmetal'], CA, 24)
    xc = xl + face_x * 0.25
    bx(nm + '_LPR_housing', (xc - 0.17, y_post - 0.06, 1.66), (xc + 0.17, y_post + 0.06, 1.78), MAT['steel'], CA, 0.02, 4)
    bx(nm + '_LPR_sunhood', (xc - 0.22, y_post - 0.075, 1.78), (xc + 0.20, y_post + 0.075, 1.795), MAT['steel'], CA, 0.004)
    fx_ = xc + face_x * 0.17
    bx(nm + '_LPR_glass', (fx_ - 0.003, y_post - 0.045, 1.68), (fx_ + 0.003, y_post + 0.045, 1.76), MAT['glass_dark'], CA)
    for k in range(6):
        a_ = k / 6 * 2 * math.pi; cyl(f'{nm}_LPR_IR_{k}', (fx_, y_post + 0.033 * math.cos(a_), 1.72 + 0.03 * math.sin(a_)), (fx_ + face_x * 0.004, y_post + 0.033 * math.cos(a_), 1.72 + 0.03 * math.sin(a_)), 0.006, MAT['ind_r'], CA, 8)
    # intercom / card-reader pedestal
    xi = xl + face_x * 0.65
    cyl(nm + '_intercom_post', (xi, y_post, 0.15), (xi, y_post, 1.05), 0.05, MAT['darkmetal'], CA, 20)
    bx(nm + '_intercom_head', (xi - 0.08, y_post - 0.12, 1.05), (xi + 0.08, y_post + 0.12, 1.45), MAT['steel'], CA, 0.02, 4)
    fi = xi + face_x * 0.08
    bx(nm + '_intercom_screen', (fi - 0.002, y_post - 0.06, 1.33), (fi + 0.002, y_post + 0.06, 1.41), MAT['glass_dark'], CA)
    for r_ in range(3):
        for c_ in range(3): bx(f'{nm}_key_{r_}{c_}', (fi - 0.003, y_post - 0.045 + c_ * 0.03, 1.16 + r_ * 0.035), (fi + 0.003, y_post - 0.025 + c_ * 0.03, 1.185 + r_ * 0.035), MAT['galv'], CA, 0.002)
    bx(nm + '_card_reader', (fi - 0.004, y_post - 0.05, 1.08), (fi + 0.004, y_post + 0.05, 1.14), MAT['ind_b'], CA, 0.003)
ix0, ix1, iy0, iy1 = DATA['island']; gx = DATA['gate_x']
g = MB(); g.box(ix0, iy0, 0.0, ix1, iy1, 0.15); g.obj('Gate_island_kerbed', MAT['kerb'], C['07_ACCESS_CONTROL'], bevel=0.03)
barrier_y('Entry_barrier', gx, iy0 + 0.2, DATA['entry_lane'][0] + 0.15, -1)          # boom across entry lane (south)
barrier_y('Exit_barrier', gx + 1.0, iy1 - 0.2, DATA['exit_lane'][1] - 0.15, +1)     # boom across exit lane (north); LPR faces the aisle
for bxx in (ix0 + 0.15, ix1 - 0.15): cyl(f'Island_bollard_{bxx:.1f}', (bxx, (iy0 + iy1) / 2, 0.15), (bxx, (iy0 + iy1) / 2, 1.1), 0.084, MAT['paint_y'], C['07_ACCESS_CONTROL'], 20)
# visitor parking sign (north end of the visitor row, facing traffic entering from the north road)
vis = [st_ for st_ in DATA['stalls'] if st_.get('visitor')]
if vis:
    ytop = max(st_['b'][3] for st_ in vis) + 0.3
    cyl('Sign_visitor_post', (5.55, ytop, 0.0), (5.55, ytop, 2.6), 0.035, MAT['galv'], C['07_ACCESS_CONTROL'], 12)
    bx('Sign_visitor_panel', (5.25, ytop + 0.03, 1.85), (5.85, ytop + 0.06, 2.55), MAT['sign_blue'], C['07_ACCESS_CONTROL'], 0.01)
    text('Sign_visitor_P', 'P', (5.55, ytop + 0.065, 2.32), (math.pi / 2, 0, math.pi), 0.30, MAT['sign_white'], C['07_ACCESS_CONTROL'])
    text('Sign_visitor_text', 'VISITORS', (5.55, ytop + 0.065, 2.02), (math.pi / 2, 0, math.pi), 0.08, MAT['sign_white'], C['07_ACCESS_CONTROL'])
# VMS "FREE nn" on the planter, facing the campus road (-X)
px0, px1, py0, py1 = DATA['planter']; vy = py0 + 0.9; vx = px0 + 0.8
for dy in (-1.2, 1.2): cyl(f'VMS_post_{dy}', (vx, vy + 1.2 + dy, 0.06), (vx, vy + 1.2 + dy, 3.4), 0.05, MAT['darkmetal'], C['07_ACCESS_CONTROL'], 12)
g = MB(); g.box(vx - 0.08, vy - 0.3, 2.2, vx + 0.08, vy + 2.7, 3.45); g.obj('VMS_housing', MAT['darkmetal'], C['07_ACCESS_CONTROL'], bevel=0.02)
g = MB(); g.box(vx - 0.09, vy - 0.18, 2.32, vx - 0.081, vy + 2.58, 3.33); g.obj('VMS_panel', MAT['glass_dark'], C['07_ACCESS_CONTROL'])
rv = (math.pi / 2, 0, -math.pi / 2)
text('VMS_text_P', 'P', (vx - 0.095, vy + 2.25, 2.83), rv, 0.75, MAT['sign_blue'], C['07_ACCESS_CONTROL'], 0.005)
text('VMS_text_free', 'FREE  23', (vx - 0.095, vy + 0.95, 2.95), rv, 0.32, MAT['screen'], C['07_ACCESS_CONTROL'])
text('VMS_text_staff', 'STAFF ONLY', (vx - 0.095, vy + 0.95, 2.55), rv, 0.18, MAT['sign_white'], C['07_ACCESS_CONTROL'])
# reverse-parking sign after the gate, facing entering cars (-X)
sx, sy = px1 - 0.4, py0 + 0.35
cyl('Sign_reverse_post', (sx, sy, 0.06), (sx, sy, 2.4), 0.03, MAT['galv'], C['07_ACCESS_CONTROL'], 10)
g = MB(); g.box(sx - 0.03, sy - 0.35, 1.75, sx, sy + 0.35, 2.35); g.obj('Sign_reverse_panel', MAT['sign_blue'], C['07_ACCESS_CONTROL'], bevel=0.01)
text('Sign_reverse_text', 'REVERSE\nPARKING', (sx - 0.035, sy, 2.05), rv, 0.09, MAT['sign_white'], C['07_ACCESS_CONTROL'])

# =============================================================================
#  BESS container, rain tank access, CCTV
# =============================================================================
x0, y0, x1, y1 = DATA['container']
g = MB(); g.box(x0, y0, 0.02, x1, y1, 2.61); g.obj('BESS_container_20ft', MAT['container'], C['06_ELECTRICAL_SMART'], bevel=0.02)
g = MB(); g.box(x0 - 0.2, y1 + 0.05, 0.02, x1 + 0.2, y1 + 0.25, 2.9); g.obj('BESS_EI120_blockwall', MAT['block'], C['06_ELECTRICAL_SMART'])
g = MB(); g.box(x0 + 0.8, y0 - 0.45, 0.4, x0 + 1.7, y0 - 0.01, 1.3); g.obj('BESS_HVAC_unit', MAT['steel'], C['06_ELECTRICAL_SMART'], bevel=0.02)
g = MB(); g.box(x1 + 0.002, y0 + 0.15, 0.1, x1 + 0.02, y1 - 0.15, 2.45); g.obj('BESS_doors', MAT['container'], C['06_ELECTRICAL_SMART'])
text('BESS_sign', 'BESS  -  DANGER  HIGH VOLTAGE', ((x0 + x1) / 2, y0 - 0.012, 2.0), (math.pi / 2, 0, 0), 0.16, MAT['sign_blue'], C['06_ELECTRICAL_SMART'])
for bxx in (x0 - 0.5, (x0 + x1) / 2, x1 + 0.5): cyl(f'BESS_bollard_{bxx:.1f}', (bxx, y0 - 0.55, 0), (bxx, y0 - 0.55, 1.0), 0.084, MAT['paint_y'], C['06_ELECTRICAL_SMART'], 20)
# ---- rainwater harvesting: T1 (main) + T2 (visitors), first-flush chambers, DN150 collectors (see S-06) ----
RN = DATA['rain']
def _seg_pipes(nm, pts, zs, r, mat, col):
    for k in range(len(pts) - 1):
        (xa, ya), (xb, yb) = pts[k], pts[k + 1]
        if abs(xa - xb) + abs(ya - yb) < 0.01: continue
        cyl(f'{nm}_{k}', (xa, ya, zs[k]), (xb, yb, zs[k + 1]), r, mat, col, 16)
for tk in (RN['T1'], RN['T2']):
    x0, y0, x1, y1 = tk['box']; W = 0.25; tid = tk['id']
    g = MB(); g.box(x0, y0, tk['base'], x1, y1, tk['floor'])
    g.box(x0, y0, tk['floor'], x1, y0 + W, tk['ceiling']); g.box(x0, y1 - W, tk['floor'], x1, y1, tk['ceiling'])
    g.box(x0, y0 + W, tk['floor'], x0 + W, y1 - W, tk['ceiling']); g.box(x1 - W, y0 + W, tk['floor'], x1, y1 - W, tk['ceiling'])
    g.obj(f'RainTank_{tid}_walls_base_RC', MAT['concrete'], C['below'])
    g = MB(); g.box(x0, y0, tk['ceiling'], x1, y1, tk['top']); g.obj(f'RainTank_{tid}_roof_slab_RC', MAT['concrete'], C['below'])
    g = MB(); g.box(x0 + W + 0.01, y0 + W + 0.01, tk['floor'] + 0.005, x1 - W - 0.01, y1 - W - 0.01, tk['twl'])
    g.obj(f'RainTank_{tid}_water_{tk["usable"]:.0f}m3_usable', MAT['water'], C['below'])
    cy = (y0 + y1) / 2
    mhx = (x0 + 0.95, x1 - 0.95) if tid == 'T1' else ((x0 + x1) / 2,)
    for k, mx in enumerate(mhx):
        cyl(f'RainTank_{tid}_manhole_shaft_{k}', (mx, cy, tk['top']), (mx, cy, -0.03), 0.36, MAT['concrete'], C['below'], 32)
        cyl(f'RainTank_{tid}_cover_D400_{k}', (mx, cy, -0.03), (mx, cy, 0.006), 0.34, MAT['iron'], C['05_DRAINAGE_RAIN'], 32)
    if tid == 'T1':   # submersible pump on floating suction, next to the east manhole
        cyl('RainTank_T1_pump', (x1 - 0.95, cy, tk['floor'] + 0.05), (x1 - 0.95, cy, tk['floor'] + 0.75), 0.12, MAT['steel'], C['below'], 24)
        cyl('RainTank_T1_rising_main', (x1 - 0.95, cy + 0.2, tk['floor'] + 0.4), (x1 - 0.95, cy + 0.2, -0.05), 0.03, MAT['plastic'], C['below'], 12)
for nm, kk in (('FF1', 'ff1_out'), ('FF2', 'ff2_out')):
    x0, y0, x1, y1 = RN[nm]; zb = RN[kk] - 0.45; W = 0.15
    g = MB(); g.box(x0, y0, zb - 0.15, x1, y1, zb)
    g.box(x0, y0, zb, x1, y0 + W, -0.03); g.box(x0, y1 - W, zb, x1, y1, -0.03); g.box(x0, y0 + W, zb, x0 + W, y1 - W, -0.03); g.box(x1 - W, y0 + W, zb, x1, y1 - W, -0.03)
    g.obj(f'FirstFlush_{nm}_chamber_RC', MAT['concrete'], C['below'])
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    cyl(f'FirstFlush_{nm}_vortex_filter', (cxm, cym, zb + 0.05), (cxm, cym, RN[kk] + 0.35), 0.22, MAT['plastic'], C['below'], 24)
    g = MB(); g.box(x0 + 0.08, y0 + 0.08, -0.03, x1 - 0.08, y1 - 0.08, 0.012); g.obj(f'FirstFlush_{nm}_cover', MAT['iron'], C['05_DRAINAGE_RAIN'])
for rt in RN['routes']:
    _seg_pipes('RainCollector_DN150_' + rt['name'], rt['pts'], [z + 0.08 for z in rt['inv']], 0.08, MAT['pvc'], C['below'])
t1 = RN['T1']; zin = t1['twl'] + 0.05
for lk, zo in zip(RN['links'], (RN['ff1_out'], RN['ff2_out'])):
    n = len(lk['pts']); zs = [zo + 0.08 + (zin - zo) * k / (n - 1) for k in range(n)]
    _seg_pipes('RainLink_' + lk['name'][:4], lk['pts'], zs, 0.08, MAT['pvc'], C['below'])
for ov, tk in zip(RN['overflow'], (RN['T1'], RN['T2'])):
    n = len(ov['pts']); zs = [tk['twl'] + 0.08 - 0.02 * k for k in range(n)]
    _seg_pipes('RainOverflow_' + tk['id'], ov['pts'], zs, 0.08 if tk['id'] == 'T1' else 0.055, MAT['pvc'], C['below'])
_seg_pipes('Power_duct_to_CS2', RN['duct'], [-0.65] * len(RN['duct']), 0.055, MAT['duct'], C['below'])
for cid in ('N1', 'N13', 'W1', 'S5', 'V1'):
    if cid in col_ids:
        rr, vc = col_ids[cid]; f = frame(rr); zz = COL_TOP[rr['row']] - 0.25
        blob('CCTV_' + cid, f(COL_R + 0.12, vc, zz), 0.07, (1, 1, 0.8), MAT['darkmetal'], C['06_ELECTRICAL_SMART'], 2, 0.0)

# =============================================================================
#  08 LANDSCAPE: olive-type trees + xeric shrubs
# =============================================================================
for i, (x, y, s) in enumerate(DATA['trees']):
    if x < DATA['planter'][1] + 1.0 and y > DATA['planter'][2] - 1.0: continue
    h = 2.2 * s
    cyl(f'Tree_{i}_trunk', (x, y, 0.05), (x + 0.15 * s, y - 0.1 * s, h), 0.13 * s, MAT['bark'], C['08_LANDSCAPE'], 10)
    for k, (dx, dy) in enumerate(((0.6, 0.3), (-0.5, 0.4), (0.1, -0.6))):
        cyl(f'Tree_{i}_branch{k}', (x + 0.15 * s, y - 0.1 * s, h * 0.85), (x + dx * s, y + dy * s, h * 1.25), 0.06 * s, MAT['bark'], C['08_LANDSCAPE'], 8)
        blob(f'Tree_{i}_crown{k}', (x + dx * s * 1.2, y + dy * s * 1.2, h * 1.45), 1.0 * s, (1.0, 1.0, 0.72), MAT['leaf'], C['08_LANDSCAPE'], 3, 0.22, i * 3 + k)
    for k in range(4):
        a = random.uniform(0, 6.28); r = random.uniform(1.2, 2.2)
        blob(f'Shrub_{i}_{k}', (x + r * math.cos(a), y + r * math.sin(a), 0.25), 0.35 * s, (1, 1, 0.7), MAT['shrub'], C['08_LANDSCAPE'], 2, 0.3, i * 7 + k)

# =============================================================================
#  09 CONTEXT (APPROXIMATE – replace with surveyed buildings) + campus roads
# =============================================================================
if ADD_CONTEXT:
    g = MB(); g.box(11.35, -19.95, 0, 90.0, 22.0, 7.2); g.box(11.2, -20.1, 7.2, 90.15, 22.15, 7.75); g.obj('CTX_big_building_APPROX', MAT['plaster'], C['09_CONTEXT_approximate'], bevel=0.02)
    g = MB(); g.box(12.5, -44.0, 0, 33.0, -33.0, 4.2); g.obj('CTX_small_building_APPROX', MAT['plaster'], C['09_CONTEXT_approximate'], bevel=0.02)
    g = MB(); g.box(-24.0, -52.0, 0, 4.5, -31.0, 4.8); g.obj('CTX_continuing_education_APPROX', MAT['plaster'], C['09_CONTEXT_approximate'], bevel=0.02)
    g = MB(); g.box(-60, 0.0, -0.25, 11.06, 7.5, -0.005); g.box(0.0, 0.0, -0.25, 11.06, 0.5, -0.005); g.obj('CTX_north_campus_road_APPROX', MAT['asphalt_road'], C['09_CONTEXT_approximate'])
    g = MB(); g.poly([(6.89, -48.03), (10.94, -47.54), (11.6, -62.0), (7.4, -62.0)], -0.25, -0.005); g.box(-40, -68, -0.25, 11.6, -62.0, -0.005)
    g.obj('CTX_south_loop_road_APPROX', MAT['asphalt_road'], C['09_CONTEXT_approximate'])

# =============================================================================
#  08b HIGH-POLY CARS  (CC BY 4.0 — "Car Concept" by Eric Chadwick / DGG;
#      "Ferrari 458 Italia" by vicent091036 via three.js examples) — logos & badges removed
# =============================================================================
import os
def _cars_dir():
    cands = [CARS_DIR] if CARS_DIR else []
    if bpy.data.filepath: cands.append(os.path.join(os.path.dirname(bpy.data.filepath), 'cars'))
    try: cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cars'))
    except NameError: pass
    cands.append(os.path.join(os.getcwd(), 'cars'))
    for c_ in cands:
        if c_ and os.path.isfile(os.path.join(c_, 'CarConcept.glb')): return c_
    return None
CAR_ASSETS = {'concept': dict(file='CarConcept.glb', front=-1, paint=('Paint 1 Carmine',), share=0.75),
              'spider':  dict(file='Ferrari458_Spider.glb', front=+1, paint=('Body_Color',), share=0.25)}
PAINTS = [('Pearl_white', (0.78, 0.78, 0.76), 0.25), ('Silver', (0.48, 0.50, 0.53), 0.85), ('Graphite', (0.045, 0.045, 0.05), 0.5),
          ('Deep_blue', (0.02, 0.055, 0.16), 0.6), ('Burgundy', (0.32, 0.02, 0.03), 0.5), ('Sand', (0.48, 0.42, 0.31), 0.4)]
def _principled(m):
    if not m or not m.node_tree: return None
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
def _unlink(m, b, name):
    for l in list(m.node_tree.links):
        if l.to_node == b and l.to_socket.name == name: m.node_tree.links.remove(l)
cdir = _cars_dir() if ADD_CARS else None
if ADD_CARS and not cdir: print('!! cars folder not found — cars skipped (put CarConcept.glb + Ferrari458_Spider.glb in a "cars" folder)')
VARIANTS = {}
if cdir:
    C['car_assets'] = coll('12_CAR_ASSETS_do_not_render')
    for key, spec in CAR_ASSETS.items():
        ac = bpy.data.collections.new('ASSET_' + key); C['car_assets'].children.link(ac)
        def _find_lc(lc, name):
            if lc.collection.name == name: return lc
            for ch in lc.children:
                r_ = _find_lc(ch, name)
                if r_: return r_
        bpy.context.view_layer.active_layer_collection = _find_lc(bpy.context.view_layer.layer_collection, ac.name)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(cdir, spec['file']))
        new = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in new if o.type == 'MESH']
        bpy.context.view_layer.update()
        ws = [o.matrix_world @ Vector(c_) for o in meshes for c_ in o.bound_box]
        mn = Vector((min(w.x for w in ws), min(w.y for w in ws), min(w.z for w in ws))); mx = Vector((max(w.x for w in ws), max(w.y for w in ws), max(w.z for w in ws)))
        root = bpy.data.objects.new('CARROOT_' + key, None); ac.objects.link(root)
        for o in new:
            if o.parent is None: o.parent = root
        rz = math.pi / 2 if spec['front'] < 0 else -math.pi / 2
        cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
        root.rotation_euler = (0, 0, rz)
        root.location = (-(cx * math.cos(rz) - cy * math.sin(rz)), -(cx * math.sin(rz) + cy * math.cos(rz)), -mn.z)
        spec['length'] = mx.y - mn.y
        bpy.context.view_layer.update()
        # parked car: lights off, no logos / badges / branded plates
        mats = {m for o in meshes for m in o.data.materials if m}
        for m in mats:
            b_ = _principled(m)
            if not b_: continue
            if 'Emission Strength' in b_.inputs: b_.inputs['Emission Strength'].default_value = 0.0
            _unlink(m, b_, 'Emission Color')
            low = m.name.lower()
            if low.startswith('license'): _unlink(m, b_, 'Base Color'); b_.inputs['Base Color'].default_value = (0.92, 0.92, 0.90, 1)
            if low.startswith('tireside'): _unlink(m, b_, 'Base Color'); b_.inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1)
            if low.startswith('ferrari_yellow') or low.startswith('_0098_dodgerblue'): b_.inputs['Base Color'].default_value = (0.08, 0.08, 0.08, 1)
        # paint variants = linked duplicates (shared meshes) with an object-level body paint
        for pname, rgb, met in PAINTS:
            vc_ = bpy.data.collections.new(f'CARVAR_{key}_{pname}'); C['car_assets'].children.link(vc_)
            for o in meshes:
                d_ = o.copy(); d_.parent = None; d_.matrix_world = o.matrix_world.copy(); vc_.objects.link(d_)
                for sl in d_.material_slots:
                    if sl.material and any(sl.material.name.startswith(pn) for pn in spec['paint']):
                        pm = bpy.data.materials.get(f'Carpaint_{pname}')
                        if pm is None:
                            pm = sl.material.copy(); pm.name = f'Carpaint_{pname}'; b_ = _principled(pm)
                            if b_:
                                _unlink(pm, b_, 'Base Color'); b_.inputs['Base Color'].default_value = (*rgb, 1)
                                b_.inputs['Metallic'].default_value = met; b_.inputs['Roughness'].default_value = 0.28
                                setin(b_, 'Coat Weight', 1.0); setin(b_, 'Coat Roughness', 0.03)
                        sl.link = 'OBJECT'; sl.material = pm
            VARIANTS.setdefault(key, []).append(vc_)
    def _exclude(lc):
        if lc.collection.name.startswith(('ASSET_', 'CARVAR_', '12_CAR_ASSETS')): lc.exclude = True; return
        for ch in lc.children: _exclude(ch)
    _exclude(bpy.context.view_layer.layer_collection)
    rng = random.Random(SEED + 9); ncars = 0
    for st in DATA['stalls']:
        if not OCC[st['id']]: continue
        rr, v0, v1 = stall_row(st); f = frame(rr); vm = (v0 + v1) / 2
        key = 'concept' if (st['ev'] or rng.random() < CAR_ASSETS['concept']['share']) else 'spider'
        L_ = CAR_ASSETS[key]['length']
        e = bpy.data.objects.new('Car_' + st['id'], None); e.instance_type = 'COLLECTION'; e.instance_collection = rng.choice(VARIANTS[key])
        C['cars'].objects.link(e); e.parent = ROOT
        e.location = f(CS / 2 + 0.05 + L_ / 2, vm, 0.0)   # rear bumper just inside the stall (models are ~2.2 m wide)
        e.rotation_euler = (0, 0, heading(rr) + rng.uniform(-0.015, 0.015))
        ncars += 1
    print('cars placed:', ncars)

# =============================================================================
#  CAMERAS, SUN, SKY, RENDER
# =============================================================================
def tgt(nm, p):
    e = bpy.data.objects.new(nm, None); C['cam'].objects.link(e); e.parent = ROOT; e.location = p; return e
def cam(nm, p, t, lens):
    cd = bpy.data.cameras.new(nm); cd.lens = lens; cd.clip_start = 0.05; cd.clip_end = 2000
    o = bpy.data.objects.new(nm, cd); C['cam'].objects.link(o); o.parent = ROOT; o.location = p
    c = o.constraints.new('TRACK_TO'); c.target = t; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'; return o
c1 = cam('CAM_01_aerial', (28, -98, 44), tgt('T1', (50, -31, 0)), 34)
cam('CAM_02_main_aisle', (24.5, -29.6, 1.65), tgt('T2', (85, -27.6, 2.2)), 24)
cam('CAM_03_spur_under_canopy', (43.1, -52.5, 1.65), tgt('T3', (43.0, -24.0, 3.2)), 20)
cam('CAM_04_entry_gate', (1.2, -24.5, 1.7), tgt('T4', (24.0, -28.8, 1.4)), 28)
cam('CAM_05_EV_charging', (51.6, -28.4, 1.6), tgt('T5', (54.1, -36.3, 1.0)), 26)
cam('CAM_06_structure_detail', (30.0, -27.0, 1.4), tgt('T6', (25.4, -21.2, 3.6)), 22)
cam('CAM_07_aerial_low_SE', (104, -66, 14), tgt('T7', (55, -30, 2)), 30)
cam('CAM_08_visitor_parking', (9.8, 4.5, 1.7), tgt('T8', (3.5, -13.0, 1.1)), 26)
cam('CAM_09_rain_system_xray', (46.0, -78.0, 68.0), tgt('T9', (46.0, -28.0, -1.0)), 28)
cam('CAM_10_tank_T1_xray', (80.0, -28.5, 7.5), tgt('T10', (63.5, -30.5, -1.4)), 24)
sc.camera = c1
# sun (Mosul 36.4N, 21 March ~10:30): azimuth 135 deg, elevation 47 deg ; night: low moon-ish fill
az, el = math.radians(135), math.radians(47 if not NIGHT else 25)
ld = bpy.data.lights.new('SUN', 'SUN'); ld.energy = 0.08 if NIGHT else 3.3; ld.angle = math.radians(0.55)
ld.color = (0.6, 0.7, 1.0) if NIGHT else (1.0, 0.96, 0.9)
sun = bpy.data.objects.new('SUN_Mosul', ld); C['cam'].objects.link(sun)
to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
sun.rotation_mode = 'QUATERNION'; sun.rotation_quaternion = (-to_sun).to_track_quat('-Z', 'Y')
w = sc.world or bpy.data.worlds.new('World'); sc.world = w
try: w.use_nodes = True
except Exception: pass
nt = w.node_tree; nt.nodes.clear()
sky = nt.nodes.new('ShaderNodeTexSky'); bgn = nt.nodes.new('ShaderNodeBackground'); out = nt.nodes.new('ShaderNodeOutputWorld')
for t in ('MULTIPLE_SCATTERING', 'NISHITA', 'HOSEK_WILKIE'):
    try: sky.sky_type = t; break
    except Exception: pass
try:
    sky.sun_disc = False; sky.sun_elevation = el; sky.sun_rotation = math.atan2(to_sun.x, to_sun.y) if False else (math.pi / 2 - math.atan2(to_sun.y, to_sun.x))
    sky.altitude = 230.0; sky.air_density = 1.0; sky.aerosol_density = 2.2
except Exception: pass
nt.links.new(sky.outputs[0], bgn.inputs[0]); nt.links.new(bgn.outputs[0], out.inputs[0])
bgn.inputs[1].default_value = 0.004 if NIGHT else 0.17
try: sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
except Exception: pass
sc.render.resolution_x = 1920; sc.render.resolution_y = 1080
for vt, lk in (('AgX', 'AgX - Medium High Contrast'), ('AgX', 'Medium High Contrast'), ('Filmic', 'Medium High Contrast')):
    try: sc.view_settings.view_transform = vt; sc.view_settings.look = lk; break
    except Exception: continue
sc.view_settings.exposure = 2.5 if NIGHT else -0.15
print('SUSTAINABLE GARAGE (pro) built:', len(DATA['stalls']), 'stalls,', len(DATA['cols']), 'columns,',
      sum(o.get('modules', 0) for o in bpy.data.objects), 'PV modules')
