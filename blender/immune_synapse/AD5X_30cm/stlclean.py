"""drop boolean debris: connected components whose bounding box diagonal is < 1 mm (rewrites binary STLs in place)"""
import sys, glob, struct, os, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
tot = 0
for p in sorted(glob.glob(sys.argv[1] + "/*/*.stl")):
    raw = open(p, "rb").read()
    n = struct.unpack("<I", raw[80:84])[0]
    rec = np.frombuffer(raw[84:84 + n * 50], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    tri = rec["v"].reshape(-1, 3)
    v, inv = np.unique(tri, axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(v), len(v)))
    nc, lab = connected_components(g, directed=False)
    if nc == 1:
        continue
    lo = np.full((nc, 3), np.inf); hi = np.full((nc, 3), -np.inf)
    np.minimum.at(lo, lab, v); np.maximum.at(hi, lab, v)
    small = np.linalg.norm(hi - lo, axis=1) < 1.0
    keep = ~small[lab[f[:, 0]]]
    if keep.all():
        continue
    out = rec[keep]
    with open(p, "wb") as fh:
        fh.write(raw[:80]); fh.write(struct.pack("<I", len(out))); fh.write(out.tobytes())
    tot += int(small.sum())
    print("%-45s removed %4d debris pieces (%d triangles)" % (os.path.basename(p), small.sum(), (~keep).sum()))
print("total debris pieces removed:", tot)
