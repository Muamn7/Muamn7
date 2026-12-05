"""One coloured 3MF per cell core with every organelle as its own piece in its ORIGINAL colour + the cytoplasm alone.
Pieces lie on the bed ready to print; colours are grouped into plates of <= 4 (AD5X slots), each plate named with
its slot colours. Usage: python sep3mf.py <sep_out/PLATE> <out.3mf>"""
import sys, os, re, json, struct, zipfile, uuid
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
BED, MARGIN, GAP = 220.0, 6.0, 4.0
FIL = {  # original colours of the full model
    "Cytoplasm_T": ("Mandarin", "PLA Matte Mandarin Orange", "F99963"), "Cytoplasm_M": ("Pink", "PLA Matte Sakura Pink", "E8AFCF"),
    "Cristae": ("Red", "PLA Basic Red", "C12E1F"), "Granules": ("Red", "PLA Basic Red", "C12E1F"),
    "ER": ("Terracotta", "PLA Matte Terracotta", "B15533"), "T_Golgi": ("Terracotta", "PLA Matte Terracotta", "B15533"),
    "M_Golgi": ("Indigo", "PLA Basic Indigo Purple", "482960"), "Rough_ER": ("Indigo", "PLA Basic Indigo Purple", "482960"),
    "Lysosome": ("Green", "PLA Basic Bambu Green", "00AE42"), "Lysosomes_dense": ("Plum", "PLA Matte Plum", "950051"),
    "Mitochondria": ("Orange", "PLA Basic Orange", "FF6A13"), "Nucleolus": ("Chocolate", "PLA Matte Dark Chocolate", "4D3324"),
    "Phagosome_core": ("Chocolate", "PLA Matte Dark Chocolate", "4D3324"), "T_Nucleus": ("Brown", "PLA Basic Brown", "9D432C"),
    "M_Nucleus": ("Purple", "PLA Basic Purple", "5E43B7"), "Phagosome": ("Mandarin", "PLA Matte Mandarin Orange", "F99963"),
    "Vesicles": ("Yellow", "PLA Basic Yellow", "F4EE2A"), "Vesicles_MVB": ("Magenta", "PLA Basic Magenta", "EC008C"),
}


def colour(org, cell):
    for k in (org, org[2:]):
        if k in FIL:
            return FIL[k]
    raise KeyError(org)


