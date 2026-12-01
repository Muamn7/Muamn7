# -*- coding: utf-8 -*-
"""
نسخة مُجزّأة قابلة للتركيب (Kit) من مجسّم البيت قيد الإنشاء
Modular, easy-to-assemble kit version of the construction house diorama.

- الجدران (طابوق) قطع منفصلة عن الأعمدة والسقوف (كونكريت) -> كل لون يُطبع لوحده
- الأعمدة: لسان (Peg) 8×8 مم بالأسفل والأعلى يدخل في فتحات (Sockets) السقف
- الجدار: لسان جانبي (Tongue) ينزلق من الأعلى داخل مجرى (Slot) العمود
- الأعتاب (لنتلات) قطع رمادية منفصلة تدخل في فرزة فوق الشباك/الباب
- الستارة تدخل في مجرى بعمق 1 مم على السطح، والدرج يدخل في تجويف 0.8 مم
- كل القطع تدخل سرير Creality K1 (220 × 220) بالقياس الحقيقي 1:1

Run:
  blender --background --python modular_house.py -- --out ./output_modular [--no-render]
Outputs: stl/*.stl, construction_house_kit_K1.3mf, construction_house_kit.blend,
         instructions/*.png (exploded view + step-by-step assembly images)
"""
import math
import os
import sys
import time

import bpy  # noqa: E402  (bpy first)
import bmesh
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else bpy.path.abspath("//")
sys.path.insert(0, HERE)
import construction_house as ch  # noqa: E402
import make_orca_3mf as mo       # noqa: E402
from construction_house import (MB, M_BRICK, M_MORTAR, M_CONCRETE, M_WOOD,  # noqa: E402
                                BRICK_L, BRICK_W, BRICK_H, JOINT, COURSE, PITCH, CORE_T)

# ---------------------------------------------------------------------------
# fit tolerances (FDM, 0.4 nozzle).  زِد CL إذا كانت القطع ضيقة على طابعتك
# ---------------------------------------------------------------------------
CL = 0.2            # clearance per side between wall panel and column face
TONGUE_W, TONGUE_L = 4.0, 2.0      # wall tongue (into column slot)
SLOT_W, SLOT_D = TONGUE_W + 2 * CL, TONGUE_L + 0.3
PEG, PEG_L = 8.0, 3.0              # column pegs
SOCKET, SOCKET_D = PEG + 0.4, PEG_L + 0.5
TOP_CLEAR = 0.3     # wall panels are 0.3 mm lower than the columns
LINTEL_CL = 0.15
GROOVE_D = 1.0      # parapet groove in the roof slab
POCKET_D = 0.8      # stair pocket in slab 1

# ---------------------------------------------------------------------------
# layout (mm) – footprint 216 × 156 so every slab fits the 220 × 220 K1 bed
# ---------------------------------------------------------------------------
COL = 12.0
X0, X1, Y0, Y1 = -108.0, 108.0, -40.0, 116.0
XL, XR, YF, YB = X0 + 6, X1 - 6, Y0 + 6, Y1 - 6       # -102, 102, -34, 110
XM, YM = 36.0, 38.0
GF_N, FF_N, PAR_N = 22, 20, 4

Z_G0 = -1.0                        # ground plate sits in a 1 mm recess of the base
Z_GF = Z_G0 + 5.0                  # 4
Z_S1 = Z_GF + GF_N * COURSE        # 136
Z_FF = Z_S1 + 10.0                 # 146
Z_S2 = Z_FF + FF_N * COURSE        # 266
Z_RT = Z_S2 + 10.0                 # 276
ROOF_X1 = 43.0

BASE_W, BASE_D, BASE_T = 432.0, 340.0, 15.0     # 4 tiles of 216 × 170

COLS = [(x, y) for x in (XL, -XM, XM, XR) for y in (YF, YB)] + [(XL, YM), (XR, YM)]

# wall panels: (axis, line, ua, ub, openings, segments)   openings (ua, ub, k0, k1)
GF_WALLS = [
    ("x", YF, -96, -42, [(-83, -55, 7, 15)], None),
    ("x", YF, -30, 30, [(-17, 17, 0, 16)], None),
    ("x", YF, 42, 96, [(55, 83, 7, 15)], None),
    ("x", YB, -96, -42, [], None),
    ("x", YB, -30, 30, [(-14, 14, 7, 15)], None),
    ("x", YB, 42, 96, [], None),
    ("y", XL, -28, 32, [], None),
    ("y", XL, 44, 104, [(58, 90, 7, 15)], None),
    ("y", XR, -28, 32, [], None),
    ("y", XR, 44, 104, [(58, 90, 7, 15)], None),
    ("y", -XM, -28, 104, [(56, 86, 0, 16)], None),
]
FF_WALLS = [
    ("x", YF, -96, -42, [(-83, -55, 6, 14)], None),
    ("x", YF, -30, 30, [(-17, 17, 0, 16)], None),
    ("x", YF, 42, 96, [], [(42, 58, 14), (58, 76, 12), (76, 96, 10)]),
    ("x", YB, -96, -42, [], None),
    ("x", YB, -30, 30, [(-14, 14, 6, 14)], None),
    ("x", YB, 42, 96, [], None),
    ("y", XL, -28, 32, [], None),
    ("y", XL, 44, 104, [(58, 90, 6, 14)], None),
    ("y", XR, -28, 32, [], [(-28, -8, 10), (-8, 12, 12), (12, 32, 14)]),
    ("y", XR, 44, 104, [], None),
]
LINTEL_OVER = 6.0   # lintel bears 6 mm on each side of the opening

