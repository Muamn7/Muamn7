# -*- coding: utf-8 -*-
"""
معدات الموقع بدقة عالية (High-poly) — قابلة للطباعة
High-poly, printable site props for the construction house diorama (units: mm).

X1 العربانة   X2 أكياس السمنت على البالِت   X3 طبلية السمنت + المالج
X4 الكرك      X5 السطل (فيه سمنت)            X6 الطابوق   X7 كومة الرمل

Each builder returns one Blender object (overlapping closed shells; the caller
merges them with an exact boolean into one manifold solid).
"""
import math
import random

import bpy  # noqa: F401  (bpy before bmesh / mathutils when used as a module)
from mathutils import Matrix, Vector, noise

import construction_house as ch
from construction_house import (MB, M_BRICK, M_MORTAR, M_WOOD, M_METAL, M_BAG,
                                M_RUBBER, M_SAND, M_BOARD)

# extra material: painted steel (wheelbarrow tray)
if not any(m[0] == "Paint" for m in ch.MATERIALS):
    ch.MATERIALS.append(("Paint", (0.07, 0.30, 0.13, 1), 0.45))
M_PAINT = [m[0] for m in ch.MATERIALS].index("Paint")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def spow(x, e):
    return math.copysign(abs(x) ** e, x)


def fbm(p, octaves=4, seed=0.0):
    p = Vector(p) + Vector((seed * 17.3, seed * 9.1, seed * 3.7))
    s, a, f = 0.0, 1.0, 1.0
    for _ in range(octaves):
        s += a * noise.noise(p * f)
        a *= 0.5
        f *= 2.03
    return s


