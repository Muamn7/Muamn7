"""
Madinat al-Salam - the Abbasid Round City of Baghdad (al-Mansur, 762-766 CE)
=============================================================================
Professional architectural scale model, built 100 % procedurally with Blender Python.

Layout (from the centre outwards, matching the reference model):
  * Central court (rahba) with the Golden-Gate palace (gold dome) and the Grand Mosque
    (blue dome + two minarets), side buildings and palm-lined axes
  * Court wall with four small gatehouses
  * Green ring of two tree rows with a garden path
  * Low ring wall, inner residential ring, concentric ring road, outer residential ring
    - every ring split into sectors by radial streets, filled with courtyard houses
  * Four gate avenues (arcaded) on the cardinal axes
  * Intervallum street, battered main wall with 112 half-round towers and four gate complexes
  * Fasil (outer low wall), moat with causeways, ring of trees, dirt roads
  * Tigris river along the west / south-west of the board, palm groves, dock, boat
  * Display board, studio floor, sun + sky lighting, presentation cameras

Usage
-----
  Blender GUI : open in the Text Editor and press "Run Script" (builds the scene).
  Blender CLI : blender -b -P build_round_city.py -- --render --out ./renders
  bpy module  : python build_round_city.py --render --out ./renders

Options (after "--" when run through Blender):
  --out DIR        output folder for renders and the .blend file (default: next to this script)
  --render         render all presentation cameras
  --preview        fast low-resolution / low-sample renders
  --cams a,b       only render the listed cameras (e.g. Cam_Hero,Cam_Top)
  --no-save        do not save the .blend file

Scale: 1 Blender unit ~= 11 m.  Main wall outer diameter = 200 u (~2.2 km, as recorded).
"""

import bpy
import bmesh
import math
import os
import random
import sys
import time

import numpy as np
from mathutils import Vector, noise

TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
random.seed(762)  # founding year of the city

# --------------------------------------------------------------------------- layout
G = 0.6               # city ground level (top of the raised city platform)
S = 170.0             # half size of the display board
RES = 1.0             # terrain grid resolution

R_COURT = 34.0        # inner face of the court wall
R_COURT_OUT = 35.4    # outer face of the court wall
R_GREEN_OUT = 48.5    # outer edge of the green ring
R_LOWWALL = (48.5, 49.2)
R_IN_BAND = (49.9, 70.4)    # inner residential ring
R_RINGROAD = (71.0, 74.0)
R_OUT_BAND = (74.6, 93.7)   # outer residential ring
R_LANE = (94.2, 97.0)       # intervallum street behind the main wall
R_WALL = (97.0, 100.2)      # main wall (base)
R_PLINTH = 101.4
R_FASIL_WALL = (103.6, 104.3)
R_PLATFORM = 104.8
R_MOAT = (104.8, 108.4)
R_KERB = 109.6
R_RING_ROAD = 125.0

AXES = {"East_Gate_Khurasan": 0.0,
        "North_Gate_Sham": HALF_PI,
        "West_Gate_Kufa": math.pi,
        "South_Gate_Basra": 1.5 * math.pi}

AV_HW = 5.3    # half width kept free for a gate avenue (paving + arcades)
ST_HW = 1.0    # half width of a radial street

MAT = {}       # material registry, filled by make_materials()
# 3D-print mode: every part is a closed solid, no zero-thickness details,
# thin poles get a minimum radius (in Blender units).  Set by export_print_stl.py
PRINT = {"on": False, "min_r": 0.0, "split_r": None}   # split_r: radius of the centre-piece cut


def pr(r):
    """Radius clamped to the minimum printable radius when in print mode."""
    return max(r, PRINT["min_r"]) if PRINT["on"] else r


# --------------------------------------------------------------------------- helpers
def smoothstep(e0, e1, x):
    t = (x - e0) / (e1 - e0)
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3.0 - 2.0 * t)


def np_smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def polar(r, a):
    return (r * math.cos(a), r * math.sin(a))


def xf(cx, cy, rot):
    c, s = math.cos(rot), math.sin(rot)
    return lambda x, y: (cx + x * c - y * s, cy + x * s + y * c)


class MB:
    """Mesh builder: accumulates geometry with per-face material and a per-part tint value."""

    def __init__(self, name):
        self.name = name
        self.v, self.f, self.mi, self.tint, self.prmin = [], [], [], [], []
        self.mats = {}

    def mat_index(self, key):
        if key not in self.mats:
            self.mats[key] = len(self.mats)
        return self.mats[key]

    def add(self, verts, faces, mat, tint=None):
        o = len(self.v)
        self.v.extend(verts)
        if tint is None:
            tint = random.random()
        mats = [mat] * len(faces) if isinstance(mat, str) else mat
        rmin = min(math.hypot(p[0], p[1]) for p in verts)     # innermost point of this part
        for f, m in zip(faces, mats):
            self.f.append(tuple(i + o for i in f))
            self.mi.append(self.mat_index(m))
            self.tint.append(tint)
            self.prmin.append(rmin)

    def build(self, coll, smooth=False):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for key, _ in sorted(self.mats.items(), key=lambda kv: kv[1]):
            me.materials.append(MAT[key])
        me.polygons.foreach_set("material_index", self.mi)
        att = me.attributes.new("tint", "FLOAT", "FACE")
        att.data.foreach_set("value", self.tint)
        att = me.attributes.new("part_rmin", "FLOAT", "FACE")
        att.data.foreach_set("value", self.prmin)
        if smooth:
            me.shade_smooth()
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        coll.objects.link(ob)
        return ob


# --------------------------------------------------------------------------- primitives
def prism(mb, pts, z0, z1, mat, topmat=None, top=True, bottom=False, tint=None):
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    m = [mat] * n
    if top:
        f.append(tuple(range(n, 2 * n)))
        m.append(topmat or mat)
    if bottom or PRINT["on"]:
        f.append(tuple(reversed(range(n))))
        m.append(mat)
    mb.add(v, f, m, tint)


def box(mb, cx, cy, z0, sx, sy, h, rot=0.0, mat="brick", topmat=None, tint=None, bottom=False):
    T = xf(cx, cy, rot)
    pts = [T(-sx / 2, -sy / 2), T(sx / 2, -sy / 2), T(sx / 2, sy / 2), T(-sx / 2, sy / 2)]
    prism(mb, pts, z0, z0 + h, mat, topmat=topmat, tint=tint, bottom=bottom)


def cyl(mb, cx, cy, z0, h, r, seg=12, mat="brick", r_top=None, topmat=None, tint=None, top=True):
    rt = r if r_top is None else r_top
    v = [(cx + r * math.cos(TAU * i / seg), cy + r * math.sin(TAU * i / seg), z0) for i in range(seg)]
    v += [(cx + rt * math.cos(TAU * i / seg), cy + rt * math.sin(TAU * i / seg), z0 + h) for i in range(seg)]
    f = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    m = [mat] * seg
    if top or PRINT["on"]:
        f.append(tuple(range(seg, 2 * seg)))
        m.append(topmat or mat)
    if PRINT["on"]:
        f.append(tuple(reversed(range(seg))))
        m.append(mat)
    mb.add(v, f, m, tint)


def cone(mb, cx, cy, z0, h, r, seg=12, mat="brick", tint=None):
    v = [(cx + r * math.cos(TAU * i / seg), cy + r * math.sin(TAU * i / seg), z0) for i in range(seg)]
    v.append((cx, cy, z0 + h))
    f = [(i, (i + 1) % seg, seg) for i in range(seg)]
    if PRINT["on"]:
        f.append(tuple(reversed(range(seg))))
    mb.add(v, f, mat, tint)


def dome(mb, cx, cy, z0, r, hscale=1.0, point=0.0, seg=32, rings=12, mat="gold", tint=None):
    """Hemispherical / slightly pointed (ogee) dome."""
    v = []
    for j in range(rings):
        phi = HALF_PI * j / rings
        rr = r * math.cos(phi)
        z = z0 + r * hscale * math.sin(phi) + point * r * math.sin(phi) ** 8
        for i in range(seg):
            a = TAU * i / seg
            v.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    v.append((cx, cy, z0 + r * (hscale + point)))
    apex = len(v) - 1
    f = []
    for j in range(rings - 1):
        for i in range(seg):
            i1 = (i + 1) % seg
            f.append((j * seg + i, j * seg + i1, (j + 1) * seg + i1, (j + 1) * seg + i))
    base = (rings - 1) * seg
    for i in range(seg):
        f.append((base + i, base + (i + 1) % seg, apex))
    if PRINT["on"]:
        f.append(tuple(reversed(range(seg))))
    mb.add(v, f, mat, tint)


