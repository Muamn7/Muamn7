"""Fill pieces for EVERY empty socket of a macrophage core printed in pink where only the cytoplasm, nucleus, Golgi
and rough ER came out (slot-1 parts missing; the small slot-3 parts - phagosome core, MVB, dense lysosomes,
granules - failed because they sat on the missing parts). Per socket: rays straight down from the cut face through
all missing organelles give a height-field PLUG (flat top flush with the face, slides in). Where the top layer of a
column belongs to an inner organelle (phagosome core, vesicles in the MVB) that layer becomes its own piece in its
colour, set into the host piece. Organelles standing >= 2.5 mm out of the face also get their TOP as a 2nd piece.
Usage: blender python -> gap_out/*.stl + manifest.json"""
import os, sys, json, numpy as np
PLATE_ = os.environ.get("GPLATE", "C_Macrophage_Core"); os.environ["PLATE"] = PLATE_
GOUT = os.environ.get("GOUT", "gap_out"); GPR = os.environ.get("GPRINTDIR", "dbg_out/c_userprint")
src = open("sep_core.py").read()
src = src[:src.index("pieces = []")]
src = src.replace('OUTD = os.path.join("sep_out", PLATE)', 'OUTD = %r' % GOUT)
PRINTED = tuple(os.environ.get("GPRINTED", "M_Nucleus,M_Golgi,M_Rough_ER").split(","))
src = src.replace('for fn_ in sorted(os.listdir(d)):',
                  'for fn_ in [f for f in sorted(os.listdir(d)) if f.split("__")[1][:-4] not in %r]:' % (PRINTED,))
exec(src)
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage.measure import marching_cubes

S, CLR, MINA, TOPH = 0.08, 0.10, 4.0, 2.5
names = [n for n in sorted(parts) if n != CY]
# one BVH over all missing organelles, triangle -> organelle id
VV, TT, TID, off = [], [], [], 0
for k, n in enumerate(names):
    me = parts[n].data
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3)
    VV.append(V); TT.append(T + off); TID.append(np.full(len(T), k)); off += len(V)
VV, TT, TID = np.vstack(VV), np.vstack(TT), np.concatenate(TID)
BVH = BVHTree.FromPolygons(VV.tolist(), TT.tolist(), epsilon=0.0)
PV, PT, off = [], [], 0
for f in sorted(os.listdir(GPR)):
    if not f.endswith(".stl"):
        continue
    o = parts[CY] if f.endswith("Cytoplasm.stl") else load(GPR + "/" + f, "printed_" + f)
    me = o.data
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3)
    if f.endswith("Cytoplasm.stl"):                   # only the main body printed: the loose bits that sat
        e_ = np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]   # inside missing organelles fell / failed
        nc_, lb_ = connected_components(coo_matrix((np.ones(len(e_)), (e_[:, 0], e_[:, 1])), shape=(len(V), len(V))), directed=False)
        big = np.bincount(lb_[T[:, 0]]).argmax()
        T = T[lb_[T[:, 0]] == big]
        print("GAP cytoplasm: %d loose bits not printed" % (nc_ - 1))
    PV.append(V); PT.append(T + off); off += len(V)
PBVH = BVHTree.FromPolygons(np.vstack(PV).tolist(), np.vstack(PT).tolist(), epsilon=0.0)


def void_depth(p, n):
    """depth of EMPTY space below p in the pink print (None if p is inside pink material)"""
    loc, nor, idx, dist = PBVH.ray_cast(p.tolist(), (-n).tolist(), 60.0)
    if loc is None or float(np.dot(nor, -n)) > 0:
        return None
    return dist