def catmull(pts, n_per=10):
    P = [Vector(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i > 0 else 2 * P[i] - P[i + 1]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < len(P) else 2 * P[i + 1] - P[i]
        for k in range(n_per):
            t = k / n_per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return out


def sweep(mb, path, radius, mat, sides=16, closed=False, matrix=None):
    """round tube along a path; radius may be a function of t in [0, 1]"""
    P = [Vector(p) for p in path]
    n = len(P)
    T = []
    for i in range(n):
        if closed:
            d = P[(i + 1) % n] - P[i - 1]
        else:
            d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(d.normalized())
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = T[0].cross(up).normalized()
    verts, faces = [], []
    for i in range(n):
        N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        r = radius(i / (n - 1)) if callable(radius) else radius
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(tuple(P[i] + (N * math.cos(a) + B * math.sin(a)) * r))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((i * sides + k, i * sides + k2, j * sides + k2, j * sides + k))
    if not closed:
        c0 = len(verts)
        verts.append(tuple(P[0]))
        c1 = len(verts)
        verts.append(tuple(P[-1]))
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((c0, k2, k))
            faces.append((c1, (n - 1) * sides + k, (n - 1) * sides + k2))
    mb.add(verts, faces, mat, matrix)


def rounded_rect(cx, cy, hx, hy, r, n=8):
    r = max(0.3, min(r, hx - 0.05, hy - 0.05))
    pts = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oy = cx + sx * (hx - r), cy + sy * (hy - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def loft(mb, rings, mat, matrix=None):
    """closed solid from a list of rings (equal point count); end rings get fan caps"""
    m = len(rings[0])
    verts, faces = [], []
    for ring in rings:
        verts.extend(tuple(p) for p in ring)
    for i in range(len(rings) - 1):
        for k in range(m):
            k2 = (k + 1) % m
            faces.append((i * m + k, i * m + k2, (i + 1) * m + k2, (i + 1) * m + k))
    for idx in (0, len(rings) - 1):
        c = sum((Vector(p) for p in rings[idx]), Vector()) / m
        ci = len(verts)
        verts.append(tuple(c))
        for k in range(m):
            faces.append((ci, idx * m + (k + 1) % m, idx * m + k))
    mb.add(verts, faces, mat, matrix)


def superellipsoid(mb, a, b, c, e1, e2, mat, nu=32, nv=64, deform=None, matrix=None):
    verts, faces, rows = [], [], []
    for i in range(1, nu):
        u = -math.pi / 2 + math.pi * i / nu
        row = []
        for j in range(nv):
            v = -math.pi + 2 * math.pi * j / nv
            p = Vector((a * spow(math.cos(u), e1) * spow(math.cos(v), e2),
                        b * spow(math.cos(u), e1) * spow(math.sin(v), e2),
                        c * spow(math.sin(u), e1)))
            if deform:
                p = deform(p)
            row.append(len(verts))
            verts.append(tuple(p))
        rows.append(row)
    poles = []
    for z in (-c, c):
        p = Vector((0, 0, z))
        poles.append(len(verts))
        verts.append(tuple(deform(p) if deform else p))
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(nv):
            j2 = (j + 1) % nv
            faces.append((r0[j], r0[j2], r1[j2], r1[j]))
    for j in range(nv):
        j2 = (j + 1) % nv
        faces.append((poles[0], rows[0][j2], rows[0][j]))
        faces.append((poles[1], rows[-1][j], rows[-1][j2]))
    mb.add(verts, faces, mat, matrix)


def polar_solid(mb, rings, mat, seg=64, cx=0.0, cy=0.0, matrix=None):
    """
    closed solid of revolution with per-angle control.
    rings: list of functions th -> (r, z); a ring whose r is 0 is a pole.
    Ordered e.g. top pole -> outward rings -> down the side -> bottom pole.
    """
    verts, faces, R = [], [], []
    for fn in rings:
        r0, _ = fn(0.0)
        if r0 < 1e-6:
            _, z = fn(0.0)
            R.append([len(verts)])
            verts.append((cx, cy, z))
            continue
        ring = []
        for k in range(seg):
            th = 2 * math.pi * k / seg
            r, z = fn(th)
            ring.append(len(verts))
            verts.append((cx + r * math.cos(th), cy + r * math.sin(th), z))
        R.append(ring)
    for a, b in zip(R, R[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for k in range(seg):
            k2 = (k + 1) % seg
            if len(a) == 1:
                faces.append((a[0], b[k], b[k2]))
            elif len(b) == 1:
                faces.append((a[k], a[k2], b[0]))
            else:
                faces.append((a[k], a[k2], b[k2], b[k]))
    mb.add(verts, faces, mat, matrix)


def chamfer_box(mb, x0, x1, y0, y1, z0, z1, c, mat, matrix=None):
    c = min(c, (x1 - x0) / 3, (y1 - y0) / 3, (z1 - z0) / 3)
    pts = []
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            for z, sz in ((z0, 1), (z1, -1)):
                pts += [(x + sx * c, y, z + sz * c), (x, y + sy * c, z + sz * c), (x + sx * c, y + sy * c, z)]
    mb.hull(pts, mat, matrix)


def align_z(d):
    """rotation matrix taking +Z onto direction d"""
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()


def place(ob, x, y, rz=0.0, rx=0.0):
    ob.location = (x, y, 0)
    ob.rotation_euler = (math.radians(rx), 0, math.radians(rz))


# ---------------------------------------------------------------------------
# X1 wheelbarrow  (length ≈ 98, width 42, rim height 41, wheel Ø 25)
# ---------------------------------------------------------------------------
WB_R = 12.6                       # wheel radius / axle height
AXLE_R, AXLE_HOLE_FORK, AXLE_HOLE_HUB = 0.98, 1.06, 1.14   # Ø1.96 pin, Ø2.12 / Ø2.28 holes
TRAY_GROOVE = 0.15                # clearance of the frame grooves under the tray


def _to_wheel():
    return Matrix.Translation((0, 0, WB_R)) @ Matrix.Rotation(math.radians(90), 4, 'X')


def wb_wheel(mb):
    """tyre with chevron tread + dished rim and hub (no axle)"""
    tw = _to_wheel()
    prof = [(9.4 + 2.6 * math.cos(a), 3.2 * math.sin(a)) for a in
            (2 * math.pi * k / 28 for k in range(28))]
    mb.lathe(prof, M_RUBBER, 72, tw)
    for i in range(30):
        phi = 2 * math.pi * i / 30
        for side in (-1, 1):
            ys = side * (1.55 if i % 2 == 0 else 1.25)
            m = (Matrix.Translation((0, 0, WB_R)) @ Matrix.Rotation(phi, 4, 'Y')
                 @ Matrix.Translation((0, ys, 11.6)) @ Matrix.Rotation(math.radians(side * 22), 4, 'Z'))
            chamfer_box(mb, -1.0, 1.0, -0.85, 0.85, 0.0, 1.0, 0.25, M_RUBBER, m)
    hb = AXLE_HOLE_HUB                         # bore is part of the hub (no boolean through the hub)
    rim = [(hb, -4.2), (3.2, -4.2), (3.6, -2.4), (6.2, -1.6), (7.4, -2.6), (8.7, -2.6),
           (8.7, 2.6), (7.4, 2.6), (6.2, 1.6), (3.6, 2.4), (3.2, 4.2), (hb, 4.2)]
    mb.lathe(rim, M_METAL, 48, tw @ Matrix.Rotation(math.radians(3.75), 4, 'Z'))


def wb_axle(mb):
    """axle pin with a hex head on the -Y side"""
    tw = _to_wheel()
    mb.lathe([(0, -7.3), (AXLE_R, -7.3), (AXLE_R, 7.8), (0, 7.8)], M_METAL, 18, tw)
    mb.lathe([(0, 7.6), (1.75, 7.6), (1.75, 8.6), (0, 8.6)], M_METAL, 6, tw)     # head (y −8.6…−7.6)


def wb_tray(mb, t_side=1.1, t_floor=1.6):
    """rounded, tapered pan with sloped front, rolled rim"""
    zb, zt, rf = 24.0, 40.0, 3.0
    top = dict(cx=-26.0, hx=31.0, hy=21.0, r=8.0)
    bot = dict(cx=-35.0, hx=17.0, hy=12.5, r=5.0)

    def ring(z, shrink):
        sct = (z - zb) / (zt - zb)
        p = {k: bot[k] + (top[k] - bot[k]) * sct for k in top}
        pts = rounded_rect(p["cx"], 0.0, p["hx"] - shrink, p["hy"] - shrink, p["r"] - shrink, 8)
        return [(x, y, z) for x, y in pts]

    levels = []
    for k in range(6):
        th = math.radians(90 * k / 5)
        levels.append((zb + rf * (1 - math.cos(th)), rf * (1 - math.sin(th))))
    for k in range(1, 11):
        levels.append((zb + rf + (zt - zb - rf) * k / 10, 0.0))
    outer = [ring(z, sh) for z, sh in levels]
    inner = [ring(max(z, zb + t_floor) if sh > 0 else z, sh + t_side) for z, sh in levels]
    inner[0] = ring(zb + t_floor, rf + t_side)
    loft(mb, outer + inner[::-1], M_PAINT)
    lip = [(x, y, zt - 0.45) for x, y in rounded_rect(top["cx"], 0, top["hx"] + 0.3, top["hy"] + 0.3,
                                                      top["r"] + 0.3, 10)]
    sweep(mb, lip, 0.9, M_PAINT, 12, closed=True)


def wb_frame(mb, grow=0.0, plates=True):
    """tubular frame Ø2.5 (grow > 0 builds the groove cutter for the tray)"""
    R = WB_R
    for s in (-1, 1):
        rail = catmull([(0.37, s * 6.05, R + 0.11), (-8, s * 7.6, 17.6), (-20, s * 10.6, 23.35),
                        (-40, s * 12.2, 23.45), (-58, s * 13.5, 26.0), (-72, s * 14.5, 30.0),
                        (-87, s * 15.0, 33.6)], 12)
        sweep(mb, rail, 1.25 + grow, M_METAL, 16)
        sweep(mb, catmull([(-5, s * 7.0, 15.8), (-5.5, s * 10.5, 24), (-8.1, s * 12.6, 31.5)], 8),
              1.0 + grow, M_METAL, 12)
        if grow:
            continue
        sweep(mb, catmull([(-51, s * 13.2, 25.4), (-53.5, s * 14.4, 12), (-55, s * 15.0, 3.0),
                           (-52, s * 15.0, 1.2), (-45, s * 15.0, 1.2)], 10), 1.2, M_METAL, 14)
        g0, g1 = Vector((-74.5, s * 14.65, 30.7)), Vector((-88.5, s * 15.05, 33.9))
        sweep(mb, [g0.lerp(g1, k / 40) for k in range(41)],
              lambda q: 1.65 + 0.14 * math.cos(q * 2 * math.pi * 9), M_RUBBER, 16)
        if plates:                                   # fork plates that hold the axle
            y0, y1 = (4.45, 5.95) if s > 0 else (-5.95, -4.45)
            chamfer_box(mb, -3.0, 3.0, y0, y1, R - 3.0, R + 3.0, 0.5, M_METAL)
    sweep(mb, [(-40.13, -12.2, 23.55), (-40.13, 12.2, 23.55)], 1.0 + grow, M_METAL, 12)
    if not grow:
        sweep(mb, [(-12, -8.9, 20.2), (-12, 8.9, 20.2)], 1.0, M_METAL, 12)


def _cut(ob, cutter_mb):
    cut_ob = cutter_mb.build("_cut", bpy.context.scene.collection)
    md = ob.modifiers.new("cut", 'BOOLEAN')
    md.operation, md.object, md.solver = 'DIFFERENCE', cut_ob, 'EXACT'
    md.use_self = True
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    me = cut_ob.data
    bpy.data.objects.remove(cut_ob, do_unlink=True)
    bpy.data.meshes.remove(me)


SPLIT_Y = 0.0137     # wheel split plane, just off the tyre's vertex ring


def _axle_cutter(r=None, half=None):
    cm = MB()
    if r:
        cm.lathe([(0, -12.0), (r, -12.0), (r, 12.0), (0, 12.0)], M_METAL, 20,
                 _to_wheel() @ Matrix.Rotation(math.radians(7), 4, 'Z'))
    if half == "keep+":
        cm.box(-20, 20, -20, SPLIT_Y, -10, 40, M_METAL)
    elif half == "keep-":
        cm.box(-20, 20, SPLIT_Y, 20, -10, 40, M_METAL)
    return cm


def build_wheelbarrow_kit(coll):
    """
    the wheelbarrow as 5 printable parts, all placed in their assembled position:
      X1-1 tray (upside down, no supports)   X1-2 frame (tree supports)
      X1-3 / X1-4 wheel halves (cut face down)   X1-5 axle pin (stands on its head)
    """
    parts = []

    def mk(builder, code, name, rot, sup, explode, cutter=None):
        mb = MB()
        builder(mb)
        ob = mb.build(f"{code}_{name}", coll)
        if cutter is not None:
            _cut(ob, cutter)
        place(ob, -50, -115, -30)
        parts.append(dict(obj=ob, code=code, name=name, print_rot=tuple(math.radians(a) for a in rot),
                          support=sup, explode=Vector(explode)))

    groove = MB()
    wb_frame(groove, grow=TRAY_GROOVE, plates=False)
    mk(wb_tray, "X1-1", "Wheelbarrow tray", (180, 0, 0), False, (0, 0, 34), groove)
    mk(wb_frame, "X1-2", "Wheelbarrow frame", (0, 0, 0), True, (0, 0, 0), _axle_cutter(AXLE_HOLE_FORK))
    mk(wb_wheel, "X1-3", "Wheel half A", (90, 0, 0), False, (30, 9, 0), _axle_cutter(None, "keep+"))
    mk(wb_wheel, "X1-4", "Wheel half B", (-90, 0, 0), False, (30, -9, 0), _axle_cutter(None, "keep-"))
    mk(wb_axle, "X1-5", "Axle pin", (90, 0, 0), False, (14, -30, 0))
    return parts


def build_wheelbarrow(coll):
    """single-piece wheelbarrow (kept for reference / renders)"""
    mb = MB()
    wb_wheel(mb)
    wb_axle(mb)
    wb_tray(mb)
    wb_frame(mb)
    ob = mb.build("Wheelbarrow", coll)
    place(ob, -50, -115, -30)
    return ob


def ch_lathe(mb, profile, mat, seg, matrix):
    mb.lathe(profile, mat, seg, matrix)


# ---------------------------------------------------------------------------
# X2 cement bags on a block pallet
# ---------------------------------------------------------------------------
def cement_bag(mb, cx, cy, cz, rz, seed, a=25.0, b=15.0, c=5.0):
    def deform(p):
        x, y, z = p
        ax = abs(x) / a
        # flattened, sewn ends
        pinch = 1 - 0.55 * max(0.0, (ax - 0.72) / 0.28) ** 1.6
        z *= pinch
        # stacked bags sag in the middle of the top face
        if z > 0:
            z -= 0.45 * (1 - ax ** 2) * (1 - (abs(y) / b) ** 2) * (z / c)
        # paper wrinkles, stronger near the ends
        w = fbm((x * 0.35, y * 0.35, z * 0.35), 3, seed) * (0.18 + 0.35 * ax ** 3)
        y *= 1 + 0.035 * math.cos(x / a * math.pi)            # side bulge
        return Vector((x, y, z + w * (1 if z > 0 else 0.5)))

    m = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.radians(rz), 4, 'Z')
    superellipsoid(mb, a, b, c, 0.55, 0.22, M_BAG, 40, 112, deform, m)


def build_cement_pallet(coll):
    mb = MB()
    rnd = random.Random(7)
    PL, PW = 52.0, 64.0
    xs, ys = (-22.0, 0.0, 22.0), (-28.0, 0.0, 28.0)
    for x in xs:                                         # bottom boards
        chamfer_box(mb, x - 4, x + 4, -PW / 2, PW / 2, 0, 1.2, 0.2, M_WOOD)
    for x in xs:                                         # blocks
        for y in ys:
            chamfer_box(mb, x - 4, x + 4, y - 3.6, y + 3.6, 1.1, 4.6, 0.3, M_WOOD)
    for x in xs:                                         # stringer boards
        chamfer_box(mb, x - 4, x + 4, -PW / 2, PW / 2, 4.5, 5.8, 0.2, M_WOOD)
    n = 7
    for i in range(n):                                   # top deck
        y = -PW / 2 + 3.6 + i * (PW - 7.2) / (n - 1)
        dz = rnd.uniform(-0.08, 0.08)
        m = Matrix.Translation((0, y, 0)) @ Matrix.Rotation(math.radians(rnd.uniform(-0.5, 0.5)), 4, 'Z')
        chamfer_box(mb, -PL / 2, PL / 2, -3.6, 3.6, 5.7, 7.1 + dz, 0.25, M_WOOD, m)
    z = 7.1 - 0.6 + 4.6
    cement_bag(mb, 0.4, -15.4, z, 1.5, 1)
    cement_bag(mb, -0.3, 15.4, z, -1.0, 2)
    z2 = z + 8.6
    cement_bag(mb, 0.8, -14.9, z2, -2.5, 3)
    cement_bag(mb, -0.6, 15.6, z2, 2.0, 4)
    cement_bag(mb, 0.0, 0.3, z2 + 8.4, 86.0, 5)
    ob = mb.build("CementBags_Pallet", coll)
    place(ob, 90, -85)
    return ob


# ---------------------------------------------------------------------------
# X3 mortar board with a lumpy mortar heap and a brick trowel
# ---------------------------------------------------------------------------
def heap(mb, cx, cy, z0, R, H, mat, seed, seg=96, nr=28, scrape=None, sink=0.5):
    def rad(th):
        return R * (1 + 0.13 * noise.noise(Vector((math.cos(th) * 1.3, math.sin(th) * 1.3, seed))))

    def height(rn, th):
        base = H * max(0.0, 1 - rn ** 1.8) ** 1.3
        p = Vector((rn * math.cos(th) * 2.2, rn * math.sin(th) * 2.2, seed * 3.1))
        lump = 0.16 * H * fbm(p, 4, seed) * (1 - rn ** 2)
        grain = 0.05 * H * noise.noise(p * 6.0)
        return base + lump + grain

    rings = [lambda th: (0.0, z0 + height(0.0, 0.0))]
    for k in range(1, nr + 1):
        def f(th, k=k):
            rn = k / nr
            r = rad(th) * rn
            z = z0 + height(rn, th)
            if scrape:
                x = cx + r * math.cos(th)
                z = min(z, scrape(x))
            if k == nr:
                z = z0 - sink
            else:                                   # never dip below the rim plane
                z = max(z, z0 - sink + 0.08 * (1 - rn) + 0.02)
            return r, z
        rings.append(f)
    rings.append(lambda th: (0.0, z0 - sink))
    polar_solid(mb, rings, mat, seg, cx, cy)


def build_mortar_board(coll):
    mb = MB()
    L, W = 78.0, 65.0
    for x in (-L / 2 + 8, L / 2 - 14):                  # battens underneath
        chamfer_box(mb, x, x + 6, -W / 2 + 1, W / 2 - 1, 0, 4.2, 0.3, M_WOOD)
    pw = (W - 2 * 0.5) / 3                              # 3 planks with gaps
    for i in range(3):
        y0 = -W / 2 + i * (pw + 0.5)
        chamfer_box(mb, -L / 2, L / 2, y0, y0 + pw, 4.0, 7.0 + 0.06 * i, 0.35, M_BOARD)
    top = 7.0
    heap(mb, 3, 2, top, 21.0, 9.5, M_MORTAR, 1.0,
         scrape=lambda x: top + 6.2 - 0.25 * max(0.0, x - 8))       # trowel-flattened side
    for (x, y, r, h, s) in ((-27, -20, 4.5, 1.4, 2.0), (28, 22, 3.2, 1.1, 3.0), (-24, 23, 2.6, 0.9, 4.0)):
        heap(mb, x, y, top, r, h, M_MORTAR, s, seg=40, nr=8, sink=0.3)
    # brick trowel pushed into the heap
    tm = (Matrix.Translation((-1.0, 0.5, top + 1.0)) @ align_z((-0.45, 0.25, 0.86))
          @ Matrix.Rotation(math.radians(30), 4, 'Z'))
    blade = [(0, 0), (5.6, 12.5), (4.6, 18.5), (-4.6, 18.5), (-5.6, 12.5)]
    mb.hull([(x, y, z) for x, z in blade for y in (-0.4, 0.4)], M_METAL, tm)
    sweep(mb, [(0, 0, 18.0), (0, -0.6, 21.0), (0, -3.0, 23.0), (0, -3.0, 25.0)], 0.7, M_METAL, 10,
          matrix=tm)
    mb.lathe([(0, 24.2), (1.5, 24.2), (2.0, 25.6), (2.0, 26.2), (1.8, 26.6), (1.85, 34.0),
              (1.4, 35.4), (0, 35.8)], M_WOOD, 24, tm @ Matrix.Translation((0, -3.0, 0)))
    ob = mb.build("MortarBoard", coll)
    place(ob, 20, -130, 12)
    return ob


# ---------------------------------------------------------------------------
# X4 round-point shovel (total ≈ 77 mm, blade 24 × 15)
# ---------------------------------------------------------------------------
def build_shovel(coll):
    mb = MB()
    NI, NJ, t = 22, 34, 1.0
    v0, v1 = 0.6, 24.0

    def S(i, j):
        u = -1 + 2 * i / (NI - 1)
        v = v0 + (v1 - v0) * j / (NJ - 1)
        w = 7.5 * min(1.0, (v / 11.0)) ** 0.55
        x = u * w
        y = -1.5 * u * u * min(1.0, v / 7.0) - 0.5 * math.sin(math.pi * v / v1)   # dished blade
        return Vector((x, y, v))

    front = [[S(i, j) for j in range(NJ)] for i in range(NI)]
    verts, faces = [], []
    idx_f = [[0] * NJ for _ in range(NI)]
    idx_b = [[0] * NJ for _ in range(NI)]
    for i in range(NI):
        for j in range(NJ):
            idx_f[i][j] = len(verts)
            verts.append(tuple(front[i][j]))
            idx_b[i][j] = len(verts)
            verts.append(tuple(front[i][j] + Vector((0, t, 0))))
    for i in range(NI - 1):
        for j in range(NJ - 1):
            faces.append((idx_f[i][j], idx_f[i + 1][j], idx_f[i + 1][j + 1], idx_f[i][j + 1]))
            faces.append((idx_b[i][j], idx_b[i][j + 1], idx_b[i + 1][j + 1], idx_b[i + 1][j]))
    for i in range(NI - 1):           # bottom and top edges
        for j in (0, NJ - 1):
            faces.append((idx_f[i][j], idx_b[i][j], idx_b[i + 1][j], idx_f[i + 1][j]))
    for j in range(NJ - 1):           # side edges
        for i in (0, NI - 1):
            faces.append((idx_f[i][j], idx_f[i][j + 1], idx_b[i][j + 1], idx_b[i][j]))
    mb.add(verts, faces, M_METAL)
    # rolled step on the top edge, spine, socket
    sweep(mb, [S(i, NJ - 1) + Vector((0, 0.5, 0)) for i in range(NI)], 0.75, M_METAL, 12)
    ax = Vector((0, 1.7, 0))
    sweep(mb, catmull([(0, 1.0, 5.0), (0, 1.3, 11.0), (0, 1.6, 17.0)], 8),
          lambda q: 0.35 + 0.5 * q, M_METAL, 10)
    mb.lathe([(0, 14.0), (0.9, 14.0), (2.05, 17.5), (2.05, 21.5), (1.75, 30.0), (0, 30.0)], M_METAL, 28,
             Matrix.Translation(ax))
    for z in (19.0, 26.0):                               # rivets
        superellipsoid(mb, 0.55, 0.55, 0.55, 1, 1, M_METAL, 8, 12,
                       matrix=Matrix.Translation((0, ax.y - 1.85, z)))
    # ash shaft + D-grip
    mb.lathe([(0, 28.5), (1.5, 28.5), (1.45, 50.0), (1.38, 68.5), (0, 69.5)], M_WOOD, 28,
             Matrix.Translation(ax))
    for s in (-1, 1):
        sweep(mb, catmull([(0, ax.y, 66.0), (s * 2.6, ax.y, 69.5), (s * 4.4, ax.y, 73.5),
                           (s * 4.6, ax.y, 76.0)], 8), 1.05, M_WOOD, 12)
    sweep(mb, [(-5.6 + 11.2 * k / 30, ax.y, 76.0) for k in range(31)],
          lambda q: 1.3 + 0.08 * math.sin(q * math.pi), M_WOOD, 16)
    ob = mb.build("Shovel", coll)
    place(ob, 55, -60, 0, -12)
    return ob


# ---------------------------------------------------------------------------
# X5 bucket with rolled rim, ribs, ears, wire handle and mortar inside
# ---------------------------------------------------------------------------
def build_bucket(coll):
    mb = MB()
    h, rb, rt, w = 20.0, 7.5, 11.0, 1.0

    def r(z):
        return rb + (rt - rb) * z / h

    prof = [(0, 0.6), (6.3, 0.6), (6.6, 0.0), (7.3, 0.0), (r(0.9), 0.9)]
    for zr in (6.5, 13.0):                               # pressed ribs
        prof += [(r(zr - 0.9), zr - 0.9), (r(zr - 0.4) + 0.35, zr - 0.4),
                 (r(zr + 0.4) + 0.35, zr + 0.4), (r(zr + 0.9), zr + 0.9)]
    prof.append((r(h - 1.5), h - 1.5))
    rc, rr = (rt + 0.1, h - 0.75), 0.75                  # rolled rim
    for k in range(13):
        a = math.radians(-100 + 290 * k / 12)
        prof.append((rc[0] + rr * math.cos(a), rc[1] + rr * math.sin(a)))
    prof += [(r(h - 1.6) - w, h - 1.6), (r(1.6) - w * 0.9, 1.6), (0, 1.6)]
    mb.lathe(prof, M_METAL, 72)
    # ears
    for s in (-1, 1):
        superellipsoid(mb, 1.0, 1.5, 2.0, 0.45, 0.45, M_METAL, 12, 20,
                       matrix=Matrix.Translation((s * (r(16.5) + 0.55), 0, 16.5)))
    # wire handle Ø 1.4 with a grip
    arc = []
    for k in range(41):
        a = math.pi * k / 40
        arc.append((-(rt + 1.2) * math.cos(a), 0.0, 16.5 + 12.5 * math.sin(a) ** 0.9))
    sweep(mb, arc, 0.7, M_METAL, 10)
    grip = [p for k, p in enumerate(arc) if 15 <= k <= 25]
    sweep(mb, grip, lambda q: 1.3 + 0.1 * math.cos(q * 2 * math.pi * 4), M_WOOD, 14)
    # mortar filling (lumpy surface) – also stiffens the thin bucket for printing
    zf = 14.0

    def fill_ring(rn):
        def f(th):
            p = Vector((rn * math.cos(th) * 2, rn * math.sin(th) * 2, 5.0))
            return (r(zf) - w + 0.3) * rn, zf + 1.1 * (1 - rn ** 2) + 0.45 * fbm(p, 3, 5)
        return f

    rings = [lambda th: (0.0, zf + 1.1 + 0.45 * fbm(Vector((0, 0, 5.0)), 3, 5))]
    rings += [fill_ring(k / 14) for k in range(1, 15)]
    rings += [lambda th: (r(1.2) - w * 0.9 + 0.3, 1.2), lambda th: (0.0, 1.2)]
    polar_solid(mb, rings, M_MORTAR, 72)
    ob = mb.build("Bucket", coll)
    place(ob, 80, -145, 20)
    return ob


# ---------------------------------------------------------------------------
# X6 bricks (rounded, slightly irregular, chipped)
# ---------------------------------------------------------------------------
BL, BW, BH = 17.0, 8.0, 5.0
BRICK_E, BRICK_NU, BRICK_NV = 0.08, 24, 56   # edge sharpness (lower = sharper)


def brick(mb, x, y, z, rz, seed, half=False):
    rnd = random.Random(seed)
    a = BL / 2 * (0.5 if half else 1.0)
    corner = Vector((rnd.choice((-1, 1)) / a, rnd.choice((-1, 1)) / (BW / 2), rnd.choice((-1, 1)) / (BH / 2)))
    n = corner.normalized()
    d = Vector((a, BW / 2, BH / 2)).dot(Vector((abs(n.x), abs(n.y), abs(n.z)))) - rnd.uniform(1.0, 1.6)

    def deform(p):
        q = Vector(p)
        if q.length > 1e-6:
            q += q.normalized() * 0.09 * fbm(q * 1.3, 4, seed)
        over = q.dot(n) - d                              # flat chipped corner
        if over > 0:
            q -= n * over
        if half:                                        # rough broken end
            lim = a * 0.82 + 0.35 * fbm(Vector((0, q.y * 0.8, q.z * 0.8)), 3, seed + 9)
            q.x = min(q.x, lim)
        return q

    m = (Matrix.Translation((x, y, z + BH / 2)) @ Matrix.Rotation(math.radians(rz), 4, 'Z'))
    # convex hull of the deformed samples: sharp edges, slightly irregular faces, never self-intersects
    pts = []
    for i in range(1, BRICK_NU):
        u = -math.pi / 2 + math.pi * i / BRICK_NU
        for j in range(BRICK_NV):
            v = -math.pi + 2 * math.pi * j / BRICK_NV
            pts.append(tuple(deform(Vector((a * spow(math.cos(u), BRICK_E) * spow(math.cos(v), BRICK_E),
                                             BW / 2 * spow(math.cos(u), BRICK_E) * spow(math.sin(v), BRICK_E),
                                             BH / 2 * spow(math.sin(u), BRICK_E))))))
    pts += [tuple(deform(Vector((0, 0, -BH / 2)))), tuple(deform(Vector((0, 0, BH / 2))))]
    mb.hull(pts, M_BRICK, m)


def build_loose_bricks(coll):
    mb = MB()
    sx, sy = 160.0, -120.0
    k = 0
    for layer in range(4):                              # cross-laid stack
        z = layer * (BH - 0.4)
        for i in range(3):
            o = (i - 1) * (BW + 0.7)
            if layer % 2 == 0:
                brick(mb, sx + 0.3 * (i - 1), sy + o, z, 0.8 * (i - 1), 100 + k)
            else:
                brick(mb, sx + o, sy + 0.2 * (i - 1), z, 90 + 0.7 * (i - 1), 100 + k)
            k += 1
    for x, y, rz, half in ((-20, -160, 15, False), (-2, -166, -20, False), (-35, -150, 70, True),
                           (190, -150, 35, False), (178, -95, -10, True), (-110, -140, 50, False)):
        brick(mb, x, y, 0, rz, 200 + k, half)
        k += 1
    brick(mb, -10.5, -162.5, BH - 0.6, 40, 300)
    return mb.build("LooseBricks", coll)


# ---------------------------------------------------------------------------
# X7 sand pile
# ---------------------------------------------------------------------------
def build_sand_pile(coll):
    mb = MB()
    heap(mb, 0, 0, 0.0, 24.0, 12.0, M_SAND, 7.0, seg=128, nr=40, sink=0.0)
    ob = mb.build("SandPile", coll)
    ob.scale = (1.0, 0.8, 1.0)
    place(ob, 25, -76, 25)
    return ob


PRINT_ROT = {"X4": (-90.0, 0.0, 0.0)}              # shovel lies flat

BUILDERS = [(build_cement_pallet, "X2", False),
            (build_mortar_board, "X3", False), (build_shovel, "X4", True),
            (build_bucket, "X5", True), (build_loose_bricks, "X6", False),
            (build_sand_pile, "X7", False)]


SMOOTH = {"X1", "X2", "X3", "X4", "X5", "X6", "X7"}
SOFT_MATS = {M_MORTAR, M_SAND, M_BAG, M_RUBBER}     # smooth-shaded materials (renders only)


def smooth(ob):
    mats = [0] * len(ob.data.polygons)
    ob.data.polygons.foreach_get("material_index", mats)
    ob.data.polygons.foreach_set("use_smooth", [m in SOFT_MATS for m in mats])
    ob.data.update()