def ring(mb, r0, r1, z0, z1, a0=0.0, a1=TAU, mat="brick", topmat=None, r0t=None, r1t=None,
         seg_len=0.8, caps=True, bottom=False, inner=True, tint=None):
    """Annulus (or annular sector) solid, optional battered faces via r0t / r1t."""
    full = (a1 - a0) >= TAU - 1e-6
    if PRINT["on"]:
        bottom, inner = True, inner or r0 > 0.01
    r0t = r0 if r0t is None else r0t
    r1t = r1 if r1t is None else r1t
    n = max(3, int(math.ceil((a1 - a0) * max(r1, r1t) / seg_len)))
    count = n if full else n + 1
    v = []
    for i in range(count):
        a = a0 + (a1 - a0) * i / n
        c, s = math.cos(a), math.sin(a)
        v += [(r0 * c, r0 * s, z0), (r1 * c, r1 * s, z0), (r1t * c, r1t * s, z1), (r0t * c, r0t * s, z1)]
    f, m = [], []
    tm = topmat or mat
    for i in range(n):
        j = (i + 1) % count if full else i + 1
        IB, OB, OT, IT = 4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3
        jIB, jOB, jOT, jIT = 4 * j, 4 * j + 1, 4 * j + 2, 4 * j + 3
        f.append((OB, jOB, jOT, OT)); m.append(mat)
        f.append((IT, OT, jOT, jIT)); m.append(tm)
        if inner:
            f.append((jIB, IB, IT, jIT)); m.append(mat)
        if bottom:
            f.append((IB, jIB, jOB, OB)); m.append(mat)
    if not full and caps:
        f.append((1, 2, 3, 0)); m.append(mat)
        e = 4 * n
        f.append((e, e + 3, e + 2, e + 1)); m.append(mat)
    mb.add(v, f, m, tint)


def disc(mb, r, z0, z1, mat, topmat=None, seg_len=0.8, tint=None):
    n = max(8, int(TAU * r / seg_len))
    v = [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z0) for i in range(n)]
    v += [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z1) for i in range(n)]
    v.append((0.0, 0.0, z1))
    c = 2 * n
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    m = [mat] * n
    for i in range(n):
        f.append((n + i, n + (i + 1) % n, c))
        m.append(topmat or mat)
    if PRINT["on"]:
        f.append(tuple(reversed(range(n))))
        m.append(mat)
    mb.add(v, f, m, tint)


def arc_intervals(gaps, rm):
    """Angular intervals of a full ring with gaps.  gaps = [(angle, half_width_linear)]."""
    ex = sorted(((a % TAU) - h / rm, (a % TAU) + h / rm) for a, h in gaps)
    out = []
    for i in range(len(ex)):
        s = ex[i][1]
        e = ex[i + 1][0] if i + 1 < len(ex) else ex[0][0] + TAU
        if e - s > 1e-4:
            out.append((s, e))
    return out


def ring_gapped(mb, r0, r1, z0, z1, gaps, **kw):
    for a0, a1 in arc_intervals(gaps, 0.5 * (r0 + r1)):
        ring(mb, r0, r1, z0, z1, a0, a1, **kw)


def ring_merlons(mb, r, z, intervals, w=0.75, d=0.55, h=0.85, spacing=1.5, mat="brick"):
    for a0, a1 in intervals:
        n = max(1, int((a1 - a0) * r / spacing))
        for k in range(n):
            a = a0 + (k + 0.5) * (a1 - a0) / n
            x, y = polar(r, a)
            box(mb, x, y, z, w, d, h, a + HALF_PI, mat, tint=0.5)


def rect_merlons(mb, cx, cy, z, sx, sy, rot, size=0.6, mat="brick"):
    T = xf(cx, cy, rot)
    sp = size * 2.0
    pts = []
    nx = max(2, int(round(sx / sp)) + 1)
    ny = max(2, int(round(sy / sp)) + 1)
    for i in range(nx):
        x = -sx / 2 + size / 2 + (sx - size) * i / (nx - 1)
        pts += [(x, -sy / 2 + size / 2), (x, sy / 2 - size / 2)]
    for j in range(1, ny - 1):
        y = -sy / 2 + size / 2 + (sy - size) * j / (ny - 1)
        pts += [(-sx / 2 + size / 2, y), (sx / 2 - size / 2, y)]
    for x, y in pts:
        wx, wy = T(x, y)
        box(mb, wx, wy, z, size, size, size * 1.25, rot, mat, tint=0.5)


def arch_panel(mb, cx, cy, phi, w, z0, zs, off=0.03, seg=8, mat="void"):
    """Flat arched opening (dark) on a facade facing direction phi."""
    if PRINT["on"]:
        return
    n = (math.cos(phi), math.sin(phi))
    t = (-math.sin(phi), math.cos(phi))
    prof = [(-w / 2, z0), (w / 2, z0), (w / 2, zs)]
    prof += [(w / 2 * math.cos(a), zs + w / 2 * math.sin(a)) for a in np.linspace(0, math.pi, seg + 1)[1:-1]]
    prof += [(-w / 2, zs)]
    v = [(cx + n[0] * off + t[0] * u, cy + n[1] * off + t[1] * u, z) for u, z in prof]
    mb.add(v, [tuple(range(len(v)))], mat, 0.5)


def arch_spandrel(mb, theta, r_in, r_out, hw, zs, zl, seg=12, mat="brick"):
    """Solid infill between a semicircular arch and the lintel, extruded radially."""
    prof = [(-hw, zl), (-hw, zs)]
    prof += [(hw * math.cos(a), zs + hw * math.sin(a)) for a in np.linspace(math.pi, 0, seg + 1)[1:-1]]
    prof += [(hw, zs), (hw, zl)]
    c, s = math.cos(theta), math.sin(theta)

    def P(u, z, r):
        return (r * c - u * s, r * s + u * c, z)

    n = len(prof)
    v = [P(u, z, r_out) for u, z in prof] + [P(u, z, r_in) for u, z in prof]
    f = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    f += [(n + i, n + (i + 1) % n, (i + 1) % n, i) for i in range(n)]
    mb.add(v, f, mat, 0.5)


# icosphere templates for organic shapes
ICO = {}


