# ------------------------------------------------------------------ 4b2. macrophage: printable core + separate 2-piece shell
# Same idea as the T cell, for an irregular cell: the core is the cell eroded by the wall thickness (signed distance on a
# voxel grid), made "drop-in" about the split height Z0 (every horizontal section below Z0 fits inside the one above it,
# every section above Z0 inside the one below it), so the core slides into the lower cup and the upper cap drops over it.
#   core  = cytoplasm + organelles inside that shape (coloured)
#   shell = everything outside it + 0.25 mm clearance (membrane, bumps, pseudopodia; lilac), cut at Z0: lower cup + upper cap
import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull
from skimage import measure

M_WALL, M_CLR, M_H = 3.5, 0.25, 0.6
M_IN_GAP = 2.0      # the core stays this far inside the cytoplasm (the membrane, its bumps and arms all go to the shell)
M_OPEN = 12.0       # anything of the core thinner than 2 x this (lobes, the roots of the pseudopodia) is cut off
M_CLOSE = 14.0      # dents narrower than 2 x this are filled (the core may then reach into the membrane: coloured as cytoplasm)
M_SMOOTH = 3.0      # gaussian smoothing of the core surface, mm
m_names = [n for n in OBJ if n.startswith(("Macrophage_", "M_"))]
m_coll = OBJ["Macrophage_Body"].users_collection[0]
for n in ("M_Inclusions",):                               # sat in the membrane: their sockets are filled, the shell is solid
    if n in OBJ:
        inc = OBJ.pop(n)
        m_names.remove(n)
        sboolean(OBJ["Macrophage_Body"], inc, 'UNION', "inclusion sockets")
        kill(inc)

# --- voxel grid + inside mask (ray parity per part, OR of all parts so organelle sockets count as solid)
allv = np.vstack([np.array([v.co[:] for v in OBJ[n].data.vertices]) for n in m_names])
G0 = allv.min(0) - 3 * M_H - 2.0
G1 = allv.max(0) + 3 * M_H + 2.0
NX, NY, NZ = [int(math.ceil((G1[k] - G0[k]) / M_H)) + 1 for k in range(3)]
gx, gy, gz = [G0[k] + np.arange(n_) * M_H for k, n_ in enumerate((NX, NY, NZ))]
MASK = np.zeros((NX, NY, NZ), bool)
MASK_IN = np.zeros((NX, NY, NZ), bool)                    # cytoplasm + organelles only (no membrane)
for n in m_names:
    o = OBJ[n]
    tr = BVHTree.FromObject(o, dg())
    co = np.array([v.co[:] for v in o.data.vertices])
    lo, hi = co.min(0), co.max(0)
    i0, i1 = np.searchsorted(gx, lo[0]), np.searchsorted(gx, hi[0])
    j0, j1 = np.searchsorted(gy, lo[1]), np.searchsorted(gy, hi[1])
    z_start = lo[2] - 1.0
    for i in range(i0, i1):
        for j in range(j0, j1):
            org = Vector((gx[i] + 1e-3, gy[j] + 1.3e-3, z_start))
            hits = []
            while True:
                loc, nrm, fi, dist = tr.ray_cast(org, Vector((0, 0, 1)), hi[2] - org.z + 1.0)
                if loc is None:
                    break
                hits.append(loc.z)
                org = Vector((org.x, org.y, loc.z + 1e-4))
            for a_, b_ in zip(hits[0::2], hits[1::2]):
                k0_, k1_ = np.searchsorted(gz, a_), np.searchsorted(gz, b_)
                MASK[i, j, k0_:k1_] = True
                if n != "Macrophage_Body":
                    MASK_IN[i, j, k0_:k1_] = True

# --- envelope: the cut-away opening (floor + back wall + left wall, inside the clamp ellipsoid) filled up to the
# convex hull, so the wall thickness is measured from the real outer membrane, not from the cut faces
cy = OBJ["Macrophage_Cytoplasm"].data
npo = len(cy.polygons)
fn = np.empty(npo * 3); cy.polygons.foreach_get("normal", fn); fn = fn.reshape(-1, 3)
fc = np.empty(npo * 3); cy.polygons.foreach_get("center", fc); fc = fc.reshape(-1, 3)
fa = np.empty(npo); cy.polygons.foreach_get("area", fa)
key = np.round(np.c_[fn * 50, (fn * fc).sum(1) * 2]).astype(int)
uk, inv = np.unique(key, axis=0, return_inverse=True)
inv = inv.ravel()
ar = np.bincount(inv, weights=fa)
CUT_PLANES = []
for ci in np.argsort(-ar)[:8]:                            # the big flat faces of the cut: floor (faces up), back wall,
    m_ = inv == ci                                        # left wall and the short right side of the cut prism
    nn = fn[m_].mean(0)
    nn /= np.linalg.norm(nn)
    if (nn[2] > 0.99 or abs(nn[2]) < 0.02) and ar[ci] > 300:
        CUT_PLANES.append((nn, float((fn[m_] * fc[m_]).sum(1).mean())))
