"""Site: drive and court, planting beds, hedges, trees, lane, field, gate piers (layout from listing image-23 aerial
and image-00 front photo). Plants are clusters of jittered icospheres with clumpy foliage materials."""
import math, random
import bmesh
from mathutils import Matrix, Vector, noise
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from . import geom as G

LEAVES = ['leaf_dark', 'leaf_mid', 'leaf_light', 'leaf_gold', 'leaf_grey', 'leaf_purple', 'leaf_bloom']
LI = {k: i for i, k in enumerate(LEAVES)}


def blob(bm, c, r, mi, rng, sub=2, jitter=0.22):
    """Icosphere ellipsoid pushed in/out by smooth 3D noise (organic lumps, not facets)."""
    m = Matrix.Translation(c) @ Matrix.Diagonal((r[0], r[1], r[2], 1.0))
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=m)
    c = Vector(c); off = Vector((rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)))
    rm = max(r)
    for v in res['verts']:
        d = v.co - c
        q = Vector((d.x / r[0], d.y / r[1], d.z / r[2]))
        k = 1.0 + jitter * 1.6 * noise.noise(q * 1.8 + off) + jitter * 0.6 * noise.noise(q * 4.5 + off)
        v.co = c + d * k
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = mi; f.smooth = True


def shrub(bm, x, y, r, h, mi, rng, z0=0.0):
    """Loose mound: a smaller core plus many leafy clumps on its surface (reads as foliage, not a boulder)."""
    blob(bm, (x, y, z0 + h * 0.40), (r * 0.7, r * 0.7, h * 0.40), mi, rng, sub=2, jitter=0.25)
    for _ in range(rng.randint(14, 22)):
        a = rng.uniform(0, 2 * math.pi); e = rng.uniform(-0.1, 1.35)
        f = rng.uniform(0.7, 0.95)
        px, py = x + r * f * math.cos(a) * math.cos(e), y + r * f * math.sin(a) * math.cos(e)
        pz = z0 + h * 0.40 + h * 0.50 * f * math.sin(e)
        rr = r * rng.uniform(0.18, 0.30)
        blob(bm, (px, py, max(pz, z0 + rr * 0.6)), (rr, rr, rr * rng.uniform(0.75, 1.2)), mi, rng, sub=1, jitter=0.4)


def grass_tuft(bm, x, y, r, h, mi, rng, z0=0.0):
    """Ornamental grass: a few tall narrow blobs."""
    for _ in range(rng.randint(4, 7)):
        a = rng.uniform(0, 2 * math.pi); d = rng.uniform(0, r * 0.4)
        blob(bm, (x + d * math.cos(a), y + d * math.sin(a), z0 + h * 0.5), (r * 0.25, r * 0.25, h * 0.55), mi, rng, sub=1, jitter=0.3)


def hedge(bm, pts, width, height, mi, rng, step=0.7):
    """Informal hedge: a narrower body with many small leafy clumps over its faces and top."""
    line = LineString(pts); L = line.length
    n = max(2, int(L / step))
    for i in range(n + 1):
        p = line.interpolate(L * i / n)
        h = height * rng.uniform(0.85, 1.08)
        blob(bm, (p.x, p.y, h * 0.48), (width * 0.40, width * 0.40, h * 0.48), mi, rng, sub=2, jitter=0.15)
        for _ in range(9):
            a = rng.uniform(0, 2 * math.pi); t = rng.uniform(0.1, 1.0)
            zz = t * h; reach = width * (0.42 if t < 0.85 else 0.25)
            rr = width * rng.uniform(0.10, 0.18)
            blob(bm, (p.x + reach * math.cos(a), p.y + reach * math.sin(a), zz), (rr, rr, rr * rng.uniform(0.8, 1.2)), mi, rng, sub=1, jitter=0.4)


