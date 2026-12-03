# ------------------------------------------------------------------ 4b. T cell: printable core + separate 2-piece shell
# The membrane is printed on its own (one colour) and closed around the core (cytoplasm + organelles, printed in colour):
#   core  = cytoplasm trimmed to a smooth ellipsoid (factor T_CORE_F of the cell ellipsoid) -> slides into the shell
#   shell = everything outside that ellipsoid + 0.25 mm clearance (bumps solid), split at the equator: lower cup + upper cap
T_CORE_F, T_CLR = 0.92, 0.25
T_C_S = Vector((0.0, 8.7, 284.4)) * SC
T_RX_S, T_RZ_S = 67.5 * SC, 61.0 * SC


def ellipsoid(name, rx, rz):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=192, v_segments=96, radius=1.0,
                              matrix=Matrix.Translation(T_C_S) @ Matrix.Diagonal((rx, rx, rz, 1)))
    return obj_from_bm(name, bm)


core_ell = ellipsoid("t_core_ell", T_RX_S * T_CORE_F, T_RZ_S * T_CORE_F)
core_clr = ellipsoid("t_core_clr", T_RX_S * T_CORE_F + T_CLR, T_RZ_S * T_CORE_F + T_CLR)
t_coll = OBJ["T_Cell_Body"].users_collection[0]
cell = dup(OBJ["T_Cell_Body"], "t_cell_solid")
for n in sorted(OBJ):
    if n.startswith("T_") and n not in ("T_Cell_Body", "T_Nucleolus"):
        boolean(cell, OBJ[n], 'UNION')                   # one solid: membrane + cytoplasm + organelles + inclusions


def efac(co):
    return math.sqrt(((co.x - T_C_S.x) / T_RX_S) ** 2 + ((co.y - T_C_S.y) / T_RX_S) ** 2 + ((co.z - T_C_S.z) / T_RZ_S) ** 2)


