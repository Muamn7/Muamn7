"""The 4 T-cell mitochondria as their OWN pieces like the original design: orange body (matrix included) with the
red cristae printed inside (2 colours, one object). Each piece = the whole mitochondrion minus only what cannot
slide out of the printed core along the best direction. Output gap_M/*.stl + parts.json"""
import bpy, os, sys, struct, json, numpy as np
from mathutils.bvhtree import BVHTree
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from skimage.measure import marching_cubes
D = "ad5x_v4/print_files/E1_T_Cell_Core/"
CLR = 0.12
OUT = "gap_M"; os.makedirs(OUT, exist_ok=True)


def rd(f):
    raw = open(f, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3).astype(float)
    u, inv = np.unique(v, axis=0, return_inverse=True)
    return u, inv.reshape(-1, 3)


def comps(V, T):
    e = np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]
    nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V), len(V))), directed=False)
    return [T[lab[T[:, 0]] == k] for k in range(nc) if (lab[T[:, 0]] == k).any()]


def mkbvh(V, Ts):
    T = np.vstack(Ts) if len(Ts) else np.zeros((0, 3), int)
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), epsilon=0.0)


def vol(V, T):
    t = V[T]; return np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6


MV, MT = rd(D + "slot3_Red__T_Mitochondria.stl")
CV, CT = rd(D + "slot1_Brown__T_Cristae.stl")
mc_, cc_ = comps(MV, MT), comps(CV, CT)
bodies = [t for t in mc_ if abs(vol(MV, t)) > 50]
shelves = [t for t in mc_ if abs(vol(MV, t)) <= 50]
bc = [MV[t.ravel()].mean(0) for t in bodies]
near = lambda p: int(np.argmin([np.linalg.norm(p - c) for c in bc]))
# printed core = biggest piece of the cytoplasm mesh (loose bits failed)
PVv, PTt = rd(D + "slot2_Mandarin__T_Cell_Cytoplasm.stl")
pc = comps(PVv, PTt); PB = mkbvh(PVv, [max(pc, key=len)])
PL = [((0.645, -0.764, 0.001), -5.47), ((-0.644, -0.765, 0.003), -4.99), ((0.0, -0.019, 1.0), 202.02)]
PL = [(np.array(n) / np.linalg.norm(n), d) for n, d in PL]


def intervals(B, p, d, L):
    out, q, tt, inside, t0 = [], p.copy(), 0.0, False, 0.0
    for _ in range(60):
        loc, nor, idx, dist = B.ray_cast(q.tolist(), d.tolist(), L - tt)
        if loc is None:
            break
        tt += dist
        ent = float(np.dot(nor, d)) < 0
        if ent and not inside:
            t0, inside = tt, True
        elif not ent and inside:
            out.append((t0, tt)); inside = False
        q = np.array(loc) + d * 1e-4; tt += 1e-4
    return out


def grid(c, ext, w, h, body_b, red_b):
    w = w / np.linalg.norm(w)
    a = np.cross(w, [0, 0, 1.0]) if abs(w[2]) < 0.9 else np.cross(w, [1.0, 0, 0])
    U = a / np.linalg.norm(a); V = np.cross(w, U)
    n = int(2 * ext / h) + 1; g = np.arange(n) * h - ext
    TOPD = ext + 40
    B = np.zeros((n, n, n), bool); R = np.zeros((n, n, n), bool); pinkh = np.full((n, n), -1e9)
    for i, uu in enumerate(g):
        for j, vv in enumerate(g):
            p = c + w * TOPD + U * uu + V * vv
            loc, nor, idx, dist = PB.ray_cast(p.tolist(), (-w).tolist(), TOPD + ext + 60)
            if loc is not None:
                pinkh[i, j] = (np.array(loc) - c) @ w
            for bb, A in ((body_b, B), (red_b, R)):
                for t0, t1 in intervals(bb, p, -w, TOPD + ext):
                    A[i, j, (g >= TOPD - t1) & (g <= TOPD - t0)] = True
    B = ndimage.binary_fill_holes(B | R)                   # matrix inside the outer membrane is part of the piece
    clear = g[None, None, :] > pinkh[:, :, None] + CLR
    return B, R, clear, g, U, V, w