PARTS = []          # every printable part: dict(obj, code, name, group, ...)
GROUPS = {
    1: "Base", 2: "Ground plate", 3: "Columns GF", 4: "Walls GF", 5: "Lintels",
    6: "Slab 1", 7: "Stairs", 8: "Columns 1F", 9: "Walls 1F", 10: "Roof slab",
    11: "Parapet", 12: "Formwork", 13: "Site props",
}
GROUPS_AR = {
    1: "القاعدة", 2: "أرضية الطابق الأرضي", 3: "أعمدة الطابق الأرضي", 4: "جدران الطابق الأرضي",
    5: "الأعتاب (اللنتلات)", 6: "السقف الأول", 7: "الدرج", 8: "أعمدة الطابق الثاني",
    9: "جدران الطابق الثاني", 10: "سقف السطح", 11: "الستارة", 12: "القالب الخشبي", 13: "المعدات",
}


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def extrude_z(mb, poly, z0, z1, mat, dx=0.0, dy=0.0):
    n = len(poly)
    v = [(x + dx, y + dy, z0) for x, y in poly] + [(x + dx, y + dy, z1) for x, y in poly]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    mb.add(v, f, mat)


def column_section(slots):
    """12 × 12 square with a vertical slot on each face listed in `slots`"""
    h, w, d = COL / 2, SLOT_W / 2, SLOT_D
    p = [(-h, -h)]
    if "ny" in slots:
        p += [(-w, -h), (-w, -h + d), (w, -h + d), (w, -h)]
    p.append((h, -h))
    if "px" in slots:
        p += [(h, -w), (h - d, -w), (h - d, w), (h, w)]
    p.append((h, h))
    if "py" in slots:
        p += [(w, h), (w, h - d), (-w, h - d), (-w, h)]
    p.append((-h, h))
    if "nx" in slots:
        p += [(-h, w), (-h + d, w), (-h + d, -w), (-h, -w)]
    return p


def finalize(ob, cutters=None):
    """boolean: subtract cutters (or nothing) and merge all overlapping shells"""
    cm = MB()
    if cutters:
        for c in cutters:
            cm.box(*c, M_CONCRETE)
    else:
        cm.box(-9000, -8999, -9000, -8999, -9000, -8999, M_CONCRETE)   # far away
    cut = cm.build("_cutter", bpy.context.scene.collection)
    md = ob.modifiers.new("Bool", 'BOOLEAN')
    md.operation, md.object, md.solver = 'DIFFERENCE', cut, 'EXACT'
    md.use_self = True
    dg = bpy.context.evaluated_depsgraph_get()
    new_me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data
    ob.data = new_me
    new_me.name = ob.name
    bpy.data.meshes.remove(old)
    me = cut.data
    bpy.data.objects.remove(cut, do_unlink=True)
    bpy.data.meshes.remove(me)
    return ob


def register(ob, code, name, group, explode=(0, 0, 0), print_rot=(0, 0, 0), support=False,
             step_offset=(0, 0, 60), anchor_out=None):
    PARTS.append(dict(obj=ob, code=code, name=name, group=group, explode=Vector(explode),
                      print_rot=print_rot, support=support, step_offset=Vector(step_offset),
                      home=ob.location.copy()))
    ob["code"] = code


