"""One-piece COMPLETE T-cell nucleus that drops into the nucleus bowl of the already printed T core (sep version:
cytoplasm + fillers, the nucleus filler missing). Solid, the nucleolus socket filled (no 2nd ball, no hole).
Only what cannot slide in along the best direction w (hidden undercut at the back) is trimmed away."""
import bpy, os, sys, struct, glob, json, numpy as np
from mathutils.bvhtree import BVHTree
from scipy import ndimage
from skimage.measure import marching_cubes
SEP = "sep_out/E1_T_Cell_Core"
H, CLR = 0.15, 0.15


def rd(f):
    raw = open(f, "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
    v = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3).astype(float)
    u, inv = np.unique(v, axis=0, return_inverse=True)
    return u, inv.reshape(-1, 3)


def bvh(files):
    V, T, off = [], [], 0
    for f in files:
        u, t = rd(f); V.append(u); T.append(t + off); off += len(u)
    return BVHTree.FromPolygons(np.vstack(V).tolist(), np.vstack(T).tolist(), epsilon=0.0), np.vstack(V)


man = json.load(open(SEP + "/manifest.json"))
pink_files = [SEP + "/" + f for f in man["cytoplasm"] if not f.startswith("fill_T_Nucleus")]
PB, PV = bvh(pink_files)
NB, NV = bvh(["ad5x_v4/print_files/E1_T_Cell_Core/slot1_Brown__T_Nucleus.stl"])
OB, OV = bvh(["ad5x_v4/print_files/E1_T_Cell_Core/slot3_Red__T_Nucleolus.stl"])
c = (NV.min(0) + NV.max(0)) / 2
R = float(np.percentile(np.linalg.norm(NV - c, axis=1), 50))
print("NUC centre", c.round(2), "radius ~", round(R, 2))


def intervals(B, p, d, L):
    """inside-intervals of mesh B along ray p + t d, t in [0, L] (parity of hits)"""
    out, t0, q, inside = [], 0.0, p.copy(), False
    tt = 0.0
    for _ in range(40):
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


def build(w, fine=True):
    w = w / np.linalg.norm(w)
    a = np.cross(w, [0, 0, 1.0]) if abs(w[2]) < 0.9 else np.cross(w, [1.0, 0, 0])
    U = a / np.linalg.norm(a); V = np.cross(w, U)
    h = H if fine else 0.6
    ext = R + 3
    n = int(2 * ext / h) + 1
    g = np.arange(n) * h - ext
    top = c + w * (ext + 30)                              # rays start far out along +w and go -w
    S = np.zeros((n, n, n), bool)
    pinkh = np.full((n, n), -1e9)
    for i, uu in enumerate(g):
        for j, vv in enumerate(g):
            if uu * uu + vv * vv > (R + 2.5) ** 2:
                continue
            p = top + U * uu + V * vv
            L = 2 * ext + 30
            loc, nor, idx, dist = PB.ray_cast(p.tolist(), (-w).tolist(), L + 40)
            if loc is not None:
                pinkh[i, j] = (np.array(loc) - c) @ w     # highest pink in this column
            for t0, t1 in intervals(NB, p, -w, L):
                k0, k1 = np.searchsorted(-g[::-1], [t0 - (ext + 30), t1 - (ext + 30)])
                # height coordinate along w of t: s = ext + 30 - t
                s1, s0 = ext + 30 - t0, ext + 30 - t1
                S[i, j, (g >= s0) & (g <= s1)] = True
            for t0, t1 in intervals(OB, p, -w, L):         # nucleolus: fill its socket, no bump outside
                s1, s0 = ext + 30 - t0, ext + 30 - t1
                P_ = c + U * uu + V * vv + np.outer(g, w)
                m = (g >= s0) & (g <= s1) & (np.linalg.norm(P_ - c, axis=1) <= R - 0.3)
                S[i, j, m] = True
    S = ndimage.binary_closing(S, iterations=2) | S
    clear = g[None, None, :] > pinkh[:, :, None] + CLR
    return S, clear, g, U, V, w, h


cands = []
n1 = np.array([0.645, -0.764, 0.001]); n2 = np.array([-0.644, -0.765, 0.003])
base = (n1 + n2) / np.linalg.norm(n1 + n2)
for k1 in np.linspace(-0.6, 0.6, 5):                      # tilt between the two faces
    for k2 in (0.0, 0.35, 0.7):                            # tilt upwards
        w = base + k1 * (n1 - n2) / np.linalg.norm(n1 - n2) + k2 * np.array([0, 0, 1.0])
        S, clear, g, U, V, ww, h = build(w, fine=False)
        keep = (S & clear).sum() / max(S.sum(), 1)
        cands.append((keep, k1, k2, w))
        print("NUC try k1 %.2f k2 %.2f keep %.3f" % (k1, k2, keep))
cands.sort(key=lambda t: -t[0])
keep, k1, k2, w = cands[0]
print("NUC best", round(keep, 3), k1, k2)
S, clear, g, U, V, w, h = build(w)
P = S & clear
lab, nl = ndimage.label(P)
P = lab == np.bincount(lab.ravel())[1:].argmax() + 1
sd = (ndimage.distance_transform_edt(P) - ndimage.distance_transform_edt(~P)) * h
F = ndimage.gaussian_filter(sd, 0.7) - CLR
F = np.pad(F, 1, constant_values=-1)
vt, fc, _, _ = marching_cubes(F.astype(np.float32), 0.0)
vt -= 1
X = c + np.outer(g[0] + vt[:, 0] * h, U) + np.outer(g[0] + vt[:, 1] * h, V) + np.outer(g[0] + vt[:, 2] * h, w)
tri = X[fc]
vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
if vol < 0:
    fc = fc[:, ::-1]; vol = -vol
print("NUC piece volume %.0f mm3 (full nucleus %.0f), %d tris" % (vol, 4 / 3 * np.pi * R ** 3, len(fc)))
os.makedirs("tnuc_out", exist_ok=True)
T = X[fc].astype("<f4")
nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
rec = np.zeros(len(fc), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["n"], rec["v"] = nrm, T
with open("tnuc_out/T_Nucleus_complete_world.stl", "wb") as fh:
    fh.write(b"T nucleus complete".ljust(80, b" ")); fh.write(struct.pack("<I", len(fc))); fh.write(rec.tobytes())
json.dump({"w": w.tolist(), "c": c.tolist(), "R": R}, open("tnuc_out/info.json", "w"))
