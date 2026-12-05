"""Macrophage mitochondrion hole 1 like the T-cell design: orange body (exact shape of the fitted plug) with a red
zigzag crista printed into its flat face. Output gap_MM/01_Mitochondria_body.stl + 01_Mitochondria_cristae.stl"""
import bpy, os, sys, struct, json, numpy as np
from mathutils.bvhtree import BVHTree
from scipy import ndimage
from skimage.measure import marching_cubes
SRC = sys.argv[1] if len(sys.argv) > 1 else "gap_out/01_Mitochondria_plug.stl"
OUT = "gap_MM"; h = 0.07; RD = 1.8; LW = 0.45; RIM = 1.1; TEETH = 5


def rd(f):
    raw = open(f, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3).astype(float)
    u, inv = np.unique(v, axis=0, return_inverse=True); return u, inv.reshape(-1, 3)


def vol(V, T):
    t = V[T]; return np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6


V0, T0 = rd(SRC)
man = json.load(open("gap_out/manifest.json"))
w = np.array([p for p in man["pieces"] if p["file"] == os.path.basename(SRC)][0]["normal"]); w /= np.linalg.norm(w)
c = V0.mean(0)
if False:
    w = -w
P2 = V0 - c; P2 -= np.outer(P2 @ w, w)
ev = np.linalg.svd(P2, full_matrices=False)[2]
U = ev[0] - (ev[0] @ w) * w; U /= np.linalg.norm(U); Vv = np.cross(w, U)
B = BVHTree.FromPolygons(V0.tolist(), T0.tolist(), epsilon=0.0)
X = (V0 - c) @ np.c_[U, Vv, w]
lo, hi = X.min(0) - 0.5, X.max(0) + 0.5
gu, gv, gw = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]
O = np.zeros((len(gu), len(gv), len(gw)), bool)
for i, uu in enumerate(gu):
    for j, vv in enumerate(gv):
        q = c + U * uu + Vv * vv + w * (hi[2] + 5); tt, inside, t0 = 0.0, False, 0.0
        for _ in range(20):
            loc, nor, idx, dist = B.ray_cast(q.tolist(), (-w).tolist(), 100)
            if loc is None: break
            tt += dist; ent = float(np.dot(nor, -w)) < 0
            if ent and not inside: t0, inside = tt, True
            elif not ent and inside:
                O[i, j, (gw <= hi[2] + 5 - t0) & (gw >= hi[2] + 5 - tt)] = True; inside = False
            q = np.array(loc) - w * 1e-4; tt += 1e-4
O = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(O, 4), np.ones((5, 5, 1)))[4:-4, 4:-4, 4:-4])
face = X[:, 2].max()
depth = face - gw                                            # 0 at the flat face
# 2D outline on the face (first 0.3 mm) and the zigzag inside it
M2 = O[:, :, depth[None, None, :][0, 0] < 0.3].any(2) if False else O[:, :, depth < 0.4].any(2)
inner = ndimage.distance_transform_edt(M2) * h
iu = np.where(M2.any(1))[0]; u0, u1 = gu[iu[0]] + RIM + 0.6, gu[iu[-1]] - RIM - 0.6
def half(uu):
    col = M2[np.argmin(abs(gu - uu))]; js = np.where(col)[0]
    return (gv[js[0]] + gv[js[-1]]) / 2, (gv[js[-1]] - gv[js[0]]) / 2
us = np.linspace(u0, u1, 2 * TEETH + 1)
pts = []
for k, uu in enumerate(us):
    mid, hw = half(uu); a = max(hw - RIM - 0.3, 0.3)
    pts.append((uu, mid + (a if k % 2 else -a) * (0.0 if k in (0, len(us) - 1) else 1.0)))
pts = np.array(pts)
UU, VV = np.meshgrid(gu, gv, indexing="ij"); Q = np.c_[UU.ravel(), VV.ravel()]
dmin = np.full(len(Q), 1e9)
for a, b in zip(pts[:-1], pts[1:]):
    ab = b - a; t = np.clip(((Q - a) @ ab) / (ab @ ab), 0, 1); dmin = np.minimum(dmin, np.linalg.norm(Q - a - np.outer(t, ab), axis=1))
Z2 = (dmin.reshape(UU.shape) <= LW) & (inner >= RIM * 0.8)
R = O & Z2[:, :, None] & (depth[None, None, :] <= RD)
sd = lambda A: (ndimage.distance_transform_edt(A) - ndimage.distance_transform_edt(~A)) * h
FO = ndimage.gaussian_filter(sd(O), 0.5); FR = ndimage.gaussian_filter(sd(R), 0.5)
os.makedirs(OUT, exist_ok=True)
for nm, F in (("body", np.minimum(FO, -FR)), ("cristae", np.minimum(FO, FR - 0.02))):
    Fp = np.pad(F, 1, constant_values=-1)
    vt, fc, _, _ = marching_cubes(Fp.astype(np.float32), 0.0); vt -= 1
    Y = c + np.outer(gu[0] + vt[:, 0] * h, U) + np.outer(gv[0] + vt[:, 1] * h, Vv) + np.outer(gw[0] + vt[:, 2] * h, w)
    if vol(Y, fc) < 0: fc = fc[:, ::-1]
    T = Y[fc].astype("<f4"); nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(fc), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["n"], rec["v"] = nrm, T
    with open(os.path.join(OUT, "01_Mitochondria_%s.stl" % nm), "wb") as fh:
        fh.write(b"M mito".ljust(80, b" ")); fh.write(struct.pack("<I", len(fc))); fh.write(rec.tobytes())
    print(nm, "vol %.1f tris %d" % (abs(vol(Y, fc)), len(fc)))
print("orig plug vol %.1f" % abs(vol(V0, T0)), "face normal", w.round(3))