# ---------------------------------------------------------------------------
# wall panel
# ---------------------------------------------------------------------------
def wall_panel(axis, c, ua, ub, zb, n, openings=(), segments=None, ref=0.0,
               tongues=True, top_clear=TOP_CLEAR):
    """returns (MB with bricks + core + tongues, [lintel boxes])"""
    mb = MB()
    if segments is None:
        segments = [(ua, ub, n)]

    def put(a, b, ta, tb, za, zz, mat, target=mb):
        if axis == "x":
            target.box(a, b, c + ta, c + tb, za, zz, mat)
        else:
            target.box(c + ta, c + tb, a, b, za, zz, mat)

    def n_at(u):
        for a, b, k in segments:
            if a - 1e-6 <= u <= b + 1e-6:
                return k
        return 0

    cuts = list(openings)
    lintels = []
    for oa, ob_, k0, k1 in openings:
        if k1 < n_at((oa + ob_) / 2):
            la, lb = oa - LINTEL_OVER, ob_ + LINTEL_OVER
            cuts.append((la, lb, k1, k1 + 1))                       # notch for the lintel
            lintels.append((la + LINTEL_CL, lb - LINTEL_CL,
                            zb + k1 * COURSE + 0.1, zb + (k1 + 1) * COURSE - 0.1))

    # bricks
    for sa, sb, k_n in segments:
        for k in range(k_n):
            holes = sorted((a, b) for a, b, k0, k1 in cuts if k0 <= k < k1)
            ivs, cur = [], sa
            for a, b in holes:
                if b <= cur or a >= sb:
                    continue
                if a > cur:
                    ivs.append((cur, a))
                cur = max(cur, b)
            if cur < sb:
                ivs.append((cur, sb))
            off = 0.0 if k % 2 == 0 else PITCH / 2
            z0 = zb + k * COURSE + JOINT / 2
            for a, b in ivs:
                j = math.floor((a - ref + off) / PITCH) - 1
                while True:
                    p = ref - off + j * PITCH
                    if p >= b:
                        break
                    ba, bb = max(p, a), min(p + BRICK_L, b)
                    if bb - ba >= 2.5:
                        put(ba, bb, -BRICK_W / 2, BRICK_W / 2, z0, z0 + BRICK_H, M_BRICK)
                    j += 1
    # mortar core
    xs = {s[0] for s in segments} | {s[1] for s in segments}
    for a, b, _, _ in cuts:
        xs |= {a, b}
    xs = sorted(x for x in xs if ua <= x <= ub)
    for xa, xb in zip(xs, xs[1:]):
        m = (xa + xb) / 2
        k_n = n_at(m)
        if k_n == 0:
            continue
        holes = sorted((k0, k1) for a, b, k0, k1 in cuts if a < m < b)
        k = 0
        for k0, k1 in holes:
            if k0 > k:
                put(xa, xb, -CORE_T / 2, CORE_T / 2, zb + k * COURSE, zb + k0 * COURSE, M_MORTAR)
            k = max(k, k1)
        if k < k_n:
            put(xa, xb, -CORE_T / 2, CORE_T / 2, zb + k * COURSE, zb + k_n * COURSE - top_clear, M_MORTAR)
    # tongues into the column slots
    if tongues:
        put(ua - TONGUE_L, ua + 0.5, -TONGUE_W / 2, TONGUE_W / 2, zb,
            zb + n_at(ua) * COURSE - top_clear, M_MORTAR)
        put(ub - 0.5, ub + TONGUE_L, -TONGUE_W / 2, TONGUE_W / 2, zb,
            zb + n_at(ub) * COURSE - top_clear, M_MORTAR)
    return mb, lintels


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
def build_house(coll):
    t0 = time.time()
    slots_gf = {p: set() for p in COLS}
    slots_ff = {p: set() for p in COLS}

    def walls(level, defs, zb, n, slots, code0, group, explode_up):
        lint_parts = []
        for i, (axis, c, ua, ub, ops, segs) in enumerate(defs):
            ua_c, ub_c = ua + CL, ub - CL
            if segs:
                segs = [(max(a, ua_c), min(b, ub_c), k) for a, b, k in segs]
            ref = XL if axis == "x" else YF
            mb, lint = wall_panel(axis, c, ua_c, ub_c, zb, n, ops, segs, ref)
            code = f"W{code0 + i:02d}"
            ob = finalize(mb.build(f"{code}_Wall", coll))
            # which columns does this panel slide into?
            if axis == "x":
                ends = [((ua - 6, c), "px"), ((ub + 6, c), "nx")]
                normal = Vector((0, -1 if c < 0 else 1, 0))
                rot = (math.radians(90), 0, 0)
            else:
                ends = [((c, ua - 6), "py"), ((c, ub + 6), "ny")]
                normal = Vector((-1 if c < 0 else 1, 0, 0)) if abs(c) > 50 else Vector((0, 0, 0))
                rot = (0, math.radians(90), 0)
            for pos, face in ends:
                slots[pos].add(face)
            register(ob, code, f"Wall {level}", group, explode=normal * 45 + Vector((0, 0, explode_up)),
                     print_rot=rot, step_offset=Vector((0, 0, 70)))
            for la, lb, za, zz in lint:
                lint_parts.append((axis, c, la, lb, za, zz, normal))
        return lint_parts

    lint_gf = walls("GF", GF_WALLS, Z_GF, GF_N, slots_gf, 1, 4, 40)
    lint_ff = walls("1F", FF_WALLS, Z_FF, FF_N, slots_ff, len(GF_WALLS) + 1, 9, 210)
    print(f"[kit] walls {time.time() - t0:.1f}s")

    # lintels
    li = 1
    for lints, up in ((lint_gf, 40), (lint_ff, 210)):
        for axis, c, la, lb, za, zz, normal in lints:
            mb = MB()
            t = BRICK_W / 2 + 0.5
            if axis == "x":
                mb.box(la, lb, c - t, c + t, za, zz, M_CONCRETE)
            else:
                mb.box(c - t, c + t, la, lb, za, zz, M_CONCRETE)
            ob = finalize(mb.build(f"L{li:02d}_Lintel", coll))
            out = normal if normal.length > 0 else Vector((1, 0, 0))
            register(ob, f"L{li:02d}", "Lintel", 5, explode=out * 80 + Vector((0, 0, up)),
                     step_offset=out * 35)
            li += 1

    # columns
    ci = 1
    for level, zb, n, slots in (("GF", Z_GF, GF_N, slots_gf), ("1F", Z_FF, FF_N, slots_ff)):
        for (x, y) in COLS:
            mb = MB()
            z1 = zb + n * COURSE
            extrude_z(mb, column_section(slots[(x, y)]), zb, z1, M_CONCRETE, x, y)
            mb.box(x - PEG / 2, x + PEG / 2, y - PEG / 2, y + PEG / 2, zb - PEG_L, zb + 0.5, M_CONCRETE)
            if level == "GF" or x < ROOF_X1:
                mb.box(x - PEG / 2, x + PEG / 2, y - PEG / 2, y + PEG / 2, z1 - 0.5, z1 + PEG_L, M_CONCRETE)
            ob = finalize(mb.build(f"C{ci:02d}_Column", coll))
            free = [f for f in ("ny", "py", "nx", "px") if f not in slots[(x, y)]]
            # lay the column on a face that has no slot
            free.sort(key=lambda f: {"ny": 0, "nx": 1, "px": 2, "py": 3}[f])
            rot = {"ny": (math.radians(90), 0, 0), "py": (math.radians(-90), 0, 0),
                   "nx": (0, math.radians(-90), 0), "px": (0, math.radians(90), 0)}[free[0]]
            register(ob, f"C{ci:02d}", f"Column {level}", 3 if level == "GF" else 8,
                     explode=(0, 0, 20 if level == "GF" else 190), print_rot=rot,
                     step_offset=(0, 0, 45))
            ci += 1
    print(f"[kit] columns {time.time() - t0:.1f}s")

    # ground plate G0
    mb = MB()
    mb.box(X0, X1, Y0, Y1, Z_G0, Z_GF, M_CONCRETE)
    cut = [(x - SOCKET / 2, x + SOCKET / 2, y - SOCKET / 2, y + SOCKET / 2, Z_GF - SOCKET_D, Z_GF + 1)
           for x, y in COLS]
    register(finalize(mb.build("G0_GroundPlate", coll), cut), "G0", "Ground plate", 2,
             explode=(0, 0, 0), step_offset=(0, 0, 40))

    # slab 1 (sockets both sides + stair pocket)
    stx0, stx1, sty0, sty1 = 62.0, XR - COL / 2 - 0.5, -6.0, 104.0
    mb = MB()
    mb.box(X0 - 1, X1 + 1, Y0 - 1, Y1 + 1, Z_S1, Z_FF, M_CONCRETE)
    cut = []
    for x, y in COLS:
        cut.append((x - SOCKET / 2, x + SOCKET / 2, y - SOCKET / 2, y + SOCKET / 2, Z_S1 - 1, Z_S1 + SOCKET_D))
        cut.append((x - SOCKET / 2, x + SOCKET / 2, y - SOCKET / 2, y + SOCKET / 2, Z_FF - SOCKET_D, Z_FF + 1))
    cut.append((stx0 - 0.3, stx1 + 0.3, sty0 - 0.3, sty1 + 0.3, Z_FF - POCKET_D, Z_FF + 1))
    register(finalize(mb.build("S1_Slab", coll), cut), "S1", "Slab 1", 6,
             explode=(0, 0, 130), step_offset=(0, 0, 55))

    # stairs (solid, sits in the pocket)
    mb = MB()
    steps = 11
    rise = (Z_S2 - Z_FF) / steps
    tread = (sty1 - sty0) / steps
    zb = Z_FF - POCKET_D
    poly = [(sty0, zb)]
    for i in range(steps):
        poly += [(sty0 + i * tread, Z_FF + (i + 1) * rise), (sty0 + (i + 1) * tread, Z_FF + (i + 1) * rise)]
    poly += [(sty1, zb)]
    mb.extrude_x(poly, stx0, stx1, M_CONCRETE)
    register(finalize(mb.build("ST_Stairs", coll)), "ST", "Stairs", 7,
             explode=(0, 0, 175), step_offset=(0, 0, 90))

    # roof slab with sockets + parapet grooves
    mb = MB()
    mb.box(X0 - 1, ROOF_X1, Y0 - 1, Y1 + 1, Z_S2, Z_RT, M_CONCRETE)
    g = BRICK_W / 2 + 0.2
    cut = [(x - SOCKET / 2, x + SOCKET / 2, y - SOCKET / 2, y + SOCKET / 2, Z_S2 - 1, Z_S2 + SOCKET_D)
           for x, y in COLS if x < ROOF_X1]
    pa0 = XL + BRICK_W / 2 + 0.2
    cut += [(pa0 - 0.2, 4.2, YF - g, YF + g, Z_RT - GROOVE_D, Z_RT + 1),
            (pa0 - 0.2, XM + 0.2, YB - g, YB + g, Z_RT - GROOVE_D, Z_RT + 1),
            (XL - g, XL + g, YF - 4.2, YB + 4.2, Z_RT - GROOVE_D, Z_RT + 1)]
    register(finalize(mb.build("S2_RoofSlab", coll), cut), "S2", "Roof slab", 10,
             explode=(0, 0, 250), step_offset=(0, 0, 55))

    # parapet panels (in the grooves)
    pz = Z_RT - GROOVE_D
    par = [("x", YF, pa0, 4.0, [(pa0, -50, 4), (-50, -32, 3), (-32, -14, 2), (-14, 4, 1)], (0, -1, 0)),
           ("x", YB, pa0, XM, None, (0, 1, 0)),
           ("y", XL, YF - 4, YB + 4, None, (-1, 0, 0))]
    for i, (axis, c, ua, ub, segs, nrm) in enumerate(par):
        mb, _ = wall_panel(axis, c, ua, ub, pz, PAR_N, (), segs, XL if axis == "x" else YF,
                           tongues=False, top_clear=0.0)
        ob = finalize(mb.build(f"P{i + 1}_Parapet", coll))
        register(ob, f"P{i + 1}", "Parapet", 11, explode=Vector(nrm) * 40 + Vector((0, 0, 290)),
                 print_rot=(math.radians(90), 0, 0) if axis == "x" else (0, math.radians(90), 0),
                 step_offset=(0, 0, 45))

    # timber formwork (rests on the right wall, column tops and the stairs)
    mb = MB()
    fx0, fx1, fy0, fy1, fz = ROOF_X1 + 0.3, XR + 6, 28.0, Y1, Z_S2
    for y in (fy0, 52, 76, 100, fy1 - 5):
        mb.box(fx0, fx1, y, y + 5, fz, fz + 6, M_WOOD)
    for x in (fx0, XR - 3):
        mb.box(x, x + 6, fy0, fy1, fz, fz + 6, M_WOOD)
    for x, y in ((fx0, fy0), (fx1 - 4, fy0), (fx0, fy1 - 4), (fx1 - 4, fy1 - 4), (fx1 - 4, 76)):
        mb.box(x, x + 4, y, y + 4, fz, fz + 32, M_WOOD)
    register(finalize(mb.build("F1_Formwork", coll)), "F1", "Formwork", 12,
             explode=(40, 0, 300), step_offset=(0, 0, 70))
    print(f"[kit] house parts {time.time() - t0:.1f}s")