def read_stl(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[80:84])[0]
    rec = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    v, inv = np.unique(rec["v"].astype(np.float64).reshape(-1, 3), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    return v, f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def rot_to(a, b):
    """rotation matrix taking unit vector a to unit vector b"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -0.999999:
        ax = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
        ax /= np.linalg.norm(ax)
        return 2 * np.outer(ax, ax) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


objects = []                                              # (name, [(colour, partname, V, F)], is_piece)
title = _t if (_t := __import__("os").environ.get("GTITLE")) else "Macrophage_Gap_Fill_Pieces"
for src in SRC.split(","):
    man = json.load(open(os.path.join(src, "manifest.json")))
    cell = "T" if man["plate"].startswith("E1") else "M"
    tag = {"T": "Tcell", "M": "Macrophage"}[cell]
    cyc = FIL["Cytoplasm_" + cell]
    parts = []
    for f in man["cytoplasm"]:
        V, F = read_stl(os.path.join(src, f))
        parts.append((cyc, f[:-4], V, F))
    if parts:
        objects.append((tag + "_Cytoplasm", parts, False))
    groups = {}
    for p in man["pieces"]:
        groups.setdefault(p["group"], []).append(p)
    for gid, mem in sorted(groups.items()):
        main = max(mem, key=lambda p: p["vol"])
        parts = []
        host = lambda p: 0 if p["organelle"][2:] in ("Mitochondria", "Nucleus", "Phagosome") else 1
        for p in sorted(mem, key=lambda p: (host(p), -p["vol"])):  # the host organelle first: its colour is the plate
            V, F = read_stl(os.path.join(src, p["file"]))
            parts.append((colour(p["organelle"], cell), p["file"][:-4], V, F))
        allv = np.vstack([q[2] for q in parts])
        n = main["normal"]
        if n is None:
            c = allv.mean(0); w, E = np.linalg.eigh(np.cov((allv - c).T)); n = E[:, 0]
        thin = any(p["thin"] for p in mem)
        R = rot_to(n, (0, 0, -1) if thin else (0, 0, 1))
        rv = allv @ R.T
        xy = rv[:, :2] - rv[:, :2].mean(0)
        w, E = np.linalg.eigh(np.cov(xy.T))
        a = E[:, 1]
        ang = -np.arctan2(a[1], a[0])
        Rz = np.array([[np.cos(ang), -np.sin(ang), 0], [np.sin(ang), np.cos(ang), 0], [0, 0, 1]])
        R = Rz @ R
        parts = [(c_, nm, V @ R.T, F) for c_, nm, V, F in parts]
        name = "Hole" + main["file"][:-4]
        objects.append((name, parts, True))
# normalise: xy centred, z from 0
prep = []
for name, parts, is_piece in objects:
    allv = np.vstack([q[2] for q in parts])
    lo, hi = allv.min(0), allv.max(0)
    off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    prep.append((name, [(c_, nm, V - off, F) for c_, nm, V, F in parts], is_piece, hi - lo))

# tiny pieces (granules, vesicles) as single objects make Orca ask "inches? convert" and blow them up x25.4: put all
# the small pieces of one colour into ONE object (its parts lie in a row, 3 mm apart, each printed on its own)
SMALL = 10.0
merged, keep = {}, []
for o in prep:
    name, parts, is_piece, size = o
    if is_piece and max(size) < SMALL:
        merged.setdefault(parts[0][0][0], []).append(o)
    else:
        keep.append(o)
for col, lst in sorted(merged.items()):
    parts, x, y, row_d, W = [], 0.0, 0.0, 0.0, 60.0
    for name, ps, _, size in sorted(lst, key=lambda o: -o[3][1]):
        if x + size[0] > W:
            x, y, row_d = 0.0, y + row_d + 3.0, 0.0
        sh = np.array([x + size[0] / 2, y + size[1] / 2, 0])
        parts += [(c_, name + "__" + nm, V + sh, F) for c_, nm, V, F in ps]
        x += size[0] + 3.0
        row_d = max(row_d, size[1])
    allv = np.vstack([q[2] for q in parts])
    lo, hi = allv.min(0), allv.max(0)
    off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    keep.append(("Small_pieces_" + col, [(c_, nm, V - off, F) for c_, nm, V, F in parts], True, hi - lo))
for o in [o for o in keep if o[0].startswith("Small_pieces_") and max(o[3]) < SMALL]:   # still tiny: ride along
    keep.remove(o)                                        # with the biggest piece of its colour (or any piece)
    cands = [t for t in keep if t[2] and t[1][0][0][0] == o[1][0][0][0]] or [t for t in keep if t[2]]
    t = max(cands, key=lambda t: t[3][0] * t[3][1])
    sh = np.array([t[3][0] / 2 + 3.0 + o[3][0] / 2, 0, 0])
    parts = t[1] + [(c_, nm, V + sh, F) for c_, nm, V, F in o[1]]
    allv = np.vstack([q[2] for q in parts])
    lo, hi = allv.min(0), allv.max(0)
    off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    keep[keep.index(t)] = (t[0] + "_and_small", [(c_, nm, V - off, F) for c_, nm, V, F in parts], True, hi - lo)
prep = keep

# plates: ONE colour per plate (all the green pieces of both cells together, all the red ...). A piece made of two
# colours (mitochondrion + cristae, nucleus + nucleolus, phagosome + its core) goes with its main colour (slot 1).
import os as _os
BINS = [b.split("+") for b in _os.environ.get("GBINS", "Orange+Green+Mandarin+Yellow,Chocolate+Magenta+Plum+Red").split(",")]
main_col = [o[1][0][0][0] for o in prep]
cols_of = [{q[0][0] for q in o[1]} for o in prep]
home = [next(k for k, b in enumerate(BINS) if c <= set(b)) for c in cols_of]   # first plate that has all its colours
bins = [BINS[k] for k in sorted(set(home))]
home = [bins.index(BINS[k]) for k in home]
plates = []                                               # (colour list, [(obj index, cx, cy)])
for b in bins:
    objs = [i for i in range(len(prep)) if bins[home[i]] is b]
    order = sorted(objs, key=lambda i: -prep[i][3][1])
    cur, x, y, shelf = [], MARGIN, MARGIN, 0.0
    for i in order:
        w, d = prep[i][3][0], prep[i][3][1]
        if x + w > BED - MARGIN:
            x, y, shelf = MARGIN, y + shelf + GAP, 0.0
        if y + d > BED - MARGIN:
            plates.append((b, cur)); cur, x, y, shelf = [], MARGIN, MARGIN, 0.0
        cur.append((i, x + w / 2, y + d / 2))
        x += w + GAP
        shelf = max(shelf, d)
    plates.append((b, cur))
for b, cur in plates:                                     # centre each plate's layout on the bed
    if not cur:
        continue
    lo = np.min([[cx - prep[i][3][0] / 2, cy - prep[i][3][1] / 2] for i, cx, cy in cur], axis=0)
    hi = np.max([[cx + prep[i][3][0] / 2, cy + prep[i][3][1] / 2] for i, cx, cy in cur], axis=0)
    sh = (BED - (hi - lo)) / 2 - lo
    cur[:] = [(i, cx + sh[0], cy + sh[1]) for i, cx, cy in cur]
    for i, cx, cy in cur:
        s_ = prep[i][3]
        if s_[0] > BED - 6 or s_[1] > BED - 6:
            print("  !! %s does not fit" % prep[i][0])

# ------------------------------------------------------------------ write
def fmt_mesh(V, F):
    vs = "\n".join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(v) for v in V)
    ts = "\n".join('     <triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t) for t in F)
    return "    <mesh>\n     <vertices>\n%s\n     </vertices>\n     <triangles>\n%s\n     </triangles>\n    </mesh>\n" % (vs, ts)


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
U = lambda: str(uuid.uuid4())
allc = sorted({q[0] for o in prep for q in o[1]})
mi = {c: k for k, c in enumerate(allc)}
base = '   <basematerials id="900">\n%s   </basematerials>\n' % "".join(
    '    <base name="%s" displaycolor="#%sFF"/>\n' % (c[0], c[2]) for c in allc)
sub_path = "/3D/Objects/object_1.model"
_r = round(len(plates) ** 0.5)                            # Orca's plate grid: columns as PartPlateList::compute_colum_count
NCOL = _r + 1 if len(plates) ** 0.5 > _r else _r
sub, main_objs, items, cfg, plate_xml = [], [], [], [], []
mesh_id, obj_id, ident = 1, 1000, 100
report = []
for k, (b, cur) in enumerate(plates):
    slot = {c: s + 1 for s, c in enumerate(b)}
    pname = "Plate %d - slots: %s" % (k + 1, ", ".join("%d %s" % (slot[c], c) for c in b))
    report.append(pname)
    inst = []
    for i, cx, cy in cur:
        name, parts, is_piece, size = prep[i]
        comps, cparts = [], []
        for c_, nm, V, F in parts:
            sub.append('  <object id="%d" p:UUID="%s" type="model" pid="900" pindex="%d">\n%s  </object>\n'
                       % (mesh_id, U(), mi[c_], fmt_mesh(V, F)))
            comps.append('    <component p:path="%s" objectid="%d" p:UUID="%s" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
                         % (sub_path, mesh_id, U()))
            cparts.append('    <part id="%d" subtype="normal_part">\n      <metadata key="name" value="%s__%s"/>\n'
                          '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                          '      <metadata key="extruder" value="%d"/>\n    </part>\n' % (mesh_id, c_[0], nm, slot[c_[0]]))
            mesh_id += 1
        main_objs.append('  <object id="%d" p:UUID="%s" type="model">\n   <components>\n%s   </components>\n  </object>\n'
                         % (obj_id, U(), "".join(comps)))
        items.append('  <item objectid="%d" p:UUID="%s" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0"/>\n'
                     % (obj_id, U(), cx + (k % NCOL) * BED * 1.2, cy - (k // NCOL) * BED * 1.2))
        comp = '    <metadata key="xy_contour_compensation" value="-0.1"/>\n' if is_piece else ""
        cfg.append('  <object id="%d">\n    <metadata key="name" value="%s"/>\n    <metadata key="extruder" value="%d"/>\n%s%s  </object>\n'
                   % (obj_id, name, slot[parts[0][0][0]], comp, "".join(cparts)))
        inst.append('    <model_instance>\n      <metadata key="object_id" value="%d"/>\n      <metadata key="instance_id" value="0"/>\n'
                    '      <metadata key="identify_id" value="%d"/>\n    </model_instance>\n' % (obj_id, ident))
        report.append("     %-34s %5.1f x %5.1f x %5.1f  %s" % (name, *size, " + ".join(sorted({q[0][0] for q in parts}))))
        obj_id += 1
        ident += 1
    plate_xml.append('  <plate>\n    <metadata key="plater_id" value="%d"/>\n    <metadata key="plater_name" value="%s"/>\n'
                     '    <metadata key="locked" value="false"/>\n%s  </plate>\n' % (k + 1, pname, "".join(inst)))
model_main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
              ' <metadata name="Application">OrcaSlicer-2.3.0</metadata>\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
              ' <metadata name="Title">%s</metadata>\n <metadata name="Designer">immune synapse model - AD5X 30 cm</metadata>\n'
              ' <resources>\n%s </resources>\n <build p:UUID="%s">\n%s </build>\n</model>\n'
              % (NS, title, "".join(main_objs), U(), "".join(items)))
model_sub = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
             ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n%s%s </resources>\n <build/>\n</model>\n'
             % (NS, base, "".join(sub)))
settings = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n%s%s</config>\n' % ("".join(cfg), "".join(plate_xml))
ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
          ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
          ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
          ' <Default Extension="config" ContentType="text/xml"/>\n</Types>\n')
rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
         ' <Relationship Target="%s" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n' % sub_path)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.writestr("[Content_Types].xml", ctypes)
    z.writestr("_rels/.rels", rels)
    z.writestr("3D/3dmodel.model", model_main)
    z.writestr("3D/_rels/3dmodel.model.rels", mrels)
    z.writestr("3D/Objects/object_1.model", model_sub)
    z.writestr("Metadata/model_settings.config", settings)
if len(sys.argv) > 3:                                     # also the laid-out plates as STL folders (plate_k/slotN_Colour__part.stl)
    for k, (b_, cur) in enumerate(plates):
        slot = {c: s + 1 for s, c in enumerate(b_)}
        dk = os.path.join(sys.argv[3], "%s_plate%d" % (title, k + 1))
        os.makedirs(dk, exist_ok=True)
        for i, cx, cy in cur:
            for c_, nm, V, F in prep[i][1]:
                T = (V + np.array([cx, cy, 0]))[F].astype("<f4")
                nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
                rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
                rec["n"], rec["v"] = nrm, T
                fn_ = os.path.join(dk, "slot%d_%s__%s__%s.stl" % (slot[c_[0]], c_[0], prep[i][0], nm))
                with open(fn_, "wb") as fh:
                    fh.write(b"immune synapse AD5X".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())
print("%s  %d objects, %d plates, %.1f MB" % (os.path.basename(OUT), len(prep), len(plates), os.path.getsize(OUT) / 1e6))
print("\n".join(report))