def column(p, n):
    """-> (top organelle id, depth where it ends, total depth) or None if p is not inside a missing organelle"""
    d = -n
    t, top, dtop = 0.0, None, 0.0
    q = p.copy()
    for _ in range(12):
        loc, nor, idx, dist = BVH.ray_cast(q.tolist(), d.tolist(), 40.0)
        if loc is None:
            break
        exiting = float(np.dot(nor, d)) > 0
        if not exiting and not (top is not None and dist < 0.06):
            break                                         # air gap -> cytoplasm below: column ends
        t += dist
        if exiting and top is None:
            top, dtop = TID[idx], t
        elif top is None:                                 # started outside everything
            return None
        q = np.array(loc) + d * 0.01
        t += 0.01
    if top is None:
        return None
    return top, dtop, t - 0.01


def write_np(V, F, path):
    import struct
    T = V[F].astype("<f4")
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = nrm, T
    with open(path, "wb") as fh:
        fh.write(b"immune synapse gap fill".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())


def mc(F, lo, w, U, W, n, org):
    F = np.pad(F, 1, constant_values=-1.0)
    verts, faces, _, _ = marching_cubes(F.astype(np.float32), 0.0)
    verts -= 1
    P = org + np.outer(lo[0] + verts[:, 0] * S, U) + np.outer(lo[1] + verts[:, 1] * S, W) - np.outer(w[0] + verts[:, 2] * S, n)
    tri = P[faces]
    if np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() < 0:
        faces = faces[:, ::-1]
    return P, faces


def smooth_in(D, M):
    return np.where(M, ndimage.gaussian_filter(np.where(M, D, 0), 1.0) / np.maximum(ndimage.gaussian_filter(M * 1.0, 1.0), 1e-6), 0)


# open sockets: islands of (missing organelle) n cut-away, on their main cut plane
socks = []
for on in names:
    vis = dup(parts[on], on + "_vis")
    if not sboolean(vis, RC, 'INTERSECT', "visible part") or not len(vis.data.polygons):
        kill(vis); continue
    for isl in islands(vis):
        fn, fc, fa = arrays(isl)
        best = (0.0, None, None)
        for pi, (n, dd) in enumerate(PL):
            sel = (fn @ n < -0.99) & (np.abs(fc @ n - dd) < 0.02)
            if fa[sel].sum() > best[0]:
                best = (fa[sel].sum(), pi, sel)
        V = np.array([v.co[:] for v in isl.data.vertices])
        if best[1] is None or best[0] < (0.5 if on.endswith("Mitochondria") else MINA):
            print("GAP skip", on, round(best[0], 1)); kill(isl); continue
        n, dd = PL[best[1]]
        socks.append(dict(org=on, isl=isl, plane=best[1], area=best[0], V=V, h=float((V @ n - dd).max())))
    kill(vis)