def build_base(coll):
    x0, x1, y0, y1 = -BASE_W / 2, BASE_W / 2, -BASE_D / 2, BASE_D / 2
    tiles = [(x0, 0, y0, 0), (0, x1, y0, 0), (x0, 0, 0, y1), (0, x1, 0, y1)]
    recess = (X0 - 0.3, X1 + 0.3, Y0 - 0.3, Y1 + 0.3, Z_G0, 1.0)
    for i, (a, b, c, d) in enumerate(tiles):
        mb = MB()
        mb.box(a, b, c, d, -BASE_T, 0, ch.M_BOARD)
        cut = [recess]
        # alignment: 2 dowel holes (5.4 mm, for 5 mm wooden dowels / filament) on inner edges
        for (hx, hy) in ((a + (b - a) / 2, 0), (0, c + (d - c) / 2)):
            if a - 0.1 <= hx <= b + 0.1 and c - 0.1 <= hy <= d + 0.1:
                if hy == 0:
                    cut.append((hx - 2.7, hx + 2.7, -4, 4, -BASE_T / 2 - 2.7, -BASE_T / 2 + 2.7))
                else:
                    cut.append((-4, 4, hy - 2.7, hy + 2.7, -BASE_T / 2 - 2.7, -BASE_T / 2 + 2.7))
        ob = finalize(mb.build(f"B{i + 1}_Base", coll), cut)
        sx, sy = (1 if a >= 0 else -1), (1 if c >= 0 else -1)
        register(ob, f"B{i + 1}", "Base tile", 1, explode=(sx * 30, sy * 30, -60),
                 step_offset=(sx * 40, sy * 40, 0))


