"""Roof shells: hip / crown / gable / half-hip roofs over rectangles, plus eaves trims, ridges, dormers."""
import bmesh, math
from mathutils import Vector, Matrix
from . import geom as G

SIDES = ('xlo', 'xhi', 'ylo', 'yhi')
GABLE_PROUD = 0.012   # gable faces stand 12 mm proud of the wall below (avoids coincident faces)

class RoofSpec:
    def __init__(self, name, x0, y0, x1, y1, eave, pitch, ends=None, cap=None, overhang=0.35,
                 thick=0.28, gable_mat='render', pitch_end=None, roof_mat='tile', ridge_mat=None):
        self.name = name; self.r = (x0, y0, x1, y1); self.e = eave
        self.t = math.tan(math.radians(pitch)); self.a = math.radians(pitch)
        self.te = math.tan(math.radians(pitch_end)) if pitch_end else self.t
        self.ends = {s: 'hip' for s in SIDES}; self.ends.update(ends or {})
        self.roof_mat = roof_mat; self.ridge_mat = ridge_mat or roof_mat
        self.cap = cap; self.o = overhang; self.th = thick; self.gable_mat = gable_mat
        W = x1 - x0; L = y1 - y0
        self.ridge_axis = 'y' if L >= W else 'x'
        self.short = min(W, L)
        self.zr = eave + self.short / 2 * self.t

    def slope_t(self, s):
        long_sides = ('xlo', 'xhi') if self.ridge_axis == 'y' else ('ylo', 'yhi')
        return self.t if s in long_sides else self.te

    def inset(self, s, z):
        """Horizontal inset of the outer roof surface on side s at height z (negative = overhang)."""
        mode = self.ends[s]; t = self.slope_t(s)
        if mode == 'hip': return (z - self.e) / t
        if mode == 'gable': return -GABLE_PROUD
        if isinstance(mode, tuple) and mode[0] == 'halfhip':
            zb = mode[1]
            return -GABLE_PROUD if z <= zb else (z - zb) / t
        raise ValueError(mode)

    def levels(self):
        zt = self.zr if self.cap is None else min(self.cap, self.zr)
        zs = {self.e - self.o * self.t, self.e, zt}
        for s in SIDES:
            m = self.ends[s]
            if isinstance(m, tuple) and m[1] < zt: zs.add(m[1])
        return sorted(z for z in zs if z <= zt + 1e-9), zt

def _ring(spec, z, extra=0.0, base=False):
    x0, y0, x1, y1 = spec.r
    W, L = x1 - x0, y1 - y0
    d = {}
    for s in SIDES:
        v = spec.inset(s, z)
        if base and spec.ends[s] != 'gable' and not (isinstance(spec.ends[s], tuple) and z <= spec.ends[s][1]):
            v = -spec.o if z <= spec.e else v
        elif base: v = -GABLE_PROUD
        d[s] = v + extra
    # clamp so opposite sides never cross
    hx = W / 2 - 0.004; hy = L / 2 - 0.004
    d['xlo'] = min(d['xlo'], hx); d['xhi'] = min(d['xhi'], hx)
    d['ylo'] = min(d['ylo'], hy); d['yhi'] = min(d['yhi'], hy)
    return [(x0 + d['xlo'], y0 + d['ylo'], z), (x1 - d['xhi'], y0 + d['ylo'], z),
            (x1 - d['xhi'], y1 - d['yhi'], z), (x0 + d['xlo'], y1 - d['yhi'], z)]

