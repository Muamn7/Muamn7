# ------------------------------------------------------------------ 4c. drop organelle pieces that can never be seen
# Tested on the ASSEMBLED cells (both macrophage halves together, T-cell core inside its shell): an island of an
# organelle part is visible only if some of its surface faces open air. Hidden islands are deleted and the socket
# they leave is filled with the part that enclosed them (cytoplasm, membrane, mitochondrion ...).
# The T-cell centrioles only showed a small section on the cut face and sat mostly buried: removed as well.
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

H_EPS = 0.45                                              # > the 0.25 mm clearances, < the 0.6 mm the organelles stand proud
H_MIN_AREA = 5.0                                          # a piece showing less than 5 mm2 (a ~2 mm dot) counts as hidden
CONTAINER_ONLY = ("Macrophage_Shell_", "Macrophage_Body", "Macrophage_Cytoplasm", "T_Cell_Cytoplasm", "T_Shell_")
H_GROUPS = (("macrophage", lambda n: n.startswith(("Macrophage_", "M_"))), ("T cell", lambda n: n.startswith("T_")))


def islands_of(o):
    me = o.data
    nv = len(me.vertices)
    ne = len(me.edges)
    if nv == 0:
        return np.zeros(0, int), 0
    ed = np.empty(ne * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(-1, 2)
    g = coo_matrix((np.ones(len(ed)), (ed[:, 0], ed[:, 1])), shape=(nv, nv))
    nc, lab = connected_components(g, directed=False)
    return lab, nc


H_REPORT = []
for n in ("T_Centrioles",):
    if n in OBJ:
        tc = OBJ.pop(n)
        hold = obj_from_bm("hidden_fill", (lambda b: (b.from_mesh(tc.data), b)[1])(bmesh.new()))
        kill(tc)
        sboolean(OBJ["T_Cell_Cytoplasm"], hold, 'UNION', "centriole socket")
        kill(hold)
        H_REPORT.append("  %-26s buried -> part deleted, socket filled" % n)
for gname, pred in H_GROUPS:
    members = {n: OBJ[n] for n in OBJ if pred(n) and OBJ[n].type == 'MESH' and len(OBJ[n].data.vertices)}
    trees = {}
    for n, o in members.items():
        vs = [v.co for v in o.data.vertices]
        lo = Vector([min(v[k] for v in vs) for k in range(3)]) - Vector((1, 1, 1))
        hi = Vector([max(v[k] for v in vs) for k in range(3)]) + Vector((1, 1, 1))
        trees[n] = (BVHTree.FromObject(o, dg()), lo, hi)

    def enclosing(q):
        for n, (t, lo, hi) in trees.items():
            if lo.x <= q.x <= hi.x and lo.y <= q.y <= hi.y and lo.z <= q.z <= hi.z:
                loc, nrm, i, d = t.find_nearest(q)
                if loc is not None and (q - loc).dot(nrm) < 0:
                    return n
        return None

    fill = {}                                             # container name -> bmesh of hidden islands
    for n in sorted(members):
        if n.startswith(CONTAINER_ONLY):
            continue
        o = members[n]
        lab, nc = islands_of(o)
        if nc == 0:
            continue
        me = o.data
        npo = len(me.polygons)
        fc = np.empty(npo * 3); me.polygons.foreach_get("center", fc); fc = fc.reshape(-1, 3)
        fn = np.empty(npo * 3); me.polygons.foreach_get("normal", fn); fn = fn.reshape(-1, 3)
        fa = np.empty(npo); me.polygons.foreach_get("area", fa)
        ls = np.empty(npo, dtype=np.int64); me.polygons.foreach_get("loop_start", ls)
        lv = np.empty(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", lv)
        flab = lab[lv[ls]]
        order = np.argsort(flab, kind="stable")
        bounds = np.searchsorted(flab[order], np.arange(nc + 1))
        hidden = []
        for k in range(nc):
            idx = order[bounds[k]:bounds[k + 1]]
            if len(idx) == 0:
                continue
            smp = idx if len(idx) <= 3000 else np.random.default_rng(k).choice(idx, 3000, replace=False)
            scale = fa[idx].sum() / max(fa[smp].sum(), 1e-9)
            votes = {}
            air = 0.0
            for i in smp:
                c = enclosing(Vector(fc[i] + fn[i] * H_EPS))
                if c is None:
                    air += fa[i]
                    if air >= H_MIN_AREA:                 # surely visible
                        break
                else:
                    votes[c] = votes.get(c, 0) + fa[i]
            if air * scale < H_MIN_AREA:
                hidden.append((k, max(votes, key=votes.get) if votes else None))
        if not hidden:
            continue
        hid = {k for k, c in hidden}
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        cont = {k: c for k, c in hidden if c is not None and c != n}
        vmaps = {}
        for f in bm.faces:                                # copy each hidden island into its container's filler
            c = cont.get(lab[f.verts[0].index])
            if c is None:
                continue
            fb = fill.setdefault(c, bmesh.new())
            vm = vmaps.setdefault(c, {})
            vs_ = []
            for v in f.verts:
                if v.index not in vm:
                    vm[v.index] = fb.verts.new(v.co)
                vs_.append(vm[v.index])
            try:
                fb.faces.new(vs_)
            except ValueError:
                pass
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in range(len(bm.verts)) if lab[i] in hid], context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()
        H_REPORT.append("  %-26s hidden %4d of %4d pieces -> removed" % (n, len(hidden), nc))
        if len(me.polygons) == 0:
            kill(OBJ.pop(n))
            H_REPORT.append("  %-26s nothing visible left -> part deleted" % n)
    for c, fb in fill.items():                            # fill the empty sockets
        if c not in OBJ:
            continue
        fo = obj_from_bm("hidden_fill", fb)
        fill[c] = None
        done = sboolean(OBJ[c], fo, 'UNION', "socket fill")
        kill(fo)
        H_REPORT.append("  sockets %s in %s" % ("filled" if done else "left as closed voids", c))
log("hidden pieces (%s, %s):\n%s" % (H_GROUPS[0][0], H_GROUPS[1][0], "\n".join(H_REPORT)))