def build_props(coll):
    import props_hd                        # high-poly props (X1–X7)
    t = time.time()
    for wp in props_hd.build_wheelbarrow_kit(coll):     # X1 as a 5-part kit
        finalize(wp["obj"])
        props_hd.smooth(wp["obj"])
        register(wp["obj"], wp["code"], wp["name"], 13, explode=wp["explode"],
                 print_rot=wp["print_rot"], support=wp["support"])
        print(f"[kit] {wp['obj'].name}: {len(wp['obj'].data.polygons)} faces")
    print(f"[kit] wheelbarrow kit {time.time() - t:.1f}s")
    for fn, code, sup in props_hd.BUILDERS:
        t = time.time()
        ob = fn(coll)
        ob.name = f"{code}_{ob.name}"
        finalize(ob)
        rot = tuple(math.radians(v) for v in props_hd.PRINT_ROT.get(code, (0, 0, 0)))
        register(ob, code, ob.name.split("_", 1)[1], 13, explode=(0, -40, -60), support=sup, print_rot=rot)
        if code in props_hd.SMOOTH:
            props_hd.smooth(ob)
        print(f"[kit] {ob.name}: {len(ob.data.polygons)} faces, {time.time() - t:.1f}s")


# ---------------------------------------------------------------------------
# printing: orientation, plate packing, STL + 3MF
# ---------------------------------------------------------------------------
def print_mesh(part):
    """mesh verts/faces in print orientation, centred (for the 3MF writer)"""
    ob = part["obj"]
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    me = eo.to_mesh()
    rx, ry, rz = part["print_rot"]
    rot = Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X')
    if part["group"] == 13:    # props: print rotation is given in the prop's own (local) frame
        m = rot @ Matrix.Diagonal(Vector((*ob.scale, 1.0)))
    else:
        m = rot @ Matrix.Translation(-part["home"]) @ ob.matrix_world
    me.calc_loop_triangles()
    verts = [tuple(m @ v.co) for v in me.vertices]
    faces = [tuple(t.vertices) for t in me.loop_triangles]
    eo.to_mesh_clear()
    mn = [min(p[i] for p in verts) for i in range(3)]
    mx = [max(p[i] for p in verts) for i in range(3)]
    c = [(mn[i] + mx[i]) / 2 for i in range(3)]
    verts = [(p[0] - c[0], p[1] - c[1], p[2] - c[2]) for p in verts]
    return verts, faces, [mx[i] - mn[i] for i in range(3)]


def pack(items, bed=mo.BED, gap=4.0, margin=1.0):
    """simple shelf packing -> list of plates, each a list of (item, x, y)"""
    items = sorted(items, key=lambda it: (-it["size"][1], -it["size"][0]))
    plates = []
    for it in items:
        sx, sy = it["size"][0], it["size"][1]
        placed = False
        for pl in plates:
            for row in pl["rows"]:
                if row["h"] >= sy and row["x"] + sx <= bed - margin:
                    pl["items"].append((it, row["x"] + sx / 2, row["y"] + sy / 2))
                    row["x"] += sx + gap
                    placed = True
                    break
            if placed:
                break
            if pl["y"] + sy <= bed - margin:
                row = dict(y=pl["y"], h=sy, x=margin)
                pl["rows"].append(row)
                pl["y"] += sy + gap
                pl["items"].append((it, row["x"] + sx / 2, row["y"] + sy / 2))
                row["x"] += sx + gap
                placed = True
                break
        if not placed:
            pl = dict(rows=[dict(y=margin, h=sy, x=margin + sx + gap)], y=margin + sy + gap,
                      items=[(it, margin + sx / 2, margin + sy / 2)])
            plates.append(pl)
    return [pl["items"] for pl in plates]