info = []
for k, bt in enumerate(bodies):
    Vb = MV[bt.ravel()]; c = (Vb.min(0) + Vb.max(0)) / 2; ext = np.linalg.norm(Vb.max(0) - Vb.min(0)) / 2 + 1.5
    reds = [t for t in shelves if near(MV[t.ravel()].mean(0)) == k]
    body_b = mkbvh(MV, [bt] + reds)
    crs = [t for t in cc_ if near(CV[t.ravel()].mean(0)) == k]
    # red = cristae mesh + the inner shelves of the mitochondrion mesh
    RV = np.vstack([CV, MV]); red_b = mkbvh(RV, [t for t in crs] + [t + len(CV) for t in reds])
    # candidate pull-out directions: the cut-face normals it is near + mixes + up
    cands = []
    for i1 in range(3):
        for i2 in range(3):
            for up in (0.0, 0.4):
                w = PL[i1][0] + (PL[i2][0] if i2 != i1 else 0) + np.array([0, 0, up])
                cands.append(w)
    best = None
    for w in cands:
        B, R, clear, g, U, V, ww = grid(c, ext, w, 0.35, body_b, red_b)
        keep = (B & clear).sum() / max(B.sum(), 1)
        if best is None or keep > best[0]:
            best = (keep, w)
    print("MITO %d centre %s vol %.0f  best keep %.3f" % (k, c.round(1), abs(vol(MV, bt)), best[0]))
    h = 0.09
    B, R, clear, g, U, V, w = grid(c, ext, best[1], h, body_b, red_b)
    P = B & clear
    lab, nl = ndimage.label(P)
    if nl == 0:
        continue
    P = lab == np.bincount(lab.ravel())[1:].argmax() + 1
    Rr = R & P
    sdP = (ndimage.distance_transform_edt(P) - ndimage.distance_transform_edt(~P)) * h
    sdR = (ndimage.distance_transform_edt(Rr) - ndimage.distance_transform_edt(~Rr)) * h if Rr.any() else np.full(P.shape, -9.0)
    FP = ndimage.gaussian_filter(sdP, 0.6) - CLR
    FR = ndimage.gaussian_filter(sdR, 0.6)
    outs = []
    for nm, F in (("body", np.minimum(FP, -FR)), ("cristae", np.minimum(FP, FR - 0.02))):
        if (F > 0).sum() < 30:
            continue
        Fp = np.pad(F, 1, constant_values=-1)
        vt, fc, _, _ = marching_cubes(Fp.astype(np.float32), 0.0); vt -= 1
        X = c + np.outer(g[0] + vt[:, 0] * h, U) + np.outer(g[0] + vt[:, 1] * h, V) + np.outer(g[0] + vt[:, 2] * h, w)
        if vol(X, fc) < 0:
            fc = fc[:, ::-1]
        T = X[fc].astype("<f4")
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        rec = np.zeros(len(fc), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["n"], rec["v"] = nrm, T
        fn = "Mito%d_%s.stl" % (k + 1, nm)
        with open(os.path.join(OUT, fn), "wb") as fh:
            fh.write(b"T mito".ljust(80, b" ")); fh.write(struct.pack("<I", len(fc))); fh.write(rec.tobytes())
        outs.append(fn)
        print("MITO %d %s vol %.1f tris %d" % (k + 1, nm, abs(vol(X, fc)), len(fc)))
    info.append({"k": k + 1, "centre": c.tolist(), "w": (w / np.linalg.norm(w)).tolist(), "files": outs})
json.dump(info, open(OUT + "/parts.json", "w"), indent=1)
