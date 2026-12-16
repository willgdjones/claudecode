"""Walls, slabs, ceilings and opening cuts built from plan_data."""
import bpy, bmesh
from shapely.geometry import Polygon, MultiPolygon, Point, box as sbox
from shapely.ops import unary_union
from . import geom as G

class Plan:
    def __init__(self, P):
        self.P = P
    def rect(self, floor, r):
        x0, y0, x1, y1 = r[:4]
        a = self.P.px_to_world(floor, x0, y1); b = self.P.px_to_world(floor, x1, y0)
        return a[0], a[1], b[0], b[1]
    def pt(self, floor, x, y):
        return self.P.px_to_world(floor, x, y)
    def opening_geom(self, floor, o, walls):
        """Return (axis, line_world, a_world, b_world, thickness, x0,y0,x1,y1 of wall region)."""
        ax, line, a, b = o['at']
        if ax == 'h':
            pa = self.pt(floor, a, line); pb = self.pt(floor, b, line)
            return 'x', pa[1], min(pa[0], pb[0]), max(pa[0], pb[0])
        pa = self.pt(floor, line, a); pb = self.pt(floor, line, b)
        return 'y', pa[0], min(pa[1], pb[1]), max(pa[1], pb[1])

def wall_union(plan, floor, walls, kinds=('ext', 'int')):
    rs = [sbox(*plan.rect(floor, w)) for w in walls if w[4] in kinds]
    return unary_union(rs).buffer(0.002, join_style=2).buffer(-0.002, join_style=2)

def find_wall_thickness(plan, floor, walls, axis, line, a, b):
    """Thickness span (min,max across) of walls crossing the opening's centre point."""
    mid = (a + b) / 2
    best = None
    for w in walls:
        x0, y0, x1, y1 = plan.rect(floor, w)
        if axis == 'x' and y0 - 0.05 <= line <= y1 + 0.05 and x0 - 0.3 <= mid <= x1 + 0.3:
            best = (y0, y1) if best is None else (min(best[0], y0), max(best[1], y1))
        if axis == 'y' and x0 - 0.05 <= line <= x1 + 0.05 and y0 - 0.3 <= mid <= y1 + 0.3:
            best = (x0, x1) if best is None else (min(best[0], x0), max(best[1], x1))
    return best

VIRT = {}