def export_print_files(out_dir):
    stl_dir = os.path.join(out_dir, "stl")
    os.makedirs(stl_dir, exist_ok=True)
    for p in PARTS:
        ch.write_stl(p["obj"], os.path.join(stl_dir, f"{p['obj'].name}.stl"))

    # print groups -> colour / plate sets
    groups = [("رمادي - أرضية", ["G0"]), ("رمادي - السقف الأول", ["S1"]),
              ("رمادي - السطح والدرج", ["S2", "ST"]),
              ("رمادي - أعمدة وأعتاب", [p["code"] for p in PARTS if p["group"] in (3, 8, 5)]),
              ("أحمر - جدران", [p["code"] for p in PARTS if p["group"] in (4, 9, 11)]),
              ("خشبي - القالب", ["F1"]),
              ("المعدات", [p["code"] for p in PARTS if p["group"] == 13]),
              ("القاعدة", [p["code"] for p in PARTS if p["group"] == 1])]
    by_code = {p["code"]: p for p in PARTS}
    objects, names = [], []
    for gname, codes in groups:
        items = []
        for code in codes:
            p = by_code[code]
            v, f, size = print_mesh(p)
            if p["code"] == "X6":           # scattered bricks -> one object per brick group
                for k, (pv, pf) in enumerate(mo.split_parts(v, f)):
                    pv, psize = mo.transform(pv, 0, 0, 1.0)
                    items.append(dict(name=f"X6.{k + 1} Brick", verts=pv, faces=pf, size=psize,
                                      support=False))
                continue
            items.append(dict(name=f"{p['code']} {p['name']}", verts=v, faces=f, size=size,
                              support=p["support"]))
        plates = pack(items)
        for k, plate in enumerate(plates):
            pi = len(names)
            names.append(gname if len(plates) == 1 else f"{gname} {k + 1}")
            for it, x, y in plate:
                objects.append(dict(it, plate=pi, pos=(x, y)))
    mo.check_layout(objects)
    path = os.path.join(out_dir, "construction_house_kit_K1.3mf")
    mo.write_3mf(objects, path, names)
    print(f"[kit] 3MF: {len(objects)} objects on {len(names)} plates -> {path}")
    for i, n in enumerate(names):
        print(f"   plate {i + 1}: {n}: " + ", ".join(o["name"].split()[0] for o in objects if o["plate"] == i))
    return names, objects


# ---------------------------------------------------------------------------
# instruction images
# ---------------------------------------------------------------------------
VIEW_DIR = Vector((-0.62, 0.82, -0.62)).normalized()     # camera looks along this


def setup_scene_for_render():
    sc = bpy.context.scene
    cam = bpy.data.objects.get("Camera")
    if cam is None:
        cd = bpy.data.cameras.new("Camera")
        cam = bpy.data.objects.new("Camera", cd)
        sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = 1, 20000
    cam.rotation_euler = VIEW_DIR.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    if not bpy.data.objects.get("Sun"):
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", 'SUN'))
        sun.data.energy = 3.2
        sun.data.angle = math.radians(10)
        sun.rotation_euler = (math.radians(45), math.radians(12), math.radians(-30))
        sc.collection.objects.link(sun)
    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    sc.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.86, 0.86, 0.84, 1)
    bg.inputs[1].default_value = 0.9
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'Standard'
    return cam


def bbox_points(objs):
    pts = []
    for ob in objs:
        pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return pts


def fit_camera(cam, pts, res, pad=1.12):
    rot = cam.rotation_euler.to_matrix()
    right, up, back = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, 1))
    xs = [p.dot(right) for p in pts]
    ys = [p.dot(up) for p in pts]
    zs = [p.dot(back) for p in pts]
    w, h = (max(xs) - min(xs)) * pad, (max(ys) - min(ys)) * pad
    if res[0] >= res[1]:
        cam.data.ortho_scale = max(w, h * res[0] / res[1])
    else:
        cam.data.ortho_scale = max(h, w * res[1] / res[0])
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    cam.location = right * cx + up * cy + back * (max(zs) + 800)


def render_png(path, res, cam, labels=(), arrows=(), title=None, legend=None):
    from PIL import Image, ImageDraw, ImageFont
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

    def to_px(p):
        v = world_to_camera_view(sc, cam, Vector(p))
        return v.x * res[0], (1 - v.y) * res[1]

    img = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(img)
    fdir = "/usr/share/fonts/truetype/dejavu/"
    try:
        f_lab = ImageFont.truetype(fdir + "DejaVuSans-Bold.ttf", 19)
        f_title = ImageFont.truetype(fdir + "DejaVuSans-Bold.ttf", 34)
        f_leg = ImageFont.truetype(fdir + "DejaVuSans.ttf", 21)
    except OSError:
        f_lab = f_title = f_leg = ImageFont.load_default()
    for a, b in arrows:
        (x0, y0), (x1, y1) = to_px(a), to_px(b)
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 30:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        x0, y0, x1, y1 = x0 + ux * 12, y0 + uy * 12, x1 - ux * 10, y1 - uy * 10
        d.line((x0, y0, x1, y1), fill=(235, 120, 20), width=4)
        hx, hy = x1 - ux * 16, y1 - uy * 16
        d.polygon([(x1, y1), (hx - uy * 8, hy + ux * 8), (hx + uy * 8, hy - ux * 8)], fill=(235, 120, 20))
    cxm, cym = res[0] / 2, res[1] / 2
    for text, p, color in labels:
        x, y = to_px(p)
        dx, dy = x - cxm, y - cym
        L = math.hypot(dx, dy) or 1
        lx, ly = x + dx / L * 46, y + dy / L * 46
        d.line((x, y, lx, ly), fill=(40, 40, 40), width=2)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(40, 40, 40))
        tw = d.textlength(text, font=f_lab)
        r = max(19, tw / 2 + 9)
        d.rounded_rectangle((lx - r, ly - 17, lx + r, ly + 17), radius=17, fill=color, outline=(30, 30, 30), width=2)
        d.text((lx - tw / 2, ly - 12), text, font=f_lab, fill=(255, 255, 255))
    if title:
        d.rounded_rectangle((24, 20, 34 + d.textlength(title, font=f_title) + 20, 76), radius=14,
                            fill=(38, 54, 120))
        d.text((44, 28), title, font=f_title, fill=(255, 255, 255))
    if legend:
        y = 96
        for line in legend:
            d.text((40, y), line, font=f_leg, fill=(30, 30, 30))
            y += 29
    img.save(path)


