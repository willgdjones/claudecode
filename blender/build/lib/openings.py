"""Windows, doors and their trims, built into the wall openings cut by structure.build_walls."""
import bmesh, math
from mathutils import Matrix, Vector
from shapely.geometry import Point
from . import geom as G

class Frame:
    """Local opening frame: u along opening (0..W), w across wall (0 = inner face, T = outer face), z abs."""
    def __init__(self, inf, footprint):
        self.inf = inf
        a, b, t0, t1 = inf['a'], inf['b'], inf['t0'], inf['t1']
        self.W = b - a; self.T = t1 - t0
        mid = (a + b) / 2
        # which face is outside?
        if inf['axis'] == 'x':
            out_hi = not footprint.contains(Point(mid, t1 + 0.05))
            out_lo = not footprint.contains(Point(mid, t0 - 0.05))
        else:
            out_hi = not footprint.contains(Point(t1 + 0.05, mid))
            out_lo = not footprint.contains(Point(t0 - 0.05, mid))
        self.flip = out_lo and not out_hi      # outer face is the low side
        self.outside = out_hi or out_lo
    def M(self):
        inf = self.inf
        if inf['axis'] == 'x':
            if not self.flip:   # w -> +y from t0
                return Matrix(((1, 0, 0, inf['a']), (0, 1, 0, inf['t0']), (0, 0, 1, 0), (0, 0, 0, 1)))
            return Matrix(((1, 0, 0, inf['a']), (0, -1, 0, inf['t1']), (0, 0, 1, 0), (0, 0, 0, 1)))
        if not self.flip:       # u -> y, w -> +x from t0
            return Matrix(((0, 1, 0, inf['t0']), (1, 0, 0, inf['a']), (0, 0, 1, 0), (0, 0, 0, 1)))
        return Matrix(((0, -1, 0, inf['t1']), (1, 0, 0, inf['a']), (0, 0, 1, 0), (0, 0, 0, 1)))

def _box(bm, M, u0, w0, z0, u1, w1, z1, mi):
    p = [M @ Vector(v) for v in [(u0, w0, z0), (u1, w0, z0), (u1, w1, z0), (u0, w1, z0),
                                 (u0, w0, z1), (u1, w0, z1), (u1, w1, z1), (u0, w1, z1)]]
    v = [bm.verts.new(x) for x in p]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in f]).material_index = mi

# material slot indices used by every opening object
J, GL, ST, WH, TB, AL, BK, LD, CHR = range(9)

def _glazed(bm, M, u0, u1, z0, z1, wf, dep, cols, rows, mi_frame, sash=0.055, bar=0.022):
    """Sash frame + glazing bars + glass between u0..u1, z0..z1 at depth wf..wf+dep."""
    _box(bm, M, u0, wf, z0, u1, wf + dep, z0 + sash, mi_frame)
    _box(bm, M, u0, wf, z1 - sash, u1, wf + dep, z1, mi_frame)
    _box(bm, M, u0, wf, z0 + sash, u0 + sash, wf + dep, z1 - sash, mi_frame)
    _box(bm, M, u1 - sash, wf, z0 + sash, u1, wf + dep, z1 - sash, mi_frame)
    iu0, iu1, iz0, iz1 = u0 + sash, u1 - sash, z0 + sash, z1 - sash
    gm = wf + dep / 2
    _box(bm, M, iu0, gm - 0.004, iz0, iu1, gm + 0.004, iz1, GL)
    for c in range(1, cols):
        u = iu0 + (iu1 - iu0) * c / cols
        _box(bm, M, u - bar / 2, wf + 0.005, iz0, u + bar / 2, wf + dep - 0.005, iz1, mi_frame)
    for r in range(1, rows):
        z = iz0 + (iz1 - iz0) * r / rows
        _box(bm, M, iu0, wf + 0.005, z - bar / 2, iu1, wf + dep - 0.005, z + bar / 2, mi_frame)