def build_roof(spec, mats, coll, trims=True):
    """Return roof shell object. mats: dict with tile, render/brick, white(soffit), ceiling."""
    zl, zt = spec.levels()
    zb = zl[0]
    # outer rings: base ring includes overhang (hip sides) / flush (gables)
    outer = []
    for z in zl:
        if z == zb:
            outer.append(_ring(spec, z, base=True))
        else:
            outer.append(_ring(spec, z))
    D = spec.th / math.sin(spec.a)
    zin_top = zt - spec.th
    zin = [z for z in zl if z < zin_top - 1e-6] + [zin_top]
    inner = []
    for z in zin:
        if z == zb:
            r = _ring(spec, z, base=True)
            # inner base ring sits a horizontal D inside the outer base on sloped sides, th on gables
            x0, y0, x1, y1 = r[0][0], r[0][1], r[2][0], r[2][1]
            def dd(s):
                m = spec.ends[s]
                return spec.th if (m == 'gable' or (isinstance(m, tuple) and z <= m[1])) else D + spec.o * 0 
            inner.append([(x0 + dd('xlo'), y0 + dd('ylo'), z), (x1 - dd('xhi'), y0 + dd('ylo'), z),
                          (x1 - dd('xhi'), y1 - dd('yhi'), z), (x0 + dd('xlo'), y1 - dd('yhi'), z)])
        else:
            x0, y0, x1, y1 = spec.r
            ring = _ring(spec, z)
            def dd(s):
                m = spec.ends[s]
                return spec.th if (m == 'gable' or (isinstance(m, tuple) and z <= m[1])) else D
            rx0 = ring[0][0] + dd('xlo'); rx1 = ring[1][0] - dd('xhi')
            ry0 = ring[0][1] + dd('ylo'); ry1 = ring[2][1] - dd('yhi')
            if rx1 - rx0 < 0.01: c = (rx0 + rx1) / 2; rx0, rx1 = c - 0.004, c + 0.004
            if ry1 - ry0 < 0.01: c = (ry0 + ry1) / 2; ry0, ry1 = c - 0.004, c + 0.004
            inner.append([(rx0, ry0, z), (rx1, ry0, z), (rx1, ry1, z), (rx0, ry1, z)])
    # inner base must be inside the overhang: correct so the soffit is horizontal annulus
    bm = bmesh.new()
    TILE, GAB, SOFF, CEIL, FLAT = 0, 1, 2, 3, 4
    ov = [[bm.verts.new(p) for p in ring] for ring in outer]
    iv = [[bm.verts.new(p) for p in ring] for ring in inner]
    side_of_edge = ['ylo', 'xhi', 'yhi', 'xlo']   # ring edge i (corner i -> i+1)
    def is_vertical(s, za, zb_):
        m = spec.ends[s]
        if m == 'gable': return True
        if isinstance(m, tuple) and zb_ <= m[1] + 1e-6: return True
        return False
    for k in range(len(ov) - 1):
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new([ov[k][i], ov[k][j], ov[k + 1][j], ov[k + 1][i]])
            f.material_index = GAB if is_vertical(side_of_edge[i], zl[k], zl[k + 1]) else TILE
    top = bm.faces.new(ov[-1]); top.material_index = FLAT if spec.cap and spec.cap < spec.zr - 0.01 else TILE
    for k in range(len(iv) - 1):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([iv[k][j], iv[k][i], iv[k + 1][i], iv[k + 1][j]]).material_index = CEIL
    bm.faces.new(iv[-1][::-1]).material_index = CEIL
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new([ov[0][j], ov[0][i], iv[0][i], iv[0][j]]).material_index = SOFF
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = G.obj_from_bm(bm, 'Roof_' + spec.name, coll,
                       [mats[spec.roof_mat], mats[spec.gable_mat], mats['white'], mats['ceiling'], mats['lead'] if spec.roof_mat == 'tile' else mats[spec.roof_mat]])
    if trims: build_trims(spec, outer, zl, mats, coll)
    return ob

def beam(bm, p0, p1, w, h, mi=0, up=Vector((0, 0, 1))):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0; L = d.length
    if L < 1e-6: return
    x = d / L
    zax = up - x * up.dot(x)
    if zax.length < 1e-6: zax = Vector((1, 0, 0)) - x * x.x
    zax.normalize(); y = zax.cross(x)
    M = Matrix(((x.x, y.x, zax.x, p0.x), (x.y, y.y, zax.y, p0.y), (x.z, y.z, zax.z, p0.z), (0, 0, 0, 1)))
    pts = [(0, -w / 2, -h / 2), (L, -w / 2, -h / 2), (L, w / 2, -h / 2), (0, w / 2, -h / 2),
           (0, -w / 2, h / 2), (L, -w / 2, h / 2), (L, w / 2, h / 2), (0, w / 2, h / 2)]
    v = [bm.verts.new(M @ Vector(p)) for p in pts]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in f]).material_index = mi

def tube(bm, p0, p1, r, mi=0, seg=10, half=False):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length
    if L < 1e-6: return
    x = d / L
    up = Vector((0, 0, 1)) if abs(x.z) < 0.9 else Vector((1, 0, 0))
    a = (up - x * up.dot(x)).normalized(); b = x.cross(a)
    n = seg
    angs = [math.pi + math.pi * i / (n - 1) for i in range(n)] if half else [2 * math.pi * i / n for i in range(n)]
    r0 = [bm.verts.new(p0 + (a * math.sin(t) + b * math.cos(t)) * r) for t in angs]
    r1 = [bm.verts.new(p1 + (a * math.sin(t) + b * math.cos(t)) * r) for t in angs]
    m = n if not half else n - 1
    for i in range(m):
        j = (i + 1) % n
        bm.faces.new([r0[i], r0[j], r1[j], r1[i]]).material_index = mi
    if not half:
        bm.faces.new(r0[::-1]).material_index = mi; bm.faces.new(r1).material_index = mi