def tree(bm_t, bm_l, x, y, h, cr, mi, rng, conifer=False, trunk_mi=0):
    th = h * (0.35 if not conifer else 0.2)
    G.add_cyl(bm_t, Matrix.Translation((x, y, 0)), max(0.05, cr * 0.07), th + cr * 0.6, 10, trunk_mi, r2=max(0.035, cr * 0.04))
    if conifer:
        for k in range(7):
            t = k / 6.0
            z = th + (h - th) * t
            rr = cr * (1.0 - 0.85 * t)
            blob(bm_l, (x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), z), (rr, rr, (h - th) / 5), mi, rng)
        return
    zc = th + (h - th) * 0.5
    for _ in range(rng.randint(26, 40)):            # clumps over an ellipsoidal crown
        a = rng.uniform(0, 2 * math.pi); e = rng.uniform(-0.9, 1.3); f = rng.uniform(0.55, 1.0)
        px = x + cr * f * math.cos(a) * math.cos(e); py = y + cr * f * math.sin(a) * math.cos(e)
        pz = zc + (h - th) * 0.5 * f * math.sin(e)
        rr = cr * rng.uniform(0.2, 0.34)
        blob(bm_l, (px, py, pz), (rr, rr, rr * 0.85), mi, rng, sub=3, jitter=0.25)
    for _ in range(4):                               # a few limbs into the crown
        a = rng.uniform(0, 2 * math.pi)
        G.add_cyl(bm_t, Matrix.Translation((x, y, th * 0.8)) @ Matrix.Rotation(rng.uniform(0.5, 0.9), 4, Vector((math.cos(a), math.sin(a), 0)).cross(Vector((0, 0, 1)))),
                  max(0.06, cr * 0.03), cr * 0.9, 6, trunk_mi, r2=0.03)


def scatter(poly, spacing, rng):
    """Jittered grid points inside poly."""
    x0, y0, x1, y1 = poly.bounds
    pts = []
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            p = (x + rng.uniform(-0.35, 0.35) * spacing, y + rng.uniform(-0.35, 0.35) * spacing)
            if poly.contains(Point(p)): pts.append(p)
            x += spacing
        y += spacing * 0.87
    return pts


def ellipse(cx, cy, rx, ry, rot=0.0):
    e = affinity.scale(Point(0, 0).buffer(1.0, 48), rx, ry, origin=(0, 0))
    return affinity.translate(affinity.rotate(e, rot, origin=(0, 0)), cx, cy)