def build_walls(plan, floor, walls, openings, z0, z1, mats, coll, ext_rule, zint1=None, split_z=(), zf=None):
    """Extrude wall union, cut openings, assign interior/exterior materials per face.
    ext_rule(x, y, z, nx, ny) -> material key for exterior faces."""
    zf = z0 if zf is None else zf
    U = wall_union(plan, floor, walls)
    UV = wall_union(plan, floor, walls, kinds=('ext', 'int', 'virt'))
    footprint = unary_union([Polygon(g.exterior) for g in (UV.geoms if isinstance(UV, MultiPolygon) else [UV])])
    bm = bmesh.new()
    G.add_prism(bm, U, z0, z1, 0)
    ob = G.obj_from_bm(bm, f'Walls_{floor}', coll, [mats['paint']])
    cutters = []
    info = []
    for o in openings:
        axis, line, a, b = plan.opening_geom(floor, o, walls)
        th = find_wall_thickness(plan, floor, walls, axis, line, a, b)
        if th is None:
            th = (line - 0.06, line + 0.06)
        c0, c1 = th[0] - 0.05, th[1] + 0.05
        zs = zf + o.get('sill', 0.0) if o['kind'] in ('window', 'recess', 'screen') else z0 - 0.01
        if o['kind'] in ('window', 'screen') and o.get('sill', 0) <= 0.01: zs = z0 - 0.01
        ze = zf + o.get('head', 2.1)
        if axis == 'x': cutters.append(G.cutter_box('cut_' + o['id'], a, c0, zs, b, c1, ze))
        else: cutters.append(G.cutter_box('cut_' + o['id'], c0, a, zs, c1, b, ze))
        info.append(dict(o=o, axis=axis, a=a, b=b, t0=th[0], t1=th[1], zs=max(zs, zf), ze=ze, z0=zf,
                         ext=_is_ext(walls, o, plan, floor, axis, line, a, b)))
    G.boolean_diff(ob, cutters)
    if split_z:
        bm = bmesh.new(); bm.from_mesh(ob.data)
        for zz in split_z:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, zz), plane_no=(0, 0, 1))
        bm.to_mesh(ob.data); bm.free()
    # material assignment
    me = ob.data
    keys = ['paint']
    def mi(key):
        if key not in keys:
            keys.append(key); me.materials.append(mats[key])
        return keys.index(key)
    fp_in = footprint.buffer(-0.01)
    for p in me.polygons:
        c = p.center; n = p.normal
        if abs(n.z) > 0.9:
            p.material_index = mi('paint'); continue
        q = Point(c.x + n.x * 0.03, c.y + n.y * 0.03)
        if not footprint.contains(q):
            p.material_index = mi(ext_rule(c.x, c.y, c.z, n.x, n.y))
        elif not fp_in.contains(Point(c.x, c.y)) and not U.buffer(-0.005).contains(Point(c.x - n.x * 0.01, c.y - n.y * 0.01)):
            p.material_index = mi('paint')
        else:
            p.material_index = mi('paint')
    # reveals of exterior openings get the exterior finish on the outer half
    for p in me.polygons:
        c = p.center; n = p.normal
        if abs(n.z) > 0.9 or not footprint.contains(Point(c.x + n.x * 0.03, c.y + n.y * 0.03)): continue
        for inf in info:
            if not inf['ext']: continue
            if inf['axis'] == 'x':
                if abs(n.y) > 0.5: continue
                if inf['a'] - 0.02 <= c.x <= inf['b'] + 0.02 and inf['t0'] - 0.01 <= c.y <= inf['t1'] + 0.01 and inf['zs'] - 0.02 <= c.z <= inf['ze'] + 0.02:
                    p.material_index = mi(ext_rule(c.x, c.y, c.z, 0, 0)); break
            else:
                if abs(n.x) > 0.5: continue
                if inf['a'] - 0.02 <= c.y <= inf['b'] + 0.02 and inf['t0'] - 0.01 <= c.x <= inf['t1'] + 0.01 and inf['zs'] - 0.02 <= c.z <= inf['ze'] + 0.02:
                    p.material_index = mi(ext_rule(c.x, c.y, c.z, 0, 0)); break
    VIRT[floor] = UV.difference(U).buffer(0.06, join_style=2)   # open (wall-less) room divisions
    return ob, info, UV, footprint

def _is_ext(walls, o, plan, floor, axis, line, a, b):
    mid = (a + b) / 2
    for w in walls:
        if w[4] != 'ext': continue
        x0, y0, x1, y1 = plan.rect(floor, w)
        if axis == 'x' and y0 - 0.02 <= line <= y1 + 0.02 and x0 <= mid <= x1: return True
        if axis == 'y' and x0 - 0.02 <= line <= x1 + 0.02 and y0 <= mid <= y1: return True
    return False

def rooms_from(U, footprint, min_area=0.6):
    inner = footprint.difference(U)
    gs = list(inner.geoms) if isinstance(inner, MultiPolygon) else [inner]
    return [g for g in gs if g.area >= min_area]

def build_floor_slab(name, poly, z_top, thick, mat, coll, holes=()):
    for h in holes: poly = poly.difference(h)
    bm = bmesh.new(); G.add_prism(bm, poly, z_top - thick, z_top, 0)
    return G.obj_from_bm(bm, name, coll, [mat])

def build_room_floors(name, rooms, z, mat_for, coll):
    """Finish-floor skins (5 mm) per room with per-room material."""
    bm = bmesh.new(); mats = []
    for r, key_mat in rooms:
        if key_mat not in mats: mats.append(key_mat)
        G.add_prism(bm, r, z - 0.005, z + 0.0, mats.index(key_mat))
    return G.obj_from_bm(bm, name, coll, mats)