def ico_template(sub):
    if sub not in ICO:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        ICO[sub] = ([tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    return ICO[sub]


def blob(mb, x, y, z, rx, ry, rz, mat, tint=None, rough=0.28, sub=2):
    tv, tf = ico_template(sub)
    sd = random.random() * 100.0
    v = []
    for a, b, c in tv:
        d = 1.0 + rough * noise.noise(Vector((a * 1.7 + sd, b * 1.7, c * 1.7)))
        v.append((x + a * rx * d, y + b * ry * d, z + c * rz * d))
    mb.add(v, tf, mat, tint)


# --------------------------------------------------------------------------- materials
def _nodes(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs[0])
    return nt, bsdf


def sock(sockets, ident):
    for s in sockets:
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def make_mat(key, c1, c2, rough=0.9, metal=0.0, nscale=0.12, bump=0.12, bump_scale=6.0,
             tint_w=0.35, spec=0.35, coat=0.0, wet=None):
    m = bpy.data.materials.new(key)
    nt, bsdf = _nodes(m)
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = nscale
    nz.inputs["Detail"].default_value = 6.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_name = "tint"
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    L.new(nz.outputs["Fac"], mul.inputs[0]); mul.inputs[1].default_value = 1.0 - tint_w
    mad = N.new("ShaderNodeMath"); mad.operation = "MULTIPLY_ADD"
    L.new(attr.outputs["Fac"], mad.inputs[0]); mad.inputs[1].default_value = tint_w
    L.new(mul.outputs[0], mad.inputs[2])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[0].color = (*c1, 1.0)
    ramp.color_ramp.elements[1].color = (*c2, 1.0)
    L.new(mad.outputs[0], ramp.inputs["Fac"])
    col_out = ramp.outputs["Color"]
    if wet is not None:  # darker, wet sand close to the water line (by height)
        geo = N.new("ShaderNodeNewGeometry")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Position"], sep.inputs[0])
        mr = N.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = wet[0]
        mr.inputs["From Max"].default_value = wet[1]
        L.new(sep.outputs["Z"], mr.inputs["Value"])
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
        L.new(mr.outputs["Result"], sock(mix.inputs, "Factor_Float"))
        L.new(col_out, sock(mix.inputs, "A_Color"))
        sock(mix.inputs, "B_Color").default_value = (*wet[2], 1.0)
        col_out = sock(mix.outputs, "Result_Color")
    L.new(col_out, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
    if bump:
        nz2 = N.new("ShaderNodeTexNoise")
        nz2.inputs["Scale"].default_value = bump_scale
        nz2.inputs["Detail"].default_value = 4.0
        L.new(tc.outputs["Object"], nz2.inputs["Vector"])
        bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.05
        L.new(nz2.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    MAT[key] = m
    return m


def make_materials():
    make_mat("brick", (0.44, 0.27, 0.14), (0.60, 0.40, 0.23), rough=0.92, nscale=0.35, bump=0.15, bump_scale=9)
    make_mat("roof", (0.58, 0.40, 0.24), (0.70, 0.52, 0.33), rough=0.95, nscale=0.3, bump=0.1, bump_scale=8)
    make_mat("court", (0.30, 0.19, 0.10), (0.40, 0.27, 0.16), rough=0.95, bump=0.0)
    make_mat("earth", (0.55, 0.40, 0.25), (0.64, 0.49, 0.32), rough=0.97, nscale=0.08, bump=0.12, bump_scale=3)
    make_mat("street", (0.62, 0.48, 0.32), (0.70, 0.56, 0.39), rough=0.97, nscale=0.1, bump=0.08, bump_scale=4)
    make_mat("pave", (0.64, 0.50, 0.34), (0.74, 0.60, 0.43), rough=0.85, nscale=0.4, bump=0.1, bump_scale=12)
    make_mat("garden", (0.22, 0.24, 0.10), (0.34, 0.31, 0.15), rough=0.97, nscale=0.5, bump=0.2, bump_scale=10)
    make_mat("sand", (0.52, 0.38, 0.23), (0.66, 0.51, 0.33), rough=0.97, nscale=0.025, bump=0.25,
             bump_scale=1.2, tint_w=0.0, wet=(-0.3, -1.1, (0.36, 0.28, 0.19)))
    make_mat("water", (0.10, 0.30, 0.38), (0.16, 0.40, 0.48), rough=0.06, nscale=0.05, bump=0.25,
             bump_scale=0.35, tint_w=0.0, spec=0.6, coat=0.6)
    make_mat("gold", (0.85, 0.55, 0.18), (1.0, 0.72, 0.30), rough=0.22, metal=1.0, nscale=1.5, bump=0.0, tint_w=0.0)
    make_mat("blue", (0.03, 0.18, 0.48), (0.07, 0.30, 0.65), rough=0.25, nscale=2.0, bump=0.05, bump_scale=20,
             tint_w=0.0, spec=0.6, coat=0.4)
    make_mat("void", (0.035, 0.025, 0.018), (0.05, 0.035, 0.025), rough=1.0, bump=0.0, tint_w=0.0, spec=0.0)
    make_mat("trunk", (0.20, 0.14, 0.08), (0.30, 0.22, 0.13), rough=0.95, bump=0.0)
    make_mat("leaf1", (0.07, 0.15, 0.04), (0.13, 0.22, 0.06), rough=0.85, nscale=1.2, bump=0.3, bump_scale=14)
    make_mat("leaf2", (0.11, 0.19, 0.05), (0.19, 0.27, 0.08), rough=0.85, nscale=1.2, bump=0.3, bump_scale=14)
    make_mat("leaf3", (0.15, 0.20, 0.07), (0.25, 0.29, 0.12), rough=0.85, nscale=1.2, bump=0.3, bump_scale=14)
    make_mat("palm", (0.09, 0.19, 0.05), (0.17, 0.28, 0.08), rough=0.8, nscale=1.0, bump=0.0)
    make_mat("board", (0.018, 0.017, 0.016), (0.03, 0.028, 0.026), rough=0.35, bump=0.0, tint_w=0.0, spec=0.5)
    make_mat("floor", (0.13, 0.13, 0.13), (0.155, 0.155, 0.15), rough=0.6, nscale=0.05, bump=0.0,
             tint_w=0.0)
    make_mat("wood", (0.28, 0.17, 0.09), (0.40, 0.26, 0.14), rough=0.8, bump=0.0)


# --------------------------------------------------------------------------- terrain & river
def catmull(ctrl, step=1.0):
    P = [np.array(ctrl[0], float)] + [np.array(c, float) for c in ctrl] + [np.array(ctrl[-1], float)]
    pts = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / step))
        for k in range(n):
            t = k / n
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    pts.append(P[-2])
    return np.array(pts)


RIVER_CTRL = [(-150, 190), (-152, 140), (-147, 90), (-146, 40), (-149, -10), (-143, -60),
              (-125, -105), (-95, -138), (-60, -160), (-26, -192)]

ROADS = {  # dirt roads leaving the gates (polyline control points, width)
    "south": ([(0, -R_KERB), (0, -128), (6, -146), (22, -176)], 4.0),
    "east": ([(R_KERB, 0), (140, 2), (176, 6)], 4.0),
    "north": ([(0, R_KERB), (-2, 140), (-8, 176)], 4.0),
    "west": ([(-R_KERB, 0), (-136.5, 0)], 4.0),
}


def nearest(points, poly, chunk=4000):
    d = np.empty(len(points))
    idx = np.empty(len(points), dtype=int)
    for s in range(0, len(points), chunk):
        p = points[s:s + chunk]
        d2 = ((p[:, None, :] - poly[None, :, :]) ** 2).sum(-1)
        idx[s:s + chunk] = d2.argmin(1)
        d[s:s + chunk] = np.sqrt(d2.min(1))
    return d, idx


class Terrain:
    def __init__(self):
        self.river = catmull(RIVER_CTRL, 0.5)
        seglen = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.river, axis=0), axis=1))]
        self.river_w = 6.5 + 1.4 * np.sin(seglen * 0.031) + 0.9 * np.sin(seglen * 0.013 + 1.0)
        self.roads = {k: (catmull(c, 0.8), w) for k, (c, w) in ROADS.items()}
        n = int(round(2 * S / RES)) + 1
        self.n = n
        self.xs = np.linspace(-S, S, n)
        X, Y = np.meshgrid(self.xs, self.xs)
        R = np.hypot(X, Y)
        base = np.empty_like(X)
        for j in range(n):
            for i in range(n):
                x, y = X[j, i], Y[j, i]
                base[j, i] = (0.65 * noise.noise(Vector((x * 0.012, y * 0.012, 0.37)))
                              + 0.22 * noise.noise(Vector((x * 0.05, y * 0.05, 2.1))))
        base = np.maximum(base * np_smoothstep(R_KERB + 0.5, 130.0, R), -0.55)
        pts = np.stack([X.ravel(), Y.ravel()], 1)
        d, idx = nearest(pts, self.river)
        w = self.river_w[idx]
        t = np_smoothstep(w - 2.5, w + 5.0, d)
        H = -2.3 + (base.ravel() + 2.3) * t
        self.H = H.reshape(n, n)

    def h(self, x, y):
        fx = (x + S) / RES
        fy = (y + S) / RES
        i = min(max(int(fx), 0), self.n - 2)
        j = min(max(int(fy), 0), self.n - 2)
        tx, ty = fx - i, fy - j
        H = self.H
        return ((H[j, i] * (1 - tx) + H[j, i + 1] * tx) * (1 - ty)
                + (H[j + 1, i] * (1 - tx) + H[j + 1, i + 1] * tx) * ty)

    def river_info(self, x, y):
        d, idx = nearest(np.array([[x, y]]), self.river)
        return d[0], self.river_w[idx[0]]

    def free(self, x, y, river_margin=3.0, road_margin=1.5):
        """True when (x, y) is dry land away from the river and the roads."""
        d, w = self.river_info(x, y)
        if d < w + river_margin:
            return False
        for poly, rw in self.roads.values():
            if nearest(np.array([[x, y]]), poly)[0][0] < rw / 2 + road_margin:
                return False
        if abs(math.hypot(x, y) - R_RING_ROAD) < 1.8 + road_margin:
            return False
        return True