socks.sort(key=lambda s: (not s["org"].endswith("Mitochondria"), -s["area"]))   # mitochondria first: own pieces
MITO = [k for k, nm_ in enumerate(names) if nm_.endswith(("Mitochondria", "Cristae"))]
os.makedirs(GOUT, exist_ok=True)
man = {"plate": PLATE_, "cytoplasm": [], "pieces": []}
done = []                                                 # (plane, mask world points) already filled
num = 0
def process(s):
    global num
    n, dd = PL[s["plane"]]
    c = s["V"].mean(0); c = c - n * (c @ n - dd)
    if any(pl == s["plane"] and np.min(np.linalg.norm(P - c, axis=1)) < 0.2 for pl, P in done):
        return
    a = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < 0.9 else np.cross(n, [1.0, 0, 0])
    U = a / np.linalg.norm(a); W = np.cross(n, U)
    P2 = np.c_[s["V"] @ U, s["V"] @ W]
    lo, hi = P2.min(0) - 2.0, P2.max(0) + 2.0
    nx, ny = (np.ceil((hi - lo) / S)).astype(int) + 1
    org = n * dd
    TOP = np.full((nx, ny), -1); DT = np.zeros((nx, ny)); DA = np.zeros((nx, ny))
    for ix in range(nx):
        for iy in range(ny):
            p = org + U * (lo[0] + ix * S) + W * (lo[1] + iy * S) - n * 0.003
            dv = void_depth(p, n)
            if dv is None:
                continue
            r = column(p, n)
            TOP[ix, iy], DA[ix, iy] = (r[0], dv) if r else (-2, dv)
            if r:
                DT[ix, iy] = min(r[1], dv)
    M = TOP != -1
    ism = np.isin(TOP, MITO)
    M = (M & ism) if s["org"].endswith("Mitochondria") else (M & ~ism)   # a mitochondrion = its own piece, never part of another
    lab, nl = ndimage.label(M)
    Vp = s["V"][np.abs(s["V"] @ n - dd) < 0.05]
    pix = np.clip(np.round((np.c_[Vp @ U, Vp @ W] - lo) / S).astype(int), 0, [nx - 1, ny - 1])
    ks = set(lab[pix[:, 0], pix[:, 1]].tolist()) - {0}
    if not ks:
        print("GAP no column", s["org"]); return
    Mf = ndimage.binary_fill_holes(np.isin(lab, list(ks)))   # + what lies inside the opening (a core in its shell)
    ks |= set(np.unique(lab[Mf]).tolist()) - {0}
    k0 = list(ks)
    M = np.isin(lab, k0)
    area = M.sum() * S * S
    if area < (0.5 if s["org"].endswith("Mitochondria") else MINA):
        return
    num += 1
    DA = smooth_in(DA, M)
    SD = (ndimage.distance_transform_edt(M) - ndimage.distance_transform_edt(~M)) * S
    nz = int(np.ceil((DA.max() + 0.5) / S)) + 3
    w = (np.arange(nz) - 2) * S
    Fall = np.minimum(np.minimum((DA - CLR)[:, :, None] - w, w + 1e-4), (SD - CLR)[:, :, None])
    host = np.bincount(TOP[M & (TOP >= 0)]).argmax()
    TOP[M & (TOP == -2)] = host                   # the organelle most of the opening belongs to
    Fin = np.full(Fall.shape, -1.0)
    pieces_here = []
    for k in np.unique(TOP[M]):
        if k == host:
            continue
        Mk = M & (TOP == k)
        if Mk.sum() * S * S < (0.2 if names[k].endswith("Cristae") else 1.5):                        # crumbs of an inner organelle: part of the host piece
            continue
        Dk = smooth_in(DT, Mk)
        SDk = (ndimage.distance_transform_edt(Mk) - ndimage.distance_transform_edt(~Mk)) * S
        Fk = np.minimum(np.minimum(Dk[:, :, None] - w, w + 1e-4), SDk[:, :, None])
        Fin = np.maximum(Fin, Fk)
        Fp = np.minimum(Fall, np.minimum(Fk, (SDk - CLR / 2)[:, :, None]))
        pieces_here.append((names[k], Fp, Dk.max()))
    Fhost = np.minimum(Fall, -Fin)
    base = "%02d_%s" % (num, names[host][2:])
    cen = (org + U * (lo[0] + np.nonzero(M)[0].mean() * S) + W * (lo[1] + np.nonzero(M)[1].mean() * S)).tolist()
    Pw = np.array([org + U * (lo[0] + i * S) + W * (lo[1] + j * S) for i, j in zip(*np.nonzero(M))])
    done.append((s["plane"], Pw))
    V_, F_ = mc(Fhost, lo, w, U, W, n, org)
    write_np(V_, F_, GOUT + "/%s_plug.stl" % base)
    man["pieces"].append({"file": base + "_plug.stl", "organelle": names[host], "group": len(man["pieces"]),
                          "normal": n.tolist(), "thin": True, "vol": 0, "height": round(float(DA.max()), 2), "hole": num,
                          "kind": "plug", "centre": cen})
    msg = "GAP %s opening %.1f mm2 depth %.1f" % (base, area, DA.max())
    for nm, Fp, dk in pieces_here:
        V_, F_ = mc(Fp, lo, w, U, W, n, org)
        fnm = "%02d_%s_inner_%s.stl" % (num, names[host][2:], nm[2:])
        write_np(V_, F_, GOUT + "/" + fnm)
        man["pieces"].append({"file": fnm, "organelle": nm, "group": len(man["pieces"]), "normal": n.tolist(), "thin": True,
                              "vol": 0, "height": round(float(dk), 2), "hole": num, "kind": "inner", "centre": cen})
        msg += " + inner %s (%.1f deep)" % (nm[2:], dk)
    # tops: every socket island of this hole that stands up out of the face
    for t in socks:
        if t["plane"] != s["plane"] or t["h"] < TOPH:
            continue
        ct = t["V"].mean(0); ct = ct - n * (ct @ n - dd)
        if np.min(np.linalg.norm(Pw - ct, axis=1)) < 0.3:
            me = t["isl"].data; me.calc_loop_triangles()
            Vt = np.array([v.co[:] for v in me.vertices]); Ft = np.array([x.vertices[:] for x in me.loop_triangles])
            ntop = sum(1 for m_ in man["pieces"] if m_["hole"] == num and m_["kind"] == "top") + 1
            fnm = "%02d_%s_top%d.stl" % (num, t["org"][2:], ntop)
            write_np(Vt, Ft, GOUT + "/" + fnm)
            man["pieces"].append({"file": fnm, "organelle": t["org"], "group": len(man["pieces"]), "normal": n.tolist(),
                                  "thin": False, "vol": 0, "height": round(t["h"], 2), "hole": num, "kind": "top", "centre": cen})
            msg += " + top %s (%.1f)" % (t["org"][2:], t["h"])
    print(msg)


