import math
"""Interior: room floor finishes, wall paint per room, skirting, downlights, stairs."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from shapely.geometry import Point, Polygon, MultiPolygon, box as sbox, LineString
from shapely.ops import unary_union
from . import geom as G, materials as MAT, structure as ST
from .roof import beam, tube

def rooms_for(P, plan, floor, U, fp, default_finish):
    polys = ST.rooms_from(U, fp, 0.25)
    out = []
    for poly in polys:
        name, fin, paint = None, default_finish, None
        for (nm, (px, py), f, pnt) in P.ROOMS.get(floor, []):
            w = plan.pt(floor, px, py)
            if poly.contains(Point(w)):
                name, fin, paint = nm, f, pnt; break
        out.append(dict(poly=poly, name=name or f'{floor}_room', finish=fin, paint=paint, open=ST.VIRT.get(floor)))
    return out

def door_rects(info, extend=0.0):
    """Plan rects of door-type openings; extend widens them along the wall (e.g. by the architrave)."""
    rs = []
    for inf in info:
        if inf['o']['kind'] in ('window', 'recess'): continue
        ext = extend if inf['o']['kind'] in ('door', 'double', 'cupboard', 'slider', 'arch') else 0.0
        a, b, t0, t1 = inf['a'] - ext, inf['b'] + ext, inf['t0'] - 0.03, inf['t1'] + 0.03
        rs.append(sbox(a, t0, b, t1) if inf['axis'] == 'x' else sbox(t0, a, t1, b))
    return rs

def floors(name, rooms, info, z, mats, coll, default_finish):
    bm = bmesh.new(); keys = []
    def mi(k):
        if k not in keys: keys.append(k)
        return keys.index(k)
    for r in rooms:
        G.add_prism(bm, r['poly'], z - 0.012, z + 0.002, mi(r['finish']))
    for d in door_rects(info):      # thresholds under door openings
        G.add_prism(bm, d, z - 0.012, z + 0.002, mi(default_finish))
    op = rooms[0].get('open') if rooms else None
    if op is not None and not op.is_empty:   # floor across open (wall-less) divisions
        gap = op.difference(unary_union([r['poly'] for r in rooms]))
        if not gap.is_empty:
            fin = next((r['finish'] for r in rooms if r['poly'].distance(gap) < 0.02), default_finish)
            G.add_prism(bm, gap, z - 0.012, z + 0.002, mi(fin))
    return G.obj_from_bm(bm, name, coll, [mats[k] for k in keys])

def paint_walls(wall_ob, rooms, mats, P):
    me = wall_ob.data
    keys = [m.name for m in me.materials]
    for r in rooms:
        r['_buf'] = r['poly'].buffer(0.02)
    for p in me.polygons:
        n = p.normal
        if abs(n.z) > 0.9: continue
        q = Point(p.center.x + n.x * 0.05, p.center.y + n.y * 0.05)
        for r in rooms:
            if r['paint'] and r['poly'].contains(q):
                mat = MAT.paint('Paint_' + r['paint'], P.PAINTS[r['paint']])
                if mat.name not in keys:
                    me.materials.append(mat); keys.append(mat.name)
                p.material_index = keys.index(mat.name)
                break

def skirting(name, rooms, info, z, mats, coll, h=0.15, t=0.018):
    bm = bmesh.new()
    doors = unary_union(door_rects(info, extend=0.068)) if info else None
    for r in rooms:
        poly = r['poly']
        strip = poly.difference(poly.buffer(-t, join_style=2))
        if doors is not None and not doors.is_empty: strip = strip.difference(doors)
        if r.get('open') is not None: strip = strip.difference(r['open'])
        if strip.is_empty: continue
        G.add_prism(bm, strip, z, z + h, 0)
        # moulded top: thinner second step
        strip2 = poly.difference(poly.buffer(-t * 0.5, join_style=2))
        if doors is not None and not doors.is_empty: strip2 = strip2.difference(doors)
        if r.get('open') is not None: strip2 = strip2.difference(r['open'])
        if not strip2.is_empty: G.add_prism(bm, strip2, z + h, z + h + 0.02, 0)
    return G.obj_from_bm(bm, name, coll, [mats['skirting']])

def downlights(name, rooms, z_ceiling, mats, coll, spacing=1.5, skip=(), watts=12.0):
    bm = bmesh.new(); pts = []
    for r in rooms:
        if r['name'] in skip or r['poly'].area < 1.5: continue
        inner = r['poly'].buffer(-0.45)
        if inner.is_empty: inner = r['poly'].buffer(-0.2)
        if inner.is_empty: continue
        x0, y0, x1, y1 = inner.bounds
        nx = max(1, round((x1 - x0) / spacing) + 1); ny = max(1, round((y1 - y0) / spacing) + 1)
        for i in range(nx):
            for j in range(ny):
                x = x0 + (x1 - x0) * (i / (nx - 1) if nx > 1 else 0.5)
                y = y0 + (y1 - y0) * (j / (ny - 1) if ny > 1 else 0.5)
                if not inner.buffer(0.01).contains(Point(x, y)): continue
                G.add_cyl(bm, Matrix.Translation((x, y, z_ceiling - 0.004)), 0.05, 0.004, 16, 0)
                G.add_cyl(bm, Matrix.Translation((x, y, z_ceiling - 0.006)), 0.035, 0.003, 16, 1)
                pts.append((x, y))
    mat_lit = bpy.data.materials.get('Downlight') or _emissive('Downlight', 6.0)
    for k, (x, y) in enumerate(pts):
        add_lamp(f'{name}_L{k}', (x, y, z_ceiling - 0.03), coll, watts, spot=True)
    return G.obj_from_bm(bm, name, coll, [mats['white'], mat_lit])

def add_lamp(name, loc, coll, watts, spot=False, radius=0.03, color=(1.0, 0.89, 0.76)):
    """Warm (~2900K) photometric lamp; spots point down with a wide 100 degree beam."""
    ld = bpy.data.lights.new(name, 'SPOT' if spot else 'POINT')
    ld.energy = watts; ld.color = color; ld.shadow_soft_size = radius
    if spot: ld.spot_size = math.radians(110); ld.spot_blend = 0.6
    ob = bpy.data.objects.new(name, ld); ob.location = loc
    coll.objects.link(ob)
    return ob

def _emissive(name, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (1, 0.95, 0.85, 1)
    b.inputs['Emission Color'].default_value = (1, 0.9, 0.75, 1)
    b.inputs['Emission Strength'].default_value = strength
    return m

# ------------------------------------------------------------------------------------------- stairs
class StairKit:
    def __init__(self, mats):
        self.bm = bmesh.new()
        self.slots = ['oak', 'white', 'runner', 'oak_rail']
        self.mats = mats; self.tread = 'oak'
    T, W, R, H = 0, 1, 2, 3

    def flight(self, axis, across, start, direction, z_start, n_treads, rise, going, open_sides=(), runner=True,
               last_riser=True, string_w=0.035):
        """Treads n_treads, each rising `rise`; first riser starts at `start` at z_start."""
        a0, a1 = across
        def box(u0, u1, v0, v1, z0, z1, mi):
            # u: along travel (absolute), v: across
            lo, hi = min(u0, u1), max(u0, u1)
            if axis == 'y': G.add_box(self.bm, v0, lo, z0, v1, hi, z1, mi)
            else: G.add_box(self.bm, lo, v0, z0, hi, v1, z1, mi)
        nose = 0.022
        n_r = n_treads + (1 if last_riser else 0)
        for k in range(n_treads):
            u0 = start + direction * k * going; u1 = start + direction * (k + 1) * going
            zt = z_start + (k + 1) * rise
            box(u0 - direction * nose, u1, a0, a1, zt - 0.03, zt, self.T)                       # tread
            box(u0, u0 + direction * 0.02, a0 + string_w, a1 - string_w, zt - rise, zt - 0.03, self.W)   # riser
            if runner:
                m = 0.14
                box(u0 - direction * (nose + 0.006), u1, a0 + m, a1 - m, zt, zt + 0.008, self.R)
                box(u0 - direction * 0.006, u0 + direction * 0.0, a0 + m, a1 - m, zt - rise, zt, self.R)
        if last_riser:
            u0 = start + direction * n_treads * going
            zt = z_start + n_r * rise
            box(u0, u0 + direction * 0.02, a0 + string_w, a1 - string_w, zt - rise, zt, self.W)
        # stringers + soffit along the pitch line
        L = n_treads * going
        ang = math.atan2(rise, going)
        p0z = z_start; p1z = z_start + n_treads * rise
        for (v0, v1) in ((a0, a0 + string_w), (a1 - string_w, a1)):
            vc = (v0 + v1) / 2
            q0 = (start, vc) if axis == 'y' else (start, vc)
            P0 = self._pt(axis, start - direction * 0.05, vc, p0z + 0.05)
            P1 = self._pt(axis, start + direction * L, vc, p1z + 0.05)
            beam(self.bm, P0, P1, string_w, 0.30, self.W)
        # soffit (plaster underside)
        P0 = self._pt(axis, start, (a0 + a1) / 2, p0z - 0.12)
        P1 = self._pt(axis, start + direction * L, (a0 + a1) / 2, p1z - 0.12)
        beam(self.bm, P0, P1, a1 - a0 - 2 * string_w, 0.04, self.W)
        # balustrades on open sides
        for v in open_sides:
            self.balustrade(axis, v, start, start + direction * L, z_start + rise, z_start + n_treads * rise + rise * 0, going, direction)

    def _pt(self, axis, u, v, z):
        return (v, u, z) if axis == 'y' else (u, v, z)

    def balustrade(self, axis, v, u0, u1, z0, z1, going, direction, h=0.90, newels=True):
        L = abs(u1 - u0); n = max(2, int(L / (going / 2)))
        dz = (z1 - z0)
        for i in range(n):
            t = (i + 0.5) / n
            u = u0 + (u1 - u0) * t
            zb = z0 + dz * math.floor(t * (L / going) + 1e-6) / max(L / going, 1e-6) if going else z0
            zb = z0 + dz * t - 0.0
            p0 = self._pt(axis, u, v, zb - 0.02)
            p1 = self._pt(axis, u, v, zb + h - 0.03)
            beam(self.bm, p0, p1, 0.032, 0.032, self.W)
        # handrail + base string
        beam(self.bm, self._pt(axis, u0, v, z0 + h), self._pt(axis, u1, v, z1 + h), 0.055, 0.06, self.H)
        if newels:
            for (u, z) in ((u0, z0 - 0.2), (u1, z1)):
                c = self._pt(axis, u, v, z)
                G.add_box(self.bm, c[0] - 0.045, c[1] - 0.045, z - 0.3 if z == z1 else 0.0 if z < 0.5 else z - 0.3,
                          c[0] + 0.045, c[1] + 0.045, z + h + 0.12, self.W)
                G.add_box(self.bm, c[0] - 0.06, c[1] - 0.06, z + h + 0.12, c[0] + 0.06, c[1] + 0.06, z + h + 0.17, self.W)

    def gallery(self, p0, p1, z, h=0.92, spacing=0.11, newels=(True, True)):
        p0, p1 = Vector(p0), Vector(p1)
        L = (p1 - p0).length; n = max(2, int(L / spacing))
        for i in range(n):
            q = p0 + (p1 - p0) * ((i + 0.5) / n)
            beam(self.bm, (q.x, q.y, z), (q.x, q.y, z + h - 0.03), 0.032, 0.032, self.W)
        beam(self.bm, (p0.x, p0.y, z + h), (p1.x, p1.y, z + h), 0.055, 0.06, self.H)
        beam(self.bm, (p0.x, p0.y, z + 0.03), (p1.x, p1.y, z + 0.03), 0.06, 0.05, self.W)
        for q, on in zip((p0, p1), newels):
            if on: G.add_box(self.bm, q.x - 0.045, q.y - 0.045, z, q.x + 0.045, q.y + 0.045, z + h + 0.12, self.W)

    def landing(self, x0, y0, x1, y1, z, runner=True):
        G.add_box(self.bm, x0, y0, z - 0.25, x1, y1, z, self.W)
        G.add_box(self.bm, x0, y0, z - 0.03, x1, y1, z, self.T)
        if runner: G.add_box(self.bm, x0 + 0.14, y0 + 0.14, z, x1 - 0.14, y1 - 0.14, z + 0.008, self.R)

    def finish(self, name, coll):
        runner = MAT.plain('Carpet_Runner', (0.36, 0.37, 0.39), 0.95, noise_bump=0.4, noise_scale=300)
        return G.obj_from_bm(self.bm, name, coll, [self.mats[self.tread], self.mats['white'], runner, self.mats['oak']])

def main_stair(P, mats, coll):
    s = P.MAIN_STAIR
    rise = (s['z1'] - s['z0']) / s['risers']
    g = s['going']
    k = StairKit(mats); k.tread = 'white'      # painted treads + grey runner (panos 10, 12)
    n_a = s['n_a']                         # risers in flight A (last one lands on the half landing)
    ya = s['landing'][0] - (n_a - 1) * g   # first riser of flight A
    k.flight('y', s['x_a'], ya + 2 * g, +1, s['z0'] + 2 * rise, n_a - 3, rise, g, open_sides=(s['x_a'][1] - 0.02,))
    zl = s['z0'] + n_a * rise
    k.landing(s['x_a'][0], s['landing'][0], s['x_b'][1], s['landing'][1], zl)
    n_b = s['risers'] - n_a                # risers in flight B
    gb = s.get('going_b', g)
    k.flight('y', s['x_b'], s['landing'][0], -1, zl, n_b - 1, rise, gb, open_sides=(s['x_b'][0] + 0.02,))
    # two curtail (bullnose) bottom steps sweeping out past the open side
    bm = k.bm
    for i, (r, ext) in enumerate(((0.34, 0.32), (0.24, 0.12))):
        zt = (i + 1) * rise
        cx = s['x_a'][1] + ext - r
        y_front = ya + i * g
        from shapely.geometry import Point as _P
        shape = unary_union([sbox(s['x_a'][0], y_front, cx, y_front + g + 0.02), _P(cx, y_front + r).buffer(r, 32)])
        shape = shape.intersection(sbox(s['x_a'][0], y_front - 1, cx + r + 1, y_front + g + 0.02))
        G.add_prism(bm, shape, zt - rise, zt - 0.03, k.W)
        G.add_prism(bm, shape.buffer(0.02), zt - 0.03, zt, k.T)
        G.add_prism(bm, shape.buffer(-0.12).intersection(sbox(s['x_a'][0] + 0.14, -99, 99, 99)), zt, zt + 0.008, k.R)
    y_top = s['landing'][0] - (n_b - 1) * gb
    # first-floor galleries: across the top of flight A / the well, and round the hall void
    k.gallery((s['x_a'][0] + 0.02, y_top - 0.02), (s['x_b'][0], y_top - 0.02), s['z1'])
    hv = P.HALL_VOID
    k.gallery((hv[0] + 0.02, hv[3]), (hv[2], hv[3]), s['z1'])
    k.gallery((hv[2], hv[1] + 0.02), (hv[2], hv[3]), s['z1'], newels=(True, False))   # corner newel shared
    k.finish('Stair_main', coll)
    return dict(hole=sbox(s['x_a'][0], y_top, s['x_b'][1], s['landing'][1]), y_top=y_top)

def loft_stair(P, mats, coll):
    s = P.LOFT_STAIR
    rise = (s['z1'] - s['z0']) / s['risers']
    n_t = s['risers'] - 1
    g = (s['x'][1] - s['x'][0]) / n_t
    k = StairKit(mats)
    k.flight('x', s['y'], s['x'][1], -1, s['z0'], n_t, rise, g, open_sides=())
    # wall-mounted handrail (oak on brackets)
    yv = s['y'][1] - 0.06
    beam(k.bm, (s['x'][1], yv, s['z0'] + rise + 0.9), (s['x'][0], yv, s['z1'] + 0.9), 0.05, 0.05, k.H)
    k.finish('Stair_loft', coll)
    return dict(hole=sbox(s['x'][0], s['y'][0], s['x'][1] + 0.05, s['y'][1]))


def cornice(name, rooms, z_ceiling, mats, coll, size=0.11, steps=6, skip=()):
    """Stepped cove cornice round each room: strip i reaches d_i from the wall, its underside follows the cove."""
    bm = bmesh.new()
    for r in rooms:
        if r['name'] in skip: continue
        poly = r['poly']
        for i in range(steps):
            d = size * (i + 1) / steps
            dm = d - size / steps / 2
            depth = size - math.sqrt(max(size * size - (size - dm) ** 2, 0.0))
            strip = poly.difference(poly.buffer(-d, join_style=2))
            if r.get('open') is not None: strip = strip.difference(r['open'])
            if strip.is_empty: continue
            G.add_prism(bm, strip, z_ceiling - max(depth, 0.006), z_ceiling, 0)
    return G.obj_from_bm(bm, name, coll, [mats['white']])

def fireplace(cx, y_face, z, mats, coll, w=1.45, h=1.22):
    """Classical stone surround with black cast insert and hearth, on a breast face at y=y_face (room on +y)."""
    bm = bmesh.new()
    ST_, BK = 0, 1
    x0, x1 = cx - w / 2, cx + w / 2
    G.add_box(bm, x0, y_face, z, x0 + 0.24, y_face + 0.08, z + h - 0.18, ST_)          # jambs
    G.add_box(bm, x1 - 0.24, y_face, z, x1, y_face + 0.08, z + h - 0.18, ST_)
    G.add_box(bm, x0, y_face, z + h - 0.38, x1, y_face + 0.08, z + h - 0.12, ST_)       # frieze
    G.add_box(bm, x0 - 0.06, y_face, z + h - 0.12, x1 + 0.06, y_face + 0.20, z + h - 0.06, ST_)   # mantel shelf
    G.add_box(bm, x0 - 0.03, y_face, z + h - 0.06, x1 + 0.03, y_face + 0.17, z + h, ST_)
    G.add_box(bm, x0 + 0.24, y_face - 0.10, z, x1 - 0.24, y_face + 0.02, z + h - 0.38, BK)        # insert
    G.add_box(bm, x0 + 0.36, y_face - 0.25, z + 0.08, x1 - 0.36, y_face - 0.08, z + h - 0.52, BK)
    G.add_box(bm, x0 - 0.10, y_face, z - 0.005, x1 + 0.10, y_face + 0.48, z + 0.03, ST_)  # hearth
    return G.obj_from_bm(bm, 'Fireplace', coll, [mats['stone'], mats['black']])

def pendant(x, y, z_ceiling, mats, coll, name, drop=0.55, r=0.28):
    bm = bmesh.new()
    G.add_cyl(bm, Matrix.Translation((x, y, z_ceiling - 0.02)), 0.06, 0.02, 16, 0)
    G.add_cyl(bm, Matrix.Translation((x, y, z_ceiling - drop + 0.1)), 0.006, drop - 0.12, 6, 0)
    G.add_cyl(bm, Matrix.Translation((x, y, z_ceiling - drop - 0.12)), r, 0.22, 24, 1, r2=r * 0.55)
    mat_shade = bpy.data.materials.get('Lamp_Shade') or _emissive('Lamp_Shade', 1.5)
    add_lamp(name + '_L', (x, y, z_ceiling - drop - 0.05), coll, 60.0, radius=0.1)
    return G.obj_from_bm(bm, name, coll, [mats['alu'], mat_shade])
