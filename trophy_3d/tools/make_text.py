"""Arabic text -> outline polygons for trophy_build.py (TEXT_POLYGONS).
Needs: pip install uharfbuzz fonttools brotli shapely matplotlib
Font: Noto Sans Arabic (SIL OFL) woff files, e.g. from the npm package @fontsource/noto-sans-arabic (files/ folder).
Usage: python make_text.py <font_files_dir> plate_text.json   then paste the JSON into TEXT_POLYGONS.
Edit the two lines of text in shape_line(...) calls below."""
import io, json, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity

FONTDIR = sys.argv[1]
OUT = sys.argv[2]

class FlatPen(BasePen):
    def __init__(self, glyphSet, steps=10):
        super().__init__(glyphSet)
        self.contours, self.cur, self.steps = [], [], steps
    def _moveTo(self, p):
        self.cur = [p]
    def _lineTo(self, p):
        self.cur.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps; u = 1 - t
            self.cur.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                             u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps; u = 1 - t
            self.cur.append((u*u*p0[0] + 2*u*t*p1[0] + t*t*p2[0], u*u*p0[1] + 2*u*t*p1[1] + t*t*p2[1]))
    def _closePath(self):
        if len(self.cur) >= 3:
            self.contours.append(self.cur)
        self.cur = []
    _endPath = _closePath

def load(path):
    f = TTFont(path); f.flavor = None
    b = io.BytesIO(); f.save(b); data = b.getvalue()
    return TTFont(io.BytesIO(data)), hb.Font(hb.Face(hb.Blob(data)))

def glyph_geom(contours):
    polys = []
    for c in contours:
        p = Polygon(c)
        if not p.is_valid:
            p = p.buffer(0)
        polys.append((Polygon(c).exterior.is_ccw, p))
    if not polys:
        return None
    # the largest contour defines the "outer" winding of this font
    big = max(polys, key=lambda t: t[1].area)[0]
    outer = unary_union([p for ccw, p in polys if ccw == big])
    holes = [p for ccw, p in polys if ccw != big]
    return outer.difference(unary_union(holes)) if holes else outer

def shape_line(fontpath, text):
    tt, hbfont = load(fontpath)
    gs = tt.getGlyphSet(); order = tt.getGlyphOrder(); upem = tt['head'].unitsPerEm
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(hbfont, buf, {"kern": True, "liga": True})
    x = 0; geoms = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        pen = FlatPen(gs)
        gs[order[info.codepoint]].draw(pen)
        g = glyph_geom(pen.contours)
        if g is not None and not g.is_empty:
            geoms.append(affinity.translate(g, x + pos.x_offset, pos.y_offset))
        x += pos.x_advance
    return unary_union(geoms), upem

def fit(geom, width_mm, upem):
    minx, miny, maxx, maxy = geom.bounds
    s = width_mm / (maxx - minx)
    g = affinity.translate(geom, -(minx + maxx) / 2, 0)
    return affinity.scale(g, s, s, origin=(0, 0)), s * upem

fd = FONTDIR
L1, em1 = shape_line(f"{fd}/noto-sans-arabic-arabic-800-normal.woff", "جائزة أفضل أداء")
L2, em2 = shape_line(f"{fd}/noto-sans-arabic-arabic-800-normal.woff", "بدور واحد مقتنع إنّه معه حق")
L1, em1 = fit(L1, 33.0, em1)
L2, em2 = fit(L2, 39.0, em2)
print("em sizes mm:", round(em1, 2), round(em2, 2))
# stack: line1 on top, line2 below, centred vertically around y=0
b1, b2 = L1.bounds, L2.bounds
gap = 1.6
h1, h2 = b1[3] - b1[1], b2[3] - b2[1]
total = h1 + gap + h2
L1 = affinity.translate(L1, 0, total / 2 - b1[3])
L2 = affinity.translate(L2, 0, -total / 2 - b2[1])
text = unary_union([L1, L2]).buffer(0.07, quad_segs=4).simplify(0.008)  # +0.14 mm stroke for FDM nozzles
print("text block mm:", [round(v, 2) for v in text.bounds], "h1 h2", round(h1, 2), round(h2, 2))
polys = list(text.geoms) if isinstance(text, MultiPolygon) else [text]
out = []
npts = 0
for p in polys:
    ext = list(p.exterior.coords)[:-1]
    if not p.exterior.is_ccw: ext.reverse()
    holes = []
    for r in p.interiors:
        h = list(r.coords)[:-1]
        if r.is_ccw: h.reverse()
        holes.append([[round(a, 3), round(b, 3)] for a, b in h])
    out.append({"e": [[round(a, 3), round(b, 3)] for a, b in ext], "h": holes})
    npts += len(ext) + sum(len(h) for h in holes)
json.dump(out, open(OUT, "w"), separators=(",", ":"))
print("polygons", len(out), "points", npts)
# thinnest stroke estimate: largest erosion radius that keeps every glyph part alive
for r in (0.15, 0.2, 0.25, 0.3):
    lost = sum(1 for p in polys if p.buffer(-r).is_empty)
    print(f"erode {r}mm -> parts vanish: {lost}/{len(polys)}")

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
fig, ax = plt.subplots(figsize=(10, 5))
for p in polys:
    verts, codes = [], []
    for ring in [p.exterior] + list(p.interiors):
        c = list(ring.coords); verts += c; codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(verts, codes), fc="black", ec="none"))
ax.set_xlim(-22, 22); ax.set_ylim(-10, 10); ax.set_aspect("equal"); ax.grid(alpha=.3)
fig.savefig(OUT.replace(".json", ".png"), dpi=110, bbox_inches="tight")