def build_board_and_terrain(coll, T):
    n = T.n
    mb = MB("Terrain_Landscape")
    xs = T.xs
    v = [(float(xs[i]), float(xs[j]), float(T.H[j, i])) for j in range(n) for i in range(n)]
    f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
         for j in range(n - 1) for i in range(n - 1)]
    # side skirt down to the board
    loop = ([i for i in range(n)] + [j * n + (n - 1) for j in range(1, n)]
            + [(n - 1) * n + i for i in range(n - 2, -1, -1)] + [j * n for j in range(n - 2, 0, -1)])
    base = len(v)
    for k, idx in enumerate(loop):
        x, y, _ = v[idx]
        v.append((x, y, -3.0))
    L = len(loop)
    for k in range(L):
        a, b = loop[k], loop[(k + 1) % L]
        f.append((base + k, base + (k + 1) % L, b, a))
    if PRINT["on"]:
        f.append(tuple(base + k for k in reversed(range(L))))
    mb.add(v, f, "sand", 0.5)
    mb.build(coll)

    wb = MB("Tigris_River_Water")
    box(wb, 0, 0, -2.6, 2 * S - 0.06, 2 * S - 0.06, 1.7, mat="water")
    wb.build(coll)

    bb = MB("Display_Board")
    box(bb, 0, 0, -4.8, 2 * S + 0.8, 2 * S + 0.8, 1.8, mat="board", bottom=True)
    bb.build(coll)

    if not PRINT["on"]:
        fl = MB("Studio_Floor")
        box(fl, 0, 0, -4.85, 3000, 3000, 0.01, mat="floor")
        fl.build(coll)


def strip(mb, poly, width, T, zoff, mat):
    if PRINT["on"]:      # a 0.07 u road layer is far below printer resolution
        return
    v, f = [], []
    n = len(poly)
    for k in range(n):
        p = poly[k]
        q = poly[min(k + 1, n - 1)] - poly[max(k - 1, 0)]
        q = q / (np.linalg.norm(q) + 1e-9)
        nrm = np.array([-q[1], q[0]])
        for sgn in (-1, 1):
            x, y = p + nrm * sgn * width / 2
            v.append((float(x), float(y), T.h(x, y) + zoff))
    for k in range(n - 1):
        f.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    mb.add(v, f, mat, 0.5)


def build_roads(coll, T):
    mb = MB("Dirt_Roads")
    for poly, w in T.roads.values():
        strip(mb, poly, w, T, 0.10, "street")
    circ = np.array([polar(R_RING_ROAD, TAU * k / 900) for k in range(901)])
    strip(mb, circ, 3.4, T, 0.07, "street")
    # river landing (dock) at the end of the west road
    box(mb, -140.5, 0, -0.75, 8.0, 3.2, 0.25, mat="wood", tint=0.4)
    for x in (-137.5, -140.5, -143.5):
        for y in (-1.4, 1.4):
            cyl(mb, x, y, -2.3, 1.85, pr(0.16), seg=6, mat="wood")
    mb.build(coll)


# --------------------------------------------------------------------------- city platform & ground
def build_ground(coll):
    mb = MB("City_Ground")
    if PRINT["split_r"]:     # two parts so the centre piece separates cleanly
        disc(mb, PRINT["split_r"], -0.5, G, "brick", topmat="earth", tint=0.5)
        ring(mb, PRINT["split_r"], R_PLATFORM, -0.5, G, mat="brick", topmat="earth", tint=0.5)
    else:
        disc(mb, R_PLATFORM, -0.5, G, "brick", topmat="earth", tint=0.5)
    ring(mb, R_MOAT[0], R_MOAT[1], -0.5, -0.15, mat="court", inner=False, tint=0.2)   # dry moat / ditch
    ring(mb, R_MOAT[1], R_KERB, -0.5, G, mat="brick", topmat="roof", tint=0.5)
    # central court paving, green ring, garden path, ring road, intervallum street
    disc(mb, R_COURT, G, G + 0.06, "pave", tint=0.5)
    ring(mb, R_COURT_OUT, R_GREEN_OUT, G, G + 0.04, mat="garden", tint=0.5)
    ring(mb, 41.4, 42.9, G + 0.04, G + 0.07, mat="street", tint=0.5)
    ring(mb, R_RINGROAD[0], R_RINGROAD[1], G, G + 0.05, mat="pave", tint=0.5)
    ring(mb, R_LANE[0], R_LANE[1], G, G + 0.04, mat="street", tint=0.5)
    ring(mb, R_WALL[1], R_FASIL_WALL[0], G, G + 0.03, mat="street", tint=0.2)
    # causeways over the moat
    for a in AXES.values():
        rc = 0.5 * (R_FASIL_WALL[1] - 0.2 + R_KERB - 0.05)     # ends flush with the kerb edge
        x, y = polar(rc, a)
        box(mb, x, y, -0.2, 4.6, R_KERB - 0.05 - R_FASIL_WALL[1] + 0.2, G + 0.25, a + HALF_PI, "brick",
            topmat="pave", tint=0.5)
    mb.build(coll)


# --------------------------------------------------------------------------- walls & gates
def gate_complex(mb, theta, rc, depth, tower_w, tower_off, tower_h, open_hw, z_spring, z_lintel,
                 z_top, merl=0.7):
    rot = theta + HALF_PI
    c, s = math.cos(theta), math.sin(theta)
    for sgn in (-1, 1):
        cx = rc * c - sgn * tower_off * s
        cy = rc * s + sgn * tower_off * c
        box(mb, cx, cy, G, tower_w, depth, tower_h, rot, "brick", topmat="roof", tint=0.55)
        rect_merlons(mb, cx, cy, G + tower_h, tower_w, depth, rot, size=merl)
        # arrow slits on the outer face
        for zz in (0.45, 0.68):
            arch_panel(mb, cx + c * depth / 2, cy + s * depth / 2, theta, tower_w * 0.12,
                       G + tower_h * zz, G + tower_h * zz + 0.9, off=0.02, seg=6)
    span = 2 * open_hw
    cx, cy = rc * c, rc * s
    box(mb, cx, cy, G + z_lintel, span + 0.04, depth * 0.94, z_top - z_lintel, rot, "brick",
        topmat="roof", tint=0.55)
    rect_merlons(mb, cx, cy, G + z_top, span, depth * 0.94, rot, size=merl * 0.85)
    arch_spandrel(mb, theta, rc - depth * 0.47, rc + depth * 0.47, open_hw, G + z_spring, G + z_lintel)
    box(mb, cx, cy, G, span, depth, 0.07, rot, "pave", tint=0.5)


def minaret(mb, x, y, z0, H, r=0.7, cap="gold"):
    if PRINT["on"]:      # keep the slender upper shaft (0.62 r) above the printable minimum
        r = max(r, PRINT["min_r"] / 0.62)
    box(mb, x, y, z0, r * 2.9, r * 2.9, H * 0.16, 0, "brick", topmat="roof", tint=0.5)
    z = z0 + H * 0.16
    cyl(mb, x, y, z, H * 0.58, r, seg=16, mat="brick", r_top=r * 0.82, tint=0.5)
    z += H * 0.58
    cyl(mb, x, y, z, 0.35, r * 1.5, seg=16, mat="brick", tint=0.6)          # balcony
    cyl(mb, x, y, z + 0.35, 0.3, r * 1.5, seg=16, mat="roof", r_top=r * 1.45, tint=0.6)
    z += 0.35
    cyl(mb, x, y, z, H * 0.17, r * 0.62, seg=16, mat="brick", tint=0.5)
    z += H * 0.17
    dome(mb, x, y, z, r * 0.7, hscale=1.4, point=0.6, seg=16, rings=8, mat=cap)
    cyl(mb, x, y, z + r * 0.6, 1.8, pr(0.05), seg=6, mat="gold")      # finial rod rises from inside the cap