def build_trims(spec, outer, zl, mats, coll):
    """Fascias + gutters on eaves edges, ridge/hip tiles, bargeboards on gables."""
    bm = bmesh.new()
    FASC, GUT, RIDGE = 0, 1, 2
    side_of_edge = ['ylo', 'xhi', 'yhi', 'xlo']
    base = outer[0]
    for i in range(4):
        j = (i + 1) % 4
        s = side_of_edge[i]
        p0, p1 = Vector(base[i]), Vector(base[j])
        mode = spec.ends[s]
        if mode == 'gable' or isinstance(mode, tuple):
            continue
        n = Vector((p1.y - p0.y, -(p1.x - p0.x), 0)).normalized()   # outward (ring is CCW)
        # fascia board 0.22 high hanging just below roof edge
        f0 = p0 + n * 0.012 + Vector((0, 0, -0.11)); f1 = p1 + n * 0.012 + Vector((0, 0, -0.11))
        beam(bm, f0, f1, 0.025, 0.22, FASC)
        g0 = p0 + n * 0.09 + Vector((0, 0, -0.07)); g1 = p1 + n * 0.09 + Vector((0, 0, -0.07))
        tube(bm, g0, g1, 0.06, GUT, seg=9, half=True)
    # ridge & hip tiles along the sloping corner edges and top ridge
    for k in range(len(outer) - 1):
        for i in range(4):
            p0, p1 = Vector(outer[k][i]), Vector(outer[k + 1][i])
            if abs(p0.x - p1.x) + abs(p0.y - p1.y) < 1e-4: continue      # vertical gable corner
            tube(bm, p0 + Vector((0, 0, 0.03)), p1 + Vector((0, 0, 0.03)), 0.075, RIDGE, seg=8, half=False)
    top = outer[-1]
    for i in range(4):
        j = (i + 1) % 4
        p0, p1 = Vector(top[i]), Vector(top[j])
        if (p1 - p0).length > 0.05:
            tube(bm, p0 + Vector((0, 0, 0.03)), p1 + Vector((0, 0, 0.03)), 0.075, RIDGE, seg=8)
    # bargeboards on gable/half-hip edges
    for i in range(4):
        j = (i + 1) % 4
        s = side_of_edge[i]
        mode = spec.ends[s]
        if mode == 'hip': continue
        # walk the gable outline: corners i and j of each level where vertical
        n = Vector((outer[0][j][1] - outer[0][i][1], -(outer[0][j][0] - outer[0][i][0]), 0)).normalized()
        zlim = spec.zr if mode == 'gable' else mode[1]
        pts_i = [Vector(r[i]) for r, z in zip(outer, zl) if z <= zlim + 1e-6]
        pts_j = [Vector(r[j]) for r, z in zip(outer, zl) if z <= zlim + 1e-6]
        for pts in (pts_i, pts_j):
            for a, b in zip(pts, pts[1:]):
                if abs(a.z - b.z) < 1e-6: continue
                if (Vector((a.x, a.y)) - Vector((b.x, b.y))).length < 1e-4: continue
                beam(bm, a + n * 0.05 - Vector((0, 0, 0.12)), b + n * 0.05 - Vector((0, 0, 0.12)), 0.04, 0.25, FASC)
        # gable ridge line along the top (for a full gable)
        if mode == 'gable':
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return G.obj_from_bm(bm, 'RoofTrim_' + spec.name, coll, [mats['white'], mats['black'], mats[spec.ridge_mat]])


