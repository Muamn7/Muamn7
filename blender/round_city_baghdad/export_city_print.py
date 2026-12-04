"""
City-only 3D-print export of the Round City (no river, no trees, no display board).

  blender -b -P export_city_print.py -- --diameter 400 --height 85 --out ./print_city
  python export_city_print.py --diameter 400 --height 85                 (bpy module)

--diameter  outer diameter of the city (edge of the moat kerb) in mm      (default 400)
--height    total height in mm; heights are exaggerated to reach it,
            the two big domes keep their proportions; 0 = uniform scale  (default 85)
--min-d     minimum diameter of thin poles in mm                         (default 0.9)
--gap       clearance between the centre piece and the ring, mm          (default 0.2)

Writes:
  city_<D>mm_full.stl        - the whole city in one piece (needs a >= 400 mm bed at D=400)
  city_<D>mm_center.stl      - the round centre (court, palace, mosque, green ring)
  city_<D>mm_ring_E/N/W/S.stl - four ring quarters, cut on the diagonals (gates, avenues
                               and the north spire stay whole), rotated to lie in a square
"""
import math
import os
import struct
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh in the bpy module)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_round_city as city  # noqa: E402

SPLIT_R = city.R_GREEN_OUT          # centre piece = everything inside the green ring's edge
OUTER_R = city.R_KERB               # outer edge of the city
DOMES = ("Golden_Dome", "Blue_Dome")


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    o = {"diameter": 400.0, "height": 85.0, "min_d": 0.9, "gap": 0.2,
         "out": os.path.join(os.path.dirname(os.path.abspath(__file__)), "print_city")}
    for i, a in enumerate(argv):
        if a in ("--diameter", "--height", "--min-d", "--gap"):
            o[a[2:].replace("-", "_")] = float(argv[i + 1])
        elif a == "--out":
            o["out"] = argv[i + 1]
    return o


def build_city_only(mm, min_d):
    city.PRINT.update(on=True, min_r=0.5 * min_d / mm, split_r=SPLIT_R)
    city.clear_scene()
    random_state = city.random.getstate()
    city.random.seed(762)
    city.make_materials()
    c = city.new_coll("City_Print")
    city.build_ground(c)
    city.build_walls(c)
    city.build_avenues(c)
    city.build_houses(c)
    city.build_palace(c)
    city.build_mosque(c)
    city.build_court_buildings(c)
    city.random.setstate(random_state)


def object_bmesh(ob, zk):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if ob.name in DOMES and zk != 1.0:          # pre-shrink so the dome keeps its shape after zk
        z0 = min(v.co.z for v in bm.verts)
        for v in bm.verts:
            v.co.z = z0 + (v.co.z - z0) / zk
    return bm


def keep_faces(bm, pred):
    lay = bm.faces.layers.float.get("part_rmin")
    dead = [f for f in bm.faces if not pred(f[lay])]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")


def cut_keep_positive(bm, normal):
    """Bisect with a vertical plane through the origin, keep the positive side, cap the cut."""
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, 0), plane_no=normal,
                           clear_inner=True, clear_outer=False)
    boundary = [e for e in bm.edges if e.is_boundary]
    if boundary:
        bmesh.ops.holes_fill(bm, edges=boundary, sides=0)


def collect(bms, transform):
    """Triangles of a list of bmeshes, in mm, after a 4x4 transform. Returns (tris, open_edges)."""
    tris, open_edges = [], 0
    for bm in bms:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        open_edges += sum(1 for e in bm.edges if len(e.link_faces) != 2)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.verts.index_update()
        co = np.array([(transform @ v.co)[:] for v in bm.verts], dtype=np.float64)
        idx = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)
        if len(idx):
            tris.append(co[idx])
    return np.concatenate(tris), open_edges


def write_stl(path, tri, title):
    tri = tri.copy()
    tri[..., 2] -= tri[..., 2].min()
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = np.linalg.norm(n, axis=1)
    keep = a > 1e-12
    tri, n = tri[keep], n[keep] / a[keep, None]
    rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(title.encode()[:80].ljust(80, b" "))
        fh.write(struct.pack("<I", len(tri)))
        fh.write(rec.tobytes())
    ext = tri.reshape(-1, 3)
    return ext.max(0) - ext.min(0), len(tri)


def main():
    o = args()
    mm = o["diameter"] / (2 * OUTER_R)
    build_city_only(mm, o["min_d"])
    meshes = [ob for ob in bpy.data.objects if ob.type == "MESH"]

    zmin = min(min((ob.matrix_world @ v.co).z for v in ob.data.vertices) for ob in meshes)
    zmax = max(max((ob.matrix_world @ v.co).z for v in ob.data.vertices) for ob in meshes)
    natural_h = (zmax - zmin) * mm
    zk = (o["height"] / natural_h) if o["height"] > 0 else 1.0
    # the dome compensation lowers the tallest point only if a dome is the tallest part,
    # which is not the case here (the north spire is), so zk gives the requested height.
    S = Matrix.Diagonal((mm, mm, mm * zk, 1.0))
    print(f"[city] {mm:.4f} mm/unit, natural height {natural_h:.1f} mm, vertical factor {zk:.3f}")

    os.makedirs(o["out"], exist_ok=True)
    tag = f"city_{int(o['diameter'])}mm"
    report = []

    def save(name, bms, transform):
        tri, open_e = collect(bms, transform)
        size, ntri = write_stl(os.path.join(o["out"], f"{tag}_{name}.stl"), tri, f"Round City {name}")
        report.append((name, size, ntri, open_e))
        print(f"[city] {name:8s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f} mm  "
              f"{ntri:,} tris  open edges: {open_e}")

    # 1) whole city in one piece
    save("full", [object_bmesh(ob, zk) for ob in meshes], S)

    # 2) centre piece, shrunk by the clearance gap so it drops into the ring
    k = (SPLIT_R * mm - o["gap"]) / (SPLIT_R * mm)
    centre = []
    for ob in meshes:
        bm = object_bmesh(ob, zk)
        keep_faces(bm, lambda r: r < SPLIT_R - 0.05)
        if bm.faces:
            centre.append(bm)
    save("center", centre, Matrix.Diagonal((k, k, 1.0, 1.0)) @ S)

    # 3) four ring quarters, cut on the diagonals, each rotated into the +X/+Y quadrant
    for name, phi in (("ring_E", 0.0), ("ring_N", 90.0), ("ring_W", 180.0), ("ring_S", 270.0)):
        b0, b1 = math.radians(phi - 45.0), math.radians(phi + 45.0)
        parts = []
        for ob in meshes:
            bm = object_bmesh(ob, zk)
            keep_faces(bm, lambda r: r >= SPLIT_R - 0.05)
            if not bm.faces:
                bm.free()
                continue
            cut_keep_positive(bm, Vector((-math.sin(b0), math.cos(b0), 0.0)))
            if bm.faces:
                cut_keep_positive(bm, Vector((math.sin(b1), -math.cos(b1), 0.0)))
            if bm.faces:
                parts.append(bm)
        rot = Matrix.Rotation(-b0, 4, "Z")
        save(name, parts, S @ rot)


if __name__ == "__main__":
    main()
