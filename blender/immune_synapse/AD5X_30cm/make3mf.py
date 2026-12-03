"""Per-plate coloured 3MF projects for OrcaSlicer / Orca-Flashforge (Flashforge AD5X, 4 slots).

Each plate folder of slot#_Colour__part.stl files becomes ONE .3mf:
  * parts of one printed piece = one multi-part object, every part assigned to its AD5X slot (extruder 1-4)
  * loose pieces (dowel pins, clips, collars, rods, receptors...) = separate objects, laid out on the 220 x 220 bed
  * labels / plaque laid flat with the text up, L-rods and wires laid flat
  * core-3MF base materials carry the filament colours for other viewers
Usage: python make3mf.py <print_files dir> <plates_report.txt> <out dir>
"""
import sys, os, re, struct, zipfile, uuid
import numpy as np

SRC, REPORT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
BED, MARGIN, GAP = 220.0, 6.0, 5.0

HEX = {}
for line in open(REPORT):
    for name, hexc in re.findall(r"(\w+) \(PLA [^#]*#([0-9A-Fa-f]{6})\)", line):
        HEX[name] = hexc.upper()


def read_stl(path):
    with open(path, "rb") as fh:
        fh.read(80)
        n = struct.unpack("<I", fh.read(4))[0]
        data = np.frombuffer(fh.read(n * 50), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    tri = data["v"].astype(np.float64).reshape(-1, 3)
    key = tri
    verts, inv = np.unique(key, axis=0, return_inverse=True)
    faces = inv.reshape(-1, 3)
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    return verts, faces[ok]


def parse(fn):
    m = re.match(r"slot(\d)_(\w+?)__(.+)\.stl$", fn)
    return int(m.group(1)), m.group(2), m.group(3)


def pca_frame(pts, mode, ref=None):
    """rotation rows: mode 'flat' -> thinnest axis to +Z (towards ref), longest to X; 'long' -> longest axis to X, thinnest to Z"""
    c = pts.mean(axis=0)
    w, V = np.linalg.eigh(np.cov((pts - c).T))
    a_long, a_mid, a_thin = V[:, 2], V[:, 1], V[:, 0]
    z = a_thin
    if ref is not None and np.dot(ref - c, z) < 0:
        z = -z
    x = a_long - z * np.dot(a_long, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.array([x, y, z])


# ------------------------------------------------------------------ objects per plate
def plan(plate, files):
    """-> list of objects: (name, [(file, slot, colour, partname)], orient)"""
    info = {f: parse(f) for f in files}
    by = lambda pred: [f for f in files if pred(info[f][2])]
    objs = []
    if plate == "E2_T_Cell_Shell":                    # lower cup rim up, upper cap turned over (rim on the bed)
        for f in files:
            objs.append((info[f][2], [f], "flip" if "Upper" in info[f][2] else None))
    elif plate in ("D1_Macrophage_Shell_Lower", "D2_Macrophage_Shell_Upper"):   # one shell (+ the organelle bits in it)
        objs.append(("Macrophage_Shell_" + ("Upper" if "Upper" in plate else "Lower"), list(files),
                     "flip" if "Upper" in plate else None))
    elif plate in ("C_Macrophage_Left", "D_Macrophage_Right", "E_T_Cell", "E1_T_Cell_Core", "C_Macrophage_Core"):
        loose = by(lambda n: "Dowel_Pins" in n)
        main = [f for f in files if f not in loose]
        title = {"C_Macrophage_Left": "Macrophage_Left_Half", "D_Macrophage_Right": "Macrophage_Right_Half", "E_T_Cell": "Helper_T_Cell",
                 "E1_T_Cell_Core": "Helper_T_Cell_Core", "C_Macrophage_Core": "Macrophage_Core"}[plate]
        objs.append((title, main, None))
        for f in loose:
            objs.append((info[f][2], [f], None))
    elif plate.startswith("A"):
        for f in files:
            objs.append((info[f][2], [f], None))
    elif plate == "B_Labels_Plaque_Gold":
        used = set()
        groups = {}
        for f in files:
            n = info[f][2]
            m = re.match(r"(Label_\d+_[a-z0-9]+)_(Plate|Text)$", n) or re.match(r"(Plaque)_(Plate|Text|Screws)$", n)
            if m:
                groups.setdefault(m.group(1), []).append(f)
                used.add(f)
        for g in sorted(groups):
            objs.append((g, sorted(groups[g]), "flat"))
        for f in files:
            if f not in used:
                objs.append((info[f][2], [f], None))
    else:  # F, G
        for f in files:
            n = info[f][2]
            orient = "long" if n.startswith(("Wire_", "Rod_")) else None
            objs.append((n, [f], orient))
    return objs, info


def pack(sizes):
    """shelf packing of (w, d) footprints on the bed; returns centre xy per item and the plate index"""
    if len(sizes) == 1:                               # a single part: bed centre (the macrophage cap is 210 mm wide)
        return [(BED / 2, BED / 2, 0)]
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos = [None] * len(sizes)
    plate, x, y, shelf_d = 0, MARGIN, MARGIN, 0.0
    for i in order:
        w, d = sizes[i]
        if x + w > BED - MARGIN + 1e-6:
            x, y, shelf_d = MARGIN, y + shelf_d + GAP, 0.0
        if y + d > BED - MARGIN + 1e-6:
            plate, x, y, shelf_d = plate + 1, MARGIN, MARGIN, 0.0
        pos[i] = (x + w / 2, y + d / 2, plate)
        x += w + GAP
        shelf_d = max(shelf_d, d)
    return pos


def fmt_mesh(V, F):
    vs = "\n".join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(v) for v in V)
    ts = "\n".join('     <triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t) for t in F)
    return "    <mesh>\n     <vertices>\n%s\n     </vertices>\n     <triangles>\n%s\n     </triangles>\n    </mesh>\n" % (vs, ts)


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
U = lambda: str(uuid.uuid4())


def build_plate(plate):
    d = os.path.join(SRC, plate)
    files = sorted(f for f in os.listdir(d) if f.endswith(".stl"))
    objs, info = plan(plate, files)
    colours = sorted({(info[f][0], info[f][1]) for f in files})
    mat_index = {c: i for i, c in enumerate(colours)}

    # load, orient, centre every object (object coordinates: xy centred, z from 0)
    meshes = {f: read_stl(os.path.join(d, f)) for f in files}
    prepared = []
    for name, fl, orient in objs:
        allv = np.vstack([meshes[f][0] for f in fl])
        R = np.eye(3)
        if orient == "flat":
            plate_f = [f for f in fl if info[f][2].endswith("_Plate")][0]
            text_c = np.vstack([meshes[f][0] for f in fl if info[f][2].endswith("_Text")]).mean(axis=0)
            R = pca_frame(meshes[plate_f][0], "flat", text_c)
        elif orient == "flip":
            R = np.diag([1.0, -1.0, -1.0])
        elif orient == "long":
            R = pca_frame(allv, "long")
        rv = allv @ R.T
        lo, hi = rv.min(axis=0), rv.max(axis=0)
        off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
        parts = []
        for f in fl:
            V, F = meshes[f]
            parts.append((f, V @ R.T - off, F))
        prepared.append((name, parts, hi - lo))
    pos = pack([(s[0], s[1]) for _, _, s in prepared])
    if plate == "E2_T_Cell_Shell" and len(prepared) == 2:   # two near-elliptical shells: diagonal fit on one bed
        h = [p_[2] for p_ in prepared]
        a0 = (3.5 + h[0][0] / 2, 3.5 + h[0][1] / 2)
        a1 = (BED - 3.5 - h[1][0] / 2, BED - 3.5 - h[1][1] / 2)
        pos = [(a0[0], a0[1], 0), (a1[0], a1[1], 0)]
    # footprint check on a 0.5 mm raster: parts on the same plate keep >= 2 mm apart and stay on the bed
    res = 0.5
    occ = {}
    for (name, parts, size), (cx, cy, pl) in zip(prepared, pos):
        pts = np.vstack([V for _, V, _ in parts])[:, :2] + np.array([cx, cy])
        if pts.min() < 0 or pts.max() > BED:
            print("  !! %s leaves the bed" % name)
        g = np.zeros((int(BED / res) + 1,) * 2, bool)
        ij = np.clip((pts / res).astype(int), 0, g.shape[0] - 1)
        g[ij[:, 0], ij[:, 1]] = True
        k = int(2.0 / res)
        gd = g.copy()
        for dx in range(-k, k + 1):
            for dy in range(-k, k + 1):
                gd |= np.roll(np.roll(g, dx, 0), dy, 1)
        if pl in occ and (occ[pl] & gd).any():
            print("  !! %s overlaps another part" % name)
        occ[pl] = occ.get(pl, np.zeros_like(g)) | g
    n_plates = max(p[2] for p in pos) + 1
    for (name, parts, size), p in zip(prepared, pos):
        if size[0] > BED - 2 * 3.0 or size[1] > BED - 2 * 3.0 or size[2] > BED:     # >= 3 mm from the bed edge
            print("  !! %s does not fit: %s" % (name, np.round(size, 1)))

    # ---------------------------------------------------------- write the package
    out = os.path.join(OUT, plate + ".3mf")
    sub_path = "/3D/Objects/object_1.model"
    sub, main_objs, items, cfg_objs, plates_inst = [], [], [], [], {}
    mesh_id, obj_id, ident = 1, 1000, 100
    base = '   <basematerials id="900">\n%s   </basematerials>\n' % "".join(
        '    <base name="slot%d %s" displaycolor="#%sFF"/>\n' % (s, c, HEX.get(c, "808080")) for s, c in colours)
    for (name, parts, size), (cx, cy, pl) in zip(prepared, pos):
        comps, cparts = [], []
        for f, V, F in parts:
            slot, colour, pname = info[f]
            sub.append('  <object id="%d" p:UUID="%s" type="model" pid="900" pindex="%d">\n%s  </object>\n'
                       % (mesh_id, U(), mat_index[(slot, colour)], fmt_mesh(V, F)))
            comps.append('    <component p:path="%s" objectid="%d" p:UUID="%s" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
                         % (sub_path, mesh_id, U()))
            cparts.append('    <part id="%d" subtype="normal_part">\n'
                          '      <metadata key="name" value="%s"/>\n'
                          '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                          '      <metadata key="extruder" value="%d"/>\n'
                          '    </part>\n' % (mesh_id, "slot%d_%s__%s" % (slot, colour, pname), slot))
            mesh_id += 1
        first_slot = info[parts[0][0]][0]
        main_objs.append('  <object id="%d" p:UUID="%s" type="model">\n   <components>\n%s   </components>\n  </object>\n'
                         % (obj_id, U(), "".join(comps)))
        px = cx + pl * BED * 1.2                          # Orca lays further plates out to the right
        items.append('  <item objectid="%d" p:UUID="%s" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0"/>\n'
                     % (obj_id, U(), px, cy))
        cfg_objs.append('  <object id="%d">\n    <metadata key="name" value="%s"/>\n    <metadata key="extruder" value="%d"/>\n%s  </object>\n'
                        % (obj_id, name, first_slot, "".join(cparts)))
        plates_inst.setdefault(pl, []).append(
            '    <model_instance>\n      <metadata key="object_id" value="%d"/>\n      <metadata key="instance_id" value="0"/>\n'
            '      <metadata key="identify_id" value="%d"/>\n    </model_instance>\n' % (obj_id, ident))
        obj_id += 1
        ident += 1

    model_main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
                  ' <metadata name="Application">OrcaSlicer-2.3.0</metadata>\n'
                  ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
                  ' <metadata name="Title">%s</metadata>\n'
                  ' <metadata name="Designer">immune synapse model - AD5X 30 cm</metadata>\n'
                  ' <resources>\n%s </resources>\n <build p:UUID="%s">\n%s </build>\n</model>\n'
                  % (NS, plate, "".join(main_objs), U(), "".join(items)))
    model_sub = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
                 ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
                 ' <resources>\n%s%s </resources>\n <build/>\n</model>\n' % (NS, base, "".join(sub)))
    plate_xml = "".join('  <plate>\n    <metadata key="plater_id" value="%d"/>\n    <metadata key="plater_name" value="%s"/>\n'
                        '    <metadata key="locked" value="false"/>\n%s  </plate>\n'
                        % (k + 1, plate if n_plates == 1 else "%s_%d" % (plate, k + 1), "".join(plates_inst[k]))
                        for k in sorted(plates_inst))
    settings = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n%s%s</config>\n' % ("".join(cfg_objs), plate_xml)
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
              ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
              ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
              ' <Default Extension="config" ContentType="text/xml"/>\n</Types>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
            '</Relationships>\n')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
             ' <Relationship Target="%s" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
             '</Relationships>\n' % sub_path)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model_main)
        z.writestr("3D/_rels/3dmodel.model.rels", mrels)
        z.writestr("3D/Objects/object_1.model", model_sub)
        z.writestr("Metadata/model_settings.config", settings)
    print("%-22s objects=%2d parts=%3d plates=%d slots=%s  %.1f MB" % (
        plate, len(prepared), mesh_id - 1, n_plates, ", ".join("%d %s" % c for c in colours), os.path.getsize(out) / 1e6))
    for (name, parts, size), (cx, cy, pl) in zip(prepared, pos):
        print("     %-24s %5.1f x %5.1f x %5.1f  at (%.0f, %.0f) plate %d" % (name, *size, cx, cy, pl + 1))


for p in sorted(os.listdir(SRC)):
    if os.path.isdir(os.path.join(SRC, p)):
        build_plate(p)
