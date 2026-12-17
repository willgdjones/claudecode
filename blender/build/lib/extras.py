"""Garden room, porch, balcony, downpipes and other add-ons."""
import bmesh, math
from mathutils import Vector, Matrix
from shapely.geometry import box as sbox
from . import geom as G
from .roof import RoofSpec, build_roof, beam, tube

def _glass_panel(bm, x0, y0, x1, y1, z0, z1, mi_f, mi_g, fw=0.06, depth=0.07, horiz=None):
    """Aluminium framed vertical glazing in a plane (x0,y0)-(x1,y1) (axis aligned)."""
    along_x = abs(x1 - x0) > abs(y1 - y0)
    def bx(a0, a1, zz0, zz1, d0, d1, mi):
        if along_x: G.add_box(bm, a0, y0 + d0, zz0, a1, y0 + d1, zz1, mi)
        else: G.add_box(bm, x0 + d0, a0, zz0, x0 + d1, a1, zz1, mi)
    a0, a1 = (x0, x1) if along_x else (y0, y1)
    h = -depth / 2
    bx(a0, a1, z0, z0 + fw, h, -h, mi_f); bx(a0, a1, z1 - fw, z1, h, -h, mi_f)
    bx(a0, a0 + fw, z0, z1, h, -h, mi_f); bx(a1 - fw, a1, z0, z1, h, -h, mi_f)
    if horiz: bx(a0, a1, horiz - fw / 2, horiz + fw / 2, h, -h, mi_f)
    bx(a0 + fw, a1 - fw, z0 + fw, z1 - fw, -0.006, 0.006, mi_g)

def garden_room(P, mats, coll):
    S = P.S
    g = P.GARDEN_ROOM
    X = lambda px: (px - P.X0) * S
    Y = lambda py: (P.Y0 - py) * S
    x0, x1 = X(g['x0']), X(g['x1']); y0, y1 = Y(g['y1']), Y(g['y0'])
    H = g['height']
    bm = bmesh.new()
    AL, GL, ZN, WH, DECK, SL = 0, 1, 2, 3, 4, 5
    # sunken floor, level with the terrace: two 160 mm oak steps down from the kitchen/dining (pano 08)
    zf = g.get('floor', 0.0)
    G.add_box(bm, x0 + 0.38, y0, zf - 0.15, x1, y1, zf, SL)
    G.add_box(bm, x0 + 0.05, y0, zf - 0.15, x0 + 0.38, y1, zf / 2, SL)
    G.add_box(bm, x0 - 0.15, y0, zf - 0.15, x0 + 0.05, y1, 0.0, SL)
    # glazed sides: ylo and yhi faces, panels between posts at x 590..684 px
    xa, xb = X(590), X(684)
    for yy in (y0 + 0.08, y1 - 0.08):
        n = 4
        for i in range(n):
            u0 = xa + (xb - xa) * i / n; u1 = xa + (xb - xa) * (i + 1) / n
            _glass_panel(bm, u0, yy, u1, yy, zf, H - 0.05, AL, GL, horiz=2.15)
    # garden end (xhi): two sets of tri-fold bifolds either side of centre post
    for (pa, pb) in g['bifolds']:
        ya, yb = Y(pb), Y(pa)
        n = 3
        for i in range(n):
            u0 = ya + (yb - ya) * i / n; u1 = ya + (yb - ya) * (i + 1) / n
            _glass_panel(bm, x1 - 0.08, u0, x1 - 0.08, u1, zf, 2.25, AL, GL)
        _glass_panel(bm, x1 - 0.08, ya, x1 - 0.08, yb, 2.25, H - 0.05, AL, GL)
    # threshold track
    G.add_box(bm, x1 - 0.14, y0, zf - 0.01, x1 - 0.02, y1, zf + 0.015, AL)
    # roof deck + deep aluminium fascia band (0.40)
    G.add_box(bm, x0, y0 - 0.05, H - 0.05, x1 + 0.05, y1 + 0.05, H + 0.25, WH)
    G.add_box(bm, x0, y0 - 0.08, H - 0.10, x1 + 0.08, y0 - 0.02, H + 0.32, AL)
    G.add_box(bm, x0, y1 + 0.02, H - 0.10, x1 + 0.08, y1 + 0.08, H + 0.32, AL)
    G.add_box(bm, x1 + 0.02, y0 - 0.08, H - 0.10, x1 + 0.08, y1 + 0.08, H + 0.32, AL)
    # terrace (next to principal bedroom) – composite decking strip
    bx0, bx1 = (P.BALCONY['x0'] - 697 - P.X0) * S, (P.BALCONY['x1'] - 697 - P.X0) * S
    for k in range(int((y1 - y0 - 0.1) / 0.15)):
        yy = y0 + 0.05 + k * 0.15
        G.add_box(bm, x0 + 0.02, yy, H + 0.25, bx1, yy + 0.135, H + 0.28, DECK)
    # glass balustrade around the terrace edges
    for (ax, ay, bx_, by) in ((x0, y0 + 0.03, bx1, y0 + 0.03), (x0, y1 - 0.03, bx1, y1 - 0.03), (bx1, y0, bx1, y1)):
        if abs(ax - bx_) > 0.01:
            G.add_box(bm, ax, ay - 0.008, H + 0.28, bx_, ay + 0.008, H + 1.33, GL)
            G.add_box(bm, ax, ay - 0.03, H + 1.30, bx_, ay + 0.03, H + 1.35, AL)
        else:
            G.add_box(bm, ax - 0.008, ay, H + 0.28, ax + 0.008, by, H + 1.33, GL)
            G.add_box(bm, ax - 0.03, ay, H + 1.30, ax + 0.03, by, H + 1.35, AL)
    me = G.obj_from_bm(bm, 'GardenRoom', coll, [mats['alu'], mats['glass'], mats['zinc'], mats['zinc'],
                                                mats['timber'], mats['oak']])
    # roof lantern: low hipped glass/zinc lantern over the outer part
    spec = RoofSpec('garden_lantern', bx1 + 0.12, y0 + 0.35, x1 - 0.25, y1 - 0.35, H + 0.30, 22, overhang=0.05,
                    thick=0.06, roof_mat='zinc', ridge_mat='alu')
    lan = build_roof(spec, mats, coll, trims=True)
    # aluminium glazing bars over the lantern
    bm = bmesh.new()
    zl, zt = spec.levels()
    for k in range(1, 6):
        yy = spec.r[1] + (spec.r[3] - spec.r[1]) * k / 6
        d = min(yy - spec.r[1], spec.r[3] - yy)
        for (xa_, xb_) in ((spec.r[0], spec.r[0] + min(d, (spec.r[2] - spec.r[0]) / 2)),
                           (spec.r[2], spec.r[2] - min(d, (spec.r[2] - spec.r[0]) / 2))):
            za = spec.e; zb = spec.e + abs(xb_ - xa_) * spec.t
            beam(bm, (xa_, yy, za + 0.03), (xb_, yy, zb + 0.03), 0.04, 0.05, 0)
    G.obj_from_bm(bm, 'GardenLantern_bars', coll, [mats['alu']])
    return me

