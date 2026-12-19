"""
Sleeping cat figurine (lies on a phone corner, back leg + tail hanging over the edge).
Builds the shape from signed-distance primitives, then marching cubes -> watertight STL.

Coordinates (mm): +X = toward the head, Y = sideways, +Z = up.
The phone back is the plane Z=0 and the phone's side edge is X=0
(the phone occupies X>0, Z<0), so the underside of the model is an L-shaped
contact surface that sits snugly on the corner.

Usage:  python make_cat.py [--res 0.15] [--scale 1.0] [--flat]
  --flat : cut everything below Z=0 (no hanging parts) for a desk version.
"""
import argparse
import numpy as np
import trimesh
from skimage import measure

# ---------------------------------------------------------------- primitives
def length(v):
    return np.sqrt((v * v).sum(-1))

def ellipsoid(p, c, r):
    q = (p - np.asarray(c)) / np.asarray(r)
    k0 = length(q)
    k1 = length(q / np.asarray(r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)

def round_cone(p, a, b, ra, rb):
    a = np.asarray(a, float); b = np.asarray(b, float)
    pa = p - a; ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0.0, 1.0)
    return length(pa - h[:, None] * ba) - (ra + (rb - ra) * h)

def chain(p, pts, radii):
    """Smoothly joined capsules through a polyline (tapering radius)."""
    d = None
    for i in range(len(pts) - 1):
        di = round_cone(p, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = di if d is None else smin(d, di, 0.6)
    return d

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)

def smax(a, b, k):
    return -smin(-a, -b, k)

# ---------------------------------------------------------------- the cat
def mirror_y(v):
    return (v[0], -v[1], v[2])

def ear(p, s):
    """Rounded triangular ear, flattened front-to-back, hollow facing forward."""
    base = np.array([28.6, 4.9 * s, 13.4]); tip = np.array([28.1, 7.2 * s, 17.7])
    q = p.copy()
    q[:, 0] = base[0] + (q[:, 0] - base[0]) * 1.4          # squash thickness (X)
    outer = round_cone(q, base, tip, 3.4, 1.15) / 1.4
    qi = p.copy(); qi[:, 0] -= 1.05
    qi[:, 0] = base[0] + (qi[:, 0] - base[0]) * 1.4
    inner = round_cone(qi, base + np.array([0, -0.25 * s, 0.6]), tip + np.array([0, -0.4 * s, -0.9]), 2.15, 0.5) / 1.4
    return smax(outer, -inner, 0.25)

def body_sdf(p):
    """Main volumes, no carved details."""
    # torso + hips + chest (short and chubby)
    d = ellipsoid(p, (14.0, 0.0, 6.6), (12.0, 8.8, 6.8))
    d = smin(d, ellipsoid(p, (5.0, 0.6, 6.9), (6.8, 9.0, 6.9)), 3.0)      # hips / rump
    d = smin(d, ellipsoid(p, (21.5, 0.0, 5.8), (6.0, 7.8, 5.8)), 2.5)     # chest

    # front paws, tucked forward under the chin
    for s in (-1, 1):
        d = smin(d, round_cone(p, (19.0, 4.4 * s, 2.5), (31.5, 4.0 * s, 2.4), 2.6, 2.4), 1.6)
        d = smin(d, ellipsoid(p, (32.6, 4.0 * s, 2.4), (2.8, 2.6, 2.3)), 0.8)

    # big round head resting on the paws
    d = smin(d, ellipsoid(p, (28.6, 0.0, 9.2), (8.4, 9.4, 7.6)), 2.4)
    # cheeks + muzzle
    for s in (-1, 1):
        d = smin(d, ellipsoid(p, (32.8, 3.7 * s, 7.2), (3.8, 3.9, 3.4)), 1.3)
    d = smin(d, ellipsoid(p, (35.4, 0.0, 7.2), (2.4, 3.6, 2.5)), 1.0)
    # nose bump
    d = smin(d, ellipsoid(p, (37.55, 0.0, 8.2), (0.9, 1.3, 0.85)), 0.4)

    # ears
    for s in (-1, 1):
        d = smin(d, ear(p, s), 1.0)

    # near hind leg: thigh on the body, lower leg draped over the phone edge
    d = smin(d, ellipsoid(p, (4.5, -6.8, 6.0), (6.2, 3.3, 5.3)), 1.8)
    d = smin(d, chain(p, [(2.0, -7.6, 4.6), (-1.3, -7.8, 1.0), (-2.8, -7.8, -6.0), (-2.6, -7.6, -10.0)],
                         [2.9, 2.6, 2.3, 2.2]), 1.2)
    d = smin(d, ellipsoid(p, (-2.4, -7.5, -11.4), (2.6, 2.8, 2.2)), 0.8)   # hanging paw

    # far hind leg: tucked under the body, foot pointing forward
    d = smin(d, ellipsoid(p, (5.0, 7.0, 5.0), (6.0, 3.1, 4.6)), 1.8)
    d = smin(d, round_cone(p, (6.0, 7.8, 2.0), (12.5, 7.8, 2.0), 2.0, 1.9), 1.2)

    # tail: leaves the rump, hangs over the edge and curls at the tip
    d = smin(d, chain(p, [(-0.5, 1.5, 7.0), (-2.8, 1.0, 3.5), (-3.6, 0.3, -4.0),
                          (-3.4, -0.6, -10.0), (-2.4, -2.0, -13.6), (-1.0, -3.6, -14.8)],
                         [2.2, 2.1, 1.95, 1.8, 1.65, 1.5]), 1.2)
    return d