def vol_of(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    v = bm.calc_volume(signed=True)
    bm.free()
    return v


def heal(ob):
    """split edges shared by more than two faces (two solids touching along a line) so the result stays a clean
    2-manifold for the next MANIFOLD boolean"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bad = [e for e in bm.edges if not e.is_manifold]
    if bad:
        bmesh.ops.split_edges(bm, edges=bad)
        bm.to_mesh(ob.data)
        ob.data.update()
    bm.free()
    return len(bad)


def sboolean(ob, cutter, op='DIFFERENCE', what=""):
    """boolean that never destroys a part: a solver that gives up (non-manifold input) leaves an empty mesh, so check the
    result, retry with the EXACT solver, and keep the original if both fail"""
    # an empty result is right when the part lies wholly inside (DIFFERENCE) / outside (INTERSECT) the cutter
    if op in ('DIFFERENCE', 'INTERSECT'):
        ct = BVHTree.FromObject(cutter, dg())
        vs = ob.data.vertices
        smp = [vs[i].co for i in range(0, len(vs), max(1, len(vs) // 300))]
        ins = []
        for q in smp:
            loc, nrm, i_, d_ = ct.find_nearest(q)
            ins.append(loc is not None and (q - loc).dot(nrm) < 0)
        if (op == 'DIFFERENCE' and all(ins)) or (op == 'INTERSECT' and not any(ins)):
            me = ob.data
            ob.data = bpy.data.meshes.new(me.name)
            if me.users == 0:
                bpy.data.meshes.remove(me)
            return True
    keep = ob.data.copy()
    v0 = vol_of(ob)
    vc = abs(vol_of(cutter))
    for solver in (SOLVER, 'EXACT'):
        m = ob.modifiers.new("b", 'BOOLEAN')
        m.operation, m.object, m.solver = op, cutter, solver
        apply_mods(ob)
        v1 = vol_of(ob)
        ok = len(ob.data.polygons) > 0 and v1 > 0 and {
            'UNION': v0 - 0.5 <= v1 <= v0 + vc + 0.5,
            'DIFFERENCE': v0 - vc - 0.5 <= v1 <= v0 + 0.5,
            'INTERSECT': v1 <= min(v0, vc) + 0.5}[op]
        if ok:
            bpy.data.meshes.remove(keep)
            heal(ob)
            return True
        old = ob.data
        ob.data = keep.copy()
        bpy.data.meshes.remove(old)
    bpy.data.meshes.remove(keep)
    log("  boolean %s %s on %s failed -> left unchanged" % (op, what, ob.name))
    return False


# The Golgi sat right under the membrane (it would vanish into the plain shell). Move it into the coloured core, onto
# the nearer flat face of the wedge cut (the opening faces -Y) so its stacked section shows there, at the spot where it
# overlaps no other organelle -> it stays one clean piece.
A_OPEN = -90.0
g_old = OBJ["T_Golgi"]
GV = [v.co.copy() for v in g_old.data.vertices]
gc = sum(GV, Vector()) / len(GV)
gaz = math.degrees(math.atan2(gc.y - T_C_S.y, gc.x - T_C_S.x))
plane_az = A_OPEN + 50 if abs((gaz - (A_OPEN + 50) + 180) % 360 - 180) < abs((gaz - (A_OPEN - 50) + 180) % 360 - 180) else A_OPEN - 50
u_in = Vector((math.cos(math.radians(plane_az)), math.sin(math.radians(plane_az)), 0.0))   # along the face, outwards
n_az = math.radians(plane_az - 90 if plane_az > A_OPEN else plane_az + 90)
n_out = Vector((math.cos(n_az), math.sin(n_az), 0.0))     # from the solid into the opening
sdr = [(v - gc).dot(n_out) for v in GV]
s_off = -(max(sdr) - 0.45 * (max(sdr) - min(sdr)))      # 45 % of the stack reaches into the opening (cut away)
G_SAMPLE = GV[::max(1, len(GV) // 600)]
OTHERS = [n for n in sorted(OBJ) if n.startswith("T_") and n not in
          ("T_Golgi", "T_Cell_Body", "T_Cell_Cytoplasm", "T_Inclusions", "T_Nucleolus")]
o_trees = {}
for n in OTHERS:
    vs = [v.co for v in OBJ[n].data.vertices]
    lo = Vector([min(v[k] for v in vs) for k in range(3)])
    hi = Vector([max(v[k] for v in vs) for k in range(3)])
    o_trees[n] = (BVHTree.FromObject(OBJ[n], dg()), lo, hi, [v.copy() for v in vs[::max(1, len(vs) // 4000)]])
g_tree = BVHTree.FromObject(g_old, dg())
g_lo = Vector([min(v[k] for v in GV) for k in range(3)])
g_hi = Vector([max(v[k] for v in GV) for k in range(3)])


def inside(tree, q):
    loc, nrm, i, d = tree.find_nearest(q)
    return loc is not None and (q - loc).dot(nrm) < 0


def clash(sh):
    hits = {}
    for n, (t, lo, hi, samp) in o_trees.items():
        if (g_hi + sh).x < lo.x or (g_lo + sh).x > hi.x or (g_hi + sh).y < lo.y or (g_lo + sh).y > hi.y or \
           (g_hi + sh).z < lo.z or (g_lo + sh).z > hi.z:
            continue
        c = sum(1 for v in G_SAMPLE if (v + sh - T_C_S).dot(n_out) < 0 and inside(t, v + sh))
        c += sum(1 for v in samp if (v - T_C_S).dot(n_out) < 0 and inside(g_tree, v - sh))
        if c:
            hits[n] = c
    return hits


best = None
for r in range(6, 50, 2):
    for dz in range(-36, 37, 3):
        target = T_C_S + u_in * r + Vector((0, 0, dz)) + n_out * s_off
        sh = target - gc
        if max(efac(v + sh) for v in G_SAMPLE) > T_CORE_F - 0.02:
            continue
        h = clash(sh)
        score = sum(h.values()) * 100 + sh.length * 0.01
        if best is None or score < best[0]:
            best = (score, sh, h)
sh = best[1]
log("  Golgi: moved %.1f mm onto the cut face, clashes %s" % (sh.length, best[2] or "none"))
g_new = dup(g_old, "T_Golgi_new")
g_new.data.transform(Matrix.Translation(sh))
g_new.data.update()
sboolean(g_new, cell, 'INTERSECT', "cut face")            # flush with the cut faces
sboolean(g_new, core_ell, 'INTERSECT', "core")
for n in best[2]:                                         # anything it still touches makes room for it
    sboolean(OBJ[n], g_new, 'DIFFERENCE', "Golgi room")
    log("  %s makes room for the Golgi" % n)

boolean(cell, core_clr)
for side, (lo, hi) in (("Lower", (-999, T_C_S.z)), ("Upper", (T_C_S.z, 999))):
    h = dup(cell, "T_Shell_" + side)
    t_coll.objects.link(h) if h.name not in t_coll.objects else None
    cut = box("tsh", (-999, -999, lo), (999, 999, hi))
    boolean(h, cut, 'INTERSECT')
    kill(cut)
    OBJ[h.name] = h
kill(cell)
for n in ("T_Cell_Body", "T_Inclusions", "T_Golgi"):      # inclusions sat in the membrane: now solid shell
    kill(OBJ.pop(n))
g_new.name = g_new.data.name = "T_Golgi"
OBJ["T_Golgi"] = g_new
sboolean(OBJ["T_Cell_Cytoplasm"], g_new, "DIFFERENCE", "Golgi socket")   # its new socket in the gel
for n in sorted(OBJ):
    if n.startswith("T_") and not n.startswith("T_Shell_"):
        o = OBJ[n]
        far = max(math.sqrt(((v.co.x - T_C_S.x) / T_RX_S) ** 2 + ((v.co.y - T_C_S.y) / T_RX_S) ** 2 +
                            ((v.co.z - T_C_S.z) / T_RZ_S) ** 2) for v in o.data.vertices)
        if far > T_CORE_F - 0.002:
            boolean(o, core_ell, 'INTERSECT')
            log("  trimmed %s to the core (reached %.3f)" % (n, far))
        if len(o.data.polygons) < 4:
            kill(OBJ.pop(n))
log("T cell: core factor %.2f, shell parts %s" % (T_CORE_F, [n for n in OBJ if n.startswith("T_Shell_")]))
