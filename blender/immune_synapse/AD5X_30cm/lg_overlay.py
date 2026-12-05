import json, math
from PIL import Image, ImageDraw, ImageFont
P = "dbg_out/"
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
Fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
COL = {1: (230, 25, 75), 2: (0, 130, 200), 3: (60, 180, 75), 4: (145, 30, 180), 5: (245, 130, 48), 6: (0, 150, 150), 7: (200, 20, 200)}
def arrow(d, a, b, col, w=5, shorten=(0, 0)):
    (x0, y0), (x1, y1) = a, b; L = math.hypot(x1 - x0, y1 - y0)
    if L < 10: return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    x0, y0 = x0 + ux * shorten[0], y0 + uy * shorten[0]; x1, y1 = x1 - ux * shorten[1], y1 - uy * shorten[1]
    d.line([(x0, y0), (x1, y1)], fill=col, width=w); a_ = math.atan2(uy, ux); H = w * 4
    d.polygon([(x1, y1), (x1 - H * math.cos(a_ - 0.42), y1 - H * math.sin(a_ - 0.42)), (x1 - H * math.cos(a_ + 0.42), y1 - H * math.sin(a_ + 0.42))], fill=col)
def badge(d, p, n, col, r=19, f=F):
    x, y = p; d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=(255, 255, 255), width=3)
    t = str(n); tw = d.textlength(t, font=f); d.text((x - tw / 2, y - f.size * 0.62), t, font=f, fill=(255, 255, 255))
def ring(d, p, col, r=16, w=4):
    x, y = p; d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=w)

# ---- labels
im = Image.open(P + "lg_labelsL.png").convert("RGB"); d = ImageDraw.Draw(im)
M = json.load(open(P + "lg_labelsL.png.json"))
get = lambda k, i: next((m for m in M if m[0] == k and m[1] == i), None)
for i in range(1, 8):
    c = COL[i]; L = get("label", i); C = get("clip", i); T = get("target", i)
    lab_fin, lab_exp = L[2], L[3]
    if C:
        arrow(d, C[3], C[2], c, 5, (14, 14))                     # clip -> its spot on the rod
        ring(d, C[2], c, 15, 4); badge(d, C[3], i, c, 14, Fs)
    else:
        arrow(d, lab_exp, lab_fin, c, 5, (60, 20)); ring(d, lab_fin, c, 18, 4)
    ring(d, T[2], c, 11, 4); d.ellipse([T[2][0] - 4, T[2][1] - 4, T[2][0] + 4, T[2][1] + 4], fill=c)
    sx = -1 if lab_exp[0] < 800 else 1
    badge(d, (lab_exp[0] + sx * 140, lab_exp[1]), i, c)
im.save(P + "lg_labels_marked.png")

# ---- frame
im = Image.open(P + "lg_frame.png").convert("RGB"); d = ImageDraw.Draw(im)
M = json.load(open(P + "lg_frame.png.json"))
SC = {1: (230, 25, 75), 2: (0, 130, 200), 3: (60, 180, 75), 4: (145, 30, 180), 5: (245, 130, 48)}
for k, n, fin, exp in M:
    c = SC[n]; arrow(d, exp, fin, c, 4, (14, 4))
    sx = -1 if exp[0] < 800 else 1
    badge(d, (exp[0] + sx * 34, exp[1] - (0 if n < 5 else 22)), n, c, 16, Fs)
im.save(P + "lg_frame_marked.png")