def build_walls(coll):
    # ---------------- main wall (battered, with walk, parapet, merlons, half-round towers)
    mb = MB("Main_City_Wall")
    gaps = [(a, 6.0) for a in AXES.values()]
    WH = 7.2
    ring_gapped(mb, R_WALL[0], R_WALL[1], G, G + WH, gaps, mat="brick", topmat="roof",
                r0t=R_WALL[0] + 0.15, r1t=R_WALL[1] - 0.45, tint=0.5)
    ring_gapped(mb, R_WALL[1] - 0.3, R_PLINTH, G - 0.02, G + 1.1, gaps, mat="brick", topmat="brick",
                r1t=R_WALL[1] + 0.05, tint=0.35)                       # sloped glacis / plinth
    ring_gapped(mb, R_WALL[0] + 0.15, R_WALL[0] + 0.5, G + WH, G + WH + 0.5, gaps, mat="brick",
                tint=0.5)                                              # inner parapet
    ring_merlons(mb, R_WALL[1] - 0.75, G + WH, arc_intervals(gaps, 99.0), spacing=1.45)
    # 28 towers between each pair of gates (112 in total, as recorded by the chroniclers)
    for q in range(4):
        base = q * HALF_PI
        for k in range(28):
            a = base + math.radians(7.2 + (90 - 14.4) * k / 27)
            x, y = polar(R_WALL[1] - 0.3, a)
            cyl(mb, x, y, G, WH + 0.9, 1.45, seg=14, mat="brick", r_top=1.3, topmat="roof", tint=0.45)
            for m in range(7):
                b = a - HALF_PI + math.pi * (m + 0.5) / 7
                mx, my = x + 1.05 * math.cos(b), y + 1.05 * math.sin(b)
                box(mb, mx, my, G + WH + 0.9, 0.42, 0.42, 0.55, b, "brick", tint=0.5)
    mb.build(coll)

    # ---------------- gate complexes
    for name, a in AXES.items():
        gm = MB(name)
        rc = 0.5 * (R_WALL[0] + R_FASIL_WALL[1])
        depth = R_FASIL_WALL[1] - R_WALL[0]
        gate_complex(gm, a, rc, depth, tower_w=5.5, tower_off=1.85 + 2.75, tower_h=11.0,
                     open_hw=1.85, z_spring=3.6, z_lintel=6.0, z_top=10.2)
        if name.startswith("North"):     # tall watch spire above the north gate
            x, y = polar(rc, a)
            minaret(gm, x, y, G + 10.2, 15.0, r=0.55, cap="gold")
        gm.build(coll)

    # ---------------- fasil (outer low wall)
    fm = MB("Fasil_Outer_Wall")
    fg = [(a, 7.4) for a in AXES.values()]
    ring_gapped(fm, R_FASIL_WALL[0], R_FASIL_WALL[1], G, G + 3.0, fg, mat="brick", topmat="roof",
                r1t=R_FASIL_WALL[1] - 0.1, tint=0.5)
    ring_merlons(fm, R_FASIL_WALL[1] - 0.3, G + 3.0, arc_intervals(fg, 104.0), w=0.5, d=0.4, h=0.55,
                 spacing=1.1)
    fm.build(coll)

    # ---------------- court wall with four gatehouses
    cm = MB("Court_Wall_and_Gates")
    cg = [(a, 1.8) for a in AXES.values()]
    ring_gapped(cm, R_COURT, R_COURT_OUT, G, G + 4.4, cg, mat="brick", topmat="roof", tint=0.5)
    ring_merlons(cm, R_COURT_OUT - 0.35, G + 4.4, arc_intervals([(a, 4.4) for a in AXES.values()], 34.7),
                 w=0.6, d=0.45, h=0.65, spacing=1.2)
    for a in AXES.values():
        gate_complex(cm, a, 0.5 * (R_COURT + R_COURT_OUT), 3.4, tower_w=2.6, tower_off=1.8 + 1.3,
                     tower_h=6.0, open_hw=1.8, z_spring=2.0, z_lintel=4.0, z_top=5.4, merl=0.5)
    # low ring wall between the green ring and the inner residential ring
    lg = [(a, 4.6) for a in AXES.values()]
    lg += [(math.radians(k * 22.5), ST_HW) for k in range(16) if k % 4]
    ring_gapped(cm, R_LOWWALL[0], R_LOWWALL[1], G, G + 1.7, lg, mat="brick", topmat="roof", tint=0.5)
    cm.build(coll)


def build_avenues(coll):
    mb = MB("Gate_Avenues_Arcades")
    r_a, r_b = R_COURT_OUT, R_WALL[0]
    segs = [(36.0, 48.0), (49.6, 70.7), (74.3, 96.6)]
    for a in AXES.values():
        c, s = math.cos(a), math.sin(a)
        rot = a + HALF_PI
        cuts = [r_a, PRINT["split_r"], r_b] if PRINT["split_r"] else [r_a, r_b]
        for q0, q1 in zip(cuts[:-1], cuts[1:]):
            rm = 0.5 * (q0 + q1)
            box(mb, rm * c, rm * s, G, 6.0, q1 - q0, 0.09, rot, "pave", tint=0.6)
        for sgn in (-1, 1):
            for (s0, s1) in segs:
                L = s1 - s0
                mid = 0.5 * (s0 + s1)

                def P(r, u):
                    return (r * c - u * s * sgn, r * s + u * c * sgn)

                # back wall of the shops behind the arcade
                x, y = P(mid, 4.45)
                box(mb, x, y, G, 0.45, L, 2.7, rot, "brick", topmat="roof", tint=0.5)
                # roof slab of the colonnade
                x, y = P(mid, 3.8)
                box(mb, x, y, G + 2.1, 1.55, L, 0.45, rot, "brick", topmat="roof", tint=0.55)
                # piers
                n = int(L / 2.4)
                for k in range(n + 1):
                    r = s0 + 0.35 + (L - 0.7) * k / n
                    x, y = P(r, 3.35)
                    box(mb, x, y, G, 0.6, 0.6, 2.1, rot, "brick", tint=0.5)
    mb.build(coll)


# --------------------------------------------------------------------------- residential rings
def court_house(mb, cx, cy, rot, sx, sy, h, cfx, cfy, z0=G, tint=None, offx=0.0, offy=0.0,
                court_mat="court", roof_mat="roof"):
    T = xf(cx, cy, rot)
    ox = [(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)]
    ix = [(offx - cfx / 2, offy - cfy / 2), (offx + cfx / 2, offy - cfy / 2),
          (offx + cfx / 2, offy + cfy / 2), (offx - cfx / 2, offy + cfy / 2)]
    zc, z1 = z0 + 0.08, z0 + h
    v = ([(*T(x, y), z0) for x, y in ox] + [(*T(x, y), z1) for x, y in ox]
         + [(*T(x, y), z1) for x, y in ix] + [(*T(x, y), zc) for x, y in ix])
    OB, OT, IT, IB = 0, 4, 8, 12
    f, m = [], []
    for k in range(4):
        k1 = (k + 1) % 4
        f.append((OB + k, OB + k1, OT + k1, OT + k)); m.append("brick")
        f.append((OT + k, OT + k1, IT + k1, IT + k)); m.append(roof_mat)
        f.append((IT + k, IT + k1, IB + k1, IB + k)); m.append("brick")
    f.append((IB, IB + 1, IB + 2, IB + 3)); m.append(court_mat)
    if PRINT["on"]:
        f.append((3, 2, 1, 0)); m.append("brick")
    mb.add(v, f, m, tint)


def build_houses(coll):
    mb = MB("Residential_Quarters")
    gardens = []
    count = 0
    for (r_in, r_out), step in ((R_IN_BAND, 22.5), (R_OUT_BAND, 18.0)):
        nsec = int(round(360 / step))
        for k in range(nsec):
            a0, a1 = math.radians(k * step), math.radians((k + 1) * step)
            m0 = AV_HW if (k * step) % 90 == 0 else ST_HW
            m1 = AV_HW if ((k + 1) * step) % 90 == 0 else ST_HW
            r = r_in + 0.35
            row = 0
            while True:
                depth = random.uniform(2.5, 3.1)
                if r + depth > r_out - 0.2:
                    break
                rc = r + depth / 2
                th0, th1 = a0 + m0 / rc, a1 - m1 / rc
                L = (th1 - th0) * rc
                items, pos, inblock, blk = [], 0.0, 0, random.randint(3, 6)
                while True:
                    w = random.uniform(2.3, 3.4)
                    if pos + w > L:
                        break
                    items.append((pos, w))
                    pos += w
                    inblock += 1
                    if inblock >= blk:
                        pos += random.uniform(0.7, 1.0)
                        inblock, blk = 0, random.randint(3, 6)
                    else:
                        pos += 0.06
                if items:
                    end = items[-1][0] + items[-1][1]
                    shift = (L - end) / 2
                for p, w in items:
                    th = th0 + (p + w / 2 + shift) / rc
                    cx, cy = polar(rc, th)
                    rot = th + HALF_PI
                    if random.random() < 0.035:
                        gardens.append((cx, cy))
                        continue
                    hh = random.uniform(1.3, 2.4)
                    d = depth - random.uniform(0.0, 0.25)
                    tint = random.random()
                    if w > 2.5 and d > 2.5 and random.random() < 0.72:
                        cfx = w * random.uniform(0.34, 0.46)
                        cfy = d * random.uniform(0.34, 0.46)
                        court_house(mb, cx, cy, rot, w, d, hh, cfx, cfy, tint=tint,
                                    offx=random.uniform(-0.12, 0.12), offy=random.uniform(-0.12, 0.12))
                    else:
                        box(mb, cx, cy, G, w, d, hh, rot, "brick", topmat="roof", tint=tint)
                    if random.random() < 0.2:      # stair / wind-catcher room on the roof
                        sxs, sys_ = random.choice((-1, 1)), random.choice((-1, 1))
                        lx, ly = xf(cx, cy, rot)(sxs * (w / 2 - 0.4), sys_ * (d / 2 - 0.4))
                        box(mb, lx, ly, G + hh, 0.65, 0.65, random.uniform(0.5, 0.9), rot, "brick",
                            topmat="roof", tint=tint)
                    count += 1
                r += depth + (random.uniform(0.8, 1.05) if row % 3 == 2 else random.uniform(0.12, 0.22))
                row += 1
    mb.build(coll)
    return gardens, count


