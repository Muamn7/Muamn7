"""
Sleeping kitten figurine that lies on the corner of a phone case:
big round head turned toward the viewer, chin on one raised front paw,
rear end draping over the phone edge with a bent hind leg and a thick tail.

Built from signed-distance primitives + fur noise, meshed with marching cubes
(narrow-band, so a fine 0.1 mm grid stays fast) -> watertight STL.

Coordinates (mm): +X = toward the head, Y = sideways (viewer side is -Y), +Z = up.
Phone back = plane Z=0, phone side edge = plane X=0 (phone occupies X>0, Z<0),
so the underside is an L-shaped contact surface that sits on the case corner.

Usage:  python make_cat.py [--res 0.1] [--scale 1.0] [--flat] [--nofur] [--out file.stl]
"""
import argparse
import numpy as np
import trimesh
from scipy.ndimage import map_coordinates
from skimage import measure

# ------------------------------------------------------------------ helpers
def length(v):
    return np.sqrt((v * v).sum(-1))

def norm(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)

def smax(a, b, k):
    return -smin(-a, -b, k)

def ellipsoid(p, c, r):
    q = (p - np.asarray(c, float)) / np.asarray(r, float)
    k0 = length(q)
    k1 = length(q / np.asarray(r, float))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)

def round_cone(p, a, b, ra, rb):
    a = np.asarray(a, float); b = np.asarray(b, float)
    pa = p - a; ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0.0, 1.0)
    return length(pa - h[:, None] * ba) - (ra + (rb - ra) * h)