LABEL_COLORS = {1: (120, 85, 50), 2: (90, 90, 95), 3: (90, 90, 95), 4: (170, 50, 35), 5: (90, 90, 95),
                6: (90, 90, 95), 7: (90, 90, 95), 8: (90, 90, 95), 9: (170, 50, 35), 10: (90, 90, 95),
                11: (170, 50, 35), 12: (150, 105, 50), 13: (50, 110, 60)}


def centre(ob):
    pts = bbox_points([ob])
    return sum(pts, Vector()) / 8


def make_instructions(out_dir):
    inst = os.path.join(out_dir, "instructions")
    os.makedirs(inst, exist_ok=True)
    cam = setup_scene_for_render()
    allp = PARTS

    def show(parts_visible):
        vis = {id(p["obj"]) for p in parts_visible}
        for p in allp:
            p["obj"].hide_render = id(p["obj"]) not in vis

    def reset():
        for p in allp:
            p["obj"].location = p["home"]
        bpy.context.view_layer.update()

    # 1) exploded overview (numbered groups, like a parts diagram)
    house = [p for p in allp if p["group"] != 13]
    reset()
    for p in house:
        p["obj"].location = p["home"] + p["explode"]
    bpy.context.view_layer.update()
    show(house)
    res = (1400, 1900)
    fit_camera(cam, bbox_points([p["obj"] for p in house]), res, 1.06)
    rep = {1: "B1", 2: "G0", 3: "C07", 4: "W01", 5: "L06", 6: "S1", 7: "ST", 8: "C17",
           9: "W12", 10: "S2", 11: "P1", 12: "F1"}
    by_code = {p["code"]: p for p in house}
    labels = [(str(g), centre(by_code[c]["obj"]), LABEL_COLORS[g]) for g, c in rep.items()]
    legend = [f"{g}. {GROUPS[g]}" for g in sorted(GROUPS) if g != 13]
    render_png(os.path.join(inst, "00_exploded_view.png"), res, cam, labels, (),
               "Exploded view - parts", legend)
    print("[kit] rendered exploded view")

    # 2) assembly steps
    def codes(*groups):
        return [p for p in allp if p["group"] in groups]

    reset()
    lint_low = [p for p in codes(5) if centre(p["obj"]).z < Z_S1]
    lint_high = [p for p in codes(5) if centre(p["obj"]).z > Z_S1]

    steps = [
        ("Step 1: Base tiles + ground plate", codes(1, 2), []),
        ("Step 2: Ground floor columns (pegs into sockets)", codes(3), codes(1, 2)),
        ("Step 3: Walls slide down into column slots", codes(4), codes(1, 2, 3)),
        ("Step 4: Lintels into the notches", lint_low, codes(1, 2, 3, 4)),
        ("Step 5: Slab 1 on the column pegs + stairs", codes(6, 7),
         codes(1, 2, 3, 4) + lint_low),
        ("Step 6: First floor columns", codes(8),
         codes(1, 2, 3, 4, 6, 7) + lint_low),
        ("Step 7: First floor walls + lintels", codes(9) + lint_high, codes(1, 2, 3, 4, 6, 7, 8) + lint_low),
        ("Step 8: Roof slab, parapet, formwork", codes(10, 11, 12), codes(1, 2, 3, 4, 5, 6, 7, 8, 9)),
        ("Step 9: Site props", codes(13), codes(*range(1, 13))),
    ]
    res = (1600, 1200)
    for i, (title, new, old) in enumerate(steps, 1):
        reset()
        for p in new:
            p["obj"].location = p["home"] + p["step_offset"]
        bpy.context.view_layer.update()
        show(new + old)
        pts = bbox_points([p["obj"] for p in new + old])
        for p in new:
            pts += [v - p["step_offset"] for v in bbox_points([p["obj"]])]
        fit_camera(cam, pts, res, 1.1)
        labels = [(p["code"], centre(p["obj"]), LABEL_COLORS[p["group"]]) for p in new]
        arrows = [(centre(p["obj"]), centre(p["obj"]) - p["step_offset"]) for p in new
                  if p["group"] != 13]
        render_png(os.path.join(inst, f"{i:02d}_step.png"), res, cam, labels, arrows, title)
        print(f"[kit] rendered step {i}")

    # 3) joint detail: corner column C01 + front wall W01 + socket in G0
    reset()
    col = next(p for p in allp if p["code"] == "C01")
    wall = next(p for p in allp if p["code"] == "W01")      # front-left wall, slides into C01
    g0 = next(p for p in allp if p["code"] == "G0")
    up_c, up_w = 30.0, 55.0
    col["obj"].location = col["home"] + Vector((0, 0, up_c))
    wall["obj"].location = wall["home"] + Vector((0, 0, up_w))
    bpy.context.view_layer.update()
    show([col, wall, g0])
    cx, cy = XL, YF
    pts = [Vector((x, y, z)) for x in (cx - 18, cx + 62) for y in (cy - 14, cy + 20) for z in (Z_G0, 112)]
    res = (1400, 1200)
    fit_camera(cam, pts, res, 1.0)
    labels = [("C01 column", Vector((cx, cy - 6, Z_GF + up_c + 60)), LABEL_COLORS[3]),
              ("peg 8x8", Vector((cx, cy - 4, Z_GF + up_c - 1.5)), LABEL_COLORS[3]),
              ("socket", Vector((cx, cy, Z_GF - 1)), LABEL_COLORS[2]),
              ("slot", Vector((cx + 6, cy, Z_GF + up_c + 40)), LABEL_COLORS[3]),
              ("W01 tongue", Vector((cx + 6 + 0.2 - 1, cy - 2, Z_GF + up_w + 25)), LABEL_COLORS[4]),
              ("W01 wall", Vector((cx + 30, cy - 4, Z_GF + up_w + 40)), LABEL_COLORS[4])]
    render_png(os.path.join(inst, "10_joint_detail.png"), res, cam, labels,
               [(Vector((cx + 40, cy - 5, Z_GF + up_w + 20)), Vector((cx + 40, cy - 5, Z_GF + 20))),
                (Vector((cx - 9, cy - 6, Z_GF + up_c + 10)), Vector((cx - 9, cy - 6, Z_GF + 10)))],
               "Joint detail: peg + socket, tongue + slot")
    print("[kit] rendered joint detail")

    # 4) close-ups of the high-poly props
    from PIL import Image
    cam.data.type, cam.data.lens = 'PERSP', 85
    tiles = []
    shots = [("X1-2", (1, -1.3, 0.8)), ("X2", (1, -1.2, 0.9)), ("X3", (0.8, -1.2, 1.0)), ("X5", (0.9, -1.2, 0.7)),
             ("X4", (1, -1.4, 0.5)), ("X6", (0.4, -1.2, 0.9)), ("X7", (0.8, -1.2, 0.8))]
    by_code = {p["code"]: p for p in allp}
    for code, d in shots:
        reset()
        group = [p for p in allp if p["code"].startswith("X1-")] if code == "X1-2" else [by_code[code]]
        show(group + [p for p in allp if p["group"] == 1])
        ob = by_code[code]["obj"]
        pts = bbox_points([p["obj"] for p in group])
        if code == "X6":                              # just the brick stack
            pts = [Vector((x, y, z)) for x in (146, 174) for y in (-134, -106) for z in (0, 20)]
        if code == "X4":
            pts = [Vector((x, y, z)) for x in (44, 66) for y in (-66, -50) for z in (0, 78)]
        c = sum(pts, Vector()) / len(pts)
        size = max((p - c).length for p in pts)
        dv = Vector(d).normalized()
        cam.location = c + dv * size * 4.4
        cam.rotation_euler = (-dv).to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(inst, f"_cu_{code}.png")
        render_png(path, (800, 600), cam, (), (), "X1" if code == "X1-2" else code)
        tiles.append(path)
    sheet = Image.new("RGB", (1600, 2400), (230, 230, 228))
    for i, pth in enumerate(tiles):
        sheet.paste(Image.open(pth).convert("RGB"), ((i % 2) * 800, (i // 2) * 600))
        os.remove(pth)
    sheet.save(os.path.join(inst, "12_props_closeups.png"))
    cam.data.type = 'ORTHO'
    print("[kit] rendered props close-ups")

    # 5) wheelbarrow kit: exploded with numbered parts
    reset()
    wb = [p for p in allp if p["code"].startswith("X1-")]
    for p in wb:
        p["obj"].location = p["home"] + p["obj"].rotation_euler.to_matrix() @ p["explode"]
    bpy.context.view_layer.update()
    show(wb)
    pts = bbox_points([p["obj"] for p in wb])
    for p in wb:
        pts += [v - p["obj"].rotation_euler.to_matrix() @ p["explode"] for v in bbox_points([p["obj"]])]
    res = (1600, 1200)
    fit_camera(cam, pts, res, 1.12)
    names = {"X1-1": "X1-1 tray", "X1-2": "X1-2 frame", "X1-3": "X1-3 wheel A",
             "X1-4": "X1-4 wheel B", "X1-5": "X1-5 axle"}
    labels = [(names[p["code"]], centre(p["obj"]), (50, 110, 60)) for p in wb]
    arrows = [(centre(p["obj"]), centre(p["obj"]) - p["obj"].rotation_euler.to_matrix() @ p["explode"])
              for p in wb if p["explode"].length > 0]
    render_png(os.path.join(inst, "13_wheelbarrow_kit.png"), res, cam, labels, arrows,
               "Wheelbarrow kit (X1): 5 parts", [
                   "1. Glue wheel halves X1-3 + X1-4",
                   "2. Put the wheel between the fork plates",
                   "3. Push axle X1-5 through plate-wheel-plate",
                   "4. Seat tray X1-1 on the frame grooves (glue)"])
    print("[kit] rendered wheelbarrow kit")

    # 5) final assembled view
    reset()
    show(allp)
    res = (1600, 1200)
    fit_camera(cam, bbox_points([p["obj"] for p in allp]), res, 1.04)
    render_png(os.path.join(inst, "11_assembled.png"), res, cam, (), (), "Assembled")
    reset()
    for p in allp:
        p["obj"].hide_render = False


# ---------------------------------------------------------------------------
def main(out_dir=None, render=True):
    t0 = time.time()
    import props_hd  # noqa: F401  (registers the extra Paint material)
    ch.reset_scene()
    ch.make_materials()
    PARTS.clear()
    c_base = ch.new_collection("00_Base")
    c_house = ch.new_collection("01_House_Kit")
    c_props = ch.new_collection("02_Props")
    build_base(c_base)
    build_house(c_house)
    build_props(c_props)
    print(f"[kit] {len(PARTS)} parts built in {time.time() - t0:.1f}s")
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        export_print_files(out_dir)
        if render:
            make_instructions(out_dir)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(out_dir, "construction_house_kit.blend")))
    print(f"[kit] done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    main(out, "--no-render" not in argv)