def _panel_leaf(bm, M, u0, u1, z0, z1, w0, th, mi, layout='4panel'):
    _box(bm, M, u0, w0, z0, u1, w0 + th, z1, mi)
    W = u1 - u0; H = z1 - z0
    st = 0.11; rail_b = 0.2; rail_m = 0.16; rail_t = 0.11
    if layout == '4panel':
        mid = z0 + H * 0.42
        pans = [(u0 + st, z0 + rail_b, u0 + W / 2 - 0.05, mid - rail_m / 2),
                (u0 + W / 2 + 0.05, z0 + rail_b, u1 - st, mid - rail_m / 2),
                (u0 + st, mid + rail_m / 2, u0 + W / 2 - 0.05, z1 - rail_t),
                (u0 + W / 2 + 0.05, mid + rail_m / 2, u1 - st, z1 - rail_t)]
    else:
        pans = [(u0 + st, z0 + rail_b, u1 - st, z1 - rail_t)]
    for (a, b_, c, d) in pans:
        # raised panel moulding both faces
        _box(bm, M, a, w0 - 0.006, b_, c, w0 + 0.0, d, mi)
        _box(bm, M, a, w0 + th, b_, c, w0 + th + 0.006, d, mi)
        _box(bm, M, a + 0.03, w0 - 0.011, b_ + 0.03, c - 0.03, w0 - 0.006, d - 0.03, mi)
        _box(bm, M, a + 0.03, w0 + th + 0.006, b_ + 0.03, c - 0.03, w0 + th + 0.011, d - 0.03, mi)

def _lining_and_architrave(bm, M, W, T, z0, ze, mi, both=True, arch_w=0.07):
    t = 0.025
    _box(bm, M, 0, 0, z0, t, T, ze, mi); _box(bm, M, W - t, 0, z0, W, T, ze, mi)
    _box(bm, M, 0, 0, ze - t, W, T, ze, mi)
    sides = [(-0.018, 0.0)] + ([(T, T + 0.018)] if both else [])
    for (w0, w1) in sides:
        _box(bm, M, -arch_w, w0, z0, 0.0, w1, ze + arch_w, mi)
        _box(bm, M, W, w0, z0, W + arch_w, w1, ze + arch_w, mi)
        _box(bm, M, -arch_w, w0, ze, W + arch_w, w1, ze + arch_w, mi)