def catmull_rom(ctrl, n=60):
    """Smooth curve through the control points (centripetal Catmull-Rom)."""
    P = np.asarray(ctrl, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    segs = len(P) - 3
    per = max(2, n // segs)
    for i in range(segs):
        p0, p1, p2, p3 = P[i:i + 4]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        for t in np.linspace(t1, t2, per, endpoint=(i == segs - 1)):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    return np.array(out)

def smooth_tube(p, ctrl, r0, r1, n=60):
    """Tube along a smooth spline, radius tapering smoothly from r0 to r1."""
    C = catmull_rom(ctrl, n)
    seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
    u = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
    R = r0 + (r1 - r0) * (u * u * (3 - 2 * u))         # smooth taper
    lo_, hi_ = C.min(0) - r0 - 4, C.max(0) + r0 + 4
    d = np.full(len(p), 1e3)
    near = np.all((p > lo_) & (p < hi_), axis=1)       # only evaluate near the tail (speed)
    q = p[near]
    dq = np.full(len(q), 1e3)
    for i in range(len(C) - 1):
        dq = np.minimum(dq, round_cone(q, C[i], C[i + 1], R[i], R[i + 1]))
    d[near] = dq
    if (~near).any():                                   # far away: distance to the bounding box is enough
        far = p[~near]
        d[~near] = length(np.maximum(np.maximum(lo_ - far, far - hi_), 0)) + 3.0
    return d

def chain(p, pts, radii, k=0.8):
    d = None
    for i in range(len(pts) - 1):
        di = round_cone(p, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = di if d is None else smin(d, di, k)
    return d

def tri_isosceles(px, py, hw, h):
    """2D SDF of an isosceles triangle, tip at origin, base at y=h, half-width hw."""
    px = np.abs(px)
    q = np.array([hw, h])
    dot_pq = (px * q[0] + py * q[1]) / (q @ q)
    t = np.clip(dot_pq, 0, 1)
    ax, ay = px - q[0] * t, py - q[1] * t
    t2 = np.clip(px / q[0], 0, 1)
    bx, by = px - q[0] * t2, py - q[1]
    s = -np.sign(q[1])
    d1 = ax * ax + ay * ay; s1 = s * (px * q[1] - py * q[0])
    d2 = bx * bx + by * by; s2 = s * (py - q[1])
    d = np.minimum(d1, d2)
    sg = np.where(d1 < d2, s1, s2)
    sg = np.minimum(s1, s2)
    return -np.sqrt(d) * np.sign(sg)

# ------------------------------------------------------------------ value noise (fur)
_rng = np.random.default_rng(7)
_PERM = _rng.permutation(256)
_PERM = np.concatenate([_PERM, _PERM])
_VAL = _rng.random(256) * 2 - 1

def vnoise(p):
    pi = np.floor(p).astype(np.int64)
    f = p - pi
    f = f * f * (3 - 2 * f)
    xi, yi, zi = (pi[:, 0] & 255), (pi[:, 1] & 255), (pi[:, 2] & 255)
    def h(dx, dy, dz):
        return _VAL[_PERM[_PERM[(xi + dx) & 255] + ((yi + dy) & 255)] + ((zi + dz) & 255) & 511 & 255]
    out = 0
    for dx in (0, 1):
        wx = f[:, 0] if dx else 1 - f[:, 0]
        for dy in (0, 1):
            wy = f[:, 1] if dy else 1 - f[:, 1]
            for dz in (0, 1):
                wz = f[:, 2] if dz else 1 - f[:, 2]
                out = out + wx * wy * wz * h(dx, dy, dz)
    return out

# ------------------------------------------------------------------ head frame
H = np.array([24.5, -1.5, 11.2])                 # head centre
FWD = norm([0.42, -0.86, -0.28])                 # face looks toward the viewer, a bit down
UP0 = np.array([0.08, 0.10, 1.0])                # slight head tilt
UP = norm(UP0 - (UP0 @ FWD) * FWD)
SIDE = np.cross(UP, FWD)                         # cat's left (+) / right (-)
R = np.stack([FWD, SIDE, UP], 1)                 # local (u,v,w) -> world

def to_head(p):
    return (p - H) @ R

def from_head(u, v, w):
    return H + R @ np.array([u, v, w], float)

def ear_sdf(q, s):
    """q: head-local points. Big triangular ear, slightly cupped, hollow facing forward."""
    base = np.array([-0.6, 5.6 * s, 5.6])
    tip = np.array([-1.6, 8.9 * s, 12.6])
    eb = norm(tip - base)                        # along the ear
    ec = norm(np.array([1.0, 0.25 * s, 0.0]) - (np.array([1.0, 0.25 * s, 0.0]) @ eb) * eb)  # thickness dir (forward)
    ea = np.cross(eb, ec)
    L = np.linalg.norm(tip - base)
    r = q - tip
    a, b, c = r @ ea, -(r @ eb), r @ ec          # b: 0 at tip, L at base
    c = c + 0.035 * a * a                        # cup the ear a little
    hw = 4.0
    def rext(d2, cc, t, re):                      # rounded extrusion
        w1, w2 = d2 + re, cc - t + re
        return (np.minimum(np.maximum(w1, w2), 0)
                + length(np.stack([np.maximum(w1, 0), np.maximum(w2, 0)], 1)) - re)
    rc = 1.3                                      # corner rounding of the triangle
    d2 = tri_isosceles(a, b - rc * 2.2, hw - rc, L) - rc
    t = 1.05 - 0.45 * np.clip(1 - b / L, 0, 1)    # thicker at the base, thinner at the tip
    outer = rext(d2, np.abs(c), t, 0.45)
    d2i = tri_isosceles(a, b - 2.6, hw - 1.9, L - 1.5) - 0.6
    inner = rext(d2i, np.abs(c - 1.45), 0.95, 0.3)
    return smax(outer, -inner, 0.3), inner

def head_sdf(p):
    q = to_head(p)
    d = ellipsoid(q, (0, 0, 0.3), (7.6, 9.2, 7.9))                       # cranium
    for s in (-1, 1):
        d = smin(d, ellipsoid(q, (1.6, 4.9 * s, -2.7), (5.0, 4.7, 4.3)), 2.0)   # fluffy cheeks
        d = smin(d, ellipsoid(q, (6.3, 1.65 * s, -2.7), (2.3, 2.3, 1.9)), 0.9)  # whisker pads
    d = smin(d, ellipsoid(q, (5.4, 0, -4.6), (2.1, 2.3, 1.5)), 0.9)            # chin
    d = smin(d, ellipsoid(q, (6.1, 0, -0.4), (1.9, 1.9, 2.2)), 1.2)            # nose bridge
    d = smin(d, ellipsoid(q, (8.15, 0, -1.25), (0.95, 1.3, 0.85)), 0.35)      # nose
    for s in (-1, 1):
        e, _ = ear_sdf(q, s)
        d = smin(d, e, 1.1)
    return d

# ------------------------------------------------------------------ whole body
PAW = np.array([24.4, -8.2, 3.4])                # raised front paw under the chin

def body_sdf(p):
    # chubby body, rear draped over the phone edge
    d = ellipsoid(p, (16.0, 0.0, 6.9), (7.2, 7.6, 6.9))              # chest
    d = smin(d, ellipsoid(p, (9.0, 0.6, 6.8), (8.0, 8.2, 6.9)), 4.0)   # belly
    d = smin(d, ellipsoid(p, (2.0, 1.2, 5.8), (6.8, 8.2, 6.6)), 4.0)   # hips (over the edge)
    d = smin(d, ellipsoid(p, (20.0, -0.8, 8.8), (5.2, 6.4, 5.8)), 3.0) # neck
    d = smin(d, head_sdf(p), 2.4)

    # near front leg: elbow on the phone, paw curled up under the chin
    d = smin(d, chain(p, [(16.5, -5.0, 5.0), (17.5, -7.0, 2.2), (21.5, -8.2, 2.0), PAW],
                      [2.9, 2.4, 2.1, 2.0]), 1.6)
    d = smin(d, ellipsoid(p, PAW + np.array([0.5, -0.4, 0.5]), (2.2, 1.9, 2.3)), 0.9)
    # far front leg stretched under the head
    d = smin(d, chain(p, [(17.0, 4.2, 3.2), (21.0, 4.6, 1.9), (29.0, 2.0, 2.0)], [2.8, 2.3, 2.1]), 1.6)
    d = smin(d, ellipsoid(p, (30.0, 1.6, 2.0), (2.5, 2.3, 1.9)), 0.8)

    # near hind leg: big thigh, lower leg hangs, paw rests against the phone side
    d = smin(d, ellipsoid(p, (2.0, -5.4, 5.0), (6.0, 3.6, 5.6)), 3.0)
    # (short, stays close to the phone; the foot bends forward against the phone side)
    d = smin(d, chain(p, [(0.4, -6.6, 2.0), (-2.0, -7.0, -1.8), (-2.2, -7.1, -5.6)],
                      [3.1, 2.6, 2.2]), 1.4)
    d = smin(d, round_cone(p, (-2.2, -7.1, -5.6), (-0.4, -7.0, -7.6), 2.2, 2.3), 0.9)   # foot
    d = smin(d, ellipsoid(p, (-0.6, -7.0, -7.9), (1.9, 2.6, 2.2)), 0.8)               # paw
    # far hind leg tucked
    d = smin(d, ellipsoid(p, (2.4, 6.2, 4.6), (5.8, 3.2, 5.0)), 3.0)
    d = smin(d, chain(p, [(2.0, 7.5, 1.6), (9.0, 7.6, 1.7)], [2.0, 1.9]), 1.0)

    # long fluffy tail: leaves the rump, swings out past the leg, hangs lowest,
    # and the tip curls back toward the leg (the last thing at the end is the tail)
    d = smin(d, smooth_tube(p, [(-2.5, 2.0, 6.8), (-8.5, 0.6, 4.4), (-12.6, -1.8, -1.5),
                                (-13.0, -4.0, -9.0), (-10.8, -5.6, -15.2), (-6.6, -6.2, -18.0)],
                            2.8, 1.5), 1.8)
    return d

# ------------------------------------------------------------------ carved details
def surface_point(p, sdf=body_sdf, iters=25):
    p = np.array(p, float)[None]
    e = 1e-3
    for _ in range(iters):
        d = sdf(p)
        g = np.array([sdf(p + np.array([[e, 0, 0]])) - d,
                      sdf(p + np.array([[0, e, 0]])) - d,
                      sdf(p + np.array([[0, 0, e]])) - d]).ravel() / e
        p = p - d[0] * g / np.linalg.norm(g)
    return p[0]

def ray_point(o, dirn, sdf=body_sdf):
    o = np.array(o, float); dirn = norm(dirn); t = 0.0
    for _ in range(200):
        d = sdf((o + t * dirn)[None])[0]
        if d < 1e-3:
            break
        t += max(d * 0.8, 1e-3)
    return o + t * dirn

def build_grooves():
    g = []
    # closed eyes: gentle curves, outer corners lower (sleepy)
    for s in (-1, 1):
        pts = []
        for t in np.linspace(0, 1, 7):
            v = s * (2.0 + 2.9 * t)
            w = 1.2 - 0.9 * t - 0.45 * np.sin(np.pi * t)
            pts.append(ray_point(from_head(14.0, v, w), -FWD) - 0.05 * FWD)
        g.append((pts, 0.28))
    # toes on the hanging back paw
    for dy in (-0.9, 0.9):
        a = surface_point((-1.0, -7.0 + dy, -10.4)); b = surface_point((-2.0, -7.0 + dy, -9.4))
        g.append(([a, b], 0.2))
    return g

def pink_sdf(p):
    """Regions to paint pink (inner ears, nose, paw pads) — used for the coloured preview."""
    q = to_head(p)
    d = ellipsoid(q, (8.15, 0, -1.25), (1.25, 1.6, 1.15))
    for s in (-1, 1):
        _, inner = ear_sdf(q, s)
        d = np.minimum(d, inner - 0.35)
    for dz in (-1.0, 0.1, 1.1):                    # little toe beans on the raised paw
        d = np.minimum(d, length(p - surface_point(PAW + np.array([2.0, -2.3, 0.7 + dz]))) - 0.55)
    return d

def fur(p):
    """Directional fur strokes: along -X on the body, along Z on hanging parts."""
    hang = np.clip(-p[:, 2] / 3.0, 0, 1)
    n_body = vnoise(p * np.array([0.9, 2.6, 2.6])) + 0.5 * vnoise(p * np.array([1.8, 5.0, 5.0]) + 17)
    n_hang = vnoise(p * np.array([2.6, 2.6, 0.9]) + 31) + 0.5 * vnoise(p * np.array([5.0, 5.0, 1.8]) + 47)
    n = n_body * (1 - hang) + n_hang * hang
    # keep the face smooth so the eyes stay readable
    face = length(p - from_head(7.5, 0, -1.0))
    amp = 0.11 * np.clip((face - 4.0) / 3.0, 0.15, 1.0)
    return amp * n

def cat_sdf(p, grooves, flat=False, use_fur=True):
    d = body_sdf(p)
    if use_fur:
        d = d - fur(p)
    for pts, r in grooves:
        d = smax(d, -chain(p, pts, [r] * len(pts), 0.2), 0.15)
    if flat:
        d = np.maximum(d, -p[:, 2])
    else:
        d = np.maximum(d, np.minimum(p[:, 0], -p[:, 2]))   # remove what is inside the phone corner
    return d

# ------------------------------------------------------------------ meshing
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=float, default=0.1)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--flat", action="store_true")
    ap.add_argument("--nofur", action="store_true")
    ap.add_argument("--faces", type=int, default=300000, help="decimate to this many faces (0 = keep all)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--color-ply", default=None, help="also write a vertex-coloured PLY preview")
    a = ap.parse_args()

    grooves = build_grooves()
    f = lambda P: cat_sdf(P, grooves, a.flat, not a.nofur)
    lo = np.array([-18.0, -17.0, -22.0]) + 0.37 * a.res; hi = np.array([40.0, 15.0, 26.0])
    if a.flat:
        lo[2] = -1.0 + 0.37 * a.res
    n = np.ceil((hi - lo) / a.res).astype(int) + 1

    # coarse pass, then evaluate exactly only near the surface
    step = 6
    nc = (n - 1) // step + 2
    cx, cy, cz = [lo[i] + np.arange(nc[i]) * a.res * step for i in range(3)]
    C = np.stack(np.meshgrid(cx, cy, cz, indexing="ij"), -1).reshape(-1, 3)
    coarse = f(C).reshape(nc).astype(np.float32)
    band = 1.5 * a.res * step
    xs, ys, zs = [lo[i] + np.arange(n[i]) * a.res for i in range(3)]
    vol = np.empty(n, np.float32)
    J, K = np.meshgrid(np.arange(n[1]) / step, np.arange(n[2]) / step, indexing="ij")
    for i in range(n[0]):
        ci = i / step
        sl = np.stack([np.full(J.shape, ci), J, K])
        vol[i] = map_coordinates(coarse, sl.reshape(3, -1), order=1, mode="nearest").reshape(J.shape)
        m = np.abs(vol[i]) < band
        if m.any():
            jj, kk = np.nonzero(m)
            P = np.stack([np.full(jj.size, xs[i]), ys[jj], zs[kk]], 1)
            vol[i][m] = f(P)
        vol[i][~m] = np.sign(vol[i][~m]) * band

    verts, faces, _, _ = measure.marching_cubes(vol, 0.0, spacing=(a.res,) * 3)
    verts += lo
    m = trimesh.Trimesh(verts, faces[:, ::-1], process=True)
    m = max(m.split(only_watertight=False), key=lambda x: len(x.faces))
    if a.faces and len(m.faces) > a.faces:
        # decimate, but keep the result only if it is still a clean closed solid
        for fc in (a.faces, int(a.faces * 1.1), int(a.faces * 1.25), int(a.faces * 1.5)):
            dm = m.simplify_quadric_decimation(face_count=fc)
            dm.merge_vertices()
            if dm.is_watertight and dm.is_winding_consistent:
                m = dm
                break
    if m.volume < 0:
        m.invert()
    if a.color_ply:
        pk = pink_sdf(m.vertices) < 0.0
        col = np.tile([242, 240, 236, 255], (len(m.vertices), 1))
        col[pk] = [236, 120, 150, 255]
        cm = m.copy(); cm.visual.vertex_colors = col
        cm.apply_scale(a.scale); cm.export(a.color_ply)
    m.apply_scale(a.scale)
    out = a.out or ("sleeping_cat_flat.stl" if a.flat else "sleeping_cat_phone_edge.stl")
    m.export(out)
    print(out, "| faces", len(m.faces), "| watertight", m.is_watertight,
          "| size mm", np.round(m.extents, 1), "| volume cm3", round(m.volume / 1000, 2))

if __name__ == "__main__":
    main()
