"""
3D-print export of the Round City model.

Builds the scene from build_round_city.py in *print mode* (every part a closed solid,
no zero-thickness decals, minimum radius for thin poles, trees as self-supporting
mounds, palms with a 45-degree crown) and writes ONE binary STL in millimetres,
lying flat on the build plate (Z = 0 at the bottom of the board).

  blender -b -P export_print_stl.py -- --size 200 --out ./print
  python export_print_stl.py --size 200 --out ./print            (bpy module)

--size  : width of the square display board in mm (default 200 -> fits a 220 mm bed)
--min-d : minimum diameter for thin poles (minarets' finials, trunks, posts) in mm (default 0.9)

The parts overlap; every slicer (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura) unions
overlapping closed shells while slicing, so no boolean merge is needed.
"""
import os
import struct
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh in the bpy module)
import bmesh
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_round_city as city  # noqa: E402

BOARD_UNITS = 2 * city.S + 0.8          # outer width of the display board in Blender units


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    o = {"size": 200.0, "min_d": 0.9, "out": os.path.join(os.path.dirname(os.path.abspath(__file__)), "print")}
    for i, a in enumerate(argv):
        if a == "--size":
            o["size"] = float(argv[i + 1])
        elif a == "--min-d":
            o["min_d"] = float(argv[i + 1])
        elif a == "--out":
            o["out"] = argv[i + 1]
    return o


def main():
    o = args()
    mm = o["size"] / BOARD_UNITS                           # millimetres per Blender unit
    city.PRINT["on"] = True
    city.PRINT["min_r"] = 0.5 * o["min_d"] / mm
    city.build_scene()

    tris_all, open_edges = [], 0
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)     # outward normals per closed shell
        open_edges += sum(1 for e in bm.edges if len(e.link_faces) != 2)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
        idx = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)
        tris_all.append(co[idx])
        bm.free()

    tri = np.concatenate(tris_all) * mm
    tri[..., 2] -= tri[..., 2].min()                         # sit on the build plate
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area2 = np.linalg.norm(n, axis=1)
    keep = area2 > 1e-12
    tri, n = tri[keep], n[keep] / area2[keep, None]

    os.makedirs(o["out"], exist_ok=True)
    path = os.path.join(o["out"], f"baghdad_round_city_{int(o['size'])}mm.stl")
    rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(b"Madinat al-Salam - Abbasid Round City of Baghdad".ljust(80, b" "))
        fh.write(struct.pack("<I", len(tri)))
        fh.write(rec.tobytes())

    ext = tri.reshape(-1, 3)
    size = ext.max(0) - ext.min(0)
    print(f"[print] scale {mm:.4f} mm/unit, min pole diameter {o['min_d']} mm")
    print(f"[print] {len(tri):,} triangles, open (non-manifold) edges: {open_edges}")
    print(f"[print] size {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm -> {path}")


if __name__ == "__main__":
    main()