def porch(P, mats, coll, y_c, width=2.6, depth=1.45, eave=2.62):
    y0, y1 = y_c - width / 2, y_c + width / 2
    spec = RoofSpec('porch', -depth, y0, 0.0, y1, eave, 30, ends={'xhi': 'gable'}, overhang=0.12, thick=0.12,
                    roof_mat='zinc', ridge_mat='zinc', gable_mat='white')
    build_roof(spec, mats, coll)
    bm = bmesh.new()
    WH, ST, ZN = 0, 1, 2
    for yy in (y0 + 0.08, y1 - 0.08):
        px = -depth + 0.08
        G.add_box(bm, px - 0.06, yy - 0.06, 0.0, px + 0.06, yy + 0.06, eave - 0.18, WH)       # posts
        G.add_box(bm, px - 0.09, yy - 0.09, 0.0, px + 0.09, yy + 0.09, 0.12, WH)              # bases
        G.add_box(bm, px - 0.08, yy - 0.08, eave - 0.30, px + 0.08, yy + 0.08, eave - 0.18, WH)  # capitals
        G.add_box(bm, px - 0.06, yy - 0.06, 0.12, px + 0.06, yy + 0.06, 0.15, WH)
    # perimeter beam
    G.add_box(bm, -depth, y0, eave - 0.20, 0.0, y0 + 0.16, eave, WH)
    G.add_box(bm, -depth, y1 - 0.16, eave - 0.20, 0.0, y1, eave, WH)
    G.add_box(bm, -depth, y0, eave - 0.20, -depth + 0.16, y1, eave, WH)
    # ceiling
    G.add_box(bm, -depth + 0.16, y0 + 0.16, eave - 0.05, 0.0, y1 - 0.16, eave - 0.03, WH)
    # stone step + landing
    G.add_box(bm, -depth - 0.2, y0 - 0.1, -0.02, 0.0, y1 + 0.1, 0.10, ST)
    G.obj_from_bm(bm, 'Porch', coll, [mats['white'], mats['stone'], mats['zinc']])

def downpipe(bm, x, y, z0, z1, off=(0, 0), mi=0, r=0.034):
    tube(bm, (x, y, z0), (x, y, z1), r, mi, seg=10)
    for zz in (z0 + 0.3, (z0 + z1) / 2, z1 - 0.4):
        tube(bm, (x, y, zz - 0.02), (x, y, zz + 0.02), r + 0.008, mi, seg=10)
    tube(bm, (x, y, z1), (x + off[0], y + off[1], z1 + 0.25), r, mi, seg=10)
    tube(bm, (x, y, z0), (x + off[0] * 0.4, y + off[1] * 0.4, z0 - 0.08), r + 0.01, mi, seg=10)