def build_site(M, coll, garage_fp, house_fp, seed=7, pit=None):
    rng = random.Random(seed)
    # ------------------------------------------------------------------ ground: lawn, field, lane
    lawn = sbox(-400, -7.5, 400, 400)
    if pit is not None: lawn = lawn.difference(pit)
    bm = bmesh.new(); G.add_prism(bm, lawn, -0.60, -0.02, 0)
    if pit is not None: G.add_prism(bm, pit, -0.60, -0.40, 0)
    G.obj_from_bm(bm, 'Ground_lawn', coll, [M['grass']])
    bm = bmesh.new(); G.add_box(bm, -400, -400, -0.30, 400, -7.5, -0.03, 0)
    G.obj_from_bm(bm, 'Field', coll, [M['field']])
    bm = bmesh.new(); G.add_box(bm, -41.5, -40, -0.03, -37.0, 45, -0.005, 0)
    G.obj_from_bm(bm, 'Lane', coll, [M['tarmac']])

    # ------------------------------------------------------------------ drive: forecourt + sweep round the island
    island = ellipse(-17.0, 4.8, 7.4, 3.4, -12)          # image-00: the island fills the left of the view
    court = Polygon([(-37.2, -4.4), (0.3, -4.4), (0.3, 0.0), (0.0, 0.0), (0.0, 14.3), (-2.19, 14.3), (-2.19, 8.37),
                     (-37.2, 8.37)])      # image-00: block paving wall to wall across the frontage
    sweep = LineString([(-14, -1.0), (-22, -0.6), (-27.0, 1.2), (-31.0, 4.0), (-37.2, 4.8)]).buffer(3.6, 24)
    drive = unary_union([court, sweep]).difference(island.buffer(0.15)).difference(garage_fp).difference(house_fp)
    drive = drive.intersection(sbox(-37.2, -5.0, 1.5, 16))
    drive = drive.difference(Polygon([(-37.0, -5.0), (-29.0, -5.0), (-33.5, -1.2)]).buffer(0.05))
    bm = bmesh.new(); G.add_prism(bm, drive, -0.03, 0.0, 0)
    G.obj_from_bm(bm, 'Driveway', coll, [M['paving']])
    # brick-on-edge edging round the drive
    edge = drive.buffer(0.10, join_style=2).difference(drive).difference(garage_fp.buffer(0.05)).difference(house_fp.buffer(0.05))
    bm = bmesh.new(); G.add_prism(bm, edge, -0.03, 0.01, 0)
    G.obj_from_bm(bm, 'Drive_edging', coll, [M['brick']])

    # ------------------------------------------------------------------ beds (mulch) + planting
    beds = [island,
            sbox(-1.1, 0.2, 0.0, 5.3),            # under the front windows, south of the porch
            sbox(-1.1, 9.6, 0.0, 14.2),           # front, north of the porch
            Polygon([(-37.0, -5.0), (-29.0, -5.0), (-33.5, -1.2)]),
            Polygon([(-12, -4.9), (1.5, -4.9), (1.5, -4.4), (-12, -4.4)]).buffer(0.01),
            Polygon([(-37.0, 8.6), (-30.0, 8.6), (-24.5, 10.4), (-37.0, 10.4)]),
            ellipse(-35.0, 11.0, 2.6, 4.5, 0)]
    bm = bmesh.new()
    for b in beds: G.add_prism(bm, b, -0.03, 0.03, 0)
    G.obj_from_bm(bm, 'Beds', coll, [M['mulch']])

    bm = bmesh.new()
    pal_island = ['leaf_mid', 'leaf_light', 'leaf_gold', 'leaf_grey', 'leaf_purple', 'leaf_dark', 'leaf_bloom', 'leaf_light']
    for (x, y) in scatter(island.buffer(-0.3), 0.8, rng):
        k = rng.choice(pal_island)
        edge = min(1.0, island.exterior.distance(Point(x, y)) / 2.2)        # 0 at the kerb .. 1 inside
        sc = 0.45 + 0.75 * edge
        if k == 'leaf_gold' or (k == 'leaf_light' and rng.random() < 0.3):
            grass_tuft(bm, x, y, rng.uniform(0.4, 0.65), rng.uniform(0.6, 1.1) * sc, LI['leaf_gold'], rng)
        else:
            r = rng.uniform(0.4, 0.75) * (0.7 + 0.3 * edge)
            shrub(bm, x, y, r, r * rng.uniform(0.9, 1.7) * sc, LI[k], rng)
    # a small tree in the island (multi-stem)
    for b in beds[1:3]:
        for (x, y) in scatter(b.buffer(-0.25), 0.8, rng):
            r = rng.uniform(0.3, 0.5)
            shrub(bm, x, y, r, r * rng.uniform(1.2, 1.9), LI[rng.choice(['leaf_mid', 'leaf_dark', 'leaf_light', 'leaf_bloom'])], rng)
    for b in beds[3:]:
        for (x, y) in scatter(b.buffer(-0.3), 1.2, rng):
            r = rng.uniform(0.5, 0.9)
            shrub(bm, x, y, r, r * rng.uniform(1.2, 2.2), LI[rng.choice(['leaf_dark', 'leaf_mid', 'leaf_purple'])], rng)
    pl = G.obj_from_bm(bm, 'Planting', coll, [M[k] for k in LEAVES]); pl.data.shade_smooth()

    # ------------------------------------------------------------------ hedges + boundary trees
    bm = bmesh.new()
    hedge(bm, [(-37.5, -6.4), (72, -6.4)], 3.0, 4.3, LI['leaf_mid'], rng, step=0.9)       # field boundary: tall, loose (image-24)
    for i in range(26):                                                                    # straggling outgrowth on the field hedge
        x = rng.uniform(-30, 70); r = rng.uniform(0.8, 1.6)
        shrub(bm, x, -6.4 + rng.uniform(-1.2, 1.0), r, r * rng.uniform(1.6, 3.2), LI[rng.choice(['leaf_light', 'leaf_mid', 'leaf_gold'])], rng)
    hedge(bm, [(-37.5, -6.2), (-37.5, 1.5)], 2.2, 3.0, LI['leaf_dark'], rng)              # road frontage (south of gate)
    hedge(bm, [(-37.5, 7.8), (-37.5, 9.5), (-16.5, 14.6)], 1.2, 1.7, LI['leaf_mid'], rng)   # lane side up to the garage
    hedge(bm, [(72, -6.2), (72, 18.6)], 1.8, 2.6, LI['leaf_dark'], rng)                   # garden end
    G.obj_from_bm(bm, 'Hedges', coll, [M[k] for k in LEAVES]).data.shade_smooth()

    bt = bmesh.new(); bl = bmesh.new()
    for (x, y, h, cr, k, con) in [(-33.5, -8.5, 13, 4.2, 'leaf_mid', False), (-27, -9.0, 10, 3.6, 'leaf_light', False),
                                  (-39.5, 2.0, 15, 2.6, 'leaf_dark', True), (-40, -4, 12, 2.2, 'leaf_dark', True),
                                  (-19, -8.0, 9, 3.4, 'leaf_light', False), (-8, -7.8, 11, 3.8, 'leaf_mid', False),
                                  (6, -8.0, 10, 3.5, 'leaf_light', False), (18, -7.6, 12, 4.0, 'leaf_mid', False),
                                  (34, -7.8, 9, 3.2, 'leaf_light', False), (52, -7.5, 11, 3.8, 'leaf_mid', False),
                                  (66, -7.8, 10, 3.4, 'leaf_light', False),
                                  (-40, 16, 13, 4.0, 'leaf_mid', False), (-22, 18, 10, 3.6, 'leaf_light', False),
                                  (46, 12.5, 6, 2.6, 'leaf_light', False), (58, 6.0, 5.5, 2.4, 'leaf_mid', False),
                                  (63, 15.5, 8, 3.0, 'leaf_mid', False)]:
        tree(bt, bl, x, y, h, cr, LI[k], rng, conifer=con)
    # village backdrop beyond the neighbours and the garden end (image-24 horizon is all trees)
    for _ in range(34):
        if rng.random() < 0.55: x, y = rng.uniform(-45, 95), rng.uniform(54, 85)
        else: x, y = rng.uniform(78, 105), rng.uniform(-5, 50)
        tree(bt, bl, x, y, rng.uniform(9, 16), rng.uniform(3.0, 5.0), LI[rng.choice(['leaf_mid', 'leaf_dark', 'leaf_light'])], rng,
             conifer=rng.random() < 0.2)
    G.obj_from_bm(bt, 'Tree_trunks', coll, [M['bark']])
    G.obj_from_bm(bl, 'Tree_canopies', coll, [M[k] for k in LEAVES]).data.shade_smooth()

    # ------------------------------------------------------------------ gate piers at the drive mouth
    bm = bmesh.new()
    for y in (1.0, 8.2):
        G.add_box(bm, -37.6, y - 0.23, 0, -37.14, y + 0.23, 1.55, 0)
        G.add_box(bm, -37.68, y - 0.31, 1.55, -37.06, y + 0.31, 1.66, 1)
    G.obj_from_bm(bm, 'Gate_piers', coll, [M['brick'], M['stone']])
    # neighbour's hipped outbuilding behind our garage (context; desaturated in the aerial)
    from . import roof as RF
    bm = bmesh.new(); G.add_box(bm, -19.5, 16.0, -0.05, -13.5, 21.0, 2.45, 0)
    G.obj_from_bm(bm, 'Neighbour_garage', coll, [M['brick']])
    nb = RF.RoofSpec('neighbour', -19.5, 16.0, -13.5, 21.0, eave=2.45, pitch=40, overhang=0.3, thick=0.18)
    RF.build_roof(nb, M, coll)                      # image-00: same brown plain tile as ours
    boundary_wall(M, coll, rng)
    for (x0, y0, hand) in ((-2.0, 21.5, 1), (-1.0, 37.5, 1)):
        neighbour_house(M, coll, x0, y0, rng, 'NB%d' % int(y0))
    return dict(drive=drive, island=island)