# ============================================================================ dormers & rooflights
def side_frame(spec, s):
    """Matrix mapping local (u, n, z) -> world. u = world coordinate along the side, n = distance inward
    from the wall line, z = absolute height."""
    x0, y0, x1, y1 = spec.r
    if s == 'xlo': return Matrix(((0, 1, 0, x0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    if s == 'xhi': return Matrix(((0, -1, 0, x1), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    if s == 'ylo': return Matrix(((1, 0, 0, 0), (0, 1, 0, y0), (0, 0, 1, 0), (0, 0, 0, 1)))
    if s == 'yhi': return Matrix(((1, 0, 0, 0), (0, -1, 0, y1), (0, 0, 1, 0), (0, 0, 0, 1)))

def _bx(bm, M, u0, n0, z0, u1, n1, z1, mi):
    p = [M @ Vector(v) for v in [(u0, n0, z0), (u1, n0, z0), (u1, n1, z0), (u0, n1, z0),
                                 (u0, n0, z1), (u1, n0, z1), (u1, n1, z1), (u0, n1, z1)]]
    v = [bm.verts.new(x) for x in p]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in f]).material_index = mi

def build_dormer(name, spec, s, a, b, sill, win_h, mats, coll, roof_ob=None, extra_cut=(),
                 roof_style='hip', cheek='lead', panes=(2, 3), face_extra=0.0, dpitch=24.0, alcove=None):
    """alcove=(floor_z, n_knee): the room runs on into the dormer as a full-height plastered alcove with a
    carpeted floor and a wall under the window (pano 19), instead of a hole in the knee wall."""
    """Dormer on side s of roof spec spanning world u = a..b. Returns (object, cutter-bounds-world)."""
    from .openings import _glazed, J, GL
    M = side_frame(spec, s)
    t = spec.slope_t(s)
    W = b - a
    zb = sill - 0.22
    nf = max(0.05, (zb - spec.e) / t) + face_extra
    zt = sill + win_h + 0.16
    nr = (zt + 0.25 - spec.e) / t
    nback = nr + 0.35
    bm = bmesh.new()
    CH, GLS, JN, WHITE, LEAD = 0, 1, 2, 3, 4          # glass must be slot 1: _glazed() writes openings.GL (=1)
    fd = 0.10
    # cheeks (lead clad, inner faces get painted by separate thin boxes)
    _bx(bm, M, a, nf, zb, a + 0.09, nback - 0.06, zt, CH)
    _bx(bm, M, b - 0.09, nf, zb, b, nback - 0.06, zt, CH)
    _bx(bm, M, a, nback - 0.06, zb, a + 0.09, nback, zt, WHITE)      # inner ends are plastered (pano 19)
    _bx(bm, M, b - 0.09, nback - 0.06, zb, b, nback, zt, WHITE)
    _bx(bm, M, a + 0.09, nf + 0.03, zb, a + 0.106, nback, zt - 0.05, WHITE)     # lining proud of the roof cut (u=a+0.10)
    _bx(bm, M, b - 0.106, nf + 0.03, zb, b - 0.09, nback, zt - 0.05, WHITE)
    if alcove:
        fz, nk = alcove
        _bx(bm, M, a + 0.10, nf, fz - 0.02, b - 0.10, nk, fz + 0.005, 5)                 # alcove floor (carpet)
        _bx(bm, M, a + 0.10, nf, fz, b - 0.10, nf + 0.14, sill - 0.002, WHITE)            # wall under the window
        _bx(bm, M, a + 0.04, nf, fz, a + 0.106, nk, zb + 0.03, WHITE)                    # alcove side walls
        _bx(bm, M, b - 0.106, nf, fz, b - 0.04, nk, zb + 0.03, WHITE)
        _bx(bm, M, a + 0.12, nf + 0.10, sill - 0.03, b - 0.12, nf + 0.20, sill, WHITE)       # internal window board
    # face: posts, apron, head
    wu0, wu1 = a + 0.14, b - 0.14
    _bx(bm, M, a, nf, zb, wu0, nf + fd, zt, CH)
    _bx(bm, M, wu1, nf, zb, b, nf + fd, zt, CH)
    _bx(bm, M, wu0, nf, zb, wu1, nf + fd, sill, CH)
    _bx(bm, M, wu0, nf, sill + win_h, wu1, nf + fd, zt, CH)
    # lead apron flashing dressed onto the tiles
    _bx(bm, M, a - 0.08, nf - 0.14, zb - 0.02 - 0.14 * t, b + 0.08, nf + 0.02, zb + 0.02, LEAD)
    # window: frame + 2 casements
    _bx(bm, M, wu0, nf + 0.01, sill, wu0 + 0.06, nf + 0.08, sill + win_h, JN)
    _bx(bm, M, wu1 - 0.06, nf + 0.01, sill, wu1, nf + 0.08, sill + win_h, JN)
    _bx(bm, M, wu0, nf + 0.01, sill, wu1, nf + 0.08, sill + 0.06, JN)
    _bx(bm, M, wu0, nf + 0.01, sill + win_h - 0.06, wu1, nf + 0.08, sill + win_h, JN)
    mid = (wu0 + wu1) / 2
    _bx(bm, M, mid - 0.03, nf + 0.01, sill, mid + 0.03, nf + 0.08, sill + win_h, JN)
    for (u0, u1) in ((wu0 + 0.06, mid - 0.03), (mid + 0.03, wu1 - 0.06)):
        _glazed(bm, M, u0, u1, sill + 0.06, sill + win_h - 0.06, nf + 0.015, 0.055, panes[0] // 2 or 1, panes[1], JN)
    # external sill
    _bx(bm, M, wu0 - 0.04, nf - 0.05, sill - 0.05, wu1 + 0.04, nf + 0.02, sill, WHITE)
    # roof
    ov = 0.10
    if roof_style == 'segment':
        rise = min(0.22, W * 0.12); n = 14
        R = (rise ** 2 + (W / 2 + ov) ** 2) / (2 * rise)
        cu = (a + b) / 2; cz = zt + rise - R
        pts = []
        for i in range(n + 1):
            u = a - ov + (W + 2 * ov) * i / n
            z = cz + math.sqrt(max(R * R - (u - cu) ** 2, 0))
            pts.append((u, z))
        for th, mi in ((0.06, LEAD),):
            for i in range(n):
                (u0, z0), (u1, z1) = pts[i], pts[i + 1]
                vs = [M @ Vector(p) for p in [(u0, nf - ov, z0), (u1, nf - ov, z1), (u1, nback, z1), (u0, nback, z0),
                                             (u0, nf - ov, z0 - th), (u1, nf - ov, z1 - th), (u1, nback, z1 - th), (u0, nback, z0 - th)]]
                v = [bm.verts.new(x) for x in vs]
                for f in [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (2, 6, 7, 3)]:
                    bm.faces.new([v[k] for k in f]).material_index = mi
                if i == 0: bm.faces.new([v[0], v[3], v[7], v[4]]).material_index = mi
                if i == n - 1: bm.faces.new([v[1], v[5], v[6], v[2]]).material_index = mi
        # gable infill under the curve at the front (lead fascia)
        for i in range(n):
            (u0, z0), (u1, z1) = pts[i], pts[i + 1]
            if u1 < a or u0 > b: continue
            u0c, u1c = max(u0, a), min(u1, b)
            _bx(bm, M, u0c, nf - 0.02, zt, u1c, nf + fd, min(z0, z1) - 0.05, LEAD) if min(z0, z1) - 0.05 > zt else None
    elif roof_style == 'hip':
        # built as a closed solid in its own mesh, then trimmed by the main roof's inner volume so its back
        # does not poke through the bedroom ceiling (pano 19)
        hh = (W / 2 + ov) * math.tan(math.radians(dpitch))
        ring0 = [(a - ov, nf - ov, zt), (b + ov, nf - ov, zt), (b + ov, nback, zt), (a - ov, nback, zt)]
        ring1 = [((a + b) / 2, nf - ov + W / 2 + ov, zt + hh)] * 2 + [((a + b) / 2, nback, zt + hh)] * 2
        bmr = bmesh.new()
        v0 = [bmr.verts.new(M @ Vector(p)) for p in ring0]
        apex = bmr.verts.new(M @ Vector(ring1[0])); back = bmr.verts.new(M @ Vector(ring1[2]))
        bmr.faces.new([v0[0], v0[1], apex]).material_index = 0
        bmr.faces.new([v0[1], v0[2], back, apex]).material_index = 0
        bmr.faces.new([v0[3], v0[0], apex, back]).material_index = 0
        bmr.faces.new([v0[2], v0[3], back]).material_index = 0
        bmr.faces.new([v0[0], v0[3], v0[2], v0[1]]).material_index = 1
        bmesh.ops.recalc_face_normals(bmr, faces=bmr.faces)
        rob = G.obj_from_bm(bmr, 'DormerRoof_' + name, coll, [mats['lead'], mats['white']])
        import bpy
        clip = solid_mesh(inner_spec(spec), spec.e - 1.0, 'clipd_' + name, bpy.context.scene.collection)
        for p_ in clip.data.polygons: p_.material_index = 1          # trimmed faces are plastered soffit
        G.boolean_diff(rob, [clip])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = G.obj_from_bm(bm, 'Dormer_' + name, coll, [mats[cheek], mats['glass'], mats['joinery'], mats['white'], mats['lead'], mats['carpet']])
    # cut the roof shell behind the dormer face
    if roof_ob is not None:
        bmc = bmesh.new()
        _bx(bmc, M, a + 0.10, nf + 0.02, (alcove[0] - 0.015) if alcove else (zb + 0.02), b - 0.10, nback - 0.05, zt - 0.03, 3)   # slot 3 = ceiling: cut faces line the opening
        bmesh.ops.recalc_face_normals(bmc, faces=bmc.faces)
        me = bpy_mesh_from(bmc, 'cut_' + name)
        import bpy
        cob = bpy.data.objects.new('cut_' + name, me); bpy.context.scene.collection.objects.link(cob)
        G.boolean_diff(roof_ob, [cob] + list(extra_cut))
    return ob, (M, a, b, nf, nback, zb, zt)

def bpy_mesh_from(bm, name):
    import bpy
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return me

def build_rooflight(name, spec, s, a, b, n0, n1, mats, coll, roof_ob=None):
    """Flush conservation rooflight on slope s spanning u=a..b and inward distance n0..n1 (horizontal)."""
    M = side_frame(spec, s); t = spec.slope_t(s)
    ang = math.atan(t)
    z = lambda n: spec.e + n * t
    bm = bmesh.new()
    # slope-aligned frame: local (u, d, h): d along slope upward, h normal
    o = M @ Vector((a, n0, z(n0)))
    du = (M.to_3x3() @ Vector((1, 0, 0))).normalized()
    dd = (M.to_3x3() @ Vector((0, math.cos(ang), math.sin(ang)))).normalized()
    dh = (M.to_3x3() @ Vector((0, -math.sin(ang), math.cos(ang)))).normalized()
    L = (n1 - n0) / math.cos(ang); Wd = b - a
    F = Matrix(((du.x, dd.x, dh.x, o.x), (du.y, dd.y, dh.y, o.y), (du.z, dd.z, dh.z, o.z), (0, 0, 0, 1)))
    BLK, GLS = 0, 1
    fw = 0.06
    _bx(bm, F, 0, 0, -0.02, fw, L, 0.07, BLK); _bx(bm, F, Wd - fw, 0, -0.02, Wd, L, 0.07, BLK)
    _bx(bm, F, 0, 0, -0.02, Wd, fw, 0.07, BLK); _bx(bm, F, 0, L - fw, -0.02, Wd, L, 0.07, BLK)
    _bx(bm, F, Wd / 2 - 0.015, fw, 0.02, Wd / 2 + 0.015, L - fw, 0.065, BLK)
    _bx(bm, F, fw, fw, 0.03, Wd - fw, L - fw, 0.04, GLS)
    _bx(bm, F, -0.05, -0.08, -0.01, Wd + 0.05, 0.0, 0.03, BLK)   # flashing
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = G.obj_from_bm(bm, 'Rooflight_' + name, coll, [mats['black'], mats['glass']])
    if roof_ob is not None:
        import bpy
        bmc = bmesh.new(); _bx(bmc, F, fw, fw, -0.6, Wd - fw, L - fw, 0.035, 3)
        bmesh.ops.recalc_face_normals(bmc, faces=bmc.faces)
        cob = bpy.data.objects.new('cut_' + name, bpy_mesh_from(bmc, 'cut_' + name)); bpy.context.scene.collection.objects.link(cob)
        G.boolean_diff(roof_ob, [cob])
    return ob


def solid_mesh(spec, zbase, name, coll):
    """Closed solid of the roof's OUTER surface extended vertically down to zbase (no overhang)."""
    zl, zt = spec.levels()
    rings = [_ring(spec, zbase)]
    for s_ in SIDES: pass
    x0, y0, x1, y1 = spec.r
    rings[0] = [(x0, y0, zbase), (x1, y0, zbase), (x1, y1, zbase), (x0, y1, zbase)]
    for z in zl:
        if z < spec.e - 1e-9: continue
        rings.append(_ring(spec, z))
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    for k in range(len(vs) - 1):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([vs[k][i], vs[k][j], vs[k + 1][j], vs[k + 1][i]])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return G.obj_from_bm(bm, name, coll)

def inner_spec(spec):
    """Spec whose outer surface is the given roof's inner (ceiling) surface."""
    import copy
    s2 = copy.copy(s2) if False else copy.copy(spec)
    s2.e = spec.e - spec.th / math.cos(spec.a)
    s2.zr = s2.e + s2.short / 2 * s2.t
    s2.cap = None if spec.cap is None else spec.cap - spec.th
    s2.o = 0.0
    return s2
