"""Built-in fixtures: sanitaryware, showers, kitchen and utility units, radiators, wardrobes.
Each fixture is placed in a plan rectangle (floor px) with its back against wall side w/e/n/s
(n = top of the drawing = +Y world)."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from . import geom as G, materials as MAT
from .roof import beam, tube

def fmats(mats):
    return dict(ceramic=MAT.plain('Ceramic_White', (0.92, 0.92, 0.91), 0.08),
                chrome=MAT.plain('Chrome', (0.85, 0.86, 0.88), 0.08, metal=1.0),
                unit=MAT.plain('Paint_Kitchen', (0.90, 0.90, 0.87), 0.3),
                unit_grey=MAT.plain('Paint_Vanity_Grey', (0.33, 0.35, 0.37), 0.35),
                quartz=MAT.plain('Worktop_Quartz', (0.86, 0.84, 0.80), 0.15),
                oaktop=MAT.plain('Worktop_Oak', (0.52, 0.33, 0.16), 0.35),
                steel=MAT.plain('Steel_Brushed', (0.62, 0.62, 0.62), 0.3, metal=1.0),
                black_glass=MAT.plain('Black_Glass', (0.02, 0.02, 0.02), 0.05),
                mirror=MAT.plain('Mirror', (0.95, 0.95, 0.95), 0.0, metal=1.0),
                glass=mats['glass'], white=mats['white'], oak=mats['oak'], tile=mats['ptile'])

class Kit:
    SLOTS = ['ceramic', 'chrome', 'unit', 'unit_grey', 'quartz', 'oaktop', 'steel', 'black_glass', 'mirror', 'glass', 'white', 'oak', 'tile']
    def __init__(self, P, mats):
        self.P = P; self.m = fmats(mats); self.bm = bmesh.new()
    def mi(self, k): return self.SLOTS.index(k)
    def frame(self, floor, rect, side):
        x0p, y0p, x1p, y1p = rect
        a = self.P.px_to_world(floor, x0p, y1p); b = self.P.px_to_world(floor, x1p, y0p)
        X0, Y0, X1, Y1 = a[0], a[1], b[0], b[1]
        if side == 'w': M = Matrix(((0, 1, 0, X0), (1, 0, 0, Y0), (0, 0, 1, 0), (0, 0, 0, 1))); W, D = Y1 - Y0, X1 - X0
        elif side == 'e': M = Matrix(((0, -1, 0, X1), (-1, 0, 0, Y1), (0, 0, 1, 0), (0, 0, 0, 1))); W, D = Y1 - Y0, X1 - X0
        elif side == 'n': M = Matrix(((1, 0, 0, X0), (0, -1, 0, Y1), (0, 0, 1, 0), (0, 0, 0, 1))); W, D = X1 - X0, Y1 - Y0
        else: M = Matrix(((-1, 0, 0, X1), (0, 1, 0, Y0), (0, 0, 1, 0), (0, 0, 0, 1))); W, D = X1 - X0, Y1 - Y0
        return M, W, D
    def box(self, M, u0, v0, z0, u1, v1, z1, key):
        p = [M @ Vector(c) for c in [(u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0),
                                     (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)]]
        v = [self.bm.verts.new(x) for x in p]
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.bm.faces.new([v[i] for i in f]).material_index = self.mi(key)
    def cyl(self, M, u, v, z, r, h, key, seg=20, sx=1.0, sy=1.0, r2=None):
        T = M @ Matrix.Translation((u, v, z)) @ Matrix.Diagonal((sx, sy, 1, 1))
        G.add_cyl(self.bm, T, r, h, seg, self.mi(key), r2=r2)

    # ------------------------------------------------------------------ sanitaryware
    def wc(self, floor, rect, side, z):
        M, W, D = self.frame(floor, rect, side)
        c = W / 2
        self.box(M, 0, 0, z, W, 0.16, z + 1.05, 'white')                       # boxed-in concealed cistern
        self.box(M, c - 0.11, 0.155, z + 0.88, c + 0.11, 0.165, z + 1.02, 'chrome')   # flush plate
        self.cyl(M, c, 0.36, z + 0.30, 0.19, 0.12, 'ceramic', 24, sx=1.0, sy=1.25, r2=0.20)   # bowl
        self.box(M, c - 0.17, 0.16, z + 0.30, c + 0.17, 0.30, z + 0.42, 'ceramic')
        self.cyl(M, c, 0.37, z + 0.42, 0.185, 0.02, 'white', 24, sx=1.0, sy=1.25)       # seat
        self.box(M, c - 0.18, 0.17, z + 0.44, c + 0.18, 0.21, z + 0.80, 'white')        # raised lid
    def basin(self, floor, rect, side, z, vanity=True, double=False, grey=False):
        M, W, D = self.frame(floor, rect, side)
        top = z + 0.86; dep = min(D, 0.50)
        if vanity:
            body = 'unit_grey' if grey else 'unit'
            self.box(M, 0, 0, z + 0.36, W, dep - 0.02, top - 0.02, body)
            self.box(M, 0.01, dep - 0.02, top - 0.24, W - 0.01, dep, top - 0.05, body)
            self.box(M, W / 2 - 0.08, dep, top - 0.13, W / 2 + 0.08, dep + 0.015, top - 0.11, 'chrome')
        self.box(M, 0, 0, top - 0.02, W, dep + 0.01, top + 0.02, 'quartz' if vanity else 'ceramic')
        n = 2 if double else 1
        for i in range(n):
            cu = W * (i + 0.5) / n
            self.cyl(M, cu, dep * 0.55, top + 0.02, 0.21, 0.12, 'ceramic', 28, sx=1.0, sy=0.85, r2=0.22)
            self.cyl(M, cu, dep * 0.55, top + 0.135, 0.18, 0.01, 'white', 28, sx=1.0, sy=0.85)
            self.cyl(M, cu, 0.06, top + 0.02, 0.022, 0.20, 'chrome', 12)               # mixer
            self.box(M, cu - 0.015, 0.06, top + 0.20, cu + 0.015, 0.20, top + 0.22, 'chrome')
            self.box(M, cu - 0.30, 0.0, top + 0.25, cu + 0.30, 0.025, top + 1.05, 'mirror')
    def bath(self, floor, rect, side, z):
        M, W, D = self.frame(floor, rect, side)
        h = 0.56; t = 0.07
        self.box(M, 0, 0, z, W, D, z + 0.06, 'white')                                   # plinth
        self.box(M, 0, D - 0.025, z + 0.06, W, D, z + h - 0.04, 'white')                # bath panel
        self.box(M, 0, 0, z + h - 0.04, W, D, z + h, 'ceramic')                         # rim (deck)
        self.box(M, t, t, z + 0.12, W - t, D - t, z + h - 0.039, 'ceramic')             # tub (inner shell)
        self.box(M, t + 0.02, t + 0.02, z + 0.25, W - t - 0.02, D - t - 0.02, z + h - 0.035, 'glass')  # water line hint
        self.cyl(M, W / 2, 0.035, z + h, 0.02, 0.2, 'chrome', 12)
    def shower(self, floor, rect, side, z, open_sides=('front',), screen=True):
        M, W, D = self.frame(floor, rect, side)
        self.box(M, 0, 0, z, W, D, z + 0.04, 'ceramic')                                 # low tray
        self.cyl(M, W / 2, D / 2, z + 0.04, 0.05, 0.002, 'chrome', 16)                  # waste
        self.cyl(M, W / 2, 0.03, z + 0.9, 0.012, 1.25, 'chrome', 10)                    # riser
        self.cyl(M, W / 2, 0.20, z + 2.05, 0.13, 0.01, 'chrome', 24)                    # rainhead
        self.box(M, W / 2 - 0.01, 0.0, z + 2.06, W / 2 + 0.01, 0.20, z + 2.08, 'chrome')
        self.box(M, W / 2 - 0.06, 0.02, z + 1.0, W / 2 + 0.06, 0.06, z + 1.14, 'chrome')   # valve
        if screen:
            if 'front' in open_sides:
                self.box(M, W * 0.35, D - 0.006, z + 0.04, W, D + 0.002, z + 2.0, 'glass')
                self.box(M, W * 0.35, D - 0.02, z + 1.98, W, D + 0.01, z + 2.0, 'chrome')
            if 'left' in open_sides: self.box(M, -0.004, 0, z + 0.04, 0.004, D, z + 2.0, 'glass')
            if 'right' in open_sides: self.box(M, W - 0.004, 0, z + 0.04, W + 0.004, D, z + 2.0, 'glass')
        self.box(M, 0, 0, z + 0.04, W, 0.008, z + 2.2, 'tile')                          # tiled back wall
    def towel_rail(self, floor, rect, side, z, h=1.2):
        M, W, D = self.frame(floor, rect, side)
        for u in (0.03, W - 0.03):
            self.cyl(M, u, 0.07, z + 0.15, 0.015, h, 'chrome', 10)
        n = int(h / 0.1)
        for i in range(n):
            zz = z + 0.2 + i * (h - 0.1) / n
            p0 = M @ Vector((0.03, 0.07, zz)); p1 = M @ Vector((W - 0.03, 0.07, zz))
            tube(self.bm, p0, p1, 0.011, self.mi('chrome'), seg=8)

    # ------------------------------------------------------------------ kitchen
    def base_run(self, floor, rect, side, z, top='oaktop', doors=0.6, sink_at=None, hob_at=None, wall_units=None,
                 back=0.0, top_h=0.04, unit='unit'):
        M, W, D = self.frame(floor, rect, side)
        D = 0.62 if D < 0.5 else D
        self.box(M, 0, back, z, W, D - 0.06, z + 0.10, 'white')                     # recessed plinth
        self.box(M, 0, back, z + 0.10, W, D - 0.03, z + 0.89, unit)                  # carcass
        n = max(1, round(W / doors))
        for i in range(n):                                                         # shaker doors
            u0 = W * i / n + 0.003; u1 = W * (i + 1) / n - 0.003
            self.box(M, u0, D - 0.03, z + 0.11, u1, D - 0.01, z + 0.88, unit)
            self.box(M, u0 + 0.07, D - 0.012, z + 0.18, u1 - 0.07, D - 0.008, z + 0.81, unit)
            hu = u1 - 0.06 if i % 2 == 0 else u0 + 0.06
            self.box(M, hu - 0.01, D - 0.008, z + 0.72, hu + 0.01, D + 0.02, z + 0.84, 'chrome')
        self.box(M, 0, back, z + 0.89, W, D + 0.01, z + 0.89 + top_h, top)            # worktop
        if sink_at is not None:
            u = sink_at * W if sink_at <= 1 else sink_at
            self.box(M, u - 0.38, 0.10, z + 0.89 + top_h - 0.001, u + 0.38, D - 0.08, z + 0.89 + top_h + 0.002, 'steel')
            self.box(M, u - 0.34, 0.14, z + 0.70, u - 0.01, D - 0.12, z + 0.89 + top_h + 0.003, 'steel')
            self.box(M, u + 0.03, 0.14, z + 0.70, u + 0.34, D - 0.12, z + 0.89 + top_h + 0.003, 'steel')
            self.cyl(M, u, 0.06, z + 0.89 + top_h, 0.025, 0.32, 'chrome', 12)
            beam(self.bm, M @ Vector((u, 0.06, z + 1.24)), M @ Vector((u, 0.30, z + 1.20)), 0.03, 0.03, self.mi('chrome'))
        if hob_at is not None:
            u = hob_at * W if hob_at <= 1 else hob_at
            self.box(M, u - 0.40, D / 2 - 0.26, z + 0.89 + top_h, u + 0.40, D / 2 + 0.26, z + 0.89 + top_h + 0.006, 'black_glass')
        if wall_units:
            for (a_, b_) in wall_units:
                self.box(M, a_, 0, z + 1.45, b_, 0.34, z + 2.25, unit)
                k = max(1, round((b_ - a_) / 0.5))
                for i in range(k):
                    u0 = a_ + (b_ - a_) * i / k + 0.003; u1 = a_ + (b_ - a_) * (i + 1) / k - 0.003
                    self.box(M, u0 + 0.07, 0.34, z + 1.52, u1 - 0.07, 0.345, z + 2.18, unit)
                self.box(M, a_, 0, z + 0.93, b_, 0.01, z + 1.45, 'tile')                # splashback
    def island(self, floor, rect, z, hob=True, overhang=0.25):
        M, W, D = self.frame(floor, rect, 'w')
        self.box(M, 0, 0.0, z, W, D - overhang, z + 0.10, 'white')
        self.box(M, 0, 0.0, z + 0.10, W, D - overhang, z + 0.89, 'unit')
        n = max(1, round(W / 0.6))
        for i in range(n):
            u0 = W * i / n + 0.003; u1 = W * (i + 1) / n - 0.003
            self.box(M, u0, -0.02, z + 0.11, u1, 0.0, z + 0.88, 'unit')
            self.box(M, u0 + 0.07, -0.024, z + 0.18, u1 - 0.07, -0.02, z + 0.81, 'unit')
        self.box(M, -0.02, -0.03, z + 0.89, W + 0.02, D + 0.0, z + 0.93, 'oaktop')
        if hob:
            self.box(M, W / 2 - 0.40, 0.08, z + 0.93, W / 2 + 0.40, 0.60, z + 0.936, 'black_glass')
    def tall_units(self, floor, rect, side, z, ovens=2, h=2.25):
        M, W, D = self.frame(floor, rect, side)
        self.box(M, 0, 0, z, W, D - 0.02, z + h, 'unit')
        n = max(1, round(W / 0.6))
        for i in range(n):
            u0 = W * i / n + 0.003; u1 = W * (i + 1) / n - 0.003
            if i < ovens:
                self.box(M, u0, D - 0.02, z + 0.10, u1, D, z + 0.75, 'unit')
                self.box(M, u0 + 0.02, D - 0.02, z + 0.80, u1 - 0.02, D + 0.01, z + 1.40, 'black_glass')
                self.box(M, u0 + 0.06, D + 0.01, z + 1.33, u1 - 0.06, D + 0.04, z + 1.35, 'steel')
                self.box(M, u0, D - 0.02, z + 1.45, u1, D, z + h - 0.01, 'unit')
            else:
                self.box(M, u0, D - 0.02, z + 0.10, u1, D, z + h - 0.01, 'unit')
                self.box(M, u0 + 0.07, D, z + 0.20, u1 - 0.07, D + 0.004, z + h - 0.10, 'unit')
    def radiator(self, floor, rect, side, z, h=0.6, z0=0.15):
        M, W, D = self.frame(floor, rect, side)
        self.box(M, 0.0, 0.04, z + z0, W, 0.10, z + z0 + h, 'white')
        n = int(W / 0.05)
        for i in range(n):
            u = (i + 0.5) * W / n
            self.box(M, u - 0.01, 0.10, z + z0 + 0.03, u + 0.01, 0.105, z + z0 + h - 0.03, 'white')
    def wardrobe(self, floor, rect, side, z, h=2.3, door=0.5):
        M, W, D = self.frame(floor, rect, side)
        self.box(M, 0, 0, z, W, D - 0.02, z + h, 'white')
        n = max(1, round(W / door))
        for i in range(n):
            u0 = W * i / n + 0.003; u1 = W * (i + 1) / n - 0.003
            self.box(M, u0, D - 0.02, z + 0.08, u1, D, z + h - 0.02, 'white')
            self.box(M, u0 + 0.08, D, z + 0.18, u1 - 0.08, D + 0.005, z + h - 0.15, 'white')
            hu = u1 - 0.05 if i % 2 == 0 else u0 + 0.05
            self.box(M, hu - 0.008, D + 0.005, z + 0.95, hu + 0.008, D + 0.03, z + 1.25, 'chrome')
    def finish(self, name, coll):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        return G.obj_from_bm(self.bm, name, coll, [self.m[k] for k in self.SLOTS])