def patio_beds(M, coll, beds, seed=11):
    rng = random.Random(seed)
    bm = bmesh.new()
    for b in beds: G.add_prism(bm, b, -0.03, 0.03, 0)
    G.obj_from_bm(bm, 'Beds_patio', coll, [M['mulch']])
    bm = bmesh.new()
    for b in beds:
        for (x, y) in scatter(b.buffer(-0.2), 0.8, rng):
            k = rng.choice(['leaf_mid', 'leaf_light', 'leaf_grey', 'leaf_bloom', 'leaf_dark', 'leaf_purple'])
            if rng.random() < 0.15: grass_tuft(bm, x, y, rng.uniform(0.25, 0.4), rng.uniform(0.4, 0.7), LI['leaf_grey'], rng)
            else:
                r = rng.uniform(0.2, 0.36); shrub(bm, x, y, r, r * rng.uniform(0.9, 1.4), LI[k], rng)
    G.obj_from_bm(bm, 'Planting_patio', coll, [M[k] for k in LEAVES]).data.shade_smooth()
    bt = bmesh.new(); bl = bmesh.new()
    tree(bt, bl, 29.3, 3.1, 4.4, 0.75, LI['leaf_light'], rng)          # young tree at the patio corner (image-24)
    G.obj_from_bm(bt, 'Tree_trunks_patio', coll, [M['bark']])
    G.obj_from_bm(bl, 'Tree_canopy_patio', coll, [M[k] for k in LEAVES]).data.shade_smooth()


