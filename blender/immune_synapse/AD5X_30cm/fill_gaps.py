"""Pieces that fill the empty sockets of a macrophage core printed WITHOUT its slot-1 parts (lysosome, mitochondria,
phagosome, vesicles). Each open socket gets a PLUG: the organelle volume straight below the opening (a height field,
so it slides in along the cut-face normal), flat top = flush with the cut face, printed flat face down. Organelles
that stood up out of the cut face (>= 1.2 mm) also get their TOP (dome) as a 2nd piece, glued onto the plug.
Usage: blender python, writes gap_out/*.stl + manifest.json"""
import os, sys, json, numpy as np
os.environ["PLATE"] = "C_Macrophage_Core"
src = open("sep_core.py").read()
src = src[:src.index("pieces = []")]
src = src.replace('OUTD = os.path.join("sep_out", PLATE)', 'OUTD = "gap_out"')
src = src.replace('for fn_ in sorted(os.listdir(d)):', 'for fn_ in [f for f in sorted(os.listdir(d)) if f.startswith(("slot1", "slot2"))]:')
exec(src)
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage.measure import marching_cubes

S, CLR, MINA = 0.08, 0.10, 4.0      # grid step, fit clearance, smallest opening worth a plug (mm2)


def mesh_np(o):
    me = o.data
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", T)
    return V.reshape(-1, 3), T.reshape(-1, 3)


def write_np(V, F, path):
    import struct
    T = V[F].astype("<f4")
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = nrm, T
    with open(path, "wb") as fh:
        fh.write(b"immune synapse gap fill".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())


def plug(O, bvh, isl, sel, n, dd):
    """height-field plug below the opening faces `sel` of island isl (on plane n.x = dd)"""
    a = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < 0.9 else np.cross(n, [1.0, 0, 0])
    U = a / np.linalg.norm(a); W = np.cross(n, U)
    V, T = mesh_np(isl)
    me = isl.data
    tri = []
    for fi in np.nonzero(sel)[0]:
        vs = np.array([me.vertices[i].co[:] for i in me.polygons[fi].vertices])
        tri.append(np.c_[vs @ U, vs @ W])
    P2 = np.vstack(tri)
    lo = P2.min(0) - 1.0
    hi = P2.max(0) + 1.0
    nx, ny = (np.ceil((hi - lo) / S)).astype(int) + 1
    img = Image.new("L", (nx, ny), 0); dr = ImageDraw.Draw(img)
    for t in tri:
        dr.polygon([tuple(p) for p in (t - lo) / S], fill=255, outline=255)
    M = np.array(img).T > 0                                # [ix, iy]
    if M.sum() * S * S < MINA:
        return None, M.sum() * S * S
    org = n * dd
    D = np.zeros(M.shape)
    for ix, iy in zip(*np.nonzero(M)):
        p = org + U * (lo[0] + ix * S) + W * (lo[1] + iy * S) - n * 0.003
        loc, nor, idx, dist = bvh.ray_cast(p.tolist(), (-n).tolist(), 40.0)
        D[ix, iy] = dist if loc is not None else 0.0
    D = np.where(M, ndimage.gaussian_filter(np.where(M, D, 0), 1.0) / np.maximum(ndimage.gaussian_filter(M * 1.0, 1.0), 1e-6), 0)
    SD = (ndimage.distance_transform_edt(M) - ndimage.distance_transform_edt(~M)) * S
    dmax = D.max()
    nz = int(np.ceil((dmax + 0.5) / S)) + 3
    w = (np.arange(nz) - 2) * S                            # w = depth below the cut face, starts at -2 steps
    F = np.minimum(np.minimum((D - CLR)[:, :, None] - w[None, None, :], w[None, None, :] + 1e-4),
                   (SD - CLR)[:, :, None])
    F = np.pad(F, 1, constant_values=-1.0)
    verts, faces, _, _ = marching_cubes(F.astype(np.float32), 0.0)
    verts -= 1
    Pw = org + np.outer(lo[0] + verts[:, 0] * S, U) + np.outer(lo[1] + verts[:, 1] * S, W) - np.outer(w[0] + verts[:, 2] * S, n)
    tri = Pw[faces]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    if vol < 0:
        faces = faces[:, ::-1]
    return (Pw, faces, dmax), M.sum() * S * S


os.makedirs("gap_out", exist_ok=True)
man = {"plate": "C_Macrophage_Core", "cytoplasm": [], "pieces": []}
num = 0
skipped = []
for on in sorted(parts):
    if on == CY:
        continue
    O = parts[on]
    V0, T0 = mesh_np(O)
    bvh = BVHTree.FromPolygons(V0.tolist(), T0.tolist())
    vis = dup(O, on + "_vis")
    if not sboolean(vis, RC, 'INTERSECT', "visible part") or len(vis.data.polygons) == 0:
        kill(vis); continue
    isls = islands(vis)
    isls.sort(key=lambda o: -vol_of(o))
    for isl in isls:
        fn, fc, fa = arrays(isl)
        best = (0.0, None, None)
        for pi, (n, dd) in enumerate(PL):
            sel = (fn @ n < -0.99) & (np.abs(fc @ n - dd) < 0.02)
            if fa[sel].sum() > best[0]:
                best = (fa[sel].sum(), pi, sel)
        if best[1] is None:
            skipped.append((on, round(vol_of(isl), 2), "no cut face")); continue
        n, dd = PL[best[1]]
        res, area = plug(O, bvh, isl, best[2], n, dd)
        if res is None:
            skipped.append((on, round(area, 1), "opening too small")); continue
        Pw, Fc, dmax = res
        num += 1
        V = np.array([v.co[:] for v in isl.data.vertices])
        h = float((V @ n - dd).max())
        base = "%02d_%s" % (num, on[2:])
        write_np(Pw, Fc, os.path.join("gap_out", base + "_plug.stl"))
        cen = Pw.mean(0).tolist()
        man["pieces"].append({"file": base + "_plug.stl", "organelle": on, "group": num * 2, "normal": n.tolist(),
                              "thin": True, "vol": 0, "height": round(dmax, 2), "hole": num, "kind": "plug", "centre": cen})
        msg = "GAP %s opening %.1f mm2 depth %.1f top %.1f" % (base, area, dmax, h)
        if h >= 1.2:
            Vd, Td = mesh_np(isl)
            write_np(Vd, Td, os.path.join("gap_out", base + "_top.stl"))
            man["pieces"].append({"file": base + "_top.stl", "organelle": on, "group": num * 2 + 1, "normal": n.tolist(),
                                  "thin": False, "vol": 0, "height": round(h, 2), "hole": num, "kind": "top", "centre": cen})
            msg += "  + top piece"
        print(msg)
    kill(vis)
for s in skipped:
    print("GAP skipped", *s)
json.dump(man, open("gap_out/manifest.json", "w"), indent=1)