# --------------------------------------------------------------------------- palace, mosque, court
def build_palace(coll):
    mb = MB("Palace_of_the_Golden_Gate")
    cx, cy = 0.0, 7.0
    box(mb, cx, cy, G, 31, 27, 0.5, 0, "pave", tint=0.7)
    Z0 = G + 0.5
    court_house(mb, cx, cy, 0, 28, 24, 4.4, 19, 15, z0=Z0, tint=0.6, court_mat="pave")
    rect_merlons(mb, cx, cy, Z0 + 4.4, 28, 24, 0, size=0.42)
    box(mb, cx, cy, Z0, 11, 11, 7.0, 0, "brick", topmat="roof", tint=0.6)        # domed audience hall
    rect_merlons(mb, cx, cy, Z0 + 7.0, 11, 11, 0, size=0.42)
    box(mb, cx, 0.6, Z0, 5.0, 2.4, 5.2, 0, "brick", topmat="roof", tint=0.6)     # iwan to the court
    cyl(mb, cx, cy, Z0 + 7.0, 1.8, 4.6, seg=40, mat="brick", tint=0.6)          # drum
    for k in range(16):
        a = TAU * k / 16
        arch_panel(mb, cx + 4.6 * math.cos(a), cy + 4.6 * math.sin(a), a, 0.7, Z0 + 7.3, Z0 + 8.2,
                   off=0.02, seg=6)
    gd = MB("Golden_Dome")
    dome(gd, cx, cy, Z0 + 8.8, 4.6, hscale=1.12, point=0.3, seg=48, rings=16, mat="gold")
    cyl(gd, cx, cy, Z0 + 8.8 + 4.6 * 1.42 - 0.1, 0.5, pr(0.25), seg=12, mat="gold")
    blob(gd, cx, cy, Z0 + 8.8 + 4.6 * 1.42 + 0.65, 0.35, 0.35, 0.35, "gold", rough=0.0, sub=2)
    cyl(gd, cx, cy, Z0 + 8.8 + 4.6 * 1.42 + 0.9, 1.2, pr(0.06), seg=6, mat="gold")
    gd.build(coll, smooth=True)
    # corner towers
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * 14, cy + sy * 12
            cyl(mb, x, y, Z0, 6.0, 1.3, seg=16, mat="brick", tint=0.6)
            dome(mb, x, y, Z0 + 6.0, 1.3, hscale=0.9, point=0.3, seg=16, rings=6, mat="roof")
    # monumental south portal (pishtaq) and smaller portals on the other sides
    box(mb, cx, cy - 12.7, Z0, 9.0, 1.6, 7.8, 0, "brick", topmat="roof", tint=0.65)
    rect_merlons(mb, cx, cy - 12.7, Z0 + 7.8, 9.0, 1.6, 0, size=0.4)
    arch_panel(mb, cx, cy - 13.5, -HALF_PI, 4.2, Z0, Z0 + 4.2, off=0.02, seg=12)
    for k in (-1, 1):
        arch_panel(mb, cx + k * 3.3, cy - 13.5, -HALF_PI, 0.9, Z0 + 4.6, Z0 + 6.2, off=0.02, seg=6)
    for (px, py, ph) in ((cx, cy + 12.6, HALF_PI), (cx + 14.6, cy, 0.0), (cx - 14.6, cy, math.pi)):
        rot = ph + HALF_PI
        box(mb, px - 0.4 * math.cos(ph), py - 0.4 * math.sin(ph), Z0, 5.4, 1.2, 5.8, rot, "brick",
            topmat="roof", tint=0.65)
        arch_panel(mb, px + 0.2 * math.cos(ph), py + 0.2 * math.sin(ph), ph, 2.4, Z0, Z0 + 2.5,
                   off=0.0, seg=10)
    # facade niches / windows
    for k in range(-5, 6):
        x = cx + k * 2.5
        if abs(k) >= 2:
            arch_panel(mb, x, cy - 12.0, -HALF_PI, 1.1, Z0 + 1.0, Z0 + 2.6)
        if abs(k) >= 1:
            arch_panel(mb, x, cy + 12.0, HALF_PI, 1.1, Z0 + 1.0, Z0 + 2.6)
    for k in range(-4, 5):
        y = cy + k * 2.5
        if abs(k) >= 1:
            arch_panel(mb, cx + 14.0, y, 0.0, 1.1, Z0 + 1.0, Z0 + 2.6)
            arch_panel(mb, cx - 14.0, y, math.pi, 1.1, Z0 + 1.0, Z0 + 2.6)
    for k in range(-1, 2):
        arch_panel(mb, cx + k * 3.3, cy - 5.5, -HALF_PI, 1.4, Z0 + 1.6, Z0 + 4.0)
    mb.build(coll)


def build_mosque(coll):
    mb = MB("Grand_Mosque_of_al-Mansur")
    cx, cy = 0.0, -17.0
    box(mb, cx, cy, G, 24.6, 13.6, 0.35, 0, "pave", tint=0.8)
    Z0 = G + 0.35
    box(mb, cx, -11.25, Z0, 24, 1.5, 3.2, 0, "brick", topmat="roof", tint=0.6)      # north wall
    for sx in (-1, 1):
        box(mb, sx * 11.25, -15.75, Z0, 1.5, 7.5, 3.2, 0, "brick", topmat="roof", tint=0.6)
    box(mb, cx, -21.25, Z0, 24, 4.5, 4.4, 0, "brick", topmat="roof", tint=0.62)     # prayer hall
    rect_merlons(mb, cx, -21.25, Z0 + 4.4, 24, 4.5, 0, size=0.38)
    # riwaq arcades around the sahn
    box(mb, cx, -13.0, Z0 + 2.4, 21.0, 2.0, 0.4, 0, "brick", topmat="roof", tint=0.6)
    for k in range(13):
        box(mb, -10.0 + k * (20.0 / 12), -13.85, Z0, 0.45, 0.45, 2.4, 0, "brick", tint=0.6)
    for sx in (-1, 1):
        box(mb, sx * 9.5, -16.5, Z0 + 2.4, 2.0, 5.0, 0.4, 0, "brick", topmat="roof", tint=0.6)
        for k in range(4):
            box(mb, sx * 8.65, -18.4 + k * 1.75, Z0, 0.45, 0.45, 2.4, 0, "brick", tint=0.6)
    for k in range(-3, 4):
        arch_panel(mb, k * 2.7, -19.0, HALF_PI, 1.6, Z0, Z0 + 2.2)          # prayer hall to sahn
    for k in range(-4, 5):
        if k == 0:
            continue
        arch_panel(mb, k * 2.6, -23.5, -HALF_PI, 1.1, Z0 + 0.9, Z0 + 2.7)  # qibla facade niches
    box(mb, cx, -23.9, Z0, 6.0, 0.8, 5.6, 0, "brick", topmat="roof", tint=0.65)  # central portal
    arch_panel(mb, cx, -24.3, -HALF_PI, 3.0, Z0, Z0 + 3.0, off=0.02, seg=12)
    cyl(mb, cx, -21.25, Z0 + 4.4, 1.0, 2.9, seg=36, mat="brick", tint=0.6)
    for k in range(12):
        a = TAU * k / 12
        arch_panel(mb, cx + 2.9 * math.cos(a), -21.25 + 2.9 * math.sin(a), a, 0.5, Z0 + 4.5,
                   Z0 + 5.05, off=0.02, seg=5)
    for sx in (-1, 1):
        minaret(mb, sx * 12.6, -24.1, Z0, 15.5, r=0.75, cap="gold")
    mb.build(coll)
    bd = MB("Blue_Dome")
    dome(bd, cx, -21.25, Z0 + 5.4, 2.9, hscale=1.1, point=0.25, seg=40, rings=14, mat="blue")
    cyl(bd, cx, -21.25, Z0 + 5.4 + 2.9 * 1.35 - 0.1, 0.35, pr(0.16), seg=10, mat="gold")
    cyl(bd, cx, -21.25, Z0 + 5.4 + 2.9 * 1.35 + 0.25, 0.9, pr(0.05), seg=6, mat="gold")
    bd.build(coll, smooth=True)