def surface_point(p, iters=30):
    """Push a point onto the surface of body_sdf (used to place carved lines)."""
    p = np.array(p, float)[None]
    e = 1e-3
    for _ in range(iters):
        d = body_sdf(p)
        g = np.array([(body_sdf(p + np.array([[e, 0, 0]])) - d),
                      (body_sdf(p + np.array([[0, e, 0]])) - d),
                      (body_sdf(p + np.array([[0, 0, e]])) - d)]).ravel() / e
        g /= np.linalg.norm(g)
        p = p - d[0] * g
    return p[0]

def arc(center, half_w, sag, n=7, along=1, up=2):
    """Points on a small downward-smiling arc (closed sleeping eye)."""
    pts = []
    for t in np.linspace(-1, 1, n):
        q = np.array(center, float)
        q[along] += t * half_w
        q[up] -= sag * (1 - t * t)
        pts.append(q)
    return pts

def build_grooves():
    grooves = []
    # closed eyes: arcs curving downward ("^" upside-down, sleepy smile)
    for s in (-1, 1):
        c = (36.2, 3.6 * s, 10.4)
        pts = [surface_point(q) for q in arc(c, 1.8, 0.8)]
        grooves.append(pts)
    # mouth: small "w" under the nose
    w = [(37.2, -1.6, 6.5), (37.4, -0.8, 6.0), (37.6, 0.0, 6.6), (37.4, 0.8, 6.0), (37.2, 1.6, 6.5)]
    grooves.append([surface_point(q) for q in w])
    # nose->mouth line
    grooves.append([surface_point(q) for q in [(38.0, 0.0, 7.5), (37.8, 0.0, 6.7)]])
    # toe lines on the front paws
    for s in (-1, 1):
        for dy in (-0.8, 0.8):
            a = surface_point((35.6, 4.0 * s + dy, 2.6))
            b = surface_point((34.4, 4.0 * s + dy, 4.3))
            grooves.append([a, b])
    return grooves

GROOVE_R = 0.32   # groove radius (mm) -> ~0.64 mm wide lines, printable on resin and 0.4 nozzle FDM

def cat_sdf(p, grooves, flat=False):
    d = body_sdf(p)
    for g in grooves:
        d = smax(d, -chain(p, g, [GROOVE_R] * len(g)), 0.15)
    if flat:
        d = np.maximum(d, -p[:, 2])                         # cut at Z=0
    else:
        d = np.maximum(d, np.minimum(p[:, 0], -p[:, 2]))    # remove the part inside the phone corner
    return d

# ---------------------------------------------------------------- mesh
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=float, default=0.15)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--flat", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    grooves = build_grooves()
    lo = np.array([-8.0, -13.0, -20.0]); hi = np.array([41.0, 14.0, 21.0])
    if a.flat:
        lo[2] = -1.0
    n = np.ceil((hi - lo) / a.res).astype(int) + 1
    xs, ys, zs = [np.linspace(lo[i], lo[i] + (n[i] - 1) * a.res, n[i]) for i in range(3)]
    vol = np.empty(n, np.float32)
    Y, Z = np.meshgrid(ys, zs, indexing="ij")
    for i, x in enumerate(xs):
        P = np.stack([np.full(Y.size, x), Y.ravel(), Z.ravel()], 1)
        vol[i] = cat_sdf(P, grooves, a.flat).reshape(Y.shape)
    verts, faces, _, _ = measure.marching_cubes(vol, 0.0, spacing=(a.res,) * 3)
    verts += lo
    m = trimesh.Trimesh(verts * a.scale, faces[:, ::-1], process=True)
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    parts = m.split(only_watertight=False)
    m = max(parts, key=lambda x: x.volume)
    if m.volume < 0:
        m.invert()
    out = a.out or ("sleeping_cat_flat.stl" if a.flat else "sleeping_cat_phone_edge.stl")
    m.export(out)
    print(out, "| faces", len(m.faces), "| watertight", m.is_watertight,
          "| size mm", np.round(m.extents, 1), "| volume cm3", round(m.volume / 1000, 2))

if __name__ == "__main__":
    main()
