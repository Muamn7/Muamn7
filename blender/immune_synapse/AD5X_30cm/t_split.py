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


# the Golgi sat right under the membrane: slide it inwards (towards the centre) so it stays in the coloured core
g_old = OBJ["T_Golgi"]
gc = sum((v.co for v in g_old.data.vertices), Vector()) / len(g_old.data.vertices)
for k in range(0, 60):
    t = k * 0.01
    sh = -(gc - T_C_S) * t
    if max(efac(v.co + sh) for v in g_old.data.vertices) <= T_CORE_F - 0.015:
        break
g_new = dup(g_old, "T_Golgi_new")
g_new.data.transform(Matrix.Translation(sh))
g_new.data.update()
boolean(g_new, cell, 'INTERSECT')                         # flush with the cut faces
log("  Golgi moved %.1f mm inwards" % sh.length)
tg = BVHTree.FromObject(g_new, dg())
for n in sorted(OBJ):
    if n.startswith("T_") and n not in ("T_Golgi", "T_Cell_Body", "T_Cell_Cytoplasm", "T_Inclusions"):
        if tg.overlap(BVHTree.FromObject(OBJ[n], dg())):
            boolean(g_new, OBJ[n])                        # never overlap another organelle
            log("  Golgi clear of", n)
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
boolean(OBJ["T_Cell_Cytoplasm"], g_new)                   # its new socket in the gel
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