def build_court_buildings(coll):
    mb = MB("Court_Administration_Buildings")
    for sx in (-1, 1):
        court_house(mb, sx * 20.5, 8.0, 0, 8.0, 15.0, 3.4, 4.0, 10.0, tint=0.55)
        rect_merlons(mb, sx * 20.5, 8.0, G + 3.4, 8.0, 15.0, 0, size=0.35)
        court_house(mb, sx * 18.0, -15.5, 0, 7.5, 8.0, 3.0, 3.4, 3.6, tint=0.45)
        for k in range(-2, 3):
            arch_panel(mb, sx * 20.5 - sx * 4.0, 8.0 + k * 2.8, math.pi if sx > 0 else 0.0, 0.9,
                       G + 0.8, G + 2.0)
    mb.build(coll)


# --------------------------------------------------------------------------- vegetation
def tree_round(fol, trk, x, y, z, s=1.0, leaf=None):
    if PRINT["on"]:      # canopy as a half-buried mound: self-supporting, no hair-thin trunk
        leaf = leaf or "leaf1"
        r = 0.95 * s
        blob(fol, x, y, z + 0.4 * r, r, r, r * 0.9, leaf)
        for _ in range(random.randint(1, 2)):
            a = random.uniform(0, TAU)
            d = r * random.uniform(0.35, 0.6)
            rr = r * random.uniform(0.55, 0.8)
            blob(fol, x + d * math.cos(a), y + d * math.sin(a), z + 0.45 * rr, rr, rr, rr * 0.9, leaf)
        return
    h_tr = 0.75 * s
    cyl(trk, x, y, z, h_tr + 0.4 * s, 0.13 * s, seg=5, mat="trunk", r_top=0.08 * s)
    leaf = leaf or random.choice(("leaf1", "leaf2", "leaf3"))
    t = random.random()
    r = 0.95 * s
    blob(fol, x, y, z + h_tr + r * 0.8, r, r, r * 0.85, leaf, t)
    for _ in range(random.randint(1, 3)):
        a = random.uniform(0, TAU)
        d = r * random.uniform(0.35, 0.6)
        rr = r * random.uniform(0.55, 0.8)
        blob(fol, x + d * math.cos(a), y + d * math.sin(a), z + h_tr + r * random.uniform(0.5, 1.1),
             rr, rr, rr * 0.9, leaf, t)


def shrub(fol, x, y, z, s=1.0):
    r = 0.6 * s
    blob(fol, x, y, z + r * 0.45, r, r, r * 0.7, random.choice(("leaf1", "leaf2", "leaf3")), sub=1,
         rough=0.35)


def palm(fol, trk, x, y, z, s=1.0):
    H = random.uniform(3.0, 4.4) * s
    la = random.uniform(0, TAU)
    lean = random.uniform(0.0, 0.5) * s
    segs = 4
    pts = [(x + math.cos(la) * lean * (i / segs) ** 2, y + math.sin(la) * lean * (i / segs) ** 2,
            z + H * i / segs) for i in range(segs + 1)]
    for i in range(segs):
        r0 = pr(0.16 * s * (1 - 0.35 * i / segs))
        cyl(trk, pts[i][0], pts[i][1], pts[i][2], H / segs + 0.05, r0, seg=6, mat="trunk",
            r_top=r0 * 0.92, top=False)
    tx, ty, tz = pts[-1]
    blob(fol, tx, ty, tz, 0.28 * s, 0.28 * s, 0.25 * s, "palm", sub=1)
    if PRINT["on"]:      # fronds are zero-thickness: replace by a solid crown
        cyl(fol, tx, ty, tz - 0.75 * s, 0.9 * s, pr(0.12 * s), seg=10, mat="palm",
            r_top=0.95 * s)      # 45-degree inverted cone: crown prints without supports
        blob(fol, tx, ty, tz + 0.25 * s, 1.0 * s, 1.0 * s, 0.4 * s, "palm", sub=2, rough=0.35)
        return
    nf = random.randint(9, 12)
    t = random.random()
    off = random.uniform(0, TAU)
    for k in range(nf):
        a = off + TAU * k / nf + random.uniform(-0.15, 0.15)
        Lf = random.uniform(1.4, 2.0) * s
        W = 0.34 * s
        up = random.uniform(0.3, 0.6)
        d = (math.cos(a), math.sin(a))
        pp = (-d[1], d[0])

        def P(tt, side, drop=0.0):
            return (tx + d[0] * Lf * tt + pp[0] * side * W, ty + d[1] * Lf * tt + pp[1] * side * W,
                    tz + Lf * (up * tt - 0.95 * tt * tt) - drop)

        v = [P(0, 0), P(0.45, -1), P(0.45, 0, 0.1 * s), P(0.45, 1), P(1.0, 0)]
        fol.add(v, [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 4)], "palm", t)


def build_vegetation(coll, T, gardens):
    fol, trk = MB("Vegetation_Foliage"), MB("Vegetation_Trunks")
    n_trees = 0

    def tree_at(x, y, z, kind, s):
        nonlocal n_trees
        n_trees += 1
        if kind == "palm":
            palm(fol, trk, x, y, z, s)
        elif kind == "shrub":
            shrub(fol, x, y, z, s)
        else:
            tree_round(fol, trk, x, y, z, s)

    # 1) green ring inside the city: two rows of palms and round trees
    for rr, kind in ((39.4, "palm"), (45.2, "round")):
        n = int(TAU * rr / 2.2)
        for k in range(n):
            a = TAU * (k + 0.5) / n
            if min(abs(((a - b + math.pi) % TAU) - math.pi) for b in AXES.values()) * rr < 4.4:
                continue
            x, y = polar(rr + random.uniform(-0.2, 0.2), a)
            tree_at(x, y, G, kind if random.random() < 0.85 else "round",
                    random.uniform(0.8, 1.05) if kind == "palm" else random.uniform(0.85, 1.1))
        # hedge / shrubs between rows
    for k in range(260):
        a = random.uniform(0, TAU)
        rr = random.uniform(36.5, 47.8)
        if min(abs(((a - b + math.pi) % TAU) - math.pi) for b in AXES.values()) * rr < 4.4:
            continue
        if abs(rr - 42.15) < 1.2:
            continue
        x, y = polar(rr, a)
        tree_at(x, y, G, "shrub", random.uniform(0.6, 1.0))

    # 2) palms on the court axes
    for a in AXES.values():
        c, s = math.cos(a), math.sin(a)
        for r in np.arange(26.5, 33.0, 2.6):
            for u in (-3.2, 3.2):
                x, y = r * c - u * s, r * s + u * c
                tree_at(x, y, G + 0.06, "palm", random.uniform(0.7, 0.85))

    # 3) small gardens inside the quarters
    for x, y in gardens:
        tree_at(x, y, G, "round", random.uniform(0.6, 0.85))

    # 4) dense ring of trees and bushes hugging the moat
    tries = 0
    placed = 0
    while placed < 1500 and tries < 9000:
        tries += 1
        a = random.uniform(0, TAU)
        rr = random.uniform(R_KERB + 1.0, R_RING_ROAD - 3.0)
        x, y = polar(rr, a)
        if noise.noise(Vector((x * 0.06, y * 0.06, 4.2))) < -0.2:
            continue
        if not T.free(x, y, river_margin=3.5, road_margin=1.0):
            continue
        r_ = random.random()
        kind = "round" if r_ < 0.62 else ("shrub" if r_ < 0.9 else "palm")
        tree_at(x, y, T.h(x, y), kind, random.uniform(1.1, 1.9) if kind == "round" else random.uniform(0.8, 1.3))
        placed += 1

    # 5) palm groves along both banks of the Tigris
    riv = T.river
    for k in range(0, len(riv) - 1, 4):
        p = riv[k]
        q = riv[min(k + 1, len(riv) - 1)] - riv[max(k - 1, 0)]
        q = q / (np.linalg.norm(q) + 1e-9)
        nrm = np.array([-q[1], q[0]])
        w = T.river_w[k]
        for sgn in (-1, 1):
            for _ in range(2):
                if random.random() < 0.25:
                    continue
                off = w + random.uniform(3.2, 13.0)
                x, y = p + nrm * sgn * off + q * random.uniform(-1, 1)
                if abs(x) > S - 1.5 or abs(y) > S - 1.5:
                    continue
                if math.hypot(x, y) < R_KERB + 1.0 or not T.free(x, y, river_margin=3.0):
                    continue
                kind = "palm" if random.random() < 0.65 else ("round" if random.random() < 0.6 else "shrub")
                tree_at(x, y, T.h(x, y), kind, random.uniform(0.9, 1.25))

    # 6) scattered groves and desert shrubs in the open land
    for _ in range(40):
        gx, gy = random.uniform(-S + 6, S - 6), random.uniform(-S + 6, S - 6)
        if math.hypot(gx, gy) < R_RING_ROAD + 4:
            continue
        for _ in range(random.randint(4, 12)):
            x, y = gx + random.gauss(0, 3.5), gy + random.gauss(0, 3.5)
            if abs(x) > S - 1.5 or abs(y) > S - 1.5 or math.hypot(x, y) < R_RING_ROAD + 3:
                continue
            if not T.free(x, y):
                continue
            kind = "round" if random.random() < 0.7 else "palm"
            tree_at(x, y, T.h(x, y), kind, random.uniform(0.9, 1.5))
    for _ in range(500):
        x, y = random.uniform(-S + 1.5, S - 1.5), random.uniform(-S + 1.5, S - 1.5)
        if math.hypot(x, y) < R_KERB + 1.0 or not T.free(x, y, road_margin=0.8):
            continue
        tree_at(x, y, T.h(x, y), "shrub", random.uniform(0.4, 0.9))

    fol.build(coll, smooth=True)
    trk.build(coll)
    return n_trees