log("macrophage cut planes:", [(tuple(np.round(p_[0], 2)), round(p_[1], 1)) for p_ in CUT_PLANES])
M_CLAMP_C, M_CLAMP_R = np.array((60.0, -60.0, 140.0)) * SC, np.array((142.0, 165.0, 170.0)) * SC
XX, YY, ZZ = np.meshgrid(gx, gy, gz, indexing="ij")
R = ((XX - M_CLAMP_C[0]) / M_CLAMP_R[0]) ** 2 + ((YY - M_CLAMP_C[1]) / M_CLAMP_R[1]) ** 2 + \
    ((ZZ - M_CLAMP_C[2]) / M_CLAMP_R[2]) ** 2 <= 1.0
for nn, dd in CUT_PLANES:
    R &= XX * nn[0] + YY * nn[1] + ZZ * nn[2] >= dd - 1e-6
bodyv = np.array([v.co[:] for v in OBJ["Macrophage_Body"].data.vertices])
hull = ConvexHull(bodyv)
idx = np.nonzero(R)
pts = np.c_[XX[idx], YY[idx], ZZ[idx]]
from scipy.spatial import Delaunay
inh = Delaunay(bodyv[hull.vertices]).find_simplex(pts) >= 0
ENV = MASK.copy()
ENV[idx[0][inh], idx[1][inh], idx[2][inh]] = True
MASK_IN[idx[0][inh], idx[1][inh], idx[2][inh]] = True
del XX, YY, ZZ, R

# --- smooth core like the T cell's: inside the cytoplasm (>= M_IN_GAP) and >= M_WALL below the outer membrane,
# opened with a ball of radius M_OPEN (no lobes, no bumps, no pseudopod roots), smoothed; then made drop-in about Z0
# close the hair-line gaps between organelles and their sockets (they would read as 'outside' and carve the core)
ball = np.linalg.norm(np.indices((7, 7, 7)) - 3, axis=0) <= 3
ENV = ndimage.binary_closing(ENV, structure=ball) | ENV
MASK_IN = ndimage.binary_closing(MASK_IN, structure=ball) | MASK_IN
rb = int(round(4.0 / M_H))                                # narrow sockets (receptor pegs) do not dent the core: closed for the
bb = np.linalg.norm(np.indices((2 * rb + 1,) * 3) - rb, axis=0) <= rb    # wall measure; the core still keeps the hole
depth = ndimage.distance_transform_edt(ndimage.binary_closing(np.pad(ENV, rb), structure=bb)[rb:-rb, rb:-rb, rb:-rb]
                                       | ENV) * M_H
C0 = (depth >= M_WALL) & (ndimage.distance_transform_edt(MASK_IN) * M_H >= M_IN_GAP)
del MASK_IN


def sdist(m):                                             # signed distance, < 0 inside
    return ndimage.distance_transform_edt(~m) * M_H - ndimage.distance_transform_edt(m) * M_H


er = ndimage.distance_transform_edt(C0) * M_H > M_OPEN    # morphological opening (exact euclidean ball)
OPN = (ndimage.distance_transform_edt(~er) * M_H <= M_OPEN) & C0
del er
lab_, nlab = ndimage.label(OPN)
if nlab > 1:                                              # one piece only
    cnt = np.bincount(lab_.ravel()); cnt[0] = 0
    OPN = lab_ == int(np.argmax(cnt))
del lab_
dil = ndimage.distance_transform_edt(~OPN) * M_H <= M_CLOSE  # morphological closing: no dents, no craters
OPN = ndimage.distance_transform_edt(dil) * M_H > M_CLOSE
del dil
LIM = depth >= M_WALL                                     # never closer than the wall to the outer membrane
F = np.maximum(ndimage.gaussian_filter(sdist(OPN), M_SMOOTH / M_H),     # the limit is smoothed too: no texture
               ndimage.gaussian_filter(sdist(LIM), M_SMOOTH / M_H) + 0.5)
del OPN, C0, LIM
area = (F < 0).sum(axis=(0, 1))
K0 = int(np.argmax(area))
for k in range(K0 - 1, -1, -1):
    F[:, :, k] = np.maximum(F[:, :, k], F[:, :, k + 1])
for k in range(K0 + 1, NZ):
    F[:, :, k] = np.maximum(F[:, :, k], F[:, :, k - 1])
M_Z0 = float(gz[K0])
for k in range(NZ):                                       # no pockets: holes in a section become core (keeps drop-in)
    for lev in (M_CLR, 0.0):
        c_ = F[:, :, k] < lev
        hole = ndimage.binary_fill_holes(c_) & ~c_
        if hole.any():
            F[:, :, k][hole] = -0.3
# shell bits cut off from the rest of the shell (would print loose): give them to the core
shv = MASK & (F >= M_CLR)
lab_, nlab = ndimage.label(shv)
if nlab > 1:
    cnt = np.bincount(lab_.ravel())
    cnt[0] = 0
    main_ = int(np.argmax(cnt))
    loose = (lab_ > 0) & (lab_ != main_)
    if loose.any():
        F[ndimage.binary_dilation(loose, iterations=2)] = -0.3
        log("macrophage: %d loose shell bits (%.0f mm3) go to the core" % (nlab - 1, loose.sum() * M_H ** 3))