def build_opening(inf, footprint, mats, coll, interior_open=False):
    o = inf['o']; k = o['kind']
    F = Frame(inf, footprint); M = F.M(); W, T = F.W, F.T
    zs, ze, z0 = inf['zs'], inf['ze'], inf['z0']
    bm = bmesh.new()
    ext = inf['ext']
    frame_w = 0.065; fd = 0.09                 # frame width, depth
    wf = T - 0.10 - fd if ext else T / 2 - fd / 2   # frame inner plane (w)
    if k == 'screen':
        # full-height fixed glazed screen (double-height hall): heavy mullions + transoms
        _box(bm, M, 0, wf, zs, frame_w, wf + fd, ze, J); _box(bm, M, W - frame_w, wf, zs, W, wf + fd, ze, J)
        _box(bm, M, 0, wf, zs, W, wf + fd, zs + frame_w, J); _box(bm, M, 0, wf, ze - frame_w, W, wf + fd, ze, J)
        n = max(2, round(W / 0.72)); mw = 0.07
        sw = (W - 2 * frame_w - mw * (n - 1)) / n
        for i in range(1, n):
            u = frame_w + i * sw + (i - 1) * mw
            _box(bm, M, u, wf, zs, u + mw, wf + fd, ze, J)
        for zt in o.get('transoms', ()):
            _box(bm, M, frame_w, wf, z0 + zt - 0.035, W - frame_w, wf + fd, z0 + zt + 0.035, J)
        _box(bm, M, frame_w, wf + fd / 2 - 0.004, zs + frame_w, W - frame_w, wf + fd / 2 + 0.004, ze - frame_w, GL)
        if ext and zs <= z0 + 0.05:
            _box(bm, M, -0.05, wf + fd - 0.01, z0 - 0.06, W + 0.05, T + 0.05, z0 + 0.01, ST)
    elif k == 'window':
        # outer frame
        _box(bm, M, 0, wf, zs, frame_w, wf + fd, ze, J); _box(bm, M, W - frame_w, wf, zs, W, wf + fd, ze, J)
        _box(bm, M, 0, wf, zs, W, wf + fd, zs + frame_w, J); _box(bm, M, 0, wf, ze - frame_w, W, wf + fd, ze, J)
        n = max(1, min(4, round(W / 0.55)))
        H = ze - zs
        transom = ze - 0.45 if H > 1.15 else None
        iu0, iu1 = frame_w, W - frame_w
        mull = 0.06
        sw = (iu1 - iu0 - mull * (n - 1)) / n
        for i in range(1, n):
            u = iu0 + i * sw + (i - 1) * mull
            _box(bm, M, u, wf, zs + frame_w, u + mull, wf + fd, ze - frame_w, J)
        if transom: _box(bm, M, iu0, wf, transom - 0.035, iu1, wf + fd, transom + 0.035, J)
        for i in range(n):
            u0 = iu0 + i * (sw + mull); u1 = u0 + sw
            low_top = transom - 0.035 if transom else ze - frame_w
            rows = 2 if (low_top - zs) > 0.8 else 1
            cols = 2 if sw > 0.42 else 1
            _glazed(bm, M, u0, u1, zs + frame_w, low_top, wf + 0.01, 0.06, cols, rows, J)
            if transom:
                _glazed(bm, M, u0, u1, transom + 0.035, ze - frame_w, wf + 0.01, 0.06, cols, 1, J)
        if ext:
            # stone sill outside, oak/painted board inside
            _box(bm, M, -0.06, wf + fd - 0.01, zs - 0.07, W + 0.06, T + 0.06, zs + 0.005, ST)
            _box(bm, M, -0.04, -0.025, zs - 0.03, W + 0.04, wf + 0.01, zs, WH)
            # stone head (lintel) on rendered/brick facade
            _box(bm, M, -0.06, T - 0.01, ze, W + 0.06, T + 0.015, ze + 0.17, ST) if o.get('head_stone', True) else None
    elif k == 'recess':
        t = 0.02
        _box(bm, M, 0, 0, zs, t, T, ze, WH); _box(bm, M, W - t, 0, zs, W, T, ze, WH)
        _box(bm, M, 0, -0.01, zs - 0.03, W, T, zs, WH)
    elif k in ('door', 'double', 'cupboard', 'slider', 'arch'):
        _lining_and_architrave(bm, M, W, T, z0, ze, WH)
        if k != 'arch':
            leaves = 1 if k in ('door', 'slider') else 2
            lw = (W - 0.05 - 0.004 * (leaves - 1)) / leaves
            hinge_side, ang = o.get('swing', ('a', 80.0))
            if k in ('cupboard', 'slider'): ang = 0.0
            for i in range(leaves):
                u0 = 0.025 + i * (lw + 0.004)
                # hinge: leaf 0 at u=0.025 (or the far jamb if hinge_side == 'b'); leaf 1 always far jamb
                far = (i == 1) or (leaves == 1 and hinge_side == 'b')
                hu = u0 + lw if far else u0
                a = math.radians(ang if far else -ang)
                R = (Matrix.Translation((hu, T / 2, 0)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((-hu, -T / 2, 0)))
                ML = M @ R
                if o.get('glazed'):
                    _glazed(bm, ML, u0, u0 + lw, z0 + 0.005, ze - 0.028, T / 2 - 0.02, 0.04, 2, 4, WH, sash=0.1, bar=0.025)
                else:
                    _panel_leaf(bm, ML, u0, u0 + lw, z0 + 0.005, ze - 0.028, T / 2 - 0.02, 0.04, WH)
                # lever handle on both faces near the free edge
                fu = u0 + 0.07 if far else u0 + lw - 0.07
                for wv, d in ((T / 2 - 0.02, -1), (T / 2 + 0.02, 1)):
                    _box(bm, ML, fu - 0.02, wv + d * 0.0, z0 + 1.0, fu + 0.02, wv + d * 0.012, z0 + 1.06, CHR)
                    _box(bm, ML, fu - (0.12 if not far else -0.0), wv + d * 0.045, z0 + 1.02, fu + (0.0 if not far else 0.12), wv + d * 0.06, z0 + 1.04, CHR)
                    _box(bm, ML, fu - 0.008, wv + d * 0.012, z0 + 1.02, fu + 0.008, wv + d * 0.06, z0 + 1.04, CHR)
    elif k in ('french', 'extdoor', 'frontdoor', 'garage', 'bifold'):
        _box(bm, M, 0, wf, z0, frame_w, wf + fd, ze, J); _box(bm, M, W - frame_w, wf, z0, W, wf + fd, ze, J)
        _box(bm, M, 0, wf, ze - frame_w, W, wf + fd, ze, J)
        _box(bm, M, 0, wf, z0 - 0.02, W, wf + fd + 0.03, z0 + 0.02, ST if ext else J)   # threshold
        iu0, iu1, iz0, iz1 = frame_w, W - frame_w, z0 + 0.02, ze - frame_w
        if k == 'french':
            lw = (iu1 - iu0) / 2
            for i in range(2):
                u0 = iu0 + i * lw
                _glazed(bm, M, u0, u0 + lw, iz0 + 0.38, iz1, wf + 0.01, 0.06, 2, 3, J, sash=0.07)
                _box(bm, M, u0, wf + 0.01, iz0, u0 + lw, wf + 0.07, iz0 + 0.38, J)        # bottom rail panel
                _box(bm, M, u0 + 0.07, wf + 0.003, iz0 + 0.08, u0 + lw - 0.07, wf + 0.01, iz0 + 0.3, J)
            if o.get('juliet'):
                _box(bm, M, -0.05, T + 0.03, z0 + 0.05, W + 0.05, T + 0.045, z0 + 1.05, GL)
                _box(bm, M, -0.05, T + 0.02, z0 + 1.05, W + 0.05, T + 0.055, z0 + 1.08, AL)
        elif k == 'frontdoor':
            sl = 0.36
            _box(bm, M, iu0 + sl, wf, iz0, iu0 + sl + 0.06, wf + fd, iz1, J)
            _box(bm, M, iu1 - sl - 0.06, wf, iz0, iu1 - sl, wf + fd, iz1, J)
            _glazed(bm, M, iu0, iu0 + sl, iz0 + 0.3, iz1, wf + 0.01, 0.06, 2, 5, J, sash=0.05)
            _glazed(bm, M, iu1 - sl, iu1, iz0 + 0.3, iz1, wf + 0.01, 0.06, 2, 5, J, sash=0.05)
            _box(bm, M, iu0, wf + 0.01, iz0, iu0 + sl, wf + 0.07, iz0 + 0.3, J)
            _box(bm, M, iu1 - sl, wf + 0.01, iz0, iu1, wf + 0.07, iz0 + 0.3, J)
            du0, du1 = iu0 + sl + 0.06, iu1 - sl - 0.06
            _box(bm, M, du0, wf + 0.01, iz0, du1, wf + 0.065, iz1, J)        # boarded leaf
            nb = 6
            for i in range(1, nb):
                u = du0 + (du1 - du0) * i / nb
                _box(bm, M, u - 0.004, wf + 0.064, iz0 + 0.02, u + 0.004, wf + 0.07, iz1 - 0.02, BK)
            _box(bm, M, du0 + 0.12, wf + 0.064, iz1 - 0.55, du1 - 0.12, wf + 0.072, iz1 - 0.30, GL)   # vision panel
        elif k == 'extdoor':
            _glazed(bm, M, iu0, iu1, iz0 + 0.95, iz1, wf + 0.01, 0.06, 2, 2, J, sash=0.09)
            _box(bm, M, iu0, wf + 0.01, iz0, iu1, wf + 0.07, iz0 + 0.95, J)
        elif k == 'garage':
            _box(bm, M, iu0, wf + 0.02, iz0, iu1, wf + 0.07, iz1, TB)
            nb = int((iu1 - iu0) / 0.12)
            for i in range(1, nb):
                u = iu0 + (iu1 - iu0) * i / nb
                _box(bm, M, u - 0.004, wf + 0.069, iz0, u + 0.004, wf + 0.075, iz1, BK)
        elif k == 'bifold':
            n = max(2, round((iu1 - iu0) / 0.85)); lw = (iu1 - iu0) / n
            for i in range(n):
                _glazed(bm, M, iu0 + i * lw, iu0 + (i + 1) * lw, iz0, iz1, wf + 0.01, 0.06, 1, 1, AL, sash=0.06)
    G.weld(bm, 1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = G.obj_from_bm(bm, 'Op_' + o['id'], coll, [mats['joinery'], mats['glass'], mats['stone'], mats['white'],
                                                     mats['timber'], mats['alu'], mats['black'], mats['lead'], mats.get('chrome', mats['alu'])])
    return ob