def build_boat(coll, T):
    mb = MB("Tigris_Boat")
    d, idx = nearest(np.array([[-147.0, -32.0]]), T.river)
    p = T.river[idx[0]]
    q = T.river[idx[0] + 1] - T.river[idx[0] - 1]
    ang = math.atan2(q[1], q[0])
    T2 = xf(p[0] + 2.0, p[1], ang)
    hull = [T2(-2.4, 0), T2(-1.6, -0.75), T2(1.6, -0.75), T2(2.6, 0), T2(1.6, 0.75), T2(-1.6, 0.75)]
    prism(mb, hull, -1.05, -0.45, "wood", tint=0.5, bottom=True)
    mx, my = T2(0.3, 0)
    cyl(mb, mx, my, -0.45, 4.2, pr(0.07), seg=6, mat="wood")
    sail = [(*T2(0.35, 0.0), -0.2), (*T2(0.35, 0.0), 3.6), (*T2(2.3, 0.0), 0.0)]
    if not PRINT["on"]:
        mb.add(sail, [(0, 1, 2)], "roof", 0.9)
    mb.build(coll)


# --------------------------------------------------------------------------- lights, cameras, render
def setup_world_and_lights(coll):
    sc = bpy.context.scene
    world = bpy.data.worlds.new("Studio_World")
    sc.world = world
    nt, _ = None, None
    try:
        world.use_nodes = True
    except Exception:
        pass
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.60, 0.64, 0.70, 1.0)
    bg.inputs["Strength"].default_value = 0.5

    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 3.4
    sun_d.angle = math.radians(2.5)
    sun_d.color = (1.0, 0.94, 0.84)
    sun = bpy.data.objects.new("Sun", sun_d)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(-38))
    coll.objects.link(sun)

    fill_d = bpy.data.lights.new("Fill", "AREA")
    fill_d.energy = 8.0e5
    fill_d.size = 250
    fill_d.color = (0.85, 0.9, 1.0)
    fill = bpy.data.objects.new("Fill_Light", fill_d)
    fill.location = (380, 260, 420)
    look_at(fill, Vector((0, 0, 0)))
    coll.objects.link(fill)


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


CAMERAS = {
    # name: (location, target, lens, ortho_scale or None, resolution)
    "Cam_Hero": ((-28, -236, 132), (0, -14, 0), 36, None, (1920, 1080)),
    "Cam_Board": ((-175, -265, 205), (0, -8, 0), 40, None, (1920, 1080)),
    "Cam_Top": ((0, 0, 600), (0, 0, 0), 50, 352, (1600, 1600)),
    "Cam_Oblique_SE": ((250, -250, 175), (0, 0, 0), 42, None, (1920, 1080)),
    "Cam_Low_West": ((-235, -120, 70), (-10, 0, 6), 42, None, (1920, 1080)),
    "Cam_Center": ((38, -78, 36), (0, -4, 4), 40, None, (1920, 1080)),
    "Cam_South_Gate": ((22, -150, 18), (0, -100, 6), 32, None, (1920, 1080)),
}


def setup_cameras(coll):
    cams = {}
    for name, (loc, tgt, lens, ortho, res) in CAMERAS.items():
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_start = 0.5
        cd.clip_end = 5000
        if ortho:
            cd.type = "ORTHO"
            cd.ortho_scale = ortho
        cam = bpy.data.objects.new(name, cd)
        cam.location = loc
        if ortho:
            cam.rotation_euler = (0, 0, 0)
        else:
            look_at(cam, Vector(tgt))
        coll.objects.link(cam)
        cams[name] = (cam, res)
    bpy.context.scene.camera = cams["Cam_Hero"][0]
    return cams


def setup_render(preview):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = 24 if preview else 64
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 2
    try:
        cy.use_denoising = True
        cy.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    print("[city] colour management:", sc.view_settings.view_transform, "/", sc.view_settings.look)
    sc.view_settings.exposure = -0.1


# --------------------------------------------------------------------------- main
def new_coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def clear_scene():
    """Remove everything this script (or the default startup file) created - safe in the GUI too."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                  bpy.data.worlds):
        for item in list(block):
            block.remove(item)
    MAT.clear()
    ICO.clear()


def build_scene():
    t0 = time.time()
    clear_scene()
    random.seed(762)
    make_materials()
    C = {k: new_coll(k) for k in ("01_Board_Terrain_River", "02_City_Ground", "03_Walls_Gates",
                                  "04_Avenues", "05_Residential", "06_Palace_Mosque",
                                  "07_Vegetation", "08_Lights_Cameras")}
    print("[city] terrain ...")
    T = Terrain()
    build_board_and_terrain(C["01_Board_Terrain_River"], T)
    build_roads(C["01_Board_Terrain_River"], T)
    build_boat(C["01_Board_Terrain_River"], T)
    print("[city] ground, walls, gates ...")
    build_ground(C["02_City_Ground"])
    build_walls(C["03_Walls_Gates"])
    build_avenues(C["04_Avenues"])
    print("[city] residential quarters ...")
    gardens, n_houses = build_houses(C["05_Residential"])
    print("[city] palace & mosque ...")
    build_palace(C["06_Palace_Mosque"])
    build_mosque(C["06_Palace_Mosque"])
    build_court_buildings(C["06_Palace_Mosque"])
    print("[city] vegetation ...")
    n_trees = build_vegetation(C["07_Vegetation"], T, gardens)
    setup_world_and_lights(C["08_Lights_Cameras"])
    cams = setup_cameras(C["08_Lights_Cameras"])
    nv = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH")
    nf = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"[city] built in {time.time() - t0:.1f}s : {n_houses} houses, {n_trees} trees/palms/shrubs, "
          f"{len(bpy.data.objects)} objects, {nv:,} vertices, {nf:,} faces")
    return cams


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opts = {"out": os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd(),
            "render": False, "preview": False, "cams": None, "save": True}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out":
            opts["out"] = argv[i + 1]; i += 1
        elif a == "--render":
            opts["render"] = True
        elif a == "--preview":
            opts["preview"] = True
        elif a == "--cams":
            opts["cams"] = argv[i + 1].split(","); i += 1
        elif a == "--no-save":
            opts["save"] = False
        i += 1
    return opts


def main():
    opts = parse_args()
    cams = build_scene()
    setup_render(opts["preview"])
    os.makedirs(opts["out"], exist_ok=True)
    if opts["save"]:
        path = os.path.join(opts["out"], "baghdad_round_city.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        print("[city] saved", path)
    if opts["render"]:
        sc = bpy.context.scene
        for name, (cam, res) in cams.items():
            if opts["cams"] and name not in opts["cams"]:
                continue
            sc.camera = cam
            k = 0.5 if opts["preview"] else 1.0
            sc.render.resolution_x, sc.render.resolution_y = int(res[0] * k), int(res[1] * k)
            sc.render.resolution_percentage = 100
            sc.render.filepath = os.path.join(opts["out"], f"{name}.png")
            t = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[city] rendered {name} in {time.time() - t:.0f}s -> {sc.render.filepath}")


if __name__ == "__main__":
    main()