def boundary_wall(M, coll, rng, y=18.6, x0=-1.0, x1=72.0, h=1.95):
    """Old red-brick garden wall on the +y boundary (image-17/24): piers every ~3.6 m, brick-on-edge coping,
    climbers and a border at its foot."""
    bm = bmesh.new()
    G.add_box(bm, x0, y - 0.115, -0.05, x1, y + 0.115, h, 0)
    G.add_box(bm, x0, y - 0.13, h, x1, y + 0.13, h + 0.11, 0)                  # brick-on-edge coping
    n = int((x1 - x0) / 3.6)
    for i in range(n + 1):
        px = x0 + (x1 - x0) * i / n
        G.add_box(bm, px - 0.225, y - 0.25, -0.05, px + 0.225, y + 0.25, h + 0.12, 0)
        G.add_box(bm, px - 0.26, y - 0.285, h + 0.12, px + 0.26, y + 0.285, h + 0.19, 1)
    G.obj_from_bm(bm, 'Boundary_wall', coll, [M['brick'], M['stone']])
    bm = bmesh.new()
    G.add_box(bm, 8.0, y - 1.3, -0.03, 20.2, y - 0.26, 0.025, 0)
    G.add_box(bm, 28.6, y - 1.3, -0.03, x1 - 0.5, y - 0.26, 0.025, 0)
    G.obj_from_bm(bm, 'Bed_wall', coll, [M['mulch']])
    bm = bmesh.new()
    x = 8.5
    while x < x1 - 1:
        if 20.2 < x < 28.6: x += 0.8; continue
        r = rng.uniform(0.3, 0.6)
        shrub(bm, x, y - rng.uniform(0.5, 0.9), r, r * rng.uniform(1.0, 2.0),
              LI[rng.choice(['leaf_mid', 'leaf_dark', 'leaf_bloom', 'leaf_purple', 'leaf_light'])], rng)
        if rng.random() < 0.45:                                                 # climber fanned on the wall
            cx = x + rng.uniform(-0.3, 0.3)
            for k in range(7):
                blob(bm, (cx + rng.uniform(-0.9, 0.9), y - 0.2, rng.uniform(0.4, 1.8)), (rng.uniform(0.25, 0.45), 0.12, rng.uniform(0.2, 0.35)),
                     LI[rng.choice(['leaf_mid', 'leaf_dark'])], rng)
        x += rng.uniform(0.7, 1.4)
    G.obj_from_bm(bm, 'Planting_wall', coll, [M[k] for k in LEAVES]).data.shade_smooth()