del shv, lab_
bad_ = 0
cm = F < 0
for k in range(NZ - 1):                                   # drop-in check: each section inside its neighbour towards Z0
    a_, b_ = (cm[:, :, k], cm[:, :, k + 1]) if k + 1 <= K0 else (cm[:, :, k + 1], cm[:, :, k])
    bad_ += int((a_ & ~b_).sum())
log("macrophage: drop-in violations %d voxels" % bad_)
del cm
F[0, :, :] = F[-1, :, :] = F[:, 0, :] = F[:, -1, :] = F[:, :, 0] = F[:, :, -1] = 10.0
# membrane thickness where the cytoplasm meets it (for the log)
cyv = np.array([v.co[:] for v in cy.vertices])
ii = np.clip(np.round((cyv - G0) / M_H).astype(int), 0, np.array((NX, NY, NZ)) - 1)
dcy = depth[ii[:, 0], ii[:, 1], ii[:, 2]]
log("macrophage: membrane depth at the cytoplasm %.1f / %.1f / %.1f mm (10/50/90 %%), split at z %.1f" %
    (*np.percentile(dcy[dcy > 0.3], (10, 50, 90)), M_Z0))
del depth


def field_mesh(name, level):
    vs, fs, _, _ = measure.marching_cubes(F, level, spacing=(M_H, M_H, M_H))
    vs += G0
    bm = bmesh.new()
    bv = [bm.verts.new(p_) for p_ in vs]
    for f_ in fs:
        try:
            bm.faces.new((bv[f_[0]], bv[f_[1]], bv[f_[2]]))
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm)
    if len(ob.data.polygons) > 160000:
        m = ob.modifiers.new("d", 'DECIMATE')
        m.ratio = 160000 / len(ob.data.polygons)
        apply_mods(ob)
    return ob


m_core = field_mesh("m_core", 0.0)
m_core_clr = field_mesh("m_core_clr", M_CLR)
del F, ENV, MASK

# --- shell = membrane + cytoplasm (+ the bits of organelles) outside the core and its clearance, cut at Z0.
# Cut into cup/cap first and take the core room out last: every boolean then starts from clean 2-manifold meshes.
mcell = dup(OBJ["Macrophage_Body"], "m_cell_solid")
sboolean(mcell, OBJ["Macrophage_Cytoplasm"], 'UNION', "membrane + cytoplasm")


def fine_box(name, lo, hi, cuts=110):
    """a box whose faces are a fine grid: the boolean keeps each cut-face piece small (one huge n-gon for the rim
    ring touches itself and is triangulated across the hole, closing the cup with a lid)"""
    ob = box(name, lo, hi)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


BB0, BB1 = G0 + 1.0, G1 - 1.0
for side, (lo, hi) in (("Lower", (BB0[2], M_Z0)), ("Upper", (M_Z0, BB1[2]))):
    cut = fine_box("msh", (BB0[0], BB0[1], lo), (BB1[0], BB1[1], hi))
    for n in ["m_cell_solid"] + [n for n in m_names if n.startswith("M_")]:
        src_o = mcell if n == "m_cell_solid" else OBJ[n]
        nm_ = "Macrophage_Shell_" + side + ("" if n == "m_cell_solid" else "_" + n[2:])
        h = dup(src_o, nm_)
        m_coll.objects.link(h) if h.name not in m_coll.objects else None
        if not sboolean(h, cut, 'INTERSECT', "cup/cap") or not sboolean(h, m_core_clr, 'DIFFERENCE', "core room") \
                or len(h.data.polygons) < 4 or vol_of(h) < 0.05:
            kill(h)
            continue
        OBJ[h.name] = h
    kill(cut)
old_me = OBJ["Macrophage_Cytoplasm"].data                 # the core's cytoplasm = membrane + cytoplasm inside the core
mcell.data.materials.clear()
for mt in old_me.materials:
    mcell.data.materials.append(mt)
for pl in mcell.data.polygons:
    pl.material_index = 0
OBJ["Macrophage_Cytoplasm"].data = mcell.data
kill(mcell)
# --- core: every part trimmed to the smooth core shape (membrane where the core reaches into it: pink, part of the cytoplasm)
kill(OBJ.pop("Macrophage_Body"))
m_names.remove("Macrophage_Body")
for n in m_names:
    o = OBJ[n]
    sboolean(o, m_core, 'INTERSECT', "core")
    if len(o.data.polygons) < 4 or vol_of(o) < 0.05:
        kill(OBJ.pop(n))
        log("  %s lay in the shell only -> removed" % n)
kill(m_core)
kill(m_core_clr)
log("macrophage: wall %.1f mm, shell parts %s" % (M_WALL, [n for n in OBJ if n.startswith("Macrophage_Shell_")]))