def process_all(lst):
    for s in lst:
        process(s)


process_all(socks)
# last pass: any EMPTY hole on a cut face that no piece covers yet (organelles whose cut-face island was tiny)
from scipy.spatial import cKDTree
allP = np.vstack([np.array([v.co[:] for v in parts[CY].data.vertices])])
blo, bhi = allP.min(0), allP.max(0)
ST = 0.25
for pi, (n, dd) in enumerate(PL):
    a_ = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < 0.9 else np.cross(n, [1.0, 0, 0])
    U = a_ / np.linalg.norm(a_); W = np.cross(n, U)
    corners = np.array([[x, y, z] for x in (blo[0], bhi[0]) for y in (blo[1], bhi[1]) for z in (blo[2], bhi[2])])
    lo, hi = np.c_[corners @ U, corners @ W].min(0), np.c_[corners @ U, corners @ W].max(0)
    nx, ny = (np.ceil((hi - lo) / ST)).astype(int) + 1
    org = n * dd
    covered = [cKDTree(P) for pl, P in done if pl == pi]
    SEED = np.zeros((nx, ny), bool); ORG = np.full((nx, ny), -1)
    for ix in range(nx):
        for iy in range(ny):
            q = org + U * (lo[0] + ix * ST) + W * (lo[1] + iy * ST)
            if any(PL[j][0] @ q < PL[j][1] - 0.01 for j in range(len(PL)) if j != pi):
                continue
            p = q - n * 0.003
            r = column(p, n)
            if r is None or void_depth(p, n) is None:
                continue
            if any(t.query(q)[0] < 0.4 for t in covered):
                continue
            SEED[ix, iy] = True; ORG[ix, iy] = r[0]
    lab, nl = ndimage.label(SEED)
    for k in range(1, nl + 1):
        m = lab == k
        if m.sum() * ST * ST < MINA:
            continue
        ii, jj = np.nonzero(m)
        V = org + np.outer(lo[0] + ii * ST, U) + np.outer(lo[1] + jj * ST, W)
        on = names[np.bincount(ORG[m]).argmax()]
        print("GAP extra hole on plane", pi, on, round(m.sum() * ST * ST, 1), "mm2")
        process(dict(org=on, isl=None, plane=pi, area=m.sum() * ST * ST, V=V, h=0.0))

json.dump(man, open(GOUT + "/manifest.json", "w"), indent=1)