def neighbour_house(M, coll, x0, y0, rng, name, depth=15.0, width=9.0):
    """Context massing for the neighbours on the +y side: same builder's style (image-17/24) — brick ground
    floor, white render above, plain-tile hipped roofs with flat-roofed dormers, chimney, rear wing."""
    from . import roof as RF
    X1 = x0 + depth; Y1 = y0 + width
    parts = [(x0, y0, X1, Y1, 5.6, 47), (X1, y0 + 2.5, X1 + 7.5, y0 + 8.0, 5.4, 47)]
    bm = bmesh.new()
    for (a, b, c, d, e, _) in parts:
        G.add_box(bm, a, b, -0.05, c, d, 2.75, 0)
        G.add_box(bm, a + 0.002, b + 0.002, 2.75, c - 0.002, d - 0.002, e, 1)
    # windows (dark glass + white frame) on the -y (towards us) and +x (garden) and -x (road) faces
    def win(xa, xb, ya, yb, za, zb):
        G.add_box(bm, xa, ya, za, xb, yb, zb, 2)
    for (a, b, c, d, e, _) in parts:
        for z0, z1 in ((0.9, 2.2), (3.6, 4.95)):
            k = int((c - a) / 3.2)
            for i in range(k):
                u = a + (c - a) * (i + 0.5) / k
                win(u - 0.55, u + 0.55, b - 0.03, b + 0.01, z0, z1)
            k = int((d - b) / 3.2)
            for i in range(k):
                u = b + (d - b) * (i + 0.5) / k
                win(c - 0.01, c + 0.03, u - 0.55, u + 0.55, z0, z1)
                if a == x0: win(a - 0.03, a + 0.01, u - 0.55, u + 0.55, z0, z1)
    # chimney stack on the -y side
    cx = x0 + depth * 0.55
    G.add_box(bm, cx - 0.55, y0 - 0.45, -0.05, cx + 0.55, y0 + 0.4, 9.6, 0)
    G.obj_from_bm(bm, name + '_house', coll, [M['brick'], M['render'], M['glass']])
    for i, (a, b, c, d, e, p) in enumerate(parts):
        ends = {'xlo': 'abut'} if i == 1 and False else {}
        spec = RF.RoofSpec('%s_r%d' % (name, i), a, b, c, d, eave=e, pitch=p, overhang=0.35, thick=0.16)
        RF.build_roof(spec, M, coll)


def build_panels(name, spec, s, a, b, n0, n1, mats, coll, pw=1.05, ph=1.75, gap=0.02, lift=0.09):
    """Rows of PV panels on roof slope s (portrait), spanning u=a..b and inward distance n0..n1."""
    from . import roof as RF
    Mf = RF.side_frame(spec, s); t = spec.slope_t(s); ang = math.atan(t)
    z = lambda n: spec.e + n * t
    o = Mf @ Vector((a, n0, z(n0)))
    du = (Mf.to_3x3() @ Vector((1, 0, 0))).normalized()
    dd = (Mf.to_3x3() @ Vector((0, math.cos(ang), math.sin(ang)))).normalized()
    dh = (Mf.to_3x3() @ Vector((0, -math.sin(ang), math.cos(ang)))).normalized()
    F = Matrix(((du.x, dd.x, dh.x, o.x), (du.y, dd.y, dh.y, o.y), (du.z, dd.z, dh.z, o.z), (0, 0, 0, 1)))
    Lw = b - a; Ld = (n1 - n0) / math.cos(ang)
    nu = int((Lw + gap) // (pw + gap)); nd = int((Ld + gap) // (ph + gap))
    u0 = (Lw - nu * (pw + gap) + gap) / 2; d0 = (Ld - nd * (ph + gap) + gap) / 2
    bm = bmesh.new()
    for i in range(nu):
        for j in range(nd):
            ua = u0 + i * (pw + gap); da = d0 + j * (ph + gap)
            RF._bx(bm, F, ua, da, lift, ua + pw, da + ph, lift + 0.035, 1)
            RF._bx(bm, F, ua + 0.02, da + 0.02, lift + 0.035, ua + pw - 0.02, da + ph - 0.02, lift + 0.04, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return G.obj_from_bm(bm, 'Solar_' + name, coll, [mats['solar'], mats['alu']])
